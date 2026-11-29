"""Rutas de la app en modo desarrollo y empaquetado (PyInstaller)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "stemSEP"
ROOT = Path(__file__).resolve().parent


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    """Directorio de recursos empaquetados (web, config)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return ROOT


def app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return ROOT


def user_data_dir() -> Path:
    override = os.environ.get("STEMSEP_DATA")
    if override:
        return Path(override).expanduser()
    if is_frozen():
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / APP_NAME


def models_dir() -> Path:
    if not is_frozen() and (ROOT / "models").exists():
        return ROOT / "models"
    return user_data_dir() / "models"


def logs_dir() -> Path:
    return user_data_dir() / "logs"


def config_path() -> Path:
    if is_frozen():
        user = user_data_dir() / "config.json"
        if user.exists():
            return user
        bundled = resource_dir() / "config.json"
        if bundled.exists():
            return bundled
    return ROOT / "config.json"


def state_path() -> Path:
    return user_data_dir() / "state.json"


def default_output_dir() -> Path:
    docs = Path.home() / "Documents"
    base = docs if docs.exists() else Path.home()
    return base / APP_NAME


def ensure_dirs() -> None:
    for p in (models_dir(), logs_dir(), user_data_dir()):
        p.mkdir(parents=True, exist_ok=True)


def load_state() -> dict:
    try:
        with open(state_path(), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    ensure_dirs()
    tmp = state_path().with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, state_path())


def last_output_dir() -> Path:
    value = load_state().get("last_output_dir")
    if value:
        p = Path(value).expanduser()
        if p.exists():
            return p
    return default_output_dir()


def set_last_output_dir(path: Path) -> None:
    state = load_state()
    state["last_output_dir"] = str(path)
    save_state(state)


def long_path(path: Path) -> str:
    """Prefijo \\\\?\\ para rutas absolutas largas en Windows."""
    s = str(Path(path).resolve())
    if os.name != "nt":
        return s
    if s.startswith("\\\\?\\"):
        return s
    if s.startswith("\\\\"):
        return "\\\\?\\UNC\\" + s[2:]
    return "\\\\?\\" + s
