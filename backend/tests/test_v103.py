"""v1.0.3 hotfix: updating can no longer hit a Windows-locked exe.

- Launcher detects a running instance WITH its version and opens the
  dashboard with an already-running notice (old-version case included).
- Bundle zip extracts into a versioned folder, never over a running exe.
- Installer closes a running instance via Restart Manager.
"""
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app import launcher  # noqa: E402
from backend.app.config import APP_VERSION  # noqa: E402


class _Resp:
    status = 200

    def __init__(self, body):
        self._body = json.dumps(body).encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_already_running_reports_version(tmp_path, monkeypatch):
    lock = tmp_path / "instance.json"
    lock.write_text(json.dumps({"port": 8766, "pid": 1, "version": "1.0.2"}))
    monkeypatch.setattr(
        launcher.urllib.request, "urlopen",
        lambda url, timeout=2: _Resp(
            {"status": "ok", "documents": 3, "version": "1.0.2"}))
    assert launcher._already_running(lock) == (8766, "1.0.2")


def test_already_running_none_when_dead(tmp_path, monkeypatch):
    lock = tmp_path / "instance.json"
    lock.write_text(json.dumps({"port": 8766, "pid": 1}))

    def boom(url, timeout=2):
        raise OSError("connection refused")

    monkeypatch.setattr(launcher.urllib.request, "urlopen", boom)
    assert launcher._already_running(lock) is None
    assert launcher._already_running(tmp_path / "missing.json") is None


def test_notice_url_carries_versions():
    url = launcher._notice_url(8766, "1.0.2")
    assert url.startswith("http://127.0.0.1:8766/?")
    assert "notice=already-running" in url
    assert "running=1.0.2" in url
    assert f"launched={APP_VERSION}" in url


def _load_bundle_script():
    spec = importlib.util.spec_from_file_location(
        "make_bundle", ROOT / "scripts" / "make_bundle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bundle_extracts_into_versioned_folder(tmp_path, monkeypatch):
    mod = _load_bundle_script()
    exe = tmp_path / "PersonalMarkdownLibrary.exe"
    exe.write_bytes(b"MZ-fake-exe")
    installer = tmp_path / f"PersonalMarkdownLibrary-Setup-{APP_VERSION}.exe"
    installer.write_bytes(b"MZ-fake-setup")
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text("abc  PersonalMarkdownLibrary.exe\n")
    monkeypatch.setattr(sys, "argv", [
        "make_bundle.py", "--exe", str(exe), "--installer", str(installer),
        "--sha256sums", str(sums), "--out-dir", str(tmp_path / "out")])
    assert mod.main() == 0
    bundle = tmp_path / "out" / f"personal-markdown-library-v{APP_VERSION}-bundle.zip"
    with zipfile.ZipFile(bundle) as z:
        names = z.namelist()
        assert z.testzip() is None
        readme = z.read(
            f"PersonalMarkdownLibrary-v{APP_VERSION}/README-START.txt").decode()
    folder = f"PersonalMarkdownLibrary-v{APP_VERSION}/"
    # EVERY entry lives under the versioned folder: extracting beside a
    # previous version can never overwrite its (possibly running) exe.
    assert names and all(n.startswith(folder) for n in names)
    assert f"{folder}PersonalMarkdownLibrary.exe" in names
    assert f"{folder}{installer.name}" in names
    assert f"{folder}SHA256SUMS.txt" in names
    assert any(n.startswith(f"{folder}source/backend/") for n in names)
    # Update instructions present in both languages.
    assert "بستن برنامه" in readme and "Shut down app" in readme
    assert "being used by another process" in readme


def test_installer_closes_running_instance():
    iss = (ROOT / "installer.iss").read_text(encoding="utf-8")
    assert "CloseApplications=yes" in iss
    assert "CloseApplicationsFilter=PersonalMarkdownLibrary.exe" in iss
    assert f'#define MyAppVersion "{APP_VERSION}"' in iss
    # Installer carries Windows version-resource identity metadata.
    assert "VersionInfoProductName=" in iss
    assert "VersionInfoCompany=" in iss


def test_exe_version_resource_metadata():
    spec = (ROOT / "personal-markdown-library.spec").read_text(encoding="utf-8")
    for field in ("CompanyName", "FileDescription", "ProductName",
                  "FileVersion", "ProductVersion", "OriginalFilename",
                  "LegalCopyright"):
        assert field in spec
    assert spec.count("version=version_info") == 2  # onefile + one-folder


def test_signing_pipeline_secret_gated():
    script = (ROOT / "scripts" / "sign-windows.ps1").read_text(encoding="utf-8")
    assert "WINDOWS_CERT_PFX_BASE64" in script
    assert "SKIPPED" in script  # clean skip without secrets
    assert "/tr http://timestamp.digicert.com" in script  # timestamped
    wf = (ROOT / ".github" / "workflows" / "windows-build.yml").read_text(
        encoding="utf-8")
    assert wf.count("sign-windows.ps1") == 3  # folder exe, installer, onefile
    assert "secrets.WINDOWS_CERT_PFX_BASE64" in wf
