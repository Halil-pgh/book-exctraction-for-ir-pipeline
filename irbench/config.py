"""Settings: irbench.toml in the project root, overridden by a study's settings.json."""

from __future__ import annotations

import copy
import json
import tomllib
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = PROJECT_ROOT / "irbench.toml"
TAXONOMY_FILE = PROJECT_ROOT / "taxonomy.json"
SYSTEM_PROMPTS = PROJECT_ROOT / "system_prompts"
JUDGE_PROMPTS = PROJECT_ROOT / "judge_prompts"
STUDIES = PROJECT_ROOT / "studies"


class Settings:
    """Nested settings with dotted access: settings.get("generator.model")."""

    def __init__(self, data: dict[str, Any]):
        self.data = data

    @classmethod
    def load(cls, override: dict[str, Any] | None = None, path: Path = DEFAULT_FILE) -> Settings:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        if override:
            data = merge(data, override)
        return cls(data)

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted: str, value: Any) -> None:
        parts = dotted.split(".")
        node = self.data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    def to_json(self) -> str:
        return json.dumps(self.data, indent=2, ensure_ascii=False)


def merge(base: dict[str, Any], top: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in top.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def prompt_file(folder: Path, name: str) -> tuple[str, str]:
    """A versioned prompt (name like 'generator_v1'): its text and its version label."""
    path = folder / f"{name}.md"
    return path.read_text(encoding="utf-8"), name
