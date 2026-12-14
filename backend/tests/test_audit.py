"""§11 final-audit regression tests (v1.0.1 fixes)."""
import os
import sys

import pytest
import yaml
from conftest import HEADERS


def test_session_endpoint_gated_to_dev(client, monkeypatch):
    monkeypatch.delenv("PML_DEV", raising=False)
    assert client.get("/api/v1/session").status_code == 404
    monkeypatch.setenv("PML_DEV", "1")
    r = client.get("/api/v1/session")
    assert r.status_code == 200 and r.json()["token"]


def test_csp_script_nonce_no_unsafe_inline(client):
    r = client.get("/api/v1/health")
    csp = r.headers["content-security-policy"]
    assert "script-src 'self' 'nonce-" in csp
    assert "script-src 'self' 'unsafe-inline'" not in csp


def test_create_title_cannot_inject_yaml(client, library):
    evil = 'x"\nstatus: pwned\ninjected: "yes'
    r = client.post("/api/v1/documents", headers=HEADERS, json={
        "library_id": client.library["id"], "folder": "", "filename": "inj.md",
        "template": "frontmatter", "title": evil})
    assert r.status_code == 200, r.text
    text = (library / "inj.md").read_text(encoding="utf-8")
    front = text.split("---")[1]
    data = yaml.safe_load(front)
    assert data["title"] == evil
    assert "status" not in data and "injected" not in data


