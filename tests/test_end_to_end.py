"""The whole chain on made-up data: fake claude, fake irpipe, fake OpenRouter.

Generation itself (one real claude -p call per chunk) is replaced by writing its raw answer
the way the step writes it; everything after it runs as in a real study.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from irbench import checks
from irbench.store import Study, read_jsonl, write_json, write_jsonl

BOOK = "abcdef123456"


def concept(n: int, concept: str, field: str, topic: str, alt: str, l3: str) -> dict:
    item = {
        "candidate_id": f"{BOOK[:6]}-c0001-{n}", "chunk_id": f"{BOOK[:6]}-c0001", "book_id": BOOK,
        "field": field, "field_proposal": "", "topic": topic, "subtopic": alt, "concept": concept,
        "L2": f"I keep mixing up what changes and what stays the same in {concept}, can you explain the idea to me?",
        "L3": l3, "L3_source_pages": [1], "L3_missing_value": False, "source_pages": [1, 2],
        "main_idea": f"The idea of {concept}.", "expected_items_L2": ["item one", "item two"],
        "expected_items_L3": ["value one", "value two", "the result"], "fact_checks": ["fact one", "fact two"],
        "must_not_show": ["mistake one"], "blind_answer": f"RIGHT {concept}",
        "blind_distractors": ["Beats", "Resonance", "Interference"], "is_static": True,
        "expected_steps": [], "reason": "test",
    }  # fmt: skip
    item["L1"] = checks.l1_prompt(concept)
    item["numbers_not_in_text"] = []
    item["problems"] = []
    item["accepted"] = True
    return item


@pytest.fixture
def prepared(study: Study, fake_claude, fake_irpipe, openrouter_server) -> Study:
    study = Study.create(study.root, {
        "irpipe": {"folder": str(fake_irpipe), "timeout_s": 60},
        "openrouter": {"url": openrouter_server.url, "jobs": 2},
        "run": {"aspect": ["9:16", "16:9"], "jobs": 2},
        "embedding": {"duplicate_threshold": 0.995},
        "evaluation": {"judge_validation_sample": 2, "consistency_sample": 1, "bias_sample": 2},
    })  # fmt: skip
    study.table("books").append([{"book_id": BOOK, "title": "Test Physics", "pages": 2,
                                  "source_path": "/nonexistent.pdf", "has_text": True}])  # fmt: skip
    study.table("chunks").append([{"chunk_id": f"{BOOK[:6]}-c0001", "book_id": BOOK, "chapter_title": "Sound",
                                   "section_title": "The Doppler Effect", "page_start": 1, "page_end": 2,
                                   "chars": 1000, "method": "bookmarks", "skipped": False}])  # fmt: skip
    write_jsonl(study.path("text", f"{BOOK}.jsonl"), [
        {"book_id": BOOK, "page_no": 1, "text": "A horn of 150 Hz moves at 35 m/s.", "is_empty": False},
        {"book_id": BOOK, "page_no": 2, "text": "More text.", "is_empty": False}])  # fmt: skip
    items = [
        concept(1, "the Doppler effect", "Physics: Waves and Optics", "Sound", "The Doppler Effect",
                "A train horn of 150 Hz moves at 35 m/s through air where sound travels at 340 m/s. What does a person "
                "standing by the track hear as it comes closer and after it goes past, and why are they different?"),
        concept(2, "the Doppler effect", "Physics: Waves and Optics", "Sound", "The Doppler Effect",
                "A train horn of 150 Hz moves at 35 m/s through air where sound travels at 340 m/s. What does a person "
                "standing by the track hear as it comes closer and after it goes past, and why are they different?"),
        concept(3, "related rates", "Calculus", "Applications of Derivatives", "Related Rates",
                "A spherical balloon is filled with air at a rate of 2 cubic centimeters per second. How fast is its "
                "radius growing at the moment the radius is 3 centimeters, and why does the rate depend on the size?"),
        concept(4, "FAIL concept", "Calculus", "Limits", "Limits",
                "This one makes the fake pipeline fail on purpose, so the error path of the run step is covered by "
                "the test as well, with its numbers 1 and 2 and some extra words to be long enough here."),
    ]  # fmt: skip
    write_json(study.raw("generate", f"{BOOK[:6]}-c0001"), {"ok": True, "chunk_id": f"{BOOK[:6]}-c0001", "model": "test",
                                                        "system_prompt_version": "generator_v1", "date": "now",
                                                        "cost_usd": 0.01, "candidates": items})  # fmt: skip
    return study


def test_whole_chain(prepared: Study):
    from irbench.audit import audit, second_references
    from irbench.dedup import dedup
    from irbench.evaluate import evaluate
    from irbench.naming import join_names
    from irbench.probe import probe
    from irbench.report import add_human, write_report
    from irbench.run import run
    from irbench.select import select, verify_numbers
    from irbench.validate import validate

    study = prepared
    say = lambda text: None  # noqa: E731
    assert dedup(study, say) is None
    concepts = study.table("concepts").read()
    # the exact repeat (2) reaches the model; the fake claude says "not a duplicate", so 4 stay
    assert len(concepts) == 4
    join_names(study, say)
    assert {r["kind"] for r in study.table("name_mapping").read()} == {"topic", "subtopic"}
    chosen = select(study, 3, say)
    assert len(chosen) == 3
    assert verify_numbers(study, say) is None
    prompts = study.table("prompts").read()
    assert len(prompts) == 9 and {p["level"] for p in prompts} == {"L1", "L2", "L3"}
    assert all(p["prompt"] for p in prompts)
    assert {p["generator_model"] for p in prompts} == {"test"}
    refs = read_jsonl(study.path("references.jsonl"))
    assert len(refs) == 3 and "expected_items" in refs[0]
    audit(study, say)
    assert all(r["fact_check"] == "consistent" for r in study.table("concepts").read() if r["selected"] == "true")
    probe(study, say)
    second_references(study, say)
    assert len(read_jsonl(study.path("references_second.jsonl"))) == 2
    assert run(study, say) is None
    images = study.table("images").read()
    assert len(images) == 18
    statuses = {i["status"] for i in images}
    assert "ok" in statuses
    ok = [i for i in images if i["status"] == "ok"]
    assert all((study.root / i["file_path"]).exists() for i in ok)
    assert all(i["pipeline_label"].startswith("irpipe@no-git|toml:") for i in images)
    # nothing of the pipeline's own files is kept
    assert not list(study.root.rglob("lesson_plan.json"))
    # a second run does nothing new
    run(study, say)
    assert len(study.table("images").read()) == 18
    evaluate(study, say)
    scores = {}
    for row in study.table("scores").read():
        scores.setdefault(row["image_id"], {})[row["measure"]] = row["value"]
    judged = [s for s in scores.values() if s.get("passed") in ("0", "1")]
    assert judged and any(s["passed"] == "1" for s in judged)
    validate(study, say)
    trials = study.table("judge_validation").read()
    assert {t["kind"] for t in trials} >= {"mirror", "cover", "mismatch"}
    page = write_report(study, say)
    text = page.read_text(encoding="utf-8")
    assert "Concept coverage" in text and "Judge validation" in text
    assert "Prompt writer (generator model)" in text and "Selected concepts by prompt writer" in text
    assert "prompts written by test" in "".join(
        f.read_text(encoding="utf-8") for f in study.path("report", "gallery").glob("*.html"))
    assert "generator_model" not in (study.path("report", "review.html")).read_text(encoding="utf-8")
    assert (study.path("report", "review.html")).exists()
    review = study.root / "human.csv.in"
    with review.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["image_id", "reviewer", "verdict", "note", "date"])
        writer.writerow([ok[0]["image_id"], "reviewer1", "pass", "", "2026-12-12"])
    assert add_human(study, review) == 1
    write_report(study, say)
    assert "Human review" in page.read_text(encoding="utf-8")


def test_openrouter_retries_after_429(openrouter_server):
    from irbench.llm.openrouter import OpenRouter

    openrouter_server.fail_first = 1
    client = OpenRouter("k", "m", url=openrouter_server.url, retries=2)
    import irbench.llm.openrouter as module

    module.time.sleep = lambda s: None
    reply = client.json("You compare two pictures", "x")
    assert reply.data == {"reason": "first is better", "winner": "A"}
    assert len(openrouter_server.requests) == 2


def test_irpipe_adapter_command(fake_irpipe, tmp_path):
    from irbench.adapters.irpipe import IrpipeAdapter

    adapter = IrpipeAdapter(fake_irpipe)
    args = adapter.arguments("I don't understand limits.", "9:16", tmp_path / "out")
    assert args[1:4] == ["lesson", "I don't understand limits.", "--frames"]
    assert "--platform" not in args and args[args.index("--lang") + 1] == "en"
    result = adapter.make("I don't understand limits.", "16:9", tmp_path)
    assert result.status == "ok" and len(result.images) == 1 and result.cost_usd == 0.03
    failed = adapter.make("FAIL", "16:9", tmp_path / "f")
    assert failed.status == "error" and failed.exit_code == 2


def test_cli_parses(tmp_path):
    from irbench.cli import parser

    args = parser().parse_args(["start", "--folder", str(tmp_path), "--max-concepts", "100", "--aspect", "9:16"])
    assert args.max_concepts == 100 and args.aspect == ["9:16"]
    args = parser().parse_args(["select", "--study", "x", "--all"])
    assert args.all and not hasattr(args, "max_concepts")


def test_prepare_real_pdf(study: Study):
    pdf = Path(__file__).resolve().parent.parent / "books" / "pdf" / "B30_chasnov-mathematical-biology.pdf"
    if not pdf.exists():
        pytest.skip("test book not found")
    from irbench.prepare import prepare

    prepare(study, [pdf], lambda text: None)
    chunks = study.table("chunks").read()
    assert chunks and all(c["method"] == "bookmarks" for c in chunks)
    assert json.loads(study.path("text", f"{chunks[0]['book_id']}.jsonl").read_text().splitlines()[0])["page_no"] == 1
