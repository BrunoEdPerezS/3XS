"""stemSEP - separacion de stems con pipeline dedicado de guitarra.

Motores:
- msst: SCNet XL IHF (4 stems) + MelBand RoFormer de guitarra (2 etapas).
- demucs: htdemucs / htdemucs_ft / htdemucs_6s (camino historico).

El objetivo principal es generar una mezcla SIN GUITARRA conservando las voces.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

import models
import progress

ROOT = Path(__file__).resolve().parent
AUDIO_EXTS = (".wav", ".mp3")
PCM_SUBTYPES = {"float": "FLOAT", "pcm24": "PCM_24", "pcm16": "PCM_16"}
DEFAULT_PEAK_CEILING_DB = -0.1


class StemsepError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Configuracion y validacion
# ---------------------------------------------------------------------------


def load_config(config_path: str | os.PathLike = "config.json") -> dict:
    try:
        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg.get("defaults", {})
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def validate_input(path: str | os.PathLike) -> Path:
    p = Path(path)
    if not p.exists():
        raise StemsepError(f"Archivo no encontrado: {path}")
    if p.suffix.lower() not in AUDIO_EXTS:
        raise StemsepError(
            f"Formato no soportado '{p.suffix}'. Usa .wav o .mp3"
        )
    return p


def resolve_path(value: str | os.PathLike, base: Path = ROOT) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (base / p)


# ---------------------------------------------------------------------------
# Audio I/O
# ---------------------------------------------------------------------------


def load_audio(path: Path) -> tuple[np.ndarray, int]:
    """Lee audio como (channels, samples) float32 sin resamplear."""
    audio, sr = sf.read(str(path), always_2d=True, dtype="float32")
    return np.ascontiguousarray(audio.T), sr


def write_wav(path: Path, audio: np.ndarray, sr: int, pcm: str = "float") -> None:
    if pcm not in PCM_SUBTYPES:
        raise StemsepError(f"pcm invalido '{pcm}'. Opciones: {', '.join(PCM_SUBTYPES)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.ascontiguousarray(audio.T)
    sf.write(str(path), data, sr, subtype=PCM_SUBTYPES[pcm])


def peak_dbfs(audio: np.ndarray) -> float:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    return 20.0 * np.log10(peak) if peak > 0 else float("-inf")


def rms_dbfs(audio: np.ndarray) -> float:
    if audio.size == 0:
        return float("-inf")
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    return 20.0 * np.log10(rms) if rms > 0 else float("-inf")


def _fit(audio: np.ndarray, channels: int, samples: int) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[None, :]
    if arr.shape[0] != channels and arr.shape[1] == channels:
        arr = arr.T
    if arr.shape[0] < channels:
        arr = np.repeat(arr[:1], channels, axis=0)
    elif arr.shape[0] > channels:
        arr = arr[:channels]
    if arr.shape[1] < samples:
        pad = samples - arr.shape[1]
        arr = np.pad(arr, ((0, 0), (0, pad)))
    elif arr.shape[1] > samples:
        arr = arr[:, :samples]
    return np.ascontiguousarray(arr, dtype=np.float32)


def _apply_peak_safety(
    mix: np.ndarray, peak_ceiling_db: float = DEFAULT_PEAK_CEILING_DB
) -> tuple[np.ndarray, float]:
    ceiling = 10.0 ** (peak_ceiling_db / 20.0)
    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > ceiling:
        scale = ceiling / peak
        return (mix * scale, scale)
    return mix, 1.0


def sum_stems(
    stems: dict[str, np.ndarray],
    exclude: tuple[str, ...],
    channels: int,
    samples: int,
) -> np.ndarray:
    mix = np.zeros((channels, samples), dtype=np.float32)
    for name, audio in stems.items():
        if name in exclude:
            continue
        mix += _fit(audio, channels, samples)
    return mix


def compose_no_guitar(
    stems: dict[str, np.ndarray],
    channels: int,
    samples: int,
    style: str = "bus",
) -> tuple[np.ndarray, float]:
    """Construye la mezcla sin guitarra.

    style='bus': suma vocals+drums+bass+other_residual (guitarra sobre el bus other).
    style='mix': usa el residual del modelo de guitarra corrido sobre el mix.
    """
    if style == "mix":
        if "other_residual" not in stems:
            raise StemsepError("Falta el residual de guitarra para style='mix'")
        mix = _fit(stems["other_residual"], channels, samples)
    elif style == "bus":
        required = ("vocals", "drums", "bass", "other_residual")
        missing = [n for n in required if n not in stems]
        if missing:
            raise StemsepError(f"Faltan stems para reconstruir: {', '.join(missing)}")
        mix = sum_stems(
            {k: stems[k] for k in required}, exclude=(), channels=channels, samples=samples
        )
    else:
        raise StemsepError(f"style invalido '{style}'")
    return _apply_peak_safety(mix)


def compose_demucs_no_guitar(
    stems: dict[str, np.ndarray],
) -> tuple[np.ndarray, float]:
    first = np.asarray(next(iter(stems.values())), dtype=np.float32)
    if first.ndim == 1:
        first = first[None, :]
    channels, samples = first.shape[0], first.shape[1]
    mix = sum_stems(stems, exclude=("guitar",), channels=channels, samples=samples)
    return _apply_peak_safety(mix)


# ---------------------------------------------------------------------------
# Demucs
# ---------------------------------------------------------------------------


def quality_params(quality: str) -> dict:
    table = {
        "fast": {"shifts": 1, "overlap": 0.25, "tta": False},
        "high": {"shifts": 2, "overlap": 0.5, "tta": False},
        "max": {"shifts": 4, "overlap": 0.5, "tta": True},
    }
    if quality not in table:
        raise StemsepError(f"Calidad invalida '{quality}'. Opciones: fast, high, max")
    return table[quality]


def use_cuda(device: str) -> bool:
    if device == "cpu":
        return False
    import torch

    return bool(torch.cuda.is_available())


def separate_demucs(
    input_path: Path,
    model_name: str,
    device: str,
    quality: str = "high",
    segment: int | None = None,
) -> dict:
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    q = quality_params(quality)
    dev = "cuda" if use_cuda(device) else "cpu"

    print(f"Cargando Demucs {model_name} en {dev} ...")
    t0 = time.time()
    model = get_model(model_name)
    model.to(dev)
    model.eval()

    audio, sr = load_audio(input_path)
    wav = torch.from_numpy(audio).float()
    if wav.shape[0] < model.audio_channels:
        wav = wav.repeat(model.audio_channels, 1)
    elif wav.shape[0] > model.audio_channels:
        wav = wav[: model.audio_channels]
    if sr != model.samplerate:
        import julius

        wav = julius.resample_frac(wav, sr, model.samplerate)
        sr = model.samplerate

    ref = wav.mean(0)
    wav = (wav - ref.mean()) / ref.std()
    wav = wav.to(dev)

    segment_kwargs = {}
    if segment is not None:
        segment_kwargs["segment"] = segment

    t1 = time.time()
    with torch.no_grad():
        sources = apply_model(
            model,
            wav[None],
            device=dev,
            shifts=q["shifts"],
            split=True,
            overlap=q["overlap"],
            progress=True,
            **segment_kwargs,
        )[0]
    sources = (sources * ref.std() + ref.mean()).cpu().numpy()
    t2 = time.time()

    stems = {name: np.ascontiguousarray(sources[i]) for i, name in enumerate(model.sources)}
    return {
        "engine": "demucs",
        "model": model_name,
        "sr": model.samplerate,
        "stems": stems,
        "timings": {"load": t1 - t0, "infer": t2 - t1},
    }


# ---------------------------------------------------------------------------
# msst
# ---------------------------------------------------------------------------


def _msst_separator(
    key: str,
    device: str,
    quality: str,
    models_dir: Path,
    use_tta: bool,
    low_memory: bool = False,
    overrides: dict | None = None,
    shifts: int | None = None,
):
    from msst import Separator

    spec = models.get_spec(key)
    config_path, ckpt_path = models.ensure_model(key, models_dir)
    if overrides:
        config_path = models.config_override(config_path, overrides, models_dir)
        print(f"  overrides {overrides}")
    if low_memory:
        config_path = models.config_override(
            config_path, {"batch_size": 1}, models_dir
        )
        print("  usando config de baja memoria (batch_size=1)")

    return Separator(
        model_type=spec.model_type,
        config_path=config_path,
        checkpoint_path=ckpt_path,
        device_ids=0,
        force_cpu=not use_cuda(device),
        use_tta=use_tta,
        bigshifts=int(shifts or quality_params(quality)["shifts"]),
        detailed_progress=progress.enabled(),
    )


def _run_msst(
    key: str,
    payload,
    device: str,
    quality: str,
    models_dir: Path,
    use_tta: bool,
    sample_rate: int = 44100,
    overrides: dict | None = None,
    shifts: int | None = None,
):
    """Ejecuta un Separator; si hay OOM reintenta con batch_size=1."""
    for attempt, low_memory in enumerate((False, True)):
        sep = None
        try:
            sep = _msst_separator(
                key, device, quality, models_dir, use_tta, low_memory,
                overrides=overrides, shifts=shifts,
            )
            if isinstance(payload, Path):
                out = sep.separate_file(payload)
            else:
                out = sep.separate(
                    payload, sample_rate=sample_rate, channels_first=True
                )
            return {str(k).lower(): v for k, v in out.items()}
        except RuntimeError as exc:
            oom = "out of memory" in str(exc).lower()
            if not oom or attempt == 1:
                raise
            print(f"  OOM con {key}, reintentando con batch reducido ...")
        finally:
            if sep is not None:
                try:
                    sep.close()
                except Exception:  # noqa: BLE001
                    pass
    raise StemsepError(f"No se pudo ejecutar {key}")


def run_stage1(
    input_path: Path,
    stage1_key: str,
    device: str,
    quality: str,
    models_dir: Path,
    overrides: dict | None = None,
    shifts: int | None = None,
) -> dict[str, np.ndarray]:
    return _run_msst(
        stage1_key, input_path, device, quality, models_dir,
        use_tta=False, overrides=overrides, shifts=shifts,
    )


def run_guitar_stage(
    bus: np.ndarray,
    guitar_key: str,
    device: str,
    quality: str,
    models_dir: Path,
    sample_rate: int = 44100,
    no_tta: bool = False,
    overrides: dict | None = None,
    shifts: int | None = None,
) -> dict[str, np.ndarray]:
    q = quality_params(quality)
    out = _run_msst(
        guitar_key,
        bus,
        device,
        quality,
        models_dir,
        use_tta=q["tta"] and not no_tta,
        sample_rate=sample_rate,
        overrides=overrides,
        shifts=shifts,
    )
    guitar = out.get("guitar")
    if guitar is None:
        raise StemsepError(f"El modelo {guitar_key} no devolvio el stem 'guitar'")
    if "other" not in out:
        bus_arr = np.asarray(bus, dtype=np.float32)
        if bus_arr.ndim == 1:
            bus_arr = bus_arr[None, :]
        guitar_arr = np.asarray(guitar, dtype=np.float32)
        if guitar_arr.ndim == 1:
            guitar_arr = guitar_arr[None, :]
        channels, samples = bus_arr.shape[0], bus_arr.shape[1]
        out["other"] = bus_arr - _fit(guitar_arr, channels, samples)
    return out


def _bandpass(audio: np.ndarray, lo: float, hi: float, sr: int) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    sos = butter(4, [lo, hi], btype="band", fs=sr, output="sos")
    return sosfilt(sos, audio, axis=-1).astype(np.float32)


class JobCancelled(RuntimeError):
    """El usuario cancelo el job."""


def _check_cancel(cancel_check) -> None:
    if cancel_check is not None and cancel_check():
        raise JobCancelled("Cancelado por el usuario")


def separate_msst(
    input_path: Path,
    stage1_key: str,
    guitar_key: str,
    guitar_input: str,
    device: str,
    quality: str,
    models_dir: Path,
    compose: str = "sum",
    cascade: int = 0,
    cascade_gain: float = 0.5,
    cascade_band: tuple[float, float] | None = None,
    no_tta: bool = False,
    ensemble: bool = False,
    skip_stage1: bool = False,
    stage1_overrides: dict | None = None,
    guitar_overrides: dict | None = None,
    stage1_shifts: int | None = None,
    guitar_shifts: int | None = None,
    cancel_check=None,
) -> dict:
    if guitar_input not in ("other", "mix"):
        raise StemsepError("--guitar-input debe ser 'other' o 'mix'")
    if compose not in ("sum", "subtract", "ensemble"):
        raise StemsepError("--compose debe ser sum, subtract o ensemble")
    if ensemble:
        compose = "ensemble"
    if skip_stage1 and (compose != "subtract" or guitar_input != "mix"):
        raise StemsepError(
            "skip_stage1 requiere compose=subtract y guitar_input=mix"
        )

    audio, sr = load_audio(input_path)
    if sr != 44100:
        print(f"Aviso: entrada a {sr} Hz, se procesa y exporta a 44100 Hz")
    in_sr = sr
    stage1 = None

    if skip_stage1:
        print("Modo guitarra: se omite la etapa 1 (SCNet)")
        progress.begin("guitar", 0.0, 0.85)
        progress.message("Guitarra sobre el mix")
        out_channels, out_samples = audio.shape[0], audio.shape[1]
        t0 = t1 = time.time()
    else:
        _check_cancel(cancel_check)
        progress.begin("stage1", 0.0, 0.70)
        progress.message(f"Etapa 1: {stage1_key}")
        print(f"Etapa 1: {stage1_key} en {'cuda' if use_cuda(device) else 'cpu'} ...")
        t0 = time.time()
        stage1 = run_stage1(
            input_path, stage1_key, device, quality, models_dir,
            overrides=stage1_overrides, shifts=stage1_shifts,
        )
        t1 = time.time()
        print(f"  etapa 1 lista en {t1 - t0:.1f}s: {', '.join(sorted(stage1))}")

        out = np.asarray(stage1["vocals"])
        if out.ndim == 1:
            out = out[None, :]
        out_channels, out_samples = out.shape[0], out.shape[1]

    _check_cancel(cancel_check)
    if compose == "ensemble":
        progress.begin("guitar", 0.70, 0.22)
        progress.message("Guitarra sobre 'other' (ensemble)")
        print("Etapa 2a: guitarra sobre 'other' ...")
        out_other = run_guitar_stage(
            stage1["other"], guitar_key, device, quality, models_dir,
            sample_rate=in_sr, no_tta=no_tta,
            overrides=guitar_overrides, shifts=guitar_shifts,
        )
        _check_cancel(cancel_check)
        progress.message("Guitarra sobre 'mix' (ensemble)")
        print("Etapa 2b: guitarra sobre 'mix' ...")
        out_mix = run_guitar_stage(
            audio, guitar_key, device, quality, models_dir,
            sample_rate=in_sr, no_tta=no_tta,
            overrides=guitar_overrides, shifts=guitar_shifts,
        )
        guitar = 0.5 * (
            _fit(out_other["guitar"], out_channels, out_samples)
            + _fit(out_mix["guitar"], out_channels, out_samples)
        )
        residual = audio - guitar
        style = "mix"
        mode_label = "ensemble"
    else:
        bus = audio if guitar_input == "mix" else stage1["other"]
        base_pct = 0.0 if skip_stage1 else 0.70
        span_pct = 0.85 if skip_stage1 else 0.22
        progress.begin("guitar", base_pct, span_pct)
        progress.message(f"Guitarra sobre '{guitar_input}'")
        print(f"Etapa 2: {guitar_key} sobre '{guitar_input}' (tta={not no_tta and quality == 'max'}) ...")
        guitar_out = run_guitar_stage(
            bus, guitar_key, device, quality, models_dir,
            sample_rate=in_sr, no_tta=no_tta,
            overrides=guitar_overrides, shifts=guitar_shifts,
        )
        guitar = guitar_out.get("guitar")
        residual = guitar_out.get("other")
        if guitar is None or residual is None:
            raise StemsepError(
                f"El modelo de guitarra devolvio {sorted(guitar_out)}; "
                "se esperaba guitar/other"
            )
        if compose == "subtract":
            residual = audio - _fit(guitar, out_channels, out_samples)
            style = "mix"
        elif compose == "sum" and guitar_input == "other":
            style = "bus"
        else:
            style = "mix"
        mode_label = guitar_input
    t2 = time.time()
    print(f"  etapa 2 lista en {t2 - t1:.1f}s")

    stems = {
        "guitar": _fit(guitar, out_channels, out_samples),
        "other_residual": _fit(residual, out_channels, out_samples),
    }
    if stage1 is not None:
        stems.update(
            {
                "vocals": _fit(stage1["vocals"], out_channels, out_samples),
                "drums": _fit(stage1["drums"], out_channels, out_samples),
                "bass": _fit(stage1["bass"], out_channels, out_samples),
                "other": _fit(stage1["other"], out_channels, out_samples),
            }
        )

    no_guitar = None
    scale = 1.0
    t3 = t2
    if cascade > 0:
        base, _ = compose_no_guitar(
            stems, out_channels, out_samples, style=style
        )
        base_pct = 0.85 if skip_stage1 else 0.92
        span = 1.0 - base_pct
        for i in range(cascade):
            _check_cancel(cancel_check)
            progress.begin(
                f"cascade {i + 1}/{cascade}",
                base_pct + span * i / max(1, cascade),
                span / max(1, cascade),
            )
            progress.message(f"Cascada {i + 1}/{cascade}")
            print(f"Cascada {i + 1}/{cascade} (gain {cascade_gain}) ...")
            g2 = run_guitar_stage(
                base, guitar_key, device, "fast", models_dir,
                sample_rate=44100, no_tta=True,
                overrides=guitar_overrides, shifts=1,
            )
            g2 = _fit(g2["guitar"], out_channels, out_samples)
            if cascade_band:
                lo, hi = cascade_band
                g2 = _bandpass(g2, lo, hi, 44100)
            base = base - cascade_gain * g2
        no_guitar, scale = _apply_peak_safety(base)
        t3 = time.time()
        stems["guitar"] = _fit(
            audio - no_guitar, out_channels, out_samples
        )

    return {
        "engine": "msst",
        "models": {"stage1": stage1_key, "guitar": guitar_key},
        "guitar_input": guitar_input,
        "mode": mode_label,
        "compose_style": style,
        "skip_stage1": skip_stage1,
        "cascade": cascade,
        "no_guitar": no_guitar,
        "scale": scale,
        "sr": 44100,
        "channels": out_channels,
        "samples": out_samples,
        "stems": stems,
        "timings": {
            "stage1": t1 - t0,
            "guitar": t2 - t1,
            "cascade": t3 - t2,
            "total": t3 - t0,
        },
    }


# ---------------------------------------------------------------------------
# Guardado
# ---------------------------------------------------------------------------


def save_result(result: dict, input_path: Path, output_root: Path, pcm: str, stems_mode: str) -> dict:
    sr = result["sr"]
    stems = dict(result["stems"])
    final_dir = output_root / input_path.stem
    original_dir = final_dir / "original"
    final_dir.mkdir(parents=True, exist_ok=True)
    original_dir.mkdir(parents=True, exist_ok=True)

    no_guitar: np.ndarray | None = None
    if result["engine"] == "msst":
        if result.get("no_guitar") is not None:
            no_guitar = result["no_guitar"]
            scale = result.get("scale", 1.0)
        else:
            style = result.get("compose_style") or (
                "mix" if result.get("guitar_input") == "mix" else "bus"
            )
            no_guitar, scale = compose_no_guitar(
                stems, result["channels"], result["samples"], style=style
            )
    elif "guitar" in stems:
        no_guitar, scale = compose_demucs_no_guitar(stems)
    else:
        scale = 1.0

    written: list[str] = []

    def write(name: str, audio: np.ndarray, display: str | None = None) -> None:
        path = final_dir / f"{display or name}.wav"
        write_wav(path, audio, sr, pcm)
        written.append(path.name)

    if stems_mode == "all":
        for name, audio in stems.items():
            if name == "other_residual":
                if result.get("compose_style") == "bus":
                    write("other_no_guitar", audio)
            elif name != "guitar":
                write(name, audio)
        if "guitar" in stems:
            write("guitar", stems["guitar"])
    elif "guitar" in stems:
        write("guitar", stems["guitar"])

    if no_guitar is not None:
        pretty = f"{input_path.stem} - NO GUITAR"
        write("no_guitar", no_guitar)
        pretty_path = final_dir / f"{pretty}.wav"
        try:
            os.link(final_dir / "no_guitar.wav", pretty_path)
        except OSError:
            shutil.copy2(final_dir / "no_guitar.wav", pretty_path)
        written.append(pretty_path.name)

    shutil.copy2(str(input_path), str(original_dir / input_path.name))

    return {
        "dir": final_dir,
        "files": written,
        "scale": scale,
        "no_guitar_path": final_dir / "no_guitar.wav" if no_guitar is not None else None,
        "pretty_path": (
            final_dir / f"{input_path.stem} - NO GUITAR.wav"
            if no_guitar is not None
            else None
        ),
    }


def extract_guitar_demucs(result: dict) -> dict:
    """Compatibilidad: el resultado Demucs ya trae todos los stems."""
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser(defaults: dict) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="stemSEP - separa stems y genera una mezcla SIN GUITARRA"
    )
    parser.add_argument("input", nargs="?", help="Archivo .wav o .mp3")
    parser.add_argument(
        "-o", "--output", default=defaults.get("output_dir", "./outputs")
    )
    parser.add_argument(
        "--engine", choices=["msst", "demucs"], default=defaults.get("engine", "msst")
    )
    parser.add_argument(
        "--quality",
        choices=["fast", "high", "max"],
        default=defaults.get("quality", "high"),
    )
    parser.add_argument(
        "--device", choices=["cpu", "cuda"], default=defaults.get("device", "cuda")
    )
    parser.add_argument(
        "--pcm",
        choices=list(PCM_SUBTYPES),
        default=defaults.get("pcm", "float"),
        help="Subformato WAV (default: float)",
    )
    parser.add_argument(
        "--guitar-input",
        choices=["other", "mix"],
        default=defaults.get("guitar_input", "other"),
        help="Bus donde buscar la guitarra (no aplica a --compose ensemble)",
    )
    parser.add_argument(
        "--compose",
        choices=["sum", "subtract", "ensemble"],
        default=defaults.get("compose", "sum"),
        help="sum: suma de stems; subtract: mix - guitarra; ensemble: promedio B/C",
    )
    parser.add_argument(
        "--skip-stage1",
        action="store_true",
        help="Omite SCNet (requiere --compose subtract y --guitar-input mix)",
    )
    parser.add_argument(
        "--no-tta",
        action="store_true",
        default=bool(defaults.get("no_tta", False)),
        help="Desactiva TTA en la etapa de guitarra (mejor en ataques)",
    )
    parser.add_argument(
        "--tta",
        action="store_true",
        help="Fuerza TTA aunque config.json lo desactive",
    )
    parser.add_argument(
        "--cascade",
        type=int,
        default=int(defaults.get("cascade", 0)),
        help="Pasadas extra de guitarra sobre el NO GUITAR",
    )
    parser.add_argument(
        "--cascade-gain",
        type=float,
        default=float(defaults.get("cascade_gain", 0.5)),
        help="Ganancia de cada cascada (0-1)",
    )
    parser.add_argument(
        "--cascade-band",
        default=defaults.get("cascade_band"),
        help="Banda para la cascada, ej: 80-1500 (default: full band)",
    )
    parser.add_argument(
        "--stage1", default=defaults.get("stage1", "scnet_xl_ihf")
    )
    parser.add_argument(
        "--guitar-model", default=defaults.get("guitar_model", "melband_guitar")
    )
    parser.add_argument(
        "--stems",
        choices=["all", "guitar-only"],
        default=defaults.get("stems", "all"),
    )
    parser.add_argument(
        "--segment", type=int, default=defaults.get("segment"), help="Solo Demucs"
    )
    parser.add_argument(
        "--guitar", action="store_true", help="Legacy: Demucs htdemucs_6s"
    )
    parser.add_argument(
        "--extract", metavar="STEM", default=None, help="Legacy (solo guitar)"
    )
    parser.add_argument("--all", action="store_true", help="Legacy: equivale a --stems all")
    parser.add_argument("--mp3", action="store_true", help="Legacy (solo Demucs)")
    parser.add_argument(
        "--models-dir", default=defaults.get("models_dir", "./models")
    )
    parser.add_argument("--benchmark", action="store_true", help="Corre A/B y reporta")
    parser.add_argument(
        "--list-models", action="store_true", help="Lista modelos del catalogo"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    defaults = load_config()
    parser = build_parser(defaults)
    args = parser.parse_args(argv)

    if args.list_models:
        for spec in models.list_models():
            print(f"{spec.key:16s} {spec.engine:6s} {spec.model_type:20s} {spec.note}")
        return 0

    if not args.input:
        parser.error("el argumento 'input' es requerido")

    try:
        input_path = validate_input(args.input)
    except StemsepError as exc:
        print(f"Error: {exc}")
        return 2

    if args.extract and args.extract != "guitar" and args.engine == "msst":
        print("Error: con --engine msst solo se soporta --extract guitar")
        return 2

    output_root = resolve_path(args.output)
    output_root.mkdir(parents=True, exist_ok=True)
    models_dir = resolve_path(args.models_dir)

    if args.mp3:
        print("Aviso: --mp3 esta deprecado; la salida es WAV (usa --pcm).")

    if args.benchmark:
        import benchmark

        return benchmark.run(
            input_path=input_path,
            output_root=output_root,
            device=args.device,
            quality=args.quality,
            pcm=args.pcm,
            models_dir=models_dir,
        )

    if args.engine == "msst":
        cascade_band = None
        if args.cascade_band:
            try:
                lo, hi = str(args.cascade_band).split("-", 1)
                cascade_band = (float(lo), float(hi))
            except ValueError:
                print("Error: --cascade-band debe tener formato LO-HI, ej: 80-1500")
                return 2
        try:
            result = separate_msst(
                input_path=input_path,
                stage1_key=args.stage1,
                guitar_key=args.guitar_model,
                guitar_input=args.guitar_input,
                device=args.device,
                quality=args.quality,
                models_dir=models_dir,
                compose=args.compose,
                cascade=args.cascade,
                cascade_gain=args.cascade_gain,
                cascade_band=cascade_band,
                no_tta=args.no_tta and not args.tta,
                skip_stage1=args.skip_stage1,
            )
        except models.ModelError as exc:
            print(f"Error de modelos: {exc}")
            print(
                'Sugerencia: pip install "msst[mel_band_roformer]" '
                f"o ejecuta --engine demucs"
            )
            return 2
        except Exception as exc:  # noqa: BLE001
            print(f"Error en separacion: {exc}")
            return 1
        stems_mode = "all" if (args.stems == "all" or args.all) else "guitar-only"
        info = save_result(result, input_path, output_root, args.pcm, stems_mode)
        print(
            f"Listo en {sum(result['timings'].values()):.1f}s "
            f"(escala picos x{info['scale']:.4f})"
        )
        print(f"Sin guitarra: {info['pretty_path']}")
        print(f"Directorio:   {info['dir']}")
        return 0

    # ---- Demucs ----
    model_name = "htdemucs_6s" if (args.guitar or args.extract == "guitar") else "htdemucs"
    if args.extract and args.extract in ("piano", "guitar") and model_name != "htdemucs_6s":
        model_name = "htdemucs_6s"
    try:
        result = separate_demucs(
            input_path, model_name, args.device, args.quality, args.segment
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error en Demucs: {exc}")
        return 1

    stems = result["stems"]
    if args.extract and args.extract != "guitar" and args.extract in stems:
        idx = list(stems).index(args.extract)
        names = list(stems)
        rest = np.zeros_like(stems[names[0]])
        for i, name in enumerate(names):
            if i != idx:
                rest += stems[name]
        stems = {args.extract: stems[args.extract], f"no_{args.extract}": rest}
        result["stems"] = stems

    info = save_result(
        result,
        input_path,
        output_root,
        args.pcm,
        "all" if (args.stems == "all" or args.all) else "guitar-only",
    )
    print(f"Listo en {sum(result['timings'].values()):.1f}s")
    print(f"Directorio: {info['dir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
