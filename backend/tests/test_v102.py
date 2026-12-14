"""v1.0.2 correction #1: one-action add, interconnection chains,
today's shelf, orphan cleanup and access-logic enumeration.

These tests drive the API exactly the way the UI does and assert that
every add/remove is visible everywhere immediately (dashboard counts,
documents, search, inbox, shelves, today's shelf, health).
"""
import pytest
from conftest import HEADERS, TOKEN
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture()
def fresh(tmp_path):
    """A brand-new install: no library registered (the user's screenshot)."""
    app = create_app(data_dir=tmp_path / "data", port=8766, token=TOKEN,
                     start_watcher=False, reconcile_interval=3600)
    with TestClient(app, base_url="http://127.0.0.1:8766", headers=HEADERS) as c:
        c.app_ref = app
        yield c


def _import(client, files):
    r = client.post("/api/v1/imports",
                    files=[("files", (name, text.encode(), "text/markdown"))
                           for name, text in files],
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


def _search_ids(client, query, **kw):
    r = client.post("/api/v1/search", json={"query": query, **kw}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return [d["id"] for d in r.json()["results"]]


# ---------- correction #1: add with zero prerequisites ----------
def test_add_file_no_library_no_form_appears_everywhere(fresh):
    assert fresh.get("/api/v1/dashboard").json()["stats"]["libraries"] == 0
    out = _import(fresh, [
        ("docker-note.md", "# یادداشت داکر\n\nنصب و شبکه‌بندی کانتینر.\n"),
        ("seo-note.md", "# یادداشت سئو\n\nلینک‌سازی داخلی.\n"),
    ])
    assert out["counts"] == {"imported": 2, "duplicates": 0, "rejected": 0}
    doc_id = out["results"][0]["document_id"]
    assert doc_id
    dash = fresh.get("/api/v1/dashboard").json()
    assert dash["stats"]["documents"] == 2
    assert dash["stats"]["inbox"] == 2
    assert dash["stats"]["libraries"] == 1  # managed library auto-created
    assert doc_id in [d["id"] for d in dash["recent"]]
    shelf_ids = [d["id"] for d in dash["today_shelf"]["items"]]
    assert doc_id in shelf_ids
    shelf_doc = next(d for d in dash["today_shelf"]["items"] if d["id"] == doc_id)
    assert "added_today" in shelf_doc["shelf_reasons"]
    assert doc_id in [d["id"] for d in
                      fresh.get("/api/v1/documents").json()["documents"]]
    assert doc_id in [d["id"] for d in
                      fresh.get("/api/v1/inbox").json()["documents"]]
    assert doc_id in _search_ids(fresh, "داکر")
    # duplicate re-add is reported, not an error, and changes nothing
    out2 = _import(fresh, [("copy.md", "# یادداشت داکر\n\nنصب و شبکه‌بندی کانتینر.\n")])
    assert out2["counts"]["duplicates"] == 1
    assert fresh.get("/api/v1/dashboard").json()["stats"]["documents"] == 2


def test_create_document_no_library(fresh):
    r = fresh.post("/api/v1/documents",
                   json={"filename": "fresh-note.md", "title": "یادداشت تازه"},
                   headers=HEADERS)
    assert r.status_code == 200, r.text
    doc = r.json()
    assert doc["id"] in _search_ids(fresh, "یادداشت تازه")
    assert fresh.get("/api/v1/dashboard").json()["stats"]["documents"] == 1


def test_empty_optional_fields_never_error(fresh):
    out = _import(fresh, [("a.md", "# سند الف\n\nمتن.\n")])
    doc_id = out["results"][0]["document_id"]
    # classification form submitted completely empty / whitespace
    r = fresh.post(f"/api/v1/documents/{doc_id}/classify", headers=HEADERS, json={
        "type": "", "domain": "   ", "status": None, "project": "",
        "purpose": "", "tags": ["", "  "], "tools": [], "intents": [""],
        "tasks": [], "platforms": [" "]})
    assert r.status_code == 200, r.text
    eff = r.json()["effective"]
    for key in ("type", "domain", "status", "project", "purpose",
                "tags", "tools", "intents", "tasks", "platforms"):
        assert not eff.get(key), (key, eff.get(key))
    # real taxonomy term creation still validates (UI disables empty submit)
    r = fresh.post("/api/v1/taxonomy/domain", json={"value": "  "}, headers=HEADERS)
    assert r.status_code == 400
    # synonyms with empty strings are cleaned, need two real terms
    r = fresh.post("/api/v1/synonyms", json={"terms": ["", " "]}, headers=HEADERS)
    assert r.status_code == 400
    r = fresh.post("/api/v1/synonyms", json={"terms": ["زبرجد", "", "docker"]},
                   headers=HEADERS)
    assert r.status_code == 200, r.text
    # empty backup destination means the default destination
    r = fresh.put("/api/v1/backups/settings", json={"destination": "  "},
                  headers=HEADERS)
    assert r.status_code == 200, r.text
    # empty library name / managed subdir fall back to defaults
    r = fresh.post("/api/v1/libraries", headers=HEADERS, json={
        "path": str(fresh.app_ref.state.data_dir), "name": " ",
        "managed_subdir": ""})
    assert r.status_code == 200, r.text


# ---------- classify / taxonomy / synonym propagation ----------
def test_classify_then_filter_browse_inbox_shelf(client):
    docs = client.get("/api/v1/inbox?limit=50").json()["documents"]
    doc = next(d for d in docs if d["filename"] == "prompt-logo.md")
    before_inbox = client.get("/api/v1/dashboard").json()["stats"]["inbox"]
    r = client.post(f"/api/v1/documents/{doc['id']}/classify", headers=HEADERS,
                    json={"type": "prompt", "domain": "design",
                          "tags": ["لوگو"], "tasks": ["logo-design"]})
    assert r.status_code == 200, r.text
    assert client.get("/api/v1/dashboard").json()["stats"]["inbox"] == before_inbox - 1
    assert doc["id"] not in [d["id"] for d in
                             client.get("/api/v1/inbox?limit=50").json()["documents"]]
    found = client.get("/api/v1/documents?type=prompt&task=logo-design").json()
    assert doc["id"] in [d["id"] for d in found["documents"]]
    browse = client.get("/api/v1/browse/task").json()["terms"]
    assert any(t["value"] == "logo-design" and t["count"] >= 1 for t in browse)
    assert doc["id"] in _search_ids(client, "لوگو",
                                    filters={"type": "prompt"})


def test_accept_suggestion_propagates(client):
    docs = client.get("/api/v1/inbox?limit=50").json()["documents"]
    doc = next(d for d in docs if d["suggestions"])
    s = doc["suggestions"][0]
    r = client.post(f"/api/v1/documents/{doc['id']}/suggestions/decision",
                    json={"dimension": s["dimension"], "value": s["value"],
                          "decision": "accepted"}, headers=HEADERS)
    assert r.status_code == 200, r.text
    key = {"intent": "intents", "task": "tasks"}.get(s["dimension"], s["dimension"])
    eff = client.get(f"/api/v1/documents/{doc['id']}").json()["effective"]
    values = eff.get(key)
    assert s["value"] in (values if isinstance(values, list) else [values])


def test_taxonomy_rename_merge_delete_propagation(client):
    doc = client.get("/api/v1/documents?limit=50").json()["documents"][0]
    client.post(f"/api/v1/documents/{doc['id']}/classify", headers=HEADERS,
                json={"domain": "devops"})
    r = client.put("/api/v1/taxonomy/domain/devops",
                   json={"new_value": "devops-renamed"}, headers=HEADERS)
    assert r.status_code == 200, r.text
    eff = client.get(f"/api/v1/documents/{doc['id']}").json()["effective"]
    assert eff["domain"] == "devops-renamed"
    found = client.get("/api/v1/documents?domain=devops-renamed").json()
    assert doc["id"] in [d["id"] for d in found["documents"]]
    # delete in use without reassignment is refused; with it, docs move
    r = client.delete("/api/v1/taxonomy/domain/devops-renamed", headers=HEADERS)
    assert r.status_code == 409
    r = client.delete("/api/v1/taxonomy/domain/devops-renamed?reassign_to=programming",
                      headers=HEADERS)
    assert r.status_code == 200, r.text
    eff = client.get(f"/api/v1/documents/{doc['id']}").json()["effective"]
    assert eff["domain"] == "programming"


def test_synonym_add_delete_changes_search(client):
    assert _search_ids(client, "زبرجد") == []
    r = client.post("/api/v1/synonyms", json={"terms": ["زبرجد", "docker"]},
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    assert _search_ids(client, "زبرجد"), "synonym expansion must find docker docs"
    assert client.delete(f"/api/v1/synonyms/{sid}", headers=HEADERS).status_code == 200
    assert _search_ids(client, "زبرجد") == []


# ---------- remove chains: trash / archive / permanent ----------
def test_trash_restore_permanent_chain_no_orphans(client):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    doc = next(d for d in docs if d["filename"] == "prompt-logo.md")
    client.post(f"/api/v1/documents/{doc['id']}/favorite", headers=HEADERS)
    client.post(f"/api/v1/documents/{doc['id']}/view", headers=HEADERS)
    before = client.get("/api/v1/dashboard").json()["stats"]["documents"]

    assert client.post(f"/api/v1/documents/{doc['id']}/trash",
                       headers=HEADERS).status_code == 200
    assert client.get("/api/v1/dashboard").json()["stats"]["documents"] == before - 1
    assert doc["id"] not in _search_ids(client, "پرامپت لوگو")
    assert doc["id"] not in [d["id"] for d in
                             client.get("/api/v1/documents?limit=50").json()["documents"]]
    assert doc["id"] not in [d["id"] for d in
                             client.get("/api/v1/today-shelf").json()["items"]]
    trash = client.get("/api/v1/trash").json()["items"]
    item = next(t for t in trash if t["document_id"] == doc["id"])

    assert client.post(f"/api/v1/trash/{item['id']}/restore",
                       headers=HEADERS).status_code == 200
    assert doc["id"] in _search_ids(client, "پرامپت لوگو")
    assert client.get("/api/v1/dashboard").json()["stats"]["documents"] == before

    client.post(f"/api/v1/documents/{doc['id']}/trash", headers=HEADERS)
    item = next(t for t in client.get("/api/v1/trash").json()["items"]
                if t["document_id"] == doc["id"])
    r = client.post(f"/api/v1/trash/{item['id']}/permanent-delete",
                    json={"confirm": True}, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert doc["id"] not in _search_ids(client, "پرامپت لوگو")
    diag = client.get("/api/v1/diagnostics").json()
    assert diag["counts"].get("orphan_fts", 0) == 0
    assert diag["counts"].get("orphan_favorites", 0) == 0
    assert diag["index_consistent"] is True


def test_archive_unarchive_chain(client):
    doc = client.get("/api/v1/documents?limit=50").json()["documents"][0]
    assert client.post(f"/api/v1/documents/{doc['id']}/archive",
                       headers=HEADERS).status_code == 200
    assert doc["id"] not in [d["id"] for d in
                             client.get("/api/v1/documents?limit=50").json()["documents"]]
    assert doc["id"] in [d["id"] for d in
                         client.get("/api/v1/archive").json()["documents"]]
    assert client.post(f"/api/v1/documents/{doc['id']}/unarchive",
                       headers=HEADERS).status_code == 200
    assert doc["id"] in [d["id"] for d in
                         client.get("/api/v1/documents?limit=50").json()["documents"]]


def test_move_rename_updates_links_and_search(client, library):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    wp = next(d for d in docs if d["filename"] == "wp-security.md")
    guide = next(d for d in docs if d["filename"] == "docker-guide.md")
    r = client.post(f"/api/v1/documents/{wp['id']}/move", headers=HEADERS, json={
        "dest_library_id": client.library["id"], "folder": "guides",
        "filename": "wordpress-hardening.md", "update_links": True})
    assert r.status_code == 200, r.text
    content = client.get(f"/api/v1/documents/{guide['id']}/content").json()["markdown"]
    assert "wordpress-hardening.md" in content
    assert wp["id"] in _search_ids(client, "وردپرس")
    moved = client.get(f"/api/v1/documents/{wp['id']}").json()
    assert moved["rel_path"] == "guides/wordpress-hardening.md"
    assert (library / "guides" / "wordpress-hardening.md").is_file()
    health = client.get("/api/v1/health-report").json()
    assert not any(b["raw_target"].endswith("wp-security.md")
                   for b in health["broken_links"])


def test_register_unregister_folder_chain(fresh, tmp_path):
    folder = tmp_path / "my-docs"
    folder.mkdir()
    (folder / "one.md").write_text("# سند یک\n\nمتن یکتا زمرد.\n", encoding="utf-8")
    (folder / "two.md").write_text("# سند دو\n\nمتن دوم.\n", encoding="utf-8")
    r = fresh.post("/api/v1/libraries", json={"path": str(folder)}, headers=HEADERS)
    assert r.status_code == 200, r.text
    lib_id = r.json()["library"]["id"]
    assert fresh.get("/api/v1/dashboard").json()["stats"]["documents"] == 2
    assert _search_ids(fresh, "زمرد")
    assert fresh.delete(f"/api/v1/libraries/{lib_id}",
                        headers=HEADERS).status_code == 200
    assert fresh.get("/api/v1/dashboard").json()["stats"]["documents"] == 0
    assert _search_ids(fresh, "زمرد") == []
    assert fresh.get("/api/v1/today-shelf").json()["total"] == 0
    assert (folder / "one.md").is_file()  # files untouched
    diag = fresh.get("/api/v1/diagnostics").json()
    assert diag["counts"].get("orphan_fts", 0) == 0
    assert diag["index_consistent"] is True


def test_favorite_and_view_feed_today_shelf(client):
    doc = client.get("/api/v1/documents?limit=50").json()["documents"][0]
    client.post(f"/api/v1/documents/{doc['id']}/favorite", headers=HEADERS)
    client.post(f"/api/v1/documents/{doc['id']}/view", headers=HEADERS)
    shelf = client.get("/api/v1/today-shelf").json()
    item = next(d for d in shelf["items"] if d["id"] == doc["id"])
    assert "favorite" in item["shelf_reasons"]
    assert "opened_today" in item["shelf_reasons"]
    # opened today ranks first
    assert shelf["items"][0]["id"] == doc["id"]


def test_today_shelf_cap_and_overflow(fresh):
    _import(fresh, [(f"note-{i}.md", f"# یادداشت {i}\n\nمتن {i} یکتا{i}.\n")
                    for i in range(20)])
    shelf = fresh.get("/api/v1/today-shelf").json()
    assert len(shelf["items"]) == 14
    assert shelf["total"] == 20
    assert shelf["overflow"] == 6


def test_backup_create_restore_preview_delete_chain(client):
    r = client.post("/api/v1/backups", json={"include_documents": True},
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    backup = r.json()
    assert backup["id"] in [b["id"] for b in
                            client.get("/api/v1/backups").json()["backups"]]
    preview = client.post(f"/api/v1/backups/{backup['id']}/restore/preview",
                          headers=HEADERS)
    assert preview.status_code == 200, preview.text
    assert preview.json()["documents"]["identical"] >= 6
    r = client.post(f"/api/v1/backups/{backup['id']}/delete",
                    json={"confirm": True}, headers=HEADERS)
    assert r.status_code == 200
    assert client.get("/api/v1/backups").json()["backups"] == []


# ---------- access logic: every state-changing route guarded ----------
def test_every_state_changing_route_requires_token(fresh):
    app = fresh.app_ref
    checked = 0
    for route in app.routes:
        methods = getattr(route, "methods", None) or set()
        path = getattr(route, "path", "")
        if not path.startswith("/api/v1"):
            continue
        for method in methods & {"POST", "PUT", "PATCH", "DELETE"}:
            # Sole exception (v1.0.3): extension announce is status-only
            # (no data read/write) from a content script that must never
            # see the session token.
            if path == "/api/v1/extension/announce":
                continue
            url = path
            for part in path.split("/"):
                if part.startswith("{"):
                    url = url.replace(part, "x")
            r = fresh.request(method, url, json={}, headers={"x-pml-token": ""})
            assert r.status_code == 403, (method, url, r.status_code, r.text[:120])
            checked += 1
    assert checked >= 40, checked


def test_host_and_origin_guards(fresh):
    r = fresh.get("/api/v1/health", headers={"host": "evil.example:8766"})
    assert r.status_code == 403
    r = fresh.post("/api/v1/imports", headers={
        **HEADERS, "origin": "http://evil.example"},
        files=[("files", ("a.md", b"# a\n", "text/markdown"))])
    assert r.status_code == 403
    r = fresh.post("/api/v1/imports", headers={
        **HEADERS, "origin": "http://127.0.0.1:8766"},
        files=[("files", ("a.md", b"# a\n", "text/markdown"))])
    assert r.status_code == 200, r.text
