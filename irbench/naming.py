"""Step names: the chapter (topic) and section (subtopic) names of different books joined.

"Derivatives" in one book and "Differentiation" in another are one topic. Inside each field,
names whose embeddings are close are grouped (connected pairs above a threshold); only those
groups go to ``claude -p``, which says which names mean the same and gives the common name.
A name alone in its group keeps its own name. Results: name_mapping.csv.

The same step maps the selected concepts to the scope list (scope_list.json, the video
project's topics) when that list exists: scope_no.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Callable
from typing import Any

import numpy as np

from irbench import embed
from irbench.concepts import concepts, name_map, unique, write_tables
from irbench.llm.claude import ClaudeCLI, ClaudeError
from irbench.parallel import Stop
from irbench.store import Study, now, read_json, write_json
from irbench.taxonomy import load_scope

STEP = "names"
NAME_THRESHOLD = 0.80
GROUP_MAX = 40
SCOPE_BATCH = 40

SYSTEM_NAMES = """You join chapter or section titles that come from different textbooks.
You get titles of one field that may mean the same topic. Group the titles that name the same
topic, and give every group one common English name: the most standard textbook title for it,
short, without numbers. A title that matches no other stays alone with its own name (you may
only fix its capitalisation). Do not join a broader topic with a narrower one.
Answer in JSON: every given title appears exactly once."""

SCHEMA_NAMES = {
    "type": "object",
    "properties": {
        "mapping": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"source": {"type": "string"}, "common": {"type": "string"}},
                "required": ["source", "common"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["mapping"],
    "additionalProperties": False,
}

SYSTEM_SCOPE = """You map concepts of a STEM benchmark to a fixed list of topics (the scope
list of a video project). For each concept give the number of the
one topic it belongs to, or 0 if none fits well. A concept belongs to a topic when a lesson
on the topic would teach it. Answer in JSON."""

SCHEMA_SCOPE = {
    "type": "object",
    "properties": {
        "mapping": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"concept_id": {"type": "string"}, "scope_no": {"type": "integer"}},
                "required": ["concept_id", "scope_no"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["mapping"],
    "additionalProperties": False,
}


def groups_of(names: list[str], vectors: np.ndarray, threshold: float) -> list[list[str]]:
    """Connected components of the 'similar names' graph."""
    parent = list(range(len(names)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    if len(names) > 1:
        sims = vectors @ vectors.T
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                if sims[i, j] >= threshold:
                    parent[find(i)] = find(j)
    comps: dict[int, list[str]] = defaultdict(list)
    for i, name in enumerate(names):
        comps[find(i)].append(name)
    return list(comps.values())


def _ask_names(client: ClaudeCLI, study: Study, field: str, kind: str, group: list[str]) -> dict[str, str]:
    key = hashlib.sha1(json.dumps([field, kind, sorted(group)]).encode()).hexdigest()[:16]
    path = study.raw(STEP, key)
    if path.exists():
        data = read_json(path)
        if data.get("ok"):
            return data["mapping"]
    prompt = (f"Field: {field}\nKind: {'chapter' if kind == 'topic' else 'section'} titles\n\nTitles:\n"
              + "\n".join(f"- {n}" for n in group))  # fmt: skip
    try:
        answer = client.json(SYSTEM_NAMES, prompt, SCHEMA_NAMES)
    except ClaudeError as exc:
        if exc.limit:
            raise Stop(f"claude -p limit: {exc}") from None
        study.error(STEP, key, str(exc))
        return {n: n for n in group}
    mapping = {n: n for n in group}
    for pair in answer.data.get("mapping", []):
        source, common = str(pair.get("source", "")), str(pair.get("common", "")).strip()
        if source in mapping and common:
            mapping[source] = common
    write_json(path, {"ok": True, "field": field, "kind": kind, "names": group, "mapping": mapping,
                      "model": client.model, "cost_usd": answer.cost_usd, "date": now()})  # fmt: skip
    return mapping


def join_names(study: Study, say: Callable[[str], None] = print) -> None:
    settings = study.settings
    items = unique(study)
    if not items:
        say("names: no concepts (run dedup first)")
        return
    client = ClaudeCLI(model=settings.get("dedup.model", "claude-haiku-5-5"),
                       timeout=float(settings.get("generator.timeout_s", 900)))  # fmt: skip
    embedder = embed.for_study(study)
    rows: list[dict[str, Any]] = []
    by_field: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        by_field[item["field"]].append(item)
    asked = 0
    for field, members in sorted(by_field.items()):
        topic_names = sorted({m["topic"] for m in members})
        topic_map = _join(client, study, embedder, field, "topic", topic_names)
        asked += sum(1 for v in topic_map.values() if v[1] == "model")
        for source, (common, how) in topic_map.items():
            rows.append({"field": field, "kind": "topic", "parent_common_name": "", "source_name": source,
                         "common_name": common, "method": how, "date": now()})  # fmt: skip
        under: dict[str, set[str]] = defaultdict(set)
        for m in members:
            under[topic_map[m["topic"]][0]].add(m["subtopic"])
        for topic, subs in sorted(under.items()):
            sub_map = _join(client, study, embedder, field, "subtopic", sorted(subs))
            for source, (common, how) in sub_map.items():
                rows.append({"field": field, "kind": "subtopic", "parent_common_name": topic, "source_name": source,
                             "common_name": common, "method": how, "date": now()})  # fmt: skip
    embedder.flush()
    study.table("name_mapping").write(rows)
    joined = sum(1 for r in rows if r["source_name"] != r["common_name"])
    say(f"names: {len(rows)} names, {joined} joined under a common name")
    write_tables(study)


def scope_step(study: Study, say: Callable[[str], None] = print) -> None:
    """scope_no for the selected concepts (run after the selection)."""
    client = ClaudeCLI(model=study.settings.get("dedup.model", "claude-haiku-5-5"),
                       timeout=float(study.settings.get("generator.timeout_s", 900)))  # fmt: skip
    map_scope(study, client, say)
    write_tables(study)


def _join(client, study, embedder, field, kind, names) -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    if not names:
        return out
    vectors = embedder.vectors(names)
    for group in groups_of(names, vectors, NAME_THRESHOLD):
        if len(group) == 1:
            out[group[0]] = (group[0], "alone")
            continue
        for start in range(0, len(group), GROUP_MAX):
            part = group[start : start + GROUP_MAX]
            for source, common in _ask_names(client, study, field, kind, part).items():
                out[source] = (common, "model")
    return out


def map_scope(study: Study, client: ClaudeCLI, say: Callable[[str], None] = print) -> None:
    scope = load_scope()
    if not scope:
        say("scope: no scope_list.json; scope_no stays empty")
        return
    path = study.path("raw", "scope.json")
    mapping: dict[str, str] = read_json(path) if path.exists() else {}
    rows = [r for r in concepts(study) if r["selected"] and r["concept_id"] not in mapping]
    if not rows:
        return
    topic_lines = "\n".join(f"{t['no']}. {t['topic']} ({t['field']})" for t in scope)
    valid = {t["no"] for t in scope}
    say(f"scope: mapping {len(rows)} concepts")
    for start in range(0, len(rows), SCOPE_BATCH):
        batch = rows[start : start + SCOPE_BATCH]
        prompt = (f"Topics:\n{topic_lines}\n\nConcepts:\n"
                  + "\n".join(f"- {r['concept_id']}: {r['concept']} ({r['field']}; {r['topic']} / {r['subtopic']})"
                              for r in batch))  # fmt: skip
        try:
            answer = client.json(SYSTEM_SCOPE, prompt, SCHEMA_SCOPE)
        except ClaudeError as exc:
            if exc.limit:
                say(f"scope stopped: {exc}")
                break
            study.error(STEP, f"scope-{start}", str(exc))
            continue
        ids = {r["concept_id"] for r in batch}
        for pair in answer.data.get("mapping", []):
            kid, no = str(pair.get("concept_id", "")), pair.get("scope_no")
            if kid in ids and isinstance(no, int):
                mapping[kid] = str(no) if no in valid else ""
        write_json(path, mapping)


__all__ = ["join_names", "name_map", "groups_of"]
