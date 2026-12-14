"""v0.2 safe management & editing tests."""
import hashlib

from conftest import HEADERS


def _doc_id(client, filename):
    docs = client.get("/api/v1/documents?limit=200").json()["documents"]
    return next(d["id"] for d in docs if d["filename"] == filename)


def _editor(client, doc_id):
    r = client.get(f"/api/v1/documents/{doc_id}/editor")
    assert r.status_code == 200, r.text
    return r.json()


# ---------- create ----------
def test_create_with_frontmatter_template_and_index(client, library):
    r = client.post("/api/v1/documents", headers=HEADERS, json={
        "library_id": client.library["id"], "folder": "guides",
        "filename": "new-note.md", "template": "frontmatter", "title": "یادداشت تازه"})
    assert r.status_code == 200, r.text
    doc = r.json()
    text = (library / "guides" / "new-note.md").read_text(encoding="utf-8")
    assert "id:" in text and "یادداشت تازه" in text and "created:" in text
    assert doc["frontmatter_id"]
    hits = client.post("/api/v1/search", headers=HEADERS,
                       json={"query": "یادداشت تازه"}).json()["results"]
    assert any(h["id"] == doc["id"] for h in hits)


def test_create_never_overwrites_and_validates(client, library):
    before = (library / "wp-security.md").read_bytes()
    r = client.post("/api/v1/documents", headers=HEADERS, json={
        "library_id": client.library["id"], "folder": "", "filename": "wp-security.md"})
    assert r.status_code == 409
    assert (library / "wp-security.md").read_bytes() == before
    for bad in ({"folder": "../escape", "filename": "x.md"},
                {"folder": "", "filename": "x.txt"},
                {"folder": "", "filename": "../x.md"},
                {"folder": ".hidden", "filename": "x.md"}):
        r = client.post("/api/v1/documents", headers=HEADERS,
                        json={"library_id": client.library["id"], **bad})
        assert r.status_code == 400, bad
    assert not (library.parent / "escape").exists()


# ---------- edit / save ----------
def test_save_updates_file_and_index(client, library):
    doc_id = _doc_id(client, "wp-security.md")
    ed = _editor(client, doc_id)
    new = ed["content"] + "\nواژه‌ی یکتای زبرجد برای جستجو.\n"
    r = client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
                   json={"content": new, "base_hash": ed["base_hash"]})
    assert r.status_code == 200, r.text
    assert "زبرجد" in (library / "wp-security.md").read_text(encoding="utf-8")
    hits = client.post("/api/v1/search", headers=HEADERS,
                       json={"query": "زبرجد"}).json()["results"]
    assert hits and hits[0]["id"] == doc_id
    # recovery copy of previous version exists
    hist = client.get(f"/api/v1/documents/{doc_id}/history").json()["copies"]
    assert len(hist) == 1 and hist[0]["reason"] == "before_save"


def test_external_change_conflict_with_diff_then_choices(client, library):
    doc_id = _doc_id(client, "wp-security.md")
    ed = _editor(client, doc_id)
    path = library / "wp-security.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nتغییر خارجی\n", encoding="utf-8")
    r = client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
                   json={"content": ed["content"] + "\nویرایش من\n",
                         "base_hash": ed["base_hash"]})
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert detail["error"] == "external_change_conflict"
    assert "تغییر خارجی" in detail["diff"] and "ویرایش من" in detail["diff"]
    assert detail["options"] == ["reload", "overwrite", "save_as_copy"]
    # file untouched by the rejected save
    assert "ویرایش من" not in path.read_text(encoding="utf-8")
    # save-as-copy keeps both
    r = client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
                   json={"content": ed["content"] + "\nویرایش من\n",
                         "base_hash": ed["base_hash"], "save_as_copy": True})
    assert r.status_code == 200, r.text
    assert (library / "wp-security (copy).md").exists()
    # explicit overwrite wins
    r = client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
                   json={"content": ed["content"] + "\nنهایی\n",
                         "base_hash": ed["base_hash"], "force": True})
    assert r.status_code == 200
    assert "نهایی" in path.read_text(encoding="utf-8")


def test_bom_and_crlf_preserved(client, library):
    p = library / "crlf.md"
    p.write_bytes(b"\xef\xbb\xbf# Title\r\n\r\nline one\r\nline two\r\n")
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    doc_id = _doc_id(client, "crlf.md")
    ed = _editor(client, doc_id)
    assert ed["encoding"] == "utf-8-sig" and ed["newline"] == "CRLF"
    r = client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
                   json={"content": "# Title\n\nedited\n", "base_hash": ed["base_hash"]})
    assert r.status_code == 200, r.text
    data = p.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b"")


