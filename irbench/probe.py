"""Step probe: how close each L3 is to what a Claude model would show from L1 alone.

The measured pipeline is of the Claude family, so a request may happen to match what the
pipeline would do anyway. Every selected concept's L1 is given to a small Claude model
(``claude -p --model claude-haiku-5-5``): "How would you explain this with one picture?".
The embedding similarity of that answer and the concept's L3 is ``default_similarity``.
Concepts are labelled, not filtered; the report breaks results down by this label.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

import numpy as np

from irbench import embed
from irbench.concepts import concepts, prompt_text, write_tables
from irbench.llm.claude import ClaudeCLI, ClaudeError
from irbench.parallel import Progress, Stop, run_all
from irbench.store import Study, now, read_json, write_json

STEP = "probe"
STEP_SIM = "probe_similarity"

SYSTEM = """You are a teacher who explains a topic with one picture.
For each student request, say in 2-4 sentences what one picture would show to explain it:
the example, the objects and the values you would use. Answer in JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"no": {"type": "integer"}, "answer": {"type": "string"}},
                "required": ["no", "answer"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["answers"],
    "additionalProperties": False,
}


def probe(study: Study, say: Callable[[str], None] = print) -> str | None:
    settings = study.settings
    rows = [r for r in concepts(study) if r["selected"] and not study.raw_done(STEP_SIM, r["concept_id"])]
    size = int(settings.get("probe.batch", 10))
    client = ClaudeCLI(model=settings.get("probe.model", "claude-haiku-5-5"),
                       timeout=float(settings.get("generator.timeout_s", 900)))  # fmt: skip
    batches = [rows[i : i + size] for i in range(0, len(rows), size)]
    say(f"default probe: {len(rows)} concepts, {len(batches)} calls ({client.model})")
    embedder = embed.for_study(study)

    def work(batch: list[dict[str, Any]]) -> bool:
        ids = [r["concept_id"] for r in batch]
        key = hashlib.sha1(json.dumps(ids).encode()).hexdigest()[:16]
        path = study.raw(STEP, key)
        if path.exists() and read_json(path).get("ok"):
            answers = read_json(path)["answers"]
        else:
            prompt = "\n".join(f"{n}. {prompt_text(r, 'L1')}" for n, r in enumerate(batch, 1))
            try:
                answer = client.json(SYSTEM, prompt, SCHEMA)
            except ClaudeError as exc:
                if exc.limit or exc.unavailable:
                    raise Stop(f"claude: {exc}") from None
                study.error(STEP, key, str(exc))
                return False
            answers = {str(a["no"]): a["answer"] for a in answer.data.get("answers", [])}
            write_json(path, {"ok": True, "concepts": ids, "answers": answers, "model": client.model,
                              "cost_usd": answer.cost_usd, "date": now()})  # fmt: skip
        for n, row in enumerate(batch, 1):
            text = answers.get(str(n), "")
            if not text:
                continue
            a, b = embedder.vectors([text, row["L3"]])
            write_json(study.raw(STEP_SIM, row["concept_id"]), {
                "ok": True, "similarity": round(float(np.dot(a, b)), 4), "probe_answer": text,
                "model": client.model, "date": now()})  # fmt: skip
        return True

    stop = run_all(batches, work, int(settings.get("generator.jobs", 4)),
                   Progress(len(batches), "probe", say) if batches else None)  # fmt: skip
    embedder.flush()
    write_tables(study)
    if stop:
        say(f"probe stopped: {stop}")
    return stop
