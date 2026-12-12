"""Step evaluate: programmatic checks and the VLM judge -> scores.csv.

A picture that the pipeline did not make (error, timeout, no_image), or that is blank or
has the wrong aspect, fails without the judge. The pipeline's own files are never read.
Concepts in the bias sample are judged a second time against the second reference
(measures end in "@second").
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from irbench import imagecheck
from irbench.concepts import references
from irbench.judge import Judge, cached, score
from irbench.llm.clients import NoKey, openrouter
from irbench.parallel import Progress, run_all
from irbench.store import Study, now, read_json, read_jsonl, write_json

STEP_PROG = "programmatic"
BIAS = "second"


def programmatic(study: Study, rows: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    out = {}
    for row in rows:
        if row["status"] != "ok" or not row["file_path"]:
            continue
        path = study.raw(STEP_PROG, row["image_id"])
        if path.exists():
            out[row["image_id"]] = read_json(path)
            continue
        try:
            measures = imagecheck.measure(study.root / row["file_path"], row["aspect"])
            measures["prog_valid"] = 1
        except Exception as exc:  # unreadable picture
            measures = {"prog_valid": 0, "error": str(exc)}
        measures["ok"] = True
        write_json(path, measures)
        out[row["image_id"]] = measures
    copies = imagecheck.near_copies(_hashes(rows, out))
    for image_id, measures in out.items():
        measures["prog_near_copy"] = copies.get(image_id, "")
    return out


def _hashes(rows: list[dict[str, str]], prog: dict[str, dict[str, Any]]) -> dict[str, tuple[str, int]]:
    owner = {r["image_id"]: r["concept_id"] for r in rows}
    return {i: (owner[i], int(m["prog_dhash"], 16)) for i, m in prog.items() if m.get("prog_dhash") and i in owner}


def judged_rows(study: Study) -> list[dict[str, str]]:
    prompts = {p["prompt_id"]: p for p in study.table("prompts").read()}
    return [r for r in study.table("images").read() if r["prompt_id"] in prompts]


def evaluate(study: Study, say: Callable[[str], None] = print) -> None:
    rows = judged_rows(study)
    if not rows:
        say("evaluate: no images (run the pipeline first)")
        return
    prompts = {p["prompt_id"]: p for p in study.table("prompts").read()}
    refs = references(study)
    second = {r["concept_id"]: r for r in read_jsonl(study.path("references_second.jsonl"))}
    prog = programmatic(study, rows)
    say(f"evaluate: {len(rows)} image rows, {len(prog)} images measured programmatically")
    try:
        client = openrouter(study.settings, "openrouter.judge_model")
    except NoKey as exc:
        say(f"judge skipped: {exc}")
        write_scores(study)
        return
    judge = Judge(study, client)
    todo = [r for r in rows if _judgeable(r, prog)]
    say(f"judge: {len(todo)} images ({client.model})")

    def work(row: dict[str, str]) -> bool:
        image_id = row["image_id"]
        ref = refs.get(row["concept_id"])
        if ref is None:
            return False
        request = prompts[row["prompt_id"]]["prompt"]
        url = judge.image(study.root / row["file_path"])
        calls = [judge.blind_open(image_id, url), judge.blind_choice(image_id, url, ref),
                 judge.referenced(image_id, url, request, row["level"], ref)]  # fmt: skip
        if row["concept_id"] in second:
            calls += [judge.blind_choice(image_id, url, second[row["concept_id"]], BIAS),
                      judge.referenced(image_id, url, request, row["level"], second[row["concept_id"]], BIAS)]  # fmt: skip
        return all(c.data is not None for c in calls)

    run_all(todo, work, int(study.settings.get("openrouter.jobs", 8)), Progress(len(todo), "judge", say) if todo else None)
    write_scores(study)


def _judgeable(row: dict[str, str], prog: dict[str, dict[str, Any]]) -> bool:
    measures = prog.get(row["image_id"])
    return bool(measures and measures.get("prog_valid") == 1 and not measures.get("prog_blank")
                and measures.get("prog_aspect_ok") == 1)  # fmt: skip


def image_measures(study: Study, row: dict[str, str], prompts, refs, second, prog, judge_paths,
                   threshold: float) -> dict[str, tuple[Any, str, str, str]]:  # fmt: skip
    """measure -> (value, judge model, judge prompt version, raw file)."""
    out: dict[str, tuple[Any, str, str, str]] = {}
    image_id = row["image_id"]
    out["pipeline_status"] = (row["status"], "", "", "")
    measures = prog.get(image_id)
    if row["status"] != "ok" or not measures:
        out["passed"] = (0, "", "", "")
        return out
    for key in ("prog_valid", "prog_blank", "prog_aspect_ok", "prog_fill", "prog_resolution", "prog_near_copy"):
        if key in measures:
            out[key] = (measures[key], "", "", "")
    if not _judgeable(row, prog):
        out["passed"] = (0, "", "", "")
        return out
    request = prompts[row["prompt_id"]]["prompt"]
    for variant, reference in (("", refs.get(row["concept_id"])), (BIAS, second.get(row["concept_id"]))):
        if reference is None:
            continue
        calls = {name: judge_paths(image_id, name, variant) for name in ("blind_open", "blind_choice", "referenced")}
        if variant:
            calls["blind_open"] = judge_paths(image_id, "blind_open", "")
        result = score(row["level"], request, calls["blind_open"], calls["blind_choice"], calls["referenced"], threshold)
        suffix = f"@{variant}" if variant else ""
        for key, value in result.items():
            source = {"blind_open_answer": "blind_open", "texts": "blind_open", "tags_blind": "blind_open",
                      "L3_number_match": "blind_open", "blind_choice_letter": "blind_choice", "blind_correct": "blind_choice"}.get(
                key, "blind_open" if key.startswith("rubric_") else "referenced")  # fmt: skip
            call = calls.get(source)
            if variant and source == "blind_open":
                continue  # the blind open answer does not depend on the reference
            model = call.model if call else ""
            version = call.version if call else ""
            raw = str(call.path.relative_to(study.root)) if call else ""
            out[key + suffix] = (value, model, version, raw)
    return out


def write_scores(study: Study) -> list[dict[str, Any]]:
    rows = judged_rows(study)
    prompts = {p["prompt_id"]: p for p in study.table("prompts").read()}
    refs = references(study)
    second = {r["concept_id"]: r for r in read_jsonl(study.path("references_second.jsonl"))}
    prog = {}
    for row in rows:
        path = study.raw(STEP_PROG, row["image_id"])
        if path.exists():
            prog[row["image_id"]] = read_json(path)
    for image_id, other in imagecheck.near_copies(_hashes(rows, prog)).items():
        prog[image_id]["prog_near_copy"] = other
    threshold = float(study.settings.get("evaluation.fidelity_threshold", 0.8))
    out = []
    stamp = now()
    for row in rows:
        for key, (value, model, version, raw) in image_measures(study, row, prompts, refs, second, prog,
                                                                lambda i, c, v: cached(study, i, c, v),
                                                                threshold).items():  # fmt: skip
            out.append({"image_id": row["image_id"], "measure": key, "value": value, "judge_model": model,
                        "judge_prompt_version": version, "raw_path": raw, "date": stamp})  # fmt: skip
    study.table("scores").write(out)
    return out
