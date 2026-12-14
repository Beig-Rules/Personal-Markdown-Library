# PyInstaller spec — build on Windows (PyInstaller cannot cross-compile).
# Produces one-folder by default; set PML_ONEFILE=1 for single-exe.
import os
import re
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable,
    VarFileInfo, VarStruct, VSVersionInfo,
)

# Windows version resource (v1.0.3): the exe carries proper identity
# metadata (Properties > Details). NOTE: metadata alone does not remove
# the SmartScreen warning — only an Authenticode certificate issued to a
# verified identity does; see README "Code signing" and the CI signing
# step, which activates when signing secrets are configured.
_version = re.search(r'APP_VERSION = "([^"]+)"',
                     open("backend/app/config.py", encoding="utf-8").read()).group(1)
_vtuple = tuple(int(x) for x in _version.split(".")) + (0,) * (4 - len(_version.split(".")))
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_vtuple, prodvers=_vtuple),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Personal Markdown Library"),
            StringStruct("FileDescription",
                         "Personal Markdown Library — local-first Markdown library"),
            StringStruct("FileVersion", _version),
            StringStruct("InternalName", "PersonalMarkdownLibrary"),
            StringStruct("LegalCopyright", "Copyright (c) Personal Markdown Library"),
            StringStruct("OriginalFilename", "PersonalMarkdownLibrary.exe"),
            StringStruct("ProductName", "Personal Markdown Library"),
            StringStruct("ProductVersion", _version),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 0x04B0])]),
    ],
)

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
           ("docs", "docs"), ("browser-extension", "browser-extension"),
           ("THIRD_PARTY_NOTICES.md", "."),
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
        version=version_info,
    )
else:
    exe = EXE(
        pyz, a.scripts, [], exclude_binaries=True,
        name="PersonalMarkdownLibrary",
        debug=False, strip=False, upx=False, console=False, icon="assets/icon.ico",
        version=version_info,
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False, upx=False, name="PersonalMarkdownLibrary",
    )
