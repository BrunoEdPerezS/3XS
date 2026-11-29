"""Catálogo, descarga y verificación de modelos de separación.

Los pesos se guardan en `models/` (ignorado por git). Cada entrada declara
motor, arquitectura, config, checkpoint, URL y SHA256 para poder reproducir la
misma separación en otra máquina.
"""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
DEFAULT_MODELS_DIR = ROOT / "models"


class ModelError(RuntimeError):
    pass


@dataclass(frozen=True)
class ModelSpec:
    key: str
    engine: str
    model_type: str
    config: Optional[str]
    checkpoint: Optional[str]
    url_config: Optional[str]
    url_checkpoint: Optional[str]
    sha256_config: Optional[str]
    sha256_checkpoint: Optional[str]
    instruments: tuple[str, ...]
    note: str = ""


_MELBAND_GUITAR_URL = (
    "https://huggingface.co/becruily/mel-band-roformer-guitar/resolve/main"
)

CATALOG: dict[str, ModelSpec] = {
    "scnet_xl_ihf": ModelSpec(
        key="scnet_xl_ihf",
        engine="msst",
        model_type="scnet",
        config="scnet_xl_more_wide_v5.yaml",
        checkpoint="scnet_ep_36_sdr_10.0891.ckpt",
        url_config=(
            "https://github.com/ZFTurbo/Music-Source-Separation-Training/"
            "releases/download/v1.0.15/config_musdb18_scnet_xl_more_wide_v5.yaml"
        ),
        url_checkpoint=(
            "https://github.com/ZFTurbo/Music-Source-Separation-Training/"
            "releases/download/v1.0.15/model_scnet_ep_36_sdr_10.0891.ckpt"
        ),
        sha256_config=(
            "54ddcb8aeeae85c8d0e148741e7d87b0fbd38bd21cffa5d59ba124fe1e672f40"
        ),
        sha256_checkpoint=(
            "ac25975f0f5704f3d1a3c3c251505b7a0f417a22eafe82773440ee4f7e14b74f"
        ),
        instruments=("drums", "bass", "other", "vocals"),
        note="Mejor 'other' público (SDR 7.88 MUSDB / 6.48 multisong).",
    ),
    "melband_guitar": ModelSpec(
        key="melband_guitar",
        engine="msst",
        model_type="mel_band_roformer",
        config="melband_guitar.yaml",
        checkpoint="melband_guitar.ckpt",
        url_config=f"{_MELBAND_GUITAR_URL}/config.yaml",
        url_checkpoint=f"{_MELBAND_GUITAR_URL}/becruily_guitar.ckpt",
        sha256_config=(
            "b681c3f886251b04b666b3f06e87ce65d7ec610e40b5d75915c01782e5444b0e"
        ),
        sha256_checkpoint=(
            "83472bbf125774af5282d2e0b86df89eaf2dd45e8a4ec8d68e820ebf3e42a83c"
        ),
        instruments=("guitar", "other"),
        note="MelBand RoFormer dedicado a guitarra (43 MB).",
    ),
}


def get_spec(key: str) -> ModelSpec:
    try:
        return CATALOG[key]
    except KeyError:
        known = ", ".join(sorted(CATALOG))
        raise ModelError(f"Modelo desconocido '{key}'. Opciones: {known}") from None


def list_models() -> list[ModelSpec]:
    return [CATALOG[k] for k in sorted(CATALOG)]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, dest: Path, expected_sha: Optional[str]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    if tmp.exists():
        tmp.unlink()

    print(f"  descargando {dest.name} ...", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "stemSEP"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, open(
            tmp, "wb"
        ) as handle:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            next_mark = 10
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                done += len(chunk)
                if total:
                    pct = int(done * 100 / total)
                    if pct >= next_mark:
                        print(f"    {pct}%", flush=True)
                        next_mark = (pct // 10 + 1) * 10
    except Exception as exc:  # noqa: BLE001 - se reempaqueta con contexto
        if tmp.exists():
            tmp.unlink()
        raise ModelError(f"No se pudo descargar {url}: {exc}") from exc

    if expected_sha:
        actual = sha256_file(tmp)
        if actual != expected_sha:
            tmp.unlink()
            raise ModelError(
                f"Checksum inválido para {dest.name}: "
                f"esperado {expected_sha}, obtenido {actual}"
            )
    os.replace(tmp, dest)


def ensure_file(
    dest: Path, url: Optional[str], expected_sha: Optional[str]
) -> Path:
    if dest.exists():
        if expected_sha is None or sha256_file(dest) == expected_sha:
            return dest
        print(f"  checksum inválido en cache, se re-descarga {dest.name}")
        dest.unlink()
    if not url:
        raise ModelError(f"Falta {dest.name} y no hay URL en el catálogo")
    _download(url, dest, expected_sha)
    return dest


def ensure_model(
    key: str, models_dir: Optional[Path] = None
) -> tuple[Path, Path]:
    """Garantiza config + checkpoint en disco y los devuelve."""
    spec = get_spec(key)
    if spec.engine != "msst":
        raise ModelError(f"'{key}' no es un modelo msst")
    base = Path(models_dir) if models_dir else DEFAULT_MODELS_DIR
    if not base.is_absolute():
        base = ROOT / base

    config_path = ensure_file(base / spec.config, spec.url_config, spec.sha256_config)
    ckpt_path = ensure_file(
        base / spec.checkpoint, spec.url_checkpoint, spec.sha256_checkpoint
    )
    return config_path, ckpt_path


def config_override(
    config_path: Path,
    updates: Optional[dict],
    models_dir: Optional[Path] = None,
) -> Path:
    """Copia el YAML aplicando overrides en la seccion `inference`."""
    if not updates:
        return config_path
    import json

    import yaml

    base = Path(models_dir) if models_dir else DEFAULT_MODELS_DIR
    if not base.is_absolute():
        base = ROOT / base
    out_dir = base / "_configs"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = hashlib.sha1(
        json.dumps(updates, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:8]
    out_path = out_dir / f"{config_path.stem}.{tag}.yaml"

    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    inference = cfg.setdefault("inference", {})
    for key, value in updates.items():
        if value is not None:
            inference[key] = value
    with open(out_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False)
    return out_path


def low_memory_config(
    config_path: Path, models_dir: Optional[Path] = None
) -> Path:
    """Copia el YAML con inference.batch_size=1 para GPUs chicas."""
    return config_override(config_path, {"batch_size": 1}, models_dir)


def main(argv: Optional[list[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Descarga modelos de stemSEP")
    parser.add_argument(
        "models",
        nargs="*",
        help=f"Claves a descargar (default: todas). Disponibles: {', '.join(sorted(CATALOG))}",
    )
    parser.add_argument(
        "--models-dir", default=str(DEFAULT_MODELS_DIR), help="Directorio de cache"
    )
    args = parser.parse_args(argv)

    keys = args.models or sorted(CATALOG)
    base = Path(args.models_dir)
    for key in keys:
        spec = get_spec(key)
        print(f"[{key}] {spec.note}")
        config_path, ckpt_path = ensure_model(key, base)
        print(f"  config:     {config_path}")
        print(f"  checkpoint: {ckpt_path} ({ckpt_path.stat().st_size // 1024 // 1024} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
