"""Hybrid explainable search: FTS5 + trigram + weighted field scoring."""
from __future__ import annotations

import re

import json

from .classify import detect_intent_detail, related_documents, synonym_expansions
from .normalize import base_normalize, expand_tokens, query_tokens
from .store import Store, now_iso

REASONS = {
    "filename_exact": ("نام فایل دقیق", "exact filename"),
    "title_exact": ("عنوان دقیق", "exact title"),
    "title": ("عنوان", "title"),
    "filename": ("نام فایل", "filename"),
    "alias": ("نام مستعار", "alias"),
    "tag": ("تگ یا ابزار", "tag/tool"),
    "heading": ("هدینگ", "heading"),
    "body": ("متن سند", "body text"),
    "path": ("مسیر", "path"),
    "phrase": ("عبارت دقیق", "exact phrase"),
    "partial": ("بخشی از کلمه", "partial word"),
    "synonym": ("مترادف", "synonym"),
    "intent_boost": ("هم‌خوان با قصد جستجو", "matches search intent"),
    "related": ("مرتبط با نتیجه‌ی برتر", "related to top result"),
    "classification": ("طبقه‌بندی سند", "document classification"),
}

def detect_intent(query: str) -> str:
    from .classify import _INTENT_RULES
    q = base_normalize(query)
    for intent, pattern in _INTENT_RULES:
        if re.search(pattern, q):
            return intent
    return "find"


def _fts_query(tokens: list[str]) -> str:
    parts = []
    for tok in tokens:
        safe = tok.replace('"', '""')
        parts.append(f'"{safe}"*')
    return " OR ".join(parts)


