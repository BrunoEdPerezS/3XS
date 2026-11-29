"""Orquesta un job de la app: opciones, motor y escritura de archivos."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import numpy as np
import soundfile as sf

import models
import naming
import paths
import progress
import stemsep

PRESETS = {
    "rapido": {
        "quality": "fast", "no_tta": True, "cascade": 0,
        "compose": "subtract", "guitar_input": "mix",
    },
    "calidad": {
        "quality": "high", "no_tta": True, "cascade": 1,
        "compose": "subtract", "guitar_input": "mix",
    },
    "maxima": {
        "quality": "max", "no_tta": True, "cascade": 1,
        "compose": "subtract", "guitar_input": "mix",
    },
    "ensemble": {
        "quality": "high", "no_tta": True, "cascade": 1,
        "compose": "ensemble", "guitar_input": "mix",
    },
}

_FACTORS = {
    "guitar_fast": 0.15,
    "guitar_high": 0.22,
    "guitar_max": 0.38,
    "guitar_ensemble": 1.20,
    "full_fast": 0.60,
    "full_high": 1.07,
    "full_max": 1.50,
}


def parse_options(mode: str, raw: dict | None) -> dict:
    raw = dict(raw or {})
    preset = raw.get("preset") or "calidad"
    if preset not in PRESETS:
        preset = "calidad"
    opts = dict(PRESETS[preset])
    for key in (
        "quality", "no_tta", "guitar_input", "compose", "cascade",
        "cascade_gain", "cascade_band", "pcm", "device",
        "stage1_overlap", "stage1_batch", "stage1_shifts",
        "guitar_overlap", "guitar_batch", "guitar_shifts",
        "stage1_model", "guitar_model",
    ):
        if key in raw and raw[key] is not None and raw[key] != "":
            opts[key] = raw[key]
    opts["preset"] = preset
    opts["mode"] = mode
    opts.setdefault("stage1_model", "scnet_xl_ihf")
    opts.setdefault("guitar_model", "melband_guitar")
    opts.setdefault("pcm", "float")
    opts.setdefault("device", "cuda")
    opts.setdefault("cascade_gain", 0.5)
    opts.setdefault("cascade_band", None)
    opts["cascade"] = int(opts.get("cascade") or 0)
    opts["cascade_gain"] = float(opts.get("cascade_gain") or 0.5)
    opts["no_tta"] = bool(opts.get("no_tta", True))
    if opts["compose"] not in ("sum", "subtract", "ensemble"):
        opts["compose"] = "subtract"
    if opts["guitar_input"] not in ("mix", "other"):
        opts["guitar_input"] = "mix"
    opts["skip_stage1"] = (
        mode == "guitar"
        and opts["compose"] == "subtract"
        and opts["guitar_input"] == "mix"
    )
    band = opts.get("cascade_band")
    if band:
        lo, hi = str(band).split("-", 1)
        opts["cascade_band_tuple"] = (float(lo), float(hi))
    else:
        opts["cascade_band_tuple"] = None
    return opts


def estimate_seconds(duration_s: float, mode: str, opts: dict) -> float:
    quality = opts.get("quality", "high")
    if mode == "guitar" and opts.get("skip_stage1"):
        if opts.get("compose") == "ensemble":
            factor = _FACTORS["guitar_ensemble"]
        else:
            factor = _FACTORS.get(f"guitar_{quality}", _FACTORS["guitar_high"])
    elif mode == "guitar":
        factor = _FACTORS["guitar_ensemble"]
    else:
        factor = _FACTORS.get(f"full_{quality}", _FACTORS["full_high"])
    factor += 0.06 * int(opts.get("cascade") or 0)
    return max(15.0, duration_s * factor)


def _overrides(opts: dict, prefix: str) -> dict:
    mapping = {
        "overlap": f"{prefix}_overlap",
        "batch_size": f"{prefix}_batch",
    }
    out = {}
    for target, key in mapping.items():
        value = opts.get(key)
        if value not in (None, "", 0):
            out[target] = int(value)
    return out


def _audio_duration(path: Path) -> float:
    try:
        return float(sf.info(str(path)).duration)
    except Exception:  # noqa: BLE001
        return 0.0


def _write(path: Path, audio: np.ndarray, sr: int, pcm: str) -> dict:
    stemsep.write_wav(path, audio, sr, pcm)
    return {
        "name": path.name,
        "path": str(path),
        "size": path.stat().st_size,
        "kind": "audio",
    }


def _compose_no_guitar(result: dict) -> np.ndarray:
    if result.get("no_guitar") is not None:
        return result["no_guitar"]
    mix, _ = stemsep.compose_no_guitar(
        result["stems"],
        result["channels"],
        result["samples"],
        style=result.get("compose_style", "mix"),
    )
    mix, _ = stemsep._apply_peak_safety(mix)
    return mix


def write_outputs(
    result: dict,
    input_path: Path,
    output_dir: Path,
    mode: str,
    pcm: str,
) -> list[dict]:
    output_dir = Path(output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    base = naming.sanitize_base(input_path.stem)
    sr = result["sr"]
    outputs: list[dict] = []

    full_path = naming.unique_path(output_dir, base, "_full", input_path.suffix.lower())
    shutil.copy2(str(input_path), str(full_path))
    outputs.append(
        {"name": full_path.name, "path": str(full_path), "size": full_path.stat().st_size, "kind": "source"}
    )

    guitar_path = naming.unique_path(output_dir, base, "_guitar", ".wav")
    outputs.append(_write(guitar_path, result["stems"]["guitar"], sr, pcm))

    no_guitar = _compose_no_guitar(result)
    ng_path = naming.unique_path(output_dir, base, "_noguitar", ".wav")
    outputs.append(_write(ng_path, no_guitar, sr, pcm))

    if mode == "full":
        for stem in ("vocals", "drums", "bass", "other"):
            if stem in result["stems"]:
                path = naming.unique_path(output_dir, base, f"_{stem}", ".wav")
                outputs.append(_write(path, result["stems"][stem], sr, pcm))
    return outputs


def run_job(job, is_cancelled=None) -> dict:
    input_path = Path(job.input_path).expanduser()
    if not input_path.exists():
        raise stemsep.StemsepError(f"No existe el archivo: {input_path}")
    if input_path.suffix.lower() not in stemsep.AUDIO_EXTS:
        raise stemsep.StemsepError("Formato no soportado. Usa WAV o MP3")

    opts = parse_options(job.mode, job.options)
    output_dir = Path(job.output_dir).expanduser()
    duration = _audio_duration(input_path)

    progress.reset()
    progress.enable()
    started = time.time()
    try:
        progress.begin("models", 0.0, 0.01)
        progress.message("Verificando modelos (la primera vez se descargan)")
        models.ensure_model(opts["guitar_model"], paths.models_dir())
        if not opts["skip_stage1"]:
            models.ensure_model(opts["stage1_model"], paths.models_dir())

        result = stemsep.separate_msst(
            input_path=input_path,
            stage1_key=opts["stage1_model"],
            guitar_key=opts["guitar_model"],
            guitar_input=opts["guitar_input"],
            device=opts["device"],
            quality=opts["quality"],
            models_dir=paths.models_dir(),
            compose=opts["compose"],
            cascade=opts["cascade"],
            cascade_gain=opts["cascade_gain"],
            cascade_band=opts["cascade_band_tuple"],
            no_tta=opts["no_tta"],
            skip_stage1=opts["skip_stage1"],
            stage1_overrides=_overrides(opts, "stage1"),
            guitar_overrides=_overrides(opts, "guitar"),
            stage1_shifts=int(opts["stage1_shifts"]) if opts.get("stage1_shifts") else None,
            guitar_shifts=int(opts["guitar_shifts"]) if opts.get("guitar_shifts") else None,
            cancel_check=is_cancelled,
        )
        if is_cancelled and is_cancelled():
            raise stemsep.JobCancelled("Cancelado por el usuario")

        progress.begin("guardando", 0.98, 0.02)
        progress.message("Guardando archivos")
        outputs = write_outputs(result, input_path, output_dir, job.mode, opts["pcm"])
        progress.finish()
        return {
            "outputs": outputs,
            "output_dir": str(output_dir),
            "duration_s": duration,
            "elapsed_s": round(time.time() - started, 1),
            "timings": result["timings"],
            "scale": result.get("scale", 1.0),
            "skip_stage1": opts["skip_stage1"],
            "options": {k: v for k, v in opts.items() if k != "cascade_band_tuple"},
        }
    finally:
        progress.disable()
