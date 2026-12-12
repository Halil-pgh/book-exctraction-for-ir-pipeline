"""Second-family checks of the hidden references (OpenRouter, Qwen by default).

fact-check  the facts of every selected concept's reference are checked by another model family;
            disagreements go to fact_check.csv and the concept is labelled (not removed).
bias        for a random sample (100 by default) the reference is written a second time by the
            other family, from the same book text and the same requests: references_second.jsonl.
            The judge later scores those pictures against both references (bias measure).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

from irbench import chunking
from irbench.concepts import concepts, write_tables
from irbench.llm.clients import openrouter
from irbench.llm.openrouter import OpenRouterError
from irbench.parallel import Progress, run_all
from irbench.prepare import page_texts
from irbench.store import Study, now, read_json, write_json, write_jsonl

STEP_AUDIT = "fact_check"
STEP_BIAS = "bias"

SYSTEM_AUDIT = """You are a careful STEM teacher checking the answer key of a benchmark.
You get a concept, a student's request about one example, and statements. For each statement
decide whether it is scientifically true: "true", "false" or "unsure"
(you cannot tell). Give a one-sentence reason first.
Answer with one JSON object:
{"verdicts": [{"no": "<the statement's label>", "reason": "...", "verdict": "true|false|unsure"}]}"""

SYSTEM_BIAS = """You write the answer key of a benchmark item. A student asked two questions
(L2, L3) about one concept from a textbook section, given below. A system will answer them with
one teaching picture, and a judge will check the picture against your key.
Write, from the book's text, as JSON:
{"main_idea": "the core idea in 1-2 sentences",
 "expected_items_L2": ["2-4 short items a good picture for L2 must show"],
 "expected_items_L3": ["3-6 short items a good picture for L3 must show, with the values and the result"],
 "fact_checks": ["2-4 true statements a picture could get wrong"],
 "must_not_show": ["1-3 mistakes a picture must not show"],
 "blind_answer": "the concept's name as an answer option",
 "blind_distractors": ["3 other concepts of the same field a weak picture could be mistaken for"]}
