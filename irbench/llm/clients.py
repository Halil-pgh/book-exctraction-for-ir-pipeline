"""Clients built from a study's settings."""

from __future__ import annotations

from irbench.config import Settings
from irbench.llm.openrouter import URL, OpenRouter, key_from_env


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
