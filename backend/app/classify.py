"""Deep classification (v0.3): taxonomies, synonyms, rule-based
suggestions, richer intent detection and the related-document graph.

Everything here is local and rule-based — no external AI, no ML model.
Suggestions are never applied silently; the user accepts/rejects them
in the inbox and feedback suppresses repeated rejections.
"""
from __future__ import annotations

import json
import re

from .normalize import base_normalize
from .store import Store, now_iso

# dimension -> doc_meta key
DIMENSION_KEYS = {
    "domain": "domain", "type": "type", "purpose": "purpose",
    "intent": "intents", "task": "tasks", "tools": "tools",
    "platforms": "platforms", "status": "status",
    # v1.0.3: project/tags are taxonomy dimensions too, so every
    # classification field is a dropdown fed by taxonomy terms.
    "project": "project", "tags": "tags",
}
# doc_meta key -> taxonomy dimension (reverse of DIMENSION_KEYS)
KEY_DIMENSIONS = {key: dim for dim, key in DIMENSION_KEYS.items()}
LIST_KEYS = {"tags", "tools", "aliases", "intents", "tasks", "platforms"}
SINGLE_KEYS = ("type", "domain", "status", "project", "purpose")
CLASSIFY_LIST_KEYS = ("tags", "tools", "intents", "tasks", "platforms")

# Seeded from the master spec §9 (value, fa label, en label).
TAXONOMY_SEED: dict[str, list[tuple[str, str, str]]] = {
    "domain": [
        ("programming", "برنامه‌نویسی", "Programming"),
        ("software-architecture", "معماری نرم‌افزار", "Software Architecture"),
        ("networking", "شبکه", "Networking"),
        ("cybersecurity", "امنیت سایبری", "Cybersecurity"),
        ("ai-engineering", "مهندسی هوش مصنوعی", "AI Engineering"),
        ("design", "طراحی", "Design"), ("seo", "سئو", "SEO"),
        ("business", "کسب‌وکار", "Business"), ("marketing", "بازاریابی", "Marketing"),
        ("research", "پژوهش", "Research"), ("devops", "دواپس", "DevOps"),
        ("wordpress", "وردپرس", "WordPress"), ("security", "امنیت", "Security"),
        ("software", "نرم‌افزار", "Software"), ("other", "دیگر", "Other"),
    ],
    "type": [
        ("guide", "راهنما", "Guide"), ("tutorial", "آموزش", "Tutorial"),
        ("reference", "مرجع", "Reference"), ("standard", "استاندارد", "Standard"),
        ("prompt", "پرامپت", "Prompt"), ("agent-skill", "مهارت ایجنت", "Agent Skill"),
        ("playbook", "پلی‌بوک", "Playbook"), ("research", "پژوهش", "Research"),
        ("project-specification", "مشخصات پروژه", "Project Specification"),
        ("template", "قالب", "Template"), ("adr", "تصمیم معماری", "ADR"),
        ("personal-note", "یادداشت شخصی", "Personal Note"),
        ("checklist", "چک‌لیست", "Checklist"),
    ],
    "purpose": [
        ("learning", "یادگیری", "Learning"), ("implementation", "پیاده‌سازی", "Implementation"),
        ("troubleshooting", "عیب‌یابی", "Troubleshooting"), ("research", "پژوهش", "Research"),
        ("comparison", "مقایسه", "Comparison"), ("documentation", "مستندسازی", "Documentation"),
        ("reference", "مرجع", "Reference"),
    ],
    "intent": [
        ("find", "پیدا کردن", "Find"), ("explain", "توضیح", "Explain"),
        ("create", "ساختن", "Create"), ("improve", "بهبود", "Improve"),
        ("fix", "رفع اشکال", "Fix"), ("compare", "مقایسه", "Compare"),
        ("analyze", "تحلیل", "Analyze"), ("summarize", "خلاصه‌سازی", "Summarize"),
        ("learn", "یادگیری", "Learn"), ("implement", "پیاده‌سازی", "Implement"),
    ],
    "task": [
        ("installation", "نصب و راه‌اندازی", "Installation"),
        ("api-development", "توسعه API", "API Development"),
        ("security-hardening", "سخت‌سازی امنیت", "Security Hardening"),
        ("deployment", "استقرار", "Deployment"), ("debugging", "اشکال‌زدایی", "Debugging"),
        ("content-writing", "تولید محتوا", "Content Writing"),
        ("logo-design", "طراحی لوگو", "Logo Design"),
        ("backup", "پشتیبان‌گیری", "Backup"), ("migration", "مهاجرت", "Migration"),
        ("performance", "بهینه‌سازی کارایی", "Performance"),
    ],
    "tools": [
        ("docker", "داکر", "Docker"), ("wordpress", "وردپرس", "WordPress"),
        ("fastapi", "FastAPI", "FastAPI"), ("python", "پایتون", "Python"),
        ("react", "React", "React"), ("git", "گیت", "Git"),
        ("kubernetes", "کوبرنتیز", "Kubernetes"), ("nginx", "Nginx", "Nginx"),
        ("postgresql", "PostgreSQL", "PostgreSQL"), ("redis", "Redis", "Redis"),
        ("claude", "Claude", "Claude"), ("codex", "Codex", "Codex"),
    ],
    "platforms": [
        ("windows", "ویندوز", "Windows"), ("linux", "لینوکس", "Linux"),
        ("macos", "مک", "macOS"), ("web", "وب", "Web"), ("android", "اندروید", "Android"),
    ],
    "status": [
        ("draft", "پیش‌نویس", "Draft"), ("verified", "تأییدشده", "Verified"),
        ("outdated", "قدیمی", "Outdated"), ("archived", "بایگانی", "Archived"),
    ],
}

