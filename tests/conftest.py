"""Shared test helpers: a study in a temporary folder, a fake OpenRouter, a fake claude, a fake codex,
a fake irpipe."""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from irbench.store import Study

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def study(tmp_path: Path) -> Study:
    return Study.create(tmp_path / "study", {"source_folder": str(tmp_path / "pdf")})


def _labels(text: str, letters: str) -> list[str]:
    return re.findall(rf"^([{letters}]\d+)\.", text, flags=re.MULTILINE)


def fake_answer(system: str, user: str) -> dict:
    """What the fake OpenRouter says, chosen by the system prompt."""
    if "you are not told" in system:
        return {"texts": ["150 Hz", "35 m/s", "source"], "open_answer": "The Doppler effect.",
                "rubric": {k: {"reason": "ok", "score": "yes"} for k in ("readability", "teaching", "layout")},
                "error_tags": []}  # fmt: skip
    if "four options" in system:
        options = dict(re.findall(r"^([ABCD])\. (.*)$", user, flags=re.MULTILINE))
        right = next((k for k, v in options.items() if v.startswith("RIGHT")), "A")
        return {"reason": "fits", "choice": right}
    if "numbered checks" in system:
        out = []
        for label in _labels(user, "FMB"):
            out.append({"no": label, "reason": "seen", "verdict": {"F": "consistent", "M": "no", "B": "yes"}[label[0]]})
        return {"checks": out, "error_tags": []}
    if "Find texts" in system:
        return {"numbers": [{"text": "150", "box": [100, 100, 300, 200]}],
                "labels": [{"text": "source", "box": [400, 400, 700, 500]}]}  # fmt: skip
    if "compare two pictures" in system:
        return {"reason": "first is better", "winner": "A"}
    if "careful STEM teacher" in system:
        return {"verdicts": [{"no": label, "reason": "fine", "verdict": "false" if label.startswith("M") else "true"}
                             for label in _labels(user, "AFMS")]}  # fmt: skip
    if "answer key of a benchmark item" in system:
        return {"main_idea": "idea", "expected_items_L2": ["a", "b"], "expected_items_L3": ["c", "d", "e"],
                "fact_checks": ["f1", "f2"], "must_not_show": ["m1"], "blind_answer": "RIGHT concept",
                "blind_distractors": ["x", "y", "z"]}  # fmt: skip
    return {}


class FakeOpenRouter:
    def __init__(self):
        self.requests: list[dict] = []
        self.fail_first = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                if outer.fail_first > 0:
                    outer.fail_first -= 1
                    self.send_response(429)
                    self.end_headers()
                    self.wfile.write(b'{"error": "slow down"}')
                    return
                system = body["messages"][0]["content"]
                user = next(p["text"] for p in body["messages"][1]["content"] if p["type"] == "text")
                answer = fake_answer(system, user)
                data = {"model": body["model"], "choices": [{"message": {"content": json.dumps(answer)}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.0001}}  # fmt: skip
                raw = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/api/v1/chat/completions"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()


@pytest.fixture
def openrouter_server(monkeypatch):
    server = FakeOpenRouter()
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    yield server
    server.close()


FAKE_CLAUDE = r'''#!{python}
"""A stand-in for `claude -p`: answers any --json-schema with a small valid object."""
import json, sys
args = sys.argv[1:]
schema = json.loads(args[args.index("--json-schema") + 1])
sys.stdin.read()
from pathlib import Path
if Path(__file__).with_name("claude.limit").exists():
    print(json.dumps({{"type": "result", "subtype": "error", "is_error": True,
                      "result": "Claude AI usage limit reached|1765000000"}}))
    sys.exit(1)
def make(s):
    t = s.get("type")
    if "enum" in s: return s["enum"][0]
    if t == "object": return {{k: make(v) for k, v in s.get("properties", {{}}).items() if k in s.get("required", [])}}
    if t == "array": return []
    if t == "string": return ""
    if t == "boolean": return False
    if t == "integer": return 0
    return None
out = make(schema)
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(out),
                  "structured_output": out, "total_cost_usd": 0.001, "usage": {{}}}}))
'''


@pytest.fixture
def fake_claude(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    script = folder / "claude"
    script.write_text(FAKE_CLAUDE.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return script


FAKE_CODEX = r'''#!{python}
"""A stand-in for `codex exec`: answers --output-schema with a small valid object in the -o file."""
import json, sys
from pathlib import Path
args = sys.argv[1:]
assert args[0] == "exec" and args[-1] == "-", args
schema = json.loads(Path(args[args.index("--output-schema") + 1]).read_text())
out_file = Path(args[args.index("-o") + 1])
sys.stdin.read()
if Path(__file__).with_name("codex.nologin").exists():
    print("Error: Not logged in. Run `codex login` or set CODEX_API_KEY.", file=sys.stderr)
    sys.exit(1)
print(json.dumps({{"type": "thread.started", "thread_id": "t"}}))
if Path(__file__).with_name("codex.limit").exists():
    print(json.dumps({{"type": "error", "message": "You've hit your usage limit. Try again at 3:05 PM."}}))
    print(json.dumps({{"type": "turn.failed", "error": {{"message": "You've hit your usage limit."}}}}))
    sys.exit(1)
def make(s):
    t = s.get("type")
    if "enum" in s: return s["enum"][0]
    if t == "object": return {{k: make(v) for k, v in s.get("properties", {{}}).items() if k in s.get("required", [])}}
    if t == "array": return []
    if t == "string": return ""
    if t == "boolean": return False
    if t == "integer": return 0
    return None
out_file.write_text(json.dumps(make(schema)))
print(json.dumps({{"type": "item.completed", "item": {{"type": "agent_message", "text": out_file.read_text()}}}}))
print(json.dumps({{"type": "turn.completed", "usage": {{"input_tokens": 10, "output_tokens": 5}}}}))
'''


@pytest.fixture
def fake_codex(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    script = folder / "codex"
    script.write_text(FAKE_CODEX.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return script


FAKE_IRPIPE = r'''#!{python}
"""A stand-in for irpipe: `lesson <topic> --frames 1 --aspect A ... -o OUT` draws one frame."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
args = sys.argv[1:]
topic = args[1]
out = Path(args[args.index("-o") + 1])
w, h = map(int, args[args.index("--aspect") + 1].split(":"))
if "FAIL" in topic:
    print("irpipe: the planner made no lesson: broken", file=sys.stderr)
    sys.exit(2)
img = Image.new("RGB", (w * 60, h * 60), "white")
draw = ImageDraw.Draw(img)
draw.rectangle([20, 20, w * 60 - 20, h * 30], outline="black", width=4)
draw.text((40, 40), topic[:40], fill="black")
frame = out / "runs" / "frame_1"
frame.mkdir(parents=True)
(out / "lesson_plan.json").write_text("{{}}")
img.save(frame / "frame.png")
print("frame_1: ready; done -> " + str(frame))
print("lesson ready ($0.0300) -> " + str(out / "lesson.json"))
'''


@pytest.fixture
def fake_irpipe(tmp_path: Path) -> Path:
    folder = tmp_path / "irpipe"
    (folder / ".venv" / "bin").mkdir(parents=True)
    (folder / "pipeline.toml").write_text('[planner]\nmodel = "claude-sonnet-5-5"\n[agent]\nmodel = "claude-haiku-5-5"\n')
    script = folder / ".venv" / "bin" / "irpipe"
    script.write_text(FAKE_IRPIPE.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return folder
