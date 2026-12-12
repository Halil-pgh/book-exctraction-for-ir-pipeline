"""Local text embeddings (fastembed, BAAI/bge-small-en-v1.5 by default), cached per study."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

import numpy as np

from irbench.config import PROJECT_ROOT

CACHE_DIR = PROJECT_ROOT / ".cache" / "fastembed"
_MODELS: dict[str, object] = {}
_LOCK = threading.Lock()


def _model(name: str):
    with _LOCK:
        if name not in _MODELS:
            from fastembed import TextEmbedding

            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            _MODELS[name] = TextEmbedding(name, cache_dir=str(CACHE_DIR))
        return _MODELS[name]


def _key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


class Embedder:
    """Unit-length vectors for texts; computed vectors are kept in <study>/raw/embeddings.npz."""

    def __init__(self, model: str, cache_file: Path | None = None):
        self.model = model
        self.cache_file = cache_file
        self.cache: dict[str, np.ndarray] = {}
        self._lock = threading.Lock()
        self._unsaved = 0
        if cache_file and cache_file.exists():
            data = np.load(cache_file, allow_pickle=False)
            for key, vector in zip(data["keys"], data["vectors"], strict=True):
                self.cache[str(key)] = vector

    def vectors(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            return self._vectors(texts)

    def _vectors(self, texts: list[str]) -> np.ndarray:
        keys = [_key(t) for t in texts]
        missing = list(dict.fromkeys(k for k in keys if k not in self.cache))
        if missing:
            by_key = {k: t for k, t in zip(keys, texts, strict=True)}
            new = np.array(list(_model(self.model).embed([by_key[k] for k in missing])), dtype=np.float32)
            new /= np.linalg.norm(new, axis=1, keepdims=True).clip(min=1e-9)
            for key, vector in zip(missing, new, strict=True):
                self.cache[key] = vector
            self._unsaved += len(missing)
            if self._unsaved >= 500:
                self._save()
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        return np.stack([self.cache[k] for k in keys])

    def flush(self) -> None:
        with self._lock:
            if self._unsaved:
                self._save()

    def _save(self) -> None:
        self._unsaved = 0
        if not self.cache_file:
            return
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        keys = np.array(list(self.cache.keys()))
        vectors = np.stack(list(self.cache.values()))
        tmp = self.cache_file.with_suffix(".tmp.npz")
        np.savez(tmp, keys=keys, vectors=vectors)
        tmp.replace(self.cache_file)


def for_study(study) -> Embedder:
    return Embedder(study.settings.get("embedding.model", "BAAI/bge-small-en-v1.5"),
                    study.path("raw", "embeddings.npz"))  # fmt: skip
