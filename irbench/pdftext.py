"""Text out of a PDF, page by page, with running heads, footers and page numbers removed.

pdftotext (poppler) does the extraction. Inline formulas are often lost (OpenStax books draw
them as MathML), which is why L3 numbers are checked against page pictures later.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from pathlib import Path

_DIGITS = re.compile(r"\d+")
_SPACES = re.compile(r"\s+")
_PAGE_NUMBER = re.compile(r"^\s*(page\s+)?\d{1,4}\s*$", re.IGNORECASE)
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
EDGE_LINES = 3  # lines at the top and bottom of a page where heads and footers sit


class PdfError(RuntimeError):
    pass


def extract_pages(pdf: Path, timeout: float = 600) -> list[str]:
    """The text of every page, in order (page 1 first)."""
    done = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", str(pdf), "-"],
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if done.returncode != 0:
        raise PdfError(done.stderr.decode("utf-8", "replace").strip()[:300] or "pdftotext failed")
    text = done.stdout.decode("utf-8", "replace")
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def page_count(pdf: Path) -> int:
    info = pdf_info(pdf)
    try:
        return int(info.get("Pages", "0"))
    except ValueError:
        return 0


def pdf_info(pdf: Path) -> dict[str, str]:
    done = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=False)
    info: dict[str, str] = {}
    for line in done.stdout.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            info[key.strip()] = value.strip()
    return info


def _norm(line: str) -> str:
    return _SPACES.sub(" ", _DIGITS.sub("#", line.strip().lower()))


def clean_pages(pages: list[str]) -> list[str]:
    """Remove lines that repeat on many pages near the edges (heads, footers) and page numbers."""
    split = [[ln.rstrip() for ln in page.splitlines() if ln.strip()] for page in pages]
    edge_counts: Counter[str] = Counter()
    for lines in split:
        seen = {_norm(ln) for ln in lines[:EDGE_LINES] + lines[-EDGE_LINES:]}
        edge_counts.update(seen)
    threshold = max(3, int(0.15 * len(pages)))
    boiler = {line for line, count in edge_counts.items() if count >= threshold and len(line) < 100}
    cleaned = []
    for lines in split:
        keep = []
        last = len(lines) - 1
        for i, line in enumerate(lines):
            at_edge = i < EDGE_LINES or i > last - EDGE_LINES
            if _norm(line) in boiler:
                continue
            if at_edge and _PAGE_NUMBER.match(line):
                continue
            keep.append(line)
        text = "\n".join(keep)
        cleaned.append(_HYPHEN_BREAK.sub(r"\1\2", text))
    return cleaned


def render_pages(pdf: Path, pages: list[int], folder: Path, dpi: int = 110) -> list[Path]:
    """PNG pictures of the given pages (1-based), for a model to read numbers off them."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for page in pages:
        prefix = folder / f"s{page:05d}"
        subprocess.run(
            ["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-png",
             "-singlefile", str(pdf), str(prefix)],
            capture_output=True,
            check=False,
            timeout=120,
        )  # fmt: skip
        png = prefix.with_suffix(".png")
        if png.exists():
            out.append(png)
    return out
