import hashlib
import os
from pathlib import Path

from conftest import HEADERS

from backend.app.normalize import (
    base_normalize,
    expand_tokens,
    index_text,
    query_tokens,
)
from backend.app.parser import parse_document
from backend.app.search import detect_intent


# ---------- normalization ----------
def test_normalize_arabic_letters_and_digits():
    assert base_normalize("كتاب يادگيري ۱۲۳") == "کتاب یادگیری 123"
    assert base_normalize("أإآ ة") == "ااا ه"


def test_normalize_diacritics_and_tatweel():
    assert base_normalize("کِتــاب") == "کتاب"


def test_zwnj_both_forms_indexed():
    toks = expand_tokens("کتاب‌خانه")
    assert "کتابخانه" in toks and "کتاب" in toks and "خانه" in toks
    assert "کتابخانه" in index_text("کتاب‌خانه‌ی بزرگ")


def test_code_word_splitting():
    toks = expand_tokens("getUserById snake_case_name")
    assert "user" in toks and "snake" in toks and "case" in toks


def test_query_tokens_digits():
    assert query_tokens("نسخه ۲") == ["نسخه", "2"]


def test_intent_detection_fa_en():
    assert detect_intent("چطور داکر را نصب کنم؟") == "explain"
    assert detect_intent("compare my guides") == "compare"
    assert detect_intent("پرامپت لوگو کجاست") in ("find_prompt", "find")
    assert detect_intent("docker") == "find"


# ---------- parser ----------
def test_parser_frontmatter_sections_links():
    p = parse_document("---\ntitle: T\ntags: [a, b]\n---\n# H1\n\ntext\n\n## H2\n\n[x](other.md) [[Wiki]]\n", "f.md")
    assert p.title == "T" and p.frontmatter["tags"] == ["a", "b"]
    assert [s.heading_path for s in p.sections] == ["H1", "H1 > H2"]
    assert "other.md" in p.links and "Wiki.md" in p.links


def test_parser_broken_frontmatter_keeps_document():
    p = parse_document("---\ntitle: [unclosed\n---\n# سالم\n\nمتن\n", "f.md")
    assert p.title == "سالم" and "frontmatter_yaml_error" in p.warnings


# ---------- scan / registry ----------
def test_scan_indexes_and_excludes(client, library):
    assert client.scan_result["seen"] == 6  # .git and node_modules excluded
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    assert len(docs) == 6
    docker = next(d for d in docs if d["filename"] == "docker-guide.md")
    assert docker["frontmatter_id"] == "doc-docker"
    assert docker["effective"]["type"] == "guide"
    assert docker["classification"] == "classified"
    broken = next(d for d in docs if d["filename"] == "broken.md")
    assert "frontmatter_yaml_error" in broken["warnings"]


def test_scan_does_not_modify_files(client, library):
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in library.rglob("*.md")}
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in library.rglob("*.md")}
    assert before == after


def test_inbox_and_classify_db_only(client, library):
    inbox = client.get("/api/v1/inbox").json()["documents"]
    assert any(d["filename"] == "wp-security.md" for d in inbox)
    doc = next(d for d in inbox if d["filename"] == "wp-security.md")
    before = (library / "wp-security.md").read_bytes()
    r = client.post(f"/api/v1/inbox/{doc['id']}/classify",
                    json={"type": "checklist", "domain": "wordpress",
                          "tags": ["امنیت"], "tools": ["wordpress"]}, headers=HEADERS)
    assert r.status_code == 200
    assert r.json()["classification"] == "classified"
    assert r.json()["effective"]["_sources"]["type"] == "user"
    assert (library / "wp-security.md").read_bytes() == before  # no write-back


def test_duplicates_and_broken_links_report(client):
    report = client.get("/api/v1/health-report").json()
    assert len(report["duplicates"]) == 1
    assert len(report["duplicates"][0]["documents"]) == 2
    assert any(b["raw_target"] == "missing-file.md" for b in report["broken_links"])
    assert report["db_integrity"] == "ok"


