"""v1.0.6 audit-medium fixes.

1. Token required on every /api/* route (reads included); token rides
   the URL fragment from the launcher, never served HTML.
2. Crafted-DB IDs can no longer become path components in backup
   document copies or trash.
"""
from pathlib import Path

from conftest import HEADERS


def test_get_routes_require_token(client):
    for path in ("/api/v1/documents", "/api/v1/dashboard",
                 "/api/v1/documents/x/content", "/api/v1/audit-log",
                 "/api/v1/backups", "/api/v1/diagnostics",
                 "/api/v1/extension/status", "/api/v1/settings"):
        r = client.get(path, headers={"x-pml-token": ""})
        assert r.status_code == 403, (path, r.status_code)
    # Exemptions: health probe only (inject code is capability-based).
    assert client.get("/api/v1/health",
                      headers={"x-pml-token": ""}).status_code == 200
    # With token, reads work.
    assert client.get("/api/v1/documents", headers=HEADERS).status_code == 200


def test_dashboard_html_never_contains_token(client):
    r = client.get("/")
    if r.status_code == 200:
        assert "__PML_TOKEN__" not in r.text
        assert "test-token" not in r.text


def test_crafted_ids_cannot_escape_backup_or_trash(client, tmp_path):
    store = client.app_ref.state.store
    docs = client.get("/api/v1/documents?limit=100").json()["documents"]
    wp = next(d for d in docs if d["filename"] == "wp-security.md")
    # Craft IDs as a restored malicious backup could.
    with store.lock:
        store.conn.execute("PRAGMA foreign_keys=OFF")
        store.conn.execute("UPDATE documents SET id=? WHERE id=?",
                           ("../../evil-doc", wp["id"]))
        store.conn.execute(
            "UPDATE documents SET library_id=? WHERE library_id=?",
            ("../../../../evil-lib", client.library["id"]))
        store.conn.execute(
            "UPDATE libraries SET id=? WHERE id=?",
            ("../../../../evil-lib", client.library["id"]))
        store.conn.commit()
        store.conn.execute("PRAGMA foreign_keys=ON")
    # Trash: file must land inside .pml-trash with a sanitized component.
    from backend.app import operations
    operations.trash_document(store, "../../evil-doc")
    root = Path(client.library["root_path"])
    trashed = list((root / ".pml-trash").rglob("wp-security.md"))
    assert len(trashed) == 1
    assert ".." not in trashed[0].relative_to(root).parts
    assert not (tmp_path / "evil-doc").exists()
    # Backup incl. documents: copies stay inside the backup folder.
    r = client.post("/api/v1/backups", json={"include_documents": True},
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    assert not (tmp_path / "evil-lib").exists()
    assert not (Path.home() / "evil-lib").exists()
