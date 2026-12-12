"""An adapter gives a prompt to a measured system and brings back its pictures.

The prompt set does not change between systems; each system gets a small adapter. A video
pipeline later gets its own adapter (artifacts of kind 'video').
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class Result:
    status: str  # ok | error | timeout | no_image | deferred (limit: try again later)
    images: list[Path] = field(default_factory=list)  # in the system's own order
    seconds: float = 0.0
    exit_code: int | None = None
    message: str = ""
    cost_usd: float | None = None


class Adapter(Protocol):
    name: str

    def label(self) -> str:
        """pipeline_label: what exactly was measured (version, settings, models)."""

    def parameters(self) -> dict:
        """The run's fixed parameters, written to runs.csv."""

    def make(self, prompt: str, aspect: str, workdir: Path) -> Result:
        """Run the system on one prompt; pictures are left in (or under) workdir."""
