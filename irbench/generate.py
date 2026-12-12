"""Step generate: every usable chunk -> candidate concepts with L1/L2/L3 and a hidden reference.

One ``claude -p`` call per chunk (chunks are independent, so they run in parallel). The raw
answer of every chunk is kept in raw/generate/<chunk_id>.json; a chunk whose file is there is
not asked again. Candidates that fail the checks go to rejected.csv.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from irbench import checks, chunking
from irbench.config import SYSTEM_PROMPTS, prompt_file
from irbench.llm.claude import ClaudeCLI, ClaudeError
from irbench.parallel import Progress, Stop, run_all
from irbench.prepare import page_texts
from irbench.store import Study, now, write_json
from irbench.taxonomy import Taxonomy

STEP = "generate"


def schema(fields: list[str], most: int) -> dict[str, Any]:
    text = {"type": "string"}
    texts = {"type": "array", "items": {"type": "string"}}
    pages = {"type": "array", "items": {"type": "integer"}}
    concept = {
        "type": "object",
        "properties": {
            "field": {"type": "string", "enum": [*fields, "Other"]},
            "field_proposal": text,
            "topic": text,
            "subtopic": text,
            "concept": text,
            "L2": text,
            "L3": text,
            "L3_source_pages": pages,
            "L3_missing_value": {"type": "boolean"},
            "source_pages": pages,
            "main_idea": text,
            "expected_items_L2": texts,
            "expected_items_L3": texts,
            "fact_checks": texts,
            "must_not_show": texts,
            "blind_answer": text,
            "blind_distractors": texts,
            "is_static": {"type": "boolean"},
            "expected_steps": texts,
            "reason": text,
        },
        "required": ["field", "field_proposal", "topic", "subtopic", "concept", "L2", "L3",
                     "L3_source_pages", "L3_missing_value", "source_pages", "main_idea",
                     "expected_items_L2", "expected_items_L3", "fact_checks",
                     "must_not_show", "blind_answer", "blind_distractors",
                     "is_static", "expected_steps", "reason"],  # fmt: skip
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"concepts": {"type": "array", "items": concept, "maxItems": most}},
        "required": ["concepts"],
        "additionalProperties": False,
    }


def user_prompt(book: dict[str, str], chunk: dict[str, str], fields: list[str], most: int,
                text: str) -> str:  # fmt: skip
    field_lines = "\n".join(f"- {name}" for name in fields)
    author = f" ({book['author']})" if book.get("author") else ""
    return (
        f"Book: {book['title']}{author}\n"
        f"Chapter: {chunk['chapter_title'] or '(not given)'}\n"
        f"Section: {chunk['section_title'] or '(not given)'}\n"
        f"Pages: {chunk['page_start']}-{chunk['page_end']}\n"
        f"Concepts at most: {most}\n\n"
        f"Fields:\n{field_lines}\n\n"
        f"<text>\n{text}\n</text>\n"
    )


def generate(study: Study, say: Callable[[str], None] = print, only: list[str] | None = None) -> str | None:
    settings = study.settings
    taxonomy = Taxonomy.load()
    most = int(settings.get("generator.max_concepts_per_chunk", 5))
    version = settings.get("generator.system_prompt", "generator_v1")
    system, version = prompt_file(SYSTEM_PROMPTS, version)
    client = ClaudeCLI(
        model=settings.get("generator.model", ""),
        effort=settings.get("generator.effort", ""),
        timeout=float(settings.get("generator.timeout_s", 900)),
    )
    books = {b["book_id"]: b for b in study.table("books").read()}
    chunks = [c for c in study.table("chunks").read() if c["skipped"] != "true"]
    if only:
        chunks = [c for c in chunks if c["chunk_id"] in only]
    todo = [c for c in chunks if not study.raw_done(STEP, c["chunk_id"])]
    say(f"generate: {len(chunks)} chunks, {len(chunks) - len(todo)} done, {len(todo)} to do"
        f" (model {client.model or 'default'}, {version})")  # fmt: skip
    if not todo:
        return None
    texts: dict[str, list[str]] = {}
    for bid in {c["book_id"] for c in todo}:
        texts[bid] = page_texts(study, bid)
    schema_doc = schema(taxonomy.fields, most)

    def work(chunk: dict[str, str]) -> bool:
        cid = chunk["chunk_id"]
        pages = texts[chunk["book_id"]]
        start, end = int(chunk["page_start"]), int(chunk["page_end"])
        text = chunking.chunk_text(pages, start, end)
        prompt = user_prompt(books[chunk["book_id"]], chunk, taxonomy.fields, most, text)
        try:
            answer = client.json(system, prompt, schema_doc)
        except ClaudeError as exc:
            study.error(STEP, cid, str(exc))
            if exc.limit:
                raise Stop(f"claude -p limit: {exc}") from None
            write_json(study.raw(STEP, cid), {"ok": False, "chunk_id": cid, "error": str(exc),
                                               "date": now()})  # fmt: skip
            return False
        items = answer.data.get("concepts", []) if isinstance(answer.data, dict) else []
        grams = checks.ngrams(text)
        candidates, rejected = [], []
        for k, item in enumerate(items[:most], start=1):
            candidate_id = f"{cid}-{k}"
            problems = checks.check(item, taxonomy.fields, text, grams, (start, end))
            l3_pages = [p for p in item.get("L3_source_pages", []) if isinstance(p, int)]
            l3_source = "\n".join(pages[p - 1] for p in l3_pages if 0 < p <= len(pages))
            candidate = {
                "candidate_id": candidate_id,
                "chunk_id": cid,
                "book_id": chunk["book_id"],
                **item,
                "L1": checks.l1_prompt(item.get("concept", "")),
                "numbers_not_in_text": checks.missing_numbers(item.get("L3", ""), l3_source or text),
                "problems": problems,
                "accepted": not problems,
            }
            candidates.append(candidate)
            if problems:
                rejected.append({"candidate_id": candidate_id, "chunk_id": cid, "concept": item.get("concept", ""),
                                 "problems": problems, "date": now()})  # fmt: skip
        write_json(study.raw(STEP, cid), {
            "ok": True,
            "chunk_id": cid,
            "model": client.model,
            "effort": client.effort,
            "system_prompt_version": version,
            "taxonomy_version": taxonomy.version,
            "date": now(),
            "cost_usd": answer.cost_usd,
            "usage": answer.usage,
            "candidates": candidates,
        })  # fmt: skip
        study.table("rejected").append(rejected)
        return True

    stop = run_all(todo, work, int(settings.get("generator.jobs", 4)), Progress(len(todo), "generate", say))
    if stop:
        say(f"generate stopped: {stop}. The same command resumes later.")
    return stop
