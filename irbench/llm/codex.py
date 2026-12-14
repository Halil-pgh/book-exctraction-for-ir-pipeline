"""OpenAI models through ``codex exec`` (the team's ChatGPT subscription), used as a plain completion.

    codex exec --ephemeral --ignore-user-config --ignore-rules --sandbox read-only
               -c model_instructions_file=system.md --output-schema schema.json
               -o last.json --json -m <model> -c model_reasoning_effort=<effort> -  < prompt

The system prompt replaces Codex's own agent instructions (this also cuts ~9k input tokens a
call). The user's config.toml is not read, the sandbox is read-only, the extra tools (apps,
browser, computer use, image generation, web search) are off, and it runs in an empty temporary
folder with a small environment: nothing of this project reaches it but what we send.
Pictures go in with ``--image``. ``--output-schema`` makes the answer structured.
Same interface as ``ClaudeCLI``; failures raise ``CodexError``, a ``ClaudeError``, so every step
that catches ``ClaudeError`` handles both.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from irbench.llm.claude import Answer, ClaudeError, _is_limit, _is_unavailable
from irbench.llm.jsonx import JSONNotFound, extract

COMMAND = "codex"
KEPT_ENVIRONMENT = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "XDG_CONFIG_HOME", "CODEX_HOME",
                    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "SSL_CERT_FILE")  # fmt: skip
# Codex features that add tools (and tokens) a plain completion does not need.
DISABLED_FEATURES = ("apps", "browser_use", "computer_use", "image_generation", "in_app_browser")


class CodexError(ClaudeError):
    """The codex call failed; ``limit`` is True when the subscription's limit looks reached."""


@dataclass
class CodexCLI:
    model: str
    effort: str = ""
    timeout: float = 900
    name: str = "codex"

    def installed(self) -> bool:
        return shutil.which(COMMAND) is not None

    def json(self, system: str, prompt: str, schema: dict[str, Any]) -> Answer:
        """One prompt in, one JSON object (following ``schema``) out."""
        return self._run(system, schema, prompt, images=None)

    def json_with_images(
        self, system: str, prompt: str, images: list[Path], schema: dict[str, Any]
    ) -> Answer:
        return self._run(system, schema, prompt, images=images)

    def command(self, folder: Path, images: list[Path] | None) -> list[str]:
        command = [
            COMMAND, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
            "--ignore-rules", "--sandbox", "read-only", "--color", "never", "--json",
            "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
            "-c", f"model_instructions_file={json.dumps(str(folder / 'system.md'))}",
            "--output-schema", str(folder / "schema.json"), "-o", str(folder / "last.json"),
            "-C", str(folder),
        ]  # fmt: skip
        for feature in DISABLED_FEATURES:
            command += ["--disable", feature]
        if self.model:
            command += ["-m", self.model]
        if self.effort:
            command += ["-c", f"model_reasoning_effort={json.dumps(self.effort)}"]
        for image in images or []:
            command.append(f"--image={Path(image).resolve()}")
        return [*command, "-"]

    def _run(
        self, system: str, schema: dict[str, Any], prompt: str, images: list[Path] | None
    ) -> Answer:
        if shutil.which(COMMAND) is None:
            raise CodexError(f"'{COMMAND}' is not installed or not on PATH", unavailable=True)
        with tempfile.TemporaryDirectory(prefix="irbench-codex-") as name:
            folder = Path(name)
            (folder / "system.md").write_text(system, encoding="utf-8")
            (folder / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
            try:
                done = subprocess.run(
                    self.command(folder, images),
                    input=prompt,
                    capture_output=True,
                    text=True,
                    cwd=folder,
                    env={k: v for k, v in os.environ.items() if k in KEPT_ENVIRONMENT},
                    timeout=self.timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                raise CodexError(f"no answer in {self.timeout:g} s") from None
            last = folder / "last.json"
            text = last.read_text(encoding="utf-8") if last.exists() else ""
        return parse_events(done.stdout, done.stderr, done.returncode, text)


def parse_events(stdout: str, stderr: str, returncode: int, text: str) -> Answer:
    """The answer from ``codex exec --json`` events and the ``-o`` file."""
    usage: dict[str, Any] = {}
    problems: list[str] = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "turn.completed" and isinstance(event.get("usage"), dict):
            usage = event["usage"]
        elif kind == "error":
            problems.append(str(event.get("message", "")))
        elif kind == "turn.failed":
            error = event.get("error")
            problems.append(str(error.get("message", error) if isinstance(error, dict) else error))
        elif kind == "item.completed" and not text:
            item = event.get("item") or {}
            if item.get("type") == "agent_message":
                text = str(item.get("text", ""))
    if problems or returncode != 0 or not text.strip():
        said = " / ".join(p for p in problems if p) or " / ".join(
            (stderr or stdout).strip().splitlines()[-3:]) or "no output"  # fmt: skip
        raise CodexError(f"codex exec failed (exit {returncode}): {said}", limit=_is_limit(said),
                         unavailable=_is_unavailable(said))
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        try:
            data = extract(text)
        except JSONNotFound as exc:
            raise CodexError(str(exc)) from None
    return Answer(data, None, usage, text)