def test_preview_sanitizes_and_blocks_remote_images(client):
    doc_id = _doc_id(client, "evil.md")
    r = client.post(f"/api/v1/documents/{doc_id}/preview", headers=HEADERS, json={
        "content": "# x\n\n<script>alert(1)</script>\n\n![t](https://evil.example/p.png)\n"})
    assert r.status_code == 200
    html = r.json()["html"]
    assert "<script>" not in html and "evil.example" not in html


# ---------- frontmatter write-back ----------
def test_frontmatter_writeback_preserves_unknown_fields_and_body(client, library):
    p = library / "custom.md"
    p.write_text("---\ntitle: سند سفارشی\nmy_custom_field: keep-me\n"
                 "nested:\n  a: 1\n---\n# بدنه\n\nمتن اصلی دست‌نخورده.\n",
                 encoding="utf-8")
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    doc_id = _doc_id(client, "custom.md")
    client.post(f"/api/v1/inbox/{doc_id}/classify", headers=HEADERS, json={
        "type": "guide", "domain": "devops", "status": "verified",
        "tags": ["docker"], "tools": ["docker"]})
    prev = client.post(f"/api/v1/documents/{doc_id}/frontmatter/preview",
                       headers=HEADERS).json()
    assert prev["changed"] and "type: guide" in prev["diff"]
    # preview alone must not modify the file
    assert "type: guide" not in p.read_text(encoding="utf-8")
    r = client.post(f"/api/v1/documents/{doc_id}/frontmatter/apply",
                    headers=HEADERS, json={"base_hash": prev["base_hash"]})
    assert r.status_code == 200, r.text
    text = p.read_text(encoding="utf-8")
    assert "my_custom_field: keep-me" in text
    assert "type: guide" in text and "tags:" in text
    assert text.endswith("# بدنه\n\nمتن اصلی دست‌نخورده.\n")
    # stale base hash is rejected
    r = client.post(f"/api/v1/documents/{doc_id}/frontmatter/apply",
                    headers=HEADERS, json={"base_hash": prev["base_hash"]})
    assert r.status_code == 409


# ---------- rename / move ----------
def test_move_preview_shows_link_impact(client):
    doc_id = _doc_id(client, "wp-security.md")
    r = client.post(f"/api/v1/documents/{doc_id}/move/preview", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "guides",
        "filename": "wp-security.md"})
    assert r.status_code == 200, r.text
    prev = r.json()
    assert prev["destination_exists"] is False
    incoming = prev["impact"]["incoming"]
    assert any(i["rel_path"] == "guides/docker-guide.md" for i in incoming)


def test_move_with_approved_link_update(client, library):
    doc_id = _doc_id(client, "wp-security.md")
    r = client.post(f"/api/v1/documents/{doc_id}/move", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "guides",
        "filename": "wordpress-security.md", "update_links": True})
    assert r.status_code == 200, r.text
    assert r.json()["document"]["id"] == doc_id  # identity preserved
    assert (library / "guides" / "wordpress-security.md").exists()
    assert not (library / "wp-security.md").exists()
    docker = (library / "guides" / "docker-guide.md").read_text(encoding="utf-8")
    assert "wordpress-security.md" in docker
    health = client.get("/api/v1/health-report").json()
    broken_targets = [b["raw_target"] for b in health["broken_links"]]
    assert not any("wordpress-security" in t or t.endswith("wp-security.md")
                   for t in broken_targets)


def test_move_without_link_update_and_no_overwrite(client, library):
    doc_id = _doc_id(client, "prompt-logo.md")
    r = client.post(f"/api/v1/documents/{doc_id}/move", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "guides",
        "filename": "docker-guide.md"})
    assert r.status_code == 409  # destination exists
    r = client.post(f"/api/v1/documents/{doc_id}/move", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "../outside",
        "filename": "x.md"})
    assert r.status_code == 400
    assert (library / "prompt-logo.md").exists()


def test_move_outgoing_links_rewritten(client, library):
    doc_id = _doc_id(client, "docker-guide.md")
    r = client.post(f"/api/v1/documents/{doc_id}/move", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "",
        "filename": "docker-guide.md", "update_links": True})
    assert r.status_code == 200, r.text
    text = (library / "docker-guide.md").read_text(encoding="utf-8")
    assert "(wp-security.md)" in text  # was ../wp-security.md from guides/


