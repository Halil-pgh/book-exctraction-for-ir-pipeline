"""Step select: the optional upper limit (--max-concepts) applied, then the L3 numbers checked.

Selection is stratified: every (field, topic) group keeps at least one concept, the rest is
shared in proportion to group sizes, and inside a group concepts are spread over its
sections. With fewer places than groups, groups are taken in turn across fields.
The same limit and seed always give the same selection (selection.json).

L3 numbers: pdftotext loses inline formulas, so an L3 whose numbers are not all found in the
text of its pages (or which the generator marked as missing a value) is checked against the
pictures of those pages by ``claude -p``, which may correct it. Result per concept in
raw/numbers/<concept_id>.json; status is one of: text (all numbers found in the text),
image (right on the page images), corrected (corrected from the page images), unverified,
no_numbers (L3 has no numbers).
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from irbench import checks, pdftext
from irbench.concepts import concepts, write_tables
from irbench.llm.claude import ClaudeCLI, ClaudeError
from irbench.parallel import Progress, Stop, run_all
from irbench.store import Study, now, write_json

STEP_NUMBERS = "numbers"
MAX_PAGES = 3

SYSTEM_NUMBERS = """You check a student's request (L3) against pictures of the textbook pages it
was written from. The request was written from text extracted by pdftotext, which often loses
inline formulas, exponents and symbols, so its numbers may be wrong or missing.
Compare every value in the request (and in the list of expected items) with the example on the
pages. If they agree, say so. If not, correct them: change only the values (and the words
right around them), keep everything else as it is, never add the book's final answer to the
request. If the pages do not show the example at all, say that it could not be verified.
Answer in JSON."""

SCHEMA_NUMBERS = {
    "type": "object",
    "properties": {
        "example_on_pages": {"type": "boolean", "description": "the example is on these pages"},
        "numbers_right": {"type": "boolean", "description": "every value of L3 agrees with the pages"},
        "L3": {"type": "string", "description": "L3, corrected if needed (else unchanged)"},
        "expected_items_L3": {"type": "array", "items": {"type": "string"}},
        "corrections": {"type": "array", "items": {"type": "string"}, "description": "what was changed"},
    },
    "required": ["example_on_pages", "numbers_right", "L3", "expected_items_L3", "corrections"],
    "additionalProperties": False,
}


def choose(rows: list[dict[str, Any]], limit: int | None, seed: int) -> list[str]:
    """concept_ids of the selection, stratified by (field, topic) and spread over subtopic."""
    if limit is None or limit >= len(rows):
        return [r["concept_id"] for r in rows]
    rng = random.Random(seed)
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["field"], row["topic"])].append(row)
    for key in groups:
        groups[key] = _spread(groups[key], rng)
    keys = sorted(groups)
    rng.shuffle(keys)
    if limit < len(keys):
        by_field: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for key in keys:
            by_field[key[0]].append(key)
        fields = sorted(by_field, key=lambda f: (-len(by_field[f]), f))
        picked: list[str] = []
        while len(picked) < limit:
            for field in fields:
                if by_field[field] and len(picked) < limit:
                    picked.append(groups[by_field[field].pop(0)][0]["concept_id"])
        return picked
    share = {key: 1 for key in keys}
    rest = limit - len(keys)
    spare = {key: len(groups[key]) - 1 for key in keys}
    total_spare = sum(spare.values())
    if rest > 0 and total_spare > 0:
        exact = {key: rest * spare[key] / total_spare for key in keys}
        for key in keys:
            share[key] += min(spare[key], int(exact[key]))
        left = limit - sum(share.values())
        by_fraction = sorted(keys, key=lambda k: -(exact[k] - int(exact[k])))
        while left > 0:
            moved = False
            for key in by_fraction:
                if left and share[key] < len(groups[key]):
                    share[key] += 1
                    left -= 1
                    moved = True
            if not moved:
                break
    return [row["concept_id"] for key in keys for row in groups[key][: share[key]]]


def _spread(rows: list[dict[str, Any]], rng: random.Random) -> list[dict[str, Any]]:
    """Round-robin over sections, so the first n of a group cover as many sections as possible."""
    by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_section[row["subtopic"]].append(row)
    sections = sorted(by_section)
    rng.shuffle(sections)
    for name in sections:
        rng.shuffle(by_section[name])
    out = []
    while any(by_section.values()):
        for name in sections:
            if by_section[name]:
                out.append(by_section[name].pop(0))
    return out


def select(study: Study, limit: int | None, say: Callable[[str], None] = print) -> list[str]:
    limit = int(limit) if limit else None  # TOML has no null: false / 0 mean "no limit"
    rows = concepts(study)
    if not rows:
        say("select: no concepts")
        return []
    seed = int(study.settings.get("evaluation.seed", 7))
    chosen = choose(rows, limit, seed)
    write_json(study.path("selection.json"), {"max_concepts": limit, "seed": seed, "concept_count": len(rows),
                                          "selected_ids": chosen, "date": now()})  # fmt: skip
    write_tables(study)
    say(f"select: {len(chosen)} of {len(rows)} concepts selected"
        + (f" (limit {limit})" if limit is not None else " (no limit)"))  # fmt: skip
    return chosen


def verify_numbers(study: Study, say: Callable[[str], None] = print) -> str | None:
    rows = [r for r in concepts(study) if r["selected"] and not study.raw_done(STEP_NUMBERS, r["concept_id"])]
    books = {b["book_id"]: b for b in study.table("books").read()}
    client = ClaudeCLI(model=study.settings.get("numbers.model", study.settings.get("generator.model", "")),
                       timeout=float(study.settings.get("generator.timeout_s", 900)))  # fmt: skip
    from irbench.prepare import page_texts

    texts: dict[str, list[str]] = {}
    need_images = []
    for row in rows:
        kid = row["concept_id"]
        l3_numbers = checks.numbers(row["L3"])
        if not l3_numbers:
            write_json(study.raw(STEP_NUMBERS, kid), {"ok": True, "status": "no_numbers", "date": now()})
            continue
        if not row["L3_missing_value"] and not row["numbers_not_in_text"]:
            write_json(study.raw(STEP_NUMBERS, kid), {"ok": True, "status": "text", "date": now()})
            continue
        need_images.append(row)
    say(f"L3 numbers: {len(rows)} concepts, {len(need_images)} to check on page images")

    def work(row: dict[str, Any]) -> bool:
        kid = row["concept_id"]
        pdf = Path(books[row["book_id"]]["source_path"])
        pages = sorted({p for p in row["L3_source_pages"] if isinstance(p, int)})[:MAX_PAGES]
        if not pdf.exists() or not pages:
            write_json(study.raw(STEP_NUMBERS, kid), {"ok": True, "status": "unverified",
                                                      "why": "no PDF or no pages", "date": now()})  # fmt: skip
            return True
        images = pdftext.render_pages(pdf, pages, study.path("raw", "page_images", row["book_id"]))
        prompt = (f"Pages {', '.join(map(str, pages))} are attached.\n\nL3 request:\n{row['L3']}\n\n"
                  "Expected items for L3:\n" + "\n".join(f"- {x}" for x in row["expected_items_L3"]))  # fmt: skip
        try:
            answer = client.json_with_images(SYSTEM_NUMBERS, prompt, images, SCHEMA_NUMBERS)
        except ClaudeError as exc:
            if exc.limit:
                raise Stop(f"claude -p limit: {exc}") from None
            study.error(STEP_NUMBERS, kid, str(exc))
            return False
        data = answer.data
        result: dict[str, Any] = {"ok": True, "model": client.model, "date": now(), "pages": pages,
                                  "cost_usd": answer.cost_usd, "answer": data}  # fmt: skip
        if not data.get("example_on_pages"):
            result["status"] = "unverified"
        elif data.get("numbers_right"):
            result["status"] = "image"
        else:
            fixed = str(data.get("L3", "")).strip()
            book_pages = _texts(texts, study, row["book_id"], page_texts)
            text = "\n".join(book_pages[p - 1] for p in pages if p <= len(book_pages))
            problems = _l3_problems(fixed, text)
            if fixed and not problems:
                result["status"] = "corrected"
                result["L3_corrected"] = fixed
                result["expected_items_L3_corrected"] = data.get("expected_items_L3") or row["expected_items_L3"]
            else:
                result["status"] = "unverified"
                result["why"] = "; ".join(problems) or "empty correction"
        write_json(study.raw(STEP_NUMBERS, kid), result)
        return True

    stop = run_all(need_images, work, int(study.settings.get("generator.jobs", 4)),
                   Progress(len(need_images), "L3 numbers", say) if need_images else None)  # fmt: skip
    write_tables(study)
    if stop:
        say(f"L3 number check stopped: {stop}")
    return stop


def _texts(cache, study, book_id, loader):
    if book_id not in cache:
        cache[book_id] = loader(study, book_id)
    return cache[book_id]


def _l3_problems(l3: str, source: str) -> list[str]:
    problems = []
    low, high = checks.WORDS["L3"]
    if not low <= checks.words(l3) <= high:
        problems.append("corrected L3 has the wrong length")
    run = checks.copied_run(l3, checks.ngrams(source))
    if run:
        problems.append(f"corrected L3 copies the book: {run!r}")
    return problems
