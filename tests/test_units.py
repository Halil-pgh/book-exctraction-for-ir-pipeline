"""Unit tests: chunking, checks, JSON, selection, judge scores, coverage, image checks."""

from __future__ import annotations


import pytest
from PIL import Image

from irbench import checks, chunking, imagecheck
from irbench.judge import passed, score, Call
from irbench.llm import claude
from irbench.llm.jsonx import JSONNotFound, extract
from irbench.report import bootstrap_share, cohen_kappa, coverage
from irbench.select import choose
from irbench.validate import bend


# chunking ---------------------------------------------------------------------------------

@pytest.mark.parametrize("title, clean", [
    ("16.1 Traveling Waves", "Traveling Waves"),
    ("Chapter 3 Groups", "Groups"),
    ("A Randomized Binary Search Tree", "A Randomized Binary Search Tree"),
    ("Primality and Factoring", "Primality and Factoring"),
    ("IV. Limits", "Limits"),
    ("A.1 Notation", "Notation"),
])  # fmt: skip
def test_clean_title_keeps_first_words(title, clean):
    assert chunking.clean_title(title) == clean


@pytest.mark.parametrize("title, skipped", [
    ("Exercises", True), ("Chapter Review", True), ("Additional Exercises: Primality and Factoring", True),
    ("Key Concepts and Summary", True), ("Hints and Solutions to Selected Exercises", True), ("Index", True),
    ("Solutions and Colloids", False), ("Solution of Quadratic Equations", False), ("Subgroups", False),
    ("Introduction to Demand and Supply", False),
])  # fmt: skip
def test_skipped_titles(title, skipped):
    assert chunking.is_skipped_title(title) is skipped


def test_same_page_bookmarks_become_one_chunk():
    entries = [
        chunking.Entry(0, "16 Waves", 10, "16 Waves"),
        chunking.Entry(1, "Outline", 10, "16 Waves"),
        chunking.Entry(1, "Introduction", 10, "16 Waves"),
        chunking.Entry(1, "16.1 Traveling Waves", 11, "16 Waves"),
        chunking.Entry(1, "Exercises", 15, "16 Waves"),
    ]
    chunks = chunking.chunks_from_outline(entries, 60)
    assert [(c.title, c.start, c.end, c.skipped) for c in chunks] == [
        ("Introduction", 10, 10, False), ("Traveling Waves", 11, 14, False), ("Exercises", 15, 60, True)]
    assert chunks[1].chapter == "Waves"


def test_weighted_median_ignores_many_short_entries():
    assert chunking.weighted_median([1] * 20 + [100] * 4) == 100


def test_split_by_chars():
    pages = ["x" * 100] * 10
    parts = chunking.split_by_chars(chunking.Chunk("c", "t", 1, 10, "bookmarks"), pages, 350)
    assert [(p.start, p.end) for p in parts] == [(1, 3), (4, 6), (7, 9), (10, 10)]


# checks -------------------------------------------------------------------------------------

GOOD = {
    "field": "Physics: Waves and Optics", "field_proposal": "", "topic": "Sound", "subtopic": "The Doppler Effect",
    "concept": "the Doppler shift for a moving source",
    "L2": "I don't get why a moving source changes the pitch for people ahead of it but not for the source itself.",
    "L3": ("A train sounds a horn of frequency 150 Hz while moving at 35.0 m/s through still air where sound travels "
           "at 340 m/s. How do I find what a person beside the tracks hears while it approaches and after it passes?"),
    "L3_source_pages": [856], "L3_missing_value": False, "source_pages": [852, 853],
    "main_idea": "Motion squeezes the waves ahead.", "expected_items_L2": ["a", "b"],
    "expected_items_L3": ["150 Hz", "35 m/s", "167 Hz"], "fact_checks": ["x", "y"],
    "must_not_show": ["z"], "blind_answer": "The Doppler effect",
    "blind_distractors": ["Beats", "Resonance", "Interference"], "is_static": True,
    "expected_steps": [], "reason": "core",
}  # fmt: skip
FIELDS = ["Physics: Waves and Optics"]


def test_good_concept_passes():
    assert checks.check(GOOD, FIELDS, "unrelated text", set(), (852, 857)) == []


