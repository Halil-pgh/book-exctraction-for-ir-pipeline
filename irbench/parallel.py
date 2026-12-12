"""Running many model calls at once, with a stop when the subscription limit is reached."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from typing import Any, TypeVar

T = TypeVar("T")


class Stop(Exception):
    """Raised by a task to stop the whole step (such as a reached usage limit)."""


class Progress:
    def __init__(self, total: int, label: str, say: Callable[[str], None] = print, every: int = 0):
        self.total = total
        self.label = label
        self.say = say
        self.done = 0
        self.failed = 0
        self.every = every or max(1, total // 20)
        self._lock = threading.Lock()

    def tick(self, ok: bool = True) -> None:
        with self._lock:
            self.done += 1
            self.failed += 0 if ok else 1
            if self.done % self.every == 0 or self.done == self.total:
                failed = f", {self.failed} failed" if self.failed else ""
                self.say(f"  {self.label}: {self.done}/{self.total}{failed}")


def run_all(
    items: Iterable[T],
    work: Callable[[T], Any],
    jobs: int,
    progress: Progress | None = None,
) -> str | None:
    """Run ``work`` on every item, ``jobs`` at a time. A Stop ends it: the reason is returned
    and items not yet started are left for the next run. Other exceptions belong to ``work``."""
    items = list(items)
    stop_reason: str | None = None
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        pending: set[Future] = set()
        queue = iter(items)
        while True:
            while stop_reason is None and len(pending) < max(1, jobs):
                try:
                    item = next(queue)
                except StopIteration:
                    break
                pending.add(pool.submit(work, item))
            if not pending:
                break
            finished, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in finished:
                try:
                    ok = future.result()
                except Stop as exc:
                    stop_reason = str(exc)
                    ok = False
                if progress:
                    progress.tick(ok is not False)
    return stop_reason