SYNONYM_SEED: list[list[str]] = [
    ["docker", "داکر"], ["wordpress", "وردپرس"], ["security", "امنیت"],
    ["prompt", "پرامپت"], ["guide", "راهنما"], ["checklist", "چک لیست", "چک‌لیست"],
    ["install", "نصب", "installation"], ["network", "شبکه", "networking"],
    ["backup", "پشتیبان گیری", "پشتیبان‌گیری"], ["logo", "لوگو"],
    ["kubernetes", "کوبرنتیز"], ["python", "پایتون"], ["database", "پایگاه داده", "دیتابیس"],
    ["server", "سرور"], ["deployment", "استقرار", "deploy"],
    ["troubleshooting", "عیب یابی", "عیب‌یابی"], ["template", "قالب"],
    ["tutorial", "آموزش"], ["api", "رابط برنامه نویسی"],
]


def seed_taxonomy_and_synonyms(store: Store) -> None:
    with store.lock:
        count = store.conn.execute("SELECT COUNT(*) c FROM taxonomy_terms").fetchone()["c"]
        if count == 0:
            for dim, terms in TAXONOMY_SEED.items():
                for value, fa, en in terms:
                    store.conn.execute(
                        "INSERT OR IGNORE INTO taxonomy_terms(dimension,value,label_fa,label_en,seeded,created_at)"
                        " VALUES(?,?,?,?,1,?)", (dim, value, fa, en, now_iso()))
        scount = store.conn.execute("SELECT COUNT(*) c FROM synonyms").fetchone()["c"]
        if scount == 0:
            for terms in SYNONYM_SEED:
                store.conn.execute("INSERT INTO synonyms(terms_json,created_at) VALUES(?,?)",
                                   (json.dumps(terms, ensure_ascii=False), now_iso()))
        store.conn.commit()


def audit(store: Store, action: str, document_id: str | None, detail: dict) -> None:
    if action.startswith("taxonomy_") or action == "classify":
        _invalidate_taxonomy_cache()
    with store.lock:
        store.conn.execute(
            "INSERT INTO audit_log(action,document_id,detail_json,result,created_at) VALUES(?,?,?,'ok',?)",
            (action, document_id, json.dumps(detail, ensure_ascii=False), now_iso()))
        store.conn.commit()


# ---------- taxonomy ----------
_taxonomy_cache: dict = {"at": 0.0, "store_id": None, "value": None}


def _invalidate_taxonomy_cache() -> None:
    _taxonomy_cache["value"] = None


def taxonomy_with_counts(store: Store) -> dict:
    # Called on every search (intent detection); the usage GROUP BY is
    # ~12ms at 2k docs. Cache briefly; mutations invalidate below.
    import time as _time
    if (_taxonomy_cache["value"] is not None
            and _taxonomy_cache["store_id"] == id(store)
            and _time.monotonic() - _taxonomy_cache["at"] < 5):
        return _taxonomy_cache["value"]
    result = _taxonomy_with_counts_uncached(store)
    _taxonomy_cache.update(at=_time.monotonic(), store_id=id(store), value=result)
    return result


def _taxonomy_with_counts_uncached(store: Store) -> dict:
    out: dict[str, list[dict]] = {dim: [] for dim in DIMENSION_KEYS}
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM taxonomy_terms ORDER BY dimension, seeded DESC, value").fetchall()
        usage = {}
        for r in store.conn.execute(
                "SELECT key, value, COUNT(DISTINCT document_id) c FROM doc_meta"
                " GROUP BY key, value").fetchall():
            usage[(r["key"], base_normalize(r["value"]))] = r["c"]
    for r in rows:
        if r["dimension"] not in DIMENSION_KEYS:
            continue  # tolerate a restored/foreign taxonomy row
        key = DIMENSION_KEYS[r["dimension"]]
        out[r["dimension"]].append({
            "value": r["value"], "label_fa": r["label_fa"], "label_en": r["label_en"],
            "seeded": bool(r["seeded"]),
            "count": usage.get((key, base_normalize(r["value"])), 0)})
    # Project/tags have no seed terms: surface values already in use on
    # documents so their dropdowns are populated from real data. Saving
    # a classification turns such a value into a proper taxonomy term.
    with store.lock:
        for dim in ("project", "tags"):
            known = {base_normalize(t["value"]) for t in out[dim]}
            for r in store.conn.execute(
                    "SELECT value, COUNT(DISTINCT document_id) c FROM doc_meta"
                    " WHERE key=? GROUP BY value ORDER BY c DESC, value",
                    (DIMENSION_KEYS[dim],)).fetchall():
                if base_normalize(r["value"]) not in known:
                    out[dim].append({"value": r["value"], "label_fa": r["value"],
                                     "label_en": r["value"], "seeded": False,
                                     "count": r["c"]})
    return out