def search(store: Store, query: str, filters: dict | None = None,
           limit: int = 30, offset: int = 0, intent_override: str | None = None,
           record_history: bool = True) -> dict:
    filters = dict(filters or {})
    detail = detect_intent_detail(store, query)
    intent = intent_override or detail["intent"]
    if intent == "filter":
        for k, v in detail["applied_filters"].items():
            filters.setdefault(k, v)
    tokens = query_tokens(query)
    synonyms = synonym_expansions(store, tokens)
    synonym_tokens = sorted({t for extra in synonyms.values() for t in extra})
    expanded = expand_tokens(query) + [t for t in synonym_tokens
                                       if t not in expand_tokens(query)]
    phrase = base_normalize(query)
    candidates: dict[str, float] = {}

    with store.lock:
        if tokens:
            try:
                # JOIN active: archived/trashed/missing rows keep FTS
                # entries and must not consume candidate slots.
                rows = store.conn.execute(
                    "SELECT docs_fts.document_id AS document_id,"
                    " bm25(docs_fts, 0, 8.0, 6.0, 5.0, 4.0, 3.0, 1.0) AS score"
                    " FROM docs_fts JOIN documents d ON d.id = docs_fts.document_id"
                    " WHERE d.status='active' AND docs_fts MATCH ? ORDER BY score LIMIT 500",
                    (_fts_query(expanded or tokens),)).fetchall()
                for r in rows:
                    candidates[r["document_id"]] = max(0.0, -float(r["score"]))
            except Exception:
                pass
            # Trigram partial matches on title/filename.
            for tok in tokens:
                if len(tok) >= 3:
                    try:
                        rows = store.conn.execute(
                            "SELECT trigram_fts.document_id AS document_id FROM trigram_fts"
                            " JOIN documents d ON d.id = trigram_fts.document_id"
                            " WHERE d.status='active' AND trigram_fts MATCH ? LIMIT 200",
                            (f'"{tok}"',)).fetchall()
                        for r in rows:
                            candidates.setdefault(r["document_id"], 0.5)
                    except Exception:
                        pass
        if not tokens:
            rows = store.conn.execute(
                "SELECT id FROM documents WHERE status='active' ORDER BY mtime DESC LIMIT 500").fetchall()
            candidates = {r["id"]: 0.0 for r in rows}

        results = []
        cand_ids = list(candidates.keys())[:400]
        if cand_ids:
            marks = ",".join("?" * len(cand_ids))
            rows = store.conn.execute(
                f"SELECT * FROM documents WHERE id IN ({marks}) AND status='active'", cand_ids).fetchall()
            sections_by_doc: dict[str, list] = {}
            for r in store.conn.execute(
                    f"SELECT document_id,heading_path,text_norm FROM sections"
                    f" WHERE document_id IN ({marks}) ORDER BY idx", cand_ids).fetchall():
                sections_by_doc.setdefault(r["document_id"], []).append(r)
        else:
            rows, sections_by_doc = [], {}
        for doc in store.doc_dicts(rows):
            if not _passes_filters(doc, filters):
                continue
            score, reasons, snippet = _score(store, doc, tokens, phrase,
                                             candidates[doc["id"]],
                                             sections_by_doc.get(doc["id"], []),
                                             synonym_tokens=synonym_tokens, intent=intent)
            if tokens and score <= 0:
                continue
            doc["score"] = round(score, 2)
            doc["reasons"] = [{"code": c, "fa": REASONS[c][0], "en": REASONS[c][1]} for c in reasons]
            doc["snippet"] = snippet
            results.append(doc)
    results.sort(key=lambda d: (-d["score"], -d["mtime"]))
    if intent == "related" and results:
        seen = {d["id"] for d in results}
        extra = []
        for top in results[:3]:
            for rel in related_documents(store, top["id"], limit=6):
                if rel["id"] in seen or not _passes_filters(rel, filters):
                    continue
                seen.add(rel["id"])
                rel["score"] = round(rel["relation"]["score"] / 4, 2)
                rel["reasons"] = [{"code": "related", "fa": REASONS["related"][0],
                                   "en": REASONS["related"][1]}] + [
                    {"code": r["code"], "fa": r["fa"], "en": r["en"]}
                    for r in rel["relation"]["reasons"][:2]]
                rel["snippet"] = ""
                extra.append(rel)
        results.extend(sorted(extra, key=lambda d: -d["score"]))
    total = len(results)
    page = results[offset:offset + limit]
    groups = None
    if intent == "compare":
        groups = {}
        for d in page:
            key = d["effective"].get("type") or d["effective"].get("domain") or "other"
            groups.setdefault(key, []).append(d["id"])
        groups = [{"key": k, "document_ids": v, "count": len(v)}
                  for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
    if record_history and query.strip():
        with store.lock:
            store.conn.execute(
                "INSERT INTO search_history(query,intent,intent_override,entities_json,created_at)"
                " VALUES(?,?,?,?,?)",
                (query.strip()[:500], intent, intent_override,
                 json.dumps(detail["entities"], ensure_ascii=False), now_iso()))
            store.conn.execute(
                "DELETE FROM search_history WHERE id NOT IN"
                " (SELECT id FROM search_history ORDER BY id DESC LIMIT 1000)")
            store.conn.commit()
    return {"query": query, "intent": intent, "intent_detail": detail,
            "synonyms_used": synonyms, "applied_filters": filters,
            "groups": groups, "total": total, "results": page}


def _passes_filters(doc: dict, f: dict) -> bool:
    eff = doc["effective"]
    if f.get("library_id") and doc["library_id"] != f["library_id"]:
        return False
    if f.get("language") and doc["language"] != f["language"]:
        return False
    for key in ("type", "domain", "status", "purpose"):
        if f.get(key) and base_normalize(str(eff.get(key, ""))) != base_normalize(str(f[key])):
            return False
    for key in ("tags", "tools", "tasks", "intents", "platforms"):
        wanted = f.get(key) or []
        if isinstance(wanted, str):
            wanted = [wanted]
        have = {base_normalize(str(v)) for v in eff.get(key, [])}
        if wanted and not all(base_normalize(str(w)) in have for w in wanted):
            return False
    return True


def _score(store: Store, doc: dict, tokens: list[str], phrase: str,
           bm25_score: float, sections=None, synonym_tokens: list[str] | None = None,
           intent: str = "find") -> tuple[float, list[str], str]:
    if not tokens:
        return 1.0, [], ""
    score = min(bm25_score, 30.0)
    reasons: list[str] = []
    title_n = base_normalize(doc["title"])
    file_n = base_normalize(doc["filename"])
    path_n = base_normalize(doc["rel_path"])
    aliases = [base_normalize(a) for a in doc["effective"].get("aliases", [])]
    tags = [base_normalize(t) for t in doc["effective"].get("tags", []) + doc["effective"].get("tools", [])]

    if phrase and phrase == file_n.rsplit(".", 1)[0]:
        score += 100; reasons.append("filename_exact")
    if phrase and phrase == title_n:
        score += 90; reasons.append("title_exact")
    if phrase and len(phrase) > 2 and phrase in title_n and "title_exact" not in reasons:
        score += 45; reasons.append("phrase")
    for tok in tokens:
        if tok in title_n:
            score += 22
            if "title" not in reasons: reasons.append("title")
        elif len(tok) >= 3 and any(tok in w or w in tok for w in title_n.split()):
            score += 8
            if "partial" not in reasons: reasons.append("partial")
        if tok in file_n:
            score += 18
            if "filename" not in reasons: reasons.append("filename")
        if any(tok == a or tok in a for a in aliases):
            score += 16
            if "alias" not in reasons: reasons.append("alias")
        if tok in tags:
            score += 15
            if "tag" not in reasons: reasons.append("tag")
        if tok in path_n:
            score += 5
            if "path" not in reasons: reasons.append("path")

    snippet = ""
    if sections is None:
        with store.lock:
            sections = store.conn.execute(
                "SELECT heading,heading_path,text_norm FROM sections WHERE document_id=? ORDER BY idx",
                (doc["id"],)).fetchall()
    for s in sections:
        heading_n = base_normalize(s["heading_path"])
        if any(tok in heading_n for tok in tokens):
            score += 14
            if "heading" not in reasons: reasons.append("heading")
            snippet = snippet or s["heading_path"]
            break
    for s in sections:
        text = s["text_norm"]
        hit = next((tok for tok in tokens if tok in text), None)
        if hit:
            if "body" not in reasons:
                reasons.append("body")
                score += 6
            if not snippet or snippet == s["heading_path"]:
                pos = text.find(hit)
                start = max(0, pos - 70)
                snippet = ("…" if start else "") + text[start:pos + 110].strip() + "…"
            break
    eff = doc["effective"]
    class_values = [base_normalize(str(eff.get(k, ""))) for k in ("type", "domain", "purpose")]
    for key in ("tasks", "intents", "platforms"):
        class_values += [base_normalize(v) for v in eff.get(key, [])]
    if any(tok in class_values for tok in tokens):
        score += 13
        if "classification" not in reasons:
            reasons.append("classification")
    if synonym_tokens and score > 0:
        hay = title_n + " " + " ".join(tags) + " " + " ".join(class_values)
        if any(tok in hay or any(tok in sec["text_norm"] for sec in sections)
               for tok in synonym_tokens) \
                and not any(tok in hay for tok in tokens):
            score += 9
            reasons.append("synonym")
    doc_type = base_normalize(str(eff.get("type", "")))
    boost_types = {
        "find_prompt": {"prompt"}, "explain": {"guide", "tutorial", "reference"},
        "learn": {"tutorial", "guide"}, "implement": {"guide", "playbook", "tutorial"},
        "fix": {"guide", "checklist", "reference"}, "summarize": {"reference", "research"},
        "create": {"template", "prompt", "playbook"},
    }.get(intent, set())
    if doc_type in boost_types and score > 0:
        score += 26 if intent == "find_prompt" else 12
        reasons.append("intent_boost")
    return score, reasons, snippet


def suggestions(store: Store, prefix: str, limit: int = 10) -> list[str]:
    p = base_normalize(prefix)
    out: list[str] = []
    with store.lock:
        hist = store.conn.execute(
            "SELECT DISTINCT query FROM search_history ORDER BY id DESC LIMIT 50").fetchall()
        titles = store.conn.execute(
            "SELECT title FROM documents WHERE status='active' ORDER BY mtime DESC LIMIT 300").fetchall()
        tags = store.conn.execute(
            "SELECT DISTINCT value FROM doc_meta WHERE key IN ('tags','tools') LIMIT 300").fetchall()
    for source in ([r["query"] for r in hist] + [r["title"] for r in titles] + [r["value"] for r in tags]):
        if source and (not p or p in base_normalize(source)) and source not in out:
            out.append(source)
        if len(out) >= limit:
            break
    return out
