"""v1.0.4 hotfix: decided suggestions never reappear.

User bug: after accepting suggestions and saving, they were shown
again. Root cause chain: the classify form held stale state, its
save (replace) wiped the accepted user classification, and
suggestions_for only filtered *rejected* feedback — so accepted
suggestions regenerated. Fixes: accepted+rejected feedback both
filter permanently, form saves record accepted decisions for saved
suggested values, the form merge-syncs accepted values, and
accept-all / reject-all endpoints exist.
"""
from conftest import HEADERS

from backend.app.classify import suggestions_for
from backend.app.store import Store


def _doc(client, filename):
    docs = client.get("/api/v1/documents?limit=100").json()["documents"]
    return next(d for d in docs if d["filename"] == filename)


def _sugg(client, doc_id):
    return client.get(f"/api/v1/documents/{doc_id}/suggestions").json()["suggestions"]


def _decide(client, doc_id, s, decision):
    r = client.post(f"/api/v1/documents/{doc_id}/suggestions/decision",
                    json={"dimension": s["dimension"], "value": s["value"],
                          "decision": decision}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


def test_accept_then_stale_form_save_never_reappears(client):
    wp = _doc(client, "wp-security.md")
    sugg = _sugg(client, wp["id"])
    assert sugg
    for s in sugg:
        _decide(client, wp["id"], s, "accepted")
    assert _sugg(client, wp["id"]) == []
    # The exact user flow that reproduced the bug: «طبقه‌بندی و ذخیره»
    # with the form state from before the accepts (stale lists).
    eff = wp["effective"]
    body = {k: eff.get(k) for k in ("type", "domain", "status", "project", "purpose")}
    body.update({k: [] for k in ("tags", "tools", "intents", "tasks", "platforms")})
    r = client.post(f"/api/v1/documents/{wp['id']}/classify", json=body, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert _sugg(client, wp["id"]) == []
    # Inbox view agrees.
    inbox = client.get("/api/v1/inbox").json()["documents"]
    assert all(d["suggestions"] == [] for d in inbox if d["id"] == wp["id"])


def test_reject_never_reappears(client):
    wp = _doc(client, "wp-security.md")
    sugg = _sugg(client, wp["id"])
    for s in sugg:
        _decide(client, wp["id"], s, "rejected")
    assert _sugg(client, wp["id"]) == []


def test_accept_all_and_reject_all(client):
    wp = _doc(client, "wp-security.md")
    assert _sugg(client, wp["id"])
    r = client.post(f"/api/v1/documents/{wp['id']}/suggestions/decision-all",
                    json={"decision": "accepted"}, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["decided"] > 0 and r.json()["suggestions"] == []
    assert _sugg(client, wp["id"]) == []
    # Accepted values really landed in the classification.
    doc = _doc(client, "wp-security.md")
    assert doc["effective"].get("tools") or doc["effective"].get("type")

    prompt = _doc(client, "prompt-logo.md")
    assert _sugg(client, prompt["id"])
    r = client.post(f"/api/v1/documents/{prompt['id']}/suggestions/decision-all",
                    json={"decision": "rejected"}, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["suggestions"] == []
    assert _sugg(client, prompt["id"]) == []


def test_form_save_of_suggested_values_records_acceptance(client):
    wp = _doc(client, "wp-security.md")
    sugg = _sugg(client, wp["id"])
    assert sugg
    # Save the suggested values through the dropdown form instead of
    # the accept buttons, then clear the classification entirely:
    # the suggestions must still not come back.
    key_of = {"intent": "intents", "task": "tasks"}
    body = {"tags": [], "tools": [], "intents": [], "tasks": [], "platforms": []}
    for s in sugg:
        key = key_of.get(s["dimension"], s["dimension"])
        if key in body:
            body[key].append(s["value"])
        else:
            body[key] = s["value"]
    r = client.post(f"/api/v1/documents/{wp['id']}/classify", json=body, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert _sugg(client, wp["id"]) == []
    empty = {"tags": [], "tools": [], "intents": [], "tasks": [], "platforms": []}
    r = client.post(f"/api/v1/documents/{wp['id']}/classify", json=empty, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert _sugg(client, wp["id"]) == []


def test_decisions_survive_rebuild_and_restart(client):
    wp = _doc(client, "wp-security.md")
    sugg = _sugg(client, wp["id"])
    assert len(sugg) >= 2
    _decide(client, wp["id"], sugg[0], "accepted")
    _decide(client, wp["id"], sugg[1], "rejected")
    decided = {(sugg[0]["dimension"], sugg[0]["value"]),
               (sugg[1]["dimension"], sugg[1]["value"])}
    r = client.post("/api/v1/indexing/rebuild", headers=HEADERS)
    assert r.status_code == 200, r.text
    remaining = {(s["dimension"], s["value"]) for s in _sugg(client, wp["id"])}
    assert not (decided & remaining)
    # Restart: a fresh Store on the same database file.
    store = client.app_ref.state.store
    reopened = Store(store.db_path)
    try:
        remaining = {(s["dimension"], s["value"])
                     for s in suggestions_for(reopened, wp["id"])}
        assert not (decided & remaining)
    finally:
        reopened.conn.close()


def test_decision_all_requires_token_and_valid_decision(client):
    wp = _doc(client, "wp-security.md")
    r = client.post(f"/api/v1/documents/{wp['id']}/suggestions/decision-all",
                    json={"decision": "accepted"}, headers={"x-pml-token": ""})
    assert r.status_code in (401, 403)
    r = client.post(f"/api/v1/documents/{wp['id']}/suggestions/decision-all",
                    json={"decision": "maybe"}, headers=HEADERS)
    assert r.status_code == 400


# ---------- extension activation: dedicated Chrome profile ----------
def test_chrome_argv_dedicated_profile():
    from pathlib import Path

    from backend.app import extension as ext
    argv = ext.chrome_argv(Path("C:/Chrome/chrome.exe"),
                           Path("C:/data/extension/browser-extension"),
                           "http://127.0.0.1:8766/",
                           profile=Path("C:/data/chrome-profile"))
    norm = [a.replace("\\", "/") for a in argv]
    assert "--user-data-dir=C:/data/chrome-profile" in norm
    assert "--load-extension=C:/data/extension/browser-extension" in norm
    assert norm[-1] == "http://127.0.0.1:8766/"


def test_launch_and_shortcut_use_dedicated_profile(client, monkeypatch, tmp_path):
    import sys as _sys

    from backend.app import extension as ext
    monkeypatch.setenv("PML_CHROME_PATH", _sys.executable)
    monkeypatch.setenv("HOME", str(tmp_path))
    launched = {}
    monkeypatch.setattr(ext.subprocess, "Popen",
                        lambda argv, **kw: launched.update(argv=argv))
    result = ext.launch_chrome_with_extension(tmp_path / "data",
                                              "http://127.0.0.1:8766/")
    assert result["mode"] == "dedicated-profile"
    assert any(a.startswith("--user-data-dir=") and "chrome-profile" in a
               for a in launched["argv"])
    shortcut = ext.create_desktop_shortcut(tmp_path / "data",
                                           "http://127.0.0.1:8766/")
    assert shortcut is not None
    content = shortcut.read_text(encoding="utf-8")
    # Shortcut launches the app itself with --chrome (never a URL:
    # dashboard URLs carry the rotating session token since v1.0.6).
    assert "--chrome" in content
    assert "127.0.0.1" not in content and "token" not in content
    # Status reports the dedicated profile; open-extensions-page is
    # token-guarded and launches chrome://extensions in that profile.
    status = client.get("/api/v1/extension/status").json()
    assert status["mode"] == "dedicated-profile"
    assert status["profile"].endswith("chrome-profile")
    assert client.post("/api/v1/extension/open-extensions-page", headers={"x-pml-token": ""}).status_code == 403
    r = client.post("/api/v1/extension/open-extensions-page", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert launched["argv"][-1] == "chrome://extensions"


def test_bundle_contains_standalone_extension_zip(tmp_path):
    import subprocess
    import sys as _sys
    import zipfile
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    fake_exe = tmp_path / "PersonalMarkdownLibrary.exe"
    fake_exe.write_bytes(b"MZ-fake")
    from backend.app.config import APP_VERSION as _V
    fake_setup = tmp_path / f"PersonalMarkdownLibrary-Setup-{_V}.exe"
    fake_setup.write_bytes(b"MZ-fake-setup")
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text("x  PersonalMarkdownLibrary.exe\n")
    out = tmp_path / "out"
    r = subprocess.run(
        [_sys.executable, str(root / "scripts" / "make_bundle.py"),
         "--exe", str(fake_exe), "--installer", str(fake_setup),
         "--sha256sums", str(sums), "--out-dir", str(out)],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    bundle = out / f"personal-markdown-library-v{_V}-bundle.zip"
    with zipfile.ZipFile(bundle) as z:
        names = z.namelist()
        ext_name = (f"PersonalMarkdownLibrary-v{_V}/"
                    f"PersonalMarkdownLibrary-Extension-v{_V}.zip")
        assert ext_name in names
        import io
        inner = zipfile.ZipFile(io.BytesIO(z.read(ext_name)))
        assert "manifest.json" in inner.namelist()  # manifest at root
        assert "popup.html" in inner.namelist()
    standalone = out / f"PersonalMarkdownLibrary-Extension-v{_V}.zip"
    assert standalone.exists()
    with zipfile.ZipFile(standalone) as z:
        assert "manifest.json" in z.namelist()