def _valid_dimension(dim: str) -> str:
    if dim not in DIMENSION_KEYS:
        raise ValueError(f"unknown taxonomy dimension: {dim}")
    return DIMENSION_KEYS[dim]


def add_term(store: Store, dim: str, value: str, label_fa: str = "", label_en: str = "") -> dict:
    _valid_dimension(dim)
    value = value.strip()
    if not value or len(value) > 80:
        raise ValueError("term value must be 1-80 characters")
    with store.lock:
        exists = store.conn.execute(
            "SELECT 1 FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
            (dim, value)).fetchone()
        if exists:
            raise ValueError("term already exists")
        store.conn.execute(
            "INSERT INTO taxonomy_terms(dimension,value,label_fa,label_en,seeded,created_at)"
            " VALUES(?,?,?,?,0,?)", (dim, value, label_fa or value, label_en or value, now_iso()))
        store.conn.commit()
    audit(store, "taxonomy_add", None, {"dimension": dim, "value": value})
    return {"dimension": dim, "value": value}


def _rename_meta(store: Store, key: str, old: str, new: str) -> int:
    """Rename a classification value in DB only (files untouched)."""
    with store.lock:
        rows = store.conn.execute(
            "SELECT document_id, source FROM doc_meta WHERE key=? AND lower(value)=lower(?)",
            (key, old)).fetchall()
        changed = 0
        for r in rows:
            clash = store.conn.execute(
                "SELECT 1 FROM doc_meta WHERE document_id=? AND key=? AND value=? AND source=?",
                (r["document_id"], key, new, r["source"])).fetchone()
            if clash:
                store.conn.execute(
                    "DELETE FROM doc_meta WHERE document_id=? AND key=? AND lower(value)=lower(?) AND source=?",
                    (r["document_id"], key, old, r["source"]))
            else:
                store.conn.execute(
                    "UPDATE doc_meta SET value=? WHERE document_id=? AND key=?"
                    " AND lower(value)=lower(?) AND source=?",
                    (new, r["document_id"], key, old, r["source"]))
            changed += 1
        store.conn.commit()
        return changed


def rename_term(store: Store, dim: str, value: str, new_value: str,
                label_fa: str | None = None, label_en: str | None = None) -> dict:
    key = _valid_dimension(dim)
    new_value = new_value.strip()
    if not new_value or len(new_value) > 80:
        raise ValueError("term value must be 1-80 characters")
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
            (dim, value)).fetchone()
        if not row:
            raise KeyError(value)
        clash = store.conn.execute(
            "SELECT 1 FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?) AND value!=?",
            (dim, new_value, row["value"])).fetchone()
        if clash:
            raise ValueError("target term already exists; use merge")
        store.conn.execute(
            "UPDATE taxonomy_terms SET value=?, label_fa=?, label_en=? WHERE dimension=? AND value=?",
            (new_value, label_fa if label_fa is not None else row["label_fa"],
             label_en if label_en is not None else row["label_en"], dim, row["value"]))
        store.conn.commit()
    changed = _rename_meta(store, key, row["value"], new_value)
    audit(store, "taxonomy_rename", None,
          {"dimension": dim, "from": row["value"], "to": new_value, "documents": changed})
    return {"dimension": dim, "from": row["value"], "to": new_value, "documents_updated": changed}


def merge_term(store: Store, dim: str, source: str, target: str) -> dict:
    key = _valid_dimension(dim)
    with store.lock:
        src = store.conn.execute(
            "SELECT * FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
            (dim, source)).fetchone()
        dst = store.conn.execute(
            "SELECT * FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
            (dim, target)).fetchone()
        if not src or not dst:
            raise KeyError(source if not src else target)
        if src["value"] == dst["value"]:
            raise ValueError("cannot merge a term into itself")
    changed = _rename_meta(store, key, src["value"], dst["value"])
    with store.lock:
        store.conn.execute("DELETE FROM taxonomy_terms WHERE dimension=? AND value=?",
                           (dim, src["value"]))
        store.conn.commit()
    audit(store, "taxonomy_merge", None,
          {"dimension": dim, "from": src["value"], "to": dst["value"], "documents": changed})
    return {"dimension": dim, "from": src["value"], "to": dst["value"], "documents_updated": changed}


