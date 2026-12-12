"""Step compare: two runs (two pipeline versions) side by side on the same prompts.

For every prompt and aspect drawn by both runs, the judge sees both pictures twice, in both
orders. A winner counts only when both orders agree; otherwise the pair is "inconsistent".
Result: pairwise.csv.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from irbench.concepts import references
from irbench.evaluate import judged_rows
from irbench.judge import Judge
from irbench.llm.clients import openrouter
from irbench.parallel import Progress, run_all
from irbench.store import Study, Table, now

COLUMNS = ["prompt_id", "aspect", "run_a", "run_b", "winner", "order1", "order2", "reason1", "reason2", "date"]


def compare(study: Study, run_a: str, run_b: str, say: Callable[[str], None] = print) -> None:
    judge = Judge(study, openrouter(study.settings, "openrouter.judge_model"))
    refs = references(study)
    prompts = {p["prompt_id"]: p for p in study.table("prompts").read()}
    pictures: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in judged_rows(study):
        if row["status"] == "ok" and row["repeat_no"] == "1" and row["frame_no"] == "1":
            pictures[(row["run_id"], row["prompt_id"], row["aspect"])] = row
    pairs = sorted({(p, a) for (r, p, a) in pictures if r == run_a and (run_b, p, a) in pictures})
    say(f"compare: {run_a} / {run_b}, {len(pairs)} images in both")
    results: list[dict[str, Any]] = []

    def work(pair: tuple[str, str]) -> bool:
        prompt_id, aspect = pair
        a, b = pictures[(run_a, prompt_id, aspect)], pictures[(run_b, prompt_id, aspect)]
        prompt = prompts[prompt_id]
        ref = refs[prompt["concept_id"]]
        url_a, url_b = judge.image(study.root / a["file_path"]), judge.image(study.root / b["file_path"])
        key = f"{prompt_id}_{aspect.replace(':', 'x')}_{run_a}-{run_b}"
        first = judge.pair(f"pairwise/{key}_1", url_a, url_b, prompt["prompt"], ref, prompt["level"])
        second = judge.pair(f"pairwise/{key}_2", url_b, url_a, prompt["prompt"], ref, prompt["level"])
        if first.data is None or second.data is None:
            return False
        one = _winner(first.data.get("winner"), {"A": "a", "B": "b"})
        two = _winner(second.data.get("winner"), {"A": "b", "B": "a"})
        result = one if one == two else "inconsistent"
        results.append({"prompt_id": prompt_id, "aspect": aspect, "run_a": run_a, "run_b": run_b, "winner": result,
                        "order1": one, "order2": two, "reason1": first.data.get("reason", ""),
                        "reason2": second.data.get("reason", ""), "date": now()})  # fmt: skip
        return True

    run_all(pairs, work, int(study.settings.get("openrouter.jobs", 8)), Progress(len(pairs), "compare", say)
            if pairs else None)  # fmt: skip
    table = Table(study.path("pairwise.csv"), COLUMNS)
    kept = [r for r in table.read() if not (r["run_a"] == run_a and r["run_b"] == run_b)]
    table.write(kept + sorted(results, key=lambda r: (r["prompt_id"], r["aspect"])))
    counts: dict[str, int] = {}
    for r in results:
        counts[r["winner"]] = counts.get(r["winner"], 0) + 1
    say("  " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))


def _winner(value: Any, mapping: dict[str, str]) -> str:
    text = str(value or "").strip().upper()
    if text in mapping:
        return mapping[text]
    return "tie"
