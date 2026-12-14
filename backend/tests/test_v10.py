"""v1.0 backup/restore, first-run, diagnostics, system extras tests."""
import json
import zipfile
from datetime import datetime, timedelta, timezone

from conftest import HEADERS, TOKEN


def _create_backup(client, include_documents=False):
    r = client.post("/api/v1/backups",
                    json={"include_documents": include_documents}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


def test_backup_create_verify_list_delete(client, tmp_path):
    est = client.get("/api/v1/backups/estimate?include_documents=true").json()
    assert est["document_count"] >= 6 and est["total_bytes"] > 0
    b = _create_backup(client, include_documents=True)
    assert b["kind"] == "manual" and b["include_documents"]
    assert b["document_count"] >= 6
    assert b["verification"]["ok"] and b["verification"]["checked"] > 6
    listed = client.get("/api/v1/backups").json()["backups"]
    assert [x["id"] for x in listed] == [b["id"]]
    # manifest carries roots inventory + per-file hashes
    folder = tmp_path / "data" / "backups" / b["folder"]
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["roots"] and all(len(f["sha256"]) == 64 for f in manifest["files"])
    assert (folder / "app" / "library.db").is_file()
    # delete requires confirmation
    r = client.post(f"/api/v1/backups/{b['id']}/delete",
                    json={"confirm": False}, headers=HEADERS)
    assert r.status_code == 400
    r = client.post(f"/api/v1/backups/{b['id']}/delete",
                    json={"confirm": True}, headers=HEADERS)
    assert r.status_code == 200 and not folder.exists()
    assert client.get("/api/v1/backups").json()["backups"] == []


def test_backup_state_only_and_custom_destination(client, tmp_path):
    dest = tmp_path / "my-backups"
    r = client.put("/api/v1/backups/settings",
                   json={"destination": str(dest)}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["destination"] == str(dest)
    b = _create_backup(client)
    assert not b["include_documents"] and b["document_count"] == 0
    assert (dest / b["folder"] / "manifest.json").is_file()
    r = client.put("/api/v1/backups/settings",
                   json={"destination": "relative/path"}, headers=HEADERS)
    assert r.status_code == 400


def test_scheduled_backup_and_retention_never_prunes_manual(client):
    app = client.app_ref
    backups = app.state.backups
    manual = _create_backup(client)
    r = client.put("/api/v1/backups/settings",
                   json={"schedule_enabled": True, "interval_hours": 1,
                         "retention": 2}, headers=HEADERS)
    assert r.status_code == 200
    now = datetime.now(timezone.utc)
    made = []
    for i in range(3):
        result = backups.run_scheduled_if_due(now + timedelta(hours=i * 2))
        assert result is not None and result["kind"] == "scheduled"
        made.append(result["id"])
    # not due again immediately
    assert backups.run_scheduled_if_due(now + timedelta(hours=4, minutes=30)) is None
    listed = {b["id"]: b["kind"] for b in client.get("/api/v1/backups").json()["backups"]}
    assert listed[manual["id"]] == "manual"          # manual never pruned
    assert made[0] not in listed                      # oldest scheduled pruned
    assert made[1] in listed and made[2] in listed    # retention = 2


def test_hash_tamper_detection_blocks_restore(client, tmp_path):
    b = _create_backup(client, include_documents=True)
    folder = tmp_path / "data" / "backups" / b["folder"]
    victim = next((folder / "documents").rglob("*.md"))
    victim.write_text("tampered", encoding="utf-8")
    r = client.post(f"/api/v1/backups/{b['id']}/verify", headers=HEADERS)
    assert r.status_code == 200 and not r.json()["ok"]
    assert r.json()["corrupt"]
    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_app_state": True}, headers=HEADERS)
    assert r.status_code == 422


def test_restore_preview_and_app_state_with_safety_snapshot(client):
    # classify a doc, back up, change classification, restore state
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    doc = next(d for d in docs if d["filename"] == "wp-security.md")
    client.post(f"/api/v1/documents/{doc['id']}/classify",
                json={"type": "checklist", "domain": "cybersecurity"}, headers=HEADERS)
    b = _create_backup(client)
    preview = client.post(f"/api/v1/backups/{b['id']}/restore/preview",
                          headers=HEADERS).json()
    assert preview["verification"]["ok"]
    assert preview["roots"][0]["registered_now"]
    assert preview["backup_counts"]["documents"] >= 6
    client.post(f"/api/v1/documents/{doc['id']}/classify",
                json={"type": "guide", "domain": "devops"}, headers=HEADERS)
    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_app_state": True}, headers=HEADERS)
    assert r.status_code == 200, r.text
    report = r.json()
    assert report["app_state_restored"] and report["safety_backup_id"]
    kinds = {x["id"]: x["kind"] for x in client.get("/api/v1/backups").json()["backups"]}
    assert kinds[report["safety_backup_id"]] == "safety"
    after = client.get(f"/api/v1/documents/{doc['id']}").json()
    assert after["effective"]["type"] == "checklist"
    assert after["effective"]["domain"] == "cybersecurity"
    # search still works after restore + reindex
    r = client.post("/api/v1/search", json={"query": "امنیت وردپرس"}, headers=HEADERS)
    assert r.json()["results"]


def test_document_restore_conflict_policies(client, library):
    b = _create_backup(client, include_documents=True)
    target = library / "wp-security.md"
    original = target.read_text(encoding="utf-8")
    target.write_text("# نسخه‌ی تغییرکرده\n", encoding="utf-8")
    (library / "prompt-logo.md").unlink()

    preview = client.post(f"/api/v1/backups/{b['id']}/restore/preview",
                          headers=HEADERS).json()
    assert preview["documents"]["conflict"] == 1
    assert preview["documents"]["missing_on_disk"] == 1

    # skip: conflict untouched, missing restored
    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_documents": True, "conflict_policy": "skip"},
                    headers=HEADERS).json()
    assert r["documents"]["skipped"] == 1 and r["documents"]["restored"] == 1
    assert target.read_text(encoding="utf-8") == "# نسخه‌ی تغییرکرده\n"
    assert (library / "prompt-logo.md").is_file()

    # copy: restored as separate file, conflict still untouched
    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_documents": True, "conflict_policy": "copy"},
                    headers=HEADERS).json()
    assert r["documents"]["copied_as_new"] == 1
    assert (library / "wp-security (restored).md").read_text(encoding="utf-8") == original
    assert target.read_text(encoding="utf-8") == "# نسخه‌ی تغییرکرده\n"

    # overwrite: only by explicit policy choice
    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_documents": True, "conflict_policy": "overwrite"},
                    headers=HEADERS).json()
    assert r["documents"]["overwritten"] == 1
    assert target.read_text(encoding="utf-8") == original

    r = client.post(f"/api/v1/backups/{b['id']}/restore",
                    json={"restore_documents": True, "conflict_policy": "yolo"},
                    headers=HEADERS)
    assert r.status_code == 400
    r = client.post(f"/api/v1/backups/{b['id']}/restore", json={}, headers=HEADERS)
    assert r.status_code == 400


