"""Benchmark A/B del pipeline de guitarra.

Ejecuta variantes sobre un mismo tema y escribe un reporte con metricas
objetivas (no reemplaza la escucha, pero ayuda a decidir).
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

import stemsep as ss


def _slug(name: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in name.lower())
    return "_".join(part for part in safe.split("_") if part)


def _mono(audio: np.ndarray) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float32)
    if arr.ndim == 1:
        return arr
    return arr.mean(axis=0)


def band_ratio_db(audio: np.ndarray, sr: int, low: float = 100.0, high: float = 2000.0) -> float:
    from scipy.signal import welch

    freqs, power = welch(_mono(audio), fs=sr, nperseg=8192)
    total = power[(freqs >= 20) & (freqs <= sr / 2)].sum()
    band = power[(freqs >= low) & (freqs <= high)].sum()
    if total <= 0 or band <= 0:
        return float("-inf")
    return 10.0 * np.log10(band / total)


def recon_error_db(mix: np.ndarray, stems: dict[str, np.ndarray]) -> float:
    channels, samples = mix.shape
    total = ss.sum_stems(stems, exclude=(), channels=channels, samples=samples)
    err = mix - total
    denom = ss.rms_dbfs(mix)
    num = ss.rms_dbfs(err)
    if denom == float("-inf"):
        return float("-inf")
    return num - denom


def _write_variant(
    path: Path, guitar: np.ndarray, no_guitar: np.ndarray, sr: int, pcm: str
) -> None:
    path.mkdir(parents=True, exist_ok=True)
    ss.write_wav(path / "guitar.wav", guitar, sr, pcm)
    ss.write_wav(path / "no_guitar.wav", no_guitar, sr, pcm)


def _row(
    variant: str,
    engine: str,
    mode: str,
    elapsed: float,
    mix: np.ndarray,
    guitar: np.ndarray,
    no_guitar: np.ndarray,
    sr: int,
    base_stems: dict[str, np.ndarray],
    scale: float,
) -> dict:
    return {
        "variant": variant,
        "engine": engine,
        "mode": mode,
        "elapsed": elapsed,
        "guitar_rms": ss.rms_dbfs(guitar),
        "noguitar_rms": ss.rms_dbfs(no_guitar),
        "noguitar_peak": ss.peak_dbfs(no_guitar),
        "recon": recon_error_db(mix, base_stems),
        "band_guitar": band_ratio_db(guitar, sr),
        "band_noguitar": band_ratio_db(no_guitar, sr),
        "scale": scale,
    }


def run(
    input_path: Path,
    output_root: Path,
    device: str,
    quality: str,
    pcm: str,
    models_dir: Path,
) -> int:
    mix, sr = ss.load_audio(input_path)
    if mix.ndim == 1:
        mix = mix[None, :]
    channels, samples = mix.shape
    duration = samples / sr
    bench_dir = output_root / f"_bench_{_slug(input_path.stem)}"
    bench_dir.mkdir(parents=True, exist_ok=True)

    gpu_name = None
    if ss.use_cuda(device):
        import torch

        gpu_name = torch.cuda.get_device_name(0)

    print(f"Benchmark: {input_path.name}")
    print(f"  duracion: {duration / 60:.2f} min | {sr} Hz | {channels} ch")
    print(f"  device: {'cuda: ' + str(gpu_name) if gpu_name else 'cpu'} | quality: {quality}")
    print(f"  salida: {bench_dir}")

    rows: list[dict] = []
    errors: list[tuple[str, str]] = []

    def log_row(label: str, row: dict) -> None:
        rows.append(row)
        print(
            f"  [{label}] {row['elapsed']:.1f}s | guitar RMS {row['guitar_rms']:.1f} dB "
            f"| NO GUITAR peak {row['noguitar_peak']:.1f} dB | recon {row['recon']:.1f} dB"
        )

    # A) Baseline Demucs 6 stems
    try:
        t0 = time.time()
        res = ss.separate_demucs(input_path, "htdemucs_6s", device, quality)
        elapsed = time.time() - t0
        stems = res["stems"]
        guitar = stems["guitar"]
        no_guitar, scale = ss.compose_demucs_no_guitar(stems)
        _write_variant(bench_dir / "A_demucs6s", guitar, no_guitar, res["sr"], pcm)
        log_row(
            "A",
            _row(
                "A_demucs6s", "demucs/htdemucs_6s", "6-stem", elapsed, mix,
                guitar, no_guitar, res["sr"], stems, scale,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        errors.append(("A_demucs6s", str(exc)))
        print(f"  [A] ERROR: {exc}")

    # B) SCNet + guitarra sobre other
    try:
        t0 = time.time()
        stage1 = ss.run_stage1(
            input_path, "scnet_xl_ihf", device, quality, models_dir
        )
        t_stage1 = time.time() - t0
        out = ss.run_guitar_stage(
            stage1["other"], "melband_guitar", device, quality, models_dir,
            sample_rate=sr,
        )
        elapsed = time.time() - t0
        stems = {
            "vocals": stage1["vocals"],
            "drums": stage1["drums"],
            "bass": stage1["bass"],
            "other": stage1["other"],
            "guitar": out["guitar"],
            "other_residual": out["other"],
        }
        no_guitar, scale = ss.compose_no_guitar(
            stems, channels, samples, style="bus"
        )
        _write_variant(bench_dir / "B_scnet_guitar_other", stems["guitar"], no_guitar, sr, pcm)
        base = {k: stems[k] for k in ("vocals", "drums", "bass", "other")}
        log_row(
            "B",
            _row(
                "B_scnet_guitar_other", "msst/scnet", "other", elapsed, mix,
                stems["guitar"], no_guitar, sr, base, scale,
            ),
        )
        print(f"      (etapa 1 compartida: {t_stage1:.1f}s)")

        # C) reutiliza la misma etapa 1, guitarra sobre mix
        t1 = time.time()
        out_mix = ss.run_guitar_stage(
            mix, "melband_guitar", device, quality, models_dir, sample_rate=sr
        )
        elapsed_c = time.time() - t1
        stems_c = dict(stems)
        stems_c["guitar"] = out_mix["guitar"]
        stems_c["other_residual"] = out_mix["other"]
        no_guitar_c, scale_c = ss.compose_no_guitar(
            stems_c, channels, samples, style="mix"
        )
        _write_variant(
            bench_dir / "C_scnet_guitar_mix", stems_c["guitar"], no_guitar_c, sr, pcm
        )
        log_row(
            "C",
            _row(
                "C_scnet_guitar_mix", "msst/scnet", "mix", elapsed_c, mix,
                stems_c["guitar"], no_guitar_c, sr, base, scale_c,
            ),
        )
        print("      (etapa 2 sobre mix; etapa 1 reutilizada)")
    except Exception as exc:  # noqa: BLE001
        errors.append(("B_scnet_guitar_other", str(exc)))
        errors.append(("C_scnet_guitar_mix", "no ejecutada por error en B"))
        print(f"  [B/C] ERROR: {exc}")

    # D) Demucs FT 4 stems + guitarra sobre other
    try:
        t0 = time.time()
        res = ss.separate_demucs(input_path, "htdemucs_ft", device, quality)
        stems = dict(res["stems"])
        out = ss.run_guitar_stage(
            stems["other"], "melband_guitar", device, quality, models_dir,
            sample_rate=res["sr"],
        )
        guitar = out["guitar"]
        stems["guitar"] = guitar
        stems["other_residual"] = out["other"]
        no_guitar, scale = ss.compose_no_guitar(
            stems, mix.shape[0], mix.shape[1], style="bus"
        )
        elapsed = time.time() - t0
        _write_variant(bench_dir / "D_demucsft_guitar_other", guitar, no_guitar, res["sr"], pcm)
        base = {k: stems[k] for k in ("vocals", "drums", "bass", "other")}
        log_row(
            "D",
            _row(
                "D_demucsft_guitar_other", "demucs/htdemucs_ft+msst", "other", elapsed, mix,
                guitar, no_guitar, res["sr"], base, scale,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        errors.append(("D_demucsft_guitar_other", str(exc)))
        print(f"  [D] ERROR: {exc}")

    report = _build_report(input_path, duration, sr, channels, gpu_name, quality, rows, errors)
    report_path = bench_dir / "report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"\nReporte: {report_path}")
    return 0 if rows else 1


def _build_report(
    input_path: Path,
    duration: float,
    sr: int,
    channels: int,
    gpu_name: str | None,
    quality: str,
    rows: list[dict],
    errors: list[tuple[str, str]],
) -> str:
    lines = [
        f"# Benchmark guitarra - {input_path.name}",
        "",
        f"- Duracion: {duration / 60:.2f} min",
        f"- Formato: {sr} Hz, {channels} canales",
        f"- Device: {'cuda: ' + str(gpu_name) if gpu_name else 'cpu'}",
        f"- Calidad: {quality}",
        "",
        "## Metricas",
        "",
        "| Variante | Motor | Bus | Tiempo (s) | Guitar RMS (dB) | NO GUITAR peak (dB) "
        "| Recon base (dB) | Banda 100-2k guitar (dB) | Banda 100-2k NO GUITAR (dB) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['variant']} | {r['engine']} | {r['mode']} | {r['elapsed']:.1f} "
            f"| {r['guitar_rms']:.1f} | {r['noguitar_peak']:.1f} | {r['recon']:.1f} "
            f"| {r['band_guitar']:.1f} | {r['band_noguitar']:.1f} |"
        )
    if errors:
        lines += ["", "## Errores", ""]
        lines += [f"- `{name}`: {msg}" for name, msg in errors]
    lines += [
        "",
        "## Notas",
        "",
        "- `Recon base` es el error de reconstruccion del separador base "
        "(mix - suma de stems); mas negativo es mejor.",
        "- La banda 100-2k Hz concentra guitarra y voces; sirve para comparar, "
        "no reemplaza la escucha.",
        "- Escuchar `guitar.wav` y `no_guitar.wav` de cada carpeta para decidir.",
        "",
    ]
    return "\n".join(lines)