def test_move_detection_by_frontmatter_id(client, library):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    docker = next(d for d in docs if d["filename"] == "docker-guide.md")
    os.rename(library / "guides" / "docker-guide.md", library / "guides" / "docker-renamed.md")
    # Simulate watcher seeing delete first, then scan finds the new path.
    store = client.app_ref.state.store
    store.reconcile_paths(client.library["id"], [str(library / "guides" / "docker-guide.md")])
    result = client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS).json()
    docs2 = client.get("/api/v1/documents?limit=50").json()["documents"]
    moved = next(d for d in docs2 if d["filename"] == "docker-renamed.md")
    assert moved["id"] == docker["id"]  # identity preserved
    assert result["moved"] >= 1


def test_missing_then_rebuild_equivalence(client, library):
    store = client.app_ref.state.store
    before = sorted((d["id"], d["rel_path"], d["content_hash"])
                    for d in client.get("/api/v1/documents?limit=50").json()["documents"])
    client.post("/api/v1/indexing/rebuild", headers=HEADERS)
    after = sorted((d["id"], d["rel_path"], d["content_hash"])
                   for d in client.get("/api/v1/documents?limit=50").json()["documents"])
    assert before == after
    # delete a file -> missing, not gone
    os.remove(library / "prompt-logo.md")
    store.reconcile_paths(client.library["id"], [str(library / "prompt-logo.md")])
    report = client.get("/api/v1/health-report").json()
    assert any(d["filename"] == "prompt-logo.md" for d in report["missing"])


def test_watcher_reconcile_new_file(client, library):
    store = client.app_ref.state.store
    new = library / "fresh.md"
    new.write_text("# سند تازه\n\nمحتوای تازه برای واچر.\n", encoding="utf-8")
    store.reconcile_paths(client.library["id"], [str(new)])
    r = client.post("/api/v1/search", json={"query": "تازه"}, headers=HEADERS).json()
    assert any(d["filename"] == "fresh.md" for d in r["results"])


# ---------- search golden corpus ----------
def _search(client, q, **kw):
    return client.post("/api/v1/search", json={"query": q, **kw}, headers=HEADERS).json()


def test_search_persian_title_and_reason(client):
    r = _search(client, "راهنمای داکر")
    assert r["results"] and r["results"][0]["filename"] == "docker-guide.md"
    assert r["results"][0]["reasons"]


def test_search_arabic_script_query_matches_persian(client):
    r = _search(client, "امنيت وردپرس")  # Arabic yeh/kaf forms
    assert any(d["filename"] == "wp-security.md" for d in r["results"])


def test_search_english_body_and_partial(client):
    r = _search(client, "networking bridge")
    assert r["results"][0]["filename"] == "docker-guide.md"
    r2 = _search(client, "dock")  # partial word via trigram/prefix
    assert any(d["filename"] == "docker-guide.md" for d in r2["results"])


def test_search_zwnj_joined_and_split(client):
    assert _search(client, "شبکهبندی")["results"]
    assert _search(client, "شبکه بندی")["results"]


def test_search_filters_and_suggestions(client):
    r = _search(client, "داکر", filters={"type": "guide"})
    assert r["results"] and all(d["effective"].get("type") == "guide" for d in r["results"])
    r2 = _search(client, "داکر", filters={"type": "prompt"})
    assert r2["total"] == 0
    s = client.get("/api/v1/search/suggestions", params={"q": "داکر"}).json()
    assert s["suggestions"]


def test_search_intent_and_override(client):
    assert _search(client, "چطور داکر نصب کنم")["intent"] == "explain"
    assert _search(client, "داکر", intent="compare")["intent"] == "compare"


