"""The irpipe adapter: the pipeline is a closed box, only its command line is called.

    cd <irpipe> && .venv/bin/irpipe lesson "<prompt>" --frames 1 --aspect <a> --lang en
                   -o <temporary folder> --config <irpipe>/pipeline.toml

Only the final pictures (runs/<frame>/frame.png) are taken; every other file the pipeline
writes is an intermediate output and is deleted with the temporary folder.
"""

from __future__ import annotations

import hashlib
import os
import re
import signal
import subprocess
import time
import tomllib
from pathlib import Path

from irbench.adapters.base import Result
from irbench.llm.claude import LIMIT_WORDS

_COST = re.compile(r"\(\$(\d+(?:\.\d+)?)\)")


class IrpipeAdapter:
    name = "irpipe"

    def __init__(self, folder: Path, command: str = ".venv/bin/irpipe", timeout: float = 1500,
                 lang: str = "en", platform: str = "", frames: int = 1):  # fmt: skip
        self.folder = folder.resolve()
        self.command = (self.folder / command).resolve()
        self.config = self.folder / "pipeline.toml"
        self.timeout = timeout
        self.lang = lang
        self.platform = platform
        self.frames = frames

    def check(self) -> list[str]:
        problems = []
        if not self.folder.is_dir():
            problems.append(f"irpipe folder not found: {self.folder}")
        if not self.command.exists():
            problems.append(f"irpipe command not found: {self.command}")
        if not self.config.exists():
            problems.append(f"pipeline.toml not found: {self.config}")
        return problems

    def label(self) -> str:
        commit = _git(self.folder, "rev-parse", "--short", "HEAD") or "no-git"
        changed = _git(self.folder, "status", "--porcelain", "--untracked-files=no")
        if changed:
            commit += "+degisik"
        toml_hash = hashlib.sha256(self.config.read_bytes()).hexdigest()[:8] if self.config.exists() else "none"
        planner, agent = self.models()
        return f"irpipe@{commit}|toml:{toml_hash}|planner:{planner}|agent:{agent}"

    def models(self) -> tuple[str, str]:
        try:
            data = tomllib.loads(self.config.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return "?", "?"
        return (str(data.get("planner", {}).get("model", "") or "default"),
                str(data.get("agent", {}).get("model", "") or "default"))  # fmt: skip

    def parameters(self) -> dict:
        return {"frames": self.frames, "lang": self.lang, "platform": self.platform or None,
                "command": "irpipe lesson", "timeout_s": self.timeout}  # fmt: skip

    def arguments(self, prompt: str, aspect: str, out: Path) -> list[str]:
        args = [str(self.command), "lesson", prompt, "--frames", str(self.frames), "--aspect", aspect,
                "--lang", self.lang, "-o", str(out), "--config", str(self.config)]  # fmt: skip
        if self.platform:
            args += ["--platform", self.platform]
        return args

    def make(self, prompt: str, aspect: str, workdir: Path) -> Result:
        out = workdir / "lesson"
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
        start = time.monotonic()
        process = subprocess.Popen(
            self.arguments(prompt, aspect, out),
            cwd=self.folder,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,  # its own process group: a timeout stops its children too
        )
        try:
            stdout, stderr = process.communicate(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            stdout, stderr = process.communicate()
            return Result("timeout", _frames(out), time.monotonic() - start, None,
                          f"did not finish within {self.timeout:g} s")  # fmt: skip
        seconds = time.monotonic() - start
        said = "\n".join((stderr or "").strip().splitlines()[-5:] + (stdout or "").strip().splitlines()[-3:])
        cost = None
        match = _COST.findall(stdout or "")
        if match:
            cost = float(match[-1])
        images = _frames(out)
        code = process.returncode
        if code == 2 and _limit(stderr + stdout):
            return Result("deferred", images, seconds, code, said, cost)
        if not images:
            status = "deferred" if _limit(stderr + stdout) else ("no_image" if code in (0, 1) else "error")
            return Result(status, [], seconds, code, said, cost)
        return Result("ok" if code == 0 else "error", images, seconds, code, said, cost)


def _frames(lesson: Path) -> list[Path]:
    runs = lesson / "runs"
    if not runs.is_dir():
        return []
    return sorted(p for p in runs.glob("*/frame.png") if p.is_file() and p.stat().st_size > 0)


def _limit(text: str) -> bool:
    low = text.lower()
    return any(word in low for word in LIMIT_WORDS)


def _kill_group(process: subprocess.Popen) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=10)
            return
        except subprocess.TimeoutExpired:
            continue


def _git(folder: Path, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, timeout=30,
                              check=False)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""
