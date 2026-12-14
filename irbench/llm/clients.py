"""Clients built from a study's settings."""

from __future__ import annotations

import hashlib

from irbench.config import Settings
from irbench.llm.claude import ClaudeCLI
from irbench.llm.codex import CodexCLI
from irbench.llm.openrouter import URL, OpenRouter, key_from_env

BACKENDS = ("claude", "codex")


class NoKey(RuntimeError):
    pass


def openrouter(settings: Settings, model_key: str = "openrouter.judge_model", max_tokens: int = 2000) -> OpenRouter:
    name = settings.get("openrouter.key_env", "OPENROUTER_API_KEY")
    key = key_from_env(name)
    if not key:
        raise NoKey(f"environment variable {name} is not set. Give the OpenRouter key with: export {name}=...")
    return OpenRouter(
        api_key=key,
        model=settings.get(model_key),
        providers=list(settings.get("openrouter.providers", []) or []),
        json_mode=bool(settings.get("openrouter.json_mode", True)),
        timeout=float(settings.get("openrouter.timeout_s", 180)),
        max_tokens=max_tokens,
        url=settings.get("openrouter.url", URL),
    )


def cli(settings: Settings, section: str, backend: str = "", default_model: str = "") -> ClaudeCLI | CodexCLI:
    """The subscription client of one step.

    ``backend`` (or ``<section>.backend``, default "claude") picks it. Claude takes
    ``<section>.model`` and ``<section>.effort``; Codex takes ``<section>.codex_model`` and
    ``<section>.codex_effort``, else ``codex.model`` and ``codex.effort``.
    """
    backend = backend or settings.get(f"{section}.backend", "claude")
    timeout = float(settings.get("generator.timeout_s", 900))
    if backend == "codex":
        return CodexCLI(
            model=settings.get(f"{section}.codex_model") or settings.get("codex.model", ""),
            effort=settings.get(f"{section}.codex_effort") or settings.get("codex.effort", ""),
            timeout=timeout,
        )
    if backend != "claude":
        raise ValueError(f"{section}.backend must be one of {', '.join(BACKENDS)}, not {backend!r}")
    return ClaudeCLI(
        model=settings.get(f"{section}.model") or default_model,
        effort=settings.get(f"{section}.effort", ""),
        timeout=timeout,
    )


def split_backend(key: str, codex_share: float) -> str:
    """The backend that writes item ``key`` in split mode. Fixed by the key, so a rerun picks the same."""
    point = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16) / 0x1_0000_0000
    return "codex" if point < codex_share else "claude"
