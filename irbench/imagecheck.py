"""Programmatic checks of a picture: no model is asked."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ASPECT_TOLERANCE = 0.02
BLANK_STD = 3.0
BACKGROUND_DIFF = 30
NEAR_COPY_BITS = 5


def aspect_value(aspect: str) -> float:
    width, height = aspect.split(":")
    return float(width) / float(height)


def dhash(img: Image.Image, size: int = 8) -> int:
    small = np.asarray(img.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS), dtype=np.int16)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def measure(path: Path, aspect: str) -> dict[str, Any]:
    with Image.open(path) as img:
        img = img.convert("RGB")
        width, height = img.size
        small = img.resize((256, max(1, round(256 * height / width))), Image.Resampling.BILINEAR)
        hash_value = dhash(img)
    pixels = np.asarray(small, dtype=np.int16).reshape(-1, 3)
    gray_std = float(np.asarray(small.convert("L"), dtype=np.float32).std())
    colors, counts = np.unique(pixels // 8, axis=0, return_counts=True)
    background = colors[counts.argmax()] * 8 + 4
    filled = float((np.abs(pixels - background).max(axis=1) > BACKGROUND_DIFF).mean())
    expected = aspect_value(aspect)
    ratio = width / height
    return {
        "prog_resolution": f"{width}x{height}",
        "prog_aspect_ok": int(abs(ratio - expected) / expected <= ASPECT_TOLERANCE),
        "prog_blank": int(gray_std < BLANK_STD or filled < 0.005),
        "prog_fill": round(filled, 4),
        "prog_dhash": f"{hash_value:016x}",
    }


def near_copies(hashes: dict[str, tuple[str, int]]) -> dict[str, str]:
    """image_id -> the image_id of another concept's picture it nearly copies."""
    ids = list(hashes)
    if len(ids) < 2:
        return {}
    values = np.array([hashes[i][1] for i in ids], dtype=np.uint64)
    owners = [hashes[i][0] for i in ids]
    out: dict[str, str] = {}
    for n, image_id in enumerate(ids):
        diff = np.bitwise_xor(values, values[n])
        bits = np.unpackbits(diff.view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)
        for m in np.where(bits <= NEAR_COPY_BITS)[0]:
            if m != n and owners[m] != owners[n]:
                out[image_id] = ids[m]
                break
    return out
