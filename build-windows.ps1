# Build the Windows executable. Run on Windows with Python 3.11+ and Node 20+.
# Usage:  .\build-windows.ps1              (one-folder, recommended)
#         .\build-windows.ps1 -OneFile     (single exe)
#         .\build-windows.ps1 -Installer   (one-folder + Inno Setup installer)
param([switch]$OneFile, [switch]$Installer)
$ErrorActionPreference = "Stop"
# Native commands (npm/pip/PyInstaller) do not stop the script on
# non-zero exit by themselves; check after every call so a failed
# frontend build can never package a stale dist.
function Assert-LastExit($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE" }
}
Set-Location $PSScriptRoot

Write-Host "== Building frontend =="
Push-Location frontend
npm ci; Assert-LastExit "npm ci"
npm run build; Assert-LastExit "npm run build"
Pop-Location

Write-Host "== Python environment =="
if (-not (Test-Path .venv-build)) { python -m venv .venv-build }
& .\.venv-build\Scripts\python.exe -m pip install --upgrade pip; Assert-LastExit "pip upgrade"
& .\.venv-build\Scripts\python.exe -m pip install -r requirements.txt "pyinstaller==6.11.1" "pystray==0.19.5" "Pillow==11.0.0"; Assert-LastExit "pip install"

Write-Host "== PyInstaller =="
if ($OneFile) { $env:PML_ONEFILE = "1" } else { Remove-Item Env:PML_ONEFILE -ErrorAction SilentlyContinue }
& .\.venv-build\Scripts\python.exe -m PyInstaller --noconfirm --clean personal-markdown-library.spec; Assert-LastExit "PyInstaller"

if ($Installer) {
    if ($OneFile) { throw "Installer wraps the one-folder build; do not combine -OneFile and -Installer" }
    $iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if (-not $iscc) {
        $candidate = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
        if (Test-Path $candidate) { $iscc = $candidate }
    }
    if (-not $iscc) { throw "Inno Setup not found. Install Inno Setup 6, then rerun with -Installer." }
    Write-Host "== Inno Setup installer =="
    & $iscc installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE" }
    Write-Host "Installer in dist\installer"
}
Write-Host "Done. Output in dist\ (one-folder: dist\PersonalMarkdownLibrary, single-file: dist\PersonalMarkdownLibrary.exe)"