# ---------- security ----------
def test_bad_host_and_origin_and_token(client):
    assert client.get("/api/v1/health", headers={"host": "evil.example"}).status_code == 403
    assert client.get("/api/v1/health", headers={"host": "127.0.0.1.evil.example"}).status_code == 403
    assert client.post("/api/v1/search", json={"query": "x"},
                       headers={**HEADERS, "origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/v1/search", json={"query": "x"}, headers={"x-pml-token": ""}).status_code == 403
    assert client.post("/api/v1/search", json={"query": "x"},
                       headers={"x-pml-token": "wrong"}).status_code == 403
    r = client.get("/api/v1/health")
    assert "default-src 'self'" in r.headers["content-security-policy"]


def test_malicious_markdown_sanitized(client):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    evil = next(d for d in docs if d["filename"] == "evil.md")
    html = client.get(f"/api/v1/documents/{evil['id']}/content").json()["html"]
    assert "<script>" not in html
    assert "evil.example" not in html
    assert "javascript:" not in html
    assert "remote image blocked" in html


def test_asset_traversal_blocked(client, library):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    doc = docs[0]
    r = client.get(f"/api/v1/documents/{doc['id']}/asset",
                   params={"path": "../../etc/passwd.png"})
    assert r.status_code == 404


def test_symlink_escape_skipped(client, library, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("# بیرون\n\nنباید ایندکس شود.\n", encoding="utf-8")
    try:
        os.symlink(outside, library / "escape.md")
    except OSError:
        return
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    assert not any(d["filename"] == "escape.md" for d in docs)


def test_open_external_allowlist(client):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    doc = docs[0]
    ok = client.post(f"/api/v1/documents/{doc['id']}/open-external",
                     json={"action": "open"}, headers=HEADERS)
    assert ok.json()["status"] == "would_open"
    bad = client.post(f"/api/v1/documents/{doc['id']}/open-external",
                      json={"action": "delete"}, headers=HEADERS)
    assert bad.status_code == 400


# ---------- imports ----------
def test_upload_import_duplicate_and_reject(client, library):
    files = [("files", ("new-note.md", "# یادداشت جدید\n\nمتن.\n".encode(), "text/markdown"))]
    r = client.post("/api/v1/imports", data={"library_id": client.library["id"]},
                    files=files, headers=HEADERS)
    assert r.json()["results"][0]["status"] == "imported"
    assert (library / "_library-inbox" / "new-note.md").exists()
    # same content again -> duplicate, no overwrite
    r2 = client.post("/api/v1/imports", data={"library_id": client.library["id"]},
                     files=[("files", ("other-name.md", "# یادداشت جدید\n\nمتن.\n".encode(), "text/markdown"))],
                     headers=HEADERS)
    assert r2.json()["results"][0]["status"] == "duplicate"
    # bad extension
    r3 = client.post("/api/v1/imports", data={"library_id": client.library["id"]},
                     files=[("files", ("evil.exe", b"MZ", "application/octet-stream"))],
                     headers=HEADERS)
    assert r3.json()["results"][0]["status"] == "rejected_extension"
    # path traversal filename is flattened
    r4 = client.post("/api/v1/imports", data={"library_id": client.library["id"]},
                     files=[("files", ("../../escape.md", "# فرار\n".encode(), "text/markdown"))],
                     headers=HEADERS)
    assert r4.json()["results"][0]["status"] in ("imported", "imported_renamed")
    assert not (Path(library).parent / "escape.md").exists()


def test_favorites_recents_settings(client):
    docs = client.get("/api/v1/documents?limit=50").json()["documents"]
    doc = docs[0]
    assert client.post(f"/api/v1/documents/{doc['id']}/favorite", headers=HEADERS).json()["favorite"] is True
    client.post(f"/api/v1/documents/{doc['id']}/view", headers=HEADERS)
    dash = client.get("/api/v1/dashboard").json()
    assert dash["stats"]["favorites"] == 1
    assert dash["recently_viewed"][0]["id"] == doc["id"]
    client.put("/api/v1/settings", json={"values": {"language": "en", "theme": "light"}}, headers=HEADERS)
    s = client.get("/api/v1/settings").json()
    assert s["language"] == "en" and s["theme"] == "light"


def test_pick_folder_headless_clean_error(client):
    r = client.post("/api/v1/libraries/pick-folder", headers=HEADERS)
    assert r.status_code == 501


def test_frontend_served_without_token_in_html(client):
    # v1.0.6: token rides the URL fragment, never served HTML.
    r = client.get("/")
    if r.status_code == 200:
        assert "__PML_TOKEN__" not in r.text
    else:
        assert r.status_code == 503  # frontend not built in this environment
