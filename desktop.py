"""Shell de escritorio 3XS (pywebview + servidor local)."""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import paths


def find_free_port(start: int = 8765) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No hay puerto libre")


def wait_health(port: int, timeout: float = 40.0) -> bool:
    url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(0.25)
    return False


class Bridge:
    """API expuesta al JavaScript de pywebview."""

    def version(self) -> str:
        return "0.1.0"

    def pick_file(self) -> str | None:
        import webview

        window = webview.windows[0] if webview.windows else None
        if window is None:
            return None
        result = window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Audio (*.wav;*.mp3)", "Todos (*.*)"),
        )
        if not result:
            return None
        if isinstance(result, (list, tuple)):
            return str(result[0])
        return str(result)

    def pick_folder(self) -> str | None:
        import webview

        window = webview.windows[0] if webview.windows else None
        if window is None:
            return None
        result = window.create_file_dialog(webview.FOLDER_DIALOG)
        if not result:
            return None
        if isinstance(result, (list, tuple)):
            return str(result[0])
        return str(result)

    def open_folder(self, path: str) -> bool:
        if os.name == "nt":
            try:
                os.startfile(path)  # type: ignore[attr-defined]
                return True
            except OSError:
                return False
        return False


def run_server(port: int):
    import uvicorn

    import server

    config = uvicorn.Config(
        server.app, host="127.0.0.1", port=port, log_level="warning", access_log=False
    )
    instance = uvicorn.Server(config)
    thread = threading.Thread(target=instance.run, name="stemsep-api", daemon=True)
    thread.start()
    return instance


def _prepare_streams() -> None:
    """En modo ventana (--noconsole) stdout/stderr son None: redirigir a logs."""
    paths.ensure_dirs()
    log_dir = paths.logs_dir()
    if sys.stdout is None:
        sys.stdout = open(log_dir / "stdout.log", "a", encoding="utf-8", buffering=1)
    if sys.stderr is None:
        sys.stderr = open(log_dir / "stderr.log", "a", encoding="utf-8", buffering=1)
    try:
        import faulthandler

        faulthandler.enable(sys.stderr)
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    _prepare_streams()
    parser = argparse.ArgumentParser(description="3XS desktop")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--headless", action="store_true", help="Solo servidor, sin ventana")
    parser.add_argument("--token", default=None)
    args = parser.parse_args(argv)

    if args.token:
        os.environ["STEMSEP_TOKEN"] = args.token

    try:
        return _run(args)
    except Exception:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        return 1


def _run(args) -> int:
    paths.ensure_dirs()
    port = args.port or find_free_port()
    instance = run_server(port)

    import server

    url = f"http://127.0.0.1:{port}/?token={server.SESSION_TOKEN}"
    if not wait_health(port):
        print("El servidor no respondio", file=sys.stderr)
        instance.should_exit = True
        return 1

    if args.headless:
        print(url, flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            instance.should_exit = True
        return 0

    import webview

    api = Bridge()
    window = webview.create_window(
        "3XS - Simple Stem Separator",
        url,
        js_api=api,
        width=1180,
        height=880,
        min_size=(780, 620),
        background_color="#0a0e13",
    )

    def on_closing():
        instance.should_exit = True

    window.events.closing += on_closing
    webview.start(debug=False)
    instance.should_exit = True
    return 0


if __name__ == "__main__":
    sys.exit(main())

