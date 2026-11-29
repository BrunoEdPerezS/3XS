"""Nombres de salida seguros para Windows y rutas largas."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
SPACES = re.compile(r"\s+")
RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *{f"COM{i}" for i in range(1, 10)},
    *{f"LPT{i}" for i in range(1, 10)},
}
MAX_PATH = 240
DEFAULT_MAX_BASE = 96


def sanitize_base(name: str, max_len: int = DEFAULT_MAX_BASE) -> str:
    base = INVALID.sub("_", name or "")
    base = SPACES.sub(" ", base).strip().strip(".")
    if not base:
        base = "audio"
    if base.upper() in RESERVED or base.upper().split(".")[0] in RESERVED:
        base = f"_{base}"
    return truncate(base, max_len)


def truncate(base: str, max_len: int) -> str:
    if len(base) <= max_len:
        return base
    digest = hashlib.sha1(base.encode("utf-8")).hexdigest()[:6]
    keep = max(1, max_len - len(digest) - 1)
    return f"{base[:keep]}_{digest}"


def fit_base(directory: Path, base: str, suffix: str, ext: str) -> str:
    """Recorta base para que el path completo quede por debajo de MAX_PATH."""
    room = MAX_PATH - len(str(directory)) - len(suffix) - len(ext) - 1
    if room < 8:
        raise ValueError("La carpeta de destino tiene un path demasiado largo")
    return truncate(base, min(DEFAULT_MAX_BASE, room))


def unique_path(directory: Path, base: str, suffix: str, ext: str = ".wav") -> Path:
    directory = Path(directory)
    candidate_base = fit_base(directory, base, suffix, ext)
    candidate = directory / f"{candidate_base}{suffix}{ext}"
    index = 0
    while candidate.exists():
        index += 1
        tail = f" ({index})"
        room = MAX_PATH - len(str(directory)) - len(suffix) - len(ext) - len(tail) - 1
        recut = truncate(candidate_base, max(1, room))
        candidate = directory / f"{recut}{suffix}{tail}{ext}"
    return candidate
