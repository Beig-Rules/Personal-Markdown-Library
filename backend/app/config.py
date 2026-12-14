"""Platform paths and frozen-app resource resolution."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "PersonalMarkdownLibrary"
APP_VERSION = "1.0.4"
DEFAULT_PORT = 8766


def app_data_dir() -> Path:
    override = os.environ.get("PML_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path.home() / ".local" / "share" / "personal-markdown-library"


def resource_path(*parts: str) -> Path:
    """Path to bundled resources, in dev and PyInstaller-frozen modes."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass, *parts)
    # backend/app/config.py -> project root is three levels up
    return Path(__file__).resolve().parents[2].joinpath(*parts)


def frontend_dist() -> Path:
    override = os.environ.get("PML_FRONTEND_DIST")
    if override:
        return Path(override)
    candidates = [
        resource_path("frontend", "dist"),
        resource_path("dist"),
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
    ]
    for c in candidates:
        if (c / "index.html").exists():
            return c
    return candidates[0]
