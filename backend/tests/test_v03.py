"""v0.3 deep classification & intent tests."""
from conftest import HEADERS

from backend.app.classify import detect_intent_detail, suggestions_for
from backend.app.search import detect_intent


def _doc(client, filename):
    docs = client.get("/api/v1/documents?limit=100").json()["documents"]
    return next(d for d in docs if d["filename"] == filename)


def _classify(client, doc_id, **values):
    body = {"tags": [], "tools": [], "intents": [], "tasks": [], "platforms": []}
    body.update(values)
    r = client.post(f"/api/v1/documents/{doc_id}/classify", json=body, headers=HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- taxonomy ----------
def test_taxonomy_seeded_with_counts(client):
    dims = client.get("/api/v1/taxonomy").json()["dimensions"]
    # project/tags joined as taxonomy dimensions in v1.0.3 so every
    # classification field is a dropdown.
    assert set(dims) == {"domain", "type", "purpose", "intent", "task",
                         "tools", "platforms", "status", "project", "tags"}
    assert any(t["value"] == "prompt" for t in dims["type"])
    assert any(t["value"] == "learn" for t in dims["intent"])
    docker = next(t for t in dims["tools"] if t["value"] == "docker")
    assert docker["count"] >= 1 and docker["label_fa"] == "داکر"


def test_taxonomy_add_rename_propagates_to_db_not_files(client, library):
    docker = _doc(client, "docker-guide.md")
    before = (library / "guides" / "docker-guide.md").read_text(encoding="utf-8")
    r = client.post("/api/v1/taxonomy/domain",
                    json={"value": "containers", "label_fa": "کانتینرها", "label_en": "Containers"},
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    dup = client.post("/api/v1/taxonomy/domain", json={"value": "containers"}, headers=HEADERS)
    assert dup.status_code == 400
    # Rename devops -> containers is blocked (target exists): merge instead.
    blocked = client.put("/api/v1/taxonomy/domain/devops",
                         json={"new_value": "containers"}, headers=HEADERS)
    assert blocked.status_code == 400
    r = client.post("/api/v1/taxonomy/domain/merge",
                    json={"source": "devops", "target": "containers"}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["documents_updated"] >= 1
    assert _doc(client, "docker-guide.md")["effective"]["domain"] == "containers"
    # File itself untouched by taxonomy operations.
    assert (library / "guides" / "docker-guide.md").read_text(encoding="utf-8") == before
    assert docker["id"] == _doc(client, "docker-guide.md")["id"]


def test_taxonomy_rename_and_delete_in_use_guard(client):
    wp = _doc(client, "wp-security.md")
    _classify(client, wp["id"], type="checklist", domain="security")
    r = client.put("/api/v1/taxonomy/domain/security",
                   json={"new_value": "infosec", "label_en": "InfoSec"}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["documents_updated"] >= 1
    assert _doc(client, "wp-security.md")["effective"]["domain"] == "infosec"
    # Deleting an in-use term without reassignment is refused.
    r = client.delete("/api/v1/taxonomy/domain/infosec", headers=HEADERS)
    assert r.status_code == 409
    r = client.delete("/api/v1/taxonomy/domain/infosec?reassign_to=cybersecurity",
                      headers=HEADERS)
    assert r.status_code == 200
    assert _doc(client, "wp-security.md")["effective"]["domain"] == "cybersecurity"
    # Unknown dimension / term errors.
    assert client.post("/api/v1/taxonomy/nope", json={"value": "x"},
                       headers=HEADERS).status_code == 400
    assert client.delete("/api/v1/taxonomy/domain/ghost",
                         headers=HEADERS).status_code == 404


# ---------- new dimensions ----------
def test_new_dimensions_parse_filter_and_browse(client, library):
    (library / "deep.md").write_text(
        "---\ntitle: سند عمیق\ntype: guide\ndomain: devops\npurpose: implementation\n"
        "intents: [implement, learn]\ntasks: [installation, deployment]\n"
        "platforms: [windows, linux]\ntools: [docker]\ncustom_field: keep-me\n---\n"
        "# سند عمیق\n\nنصب و استقرار داکر روی ویندوز.\n", encoding="utf-8")
    client.post(f"/api/v1/libraries/{client.library['id']}/scan", headers=HEADERS)
    deep = _doc(client, "deep.md")
    eff = deep["effective"]
    assert eff["purpose"] == "implementation"
    assert eff["intents"] == ["implement", "learn"]
    assert eff["tasks"] == ["installation", "deployment"]
    assert eff["platforms"] == ["windows", "linux"]
    assert deep["classification"] == "classified"
    # Documents endpoint dimension filters.
    docs = client.get("/api/v1/documents?task=deployment").json()["documents"]
    assert [d["filename"] for d in docs] == ["deep.md"]
    docs = client.get("/api/v1/documents?purpose=implementation&platform=windows").json()["documents"]
    assert [d["filename"] for d in docs] == ["deep.md"]
    # Search filters too.
    r = client.post("/api/v1/search", json={
        "query": "داکر", "filters": {"tasks": ["installation"], "intents": ["learn"]}},
        headers=HEADERS).json()
    assert [d["filename"] for d in r["results"]] == ["deep.md"]
    # Browse counts.
    terms = client.get("/api/v1/browse/task").json()["terms"]
    inst = next(t for t in terms if t["value"] == "installation")
    assert inst["count"] == 1 and inst["label_fa"]
    assert client.get("/api/v1/browse/nope").status_code == 400


def test_new_dimensions_frontmatter_writeback(client, library):
    wp = _doc(client, "wp-security.md")
    _classify(client, wp["id"], type="checklist", domain="security",
              purpose="troubleshooting", intents=["fix"], tasks=["security-hardening"],
              platforms=["web"], tags=["wordpress"], tools=["wordpress"])
    preview = client.post(f"/api/v1/documents/{wp['id']}/frontmatter/preview",
                          headers=HEADERS).json()
    assert preview["changed"]
    for field in ("purpose: troubleshooting", "intents:", "tasks:", "platforms:"):
        assert field in preview["diff"]
    r = client.post(f"/api/v1/documents/{wp['id']}/frontmatter/apply",
                    json={"base_hash": preview["base_hash"]}, headers=HEADERS)
    assert r.status_code == 200, r.text
    text = (library / "wp-security.md").read_text(encoding="utf-8")
    assert "purpose: troubleshooting" in text and "security-hardening" in text


# ---------- suggestions ----------
def test_suggestions_reasons_confidence_accept_reject(client):
    wp = _doc(client, "wp-security.md")
    sugg = client.get(f"/api/v1/documents/{wp['id']}/suggestions").json()["suggestions"]
    assert sugg, "expected rule-based suggestions for wp-security"
    for s in sugg:
        assert 0 < s["confidence"] <= 1 and s["reason_fa"] and s["reason_en"]
    values = {(s["dimension"], s["value"]) for s in sugg}
    assert ("tools", "wordpress") in values or ("domain", "cybersecurity") in values
    # Nothing applied silently.
    assert wp["effective"].get("tools") in (None, [])
    # Reject one -> suppressed afterwards.
    target = sugg[0]
    r = client.post(f"/api/v1/documents/{wp['id']}/suggestions/decision",
                    json={"dimension": target["dimension"], "value": target["value"],
                          "decision": "rejected"}, headers=HEADERS)
    assert r.status_code == 200
    remaining = {(s["dimension"], s["value"]) for s in r.json()["suggestions"]}
    assert (target["dimension"], target["value"]) not in remaining
    # Accept another -> applied as user classification.
    rest = r.json()["suggestions"]
    if rest:
        pick = rest[0]
        r = client.post(f"/api/v1/documents/{wp['id']}/suggestions/decision",
                        json={"dimension": pick["dimension"], "value": pick["value"],
                              "decision": "accepted"}, headers=HEADERS)
        assert r.status_code == 200
        doc = r.json()["document"]
        key = {"intent": "intents", "task": "tasks"}.get(pick["dimension"], pick["dimension"])
        current = doc["effective"].get(key)
        assert pick["value"] in (current if isinstance(current, list) else [current])
    # Inbox carries suggestions.
    inbox = client.get("/api/v1/inbox").json()["documents"]
    assert all("suggestions" in d for d in inbox)


def test_suggestion_engine_direct(client):
    store = client.app_ref.state.store
    prompt = _doc(client, "prompt-logo.md")
    sugg = suggestions_for(store, prompt["id"])
    assert any(s["dimension"] == "type" and s["value"] == "prompt" for s in sugg)


# ---------- intent ----------
def test_intent_detection_v2_fa_en(client):
    store = client.app_ref.state.store
    cases = {
        "چطور داکر را نصب کنم؟": "explain",
        "پرامپت لوگو کجاست": "find_prompt",
        "compare my docker guides": "compare",
        "همه چک‌لیست‌های امنیت را نشان بده": "filter",
        "همه چیز درباره داکر": "related",
        "خطای اتصال داکر را رفع کن": "fix",
        "خلاصه سند امنیت": "summarize",
        "می‌خواهم پایتون یاد بگیرم": "learn",
        "docker": "find",
    }
    for query, expected in cases.items():
        assert detect_intent(query) == expected, query
        detail = detect_intent_detail(store, query)
        assert detail["intent"] == expected, query
    detail = detect_intent_detail(store, "همه چک‌لیست‌های امنیت را نشان بده")
    assert "checklist" in detail["entities"]["type"]


def test_intent_shaping_find_prompt_filter_compare(client):
    # find-prompt boosts prompt documents to the top.
    r = client.post("/api/v1/search", json={"query": "پرامپت لوگو"}, headers=HEADERS).json()
    assert r["intent"] == "find_prompt"
    assert r["results"][0]["filename"] == "prompt-logo.md"
    assert any(x["code"] == "intent_boost" for x in r["results"][0]["reasons"])
    # filter intent extracts and applies filters.
    wp = _doc(client, "wp-security.md")
    _classify(client, wp["id"], type="checklist", domain="security")
    r = client.post("/api/v1/search", json={"query": "همه چک‌لیست‌ها"}, headers=HEADERS).json()
    assert r["intent"] == "filter"
    assert r["applied_filters"].get("type") == "checklist"
    assert all(d["effective"].get("type") == "checklist" for d in r["results"])
    # compare returns groups.
    r = client.post("/api/v1/search", json={"query": "مقایسه راهنماهای داکر"},
                    headers=HEADERS).json()
    assert r["intent"] == "compare" and r["groups"]
    # override wins and is recorded.
    r = client.post("/api/v1/search", json={"query": "داکر", "intent": "explain"},
                    headers=HEADERS).json()
    assert r["intent"] == "explain"
    store = client.app_ref.state.store
    with store.lock:
        row = store.conn.execute(
            "SELECT intent, intent_override, entities_json FROM search_history"
            " ORDER BY id DESC LIMIT 1").fetchone()
    assert row["intent"] == "explain" and row["intent_override"] == "explain"
    assert row["entities_json"]


def test_related_intent_expands_and_reasons(client):
    docker = _doc(client, "docker-guide.md")
    wp = _doc(client, "wp-security.md")
    _classify(client, wp["id"], type="checklist", domain="security",
              tags=["docker", "شبکه"], tools=["docker"], tasks=["security-hardening"])
    related = client.get(f"/api/v1/documents/{docker['id']}/related").json()["related"]
    assert related
    top = related[0]
    assert top["relation"]["score"] > 0 and top["relation"]["reasons"]
    assert all(r["fa"] and r["en"] for r in top["relation"]["reasons"])
    # Document page carries the same explained related list.
    full = client.get(f"/api/v1/documents/{docker['id']}").json()
    assert full["related"] and "relation" in full["related"][0]
    # Related search expands beyond direct hits.
    r = client.post("/api/v1/search", json={"query": "همه چیز درباره داکر"},
                    headers=HEADERS).json()
    assert r["intent"] == "related" and r["results"]


# ---------- synonyms ----------
def test_synonyms_fa_en_search_and_crud(client):
    # Persian query finds English-titled/tagged doc via seeded synonym.
    r = client.post("/api/v1/search", json={"query": "امنیت وردپرس"}, headers=HEADERS).json()
    assert r["results"]
    assert r["synonyms_used"]
    # English query matches Persian document through synonym expansion.
    r = client.post("/api/v1/search", json={"query": "docker installation"},
                    headers=HEADERS).json()
    assert any(d["filename"] == "docker-guide.md" for d in r["results"])
    # CRUD.
    r = client.post("/api/v1/synonyms", json={"terms": ["hall", "تالار"]}, headers=HEADERS)
    assert r.status_code == 200
    sid = r.json()["id"]
    r = client.put(f"/api/v1/synonyms/{sid}", json={"terms": ["hall", "تالار", "کتابخانه"]},
                   headers=HEADERS)
    assert r.status_code == 200 and len(r.json()["terms"]) == 3
    assert client.post("/api/v1/synonyms", json={"terms": ["only"]},
                       headers=HEADERS).status_code == 400
    assert client.delete(f"/api/v1/synonyms/{sid}", headers=HEADERS).status_code == 200
    assert client.delete(f"/api/v1/synonyms/{sid}", headers=HEADERS).status_code == 404
    listed = client.get("/api/v1/synonyms").json()["synonyms"]
    assert any("داکر" in s["terms"] for s in listed)


# ---------- security / audit ----------
def test_v03_endpoints_require_token_and_audit(client):
    wp = _doc(client, "wp-security.md")
    for method, path, body in [
        ("POST", "/api/v1/taxonomy/domain", {"value": "x1"}),
        ("PUT", "/api/v1/taxonomy/domain/security", {"new_value": "x2"}),
        ("POST", "/api/v1/taxonomy/domain/merge", {"source": "a", "target": "b"}),
        ("DELETE", "/api/v1/taxonomy/domain/security", None),
        ("POST", "/api/v1/synonyms", {"terms": ["a", "b"]}),
        ("POST", f"/api/v1/documents/{wp['id']}/suggestions/decision",
         {"dimension": "type", "value": "guide", "decision": "rejected"}),
        ("POST", f"/api/v1/documents/{wp['id']}/classify", {"tags": []}),
    ]:
        r = client.request(method, path, json=body, headers={"x-pml-token": ""})
        assert r.status_code == 403, (method, path, r.status_code)
    client.post("/api/v1/taxonomy/task", json={"value": "audit-check"}, headers=HEADERS)
    _classify(client, wp["id"], type="checklist")
    actions = [e["action"] for e in client.get("/api/v1/audit-log").json()["entries"]]
    assert "taxonomy_add" in actions and "classify" in actions
    health = client.get("/api/v1/health").json()
    assert health["version"] == "1.0.7"
