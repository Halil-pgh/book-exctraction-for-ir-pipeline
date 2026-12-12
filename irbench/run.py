"""Step run: the measured system run on every prompt, in every aspect, ``repeats`` times.

run_id = a short hash of the pipeline label and the run's parameters, so a run that stops
goes on under the same run_id, and a new pipeline version gets a new one.
Each job's result is kept in raw/run/<job>.json; images.csv is rebuilt from them.
A job that failed for a limit (deferred) is tried again next time; one that failed in the
pipeline (error, timeout, no_image) is a result, and is tried again only with
--retry-failed.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

from irbench.adapters.irpipe import IrpipeAdapter
from irbench.config import PROJECT_ROOT
from irbench.parallel import Progress, Stop, run_all
from irbench.store import Study, now, read_json, write_json

STEP = "run"
FINAL = {"ok", "error", "timeout", "no_image"}
LIMIT_STREAK = 3


def aspect_tag(aspect: str) -> str:
    return aspect.replace(":", "x")


def adapter_for(study: Study) -> IrpipeAdapter:
    folder = Path(study.settings.get("irpipe.folder", "../IR-image-pipeline-1.0"))
    if not folder.is_absolute():
        folder = (PROJECT_ROOT / folder).resolve()
    return IrpipeAdapter(
        folder,
        command=study.settings.get("irpipe.command", ".venv/bin/irpipe"),
        timeout=float(study.settings.get("irpipe.timeout_s", 1500)),
        platform=study.settings.get("irpipe.platform", ""),
    )


def run_id_for(label: str, parameters: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps([label, parameters], sort_keys=True).encode()).hexdigest()[:8]


def run(study: Study, say: Callable[[str], None] = print, retry_failed: bool = False,
        only: list[str] | None = None) -> str | None:  # fmt: skip
    adapter = adapter_for(study)
    problems = adapter.check()
    if problems:
        raise SystemExit("cannot run: " + "; ".join(problems))
    aspects = list(study.settings.get("run.aspect", ["9:16", "16:9"]))
    repeats = int(study.settings.get("run.repeats", 1))
    label = adapter.label()
    parameters = {**adapter.parameters(), "aspect": aspects, "repeats": repeats}
    rid = run_id_for(label, adapter.parameters())
    _record_run(study, rid, label, adapter.name, parameters)
    prompts = study.table("prompts").read()
    if only:
        prompts = [p for p in prompts if p["prompt_id"] in only or p["concept_id"] in only]
    jobs = []
    for prompt in prompts:
        for aspect in aspects:
            for n in range(1, repeats + 1):
                key = f"{prompt['prompt_id']}_{aspect_tag(aspect)}_{rid}_{n}"
                done = _status(study, key)
                if done == "ok" or (done in FINAL and not retry_failed):
                    continue
                jobs.append((key, prompt, aspect, n))
    say(f"run: {label}\n  run_id {rid}; {len(prompts)} prompts x {len(aspects)} aspects x {repeats} repeats;"
        f" {len(jobs)} jobs left")  # fmt: skip
    streak = {"n": 0}
    lock = threading.Lock()

    def work(job) -> bool:
        key, prompt, aspect, n = job
        workdir = Path(tempfile.mkdtemp(prefix="irbench-run-"))
        try:
            result = adapter.make(prompt["prompt"], aspect, workdir)
            files = []
            for k, image in enumerate(result.images, start=1):
                target = study.path("data", prompt["concept_id"],
                                    f"{prompt['level']}_{aspect_tag(aspect)}_{rid}_{n}_{k}.png")  # fmt: skip
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(image, target)
                files.append(str(target.relative_to(study.root)))
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
        status = result.status
        if status == "ok" and not all(_valid_image(study.root / f) for f in files):
            status = "no_image"
        write_json(study.raw(STEP, key), {
            "ok": status != "deferred", "status": status, "prompt_id": prompt["prompt_id"],
            "concept_id": prompt["concept_id"], "level": prompt["level"], "aspect": aspect, "run_id": rid,
            "repeat_no": n, "pipeline_label": label, "files": files, "seconds": round(result.seconds, 1),
            "exit_code": result.exit_code, "message": result.message[-1500:], "cost_usd": result.cost_usd,
            "date": now()})  # fmt: skip
        if status != "ok":
            study.error(STEP, key, status, result.message)
        with lock:
            streak["n"] = streak["n"] + 1 if status == "deferred" else 0
            if streak["n"] >= LIMIT_STREAK:
                raise Stop("limit errors in a row (probably the claude -p subscription limit)")
        return status == "ok"

    stop = run_all(jobs, work, int(study.settings.get("run.jobs", 4)), Progress(len(jobs), "run", say, every=1)
                   if jobs else None)  # fmt: skip
    write_images_table(study)
    if stop:
        say(f"run stopped: {stop}. Resume later with `irbench run`.")
    return stop


def _status(study: Study, key: str) -> str | None:
    path = study.raw(STEP, key)
    if not path.exists():
        return None
    try:
        return read_json(path).get("status")
    except (OSError, json.JSONDecodeError):
        return None


def _valid_image(path: Path) -> bool:
    try:
        with Image.open(path) as img:
            img.verify()
        return True
    except Exception:
        return False


def _record_run(study: Study, rid: str, label: str, adapter: str, parameters: dict[str, Any]) -> None:
    table = study.table("runs")
    if any(r["run_id"] == rid for r in table.read()):
        return
    table.append([{"run_id": rid, "pipeline_label": label, "adapter": adapter,
                   "parameters": parameters, "date": now()}])  # fmt: skip


def write_images_table(study: Study) -> list[dict[str, Any]]:
    folder = study.path("raw", STEP)
    rows = []
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            data = read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("status") not in FINAL:
            continue
        base = {
            "prompt_id": data["prompt_id"], "concept_id": data["concept_id"], "level": data["level"],
            "aspect": data["aspect"], "run_id": data["run_id"], "repeat_no": data["repeat_no"],
            "pipeline_label": data["pipeline_label"], "seconds": data["seconds"],
            "exit_code": data["exit_code"], "created_at": data["date"],
        }  # fmt: skip
        files = data.get("files") or []
        if not files:
            rows.append({**base, "image_id": f"{path.stem}_0", "frame_no": 0, "frame_count": 0,
                         "file_path": "", "status": data["status"]})  # fmt: skip
        for k, rel in enumerate(files, start=1):
            rows.append({**base, "image_id": f"{path.stem}_{k}", "frame_no": k, "frame_count": len(files),
                         "file_path": rel, "status": data["status"]})  # fmt: skip
    study.table("images").write(rows)
    return rows
