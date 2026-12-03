#!/usr/bin/env python3
"""Build end-to-end de 3XS.

Un solo comando prepara el entorno, instala las dependencias fijas, ejecuta
PyInstaller y (opcionalmente) genera el ZIP y el instalador de Inno Setup.

    python build.py

Funciona en Windows, Linux y macOS para la parte de Python/PyInstaller. El
producto 3XS esta pensado para Windows (WebView2); en otras plataformas el
binario resultante no tendra la misma interfaz.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_VENV = ROOT / ".venv-build"
MIN_PYTHON = (3, 10)
MAX_PYTHON = (3, 13)


def log(message: str) -> None:
    print(f"   {message}")


def step(title: str) -> None:
    print()
    print(f"== {title} ==")


def run(command: list[str], *args, cwd: Path | None = None, dry_run: bool = False) -> int:
    printable = " ".join(str(part) for part in command)
    log(f"> {printable}")
    if dry_run:
        return 0
    completed = subprocess.run(
        [str(part) for part in command],
        cwd=str(cwd or ROOT),
    )
    if completed.returncode != 0:
        raise SystemExit(f"Fallo el comando (exit {completed.returncode}): {printable}")
    return completed.returncode


def inside_onedrive(path: Path) -> bool:
    variables = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
    for name in variables:
        value = os.environ.get(name)
        if not value:
            continue
        try:
            path.resolve().relative_to(Path(value).resolve())
            return True
        except ValueError:
            continue
    return "onedrive" in str(path).lower()


def check_python() -> None:
    version = sys.version_info[:2]
    if not (MIN_PYTHON <= version <= MAX_PYTHON):
        raise SystemExit(
            f"Python {version[0]}.{version[1]} no soportado. "
            f"Usa Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}-{MAX_PYTHON[0]}.{MAX_PYTHON[1]} "
            f"(recomendado {MIN_PYTHON[0]}.{MIN_PYTHON[1]})."
        )
    if version != MIN_PYTHON:
        log(
            f"Aviso: se probo con Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}. "
            f"Usando Python {version[0]}.{version[1]}; si falla la instalacion, usa 3.10."
        )


def resolve_venv(path: str) -> Path:
    venv = Path(path).expanduser()
    if not venv.is_absolute():
        venv = ROOT / venv
    return venv


def venv_python(venv: Path) -> Path:
    if os.name == "nt":
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def resolve_python(args: argparse.Namespace) -> Path:
    if args.use_current_python:
        log(f"Usando Python actual: {sys.executable}")
        return Path(sys.executable)

    venv = resolve_venv(args.venv)
    python = venv_python(venv)

    if args.dry_run:
        log(f"[dry-run] entorno virtual: {venv}")
        return python

    if args.recreate_venv and venv.exists():
        log(f"Recreando entorno virtual: {venv}")
        shutil.rmtree(venv)

    if not python.exists():
        if args.skip_deps:
            raise SystemExit(
                f"No existe el entorno virtual {venv}. "
                "Ejecuta sin --skip-deps o usa --use-current-python."
            )
        step("Creando entorno virtual")
        log(str(venv))
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)

    return python


def wants_gpu(args: argparse.Namespace) -> bool:
    if args.cpu:
        return False
    if args.gpu:
        return True
    if platform.system() == "Darwin":
        return False
    return shutil.which("nvidia-smi") is not None


def install_deps(python: Path, args: argparse.Namespace) -> None:
    if args.skip_deps:
        step("Dependencias (omitidas con --skip-deps)")
        return

    step("Dependencias")
    run([python, "-m", "pip", "install", "--upgrade", "pip"], dry_run=args.dry_run)

    if wants_gpu(args):
        log("Instalando PyTorch con CUDA (requirements-gpu.txt).")
        run(
            [python, "-m", "pip", "install", "-r", "requirements-gpu.txt"],
            dry_run=args.dry_run,
        )
    else:
        log("Modo CPU: se omite requirements-gpu.txt.")

    constraints: list[str] = []
    lock = ROOT / "requirements.lock"
    if not args.ignore_lock and lock.exists():
        constraints = ["-c", str(lock)]
        log("Usando versiones fijas de requirements.lock.")

    run(
        [python, "-m", "pip", "install", "-r", "requirements.txt", *constraints],
        dry_run=args.dry_run,
    )
    run(
        [python, "-m", "pip", "install", "-r", "requirements-app.txt", *constraints],
        dry_run=args.dry_run,
    )


def build_binary(python: Path, args: argparse.Namespace) -> Path:
    step("PyInstaller")
    command = [python, "-m", "PyInstaller", "--noconfirm"]
    if not args.no_clean:
        command.append("--clean")
    command.append("stemsep.spec")
    run(command, dry_run=args.dry_run)

    exe_name = "3XS.exe" if os.name == "nt" else "3XS"
    exe = ROOT / "dist" / "3XS" / exe_name
    if not args.dry_run and not exe.exists():
        raise SystemExit(f"No se genero {exe}")
    return exe


def make_zip(args: argparse.Namespace) -> Path | None:
    if args.skip_zip:
        step("ZIP portable (omitido con --skip-zip)")
        return None

    step("ZIP portable")
    dist = ROOT / "dist" / "3XS"
    zip_path = ROOT / "dist" / "3XS.zip"
    if args.dry_run:
        log(f"[dry-run] comprimir {dist} -> {zip_path}")
        return zip_path

    if zip_path.exists():
        zip_path.unlink()
    shutil.make_archive(str(zip_path.with_suffix("")), "zip", root_dir=str(dist))
    log(f"Creado: {zip_path}")
    return zip_path


def find_iscc() -> str | None:
    found = shutil.which("iscc") or shutil.which("ISCC") or shutil.which("iscc.exe")
    if found:
        return found
    candidates = [
        Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def build_installer(args: argparse.Namespace) -> Path | None:
    if args.skip_installer:
        return None

    step("Instalador (Inno Setup)")
    if platform.system() != "Windows":
        log("Inno Setup solo aplica a Windows; se omite el instalador.")
        return None

    iscc = find_iscc()
    if not iscc:
        print("Aviso: Inno Setup 6 no encontrado. Se omite el instalador.")
        print("Instalalo desde https://jrsoftware.org/isdl.php y vuelve a ejecutar.")
        return None

    run([iscc, "installer.iss"], dry_run=args.dry_run)
    return ROOT / "dist" / "installer" / "3XS-setup-0.1.0.exe"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build end-to-end de 3XS (entorno, deps, PyInstaller, ZIP e instalador).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--skip-installer", action="store_true", help="No genera el instalador.")
    parser.add_argument("--skip-deps", action="store_true", help="No instala dependencias.")
    parser.add_argument("--skip-zip", action="store_true", help="No genera dist/3XS.zip.")
    parser.add_argument("--no-clean", action="store_true", help="No pasa --clean a PyInstaller.")
    parser.add_argument("--ignore-lock", action="store_true", help="Ignora requirements.lock.")
    parser.add_argument(
        "--use-current-python",
        action="store_true",
        help="Usa el Python actual en vez de crear un entorno virtual.",
    )
    parser.add_argument(
        "--venv",
        default=str(DEFAULT_VENV),
        help="Ruta del entorno virtual (relativa al repo o absoluta).",
    )
    parser.add_argument(
        "--recreate-venv",
        action="store_true",
        help="Borra y recrea el entorno virtual.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Muestra los comandos sin ejecutarlos.")

    gpu = parser.add_mutually_exclusive_group()
    gpu.add_argument("--cpu", action="store_true", help="Instala PyTorch de CPU.")
    gpu.add_argument("--gpu", action="store_true", help="Fuerza la instalacion de PyTorch CUDA.")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    step("Entorno de build")
    log(f"Plataforma: {platform.system()} {platform.machine()}")
    check_python()

    if platform.system() != "Windows":
        log("Aviso: 3XS esta pensado para Windows (WebView2). El build puede completar,")
        log("       pero el binario resultante no tendra la misma interfaz.")

    if inside_onedrive(ROOT):
        log("Aviso: el repo esta dentro de OneDrive. OneDrive puede bloquear archivos")
        log("       durante el build. Pausa la sincronizacion o construye fuera de OneDrive.")

    python = resolve_python(args)
    if not args.dry_run:
        log(f"Python de build: {python}")

    try:
        install_deps(python, args)
        exe = build_binary(python, args)
        zip_path = make_zip(args)
        installer = build_installer(args)
    except SystemExit:
        if inside_onedrive(ROOT):
            print()
            print("Pista: el fallo puede deberse a OneDrive bloqueando archivos en dist/.")
            print("Pausa la sincronizacion de OneDrive y vuelve a intentar.")
        raise

    step("Listo")
    print(f"Ejecutable: {exe}")
    if zip_path:
        print(f"ZIP:        {zip_path}")
    if installer:
        print(f"Instalador: {installer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