def delete_term(store: Store, dim: str, value: str, reassign_to: str | None = None) -> dict:
    key = _valid_dimension(dim)
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
            (dim, value)).fetchone()
        if not row:
            raise KeyError(value)
        used = store.conn.execute(
            "SELECT COUNT(DISTINCT document_id) c FROM doc_meta WHERE key=? AND lower(value)=lower(?)",
            (key, row["value"])).fetchone()["c"]
    if used and not reassign_to:
        raise PermissionError(
            f"term is used by {used} document(s); choose a reassignment target")
    changed = 0
    if used and reassign_to:
        with store.lock:
            dst = store.conn.execute(
                "SELECT * FROM taxonomy_terms WHERE dimension=? AND lower(value)=lower(?)",
                (dim, reassign_to)).fetchone()
        if not dst:
            raise KeyError(reassign_to)
        changed = _rename_meta(store, key, row["value"], dst["value"])
    with store.lock:
        store.conn.execute("DELETE FROM taxonomy_terms WHERE dimension=? AND value=?",
                           (dim, row["value"]))
        store.conn.commit()
    audit(store, "taxonomy_delete", None,
          {"dimension": dim, "value": row["value"], "reassigned_to": reassign_to,
           "documents": changed})
    return {"dimension": dim, "value": row["value"], "documents_updated": changed}


# ---------- synonyms ----------
def list_synonyms(store: Store) -> list[dict]:
    with store.lock:
        rows = store.conn.execute("SELECT * FROM synonyms ORDER BY id").fetchall()
    return [{"id": r["id"], "terms": json.loads(r["terms_json"])} for r in rows]


def _clean_terms(terms: list[str]) -> list[str]:
    cleaned = []
    for t in terms or []:
        t = str(t).strip()
        if t and len(t) <= 60 and t not in cleaned:
            cleaned.append(t)
    if len(cleaned) < 2:
        raise ValueError("a synonym set needs at least two terms")
    return cleaned


def add_synonym(store: Store, terms: list[str]) -> dict:
    cleaned = _clean_terms(terms)
    with store.lock:
        cur = store.conn.execute("INSERT INTO synonyms(terms_json,created_at) VALUES(?,?)",
                                 (json.dumps(cleaned, ensure_ascii=False), now_iso()))
        store.conn.commit()
        sid = cur.lastrowid
    audit(store, "synonym_add", None, {"terms": cleaned})
    return {"id": sid, "terms": cleaned}


def update_synonym(store: Store, sid: int, terms: list[str]) -> dict:
    cleaned = _clean_terms(terms)
    with store.lock:
        cur = store.conn.execute("UPDATE synonyms SET terms_json=? WHERE id=?",
                                 (json.dumps(cleaned, ensure_ascii=False), sid))
        store.conn.commit()
        if cur.rowcount == 0:
            raise KeyError(sid)
    audit(store, "synonym_update", None, {"id": sid, "terms": cleaned})
    return {"id": sid, "terms": cleaned}


def delete_synonym(store: Store, sid: int) -> dict:
    with store.lock:
        cur = store.conn.execute("DELETE FROM synonyms WHERE id=?", (sid,))
        store.conn.commit()
        if cur.rowcount == 0:
            raise KeyError(sid)
    audit(store, "synonym_delete", None, {"id": sid})
    return {"id": sid, "deleted": True}


def synonym_expansions(store: Store, tokens: list[str]) -> dict[str, list[str]]:
    """Map each query token to its synonym tokens (normalized)."""
    token_set = set(tokens)
    out: dict[str, list[str]] = {}
    for entry in list_synonyms(store):
        norm_terms = []
        for term in entry["terms"]:
            norm_terms.extend(base_normalize(term).split())
        hits = token_set & set(norm_terms)
        for hit in hits:
            extra = [t for t in norm_terms if t != hit and t not in token_set]
            if extra:
                out.setdefault(hit, []).extend(t for t in extra if t not in out.get(hit, []))
    return out


# ---------- classification apply ----------
def _clean_term(value) -> str:
    """One dropdown-selected term. Empty = unclassified, never an
    error; only a genuinely invalid new term (>80 chars) is rejected
    with the friendly-mapped message."""
    value = str(value or "").strip()
    if len(value) > 80:
        raise ValueError("term value must be 1-80 characters")
    return value


