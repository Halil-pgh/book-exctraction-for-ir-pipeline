"""A study folder (studies/<name>/) and its tables.

Tables are CSV (one row per thing) or JSONL (one object per line). Raw model answers are
kept as one JSON file per item under raw/<step>/, and they are what makes a step resumable:
an item whose raw file says "ok" is not done again.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from irbench.config import Settings

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()

# Columns of every CSV table, in order. A table is always written with these.
COLUMNS: dict[str, list[str]] = {
    "books": ["book_id", "title", "author", "year", "pages", "language", "source_path",
              "license_note", "has_text"],
    "chunks": ["chunk_id", "book_id", "chapter_title", "section_title", "page_start",
               "page_end", "chars", "method", "skipped", "skip_reason"],
    "rejected": ["candidate_id", "chunk_id", "concept", "problems", "date"],
    "duplicates": ["candidate_id", "candidate_concept", "candidate_L2", "duplicate_of", "similarity", "reason",
                   "date"],
    "concepts": ["concept_id", "book_id", "chunk_id", "field", "field_proposal", "topic", "subtopic",
                  "topic_source", "subtopic_source", "concept", "scope_no", "source_pages",
                  "L3_source_pages", "is_static", "order", "selected", "selection_note",
                  "numbers_check", "fact_check", "default_similarity", "system_prompt_version",
                  "model", "created_at"],
    "prompts": ["prompt_id", "concept_id", "level", "prompt", "generator_model"],
    "name_mapping": ["field", "kind", "parent_common_name", "source_name", "common_name", "method", "date"],
    "fact_check": ["concept_id", "kind", "statement", "verdict", "reason", "model", "date"],
    "runs": ["run_id", "pipeline_label", "adapter", "parameters", "date"],
    "images": ["image_id", "prompt_id", "concept_id", "level", "aspect", "run_id", "repeat_no",
               "frame_no", "frame_count", "pipeline_label", "file_path", "seconds", "status",
               "exit_code", "created_at"],
    "scores": ["image_id", "measure", "value", "judge_model", "judge_prompt_version", "raw_path",
               "date"],
    "judge_validation": ["trial_id", "kind", "source_image_id", "reference_concept_id", "expected",
                        "measure", "value", "caught", "date"],
    "errors": ["time", "step", "key", "error", "detail"],
}


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _lock(path: Path) -> threading.Lock:
    key = str(path)
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


class Table:
    """A CSV table with fixed columns."""

    def __init__(self, path: Path, columns: list[str]):
        self.path = path
        self.columns = columns

    def read(self) -> list[dict[str, str]]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as handle:
            return [dict(row) for row in csv.DictReader(handle)]

    def append(self, rows: Iterable[dict[str, Any]]) -> None:
        rows = list(rows)
        if not rows:
            return
        with _lock(self.path):
            new = not self.path.exists()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.columns, extrasaction="ignore")
                if new:
                    writer.writeheader()
                for row in rows:
                    writer.writerow({k: _cell(row.get(k, "")) for k in self.columns})

    def write(self, rows: Iterable[dict[str, Any]]) -> None:
        """Replace the whole table at once (written beside it, then moved over it)."""
        rows = list(rows)
        with _lock(self.path):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".csv.tmp")
            with tmp.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.columns, extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow({k: _cell(row.get(k, "")) for k in self.columns})
            os.replace(tmp, self.path)


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.4g}"
    if isinstance(value, list | dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path: Path, items: Iterable[dict[str, Any]]) -> None:
    with _lock(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            for item in items:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        os.replace(tmp, path)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Study:
    """One study: the folder, its settings and its tables."""

    def __init__(self, root: Path):
        self.root = root
        settings_file = root / "settings.json"
        override = read_json(settings_file) if settings_file.exists() else {}
        self.settings = Settings.load(override)

    @classmethod
    def create(cls, root: Path, override: dict[str, Any]) -> Study:
        root.mkdir(parents=True, exist_ok=True)
        settings_file = root / "settings.json"
        previous = read_json(settings_file) if settings_file.exists() else {}
        from irbench.config import merge

        write_json(settings_file, merge(previous, override))
        return cls(root)

    def table(self, name: str) -> Table:
        return Table(self.root / f"{name}.csv", COLUMNS[name])

    def path(self, *parts: str) -> Path:
        return self.root.joinpath(*parts)

    def raw(self, step: str, key: str) -> Path:
        return self.root / "raw" / step / f"{key}.json"

    def raw_done(self, step: str, key: str) -> bool:
        path = self.raw(step, key)
        if not path.exists():
            return False
        try:
            return bool(read_json(path).get("ok"))
        except (json.JSONDecodeError, OSError):
            return False

    def error(self, step: str, key: str, error: str, detail: str = "") -> None:
        self.table("errors").append(
            [{"time": now(), "step": step, "key": key, "error": error, "detail": detail[:2000]}]
        )