def test_copied_text_and_book_references_are_found():
    bad = dict(GOOD, L2="As shown above in Example 4.1, I don't get why the horn sounds higher when the train comes.")
    source = "the horn moves through still air where sound travels at 340 m/s in this case"
    problems = checks.check(dict(bad, L3=GOOD["L3"]), FIELDS, source, checks.ngrams(source), (852, 857))
    text = " ".join(problems)
    assert "refers to the book" in text and "has a digit" in text and "copies the book" in text


def test_picture_orders_and_wrong_field():
    bad = dict(GOOD, field="Cooking", L3=GOOD["L3"] + " Please make an animation of it.")
    problems = " ".join(checks.check(bad, FIELDS, "", set(), (852, 857)))
    assert "field not in the list" in problems and "picture/format orders" in problems


def test_numbers_and_missing_numbers():
    assert checks.numbers("150 Hz, 35.0 m/s and 1,000 people") == ["150", "35.0", "1000"]
    assert checks.missing_numbers("radius 3 cm and rate 2 cm", "rate is 2 cm3/sec") == ["3"]


def test_l1_template():
    assert checks.l1_prompt("the Doppler effect.") == "I don't understand the Doppler effect."


# JSON and claude results ------------------------------------------------------------------------

def test_extract_json_variants():
    assert extract('{"a": 1}') == {"a": 1}
    assert extract('Here:\n```json\n{"a": 2}\n```') == {"a": 2}
    assert extract('text {"a": {"b": "}"}} more') == {"a": {"b": "}"}}
    with pytest.raises(JSONNotFound):
        extract("no json")


def test_claude_result_parsing():
    ok = claude.parse_result({"subtype": "success", "is_error": False, "result": "{}",
                              "structured_output": {"x": 1}, "total_cost_usd": 0.5}, 0, "", "")  # fmt: skip
    assert ok.data == {"x": 1} and ok.cost_usd == 0.5
    with pytest.raises(claude.ClaudeError) as err:
        claude.parse_result({"subtype": "error", "is_error": True, "result": "Claude usage limit reached"}, 1, "", "")
    assert err.value.limit
    with pytest.raises(claude.ClaudeError):
        claude.parse_result(None, 1, "", "boom")


