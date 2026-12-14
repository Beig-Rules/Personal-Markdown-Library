"""Companion Chrome extension preparation + one-click activation.

Chrome does not allow an exe/installer to silently install a permanent
extension into an existing profile for normal users (the external
registry method is enterprise/policy-only and marks Chrome as
"managed by your organization"; self-hosted CRX installs are blocked).
We deliberately do NOT write policy keys. The legitimate automatic
route: bundle the extension, prepare it in app-data on launch, and
launch Chrome with --load-extension=<path> from a one-click button /
desktop shortcut. A future Chrome Web Store listing would give
permanent one-click install.

v1.0.4 root-cause fix: --load-extension into the user's MAIN profile
is silently ignored whenever Chrome is already running (the normal
case), so activation appeared to do nothing. The guaranteed path
launches Chrome with a dedicated app profile
(--user-data-dir=<app-data>/chrome-profile): a separate Chrome
instance that always honours --load-extension, regardless of the
main Chrome's state. The user opens their AI/chat tabs in that
library window (signing in there once if needed).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import APP_VERSION, resource_path

EXTENSION_DIR_NAME = "browser-extension"


def extension_target(data_dir: Path) -> Path:
    return Path(data_dir) / "extension" / EXTENSION_DIR_NAME


def prepare_extension(data_dir: Path) -> Path | None:
    """Copy the bundled extension into app-data, versioned by marker.

    Stable path (shortcuts keep working across updates); contents are
    replaced whenever the app version changes. Returns the path, or
    None when the extension is not bundled (dev without assets)."""
    src = resource_path(EXTENSION_DIR_NAME)
    if not (src / "manifest.json").exists():
        return None
    dest = extension_target(data_dir)
    marker = dest / ".pml-version"
    try:
        if marker.exists() and marker.read_text(encoding="utf-8").strip() == APP_VERSION \
                and (dest / "manifest.json").exists():
            return dest
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        marker.write_text(APP_VERSION, encoding="utf-8")
    except OSError:
        return dest if (dest / "manifest.json").exists() else None
    return dest


def _windows_chrome_candidates() -> list[Path]:
    out: list[Path] = []
    try:
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(
                        hive,
                        r"SOFTWARE\Microsoft\Windows\CurrentVersion"
                        r"\App Paths\chrome.exe") as key:
                    value, _ = winreg.QueryValueEx(key, None)
                    if value:
                        out.append(Path(value))
            except OSError:
                pass
    except ImportError:
        pass
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            out.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return out


def find_chrome() -> Path | None:
    """Locate the user's Chrome (or Edge as fallback). No shell."""
    override = os.environ.get("PML_CHROME_PATH")
    if override and Path(override).exists():
        return Path(override)
    candidates: list[Path] = []
    if sys.platform.startswith("win"):
        candidates = _windows_chrome_candidates()
        for env in ("ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env)
            if base:
                candidates.append(Path(base) / "Microsoft" / "Edge"
                                  / "Application" / "msedge.exe")
    elif sys.platform == "darwin":
        candidates = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                      Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium",
                     "chromium-browser", "microsoft-edge"):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))
    for c in candidates:
        if c.exists():
            return c
    return None


def profile_dir(data_dir: Path) -> Path:
    """Dedicated Chrome profile for the library window. Separate from
    the user's main profile, so --load-extension is always honoured
    even while their main Chrome is running."""
    return Path(data_dir) / "chrome-profile"


def chrome_argv(chrome: Path, extension_path: Path, url: str,
                profile: Path | None = None) -> list[str]:
    """Argv list only — never a shell string."""
    argv = [str(chrome)]
    if profile is not None:
        argv += [f"--user-data-dir={profile}",
                 "--no-first-run", "--no-default-browser-check"]
    argv += [f"--load-extension={extension_path}", url]
    return argv


def launch_chrome_with_extension(data_dir: Path, url: str) -> dict:
    ext = prepare_extension(data_dir)
    if ext is None:
        raise FileNotFoundError("extension not bundled")
    chrome = find_chrome()
    if chrome is None:
        raise FileNotFoundError("chrome not found")
    profile = profile_dir(data_dir)
    profile.mkdir(parents=True, exist_ok=True)
    argv = chrome_argv(chrome, ext, url, profile=profile)
    subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"chrome": str(chrome), "extension_path": str(ext), "url": url,
            "profile": str(profile), "mode": "dedicated-profile"}


def create_desktop_shortcut(data_dir: Path, url: str) -> Path | None:
    """User-visible desktop launcher (Windows .cmd; argv-quoted paths).

    Day-to-day use becomes one double-click: Chrome opens with the
    extension loaded on the dashboard. The Inno installer also adds a
    proper .lnk to the app exe with --chrome."""
    chrome = find_chrome()
    ext = prepare_extension(data_dir)
    if chrome is None or ext is None:
        return None
    profile = profile_dir(data_dir)
    profile.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
        shortcut = desktop / "Personal Markdown Library — Chrome.cmd"
        content = ("@echo off\r\n"
                   f'start "" "{chrome}" --user-data-dir="{profile}" '
                   f'--no-first-run --no-default-browser-check '
                   f'--load-extension="{ext}" "{url}"\r\n')
    else:
        desktop = Path.home() / "Desktop"
        shortcut = desktop / "Personal Markdown Library — Chrome.sh"
        content = (f'#!/bin/sh\nexec "{chrome}" --user-data-dir="{profile}" '
                   f'--no-first-run --no-default-browser-check '
                   f'--load-extension="{ext}" "{url}"\n')
    try:
        desktop.mkdir(parents=True, exist_ok=True)
        shortcut.write_text(content, encoding="utf-8")
        if not sys.platform.startswith("win"):
            shortcut.chmod(0o755)
    except OSError:
        return None
    return shortcut
