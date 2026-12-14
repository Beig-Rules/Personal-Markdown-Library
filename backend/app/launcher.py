"""Desktop launcher: single instance, free-port fallback, opens the
default browser, serves API + built frontend. PyInstaller entrypoint."""
from __future__ import annotations

import json
import multiprocessing
import os
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

from .config import DEFAULT_PORT, app_data_dir
from . import system_extras
from .main import create_app


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _already_running(lock_file: Path) -> int | None:
    try:
        info = json.loads(lock_file.read_text(encoding="utf-8"))
        port = int(info["port"])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=2) as r:
            body = json.loads(r.read().decode("utf-8", "replace"))
            if r.status == 200 and body.get("status") == "ok" and "documents" in body:
                return port
    except Exception:
        return None
    return None


def main() -> int:
    multiprocessing.freeze_support()
    data_dir = app_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    # Windowed PyInstaller build (console=False): sys.stdout/stderr are
    # None, and print()/uvicorn logging would crash the exe on startup.
    # Redirect both to a log file in the app-data folder.
    if sys.stdout is None or sys.stderr is None:
        log = open(data_dir / "launcher.log", "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log
        if sys.stderr is None:
            sys.stderr = log
    lock_file = data_dir / "instance.json"
    no_browser = "--no-browser" in sys.argv or os.environ.get("PML_NO_BROWSER") == "1"

    existing = _already_running(lock_file)
    if existing:
        if not no_browser:
            webbrowser.open(f"http://127.0.0.1:{existing}/")
        print(f"Personal Markdown Library already running at http://127.0.0.1:{existing}/")
        return 0

    try:
        port = int(os.environ.get("PML_PORT", DEFAULT_PORT))
    except ValueError:
        port = DEFAULT_PORT
    if not 1024 <= port <= 65535:
        port = DEFAULT_PORT
    start_port = port
    while port < start_port + 50 and port <= 65535 and not _port_free(port):
        port += 1
    if port > 65535 or not _port_free(port):
        print("No free localhost port found near", start_port)
        return 1

    import uvicorn

    app = create_app(data_dir=data_dir, port=port)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, reload=False,
                            log_level=os.environ.get("PML_LOG_LEVEL", "info"),
                            log_config=None)
    server = uvicorn.Server(config)
    app.state.shutdown_callback = lambda: setattr(server, "should_exit", True)

    lock_file.write_text(json.dumps({"port": port, "pid": os.getpid()}), encoding="utf-8")
    url = f"http://127.0.0.1:{port}/"
    print(f"Personal Markdown Library: {url}")
    print("Close from the dashboard or Ctrl+C. Closing the browser tab does not stop the app.")
    if not no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    if os.environ.get("PML_NO_TRAY") != "1":
        tray = system_extras.start_tray(
            on_open=lambda: webbrowser.open(url),
            on_quit=lambda: setattr(server, "should_exit", True))
        if tray.get("tray"):
            print("System tray icon active (Open dashboard / Quit).")
    try:
        server.run()
    finally:
        try:
            if json.loads(lock_file.read_text(encoding="utf-8")).get("pid") == os.getpid():
                lock_file.unlink()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