def test_claude_cli_with_fake_command(fake_claude):
    answer = claude.ClaudeCLI(model="m").json("system", "prompt", {
        "type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]})
    assert answer.data == {"n": 0} and answer.cost_usd == 0.001


# selection ------------------------------------------------------------------------------------

def _rows(spec):
    rows = []
    for field, topic, alt, n in spec:
        rows += [{"concept_id": f"{field}-{topic}-{alt}-{i}", "field": field, "topic": topic, "subtopic": alt}
                 for i in range(n)]
    return rows


def test_selection_keeps_every_group_and_is_stable():
    rows = _rows([("A", "k1", "s1", 10), ("A", "k1", "s2", 10), ("A", "k2", "s1", 2), ("B", "k3", "s1", 5)])
    picked = choose(rows, 10, seed=7)
    assert len(picked) == 10 and picked == choose(rows, 10, seed=7)
    groups = {tuple(p.split("-")[:2]) for p in picked}
    assert groups == {("A", "k1"), ("A", "k2"), ("B", "k3")}
    k1 = [p for p in picked if p.startswith("A-k1")]
    assert {p.split("-")[2] for p in k1} == {"s1", "s2"}  # spread over sections


def test_selection_with_fewer_places_than_groups_takes_fields_in_turn():
    rows = _rows([("A", f"k{i}", "s", 1) for i in range(5)] + [("B", "k9", "s", 1)])
    picked = choose(rows, 2, seed=1)
    assert {p.split("-")[0] for p in picked} == {"A", "B"}
    assert choose(rows, None, seed=1) == [r["concept_id"] for r in rows]


# judge scores ---------------------------------------------------------------------------------

def _call(name, data, extra=None):
    return Call(name, f"{name}_v1", None, data, "m", extra)


def test_score_l3_pass_and_fail():
    blind = _call("blind_open", {"texts": ["150 Hz", "35.0 m/s"], "open_answer": "Doppler",
                               "rubric": {"readability": {"score": "yes"}, "layout": {"score": "partly"}}})  # fmt: skip
    choice = _call("blind_choice", {"choice": "B"}, {"answer_letter": "B"})
    checks_list = [["F1", "F", "a"], ["M1", "M", "b"], ["B1", "B", "c"], ["B2", "B", "d"]]
    good = _call("referenced", {"checks": [{"no": "F1", "verdict": "consistent"}, {"no": "M1", "verdict": "no"},
                                               {"no": "B1", "verdict": "yes"}, {"no": "B2", "verdict": "yes"}]},
                 {"checks": checks_list})  # fmt: skip
    request = "A horn of 150 Hz moves at 35.0 m/s; sound is 340 m/s."
    result = score("L3", request, blind, choice, good, 0.8)
    assert result["passed"] == 1 and result["fidelity"] == 1.0 and result["rubric_layout"] == 0.5
    assert result["L3_number_match"] == pytest.approx(2 / 3, abs=1e-3)
    bad = _call("referenced", {"checks": [{"no": "F1", "verdict": "contradicts"}, {"no": "M1", "verdict": "no"},
                                              {"no": "B1", "verdict": "yes"}, {"no": "B2", "verdict": "no"}]},
                {"checks": checks_list})  # fmt: skip
    result = score("L3", request, blind, choice, bad, 0.8)
    assert result["passed"] == 0 and result["science_error"] == 1 and result["fidelity"] == 0.5


def test_missing_judge_answers_leave_pass_unknown():
    assert passed("L2", {"blind_correct": 1, "science_error": 0}, 0.8) == ""
    assert passed("L1", {"blind_correct": 1, "science_error": 0}, 0.8) == 1
    half = _call("referenced", {"checks": [{"no": "F1", "verdict": "consistent"}]},
                 {"checks": [["F1", "F", "a"], ["F2", "F", "b"], ["M1", "M", "c"]]})  # fmt: skip
    assert "science_error" not in score("L1", "x", None, None, half, 0.8)


# coverage -------------------------------------------------------------------------------------

def test_coverage_states():
    r = {}
    for kid, values in {"full": (1, 0, 0), "partial": (0, 0, 1), "none": (0, 0, 0), "pending": (0, None, 0)}.items():
        for level, value in zip(("L1", "L2", "L3"), values, strict=True):
            r[("run", kid, "9:16", level)] = value
    states = coverage(r)
    assert {k[1]: v for k, v in states.items()} == {"full": "Full", "partial": "Partial", "none": "None", "pending": "Pending"}


def test_bootstrap_and_kappa():
    mean, low, high = bootstrap_share([1, 0, 1, 1])
    assert mean == 0.75 and 0 <= low <= mean <= high <= 1
    assert cohen_kappa(["passed", "failed"], ["passed", "failed"]) == 1.0


# image checks and bending -------------------------------------------------------------------------

def test_image_measures(tmp_path):
    blank = tmp_path / "blank.png"
    Image.new("RGB", (900, 1600), "white").save(blank)
    m = imagecheck.measure(blank, "9:16")
    assert m["prog_blank"] == 1 and m["prog_aspect_ok"] == 1
    assert imagecheck.measure(blank, "16:9")["prog_aspect_ok"] == 0
    hashes = {"a": ("k1", 0b1010), "b": ("k2", 0b1011), "c": ("k1", 0b1010)}
    assert imagecheck.near_copies(hashes) == {"a": "b", "b": "a", "c": "b"}


def test_bend_kinds(tmp_path):
    import random

    source = tmp_path / "s.png"
    img = Image.new("RGB", (400, 400), "white")
    img.paste((0, 0, 0), (40, 40, 120, 80))
    img.paste((200, 0, 0), (150, 150, 260, 260))
    img.save(source)
    boxes = {"numbers": [{"text": "150", "box": [100, 100, 300, 200]}],
             "labels": [{"text": "source", "box": [100, 100, 300, 200]}]}  # fmt: skip
    for kind in ("mirror", "cover", "erase_label", "change_number"):
        target = tmp_path / f"{kind}.png"
        assert bend(source, kind, target, boxes, random.Random(1))
        assert Image.open(target).tobytes() != Image.open(source).tobytes()
    assert bend(source, "erase_label", tmp_path / "x.png", {"labels": []}, random.Random(1)) is None

