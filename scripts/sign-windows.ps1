# Authenticode-sign Windows binaries in CI (v1.0.3).
#
# Signing activates ONLY when a real code-signing certificate is
# configured via GitHub Actions secrets:
#   WINDOWS_CERT_PFX_BASE64   base64 of the .pfx certificate file
#   WINDOWS_CERT_PASSWORD     the .pfx password
# Without them this script logs a clear skip line and exits 0 — the
# build stays unsigned and SmartScreen will warn on first run.
# A self-signed certificate must NEVER be used here: it does not
# remove the SmartScreen warning and only pretends to.
#
# Usage: .\scripts\sign-windows.ps1 -Files dist\PersonalMarkdownLibrary.exe
param([Parameter(Mandatory = $true)][string[]]$Files)
$ErrorActionPreference = "Stop"

if (-not $env:WINDOWS_CERT_PFX_BASE64) {
    Write-Host "Code signing SKIPPED: no WINDOWS_CERT_PFX_BASE64 secret configured. Binaries stay unsigned; SmartScreen will warn on first run. See README 'Code signing'."
    exit 0
}
if (-not $env:WINDOWS_CERT_PASSWORD) {
    throw "WINDOWS_CERT_PFX_BASE64 is set but WINDOWS_CERT_PASSWORD is missing."
}

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" `
    -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $signtool) { throw "signtool.exe not found (Windows SDK missing on runner)." }

$pfx = Join-Path $env:RUNNER_TEMP "codesign.pfx"
try {
    [IO.File]::WriteAllBytes($pfx, [Convert]::FromBase64String($env:WINDOWS_CERT_PFX_BASE64))
    foreach ($file in $Files) {
        if (-not (Test-Path $file)) { throw "Cannot sign missing file: $file" }
        Write-Host "Signing $file"
        & $signtool.FullName sign /fd SHA256 `
            /tr http://timestamp.digicert.com /td SHA256 `
            /f $pfx /p $env:WINDOWS_CERT_PASSWORD `
            /d "Personal Markdown Library" $file
        if ($LASTEXITCODE -ne 0) { throw "signtool sign failed for $file" }
        & $signtool.FullName verify /pa /v $file
        if ($LASTEXITCODE -ne 0) { throw "signtool verify failed for $file" }
    }
    Write-Host "Code signing complete for: $($Files -join ', ')"
} finally {
    if (Test-Path $pfx) { Remove-Item $pfx -Force }
}
