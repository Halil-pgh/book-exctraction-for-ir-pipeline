"""The concepts of a study and the tables made from them.

Every step keeps its own results under raw/<step>/. The tables concepts.csv, prompts.csv,
references.jsonl and duplicates.csv are rebuilt from those results by ``write_tables``, so
they always agree with each other.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from irbench import checks
from irbench.store import Study, now, read_json, write_jsonl

LEVELS = ("L1", "L2", "L3")


def _raw_items(study: Study, step: str) -> dict[str, dict[str, Any]]:
    folder = study.path("raw", step)
    out: dict[str, dict[str, Any]] = {}
    if not folder.exists():
        return out
    for path in sorted(folder.glob("*.json")):
        try:
            data = read_json(path)
        except (json.JSONDecodeError, OSError):
            continue
        if data.get("ok"):
            out[path.stem] = data
    return out


def candidates(study: Study, accepted_only: bool = True) -> list[dict[str, Any]]:
    """Candidates from the generation step, in book order (books.csv), chunk and number."""
    order = {b["book_id"]: i for i, b in enumerate(study.table("books").read())}
    out = []
    for raw in _raw_items(study, "generate").values():
        for item in raw.get("candidates", []):
            if accepted_only and not item.get("accepted"):
                continue
            out.append({**item, "model": raw.get("model", ""),
                        "system_prompt_version": raw.get("system_prompt_version", ""),
                        "created_at": raw.get("date", "")})  # fmt: skip
    out.sort(key=lambda c: (order.get(c["book_id"], 1 << 30), c["chunk_id"], int(c["candidate_id"].rsplit("-", 1)[1])))
    return out


def dedup_decisions(study: Study) -> dict[str, dict[str, Any]]:
    return _raw_items(study, "dedup")


def unique(study: Study) -> list[dict[str, Any]]:
    """Accepted candidates that the dedup step kept as new concepts (concept_id = candidate_id)."""
    decisions = dedup_decisions(study)
    out = []
    for item in candidates(study):
        decision = decisions.get(item["candidate_id"])
        if decision and decision.get("verdict") == "new":
            out.append({**item, "concept_id": item["candidate_id"]})
    return out


def name_map(study: Study) -> dict[tuple[str, str, str, str], str]:
    """(field, kind, common parent name, source name) -> common name, from name_mapping.csv.
    A topic has no parent (""); a subtopic's parent is its topic's common name."""
    return {(r["field"], r["kind"], r["parent_common_name"], r["source_name"]): r["common_name"]
            for r in study.table("name_mapping").read()}  # fmt: skip


def scope_map(study: Study) -> dict[str, str]:
    path = study.path("raw", "scope.json")
    return read_json(path) if path.exists() else {}


def selection(study: Study) -> dict[str, Any] | None:
    path = study.path("selection.json")
    return read_json(path) if path.exists() else None


def field_key(item: dict[str, Any]) -> str:
    return item["field"] if item["field"] != "Other" else "Other"


def concepts(study: Study) -> list[dict[str, Any]]:
    """Unique concepts with common names, selection and every later label merged in."""
    names = name_map(study)
    scope = scope_map(study)
    chosen = selection(study)
    chosen_ids = set(chosen["selected_ids"]) if chosen else None
    numbers = _raw_items(study, "numbers")
    audit = _raw_items(study, "fact_check")
    probe = _raw_items(study, "probe_similarity")
    out = []
    for item in unique(study):
        kid = item["concept_id"]
        field = item["field"]
        topic = names.get((field, "topic", "", item["topic"]), item["topic"])
        sub = names.get((field, "subtopic", topic, item["subtopic"]), item["subtopic"])
        verified = numbers.get(kid)
        row = {
            **item,
            "topic_source": item["topic"],
            "subtopic_source": item["subtopic"],
            "topic": topic,
            "subtopic": sub,
            "scope_no": scope.get(kid, ""),
            "selected": chosen_ids is None or kid in chosen_ids,
            "numbers_check": verified.get("status", "") if verified else "",
            "fact_check": audit[kid].get("summary", "") if kid in audit else "",
            "default_similarity": probe[kid].get("similarity", "") if kid in probe else "",
        }
        if verified and verified.get("L3_corrected"):
            row["L3"] = verified["L3_corrected"]
            row["expected_items_L3"] = verified.get("expected_items_L3_corrected") or item["expected_items_L3"]
        out.append(row)
    return out


def reference(row: dict[str, Any]) -> dict[str, Any]:
    """The hidden reference of one concept (references.jsonl). It never goes to the pipeline."""
    return {
        "concept_id": row["concept_id"],
        "field": row["field"],
        "topic": row["topic"],
        "subtopic": row["subtopic"],
        "concept": row["concept"],
        "main_idea": row["main_idea"],
        "expected_items": {"L1": [], "L2": row["expected_items_L2"], "L3": row["expected_items_L3"]},
        "fact_checks": row["fact_checks"],
        "must_not_show": row["must_not_show"],
        "blind_recognition": {"answer": row["blind_answer"], "distractors": row["blind_distractors"]},
        "is_static": bool(row["is_static"]),
        "expected_steps": row["expected_steps"] or None,
        "source": {"book_id": row["book_id"], "chunk_id": row["chunk_id"],
                   "pages": _pages(row["source_pages"]), "L3_pages": _pages(row["L3_source_pages"])},
    }  # fmt: skip


def _pages(pages: list[int]) -> str:
    pages = sorted({p for p in pages if isinstance(p, int)})
    if not pages:
        return ""
    return f"{pages[0]}-{pages[-1]}" if len(pages) > 1 and pages[-1] != pages[0] else str(pages[0])


def prompt_text(row: dict[str, Any], level: str) -> str:
    if level == "L1":
        return checks.l1_prompt(row["concept"])
    return str(row[level]).strip()


def write_tables(study: Study) -> list[dict[str, Any]]:
    rows = concepts(study)
    table_rows = []
    for i, row in enumerate(rows, start=1):
        table_rows.append({
            **row,
            "source_pages": _pages(row["source_pages"]),
            "L3_source_pages": _pages(row["L3_source_pages"]),
            "order": i,
            "selection_note": "",
        })  # fmt: skip
    study.table("concepts").write(table_rows)
    selected = [r for r in rows if r["selected"]]
    prompts = [
        {"prompt_id": f"{r['concept_id']}-{level}", "concept_id": r["concept_id"], "level": level,
         "prompt": prompt_text(r, level), "generator_model": r.get("model", "")}
        for r in selected for level in LEVELS
    ]  # fmt: skip
    study.table("prompts").write(prompts)
    write_jsonl(study.path("references.jsonl"), (reference(r) for r in selected))
    by_id = {c["candidate_id"]: c for c in candidates(study)}
    dups = []
    for candidate_id, decision in dedup_decisions(study).items():
        if decision.get("verdict") == "duplicate" and candidate_id in by_id:
            c = by_id[candidate_id]
            dups.append({"candidate_id": candidate_id, "candidate_concept": c["concept"], "candidate_L2": c["L2"],
                         "duplicate_of": decision.get("duplicate_of", ""),
                         "similarity": decision.get("similarity", ""), "reason": decision.get("reason", ""),
                         "date": decision.get("date", now())})  # fmt: skip
    study.table("duplicates").write(dups)
    return rows


def references(study: Study) -> dict[str, dict[str, Any]]:
    from irbench.store import read_jsonl

    return {r["concept_id"]: r for r in read_jsonl(study.path("references.jsonl"))}


def prompts(study: Study) -> list[dict[str, str]]:
    return study.table("prompts").read()


def as_path(study: Study, relative: str) -> Path:
    return study.root / relative
