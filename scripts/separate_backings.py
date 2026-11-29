#!/usr/bin/env python3
"""Automatización de 3XS para separar WAVs de una estructura RAW/Backings.

Uso:
    python separate_backings.py --plan
    python separate_backings.py --run
    python separate_backings.py --run --yes

El script usa el motor del repositorio 3XS (app_engine/stemsep) y escribe en
cada carpeta Backings el resultado normal del programa:
    <nombre>_full.<ext>
    <nombre>_guitar.wav
    <nombre>_noguitar.wav
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

SCRIPT_DIR = Path(__file__).resolve().parent

AUDIO_EXTS = (".wav", ".mp3")
PRESET_FACTORS = {
    "rapido": 0.15,
    "calidad": 0.235,
    "maxima": 0.45,
    "ensemble": 1.20,
}
PRESET_DESCRIPTIONS = {
    "rapido": "rápido",
    "calidad": "calidad",
    "maxima": "máxima",
    "ensemble": "ensemble",
}


def load_config(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def format_seconds(seconds: float) -> str:
    if seconds is None or seconds < 0:
        return "--"
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def find_back_dir(song_dir: Path) -> tuple[Path, bool]:
    for name in ("Backings", "Backing"):
        candidate = song_dir / name
        if candidate.is_dir():
            return candidate, False
    return song_dir / "Backings", True


def audio_duration(path: Path) -> float:
    try:
        import soundfile as sf

        return float(sf.info(str(path)).duration)
    except Exception:
        return 0.0


def expected_outputs(raw: Path, back_dir: Path) -> list[Path]:
    extension = raw.suffix.lower()
    return [
        back_dir / f"{raw.stem}_full{extension}",
        back_dir / f"{raw.stem}_guitar.wav",
        back_dir / f"{raw.stem}_noguitar.wav",
    ]


def output_state(raw: Path, back_dir: Path) -> tuple[str, list[Path]]:
    paths = expected_outputs(raw, back_dir)
    existing = [path.exists() and path.stat().st_size > 0 for path in paths]
    if all(existing):
        return "ya existe", paths
    if any(existing):
        return "incompleto", paths
    return "pendiente", paths


def collect_jobs(audio_root: Path) -> tuple[list[dict], list[dict]]:
    jobs: list[dict] = []
    empty: list[dict] = []

    raw_dirs = sorted(path for path in audio_root.rglob("RAW") if path.is_dir())
    for raw_dir in raw_dirs:
        song_dir = raw_dir.parent
        back_dir, missing_back = find_back_dir(song_dir)
        raw_files = sorted(
            path
            for path in raw_dir.iterdir()
            if path.is_file() and path.suffix.lower() in AUDIO_EXTS
        )
        if not raw_files:
            empty.append(
                {
                    "song_dir": song_dir,
                    "raw_dir": raw_dir,
                    "back_dir": back_dir,
                    "missing_back": missing_back,
                }
            )
            continue
        for raw in raw_files:
            jobs.append(
                {
                    "song_dir": song_dir,
                    "raw_dir": raw_dir,
                    "back_dir": back_dir,
                    "missing_back": missing_back,
                    "raw": raw,
                }
            )
    return jobs, empty


def build_plan(jobs: list[dict], preset: str, force: bool) -> list[dict]:
    factor = PRESET_FACTORS[preset]
    rows: list[dict] = []
    for index, job in enumerate(jobs, start=1):
        duration = audio_duration(job["raw"])
        estimate = duration * factor + 5.0
        state, paths = output_state(job["raw"], job["back_dir"])
        if force and state in ("ya existe", "incompleto"):
            action = "reprocesar"
        elif state == "pendiente":
            action = "procesar"
        elif state == "ya existe":
            action = "omitir"
        else:
            action = "omitir (incompleto)"
        rows.append(
            {
                **job,
                "index": index,
                "duration": duration,
                "estimate": estimate,
                "state": state,
                "action": action,
                "paths": paths,
            }
        )
    return rows


def print_plan(
    rows: list[dict], empty: list[dict], preset: str, audio_root: Path
) -> None:
    print(f"Carpeta de audio: {audio_root}")
    print(f"Preset: {preset} ({PRESET_DESCRIPTIONS[preset]})")
    print()
    header = (
        f"{'#':>2}  {'Instrumento':12}  {'Canción':52} "
        f"{'Duración':>9}  {'Estimado':>9}  Estado"
    )
    print(header)
    print("-" * len(header))

    total_duration = 0.0
    total_estimate = 0.0
    to_process = 0
    for row in rows:
        song = row["song_dir"].name
        instrument = row["song_dir"].parent.name
        print(
            f"{row['index']:>2}  {instrument[:12]:12}  {song[:52]:52} "
            f"{format_seconds(row['duration']):>9}  "
            f"{format_seconds(row['estimate']):>9}  {row['action']}"
        )
        if row["action"] in ("procesar", "reprocesar"):
            total_duration += row["duration"]
            total_estimate += row["estimate"]
            to_process += 1

    print()
    if empty:
        print(f"Carpetas RAW sin WAV/MP3: {len(empty)}")
        for item in empty:
            print(f"  - {item['song_dir'].name}")
        print()
    if to_process:
        print(
            f"A procesar: {to_process} archivo(s) | "
            f"audio: {format_seconds(total_duration)} | "
            f"estimado: ~{format_seconds(total_estimate)}"
        )
    else:
        print("No hay archivos pendientes para procesar.")
    print()


def start_poller(bar, label: str):
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            snapshot = progress.snapshot()
            pct = float(snapshot.get("pct") or 0.0)
            stage = str(snapshot.get("stage") or "")
            eta = snapshot.get("eta_s")
            bar.n = max(0, min(100, int(pct)))
            text = label
            if stage:
                text = f"{label} · {stage}"
            bar.set_description(text[:100])
            if eta is not None:
                bar.set_postfix_str(f"ETA {format_seconds(eta)}")
            bar.refresh()
            time.sleep(0.3)

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    return stop, thread


def main(argv: list[str] | None = None) -> int:
    config_path = SCRIPT_DIR / "config.json"
    config = load_config(config_path)

    parser = argparse.ArgumentParser(
        description="Separa WAVs de carpetas RAW y deja el resultado en Backings."
    )
    parser.add_argument(
        "--audio-root",
        default=config.get("audio_root"),
        help="Carpeta raíz que contiene los instrumentos y canciones",
    )
    parser.add_argument(
        "--repo",
        default=config.get("repo_path"),
        help="Ruta del repositorio 3XS",
    )
    parser.add_argument(
        "--preset",
        choices=list(PRESET_FACTORS),
        default=config.get("preset", "calidad"),
        help="Preset de separación (default: calidad)",
    )
    parser.add_argument(
        "--pcm",
        choices=["float", "pcm24", "pcm16"],
        default=config.get("pcm", "float"),
        help="Formato WAV de los stems (default: float)",
    )
    parser.add_argument(
        "--device",
        choices=["cuda", "cpu"],
        default=config.get("device", "cuda"),
        help="Dispositivo de inferencia (default: cuda)",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--plan", action="store_true", help="Solo muestra el plan")
    action.add_argument("--run", action="store_true", help="Procesa los archivos")
    parser.add_argument(
        "--yes", action="store_true", help="No pide confirmación con --run"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reprocesa aunque existan los archivos de salida",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Desactiva las barras de progreso",
    )
    args = parser.parse_args(argv)

    audio_root = Path(args.audio_root).expanduser() if args.audio_root else None
    if audio_root is None or not audio_root.exists():
        print("Error: falta --audio-root o la carpeta no existe.")
        return 2

    repo = Path(args.repo).expanduser() if args.repo else SCRIPT_DIR.parent
    if not (repo / "stemsep.py").is_file():
        print(f"Error: no se encontró stemsep.py en {repo}")
        print("Usa --repo o configura repo_path en config.json.")
        return 2

    sys.path.insert(0, str(repo))
    global app_engine, progress
    import app_engine  # noqa: E402
    import progress  # noqa: E402

    jobs, empty = collect_jobs(audio_root)
    if not jobs and not empty:
        print("No se encontraron carpetas RAW.")
        return 0

    rows = build_plan(jobs, args.preset, args.force)
    print_plan(rows, empty, args.preset, audio_root)

    run = args.run
    if not run and not args.plan:
        run = False
    if not run:
        return 0

    todo = [
        row
        for row in rows
        if row["action"] in ("procesar", "reprocesar")
    ]
    if not todo:
        return 0

    if not args.yes:
        answer = input("¿Continuar con la separación? [s/N]: ").strip().lower()
        if answer not in ("s", "si", "sí", "y", "yes"):
            print("Cancelado.")
            return 0

    logs_dir = SCRIPT_DIR / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / f"run_{datetime.now():%Y-%m-%d_%H-%M-%S}.log"

    try:
        from tqdm import tqdm
    except ImportError:
        tqdm = None

    use_progress = tqdm is not None and not args.no_progress
    overall_bar = None
    if use_progress:
        overall_bar = tqdm(
            total=len(todo),
            desc="Canciones",
            position=0,
            unit="canción",
            file=sys.stdout,
            dynamic_ncols=True,
        )

    ok = 0
    failed = 0
    started_at = time.time()

    for position, row in enumerate(todo, start=1):
        raw = row["raw"]
        back_dir = row["back_dir"]
        label = f"{position}/{len(todo)} {row['song_dir'].name}"

        if row["action"] == "reprocesar":
            for path in row["paths"]:
                if path.exists():
                    path.unlink()

        if back_dir.exists() is False:
            back_dir.mkdir(parents=True, exist_ok=True)

        progress.reset()
        song_bar = None
        if use_progress:
            song_bar = tqdm(
                total=100,
                desc=label[:100],
                position=1,
                unit="%",
                file=sys.stdout,
                dynamic_ncols=True,
                leave=False,
                bar_format="{desc}: {percentage:3.0f}%|{bar}| {postfix}",
            )
            song_bar.n = 0
            song_bar.set_postfix_str("iniciando")
            song_bar.refresh()
            stop, thread = start_poller(song_bar, label)
        else:
            stop, thread = None, None
            print(f"[{label}] procesando...")

        job = SimpleNamespace(
            input_path=str(raw),
            output_dir=str(back_dir),
            mode="guitar",
            options={
                "preset": args.preset,
                "pcm": args.pcm,
                "device": args.device,
            },
        )

        try:
            with open(log_path, "a", encoding="utf-8") as log:
                log.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} {label} ===\n")
                log.write(f"input: {raw}\n")
                log.write(f"output: {back_dir}\n")
                log.flush()
                with contextlib.redirect_stdout(log):
                    result = app_engine.run_job(job)
            ok += 1
            message = f"[{label}] OK en {format_seconds(result['elapsed_s'])}"
            if use_progress:
                tqdm.write(message)
            else:
                print(message)
        except Exception as exc:
            failed += 1
            with open(log_path, "a", encoding="utf-8") as log:
                log.write(f"\nERROR en {label}\n")
                traceback.print_exc(file=log)
            message = f"[{label}] ERROR: {exc}"
            if use_progress:
                tqdm.write(message)
            else:
                print(message)
        finally:
            if stop is not None:
                stop.set()
            if thread is not None:
                thread.join(timeout=2)
            if use_progress and song_bar is not None:
                song_bar.n = 100
                song_bar.refresh()
                song_bar.close()
                overall_bar.update(1)

    if use_progress:
        overall_bar.close()

    elapsed = time.time() - started_at
    summary = (
        f"Terminado: {ok} OK, {failed} con error, "
        f"tiempo total {format_seconds(elapsed)}. Log: {log_path}"
    )
    if use_progress and tqdm is not None:
        tqdm.write(summary)
    else:
        print(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
