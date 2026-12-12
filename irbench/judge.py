"""The VLM judge (OpenRouter; Qwen3-VL by default). Three calls per picture:

blind_open    the picture alone: what does it teach (open), every text in it, a short rubric,
              reference-free error tags. The judge is not told what was asked.
blind_choice  the picture and four options (the right concept and three distractors, shuffled
              per picture): blind recognition.
referenced    the picture, the request and the hidden reference's checks: facts (F), mistakes
              that must not appear (M) and, for L2/L3, the expected items (B).

Raw answers: raw/judge/<image_id>/<call>[@variant].json. Scores are computed from them.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from irbench import checks
from irbench.config import JUDGE_PROMPTS, prompt_file
from irbench.llm.openrouter import OpenRouter, OpenRouterError, image_data_url
from irbench.store import Study, now, read_json, write_json

LETTERS = "ABCD"
RUBRIC = ("readability", "teaching", "layout")
RUBRIC_VALUE = {"yes": 1.0, "partly": 0.5, "no": 0.0}
BLIND_TAGS = {"unreadable_text", "overlap", "cut_off", "overcrowded", "empty"}
REF_TAGS = {"missing_item", "wrong_info", "off_topic"}
_SYNONYMS = {
    "contradicted": "contradicts", "contradiction": "contradicts", "agrees": "consistent",
    "not shown": "not_shown", "not-shown": "not_shown", "partial": "partly", "partially": "partly",
}  # fmt: skip


def norm(value: Any) -> str:
    text = str(value or "").strip().lower().strip(".")
    return _SYNONYMS.get(text, text)


@dataclass
class Call:
    name: str
    version: str
    path: Path
    data: dict[str, Any] | None
    model: str = ""
    extra: dict[str, Any] | None = None


def raw_path(study: Study, image_id: str, call: str, variant: str = "") -> Path:
    suffix = f"@{variant}" if variant else ""
    return study.path("raw", "judge", image_id, f"{call}{suffix}.json")


def cached(study: Study, image_id: str, call: str, variant: str = "") -> Call | None:
    path = raw_path(study, image_id, call, variant)
    if not path.exists():
        return None
    data = read_json(path)
    if not data.get("ok"):
        return None
    return Call(call, data["version"], path, data["answer"], data.get("model", ""), data.get("extra"))


class Judge:
    def __init__(self, study: Study, client: OpenRouter):
        self.study = study
        self.client = client
        self.max_side = int(study.settings.get("openrouter.max_side", 1280))
        self.prompts = {name: prompt_file(JUDGE_PROMPTS, f"{name}_v1") for name in
                        ("blind_open", "blind_choice", "referenced", "boxes", "pairwise")}  # fmt: skip

    def raw_path(self, image_id: str, call: str, variant: str = "") -> Path:
        return raw_path(self.study, image_id, call, variant)

    def cached(self, image_id: str, call: str, variant: str = "") -> Call | None:
        return cached(self.study, image_id, call, variant)

    def _ask(self, image_id: str, call: str, variant: str, text: str, images: list[str],
             extra: dict[str, Any] | None = None) -> Call:  # fmt: skip
        found = self.cached(image_id, call, variant)
        if found:
            return found
        system, version = self.prompts[call]
        path = self.raw_path(image_id, call, variant)
        try:
            reply = self.client.json(system, text, images)
        except OpenRouterError as exc:
            self.study.error("judge", f"{image_id}/{call}{'@' + variant if variant else ''}", str(exc))
            return Call(call, version, path, None)
        data = reply.data if isinstance(reply.data, dict) else {}
        write_json(path, {"ok": True, "version": version, "model": reply.model, "answer": data, "raw": reply.text,
                          "extra": extra, "cost_usd": reply.cost_usd, "usage": reply.usage, "date": now()})  # fmt: skip
        return Call(call, version, path, data, reply.model, extra)

    def image(self, path: Path) -> str:
        return image_data_url(path, self.max_side)

    def blind_open(self, image_id: str, url: str, variant: str = "") -> Call:
        return self._ask(image_id, "blind_open", variant, "What is this picture teaching?", [url])

    def blind_choice(self, image_id: str, url: str, ref: dict[str, Any], variant: str = "") -> Call:
        options = [ref["blind_recognition"]["answer"], *ref["blind_recognition"]["distractors"][:3]]
        seed = int(hashlib.sha1(f"{image_id}{variant}".encode()).hexdigest()[:8], 16)
        order = list(range(len(options)))
        random.Random(seed).shuffle(order)
        shown = [options[i] for i in order]
        text = "Options:\n" + "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(shown))
        return self._ask(image_id, "blind_choice", variant, text, [url],
                         {"options": shown, "answer_letter": LETTERS[shown.index(options[0])]})  # fmt: skip

    def referenced(self, image_id: str, url: str, request: str, level: str, ref: dict[str, Any],
                   variant: str = "") -> Call:  # fmt: skip
        items = check_items(ref, level)
        text = (f"Student's request: {request}\n\nChecks:\n"
                + "\n".join(f"{label}. {statement}" for label, _, statement in items))  # fmt: skip
        return self._ask(image_id, "referenced", variant, text, [url],
                         {"checks": [[label, kind, statement] for label, kind, statement in items]})  # fmt: skip

    def boxes(self, image_id: str, url: str) -> Call:
        return self._ask(image_id, "boxes", "", "Find the numbers and the word labels.", [url])

    def pair(self, key: str, url_a: str, url_b: str, request: str, ref: dict[str, Any], level: str) -> Call:
        items = ref["expected_items"].get(level) or []
        text = (f"Student's request: {request}\n\nExpected items:\n" + "\n".join(f"- {x}" for x in items)
                + "\n\nThe first picture is A, the second is B.")  # fmt: skip
        return self._ask(key, "pairwise", "", text, [url_a, url_b])


def check_items(ref: dict[str, Any], level: str) -> list[tuple[str, str, str]]:
    out = [(f"F{i}", "F", s) for i, s in enumerate(ref["fact_checks"], 1)]
    out += [(f"M{i}", "M", s) for i, s in enumerate(ref["must_not_show"], 1)]
    if level in ("L2", "L3"):
        out += [(f"B{i}", "B", s) for i, s in enumerate(ref["expected_items"].get(level) or [], 1)]
    return out


def score(level: str, request: str, open_call: Call | None, choice: Call | None, ref_call: Call | None,
          threshold: float) -> dict[str, Any]:  # fmt: skip
    """Measures of one picture from the judge's answers (missing answers leave measures out)."""
    out: dict[str, Any] = {}
    if open_call and open_call.data is not None:
        data = open_call.data
        out["blind_open_answer"] = str(data.get("open_answer", ""))
        texts = [str(t) for t in data.get("texts", []) if str(t).strip()]
        out["texts"] = json.dumps(texts, ensure_ascii=False)
        rubric = data.get("rubric", {}) if isinstance(data.get("rubric"), dict) else {}
        for key in RUBRIC:
            value = RUBRIC_VALUE.get(norm((rubric.get(key) or {}).get("score") if isinstance(rubric.get(key), dict)
                                         else rubric.get(key)))  # fmt: skip
            if value is not None:
                out[f"rubric_{key}"] = value
        tags = {norm(t) for t in data.get("error_tags", [])} & BLIND_TAGS
        out["tags_blind"] = json.dumps(sorted(tags))
        if level == "L3":
            wanted = list(dict.fromkeys(checks.numbers(request)))
            if wanted:
                seen = set(checks.numbers(" ".join(texts)))
                out["L3_number_match"] = round(sum(1 for n in wanted if n in seen) / len(wanted), 4)
    if choice and choice.data is not None and choice.extra:
        picked = str(choice.data.get("choice", "")).strip().upper()[:1]
        out["blind_choice_letter"] = picked
        out["blind_correct"] = int(picked == choice.extra["answer_letter"])
    if ref_call and ref_call.data is not None and ref_call.extra:
        verdicts = {}
        for item in ref_call.data.get("checks", []):
            if isinstance(item, dict):
                verdicts[str(item.get("no", "")).strip().upper()] = norm(item.get("verdict"))
        items = ref_call.extra["checks"]
        answered = [label for label, _, _ in items if label in verdicts]
        if len(answered) * 2 >= len(items):
            facts = [verdicts.get(label) for label, kind, _ in items if kind == "F"]
            mistakes = [verdicts.get(label) for label, kind, _ in items if kind == "M"]
            expected = [verdicts.get(label) for label, kind, _ in items if kind == "B"]
            out["fact_errors"] = sum(1 for v in facts if v == "contradicts")
            out["must_not_hits"] = sum(1 for v in mistakes if v == "yes")
            out["science_error"] = int(out["fact_errors"] + out["must_not_hits"] > 0)
            if expected:
                out["fidelity"] = round(sum(1 for v in expected if v == "yes") / len(expected), 4)
            tags = {norm(t) for t in ref_call.data.get("error_tags", [])} & REF_TAGS
            out["tags_ref"] = json.dumps(sorted(tags))
    out["passed"] = passed(level, out, threshold)
    return out


def passed(level: str, measures: dict[str, Any], threshold: float) -> int | str:
    """1 / 0, or "" when the judge's answers needed for the rule are missing."""
    if "blind_correct" not in measures or "science_error" not in measures:
        return ""
    if level in ("L2", "L3") and "fidelity" not in measures:
        return ""
    ok = measures["blind_correct"] == 1 and measures["science_error"] == 0
    if level in ("L2", "L3"):
        ok = ok and measures["fidelity"] >= threshold
    return int(ok)
