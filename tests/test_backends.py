"""Claude and Codex as generators: the Codex client, the split and the hand-over at a limit."""

from __future__ import annotations

import pytest

from irbench.config import Settings
from irbench.generate import generate
from irbench.llm.claude import ClaudeError
from irbench.llm.clients import cli, split_backend
from irbench.llm.codex import CodexCLI, parse_events
from irbench.store import Study, read_json, write_jsonl

BOOK = "abcdef123456"
CHUNKS = [f"{BOOK[:6]}-c{n:04d}" for n in range(1, 13)]


def test_split_is_fixed_by_key_and_follows_the_share():
    keys = [f"k{n}" for n in range(2000)]
    first = [split_backend(k, 0.5) for k in keys]
    assert first == [split_backend(k, 0.5) for k in keys]
    assert 0.45 < first.count("codex") / len(keys) < 0.55
    assert {split_backend(k, 0.0) for k in keys} == {"claude"}
    assert {split_backend(k, 1.0) for k in keys} == {"codex"}


def test_sample_spreads_over_books_and_is_fixed():
    from irbench.generate import sample

    chunks = [{"chunk_id": f"{b}-c{n:04d}", "book_id": b, "chars": "9000" if n else "100"}
              for b in ("aa", "bb", "cc") for n in range(6)]  # fmt: skip
    first = sample(chunks, 4, 7)
    assert first == sample(chunks, 4, 7)
    assert len(first) == 4 and len({c["book_id"] for c in first[:3]}) == 3
    assert all(c["chars"] == "9000" for c in first)
    assert len(sample(chunks, 100, 7)) == 15


def test_client_factory_picks_the_backend():
    settings = Settings({"codex": {"model": "gpt-x", "effort": "low"},
                         "dedup": {"backend": "codex", "model": "claude-haiku-5-5"},
                         "numbers": {"model": "claude-sonnet-5-5", "codex_model": "gpt-y"}})  # fmt: skip
    dedup = cli(settings, "dedup")
    assert isinstance(dedup, CodexCLI) and dedup.model == "gpt-x" and dedup.effort == "low"
    numbers = cli(settings, "numbers")
    assert numbers.name == "claude" and numbers.model == "claude-sonnet-5-5"
    assert cli(settings, "numbers", "codex").model == "gpt-y"
    with pytest.raises(ValueError):
        cli(settings, "numbers", "gemini")


def test_codex_events_parsing():
    ok = ('{"type":"item.completed","item":{"type":"agent_message","text":"{\\"a\\": 1}"}}\n'
          '{"type":"turn.completed","usage":{"input_tokens":7}}\n')  # fmt: skip
    answer = parse_events(ok, "", 0, "")
    assert answer.data == {"a": 1} and answer.usage == {"input_tokens": 7}
    assert parse_events("", "", 0, '{"b": 2}').data == {"b": 2}
    limit = '{"type":"error","message":"You\'ve hit your usage limit. Try again later."}\n'
    with pytest.raises(ClaudeError) as caught:
        parse_events(limit, "", 1, "")
    assert caught.value.limit
    with pytest.raises(ClaudeError) as caught:
        parse_events("", "boom", 2, "")
    assert not caught.value.limit and not caught.value.unavailable
    with pytest.raises(ClaudeError) as caught:
        parse_events("", "Error: Not logged in. Run `codex login` or set CODEX_API_KEY.", 1, "")
    assert caught.value.unavailable and not caught.value.limit


def test_codex_cli_with_fake_command(fake_codex, tmp_path):
    schema = {"type": "object", "properties": {"x": {"type": "string", "enum": ["yes", "no"]}},
              "required": ["x"], "additionalProperties": False}  # fmt: skip
    client = CodexCLI(model="gpt-test", effort="low", timeout=30)
    assert client.json("system", "prompt", schema).data == {"x": "yes"}
    image = tmp_path / "page.png"
    image.write_bytes(b"png")
    assert f"--image={image.resolve()}" in client.command(tmp_path, [image])
    assert client.json_with_images("system", "prompt", [image], schema).data == {"x": "yes"}


