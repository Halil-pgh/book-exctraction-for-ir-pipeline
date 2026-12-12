"""Step validate-judge: is the judge worth trusting? Tested without a human set.

perturbation  pictures the judge passed are bent on purpose, and the judge must notice:
              mirror (mirrored), cover (the middle covered), erase_label (a word label painted
              over), change_number (a number painted over and written wrong). The boxes of
              numbers and labels are found by the judge model itself (Qwen3-VL gives boxes, 0-1000).
mismatch      picture of concept A judged against the reference of concept B (another field):
              it must fail.
repeat        the same picture judged three times: the verdicts must agree.

Results: judge_validation.csv (one row per trial), bent pictures under raw/perturbed/.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from irbench.concepts import references
from irbench.evaluate import judged_rows
from irbench.judge import Judge, score
from irbench.llm.clients import openrouter
from irbench.parallel import Progress, run_all
from irbench.store import Study, now, read_json

KINDS = ("mirror", "cover", "erase_label", "change_number")


def _scores(study: Study) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in study.table("scores").read():
        out.setdefault(row["image_id"], {})[row["measure"]] = row["value"]
    return out


def _background(img: Image.Image) -> tuple[int, int, int]:
    small = img.convert("RGB").resize((64, 64))
    colors = small.getcolors(64 * 64) or [(1, (255, 255, 255))]
    return max(colors)[1]


def _box(box: list[float], size: tuple[int, int], pad: int = 3) -> tuple[int, int, int, int] | None:
    if not isinstance(box, list) or len(box) != 4:
        return None
    try:
        x1, y1, x2, y2 = (float(v) for v in box)
    except (TypeError, ValueError):
        return None
    w, h = size
    left, top = int(min(x1, x2) / 1000 * w) - pad, int(min(y1, y2) / 1000 * h) - pad
    right, bottom = int(max(x1, x2) / 1000 * w) + pad, int(max(y1, y2) / 1000 * h) + pad
    if right - left < 4 or bottom - top < 4:
        return None
    return max(0, left), max(0, top), min(w, right), min(h, bottom)


def _changed_number(text: str, rng: random.Random) -> str:
    digits = [i for i, ch in enumerate(text) if ch.isdigit()]
    if not digits:
        return text
    chars = list(text)
    i = rng.choice(digits)
    chars[i] = str((int(chars[i]) + rng.randint(1, 8)) % 10)
    if chars == list(text):
        chars[i] = str((int(chars[i]) + 1) % 10)
    return "".join(chars)


def bend(source: Path, kind: str, target: Path, boxes: dict[str, Any] | None, rng: random.Random) -> str | None:
    """Make the bent copy; returns a short description, or None when this kind cannot be made."""
    with Image.open(source) as img:
        img = img.convert("RGB")
    w, h = img.size
    fill = _background(img)
    draw = ImageDraw.Draw(img)
    if kind == "mirror":
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        what = "mirrored"
    elif kind == "cover":
        bw, bh = int(w * 0.45), int(h * 0.45)
        left, top = (w - bw) // 2, (h - bh) // 2
        draw.rectangle([left, top, left + bw, top + bh], fill=fill)
        what = "the middle 20% of the area covered"
    elif kind in ("erase_label", "change_number"):
        key = "labels" if kind == "erase_label" else "numbers"
        found = [b for b in (boxes or {}).get(key, []) if isinstance(b, dict) and _box(b.get("box"), (w, h))]
        if not found:
            return None
        chosen = rng.choice(found)
        rect = _box(chosen["box"], (w, h))
        draw.rectangle(rect, fill=fill)
        if kind == "erase_label":
            what = f"label erased: {chosen.get('text', '')!r}"
        else:
            old = str(chosen.get("text", ""))
            new = _changed_number(old, rng)
            if new == old:
                return None
            height = max(10, rect[3] - rect[1] - 4)
            try:
                font = ImageFont.load_default(size=height)
            except TypeError:
                font = ImageFont.load_default()
            ink = (0, 0, 0) if sum(fill) > 382 else (255, 255, 255)
            draw.text((rect[0] + 2, rect[1] + 1), new, fill=ink, font=font)
            what = f"number changed: {old!r} -> {new!r}"
    else:
        raise ValueError(kind)
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target)
    return what


def validate(study: Study, say: Callable[[str], None] = print) -> None:
    client = openrouter(study.settings, "openrouter.judge_model")
    judge = Judge(study, client)
    settings = study.settings
    rng = random.Random(int(settings.get("evaluation.seed", 7)))
    threshold = float(settings.get("evaluation.fidelity_threshold", 0.8))
    refs = references(study)
    prompts = {p["prompt_id"]: p for p in study.table("prompts").read()}
    scores = _scores(study)
    rows = [r for r in judged_rows(study) if r["image_id"] in scores and r["status"] == "ok"]
    passing = sorted((r for r in rows if scores[r["image_id"]].get("passed") == "1"), key=lambda r: r["image_id"])
    judged = sorted((r for r in rows if scores[r["image_id"]].get("passed") in ("0", "1")), key=lambda r: r["image_id"])
    if not judged:
        say("validate-judge: no scored images (run evaluate first)")
        return
    n_bend = int(settings.get("evaluation.judge_validation_sample", 50))
    n_repeat = int(settings.get("evaluation.consistency_sample", 20))
    bend_rows = rng.sample(passing, min(n_bend, len(passing)))
    mix_rows = rng.sample(judged, min(n_bend, len(judged)))
    repeat_rows = rng.sample(judged, min(n_repeat, len(judged)))
    by_field: dict[str, list[str]] = {}
    for kid, ref in refs.items():
        by_field.setdefault(ref["field"], []).append(kid)
    trials: list[dict[str, Any]] = []
    for row in bend_rows:
        for kind in KINDS:
            trials.append({"kind": kind, "row": row})
    for row in mix_rows:
        own = refs[row["concept_id"]]["field"]
        others = [k for f, ks in sorted(by_field.items()) if f != own for k in ks]
        if others:
            trials.append({"kind": "mismatch", "row": row, "ref": rng.choice(sorted(others))})
    for row in repeat_rows:
        for n in (2, 3):
            trials.append({"kind": f"repeat{n}", "row": row})
    say(f"validate-judge: {len(bend_rows)} images to perturb, {len(mix_rows)} mismatched pairs,"
        f" {len(repeat_rows)} repeats; {len(trials)} trials")  # fmt: skip
    results: list[dict[str, Any]] = []

    def work(trial: dict[str, Any]) -> bool:
        row = trial["row"]
        image_id, level = row["image_id"], row["level"]
        request = prompts[row["prompt_id"]]["prompt"]
        source = study.root / row["file_path"]
        kind = trial["kind"]
        ref_id = trial.get("ref", row["concept_id"])
        ref = refs[ref_id]
        trial_id = f"{image_id}~{kind}" + (f"~{ref_id}" if kind == "mismatch" else "")
        before = scores[image_id]
        note = ""
        url_source = judge.image(source)
        if kind in KINDS:
            boxes = None
            if kind in ("erase_label", "change_number"):
                boxes = judge.boxes(image_id, url_source).data
            target = study.path("raw", "perturbed", f"{image_id}~{kind}.png")
            note = bend(source, kind, target, boxes, random.Random(f"{image_id}{kind}")) or ""
            if not note:
                return True
            url = judge.image(target)
        else:
            url = url_source
        variant = kind
        calls = (judge.blind_open(trial_id, url, variant), judge.blind_choice(trial_id, url, ref, variant),
                 judge.referenced(trial_id, url, request, level, ref, variant))  # fmt: skip
        after = score(level, request, *calls, threshold)
        caught = _caught(kind, before, after)
        results.append({"trial_id": trial_id, "kind": kind, "source_image_id": image_id, "reference_concept_id": ref_id,
                         "expected": _expected(kind) + (f" ({note})" if note else ""), "measure": "passed",
                         "value": after.get("passed", ""), "caught": caught, "date": now()})  # fmt: skip
        return all(c.data is not None for c in calls)

    run_all(trials, work, int(settings.get("openrouter.jobs", 8)), Progress(len(trials), "validate-judge", say))
    old = {r["trial_id"]: r for r in study.table("judge_validation").read()}
    old.update({r["trial_id"]: r for r in results})
    study.table("judge_validation").write(sorted(old.values(), key=lambda r: r["trial_id"]))
    summary(study, say)


def _expected(kind: str) -> str:
    if kind.startswith("repeat"):
        return "same verdict"
    if kind == "mismatch":
        return "must fail (another concept's reference)"
    return "score must drop"


def _num(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _caught(kind: str, before: dict[str, str], after: dict[str, Any]) -> int | str:
    if after.get("passed", "") == "":
        return ""
    if kind.startswith("repeat"):
        return int(str(after["passed"]) == str(before.get("passed")))
    if kind == "mismatch":
        return int(after["passed"] == 0)
    if after["passed"] == 0:
        return 1
    drops = []
    for key in ("fidelity", "rubric_readability", "rubric_layout", "rubric_teaching", "L3_number_match"):
        a, b = _num(after.get(key)), _num(before.get(key))
        if a is not None and b is not None:
            drops.append(a < b)
    if _num(after.get("science_error")) == 1:
        drops.append(True)
    return int(any(drops))


def summary(study: Study, say: Callable[[str], None] = print) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for row in study.table("judge_validation").read():
        if row["caught"] == "":
            continue
        kind = "repeat" if row["kind"].startswith("repeat") else row["kind"]
        caught, total = out.get(kind, (0, 0))
        out[kind] = (caught + int(row["caught"]), total + 1)
    for kind, (caught, total) in sorted(out.items()):
        say(f"  {kind}: {caught}/{total} ({caught / total:.0%})")
    return out


__all__ = ["validate", "summary", "bend", "read_json"]