def test_first_run_state_and_wizard_completion(client, tmp_path):
    # fixture already registered a library -> wizard not needed
    state = client.get("/api/v1/first-run").json()
    assert state["needed"] is False and state["libraries"] == 1
    r = client.post("/api/v1/first-run/reset", headers=HEADERS).json()
    assert r["completed"] is False
    r = client.post("/api/v1/first-run/complete",
                    json={"language": "en", "theme": "light",
                          "backup_schedule_enabled": True,
                          "backup_interval_hours": 12, "backup_retention": 5},
                    headers=HEADERS).json()
    assert r["completed"] is True and r["language"] == "en"
    assert r["backup"]["schedule_enabled"] is True
    assert r["backup"]["retention"] == 5
    settings = client.get("/api/v1/settings").json()
    assert settings["language"] == "en" and settings["theme"] == "light"
    # fresh app with no libraries needs the wizard; skip is resumable
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    app = create_app(data_dir=tmp_path / "fresh", port=8766, token=TOKEN,
                     start_watcher=False)
    with TestClient(app, base_url="http://127.0.0.1:8766", headers=HEADERS) as c:
        assert c.get("/api/v1/first-run").json()["needed"] is True
        c.post("/api/v1/first-run/skip", headers=HEADERS)
        assert c.get("/api/v1/first-run").json()["needed"] is False
        c.post("/api/v1/first-run/reset", headers=HEADERS)
        assert c.get("/api/v1/first-run").json()["needed"] is True


def test_diagnostics_and_export_scrubbing(client, tmp_path, library):
    from backend.app import diagnostics as diag
    store = client.app_ref.state.store
    data_dir = tmp_path / "data"
    diag.record_error(store, data_dir, "test",
                      f"boom at {library}/secret.md token=supersecretvalue1234567890")
    r = client.get("/api/v1/diagnostics")
    assert r.status_code == 200
    d = r.json()
    assert d["version"] == "1.0.6" and d["db_integrity"] == "ok"
    assert d["index_consistent"] is True
    assert d["counts"]["documents_active"] >= 6
    assert d["recent_errors"]
    assert "supersecretvalue" not in json.dumps(d)
    exp = client.post("/api/v1/diagnostics/export", headers=HEADERS).json()
    dl = client.get(exp["download_url"])
    assert dl.status_code == 200
    zpath = tmp_path / "diag.zip"
    zpath.write_bytes(dl.content)
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        assert "diagnostics.json" in names and "errors.log" in names
        blob = b"".join(z.read(n) for n in names).decode("utf-8", "replace")
    assert "supersecretvalue" not in blob
    assert str(library) not in blob and str(tmp_path) not in blob
    assert "<library-root>" in blob or "<home>" in blob or "<app-data>" in blob


def test_system_status_and_autostart_guard(client):
    r = client.get("/api/v1/system/status").json()
    assert r["version"] == "1.0.6"
    assert "tray_available" in r and "autostart" in r
    import sys
    if not sys.platform.startswith("win"):
        assert r["autostart"]["supported"] is False
        out = client.post("/api/v1/system/autostart",
                          json={"enabled": True}, headers=HEADERS).json()
        assert out["supported"] is False and out["message"]


def test_security_on_new_endpoints(client):
    for method, path, body in [
        ("POST", "/api/v1/backups", {}),
        ("PUT", "/api/v1/backups/settings", {"retention": 3}),
        ("POST", "/api/v1/first-run/complete", {}),
        ("POST", "/api/v1/diagnostics/export", None),
        ("POST", "/api/v1/system/autostart", {"enabled": True}),
    ]:
        r = client.request(method, path, json=body, headers={"x-pml-token": ""})  # no token
        assert r.status_code == 403, (method, path, r.status_code)
    r = client.post("/api/v1/backups", json={},
                    headers={**HEADERS, "host": "127.0.0.1.evil.example:8766"})
    assert r.status_code == 403
    r = client.post("/api/v1/backups", json={},
                    headers={**HEADERS, "origin": "http://evil.example"})
    assert r.status_code == 403