def apply_classification(store: Store, doc_id: str, values: dict,
                         replace: bool = True) -> dict:
    """Store user classification (DB-first). replace=True mirrors the
    inbox form (whole classification replaced); False merges lists.

    Values come from dropdowns (v1.0.3); a brand-new term chosen via
    «+ افزودن گزینه‌ی تازه…» is created in the taxonomy on save, so it
    appears in every dropdown afterwards."""
    # Suggestions the user is about to save (via the dropdown form or an
    # accept click) become recorded "accepted" decisions, so they can
    # never reappear — even if the classification is later edited or
    # the index rebuilt (v1.0.4 bug: accepted suggestions came back).
    try:
        pending = suggestions_for(store, doc_id)
    except KeyError:
        pending = []
    singles = {key: _clean_term(values.get(key)) for key in SINGLE_KEYS}
    lists: dict[str, list[str]] = {}
    for key in CLASSIFY_LIST_KEYS:
        seen, cleaned = set(), []
        for raw in (values.get(key) or [])[:50]:
            value = _clean_term(raw)
            if value and base_normalize(value) not in seen:
                seen.add(base_normalize(value))
                cleaned.append(value)
        lists[key] = cleaned
    with store.lock:
        if replace:
            store.conn.execute(
                "DELETE FROM doc_meta WHERE document_id=? AND source='user'", (doc_id,))
        for key, value in singles.items():
            if value:
                if not replace:
                    store.conn.execute(
                        "DELETE FROM doc_meta WHERE document_id=? AND key=? AND source='user'",
                        (doc_id, key))
                store._meta(doc_id, key, value, "user")
        for key, cleaned in lists.items():
            for value in cleaned:
                store._meta(doc_id, key, value, "user")
        # Create taxonomy terms for any selected value not yet known.
        for key, value in singles.items():
            if value and key in KEY_DIMENSIONS:
                store.conn.execute(
                    "INSERT OR IGNORE INTO taxonomy_terms"
                    "(dimension,value,label_fa,label_en,seeded,created_at)"
                    " VALUES(?,?,?,?,0,?)",
                    (KEY_DIMENSIONS[key], value, value, value, now_iso()))
        for key, cleaned in lists.items():
            if key in KEY_DIMENSIONS:
                for value in cleaned:
                    store.conn.execute(
                        "INSERT OR IGNORE INTO taxonomy_terms"
                        "(dimension,value,label_fa,label_en,seeded,created_at)"
                        " VALUES(?,?,?,?,0,?)",
                        (KEY_DIMENSIONS[key], value, value, value, now_iso()))
        store.conn.execute(
            "UPDATE documents SET classification='classified' WHERE id=?", (doc_id,))
        saved = {key: ({base_normalize(value)} if value else set())
                 for key, value in singles.items()}
        saved.update({key: {base_normalize(v) for v in cleaned}
                      for key, cleaned in lists.items()})
        for s in pending:
            if base_normalize(s["value"]) in saved.get(DIMENSION_KEYS[s["dimension"]], set()):
                store.conn.execute(
                    "INSERT INTO suggestion_feedback(document_id,dimension,value,decision,created_at)"
                    " VALUES(?,?,?,?,?) ON CONFLICT(document_id,dimension,value)"
                    " DO UPDATE SET decision='accepted', created_at=excluded.created_at",
                    (doc_id, s["dimension"], s["value"], "accepted", now_iso()))
        store.conn.commit()
    audit(store, "classify", doc_id, {"values": {k: v for k, v in values.items() if v}})
    return store.get_document(doc_id)


# ---------- suggestion engine (rule-based) ----------
_TOOL_PATTERNS = [
    ("docker", r"docker|داکر|کانتینر|container"), ("wordpress", r"wordpress|وردپرس"),
    ("fastapi", r"fastapi"), ("python", r"python|پایتون|\.py\b"),
    ("react", r"react|ری اکت"), ("git", r"\bgit\b|گیت هاب|github"),
    ("kubernetes", r"kubernetes|کوبرنتیز|\bk8s\b"), ("nginx", r"nginx"),
    ("postgresql", r"postgres"), ("redis", r"redis"),
    ("claude", r"claude"), ("codex", r"codex"),
]
_TYPE_PATTERNS = [
    ("prompt", r"prompt|پرامپت"), ("checklist", r"checklist|چک لیست|چک‌لیست"),
    ("playbook", r"playbook|پلی بوک"), ("template", r"template|قالب"),
    ("tutorial", r"tutorial|آموزش گام|step by step"),
    ("adr", r"\badr\b|architecture decision|تصمیم معماری"),
    ("agent-skill", r"agent skill|مهارت ایجنت|skill\.md"),
    ("project-specification", r"specification|مشخصات پروژه|\bprd\b|\bspec\b"),
    ("standard", r"standard|استاندارد"), ("reference", r"reference|مرجع|cheat sheet"),
    ("guide", r"guide|راهنما|how to|چطور"),
]
_DOMAIN_PATTERNS = [
    ("cybersecurity", r"security|امنیت|سخت سازی|vulnerab|حمله"),
    ("seo", r"\bseo\b|سئو|rank math"), ("devops", r"docker|kubernetes|ci/cd|deployment|استقرار"),
    ("wordpress", r"wordpress|وردپرس|woocommerce"),
    ("ai-engineering", r"prompt|پرامپت|llm|هوش مصنوعی|embedding"),
    ("networking", r"network|شبکه|tcp|dns|proxy"),
    ("design", r"logo|لوگو|design|طراحی|ui/ux"),
    ("marketing", r"marketing|بازاریابی|کمپین"),
    ("business", r"business|کسب و کار|درآمد"),
    ("software-architecture", r"architecture|معماری|microservice"),
    ("programming", r"python|javascript|typescript|برنامه نویسی|\bapi\b"),
]
_TASK_PATTERNS = [
    ("installation", r"install|نصب|راه اندازی|setup"),
    ("security-hardening", r"hardening|سخت سازی|امن سازی|security checklist"),
    ("deployment", r"deploy|استقرار|انتشار|release"),
    ("debugging", r"debug|اشکال زدایی|عیب یابی|troubleshoot|خطای"),
    ("api-development", r"\bapi\b|endpoint|fastapi"),
    ("logo-design", r"logo|لوگو"), ("backup", r"backup|پشتیبان"),
    ("migration", r"migration|مهاجرت"), ("performance", r"performance|بهینه سازی|سرعت"),
    ("content-writing", r"مقاله|تولید محتوا|article|content"),
]
_PLATFORM_PATTERNS = [
    ("windows", r"windows|ویندوز"), ("linux", r"linux|لینوکس|ubuntu"),
    ("macos", r"macos|مک او اس"), ("android", r"android|اندروید"),
    ("web", r"\bweb\b|وب سایت|website"),
]
_PURPOSE_PATTERNS = [
    ("troubleshooting", r"troubleshoot|عیب یابی|رفع خطا|fix"),
    ("comparison", r"compare|مقایسه|versus"),
    ("implementation", r"implement|پیاده سازی|ساخت|build"),
    ("learning", r"learn|یادگیری|آموزش|tutorial"),
    ("reference", r"reference|مرجع|cheat sheet"),
]
_INTENT_SUGGEST_PATTERNS = [
    ("fix", r"fix|رفع|عیب یابی|troubleshoot"), ("create", r"create|ساخت|تولید|generate"),
    ("compare", r"compare|مقایسه"), ("summarize", r"summary|خلاصه"),
    ("learn", r"learn|یادگیری|آموزش"), ("implement", r"implement|پیاده سازی"),
    ("explain", r"explain|توضیح|چطور|how"),
]