# ---------- archive / trash ----------
def test_archive_and_unarchive(client, library):
    doc_id = _doc_id(client, "prompt-logo.md")
    r = client.post(f"/api/v1/documents/{doc_id}/archive", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert not (library / "prompt-logo.md").exists()
    assert (library / "_archive" / "prompt-logo.md").exists()
    assert client.get("/api/v1/archive").json()["documents"][0]["id"] == doc_id
    # scan must not resurrect or lose it
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    assert client.get(f"/api/v1/documents/{doc_id}").json()["status"] == "archived"
    r = client.post(f"/api/v1/documents/{doc_id}/unarchive", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert (library / "prompt-logo.md").exists()
    assert client.get(f"/api/v1/documents/{doc_id}").json()["status"] == "active"


def test_trash_restore_and_permanent_delete_gating(client, library):
    doc_id = _doc_id(client, "prompt-logo.md")
    r = client.post(f"/api/v1/documents/{doc_id}/trash", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert not (library / "prompt-logo.md").exists()
    items = client.get("/api/v1/trash").json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["original_rel_path"] == "prompt-logo.md"
    manifest = library / ".pml-trash" / doc_id / "manifest.json"
    assert manifest.exists()
    # permanent delete requires explicit confirmation
    r = client.post(f"/api/v1/trash/{item['id']}/permanent-delete",
                    headers=HEADERS, json={"confirm": False})
    assert r.status_code == 400
    # restore brings it back, identity preserved
    r = client.post(f"/api/v1/trash/{item['id']}/restore", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert (library / "prompt-logo.md").exists()
    assert r.json()["document"]["id"] == doc_id
    # trash again, then confirmed permanent delete
    client.post(f"/api/v1/documents/{doc_id}/trash", headers=HEADERS)
    item = client.get("/api/v1/trash").json()["items"][0]
    r = client.post(f"/api/v1/trash/{item['id']}/permanent-delete",
                    headers=HEADERS, json={"confirm": True})
    assert r.status_code == 200
    assert client.get(f"/api/v1/documents/{doc_id}").status_code == 404
    assert not (library / ".pml-trash" / doc_id).exists()


def test_trash_restore_conflict_safe(client, library):
    doc_id = _doc_id(client, "prompt-logo.md")
    client.post(f"/api/v1/documents/{doc_id}/trash", headers=HEADERS)
    (library / "prompt-logo.md").write_text("# فایل جدید هم‌نام\n", encoding="utf-8")
    item = client.get("/api/v1/trash").json()["items"][0]
    r = client.post(f"/api/v1/trash/{item['id']}/restore", headers=HEADERS)
    assert r.status_code == 409
    assert (library / "prompt-logo.md").read_text(encoding="utf-8").startswith("# فایل جدید")


# ---------- history ----------
def test_history_diff_and_restore(client, library):
    doc_id = _doc_id(client, "wp-security.md")
    ed = _editor(client, doc_id)
    original = ed["content"]
    client.put(f"/api/v1/documents/{doc_id}/content", headers=HEADERS,
               json={"content": original + "\nنسخه دوم\n", "base_hash": ed["base_hash"]})
    copies = client.get(f"/api/v1/documents/{doc_id}/history").json()["copies"]
    assert len(copies) == 1
    diff = client.get(f"/api/v1/documents/{doc_id}/history/{copies[0]['id']}").json()
    assert "نسخه دوم" in diff["diff"]
    current_hash = hashlib.sha256((library / "wp-security.md").read_bytes()).hexdigest()
    r = client.post(f"/api/v1/documents/{doc_id}/history/{copies[0]['id']}/restore",
                    headers=HEADERS, json={"base_hash": "stale"})
    assert r.status_code == 409
    r = client.post(f"/api/v1/documents/{doc_id}/history/{copies[0]['id']}/restore",
                    headers=HEADERS, json={"base_hash": current_hash})
    assert r.status_code == 200, r.text
    assert (library / "wp-security.md").read_text(encoding="utf-8") == original.replace("\r\n", "\n")


# ---------- audit + security ----------
def test_audit_log_records_operations(client):
    doc_id = _doc_id(client, "prompt-logo.md")
    client.post(f"/api/v1/documents/{doc_id}/archive", headers=HEADERS)
    client.post(f"/api/v1/documents/{doc_id}/unarchive", headers=HEADERS)
    entries = client.get("/api/v1/audit-log").json()["entries"]
    actions = [e["action"] for e in entries]
    assert "archive" in actions and "unarchive" in actions
    health = client.get("/api/v1/health-report").json()
    assert health["audit_log"]


def test_new_endpoints_require_token_and_host(client):
    doc_id = _doc_id(client, "wp-security.md")
    assert client.put(f"/api/v1/documents/{doc_id}/content",
                      json={"content": "x", "base_hash": "y"}, headers={"x-pml-token": ""}).status_code == 403
    assert client.post("/api/v1/documents", json={
        "library_id": client.library["id"], "filename": "a.md"}, headers={"x-pml-token": ""}).status_code == 403
    assert client.post(f"/api/v1/documents/{doc_id}/trash", headers={"x-pml-token": ""}).status_code == 403
    r = client.get("/api/v1/trash", headers={"host": "127.0.0.1.evil.example:8766"})
    assert r.status_code == 403
    r = client.post(f"/api/v1/documents/{doc_id}/archive",
                    headers={**HEADERS, "origin": "http://evil.example"})
    assert r.status_code == 403
