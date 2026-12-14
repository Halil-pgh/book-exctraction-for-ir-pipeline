"""Step report: the coverage report (report/index.html), galleries and the review page.

A picture passes when blind recognition is right AND there is no scientific error AND, for
L2/L3, fidelity >= the threshold. With several repeats, a level passes when at least half its
pictures pass. Per concept and aspect:
    Full     L1 passed (a short request is enough)
    Partial  only L2 and/or L3 passed (it explains only when guided)
    None     no level passed
    Pending  not every level was measured yet
Extra flag: L1 passed but L3 failed ("ignores the request").
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from irbench.concepts import references
from irbench.store import Study, Table, now, read_json, read_jsonl
from irbench.taxonomy import Taxonomy, load_scope

LEVELS = ("L1", "L2", "L3")
STATES = ("Full", "Partial", "None", "Pending")
BOOTSTRAP = 2000
HUMAN_COLUMNS = ["image_id", "reviewer", "verdict", "note", "date"]
HUMAN_VERDICTS = ("pass", "fail", "unsure")


def _e(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "x"


def load(study: Study) -> dict[str, Any]:
    scores: dict[str, dict[str, str]] = defaultdict(dict)
    sources: dict[str, dict[str, str]] = defaultdict(dict)
    for row in study.table("scores").read():
        scores[row["image_id"]][row["measure"]] = row["value"]
        if row["raw_path"]:
            sources[row["image_id"]][row["measure"]] = row["raw_path"]
    concepts = {r["concept_id"]: r for r in study.table("concepts").read()}
    return {
        "books": study.table("books").read(),
        "chunks": study.table("chunks").read(),
        "concepts": concepts,
        "selected": {k: r for k, r in concepts.items() if r["selected"] == "true"},
        "prompts": {p["prompt_id"]: p for p in study.table("prompts").read()},
        "refs": references(study),
        "images": study.table("images").read(),
        "scores": scores,
        "raw": sources,
        "runs": {r["run_id"]: r for r in study.table("runs").read()},
        "validation": study.table("judge_validation").read(),
        "fact_check": study.table("fact_check").read(),
        "duplicates": study.table("duplicates").read(),
        "rejected": study.table("rejected").read(),
        "pairs": Table(study.path("pairwise.csv"), []).read(),
        "human": Table(study.path("human.csv"), HUMAN_COLUMNS).read(),
        "errors": study.table("errors").read(),
    }


def level_results(data: dict[str, Any], suffix: str = "") -> dict[tuple[str, str, str, str], int | None]:
    """(run_id, concept_id, aspect, level) -> 1 / 0 / None (not measured)."""
    votes: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    seen: set[tuple[str, str, str, str]] = set()
    for image in data["images"]:
        if image["concept_id"] not in data["selected"] or int(image["frame_no"] or 0) > 1:
            continue
        key = (image["run_id"], image["concept_id"], image["aspect"], image["level"])
        seen.add(key)
        value = data["scores"].get(image["image_id"], {}).get("passed" + suffix, "")
        if image["status"] != "ok" and not suffix:
            value = "0"
        if value in ("0", "1"):
            votes[key].append(int(value))
    return {key: (int(sum(votes[key]) * 2 >= len(votes[key])) if votes.get(key) else None) for key in seen}


def coverage(results: dict[tuple[str, str, str, str], int | None]) -> dict[tuple[str, str, str], str]:
    """(run_id, concept_id, aspect) -> Full / Partial / None / Pending."""
    grouped: dict[tuple[str, str, str], dict[str, int | None]] = defaultdict(dict)
    for (run, kid, aspect, level), value in results.items():
        grouped[(run, kid, aspect)][level] = value
    out = {}
    for key, levels in grouped.items():
        values = [levels.get(level) for level in LEVELS]
        if values[0] == 1:
            out[key] = "Full"
        elif 1 in values[1:]:
            out[key] = "Partial"
        elif all(v == 0 for v in values):
            out[key] = "None"
        else:
            out[key] = "Pending"
    return out


def bootstrap_share(flags: list[int], seed: int = 7) -> tuple[float, float, float]:
    """Share of 1s with a 95% bootstrap interval."""
    if not flags:
        return (float("nan"),) * 3
    arr = np.array(flags, dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(arr, size=(BOOTSTRAP, len(arr)), replace=True).mean(axis=1)
    return float(arr.mean()), float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))


def paired_difference(a: list[int], b: list[int], seed: int = 7) -> tuple[float, float, float]:
    if not a:
        return (float("nan"),) * 3
    diff = np.array(a, dtype=float) - np.array(b, dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(diff, size=(BOOTSTRAP, len(diff)), replace=True).mean(axis=1)
    return float(diff.mean()), float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))


def _pct(share: tuple[float, float, float]) -> str:
    mean, low, high = share
    if mean != mean:  # nan
        return "-"
    return f"{mean:.0%} <span class=ci>[{low:.0%}, {high:.0%}]</span>"


CSS = """
body{font:14px/1.45 system-ui,sans-serif;margin:24px auto;max-width:1200px;padding:0 16px;color:#222}
h1{font-size:22px}h2{font-size:18px;margin-top:32px;border-bottom:1px solid #ddd;padding-bottom:4px}
table{border-collapse:collapse;margin:8px 0 16px}td,th{border:1px solid #ddd;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#f4f4f4}.ci{color:#777;font-size:12px}.num{text-align:right}
.Full{background:#dff3e4}.Partial{background:#fff4d6}.None{background:#fbe1e1}.Pending{background:#eee}
details{margin:2px 0}summary{cursor:pointer}.muted{color:#777}
.bar{display:inline-block;height:10px;vertical-align:middle}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}
.card{border:1px solid #ddd;padding:6px;border-radius:4px}.card img{max-width:100%;max-height:360px;display:block;margin:auto}
.pass{color:#1a7f37;font-weight:600}.fail{color:#b42318;font-weight:600}code{font-size:12px}
"""

STATE_COLORS = {"Full": "#3a9d5d", "Partial": "#e0a800", "None": "#d64545", "Pending": "#bbb"}


def _page(title: str, body: str) -> str:
    return (f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>{_e(title)}</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")  # fmt: skip


def _bar(counts: Counter, total: int) -> str:
    if not total:
        return ""
    return "".join(f"<span class=bar title='{s}: {counts[s]}' style='width:{120 * counts[s] / total:.1f}px;"
                   f"background:{STATE_COLORS[s]}'></span>" for s in STATES if counts[s])  # fmt: skip


def write_report(study: Study, say: Callable[[str], None] = print) -> Path:
    data = load(study)
    out = study.path("report")
    (out / "gallery").mkdir(parents=True, exist_ok=True)
    taxonomy = Taxonomy.load()
    results = level_results(data)
    cover = coverage(results)
    runs = sorted({key[0] for key in cover}, key=lambda r: data["runs"].get(r, {}).get("date", ""))
    aspects = sorted({key[2] for key in cover})
    parts = [f"<h1>Coverage report: {_e(study.root.name)}</h1><p class=muted>Made: {now()}</p>"]
    parts.append(_summary_section(study, data))
    for run in runs:
        parts.append(_run_section(data, run, aspects, cover, results, taxonomy))
    if len(runs) > 1:
        parts.append(_comparison_section(data, runs, results))
    parts.append(_bias_section(data, results))
    parts.append(_validation_section(data))
    parts.append(_human_section(data))
    parts.append(_generation_section(data))
    parts.append(_scope_section(data, cover, runs, aspects))
    parts.append("<h2>Galleries</h2><ul>" + "".join(
        f"<li><a href='gallery/{slug(f)}.html'>{_e(f)}</a> ({n} concepts)</li>"
        for f, n in sorted(Counter(r["field"] for r in data["selected"].values()).items())) + "</ul>"
        "<p><a href='review.html'>Review the images one by one</a></p>")  # fmt: skip
    (out / "index.html").write_text(_page("Coverage report", "".join(parts)), encoding="utf-8")
    _galleries(data, out, cover)
    _review_page(study, data, out)
    say(f"report: {out / 'index.html'}")
    return out / "index.html"


def _summary_section(study: Study, data: dict[str, Any]) -> str:
    used = sum(1 for c in data["chunks"] if c["skipped"] != "true")
    status = Counter(i["status"] for i in data["images"])
    costs = _costs(study)
    rows = [
        ("Books", len(data["books"])), ("Chunks (used / all)", f"{used} / {len(data['chunks'])}"),
        ("Rejected candidates", len(data["rejected"])), ("Candidates dropped as duplicates", len(data["duplicates"])),
        ("Unique concepts", len(data["concepts"])), ("Selected concepts", len(data["selected"])),
        ("Prompts", len(data["prompts"])),
        ("Selected concepts by prompt writer", ", ".join(
            f"{k}: {v}" for k, v in sorted(Counter(r["model"] or "-" for r in data["selected"].values()).items())) or "-"),
        ("Generation by Codex (tokens; the subscription shows no price)", _codex_tokens(study)),
        ("Image jobs (status)", ", ".join(f"{k}: {v}" for k, v in sorted(status.items())) or "-"),
        ("Errors logged (errors.csv)", len(data["errors"])),
    ]  # fmt: skip
    cost_rows = "".join(f"<tr><td>{_e(k)}</td><td class=num>${v:.2f}</td></tr>" for k, v in costs.items())
    return ("<h2>Summary</h2><table>" + "".join(f"<tr><td>{_e(a)}</td><td>{_e(b)}</td></tr>" for a, b in rows)
            + "</table><p>Cost (claude -p: the API price equivalent, paid by the subscription; OpenRouter: real):</p>"
            f"<table>{cost_rows}</table>")  # fmt: skip


COST_NAMES = {
    "generate": "Generation (claude -p; Codex chunks have no price)", "dedup": "Dedup (claude -p)", "names": "Name joining (claude -p)",
    "numbers": "L3 number check (claude -p)", "probe": "Default probe (claude -p)",
    "fact_check": "Fact-check (OpenRouter)", "bias": "Second reference (OpenRouter)",
    "judge": "Judge (OpenRouter)", "run": "Pipeline run (as irpipe reports it)",
}  # fmt: skip


def _codex_tokens(study: Study) -> str:
    calls, used_in, used_out = 0, 0, 0
    folder = study.path("raw", "generate")
    for path in folder.glob("*.json") if folder.exists() else []:
        try:
            raw = read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if raw.get("backend") == "codex" and raw.get("ok"):
            usage = raw.get("usage") or {}
            calls += 1
            used_in += int(usage.get("input_tokens", 0) or 0)
            used_out += int(usage.get("output_tokens", 0) or 0)
    return f"{calls} chunks, {used_in:,} input and {used_out:,} output tokens" if calls else "-"


def _costs(study: Study) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for step, label in COST_NAMES.items():
        folder = study.path("raw", step)
        if not folder.exists():
            continue
        for path in folder.rglob("*.json"):
            try:
                cost = read_json(path).get("cost_usd")
            except (OSError, json.JSONDecodeError, AttributeError):
                continue
            if isinstance(cost, int | float):
                out[label] += float(cost)
    return dict(out)


def _run_section(data, run, aspects, cover, results, taxonomy: Taxonomy) -> str:
    label = data["runs"].get(run, {}).get("pipeline_label", run)
    selected = data["selected"]
    parts = [f"<h2>Run {_e(run)}</h2><p><code>{_e(label)}</code></p>"]
    head = "".join(f"<th>{_e(a)}</th>" for a in aspects)
    rows = []
    for state in STATES:
        cells = []
        for aspect in aspects:
            flags = [int(cover.get((run, k, aspect)) == state) for k in selected if (run, k, aspect) in cover]
            cells.append(f"<td class={state}>{_pct(bootstrap_share(flags))} ({sum(flags)})</td>")
        rows.append(f"<tr><th>{state}</th>{''.join(cells)}</tr>")
    ignores = {}
    for aspect in aspects:
        ignores[aspect] = [int(results.get((run, k, aspect, "L1")) == 1 and results.get((run, k, aspect, "L3")) == 0)
                           for k in selected if (run, k, aspect, "L1") in results]  # fmt: skip
    rows.append("<tr><th>Ignores the request<br><span class=muted>L1 passed, L3 failed</span></th>" + "".join(
        f"<td>{_pct(bootstrap_share(ignores[a]))} ({sum(ignores[a])})</td>" for a in aspects) + "</tr>")
    parts.append(f"<h3>Concept coverage (95% interval)</h3><table><tr><th></th>{head}</tr>{''.join(rows)}</table>")
    parts.append(_breakdowns(data, run, aspects, results))
    parts.append(_tree(data, run, aspects, cover, taxonomy))
    return "".join(parts)


def _breakdowns(data, run, aspects, results) -> str:
    selected = data["selected"]
    out = ["<h3>Breakdowns (pass rate per level)</h3>"]
    head = "<tr><th>Group</th>" + "".join(f"<th>{lvl} {_e(a)}</th>" for lvl in LEVELS for a in aspects) + "</tr>"

    def table(title: str, group_of: Callable[[dict[str, str]], str]) -> str:
        groups: dict[str, list[str]] = defaultdict(list)
        for kid, row in selected.items():
            groups[group_of(row)].append(kid)
        body = []
        for name, kids in sorted(groups.items()):
            cells = []
            for level in LEVELS:
                for aspect in aspects:
                    flags = [results[(run, k, aspect, level)] for k in kids
                             if results.get((run, k, aspect, level)) is not None]  # fmt: skip
                    cells.append(f"<td>{_pct(bootstrap_share(flags))} <span class=muted>n={len(flags)}</span></td>")
            body.append(f"<tr><td>{_e(name)}</td>{''.join(cells)}</tr>")
        return f"<details><summary>{_e(title)}</summary><table>{head}{''.join(body)}</table></details>"

    def similarity_group(row: dict[str, str]) -> str:
        try:
            value = float(row["default_similarity"])
        except ValueError:
            return "not measured"
        return "low (<0.6)" if value < 0.6 else ("medium (0.6-0.75)" if value < 0.75 else "high (>=0.75)")

    books = {b["book_id"]: b["title"] for b in data["books"]}
    out.append(table("All", lambda r: "all"))
    out.append(table("Field", lambda r: r["field"]))
    out.append(table("Similarity to the default", similarity_group))
    out.append(table("Static or stepwise", lambda r: "static" if r["is_static"] == "true" else "stepwise"))
    out.append(table("L3 number check", lambda r: r["numbers_check"] or "-"))
    out.append(table("Fact-check", lambda r: r["fact_check"] or "-"))
    out.append(table("Book", lambda r: books.get(r["book_id"], r["book_id"])))
    out.append(table("Prompt writer (generator model)", lambda r: r["model"] or "-"))
    tags: Counter = Counter()
    for image in data["images"]:
        if image["run_id"] != run:
            continue
        scores = data["scores"].get(image["image_id"], {})
        for key in ("tags_blind", "tags_ref"):
            try:
                tags.update(json.loads(scores.get(key, "[]") or "[]"))
            except json.JSONDecodeError:
                pass
        if image["status"] != "ok":
            tags[f"pipeline: {image['status']}"] += 1
        elif scores.get("prog_blank") == "1":
            tags["programmatic: blank"] += 1
        elif scores.get("prog_aspect_ok") == "0":
            tags["programmatic: wrong aspect"] += 1
        if scores.get("prog_near_copy"):
            tags["programmatic: near copy of another concept's image"] += 1
    out.append("<details><summary>Error tags</summary><table>" + "".join(
        f"<tr><td>{_e(t)}</td><td class=num>{n}</td></tr>" for t, n in tags.most_common()) + "</table></details>")
    return "".join(out)


def _tree(data, run, aspects, cover, taxonomy: Taxonomy) -> str:
    selected = data["selected"]
    tree: dict[str, dict[str, dict[str, list[str]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for kid, row in selected.items():
        tree[row["field"]][row["topic"]][row["subtopic"]].append(kid)

    def cells(kids: list[str]) -> str:
        out = []
        for aspect in aspects:
            counts = Counter(cover.get((run, k, aspect), "Pending") for k in kids)
            text = " / ".join(str(counts[s]) for s in STATES[:3])
            out.append(f"<td>{_bar(counts, len(kids))} {text}</td>")
        return "".join(out)

    head = "".join(f"<th>{_e(a)} (Full / Partial / None)</th>" for a in aspects)
    parts = [f"<h3>Field → topic → subtopic</h3><table><tr><th>Name</th><th>Concepts</th>{head}</tr>"]
    for field in sorted(set(taxonomy.fields) | set(tree)):
        topics = tree.get(field)
        if not topics:
            parts.append(f"<tr><td><b>{_e(field)}</b> <span class=muted>(no concept in the books: a content gap)"
                         f"</span></td><td class=num>0</td>{''.join('<td></td>' for _ in aspects)}</tr>")  # fmt: skip
            continue
        field_kids = [k for subs in topics.values() for ks in subs.values() for k in ks]
        parts.append(f"<tr><td><b>{_e(field)}</b></td><td class=num>{len(field_kids)}</td>{cells(field_kids)}</tr>")
        for topic, subs in sorted(topics.items()):
            topic_kids = [k for ks in subs.values() for k in ks]
            parts.append(f"<tr><td>&nbsp;&nbsp;{_e(topic)}</td><td class=num>{len(topic_kids)}</td>{cells(topic_kids)}</tr>")
            for sub, kids in sorted(subs.items()):
                parts.append(f"<tr><td class=muted>&nbsp;&nbsp;&nbsp;&nbsp;{_e(sub)}</td><td class=num>{len(kids)}</td>"
                             f"{cells(kids)}</tr>")  # fmt: skip
    parts.append("</table>")
    return "".join(parts)


def _comparison_section(data, runs, results) -> str:
    parts = ["<h2>Version comparison (paired)</h2><table><tr><th>A</th><th>B</th><th>Level</th><th>n</th>"
             "<th>A - B pass difference [95%]</th><th>A passed, B failed</th><th>A failed, B passed</th></tr>"]  # fmt: skip
    for i, a in enumerate(runs):
        for b in runs[i + 1 :]:
            for level in LEVELS:
                keys = [(k, asp) for (r, k, asp, lvl), v in results.items() if r == a and lvl == level and v is not None
                        and results.get((b, k, asp, lvl)) is not None]  # fmt: skip
                fa = [results[(a, k, asp, level)] for k, asp in keys]
                fb = [results[(b, k, asp, level)] for k, asp in keys]
                mean, low, high = paired_difference(fa, fb)
                diff = "-" if mean != mean else f"{mean:+.1%} [{low:+.1%}, {high:+.1%}]"
                win = sum(1 for x, y in zip(fa, fb, strict=True) if x > y)
                lose = sum(1 for x, y in zip(fa, fb, strict=True) if x < y)
                parts.append(f"<tr><td>{_e(a)}</td><td>{_e(b)}</td><td>{level}</td><td>{len(keys)}</td><td>{diff}</td>"
                             f"<td>{win}</td><td>{lose}</td></tr>")  # fmt: skip
    parts.append("</table>")
    if data["pairs"]:
        counts = Counter((p["run_a"], p["run_b"], p["winner"]) for p in data["pairs"])
        parts.append("<h3>Pairwise judge comparison (both orders)</h3><table><tr><th>A</th><th>B</th><th>Result</th>"
                     "<th>n</th></tr>" + "".join(f"<tr><td>{_e(a)}</td><td>{_e(b)}</td><td>{_e(w)}</td><td>{n}</td></tr>"
                                                 for (a, b, w), n in sorted(counts.items())) + "</table>")  # fmt: skip
    return "".join(parts)


def _bias_section(data, results) -> str:
    second = level_results(data, "@second")
    keys = [k for k, v in second.items() if v is not None and results.get(k) is not None]
    parts = ["<h2>Bias measure</h2><p>For these concepts the reference was written a second time by a model of"
             " another family. The same images were scored against both references.</p>"]  # fmt: skip
    if not keys:
        return "".join(parts) + "<p class=muted>Not measured yet.</p>"
    a = [results[k] for k in keys]
    b = [second[k] for k in keys]
    mean, low, high = paired_difference(a, b)
    agree = sum(1 for x, y in zip(a, b, strict=True) if x == y) / len(keys)
    parts.append(f"<table><tr><td>Level-aspect units</td><td>{len(keys)}</td></tr>"
                 f"<tr><td>Pass rate, Claude reference</td><td>{np.mean(a):.1%}</td></tr>"
                 f"<tr><td>Pass rate, second reference</td><td>{np.mean(b):.1%}</td></tr>"
                 f"<tr><td>Difference [95%]</td><td>{mean:+.1%} [{low:+.1%}, {high:+.1%}]</td></tr>"
                 f"<tr><td>Same verdict</td><td>{agree:.1%}</td></tr></table>")  # fmt: skip
    return "".join(parts)


VALIDATION_NAMES = {
    "mirror": "Mirrored image", "cover": "Middle covered", "erase_label": "Label erased",
    "change_number": "Number changed", "mismatch": "Another concept's reference",
    "repeat": "Repeat consistency (same verdict)",
}  # fmt: skip


def _validation_section(data) -> str:
    rows = data["validation"]
    parts = ["<h2>Judge validation</h2>"]
    if not rows:
        return "".join(parts) + "<p class=muted>Not done yet (<code>irbench validate-judge</code>).</p>"
    counts: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        if row["caught"] in ("0", "1"):
            counts["repeat" if row["kind"].startswith("repeat") else row["kind"]].append(int(row["caught"]))
    parts.append("<table><tr><th>Trial</th><th>Caught [95%]</th><th>n</th></tr>" + "".join(
        f"<tr><td>{_e(VALIDATION_NAMES.get(k, k))}</td><td>{_pct(bootstrap_share(v))}</td><td>{len(v)}</td></tr>"
        for k, v in sorted(counts.items())) + "</table>")  # fmt: skip
    return "".join(parts)


def _human_section(data) -> str:
    human = data["human"]
    parts = ["<h2>Human review</h2>"]
    if not human:
        return "".join(parts) + ("<p class=muted>None yet. Review the images in <a href='review.html'>review.html</a>,"
                                 " download the CSV and add it with <code>irbench add-human &lt;csv&gt;</code>.</p>")
    judge = {i: s.get("passed", "") for i, s in data["scores"].items()}
    by_person: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in human:
        if row["verdict"] in ("pass", "fail") and judge.get(row["image_id"]) in ("0", "1"):
            by_person[row["reviewer"]].append((row["verdict"], "pass" if judge[row["image_id"]] == "1" else "fail"))
    parts.append("<table><tr><th>Reviewer</th><th>Verdicts</th><th>Same as the judge</th><th>Judge passed,"
                 " human failed</th><th>Judge failed, human passed</th></tr>")  # fmt: skip
    for person, pairs in sorted(by_person.items()):
        same = sum(1 for h, j in pairs if h == j)
        loose = sum(1 for h, j in pairs if j == "pass" and h == "fail")
        strict = sum(1 for h, j in pairs if j == "fail" and h == "pass")
        parts.append(f"<tr><td>{_e(person)}</td><td>{len(pairs)}</td><td>{same / len(pairs):.0%}</td><td>{loose}</td>"
                     f"<td>{strict}</td></tr>")  # fmt: skip
    parts.append("</table>")
    people = sorted({r["reviewer"] for r in human})
    if len(people) >= 2:
        first = {r["image_id"]: r["verdict"] for r in human if r["reviewer"] == people[0]}
        second = {r["image_id"]: r["verdict"] for r in human if r["reviewer"] == people[1]}
        common = [i for i in first if i in second and first[i] in ("pass", "fail") and second[i] in ("pass", "fail")]
        if common:
            kappa = cohen_kappa([first[i] for i in common], [second[i] for i in common])
            parts.append(f"<p>{_e(people[0])} and {_e(people[1])} on {len(common)} common images:"
                         f" Cohen's kappa = {kappa:.2f}</p>")  # fmt: skip
    return "".join(parts)


def cohen_kappa(a: list[str], b: list[str]) -> float:
    labels = sorted(set(a) | set(b))
    n = len(a)
    observed = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n
    expected = sum((a.count(lab) / n) * (b.count(lab) / n) for lab in labels)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def _fact_check_group(value: str) -> str:
    if value == "consistent":
        return "consistent"
    if "disagree" in value:
        return "disagreement"
    return "unsure" if value else "not checked"


def _generation_section(data) -> str:
    parts = ["<h2>Generation checks</h2>"]
    concepts = data["selected"].values()
    checked = Counter(_fact_check_group(r["fact_check"]) for r in concepts)
    numbers = Counter(r["numbers_check"] or "-" for r in concepts)
    proposals = Counter(r["field_proposal"] for r in data["concepts"].values() if r["field"] == "Other")
    parts.append("<table><tr><th>Fact-check (another model family)</th><td>" + ", ".join(
        f"{_e(k)}: {v}" for k, v in sorted(checked.items())) + "</td></tr><tr><th>L3 number check</th><td>" + ", ".join(
        f"{_e(k)}: {v}" for k, v in sorted(numbers.items())) + "</td></tr></table>")  # fmt: skip
    reasons = Counter(re.sub(r"[:(].*", "", p).strip() for r in data["rejected"] for p in json.loads(r["problems"] or "[]"))
    if reasons:
        parts.append("<details><summary>Why candidates were rejected</summary><table>" + "".join(
            f"<tr><td>{_e(k)}</td><td class=num>{v}</td></tr>" for k, v in reasons.most_common()) + "</table></details>")
    if proposals:
        parts.append("<h3>Proposed new fields (Other)</h3><p>To approve one: <code>irbench add-field \"Name\"</code></p>"
                     "<table>" + "".join(f"<tr><td>{_e(k)}</td><td class=num>{v}</td></tr>"
                                         for k, v in proposals.most_common()) + "</table>")  # fmt: skip
    if data["fact_check"]:
        parts.append("<details><summary>Fact-check disagreements (fact_check.csv)</summary><table><tr><th>Concept</th>"
                     "<th>Kind</th><th>Statement</th><th>Verdict</th><th>Reason</th></tr>" + "".join(
                         f"<tr><td>{_e(r['concept_id'])}</td><td>{_e(r['kind'])}</td><td>{_e(r['statement'])}</td>"
                         f"<td>{_e(r['verdict'])}</td><td>{_e(r['reason'])}</td></tr>" for r in data["fact_check"][:500])
                     + "</table></details>")  # fmt: skip
    return "".join(parts)


def _scope_section(data, cover, runs, aspects) -> str:
    scope = load_scope()
    if not scope:
        return ""
    run = runs[-1] if runs else None
    by_no: dict[str, list[str]] = defaultdict(list)
    for kid, row in data["selected"].items():
        if row["scope_no"]:
            by_no[row["scope_no"]].append(kid)
    head = "".join(f"<th>{_e(a)}</th>" for a in aspects)
    rows = []
    for topic in scope:
        kids = by_no.get(str(topic["no"]), [])
        cells = ""
        for aspect in aspects:
            counts = Counter(cover.get((run, k, aspect), "Pending") for k in kids) if run else Counter()
            cells += f"<td>{_bar(counts, len(kids))} {' / '.join(str(counts[s]) for s in STATES[:3]) if kids else ''}</td>"
        rows.append(f"<tr class={'None' if not kids else ''}><td>{topic['no']}</td><td>{_e(topic['topic'])}</td>"
                    f"<td>{_e(topic['field'])}</td><td class=num>{len(kids)}</td>{cells}</tr>")  # fmt: skip
    empty = sum(1 for t in scope if not by_no.get(str(t["no"])))
    return (f"<h2>The video project's scope list ({len(scope)} topics)</h2><p>{empty} topics have no concept.</p>"
            f"<details><summary>Table</summary><table><tr><th>No</th><th>Topic</th><th>Field</th><th>Concepts</th>"
            f"{head}</tr>{''.join(rows)}</table></details>")  # fmt: skip


def _image_entries(data) -> dict[str, list[dict[str, str]]]:
    by_concept: dict[str, list[dict[str, str]]] = defaultdict(list)
    for image in data["images"]:
        if image["concept_id"] in data["selected"]:
            by_concept[image["concept_id"]].append(image)
    return by_concept


def _verdict(scores: dict[str, str]) -> str:
    value = scores.get("passed", "")
    if value == "1":
        return "<span class=pass>passed</span>"
    if value == "0":
        return "<span class=fail>failed</span>"
    return "<span class=muted>not judged</span>"


GALLERY_MEASURES = ("blind_correct", "science_error", "fidelity", "L3_number_match", "rubric_readability",
                    "rubric_teaching", "rubric_layout", "tags_blind", "tags_ref", "blind_open_answer")  # fmt: skip


def _galleries(data, out: Path, cover) -> None:
    by_concept = _image_entries(data)
    by_field: dict[str, list[str]] = defaultdict(list)
    for kid, row in data["selected"].items():
        by_field[row["field"]].append(kid)
    for field, kids in by_field.items():
        parts = [f"<p><a href='../index.html'>← report</a></p><h1>{_e(field)}</h1>"]
        for kid in sorted(kids, key=lambda k: (data["selected"][k]["topic"], data["selected"][k]["subtopic"], k)):
            row = data["selected"][kid]
            ref = data["refs"].get(kid, {})
            states = ", ".join(f"{asp}: {st}" for (r, k, asp), st in sorted(cover.items()) if k == kid)
            parts.append(f"<h2 id='{_e(kid)}'>{_e(row['concept'])} <span class=muted>({_e(kid)})</span></h2>"
                         f"<p class=muted>{_e(row['topic'])} / {_e(row['subtopic'])} · {_e(states)}"
                         f" · prompts written by {_e(row['model'] or '-')}</p>"
                         f"<details><summary>Hidden reference</summary><pre>{_e(json.dumps(ref, indent=1, ensure_ascii=False))}"
                         "</pre></details><div class=g>")  # fmt: skip
            for image in sorted(by_concept.get(kid, []), key=lambda i: (i["level"], i["aspect"], i["run_id"], i["repeat_no"])):
                scores = data["scores"].get(image["image_id"], {})
                prompt = data["prompts"].get(image["prompt_id"], {}).get("prompt", "")
                pic = f"<img loading=lazy src='../../{_e(image['file_path'])}'>" if image["file_path"] else (
                    f"<p class=fail>no image: {_e(image['status'])}</p>")
                details = "".join(f"<tr><td>{_e(k)}</td><td>{_e(scores.get(k, ''))}</td></tr>"
                                  for k in GALLERY_MEASURES if scores.get(k, "") != "")  # fmt: skip
                parts.append(f"<div class=card><b>{image['level']}</b> {_e(image['aspect'])} · {_e(image['run_id'])}"
                             f" · {_verdict(scores)}<p>{_e(prompt)}</p>{pic}<details><summary>Scores</summary>"
                             f"<table>{details}</table></details></div>")  # fmt: skip
            parts.append("</div>")
        (out / "gallery" / f"{slug(field)}.html").write_text(_page(field, "".join(parts)), encoding="utf-8")


REVIEW_JS = r"""
const KEY = 'irbench-review-' + STUDY;
let state = JSON.parse(localStorage.getItem(KEY) || '{}');
let i = 0, filter = 'all';
const $ = s => document.querySelector(s);
function list(){ return ITEMS.filter(x => filter==='all' || (filter==='todo' && !state[x.image_id]) ||
  (filter==='passed' && x.judge==='1') || (filter==='failed' && x.judge==='0')); }
function show(){
  const items = list(); if(!items.length){ $('#card').innerHTML='<p>No images to show.</p>'; return; }
  i = Math.max(0, Math.min(i, items.length-1)); const x = items[i]; const s = state[x.image_id] || {};
  const done = Object.keys(state).length;
  $('#count').textContent = `${i+1} / ${items.length} (reviewed: ${done} / ${ITEMS.length})`;
  const esc = t => String(t ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  $('#card').innerHTML = `<div class=row><div class=pic>${x.img ? `<img src="../${esc(x.img)}">` : '<p>no image</p>'}</div>
   <div class=info><p><b>${esc(x.level)}</b> · ${esc(x.aspect)} · ${esc(x.field)} · <code>${esc(x.image_id)}</code></p>
   <p class=prompt>${esc(x.prompt)}</p><p><b>Concept:</b> ${esc(x.concept)}</p>
   <p><b>Judge:</b> ${x.judge==='1'?'<span class=pass>passed</span>':x.judge==='0'?'<span class=fail>failed</span>':'not judged'}
   ${x.fidelity!==''?` · fidelity ${esc(x.fidelity)}`:''} · blind answer: ${esc(x.blind)}</p>
   <details><summary>Expected items and checks</summary><ul>${x.items.map(o=>`<li>${esc(o)}</li>`).join('')}</ul></details>
   <p><b>Your verdict:</b> ${s.verdict ? esc(s.verdict) : '-'}</p>
   <textarea id=note placeholder="Note (optional)">${esc(s.note||'')}</textarea></div></div>`;
}
function decide(k){ const x = list()[i]; if(!x) return; state[x.image_id] = {verdict:k, note:$('#note').value,
  reviewer:$('#who').value, date:new Date().toISOString()}; localStorage.setItem(KEY, JSON.stringify(state)); i++; show(); }
function csv(){ const rows=[['image_id','reviewer','verdict','note','date']];
  for(const [id,s] of Object.entries(state)) rows.push([id,s.reviewer,s.verdict,s.note,s.date]);
  const text = rows.map(r=>r.map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')).join('\n');
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));
  a.download='human_verdicts_'+($('#who').value||'reviewer')+'.csv'; a.click(); }
document.addEventListener('keydown', e => { if(e.target.tagName==='TEXTAREA'||e.target.tagName==='INPUT') return;
  if(e.key==='p') decide('pass'); if(e.key==='f') decide('fail'); if(e.key==='u') decide('unsure');
  if(e.key==='ArrowRight'){i++;show();} if(e.key==='ArrowLeft'){i--;show();} });
$('#who').value = localStorage.getItem(KEY+'-who') || '';
$('#who').addEventListener('change', () => localStorage.setItem(KEY+'-who', $('#who').value));
$('#filter').addEventListener('change', e => { filter = e.target.value; i = 0; show(); });
show();
"""

REVIEW_CSS = """
.row{display:flex;gap:16px}.pic{flex:1 1 55%}.pic img{max-width:100%;max-height:80vh;border:1px solid #ccc}
.info{flex:1 1 45%}.prompt{font-size:16px;background:#f7f7f7;padding:8px}textarea{width:100%;height:60px}
button{font-size:14px;padding:6px 12px;margin-right:6px}
"""


def _review_page(study: Study, data, out: Path) -> None:
    items = []
    for image in sorted(data["images"], key=lambda i: i["image_id"]):
        if image["concept_id"] not in data["selected"]:
            continue
        scores = data["scores"].get(image["image_id"], {})
        ref = data["refs"].get(image["concept_id"], {})
        level = image["level"]
        expected = [f"Expected: {x}" for x in (ref.get("expected_items", {}).get(level) or [])]
        expected += [f"Must be true: {x}" for x in ref.get("fact_checks", [])]
        expected += [f"Must not show: {x}" for x in ref.get("must_not_show", [])]
        concept = data["selected"][image["concept_id"]]
        items.append({
            "image_id": image["image_id"], "img": image["file_path"], "level": level, "aspect": image["aspect"],
            "field": concept["field"], "concept": concept["concept"],
            "prompt": data["prompts"].get(image["prompt_id"], {}).get("prompt", ""), "judge": scores.get("passed", ""),
            "fidelity": scores.get("fidelity", ""), "blind": scores.get("blind_open_answer", ""), "items": expected,
        })  # fmt: skip
    body = ("<p><a href='index.html'>← report</a></p><h1>Image review</h1>"
            "<p>Keys: <b>p</b> pass · <b>f</b> fail · <b>u</b> unsure · ← → move. Verdicts are kept in this"
            " browser; when done, download the CSV and add it with <code>irbench add-human &lt;csv&gt;</code>.</p>"
            "<p>Reviewer: <input id=who placeholder='your name'> Show: <select id=filter><option value=all>all</option>"
            "<option value=todo>not reviewed</option><option value=passed>judge passed</option>"
            "<option value=failed>judge failed</option></select> <span id=count></span></p>"
            "<p><button onclick=\"decide('pass')\">Pass (p)</button><button onclick=\"decide('fail')\">Fail (f)</button>"
            "<button onclick=\"decide('unsure')\">Unsure (u)</button><button onclick='i--;show()'>←</button>"
            "<button onclick='i++;show()'>→</button><button onclick='csv()'>Download CSV</button></p><div id=card></div>"
            f"<script>const STUDY={json.dumps(study.root.name)};const ITEMS={json.dumps(items, ensure_ascii=False)};"
            f"{REVIEW_JS}</script>")  # fmt: skip
    page = _page("Image review", body).replace("</style>", REVIEW_CSS + "</style>")
    (out / "review.html").write_text(page, encoding="utf-8")


def add_human(study: Study, csv_path: Path) -> int:
    import csv

    table = Table(study.path("human.csv"), HUMAN_COLUMNS)
    rows = {(r["image_id"], r["reviewer"]): r for r in table.read()}
    added = 0
    with csv_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if not row.get("image_id") or row.get("verdict") not in HUMAN_VERDICTS:
                continue
            key = (row["image_id"], row.get("reviewer", ""))
            added += key not in rows
            rows[key] = {k: row.get(k, "") for k in HUMAN_COLUMNS}
    table.write(sorted(rows.values(), key=lambda r: (r["image_id"], r["reviewer"])))
    return added


__all__ = ["write_report", "add_human", "coverage", "level_results", "bootstrap_share", "read_jsonl"]
