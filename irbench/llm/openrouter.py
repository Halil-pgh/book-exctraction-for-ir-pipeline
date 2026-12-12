"""OpenRouter chat completions: the judge (VLM) and the second-family text checks.

Only the standard library is used. The key is read from the environment variable named in
irbench.toml ([openrouter] key_env, default OPENROUTER_API_KEY); it is never written.
"""

from __future__ import annotations

import base64
import io
import json
import os
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

from irbench.llm.jsonx import JSONNotFound, extract

URL = "https://openrouter.ai/api/v1/chat/completions"
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class OpenRouterError(RuntimeError):
    pass


@dataclass
class Reply:
    data: Any
    text: str
    cost_usd: float | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    model: str = ""


def key_from_env(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


def image_data_url(path: Path, max_side: int) -> str:
    """The picture as a PNG data URL, its long side at most ``max_side`` pixels."""
    with Image.open(path) as img:
        img = img.convert("RGB")
        scale = max_side / max(img.size)
        if scale < 1:
            size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
            img = img.resize(size, Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        img.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


@dataclass
class OpenRouter:
    api_key: str
    model: str
    providers: list[str] = field(default_factory=list)
    json_mode: bool = True
    timeout: float = 180
    max_tokens: int = 2000
    retries: int = 4
    url: str = URL

    def json(self, system: str, text: str, images: list[str] | None = None) -> Reply:
        """Ask for a JSON object; ``images`` are data URLs. One retry when the JSON is broken."""
        content: list[dict[str, Any]] = [
            {"type": "image_url", "image_url": {"url": url}} for url in images or []
        ]
        content.append({"type": "text", "text": text})
        messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        last: Exception | None = None
        for _ in range(2):
            reply = self._post(messages)
            try:
                reply.data = extract(reply.text)
                return reply
            except JSONNotFound as exc:
                last = exc
                messages = [
                    *messages,
                    {"role": "assistant", "content": reply.text},
                    {"role": "user", "content": "Answer again with one valid JSON object only."},
                ]
        raise OpenRouterError(f"no valid JSON from {self.model}: {last}")

    def _post(self, messages: list[dict[str, Any]]) -> Reply:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": self.max_tokens,
            "usage": {"include": True},
        }
        if self.json_mode:
            body["response_format"] = {"type": "json_object"}
        if self.providers:
            body["provider"] = {"order": self.providers, "allow_fallbacks": False}
        payload = json.dumps(body).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Title": "irbench",
        }
        delay = 2.0
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(self.url, data=payload, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                return _reply(data, self.model)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:500]
                if exc.code in RETRY_STATUS and attempt < self.retries:
                    time.sleep(delay + random.random())
                    delay *= 2
                    continue
                raise OpenRouterError(f"HTTP {exc.code} from OpenRouter: {detail}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if attempt < self.retries:
                    time.sleep(delay + random.random())
                    delay *= 2
                    continue
                raise OpenRouterError(f"OpenRouter unreachable: {exc}") from None
        raise OpenRouterError("OpenRouter: retries used up")


def _reply(data: dict[str, Any], model: str) -> Reply:
    if "error" in data:
        raise OpenRouterError(f"OpenRouter error: {data['error']}")
    try:
        text = data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise OpenRouterError(f"unexpected answer: {str(data)[:300]}") from None
    if isinstance(text, list):  # some providers return content parts
        text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    cost = usage.get("cost")
    return Reply(
        data=None,
        text=text,
        cost_usd=float(cost) if isinstance(cost, int | float) else None,
        usage=usage,
        model=str(data.get("model") or model),
    )