def _suggest_from_patterns(hay_title: str, hay_all: str, patterns, dimension: str,
                           single: bool, out: list[dict]) -> None:
    for value, pattern in patterns:
        in_title = bool(re.search(pattern, hay_title))
        in_body = bool(re.search(pattern, hay_all))
        if not (in_title or in_body):
            continue
        confidence = 0.92 if in_title else 0.68
        where_fa = "عنوان یا مسیر سند" if in_title else "متن یا هدینگ‌های سند"
        where_en = "title/path" if in_title else "body/headings"
        out.append({
            "dimension": dimension, "value": value, "confidence": confidence,
            "reason_fa": f"الگوی «{value}» در {where_fa} دیده شد",
            "reason_en": f"Pattern '{value}' found in {where_en}",
        })
        if single:
            return


def suggestions_for(store: Store, doc_id: str) -> list[dict]:
    doc = store.get_document(doc_id)
    if not doc:
        raise KeyError(doc_id)
    with store.lock:
        sections = store.conn.execute(
            "SELECT heading_path, substr(text_norm,1,4000) AS text_norm FROM sections WHERE document_id=? ORDER BY idx LIMIT 40",
            (doc_id,)).fetchall()
        # Both accepted and rejected decisions are permanent for this
        # document: a decided suggestion must never be shown again,
        # whatever happens to the classification afterwards (v1.0.4).
        decided = {(r["dimension"], base_normalize(r["value"])) for r in store.conn.execute(
            "SELECT dimension, value FROM suggestion_feedback"
            " WHERE document_id=?", (doc_id,)).fetchall()}
    eff = doc["effective"]
    title_hay = base_normalize(
        doc["title"] + " " + doc["rel_path"] + " " + doc["filename"] + " "
        + " ".join(eff.get("tags", [])))
    body_hay = base_normalize(" ".join(
        s["heading_path"] + " " + s["text_norm"][:4000] for s in sections))
    hay_all = title_hay + " " + body_hay

    raw: list[dict] = []
    _suggest_from_patterns(title_hay, hay_all, _TYPE_PATTERNS, "type", True, raw)
    _suggest_from_patterns(title_hay, hay_all, _DOMAIN_PATTERNS, "domain", True, raw)
    _suggest_from_patterns(title_hay, hay_all, _PURPOSE_PATTERNS, "purpose", True, raw)
    _suggest_from_patterns(title_hay, hay_all, _TOOL_PATTERNS, "tools", False, raw)
    _suggest_from_patterns(title_hay, hay_all, _TASK_PATTERNS, "task", False, raw)
    _suggest_from_patterns(title_hay, hay_all, _PLATFORM_PATTERNS, "platforms", False, raw)
    _suggest_from_patterns(title_hay, hay_all, _INTENT_SUGGEST_PATTERNS, "intent", False, raw)
    # Code-fence languages are strong tool evidence.
    fence_langs = set(re.findall(r"```(\w+)", body_hay))
    for lang, tool in (("python", "python"), ("py", "python"), ("bash", "linux"),
                       ("powershell", "windows"), ("yaml", "kubernetes")):
        if lang in fence_langs:
            dim = "platforms" if tool in ("linux", "windows") else "tools"
            raw.append({"dimension": dim, "value": tool, "confidence": 0.8,
                        "reason_fa": f"بلوک کد {lang} در سند هست",
                        "reason_en": f"Code fence '{lang}' present"})

    out, seen = [], set()
    for s in sorted(raw, key=lambda x: -x["confidence"]):
        dim, value = s["dimension"], s["value"]
        if (dim, base_normalize(value)) in seen:
            continue
        seen.add((dim, base_normalize(value)))
        if (dim, base_normalize(value)) in decided:
            continue
        key = DIMENSION_KEYS[dim]
        current = eff.get(key)
        # A stored system suggestion is not yet accepted classification,
        # so it must still surface here with its reason.
        if eff.get("_sources", {}).get(key) == "suggestion":
            current = None
        have = {base_normalize(v) for v in current} if isinstance(current, list) \
            else ({base_normalize(current)} if current else set())
        if base_normalize(value) in have:
            continue
        out.append(s)
    return out[:14]


