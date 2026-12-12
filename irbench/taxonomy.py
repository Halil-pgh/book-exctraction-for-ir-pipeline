"""The field list (taxonomy.json) and the optional scope list (scope_list.json: the video project's topics)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from irbench.config import PROJECT_ROOT, TAXONOMY_FILE

SCOPE_FILE = PROJECT_ROOT / "scope_list.json"
SCOPE_SOURCE = PROJECT_ROOT / "book_list_decisions.md"


@dataclass
class Taxonomy:
    version: int
    fields: list[str]

    @classmethod
    def load(cls, path: Path = TAXONOMY_FILE) -> Taxonomy:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(int(data.get("version", 1)), [f["name"] for f in data["fields"]])


def add_field(name: str, path: Path = TAXONOMY_FILE) -> int:
    """Add an approved field; the taxonomy's version goes up. Returns the new version."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if any(f["name"].lower() == name.lower() for f in data["fields"]):
        raise ValueError(f"'{name}' is already in the list")
    data["fields"].append({"name": name})
    data["version"] = int(data.get("version", 1)) + 1
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data["version"]


def load_scope(path: Path = SCOPE_FILE) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def scope_from_markdown(source: Path = SCOPE_SOURCE) -> list[dict]:
    """The topics of book_list_decisions.md, section 5 (table: No | Priority | Field | Topic | ...)."""
    rows = []
    in_table = False
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("## 5."):
            in_table = True
            continue
        if in_table and line.startswith("## "):
            break
        if not in_table or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4 or not re.fullmatch(r"\d+", cells[0]):
            continue
        rows.append({"no": int(cells[0]), "priority": cells[1], "field": cells[2], "topic": cells[3]})
    return rows