def test_symlinked_managed_folder_blocked(client, library, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    managed = library / "_library-inbox"
    if managed.exists():
        managed.rmdir()
    os.symlink(outside, managed)
    r = client.post("/api/v1/imports", headers=HEADERS,
                    data={"library_id": client.library["id"]},
                    files=[("files", ("new.md", b"# hi\n", "text/markdown"))])
    assert r.status_code == 400
    assert not (outside / "new.md").exists()


def test_symlinked_archive_and_trash_blocked(client, library, tmp_path):
    docs = client.get("/api/v1/documents").json()["documents"]
    doc = next(d for d in docs if d["rel_path"] == "wp-security.md")
    outside = tmp_path / "outside2"
    outside.mkdir()
    os.symlink(outside, library / "_archive")
    r = client.post(f"/api/v1/documents/{doc['id']}/archive", headers=HEADERS)
    assert r.status_code == 400
    assert (library / "wp-security.md").exists()
    os.symlink(outside, library / ".pml-trash")
    r = client.post(f"/api/v1/documents/{doc['id']}/trash", headers=HEADERS)
    assert r.status_code == 400
    assert (library / "wp-security.md").exists()
    assert list(outside.iterdir()) == []


# --- additional §11 audit regressions ---

def test_fenced_code_language_cannot_inject_attributes():
    from backend.app.render import render_markdown
    html = render_markdown("```x onmouseover=alert(1)\ncode\n```", "d1")
    assert "onmouseover" not in html
    assert 'class="language-x"' in html
    html = render_markdown("```python\ncode\n```", "d1")
    assert 'class="language-python"' in html


def test_crafted_brackets_do_not_hang_render_or_parser():
    import time

    from backend.app.parser import parse_document
    from backend.app.render import render_markdown
    body = "[" * 50000
    t0 = time.perf_counter()
    render_markdown(body, "d1")
    parse_document(body, "x.md")
    assert time.perf_counter() - t0 < 5


def test_yaml_alias_bomb_is_capped():
    from backend.app.parser import parse_document
    bomb = '---\na: &a ["lol","lol","lol","lol","lol","lol","lol","lol","lol"]\n'
    for i in range(1, 8):
        prev = "a" if i == 1 else f"b{i-1}"
        bomb += f"b{i}: &b{i} [" + ",".join([f"*{prev}"] * 9) + "]\n"
    bomb += "---\n# hi\n"
    parsed = parse_document(bomb, "bomb.md")
    assert all(len(v) <= 2000 for v in parsed.frontmatter.values())
    assert parsed.title == "hi"


def test_watcher_restart_after_stop_indexes_again(tmp_path):
    import time

    from backend.app.store import Store
    from backend.app.watcher import LibraryWatcher
    root = tmp_path / "docs"; root.mkdir()
    (root / "a.md").write_text("# A\n", encoding="utf-8")
    store = Store(tmp_path / "data" / "library.db")
    lib = store.add_library(str(root)); store.scan_library(lib["id"])
    w = LibraryWatcher(store, debounce=0.1, reconcile_interval=3600)
    w.start(); w.stop(); w.start()  # restore path: stop then start
    try:
        (root / "new.md").write_text("# New\n\nfresh zzz\n", encoding="utf-8")
        w.enqueue(lib["id"], str(root / "new.md"))
        deadline = time.time() + 5
        found = 0
        while time.time() < deadline and not found:
            with store.lock:
                found = store.conn.execute(
                    "SELECT COUNT(*) c FROM documents WHERE filename='new.md'"
                ).fetchone()["c"]
            time.sleep(0.1)
        assert found == 1
    finally:
        w.stop()


def test_backup_custom_destination_is_listed_and_verifiable(client, tmp_path):
    dest = tmp_path / "elsewhere"
    r = client.post("/api/v1/backups", headers=HEADERS,
                    json={"include_documents": True, "destination": str(dest)})
    assert r.status_code == 200, r.text
    assert r.json()["verification"]["ok"] is True
    listed = client.get("/api/v1/backups").json()["backups"]
    assert any(b["id"] == r.json()["id"] for b in listed)


def test_backup_inside_library_does_not_copy_itself(client, library):
    dest = str(library / "mybackups")
    counts = []
    for _ in range(2):
        r = client.post("/api/v1/backups", headers=HEADERS,
                        json={"include_documents": True, "destination": dest})
        assert r.status_code == 200, r.text
        counts.append(r.json()["document_count"])
    assert counts[0] == counts[1] > 0


def test_svg_asset_served_with_sandbox_csp(client, library):
    (library / "evil.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        encoding="utf-8")
    doc = client.get("/api/v1/documents").json()["documents"][0]
    r = client.get(f"/api/v1/documents/{doc['id']}/asset",
                   params={"path": "evil.svg"})
    assert r.status_code == 200
    assert "sandbox" in r.headers["content-security-policy"]


def test_create_in_excluded_folder_and_windows_names_rejected(client):
    lib_id = client.library["id"]
    for folder in ("_archive", "node_modules", ".hidden"):
        r = client.post("/api/v1/documents", headers=HEADERS, json={
            "library_id": lib_id, "folder": folder, "filename": "x.md"})
        assert r.status_code == 400, folder
    for name in ("CON.md", "a<b.md", "aux.markdown", "..md"):
        r = client.post("/api/v1/documents", headers=HEADERS, json={
            "library_id": lib_id, "folder": "", "filename": name})
        assert r.status_code == 400, name


def test_archive_trashed_document_rejected(client):
    docs = client.get("/api/v1/documents").json()["documents"]
    doc = next(d for d in docs if d["rel_path"] == "wp-security.md")
    assert client.post(f"/api/v1/documents/{doc['id']}/trash",
                       headers=HEADERS).status_code == 200
    r = client.post(f"/api/v1/documents/{doc['id']}/archive", headers=HEADERS)
    assert r.status_code == 400
    items = client.get("/api/v1/trash").json()["items"]
    assert len(items) == 1
    r = client.post(f"/api/v1/trash/{items[0]['id']}/restore", headers=HEADERS)
    assert r.status_code == 200


def test_negative_limits_and_garbage_settings_clamped(client):
    r = client.get("/api/v1/documents", params={"limit": -5, "offset": -2})
    assert r.status_code == 200 and len(r.json()["documents"]) >= 1
    r = client.get("/api/v1/audit-log", params={"limit": -1})
    assert r.status_code == 200
    r = client.put("/api/v1/settings", headers=HEADERS,
                   json={"values": {"language": {"x": 1}, "theme": ["a"]}})
    assert r.json()["language"] in ("fa", "en")
    assert r.json()["theme"] in ("night", "light")


def test_huge_file_scan_streams_and_hashes_fully(client, library):
    import hashlib
    big = library / "big.md"
    payload = b"# Big\n\n" + b"x" * (11 * 1024 * 1024)
    big.write_bytes(payload)
    r = client.post(f"/api/v1/libraries/{client.library['id']}/scan",
                    headers=HEADERS)
    assert r.status_code == 200
    docs = client.get("/api/v1/documents", params={"limit": 500}).json()["documents"]
    doc = next(d for d in docs if d["filename"] == "big.md")
    assert doc["content_hash"] == hashlib.sha256(payload).hexdigest()
    assert "file_too_large_indexed_partially" in doc["warnings"]


def test_recreated_file_at_archived_path_keeps_archive(client, library):
    docs = client.get("/api/v1/documents").json()["documents"]
    doc = next(d for d in docs if d["rel_path"] == "wp-security.md")
    assert client.post(f"/api/v1/documents/{doc['id']}/archive",
                       headers=HEADERS).status_code == 200
    (library / "wp-security.md").write_text("# New security doc\n", encoding="utf-8")
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    archived = client.get("/api/v1/archive").json()["documents"]
    assert any(d["id"] == doc["id"] for d in archived)
    assert (library / "_archive" / "wp-security.md").exists()
    active = client.get("/api/v1/documents").json()["documents"]
    assert any(d["rel_path"] == "wp-security.md" and d["id"] != doc["id"]
               for d in active)


def test_swapped_filenames_scan_does_not_crash(client, library):
    a = library / "guides" / "docker-guide.md"
    b = library / "wp-security.md"
    tmp = library / "swap-tmp.md"
    a.rename(tmp); b.rename(a); tmp.rename(b)
    r = client.post(f"/api/v1/libraries/{client.library['id']}/scan",
                    headers=HEADERS)
    assert r.status_code == 200, r.text


def test_launcher_entry_importable_as_top_level_script():
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    code = ("import importlib.util; "
            "spec = importlib.util.spec_from_file_location('entry', 'launcher_entry.py'); "
            "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); "
            "print(callable(mod.main))")
    r = subprocess.run([sys.executable, "-c", code], cwd=root,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "True" in r.stdout


def test_backup_manifest_must_list_app_db(client, tmp_path):
    import json as _json
    r = client.post("/api/v1/backups", headers=HEADERS,
                    json={"include_documents": True,
                          "destination": str(tmp_path / "bk")})
    assert r.status_code == 200, r.text
    folder = next((tmp_path / "bk").iterdir())
    manifest = _json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"] = [f for f in manifest["files"]
                         if f["path"] != "app/library.db"]
    (folder / "manifest.json").write_text(_json.dumps(manifest), encoding="utf-8")
    r = client.post(f"/api/v1/backups/{manifest['id']}/verify", headers=HEADERS)
    assert r.json()["ok"] is False
    r = client.post(f"/api/v1/backups/{manifest['id']}/restore", headers=HEADERS,
                    json={"restore_app_state": True})
    assert r.status_code == 422


def test_backup_restore_rejects_non_markdown_paths(client, library, tmp_path):
    import hashlib
    import json as _json
    r = client.post("/api/v1/backups", headers=HEADERS,
                    json={"include_documents": True,
                          "destination": str(tmp_path / "bk2")})
    assert r.status_code == 200, r.text
    folder = next((tmp_path / "bk2").iterdir())
    manifest = _json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    payload = b"#!/bin/sh\nevil\n"
    evil = folder / "documents" / "evil"
    evil.parent.mkdir(parents=True, exist_ok=True)
    evil.write_bytes(payload)
    manifest["files"].append({
        "path": "documents/evil", "sha256": hashlib.sha256(payload).hexdigest(),
        "size": len(payload), "kind": "document",
        "library_id": client.library["id"], "rel_path": ".git/hooks/pre-commit"})
    (folder / "manifest.json").write_text(_json.dumps(manifest), encoding="utf-8")
    r = client.post(f"/api/v1/backups/{manifest['id']}/restore", headers=HEADERS,
                    json={"restore_documents": True, "conflict_policy": "overwrite"})
    assert r.status_code == 200, r.text
    assert not (library / ".git" / "hooks" / "pre-commit").exists()
    assert r.json()["documents"]["failed"]


@pytest.mark.skipif(sys.platform == "win32",
                    reason="httpx test transport cannot send latin-1 header bytes on Windows")
def test_non_ascii_token_header_is_403_not_500(client):
    r = client.post("/api/v1/indexing/rebuild",
                    headers={"x-pml-token": b"t\xf6k\xe9n"})  # latin-1 bytes, as on the wire
    assert r.status_code == 403
    assert r.headers.get("cache-control") == "no-store"
