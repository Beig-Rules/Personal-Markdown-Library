# PyInstaller spec — build on Windows (PyInstaller cannot cross-compile).
# Produces one-folder by default; set PML_ONEFILE=1 for single-exe.
import os
from PyInstaller.utils.hooks import collect_submodules

onefile = os.environ.get("PML_ONEFILE") == "1"
hidden = collect_submodules("uvicorn") + collect_submodules("watchdog") + [
    "backend.app.main", "backend.app.launcher", "backend.app.backup",
    "backend.app.diagnostics", "backend.app.system_extras",
    "pystray", "PIL", "PIL.Image",
]

a = Analysis(
    ["launcher_entry.py"],
    pathex=["."],
    binaries=[],
    datas=[("frontend/dist", "frontend/dist"), ("assets", "assets"),
           ("docs", "docs"), ("THIRD_PARTY_NOTICES.md", "."),
           ("README.md", ".")],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["uvloop", "tkinter.test"],
    noarchive=False,
)
pyz = PYZ(a.pure)

if onefile:
    exe = EXE(
        pyz, a.scripts, a.binaries, a.datas, [],
        name="PersonalMarkdownLibrary",
        debug=False, strip=False, upx=False, console=False, icon="assets/icon.ico",
    )
else:
    exe = EXE(
        pyz, a.scripts, [], exclude_binaries=True,
        name="PersonalMarkdownLibrary",
        debug=False, strip=False, upx=False, console=False, icon="assets/icon.ico",
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False, upx=False, name="PersonalMarkdownLibrary",
    )