def suggestion_decision(store: Store, doc_id: str, dimension: str, value: str,
                        decision: str) -> dict:
    if dimension not in DIMENSION_KEYS:
        raise ValueError(f"unknown dimension: {dimension}")
    if decision not in ("accepted", "rejected"):
        raise ValueError("decision must be accepted or rejected")
    value = str(value).strip()[:80]
    if not value:
        raise ValueError("value must not be empty")
    if not store.get_document(doc_id):
        raise KeyError(doc_id)
    with store.lock:
        store.conn.execute(
            "INSERT INTO suggestion_feedback(document_id,dimension,value,decision,created_at)"
            " VALUES(?,?,?,?,?) ON CONFLICT(document_id,dimension,value)"
            " DO UPDATE SET decision=excluded.decision, created_at=excluded.created_at",
            (doc_id, dimension, value, decision, now_iso()))
        store.conn.commit()
    if decision == "accepted":
        key = DIMENSION_KEYS[dimension]
        values = {key: [value]} if key in LIST_KEYS else {key: value}
        doc = apply_classification(store, doc_id, values, replace=False)
    else:
        doc = store.get_document(doc_id)
    audit(store, f"suggestion_{decision}", doc_id,
          {"dimension": dimension, "value": value})
    return {"document": doc, "suggestions": suggestions_for(store, doc_id)}


def suggestion_decision_all(store: Store, doc_id: str, decision: str) -> dict:
    """«پذیرفتن همه» / reject-all: decide every currently shown
    suggestion at once, with the same permanent feedback recording."""
    if decision not in ("accepted", "rejected"):
        raise ValueError("decision must be accepted or rejected")
    current = suggestions_for(store, doc_id)  # KeyError if doc missing
    for s in current:
        suggestion_decision(store, doc_id, s["dimension"], s["value"], decision)
    audit(store, f"suggestion_{decision}_all", doc_id, {"count": len(current)})
    return {"document": store.get_document(doc_id),
            "suggestions": suggestions_for(store, doc_id),
            "decided": len(current)}


# ---------- intent detection v2 ----------
_INTENT_RULES = [
    ("compare", r"مقایسه|compare|versus|\bvs\b|تفاوت"),
    ("find_prompt", r"پرامپت|prompt"),
    ("fix", r"رفع خطا|عیب یابی|troubleshoot|\bfix\b|خطای|مشکل"),
    ("summarize", r"خلاصه|summar"),
    ("create", r"بساز|ساختن|تولید کن|create|generate|write me"),
    ("related", r"مرتبط|related|همه چیز درباره|everything about|درباره"),
    ("filter", r"همه|فهرست|لیست|show all|list all|all of|نمایش همه"),
    ("explain", r"چطور|چگونه|چرا|how do|how to|why|explain|توضیح"),
    ("learn", r"یاد بگیر|یادگیری|آموزش بده|learn|teach"),
    ("implement", r"پیاده سازی|implement|اجرا کن|build"),
    ("find", r"کجاست|پیدا|find|where"),
]
INTENTS = [name for name, _ in _INTENT_RULES]