Every item must be checkable by looking at a picture (yes or no)."""


def _statements(row: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """(label, kind, statement, expected verdict)."""
    out = [("A1", "main_idea", row["main_idea"], "true")]
    out += [(f"F{i}", "fact", s, "true") for i, s in enumerate(row["fact_checks"], 1)]
    out += [(f"M{i}", "must_not", s, "false") for i, s in enumerate(row["must_not_show"], 1)]
    items = "; ".join(row["expected_items_L3"])
    out.append(("S1", "L3_result", f"For the student's L3 example, these items are correct (values and result): {items}",
                "true"))  # fmt: skip
    return out


def audit(study: Study, say: Callable[[str], None] = print) -> None:
    client = openrouter(study.settings, "openrouter.text_model")
    rows = [r for r in concepts(study) if r["selected"] and not study.raw_done(STEP_AUDIT, r["concept_id"])]
    say(f"fact-check: {len(rows)} concepts ({client.model})")

    def work(row: dict[str, Any]) -> bool:
        kid = row["concept_id"]
        statements = _statements(row)
        prompt = (f"Concept: {row['concept']} ({row['field']})\nStudent's L3 request: {row['L3']}\n\nStatements:\n"
                  + "\n".join(f"{label}. [{kind}] {text}" for label, kind, text, _ in statements))  # fmt: skip
        try:
            reply = client.json(SYSTEM_AUDIT, prompt)
        except OpenRouterError as exc:
            study.error(STEP_AUDIT, kid, str(exc))
            return False
        verdicts = {str(v.get("no", "")).strip(): v for v in (reply.data or {}).get("verdicts", []) if isinstance(v, dict)}
        found, rows_out = 0, []
        unsure = 0
        for label, kind, text, expected in statements:
            verdict = verdicts.get(label, {})
            decision = str(verdict.get("verdict", "")).strip().lower()
            if decision == "unsure" or decision not in ("true", "false"):
                unsure += 1
                decision = decision or "no_answer"
            elif decision != expected:
                found += 1
            else:
                continue
            rows_out.append({"concept_id": kid, "kind": kind, "statement": text, "verdict": decision,
                             "reason": verdict.get("reason", ""), "model": reply.model, "date": now()})  # fmt: skip
        summary = "consistent" if not found and not unsure else (f"disagree:{found}" if found else "") + (
            f"{';' if found else ''}unsure:{unsure}" if unsure else "")
        write_json(study.raw(STEP_AUDIT, kid), {"ok": True, "summary": summary, "model": reply.model,
                                                "cost_usd": reply.cost_usd, "verdicts": verdicts,
                                                "rows": rows_out, "date": now()})  # fmt: skip
        return True

    run_all(rows, work, int(study.settings.get("openrouter.jobs", 8)), Progress(len(rows), "fact-check", say) if rows else None)
    _write_audit_table(study)
    write_tables(study)


def _write_audit_table(study: Study) -> None:
    folder = study.path("raw", STEP_AUDIT)
    rows = []
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        data = read_json(path)
        if data.get("ok"):
            rows += data.get("rows", [])
    study.table("fact_check").write(rows)


def bias_sample(study: Study) -> list[str]:
    rows = [r for r in concepts(study) if r["selected"]]
    n = int(study.settings.get("evaluation.bias_sample", 100))
    rng = random.Random(int(study.settings.get("evaluation.seed", 7)))
    ids = sorted(r["concept_id"] for r in rows)
    rng.shuffle(ids)
    return sorted(ids[:n])


def second_references(study: Study, say: Callable[[str], None] = print) -> None:
    client = openrouter(study.settings, "openrouter.text_model", max_tokens=3000)
    sample = set(bias_sample(study))
    rows = [r for r in concepts(study) if r["concept_id"] in sample]
    chunks = {c["chunk_id"]: c for c in study.table("chunks").read()}
    todo = [r for r in rows if not study.raw_done(STEP_BIAS, r["concept_id"])]
    say(f"bias: second references for {len(rows)} concepts, {len(todo)} left ({client.model})")
    texts: dict[str, list[str]] = {}

    def work(row: dict[str, Any]) -> bool:
        kid = row["concept_id"]
        chunk = chunks[row["chunk_id"]]
        if row["book_id"] not in texts:
            texts[row["book_id"]] = page_texts(study, row["book_id"])
        text = chunking.chunk_text(texts[row["book_id"]], int(chunk["page_start"]), int(chunk["page_end"]))
        prompt = (f"Concept: {row['concept']}\nField: {row['field']}\nL2 request: {row['L2']}\nL3 request: {row['L3']}\n\n"
                  f"<text>\n{text}\n</text>")  # fmt: skip
        try:
            reply = client.json(SYSTEM_BIAS, prompt)
        except OpenRouterError as exc:
            study.error(STEP_BIAS, kid, str(exc))
            return False
        data = reply.data if isinstance(reply.data, dict) else {}
        need = ["main_idea", "expected_items_L2", "expected_items_L3", "fact_checks", "must_not_show",
                "blind_answer", "blind_distractors"]  # fmt: skip
        if any(not data.get(k) for k in need) or len(data.get("blind_distractors", [])) < 3:
            study.error(STEP_BIAS, kid, "incomplete reference", str(data)[:500])
            return False
        write_json(study.raw(STEP_BIAS, kid), {"ok": True, "model": reply.model, "cost_usd": reply.cost_usd,
                                               "reference": data, "date": now()})  # fmt: skip
        return True

    run_all(todo, work, int(study.settings.get("openrouter.jobs", 8)), Progress(len(todo), "bias", say) if todo else None)
    out = []
    for row in rows:
        path = study.raw(STEP_BIAS, row["concept_id"])
        if not path.exists() or not read_json(path).get("ok"):
            continue
        data = read_json(path)["reference"]
        out.append({
            "concept_id": row["concept_id"],
            "concept": row["concept"],
            "main_idea": data["main_idea"],
            "expected_items": {"L1": [], "L2": data["expected_items_L2"], "L3": data["expected_items_L3"]},
            "fact_checks": data["fact_checks"],
            "must_not_show": data["must_not_show"],
            "blind_recognition": {"answer": data["blind_answer"], "distractors": list(data["blind_distractors"])[:3]},
            "written_by": read_json(path)["model"],
        })  # fmt: skip
    write_jsonl(study.path("references_second.jsonl"), out)
    say(f"bias: {len(out)} second references ready")
