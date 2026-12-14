"""Claude through ``claude -p`` (the team's subscription), used as a plain completion.

    claude -p --tools "" --system-prompt-file system.md --output-format json
              --json-schema '<schema>' --model <model> --no-session-persistence ...  < prompt

No tools, no MCP servers, no settings, no saved session; it runs in an empty temporary
folder with a small environment, so nothing of this project reaches it but what we send.
Pictures go in through ``--input-format stream-json`` as image blocks.
The JSON schema makes the answer structured (``structured_output`` in the result).
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from irbench.llm.jsonx import JSONNotFound, extract

COMMAND = "claude"
KEPT_ENVIRONMENT = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "XDG_CONFIG_HOME")
LIMIT_WORDS = ("usage limit", "rate limit", "limit reached", "overloaded", "429", "quota")
# Error words that mean the command cannot be used at all on this machine (not logged in).
UNAVAILABLE_WORDS = ("not logged in", "/login", "codex login", "invalid api key", "unauthorized", "401")


class ClaudeError(RuntimeError):
    """The call failed. ``limit``: the subscription's limit looks reached. ``unavailable``: the
    command is not installed or not logged in, so no call of it can work."""

    def __init__(self, message: str, limit: bool = False, unavailable: bool = False):
        super().__init__(message)
        self.limit = limit
        self.unavailable = unavailable


@dataclass
class Answer:
    data: Any
    cost_usd: float | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    text: str = ""


@dataclass
class ClaudeCLI:
    model: str
    effort: str = ""
    timeout: float = 900
    name: str = "claude"

    def installed(self) -> bool:
        return shutil.which(COMMAND) is not None

    def json(self, system: str, prompt: str, schema: dict[str, Any]) -> Answer:
        """One prompt in, one JSON object (following ``schema``) out."""
        return self._run(system, schema, stdin=prompt, images=None)

    def json_with_images(
        self, system: str, prompt: str, images: list[Path], schema: dict[str, Any]
    ) -> Answer:
        return self._run(system, schema, stdin=prompt, images=images)

    def _run(
        self, system: str, schema: dict[str, Any], stdin: str, images: list[Path] | None
    ) -> Answer:
        if shutil.which(COMMAND) is None:
            raise ClaudeError(f"'{COMMAND}' is not installed or not on PATH", unavailable=True)
        with tempfile.TemporaryDirectory(prefix="irbench-llm-") as folder:
            system_file = Path(folder) / "system.md"
            system_file.write_text(system, encoding="utf-8")
            command = [
                COMMAND, "-p", "--tools", "", "--system-prompt-file", str(system_file),
                "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands",
                "--setting-sources", "", "--json-schema", json.dumps(schema),
            ]  # fmt: skip
            if images:
                command += ["--input-format", "stream-json", "--output-format", "stream-json",
                            "--verbose"]  # fmt: skip
                feed = json.dumps(_image_message(stdin, images)) + "\n"
            else:
                command += ["--output-format", "json"]
                feed = stdin
            if self.model:
                command += ["--model", self.model]
            if self.effort:
                command += ["--effort", self.effort]
            try:
                done = subprocess.run(
                    command,
                    input=feed,
                    capture_output=True,
                    text=True,
                    cwd=folder,
                    env={k: v for k, v in os.environ.items() if k in KEPT_ENVIRONMENT},
                    timeout=self.timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                raise ClaudeError(f"no answer in {self.timeout:g} s") from None
        result = _result_object(done.stdout, streamed=bool(images))
        return parse_result(result, done.returncode, done.stdout, done.stderr)


def _image_message(text: str, images: list[Path]) -> dict[str, Any]:
    content: list[dict[str, Any]] = []
    for path in images:
        media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        content.append({"type": "image", "source": {"type": "base64", "media_type": media,
                                                    "data": data}})  # fmt: skip
    content.append({"type": "text", "text": text})
    return {"type": "user", "message": {"role": "user", "content": content}}


def _result_object(stdout: str, streamed: bool) -> dict[str, Any] | None:
    if not streamed:
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None
    result = None
    for line in stdout.splitlines():
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("type") == "result":
            result = data
    return result


def parse_result(
    data: dict[str, Any] | None, returncode: int, stdout: str, stderr: str
) -> Answer:
    if data is None:
        said = " / ".join((stderr or stdout).strip().splitlines()[-3:]) or "no output"
        raise ClaudeError(f"claude -p failed (exit {returncode}): {said}", limit=_is_limit(said),
                          unavailable=_is_unavailable(said))
    if data.get("is_error") or data.get("subtype") != "success":
        detail = str(data.get("result") or data.get("api_error_status") or data.get("subtype"))
        raise ClaudeError(f"the model answered with an error: {detail}", limit=_is_limit(detail),
                          unavailable=_is_unavailable(detail))
    text = data.get("result") if isinstance(data.get("result"), str) else ""
    structured = data.get("structured_output")
    if structured is None:
        try:
            structured = extract(text)
        except JSONNotFound as exc:
            raise ClaudeError(str(exc)) from None
    cost = data.get("total_cost_usd")
    usage = data.get("usage")
    return Answer(
        structured,
        float(cost) if isinstance(cost, int | float) else None,
        usage if isinstance(usage, dict) else {},
        text,
    )


def _is_limit(text: str) -> bool:
    low = text.lower()
    return any(word in low for word in LIMIT_WORDS)


def _is_unavailable(text: str) -> bool:
    low = text.lower()
    return any(word in low for word in UNAVAILABLE_WORDS)
