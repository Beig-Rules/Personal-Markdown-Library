"""Tray icon + autostart (v1.0), both guarded optional extras.

pystray/Pillow are optional build-time dependencies: if absent, the app
runs exactly as before and dashboard shutdown remains available.
Autostart uses the Windows HKCU Run key via winreg; elsewhere it is a
clean no-op with an explanatory message.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from .config import resource_path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "PersonalMarkdownLibrary"


def tray_available() -> bool:
    try:
        import PIL.Image  # noqa: F401
        import pystray  # noqa: F401
        return True
    except Exception:
        return False


def _icon_image():
    from PIL import Image
    for candidate in (resource_path("assets", "icon.png"),
                      resource_path("icon.png")):
        if candidate.is_file():
            return Image.open(candidate)
    # Fallback: plain gold square so the tray still works.
    return Image.new("RGB", (64, 64), (168, 127, 61))


def start_tray(on_open, on_quit) -> dict:
    """Start the tray icon in a daemon thread. Never raises."""
    if not tray_available():
        return {"tray": False, "reason": "pystray/Pillow not installed"}
    try:
        import pystray
        menu = pystray.Menu(
            pystray.MenuItem("Open dashboard", lambda icon, item: on_open(), default=True),
            pystray.MenuItem("Quit", lambda icon, item: (icon.stop(), on_quit())),
        )
        icon = pystray.Icon("PersonalMarkdownLibrary", _icon_image(),
                            "Personal Markdown Library", menu)
        threading.Thread(target=icon.run, daemon=True, name="pml-tray").start()
        return {"tray": True}
    except Exception as e:  # pragma: no cover - platform dependent
        return {"tray": False, "reason": str(e)}


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m backend.app'


def autostart_status() -> dict:
    if not sys.platform.startswith("win"):
        return {"supported": False, "enabled": False,
                "message": "autostart toggle is Windows-only; use your OS login items elsewhere"}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, RUN_NAME)
            return {"supported": True, "enabled": True, "command": value}
    except FileNotFoundError:
        return {"supported": True, "enabled": False}
    except Exception as e:  # pragma: no cover - Windows only
        return {"supported": False, "enabled": False, "message": str(e)}


def set_autostart(enabled: bool) -> dict:
    if not sys.platform.startswith("win"):
        return {"supported": False, "enabled": False,
                "message": "autostart toggle is Windows-only; use your OS login items elsewhere"}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ,
                                  _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_NAME)
                except FileNotFoundError:
                    pass
        return autostart_status()
    except Exception as e:  # pragma: no cover - Windows only
        return {"supported": False, "enabled": False, "message": str(e)}