@pytest.fixture
def chunked(study: Study) -> Study:
    study = Study.create(study.root, {"generator": {"backend": "split", "codex_share": 0.5, "jobs": 2}})
    study.table("books").append([{"book_id": BOOK, "title": "Test Book", "pages": 12,
                                  "source_path": "/nonexistent.pdf", "has_text": True}])  # fmt: skip
    study.table("chunks").append([{"chunk_id": cid, "book_id": BOOK, "chapter_title": "Ch", "section_title": f"S{n}",
                                   "page_start": n, "page_end": n, "chars": 100, "method": "bookmarks",
                                   "skipped": False} for n, cid in enumerate(CHUNKS, start=1)])  # fmt: skip
    write_jsonl(study.path("text", f"{BOOK}.jsonl"), [
        {"book_id": BOOK, "page_no": n, "text": f"Page {n} text.", "is_empty": False} for n in range(1, 13)])
    return study


def backends(study: Study) -> dict[str, str]:
    return {cid: read_json(study.raw("generate", cid)).get("backend", "") for cid in CHUNKS
            if study.raw_done("generate", cid)}  # fmt: skip


def test_generate_split(chunked: Study, fake_claude, fake_codex):
    assert generate(chunked, say=lambda _: None) is None
    got = backends(chunked)
    assert got == {cid: split_backend(cid, 0.5) for cid in CHUNKS}
    assert set(got.values()) == {"claude", "codex"}


def test_generate_hands_over_at_a_limit(chunked: Study, fake_claude, fake_codex):
    fake_claude.with_name("claude.limit").write_text("")
    said: list[str] = []
    assert generate(chunked, say=said.append) is None
    assert set(backends(chunked).values()) == {"codex"} and len(backends(chunked)) == len(CHUNKS)
    assert any("claude hit its limit" in line for line in said)


def test_generate_stops_when_both_hit_a_limit(chunked: Study, fake_claude, fake_codex):
    fake_claude.with_name("claude.limit").write_text("")
    fake_codex.with_name("codex.limit").write_text("")
    stop = generate(chunked, say=lambda _: None)
    assert stop and "no backend left" in stop
    assert backends(chunked) == {}


def test_generate_without_codex_installed_uses_claude(chunked: Study, fake_claude, monkeypatch):
    monkeypatch.setattr("irbench.llm.codex.COMMAND", "codex-not-installed-here")
    said: list[str] = []
    assert generate(chunked, say=said.append) is None
    assert set(backends(chunked).values()) == {"claude"} and len(backends(chunked)) == len(CHUNKS)
    assert any("codex is not installed; claude takes its chunks" in line for line in said)


def test_generate_with_codex_logged_out_uses_claude(chunked: Study, fake_claude, fake_codex):
    fake_codex.with_name("codex.nologin").write_text("")
    said: list[str] = []
    assert generate(chunked, say=said.append) is None
    assert set(backends(chunked).values()) == {"claude"} and len(backends(chunked)) == len(CHUNKS)
    assert any("codex cannot be used" in line and "Not logged in" in line for line in said)


def test_generate_with_nothing_installed_stops(chunked: Study, monkeypatch):
    monkeypatch.setattr("irbench.llm.codex.COMMAND", "codex-not-installed-here")
    monkeypatch.setattr("irbench.llm.claude.COMMAND", "claude-not-installed-here")
    stop = generate(chunked, say=lambda _: None)
    assert stop and "no backend can write" in stop


def test_generate_without_fallback_stops_at_the_limit(chunked: Study, fake_claude, fake_codex):
    study = Study.create(chunked.root, {"generator": {"backend": "claude", "fallback": False}})
    fake_claude.with_name("claude.limit").write_text("")
    assert generate(study, say=lambda _: None)
    assert backends(study) == {}
