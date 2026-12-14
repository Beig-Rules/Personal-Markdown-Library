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
    assert launcher._already_running(lock)[:2] == (8766, "1.0.2")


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
    assert f"{folder}browser-extension/manifest.json" in names
    assert f"{folder}browser-extension/popup.html" in names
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


# ---------- classification dropdowns (every field a dropdown) ----------
import pytest
from conftest import HEADERS, TOKEN
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture()
def fresh(tmp_path):
    app = create_app(data_dir=tmp_path / "data", port=8766, token=TOKEN,
                     start_watcher=False, reconcile_interval=3600)
    with TestClient(app, base_url="http://127.0.0.1:8766", headers=HEADERS) as c:
        yield c


def _import_one(client, name="note.md", text="# یادداشت\n\nمتن سند.\n"):
    r = client.post("/api/v1/imports",
                    files=[("files", (name, text.encode(), "text/markdown"))],
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    return r.json()["results"][0]["document_id"]


def test_taxonomy_feeds_every_dropdown_including_project_tags(fresh):
    dims = fresh.get("/api/v1/taxonomy").json()["dimensions"]
    for dim in ("type", "domain", "status", "project", "purpose",
                "tags", "tools", "intent", "task", "platforms"):
        assert dim in dims, dim
    assert any(t["value"] == "checklist" for t in dims["type"])


def test_dropdown_save_round_trip_and_new_terms_created(fresh):
    doc_id = _import_one(fresh)
    r = fresh.post(f"/api/v1/documents/{doc_id}/classify", headers=HEADERS, json={
        "type": "checklist", "domain": "devops", "status": "verified",
        "project": "پروژه‌ی تازه", "purpose": "implementation",
        "tags": ["docker", "شبکه"], "tools": ["docker", "ابزار-تازه"],
        "intents": ["implement"], "tasks": ["installation"],
        "platforms": ["windows", "linux"]})
    assert r.status_code == 200, r.text
    eff = r.json()["effective"]
    assert eff["type"] == "checklist" and eff["project"] == "پروژه‌ی تازه"
    assert sorted(eff["tags"]) == sorted(["docker", "شبکه"])
    assert sorted(eff["platforms"]) == ["linux", "windows"]
    # New terms now exist in the taxonomy for every future dropdown.
    dims = fresh.get("/api/v1/taxonomy").json()["dimensions"]
    assert any(t["value"] == "پروژه‌ی تازه" for t in dims["project"])
    assert any(t["value"] == "شبکه" for t in dims["tags"])
    assert any(t["value"] == "ابزار-تازه" for t in dims["tools"])


def test_empty_classification_save_succeeds(fresh):
    doc_id = _import_one(fresh)
    r = fresh.post(f"/api/v1/documents/{doc_id}/classify", headers=HEADERS, json={
        "type": None, "domain": "", "status": None, "project": None,
        "purpose": None, "tags": [], "tools": [""], "intents": [],
        "tasks": [], "platforms": []})
    assert r.status_code == 200, r.text


def test_invalid_new_term_friendly_error(fresh):
    doc_id = _import_one(fresh)
    r = fresh.post(f"/api/v1/documents/{doc_id}/classify", headers=HEADERS,
                   json={"type": "x" * 81})
    assert r.status_code == 400
    assert "1-80" in r.text  # mapped to friendly fa/en in the UI


# ---------- inject into browser tab ----------
def test_inject_token_flow(fresh):
    doc_id = _import_one(fresh, "inject-me.md", "# سند اینجکت\n\nمتن کامل سند.\n")
    # Minting a code requires the main session token.
    r = fresh.post(f"/api/v1/documents/{doc_id}/inject-token", headers={"x-pml-token": ""})
    assert r.status_code == 403
    r = fresh.post(f"/api/v1/documents/{doc_id}/inject-token", headers=HEADERS)
    assert r.status_code == 200, r.text
    code = r.json()["code"]
    assert r.json()["expires_in"] == 600
    # Extension fetch: no main token, extension origin allowed + CORS.
    r = fresh.get(f"/api/v1/inject/{code}",
                  headers={"Origin": "chrome-extension://abc123"})
    assert r.status_code == 200, r.text
    assert r.json()["filename"] == "inject-me.md"
    assert "متن کامل سند" in r.json()["markdown"]
    assert r.headers.get("access-control-allow-origin") == \
        "chrome-extension://abc123"
    # A random web origin is still forbidden.
    r = fresh.get(f"/api/v1/inject/{code}",
                  headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    # Unknown code -> 404, and only the selected document is exposed.
    assert fresh.get("/api/v1/inject/not-a-code").status_code == 404


def test_inject_extension_zip(fresh):
    r = fresh.get("/api/v1/extension.zip")
    assert r.status_code == 200
    import io
    import zipfile
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "manifest.json" in names  # manifest at zip root (manual install)
    assert "popup.html" in names
    assert "inject-core.js" in names


# ---------- Chrome activation (no silent permanent install) ----------
def test_chrome_argv_is_argv_list():
    from backend.app import extension as ext
    argv = ext.chrome_argv(Path("C:/Chrome/chrome.exe"),
                           Path("C:/data/extension/browser-extension"),
                           "http://127.0.0.1:8766/")
    # Path separators are OS-specific; compare normalized.
    assert [a.replace("\\", "/") for a in argv] == [
        "C:/Chrome/chrome.exe",
        "--load-extension=C:/data/extension/browser-extension",
        "http://127.0.0.1:8766/"]


def test_prepare_extension_versioned(tmp_path):
    from backend.app import extension as ext
    dest = ext.prepare_extension(tmp_path)
    assert dest is not None and (dest / "manifest.json").exists()
    assert (dest / ".pml-version").read_text().strip() == APP_VERSION
    # Second call is a no-op returning the same stable path.
    assert ext.prepare_extension(tmp_path) == dest
    # Stale version marker triggers refresh.
    (dest / ".pml-version").write_text("0.0.1")
    (dest / "stale.txt").write_text("old")
    ext.prepare_extension(tmp_path)
    assert not (dest / "stale.txt").exists()
    assert (dest / ".pml-version").read_text().strip() == APP_VERSION


def test_extension_status_announce_activate(fresh, monkeypatch, tmp_path):
    r = fresh.get("/api/v1/extension/status")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["prepared"] is True and body["version"] == APP_VERSION
    assert body["active"] is False
    # Announce needs no main token (content script), status-only.
    r = fresh.post("/api/v1/extension/announce", json={"version": APP_VERSION})
    assert r.status_code == 200
    assert fresh.get("/api/v1/extension/status").json()["active"] is True
    # Activate requires the main token.
    assert fresh.post("/api/v1/extension/activate", headers={"x-pml-token": ""}).status_code == 403
    # With a fake chrome binary it launches via argv and shortcuts.
    # A real executable on every OS (a shell script is not a valid
    # Win32 application); its arguments are ignored for this test.
    import sys as _sys
    fake = Path(_sys.executable)
    monkeypatch.setenv("PML_CHROME_PATH", str(fake))
    monkeypatch.setenv("HOME", str(tmp_path))
    r = fresh.post("/api/v1/extension/activate", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["chrome"] == str(fake)
