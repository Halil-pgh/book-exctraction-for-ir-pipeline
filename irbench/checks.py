"""Checks on a generated concept before it enters a table.

These are not a quality filter: they stop broken rows (missing fields, copied book text,
picture instructions, references to the book). A concept that fails one is kept in
rejected.csv with the reasons.
"""

from __future__ import annotations

import re
from typing import Any

NGRAM = 8
L1_TEMPLATE = "I don't understand {concept}."
WORDS = {"concept": (1, 9), "L2": (10, 40), "L3": (30, 115)}

_TOKEN = re.compile(r"[a-z0-9]+")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])")
_BOOK_REFERENCE = re.compile(
    r"\b(my|the|this|our) (text)?books?\b|\btextbook\b|\b(example|figure|fig\.|table|section|"
    r"chapter|exercise|problem|page|equation|eq\.)\s*\(?\d|\bas shown (above|below)\b|"
    r"\bthe (section|chapter|passage|reading)\b|\bin the text\b",
    re.IGNORECASE,
)
_PICTURE_ORDER = re.compile(
    r"\bmanim\b|\baspect ratio\b|\binfographic\b|\bvideo\b|\banimation\b|\banimated\b|"
    r"\bdraw me\b|\bmake (me )?an? (picture|image|illustration|diagram)\b|"
    r"\buse (the )?colou?rs?\b|\bin (red|blue|green|yellow|black and white)\b",
    re.IGNORECASE,
)

REQUIRED_TEXT = ["field", "topic", "subtopic", "concept", "L2", "L3", "main_idea", "blind_answer",
                 "reason"]  # fmt: skip
REQUIRED_LISTS = {"expected_items_L2": 2, "expected_items_L3": 3, "fact_checks": 2,
                  "must_not_show": 1, "blind_distractors": 3, "L3_source_pages": 1}  # fmt: skip


def words(text: str) -> int:
    return len(text.split())


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def word_tokens(text: str) -> list[str]:
    """Words only: an example's numbers must stay the book's, so they do not count as copying."""
    return [t for t in tokens(text) if not t.isdigit()]


def ngrams(text: str, n: int = NGRAM) -> set[tuple[str, ...]]:
    toks = word_tokens(text)
    return {tuple(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def copied_run(text: str, source_grams: set[tuple[str, ...]]) -> str | None:
    """The first run of NGRAM words that the text shares with the source, if any."""
    toks = word_tokens(text)
    for i in range(len(toks) - NGRAM + 1):
        gram = tuple(toks[i : i + NGRAM])
        if gram in source_grams:
            return " ".join(gram)
    return None


def numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in _NUMBER.findall(text)]


def missing_numbers(l3: str, source: str) -> list[str]:
    """Numbers of L3 that the source text does not contain as a number."""
    have = set(numbers(source))
    return [n for n in dict.fromkeys(numbers(l3)) if n not in have]


def l1_prompt(concept: str) -> str:
    concept = concept.strip().rstrip(".?!")
    return L1_TEMPLATE.format(concept=concept)


def check(
    item: dict[str, Any],
    fields: list[str],
    source_text: str,
    source_grams: set[tuple[str, ...]],
    pages: tuple[int, int],
) -> list[str]:
    """Problems of one generated concept; empty when it may go into the tables."""
    problems: list[str] = []
    for key in REQUIRED_TEXT:
        if not str(item.get(key, "")).strip():
            problems.append(f"empty field: {key}")
    for key, least in REQUIRED_LISTS.items():
        value = item.get(key)
        if not isinstance(value, list) or len([v for v in value if str(v).strip()]) < least:
            problems.append(f"{key}: needs at least {least} items")
    if problems:
        return problems
    field = item["field"]
    if field != "Other" and field not in fields:
        problems.append(f"field not in the list: {field}")
    if field == "Other" and not str(item.get("field_proposal", "")).strip():
        problems.append("field is Other but no field_proposal")
    for key, (low, high) in WORDS.items():
        n = words(item[key])
        if not low <= n <= high:
            problems.append(f"{key} is {n} words (expected {low}-{high})")
    for key in ("concept", "L2"):
        if re.search(r"\d", item[key]):
            problems.append(f"{key} has a digit (numbers belong only in L3)")
    for key in ("concept", "L2", "L3"):
        if _BOOK_REFERENCE.search(item[key]):
            problems.append(f"{key} refers to the book: {_BOOK_REFERENCE.search(item[key]).group(0)!r}")
        if _PICTURE_ORDER.search(item[key]):
            problems.append(f"{key} gives picture/format orders: {_PICTURE_ORDER.search(item[key]).group(0)!r}")
        run = copied_run(item[key], source_grams) if key != "concept" else None  # a name may be the book's
        if run:
            problems.append(f"{key} copies the book ({NGRAM} words): {run!r}")
    right = item["blind_answer"].strip().lower()
    distractors = [str(d).strip().lower() for d in item["blind_distractors"]]
    if right in distractors or len(set(distractors)) < 3:
        problems.append("distractors contain the right answer or repeat each other")
    first, last = pages
    for page in item["L3_source_pages"]:
        if not isinstance(page, int) or not first <= page <= last:
            problems.append(f"L3 source page outside the chunk: {page}")
            break
    if not item.get("is_static") and not item.get("expected_steps"):
        problems.append("not static but no expected_steps")
    return problems
