"""Step dedup: duplicates removed.

Inside one field, candidates are taken one by one, in book order. Each is compared with
the concepts already kept in that field: the most similar ones (embeddings) are found, and if
any is close enough ``claude -p`` decides whether the candidate repeats one of them.
A duplicate is the same concept with the same main example; the same concept seen from
another angle, or on another example, is not a duplicate. Fields run in parallel.

Decisions are kept in raw/dedup/<candidate_id>.json with their order, so a later run (with more
books) replays them first and compares only the new candidates.
"""

from __future__ import annotations

import time
from collections import defaultdict
from collections.abc import Callable
from typing import Any

import numpy as np

from irbench import embed
from irbench.concepts import candidates, dedup_decisions, field_key, write_tables
from irbench.llm.claude import ClaudeCLI, ClaudeError
from irbench.llm.clients import cli
from irbench.llm.codex import CodexCLI
from irbench.parallel import Progress, Stop, run_all
from irbench.store import Study, now, write_json

STEP = "dedup"

SYSTEM = """You check a benchmark of student requests for duplicates.
A candidate concept is compared with concepts already in the benchmark (its neighbours).
It is a duplicate only if it is the same concept AND rests on the same main example or case
as one neighbour: a student would get the same lesson from both.
The same concept from a different angle (another point of confusion) or on a different
example is not a duplicate. A broader or narrower concept is not a duplicate.
Answer in JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "duplicate": {"type": "boolean"},
        "duplicate_of": {"type": "string", "description": "the neighbour's id if duplicate, else empty"},
        "reason": {"type": "string"},
    },
    "required": ["duplicate", "duplicate_of", "reason"],
    "additionalProperties": False,
}


def text_of(item: dict[str, Any]) -> str:
    return f"{item['concept']}. {item['L2']} {item['L3']}"


def describe(item: dict[str, Any], key: str) -> str:
    return (f"[{key}] concept: {item['concept']}\n  idea: {item['main_idea']}\n"
            f"  L2: {item['L2']}\n  L3: {item['L3']}")  # fmt: skip


def dedup(study: Study, say: Callable[[str], None] = print) -> str | None:
    settings = study.settings
    items = candidates(study)
    if not items:
        say("dedup: no candidates (run generate first)")
        return None
    decisions = dedup_decisions(study)
    embedder = embed.for_study(study)
    say(f"dedup: {len(items)} candidates, {len(decisions)} decisions already made; computing embeddings")
    vectors = embedder.vectors([text_of(i) for i in items])
    index = {item["candidate_id"]: n for n, item in enumerate(items)}
    threshold = float(settings.get("embedding.duplicate_threshold", 0.80))
    k = int(settings.get("embedding.neighbours", 15))
    client = cli(settings, "dedup", default_model="claude-haiku-5-5")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        groups[field_key(item)].append(item)
    new_total = sum(1 for i in items if i["candidate_id"] not in decisions)
    progress = Progress(new_total, "dedup", say)

    def work(field: str) -> bool:
        members = groups[field]
        done = sorted((m for m in members if m["candidate_id"] in decisions),
                      key=lambda m: decisions[m["candidate_id"]].get("order", 0))  # fmt: skip
        kept: list[dict[str, Any]] = [m for m in done if decisions[m["candidate_id"]].get("verdict") == "new"]
        for item in (m for m in members if m["candidate_id"] not in decisions):
            decision = _decide(item, kept, vectors, index, threshold, k, client, study)
            decision.update({"ok": True, "candidate_id": item["candidate_id"], "field": field, "order": time.time_ns(),
                             "model": client.model, "date": now()})  # fmt: skip
            write_json(study.raw(STEP, item["candidate_id"]), decision)
            if decision["verdict"] == "new":
                kept.append(item)
            progress.tick()
        return True

    stop = run_all(sorted(groups), work, int(settings.get("dedup.jobs", 8)))
    embedder.flush()
    rows = write_tables(study)
    say(f"dedup: {len(rows)} unique concepts")
    if stop:
        say(f"dedup stopped: {stop}. The same command resumes later.")
    return stop


def _decide(item, kept, vectors, index, threshold, k, client: ClaudeCLI | CodexCLI, study: Study) -> dict[str, Any]:
    if not kept:
        return {"verdict": "new", "similarity": 0.0, "reason": "first concept of the field"}
    mine = vectors[index[item["candidate_id"]]]
    others = np.stack([vectors[index[m["candidate_id"]]] for m in kept])
    sims = others @ mine
    order = np.argsort(-sims)[:k]
    best = float(sims[order[0]])
    if best < threshold:
        return {"verdict": "new", "similarity": round(best, 4), "reason": f"nearest similarity {best:.2f} < {threshold}"}
    neighbours = [kept[i] for i in order if float(sims[i]) >= threshold - 0.1]
    prompt = ("Candidate:\n" + describe(item, "candidate") + "\n\nNeighbours:\n"
              + "\n".join(describe(n, n["candidate_id"]) for n in neighbours)
              + "\n\nIs the candidate a duplicate of one neighbour?")  # fmt: skip
    for attempt in range(2):
        try:
            answer = client.json(SYSTEM, prompt, SCHEMA)
            break
        except ClaudeError as exc:
            if exc.limit or exc.unavailable:
                raise Stop(f"{client.name}: {exc}") from None
            if attempt == 1:
                study.error(STEP, item["candidate_id"], str(exc))
                # Not knowing, the candidate is kept: a duplicate costs less than a lost concept.
                return {"verdict": "new", "similarity": round(best, 4), "reason": f"no answer: {exc}"}
    data = answer.data if isinstance(answer.data, dict) else {}
    ids = {n["candidate_id"] for n in neighbours}
    similar = str(data.get("duplicate_of", "")).strip()
    if data.get("duplicate") and similar in ids:
        sim = float(sims[[m["candidate_id"] for m in kept].index(similar)])
        return {"verdict": "duplicate", "duplicate_of": similar, "similarity": round(sim, 4),
                "reason": str(data.get("reason", "")), "cost_usd": answer.cost_usd}  # fmt: skip
    return {"verdict": "new", "similarity": round(best, 4), "reason": str(data.get("reason", "")),
            "cost_usd": answer.cost_usd}  # fmt: skip