def detect_intent_detail(store: Store, query: str) -> dict:
    q = base_normalize(query)
    intent = "find"
    for name, pattern in _INTENT_RULES:
        if re.search(pattern, q):
            intent = name
            break
    entities: dict[str, list[str]] = {"type": [], "tools": [], "task": [], "domain": []}
    taxonomy = taxonomy_with_counts(store)
    for dim in entities:
        for term in taxonomy[dim]:
            names = {base_normalize(term["value"]), base_normalize(term["label_fa"]),
                     base_normalize(term["label_en"])}
            if any(n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", q) for n in names):
                entities[dim].append(term["value"])
    for value, pattern in _TOOL_PATTERNS:
        if re.search(pattern, q) and value not in entities["tools"]:
            entities["tools"].append(value)
    applied: dict = {}
    if intent == "filter":
        if entities["type"]:
            applied["type"] = entities["type"][0]
        if entities["tools"]:
            applied["tools"] = entities["tools"]
        if entities["task"]:
            applied["tasks"] = entities["task"]
    return {"intent": intent, "entities": entities, "applied_filters": applied}


# ---------- related graph ----------
_RELATION_WEIGHTS = {"link": 50, "tags": 12, "tasks": 10, "tools": 8,
                     "domain": 6, "type": 4, "intents": 5, "platforms": 3}
_RELATION_REASONS = {
    "link_out": ("پیوند مستقیم از این سند", "linked from this document"),
    "link_in": ("به این سند پیوند داده", "links to this document"),
    "tags": ("تگ مشترک", "shared tag"), "tasks": ("کار مشترک", "shared task"),
    "tools": ("ابزار مشترک", "shared tool"), "domain": ("حوزه‌ی یکسان", "same domain"),
    "type": ("نوع یکسان", "same type"), "intents": ("قصد مشترک", "shared intent"),
    "platforms": ("پلتفرم مشترک", "shared platform"),
}


def related_documents(store: Store, doc_id: str, limit: int = 10) -> list[dict]:
    doc = store.get_document(doc_id)
    if not doc:
        raise KeyError(doc_id)
    eff = doc["effective"]
    scores: dict[str, float] = {}
    reasons: dict[str, list[dict]] = {}

    def add(other_id: str, code: str, detail: str, weight: float) -> None:
        if other_id == doc_id:
            return
        scores[other_id] = scores.get(other_id, 0) + weight
        entry = {"code": code, "detail": detail,
                 "fa": f"{_RELATION_REASONS[code][0]}: {detail}",
                 "en": f"{_RELATION_REASONS[code][1]}: {detail}"}
        if entry not in reasons.setdefault(other_id, []):
            reasons[other_id].append(entry)

    with store.lock:
        for r in store.conn.execute(
                "SELECT resolved_document_id FROM links WHERE document_id=?"
                " AND resolved_document_id IS NOT NULL", (doc_id,)).fetchall():
            add(r["resolved_document_id"], "link_out", doc["title"], _RELATION_WEIGHTS["link"])
        for r in store.conn.execute(
                "SELECT document_id FROM links WHERE resolved_document_id=?", (doc_id,)).fetchall():
            add(r["document_id"], "link_in", doc["title"], _RELATION_WEIGHTS["link"])
        for key in ("tags", "tasks", "tools", "intents", "platforms"):
            values = eff.get(key, []) or []
            if not values:
                continue
            marks = ",".join("?" * len(values))
            for r in store.conn.execute(
                    f"SELECT DISTINCT document_id, value FROM doc_meta"
                    f" WHERE key=? AND value IN ({marks}) AND document_id!=?",
                    (key, *values, doc_id)).fetchall():
                add(r["document_id"], key, r["value"], _RELATION_WEIGHTS[key])
        for key in ("domain", "type"):
            value = eff.get(key)
            if value:
                for r in store.conn.execute(
                        "SELECT DISTINCT document_id FROM doc_meta"
                        " WHERE key=? AND lower(value)=lower(?) AND document_id!=?",
                        (key, value, doc_id)).fetchall():
                    add(r["document_id"], key, value, _RELATION_WEIGHTS[key])
        if not scores:
            return []
        top = sorted(scores.items(), key=lambda kv: -kv[1])[:limit * 2]
        marks = ",".join("?" * len(top))
        rows = store.conn.execute(
            f"SELECT * FROM documents WHERE id IN ({marks}) AND status='active'",
            [doc_id_ for doc_id_, _ in top]).fetchall()
    docs = {d["id"]: d for d in store.doc_dicts(rows)}
    out = []
    for other_id, score in top:
        if other_id not in docs:
            continue
        d = docs[other_id]
        d["relation"] = {"score": round(score, 1), "reasons": reasons[other_id]}
        out.append(d)
        if len(out) >= limit:
            break
    return out


def browse_counts(store: Store, dimension: str) -> list[dict]:
    if dimension == "tags":
        key = "tags"
    elif dimension in DIMENSION_KEYS:
        key = DIMENSION_KEYS[dimension]
    else:
        raise ValueError(f"unknown browse dimension: {dimension}")
    with store.lock:
        rows = store.conn.execute(
            "SELECT m.value, COUNT(DISTINCT m.document_id) c FROM doc_meta m"
            " JOIN documents d ON d.id=m.document_id"
            " WHERE m.key=? AND d.status='active' GROUP BY m.value ORDER BY c DESC, m.value",
            (key,)).fetchall()
    labels = {}
    if dimension in DIMENSION_KEYS:
        labels = {t["value"]: t for t in taxonomy_with_counts(store)[dimension]}
    return [{"value": r["value"], "count": r["c"],
             "label_fa": labels.get(r["value"], {}).get("label_fa", r["value"]),
             "label_en": labels.get(r["value"], {}).get("label_en", r["value"])}
            for r in rows]
