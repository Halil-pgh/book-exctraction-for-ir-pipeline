"""Splitting a book into sections (chunks) along its PDF bookmarks.

The bookmark depth is chosen per book: the shallowest depth whose sections are, at the page-weighted median,
at most MEDIAN_TARGET pages long (a chapter level gives ~40 pages, a section level ~8).
Sections that are not teaching text (exercises, answer keys, index...) are skipped by title.
A book without bookmarks is cut into windows of WINDOW pages.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

MEDIAN_TARGET = 15
MAX_PAGES = 25
SPLIT_PAGES = 12
WINDOW = 8
MIN_CHARS = 300

# "Chapter 3", "3.2", "A.1", "IV." in front of a title. Letters only as a single capital or a
# Roman numeral, so that a title's first word is never taken for a number.
_NUMBERING = re.compile(
    r"^\s*(?:"
    r"(?i:chapter|section|part|appendix|unit|lesson)\s+(?:\d+|[A-Z]|[IVXLC]+)(?:\.\d+)*[.:)]?"
    r"|\d+(?:\.\d+)*[.:)]?"
    r"|[A-Z](?:\.\d+)+[.:)]?"
    r"|(?:[A-Z]|[IVXLC]+)[.:)]"
    r")\s+"
)
# Titles of sections that are not teaching text. The whole title must be one of these
# (an "Additional Exercises: Primality" title too), so "Solutions and Colloids" is kept.
SKIP_TITLES = re.compile(
    r"(preface|foreword|contents|table of contents|index|bibliography|references|"
    r"answer key|answers|solutions|selected solutions|hints|hints and solutions|"
    r"(answers|solutions|hints)( and \w+)* to (selected |the )?(odd[- ]numbered )?(exercises|problems)|"
    r"((section|chapter|review|additional|challenge|conceptual|practice|selected|end[- ]of[- ]chapter|"
    r"self[- ]check|critical thinking|reading|sage|homework|discussion|test prep|study)\s+)*"
    r"(exercises|problems|questions)(\s+and\s+(exercises|problems|questions|solutions|answers))?|"
    r"key terms|key equations|key concepts|key concepts and summary|summary|chapter summary|"
    r"review|chapter review|sage|"
    r"practice test|glossary|outline|learning objectives|objectives|"
    r"acknowledg(e)?ments?|about (the )?authors?|about openstax|copyright|license|"
    r"gnu free documentation license|notes|further reading|suggested reading|"
    r"list of (figures|tables|symbols)|dedication|title page|cover|back matter|front matter|"
    r"contributors|historical notes)"
    r"(\s*[:\-\u2013\u2014].*)?",
    re.IGNORECASE,
)


def is_skipped_title(title: str) -> bool:
    return SKIP_TITLES.fullmatch(title.strip()) is not None


@dataclass
class Entry:
    depth: int
    title: str
    page: int  # 1-based
    chapter: str


@dataclass
class Chunk:
    chapter: str
    title: str
    start: int
    end: int
    method: str  # "bookmarks" (bookmarks) or "windows" (page windows)
    skipped: bool = False
    reason: str = ""


def clean_title(title: str) -> str:
    title = " ".join(title.split())
    return _NUMBERING.sub("", title).strip(" .:-")


def outline_entries(pdf: Path) -> list[Entry]:
    try:
        reader = PdfReader(str(pdf))
        outline = reader.outline
    except Exception:
        return []
    entries: list[Entry] = []

    def walk(items: list, depth: int, chapter: str) -> None:
        last_title = chapter
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1, last_title if depth == 0 else chapter)
                continue
            try:
                page = reader.get_destination_page_number(item) + 1
            except Exception:
                continue
            title = str(getattr(item, "title", "") or "").strip()
            if not title or page < 1:
                continue
            entries.append(Entry(depth, title, page, title if depth == 0 else chapter))
            last_title = title

    walk(outline, 0, "")
    return entries


def weighted_median(lengths: list[int]) -> float:
    """The section length the typical page sits in: many short front-matter entries do not
    pull it down the way they pull down a plain median."""
    total = sum(lengths)
    if total == 0:
        return 0.0
    seen = 0
    for length in sorted(lengths):
        seen += length
        if seen * 2 >= total:
            return float(length)
    return float(max(lengths))


def choose_depth(entries: list[Entry], pages: int) -> int:
    depths = sorted({e.depth for e in entries})
    for depth in depths:
        starts = sorted({e.page for e in entries if e.depth <= depth})
        lengths = [b - a for a, b in zip(starts, [*starts[1:], pages + 1], strict=True)]
        if lengths and weighted_median(lengths) <= MEDIAN_TARGET:
            return depth
    return depths[-1] if depths else 0


def chunks_from_outline(entries: list[Entry], pages: int) -> list[Chunk]:
    """One chunk per start page. Bookmarks that start on the same page (a chapter, its
    "Outline" and its "Introduction") become one chunk named after the last teaching title."""
    depth = choose_depth(entries, pages)
    chosen = [e for e in entries if e.depth <= depth and e.page <= pages]
    starts = sorted({e.page for e in chosen})
    chunks: list[Chunk] = []
    for i, start in enumerate(starts):
        group = [e for e in chosen if e.page == start]  # in bookmark order
        end = (starts[i + 1] - 1) if i + 1 < len(starts) else pages
        teaching = [e for e in group if not is_skipped_title(clean_title(e.title))]
        entry = teaching[-1] if teaching else group[-1]
        title = clean_title(entry.title)
        chapter = clean_title(entry.chapter) if entry.depth > 0 else title
        chunk = Chunk(chapter, title, start, max(start, end), "bookmarks")
        if not teaching:
            chunk.skipped, chunk.reason = True, f"title: {title}"
        chunks.extend(_split_long(chunk))
    return chunks


def _split_long(chunk: Chunk) -> list[Chunk]:
    length = chunk.end - chunk.start + 1
    if length <= MAX_PAGES or chunk.skipped:
        return [chunk]
    parts = []
    for start in range(chunk.start, chunk.end + 1, SPLIT_PAGES):
        end = min(start + SPLIT_PAGES - 1, chunk.end)
        parts.append(Chunk(chunk.chapter, chunk.title, start, end, chunk.method))
    return parts


def chunks_by_window(pages: int) -> list[Chunk]:
    return [
        Chunk("", "", start, min(start + WINDOW - 1, pages), "windows")
        for start in range(1, pages + 1, WINDOW)
    ]


def split_by_chars(chunk: Chunk, page_texts: list[str], max_chars: int) -> list[Chunk]:
    """Cut a chunk whose text is longer than max_chars into runs of whole pages."""
    parts: list[Chunk] = []
    start = chunk.start
    size = 0
    for page in range(chunk.start, chunk.end + 1):
        n = len(page_texts[page - 1]) if page - 1 < len(page_texts) else 0
        if size and size + n > max_chars:
            parts.append(Chunk(chunk.chapter, chunk.title, start, page - 1, chunk.method,
                               chunk.skipped, chunk.reason))  # fmt: skip
            start, size = page, 0
        size += n
    parts.append(Chunk(chunk.chapter, chunk.title, start, chunk.end, chunk.method, chunk.skipped,
                       chunk.reason))  # fmt: skip
    return parts


def chunk_text(page_texts: list[str], start: int, end: int) -> str:
    """The section's text with page markers, so the model can name its pages."""
    parts = []
    for page in range(start, end + 1):
        if page - 1 < len(page_texts):
            parts.append(f"[[p. {page}]]\n{page_texts[page - 1]}")
    return "\n\n".join(parts)
