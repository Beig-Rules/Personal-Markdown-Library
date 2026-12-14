"""Desktop launcher: single instance, free-port fallback, opens the
default browser, serves API + built frontend. PyInstaller entrypoint."""
from __future__ import annotations

import json
import multiprocessing
import os
import socket
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

from . import extension as ext_mod
from . import system_extras
from .config import APP_VERSION, DEFAULT_PORT, app_data_dir
from .main import create_app


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _already_running(lock_file: Path) -> tuple[int, str, str] | None:
    """(port, version) of a live instance, or None.

    The version matters for updates: launching a newer exe while the
    old one still runs must not silently open the OLD dashboard and
    look like the update did nothing (v1.0.3 hotfix)."""
    try:
        info = json.loads(lock_file.read_text(encoding="utf-8"))
        port = int(info["port"])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=2) as r:
            body = json.loads(r.read().decode("utf-8", "replace"))
            if r.status == 200 and body.get("status") == "ok" and "documents" in body:
                return (port, str(body.get("version") or info.get("version") or ""),
                        str(info.get("token") or ""))
    except Exception:
        return None
    return None


def _notice_url(port: int, running_version: str, token: str = "") -> str:
    """Dashboard URL carrying an already-running notice for the UI.

    The session token rides in the URL fragment (#token=...), which
    browsers never send to the server; the dashboard stores it in
    sessionStorage and strips it from the address bar (v1.0.6)."""
    q = urllib.parse.urlencode({
        "notice": "already-running",
        "running": running_version,
        "launched": APP_VERSION,
    })
    frag = f"#token={token}" if token else ""
    return f"http://127.0.0.1:{port}/?{q}{frag}"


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
    # --chrome (desktop shortcut): open the dashboard in the user's
    # Chrome with the companion extension loaded.
    want_chrome = "--chrome" in sys.argv
    try:
        ext_mod.prepare_extension(data_dir)
    except Exception:
        pass

    def open_dashboard(url: str) -> None:
        if want_chrome:
            try:
                ext_mod.launch_chrome_with_extension(data_dir, url)
                return
            except Exception as e:
                print(f"Chrome activation failed ({e}); opening default browser.")
        webbrowser.open(url)

    existing = _already_running(lock_file)
    if existing:
        port, running_version, running_token = existing
        if not no_browser:
            open_dashboard(_notice_url(port, running_version, running_token))
        if running_version and running_version != APP_VERSION:
            print(f"Personal Markdown Library {running_version} is already running at "
                  f"http://127.0.0.1:{port}/ — this {APP_VERSION} copy did not start a "
                  "second server. Close the running app from its dashboard "
                  "(Settings > Shut down app), then run this exe again to update.")
        else:
            print(f"Personal Markdown Library already running at http://127.0.0.1:{port}/")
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

    # instance.json lives in the user's app-data folder; it carries
    # the per-run token so a second launch can open the running
    # dashboard authenticated via URL fragment.
    lock_file.write_text(json.dumps(
        {"port": port, "pid": os.getpid(), "version": APP_VERSION,
         "token": app.state.token}), encoding="utf-8")
    try:
        lock_file.chmod(0o600)
    except OSError:
        pass
    url = f"http://127.0.0.1:{port}/#token={app.state.token}"
    print(f"Personal Markdown Library: http://127.0.0.1:{port}/")  # never print the token URL
    print("Close from the dashboard or Ctrl+C. Closing the browser tab does not stop the app.")
    if not no_browser:
        threading.Timer(1.2, lambda: open_dashboard(url)).start()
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
