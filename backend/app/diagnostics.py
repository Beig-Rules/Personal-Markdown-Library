"""Local-only diagnostics & error reporting (v1.0).

Structured errors go to the DB error_log and app-data/logs/errors.log.
Diagnostics export is a zip with secrets and local paths scrubbed.
No telemetry ever leaves the machine.
"""
from __future__ import annotations

import json
import os
import platform
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from .config import APP_VERSION
from .store import Store, now_iso

_SECRET_RE = re.compile(
    r"(?i)(token|password|passwd|secret|api[_-]?key|authorization|bearer)"
    r"(\s*[:=]\s*|\s+)[^\s\"',}]+")
_LONG_TOKEN_RE = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")


def scrub(text: str, store: Store | None = None, data_dir: Path | None = None) -> str:
    out = str(text)
    replacements: list[tuple[str, str]] = []
    if data_dir:
        replacements.append((str(data_dir), "<app-data>"))
    if store is not None:
        replacements.append((str(store.db_path.parent), "<app-data>"))
        try:
            for lib in store.list_libraries():
                replacements.append((lib["root_path"], "<library-root>"))
        except Exception:
            pass
    replacements.append((str(Path.home()), "<home>"))
    for raw, label in sorted(replacements, key=lambda x: -len(x[0])):
        if raw:
            out = out.replace(raw, label).replace(raw.replace("\\", "/"), label)
    out = _SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}<redacted>", out)
    out = _LONG_TOKEN_RE.sub("<redacted>", out)
    return out


def _scrub_obj(obj, store, data_dir):
    if isinstance(obj, str):
        return scrub(obj, store, data_dir)
    if isinstance(obj, dict):
        return {k: _scrub_obj(v, store, data_dir) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub_obj(v, store, data_dir) for v in obj]
    return obj


def record_error(store: Store, data_dir: Path, source: str, message: str,
                 detail: dict | None = None) -> None:
    detail = detail or {}
    clean_message = scrub(message, store, data_dir)
    clean_detail = _scrub_obj(detail, store, data_dir)
    entry = {"created_at": now_iso(), "source": source,
             "message": clean_message, "detail": clean_detail}
    try:
        with store.lock:
            store.conn.execute(
                "INSERT INTO error_log(source,message,detail_json,created_at) VALUES(?,?,?,?)",
                (source, clean_message, json.dumps(clean_detail, ensure_ascii=False), now_iso()))
            store.conn.commit()
    except Exception:
        pass
    try:
        log_dir = Path(data_dir) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with open(log_dir / "errors.log", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def log_tail(data_dir: Path, lines: int = 50) -> list[str]:
    path = Path(data_dir) / "logs" / "errors.log"
    if not path.is_file():
        return []
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:]
    except OSError:
        return []


def collect(store: Store, data_dir: Path, watcher_status: dict | None = None) -> dict:
    with store.lock:
        q = lambda sql, *a: store.conn.execute(sql, a).fetchone()["c"]
        integrity = store.conn.execute("PRAGMA integrity_check").fetchone()[0]
        schema_version = store.conn.execute("PRAGMA user_version").fetchone()[0]
        counts = {
            "documents_active": q("SELECT COUNT(*) c FROM documents WHERE status='active'"),
            "documents_missing": q("SELECT COUNT(*) c FROM documents WHERE status='missing'"),
            "documents_archived": q("SELECT COUNT(*) c FROM documents WHERE status='archived'"),
            "sections": q("SELECT COUNT(*) c FROM sections"),
            "fts_rows": q("SELECT COUNT(*) c FROM docs_fts"),
            "trigram_rows": q("SELECT COUNT(*) c FROM trigram_fts"),
            "links": q("SELECT COUNT(*) c FROM links"),
            "broken_links": q("SELECT COUNT(*) c FROM links WHERE broken=1"),
            "orphan_sections": q(
                "SELECT COUNT(*) c FROM sections s LEFT JOIN documents d"
                " ON d.id=s.document_id WHERE d.id IS NULL"),
            "orphan_fts": q(
                "SELECT COUNT(*) c FROM docs_fts WHERE document_id NOT IN"
                " (SELECT id FROM documents)"),
            "orphan_favorites": q(
                "SELECT COUNT(*) c FROM favorites WHERE document_id NOT IN"
                " (SELECT id FROM documents)"),
            "orphan_links": q(
                "SELECT COUNT(*) c FROM links l LEFT JOIN documents d"
                " ON d.id=l.document_id WHERE d.id IS NULL"),
            "audit_entries": q("SELECT COUNT(*) c FROM audit_log"),
            "errors": q("SELECT COUNT(*) c FROM error_log"),
        }
        recent_errors = [dict(r) for r in store.conn.execute(
            "SELECT source,message,detail_json,created_at FROM error_log"
            " ORDER BY id DESC LIMIT 20").fetchall()]
        settings = {r["key"]: json.loads(r["value"]) for r in
                    store.conn.execute("SELECT key,value FROM settings")}
    for e in recent_errors:
        e["detail"] = json.loads(e.pop("detail_json"))
    libraries = []
    for lib in store.list_libraries():
        libraries.append({"name": lib["name"], "root_path": lib["root_path"],
                          "root_exists": Path(lib["root_path"]).is_dir(),
                          "document_count": lib["document_count"],
                          "last_scan_at": lib["last_scan_at"]})
    index_ok = (counts["orphan_sections"] == 0 and counts["orphan_links"] == 0
                and counts.get("orphan_fts", 0) == 0
                and counts.get("orphan_favorites", 0) == 0
                and counts["fts_rows"] >= counts["documents_active"])
    report = {
        "app": "Personal Markdown Library",
        "version": APP_VERSION,
        "generated_at": now_iso(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "frozen": bool(getattr(sys, "frozen", False)),
        "db_integrity": integrity,
        "schema_version": schema_version,
        "index_consistent": index_ok,
        "counts": counts,
        "libraries": libraries,
        "watcher": watcher_status or {},
        "settings": _scrub_obj(settings, store, data_dir),
        "recent_errors": recent_errors,
        "log_tail": [scrub(line, store, data_dir) for line in log_tail(data_dir)],
        "telemetry": "none — diagnostics never leave this machine",
    }
    return report


def export_zip(store: Store, data_dir: Path, watcher_status: dict | None = None) -> Path:
    report = _scrub_obj(collect(store, data_dir, watcher_status), store, data_dir)
    out_dir = Path(data_dir) / "diagnostics"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"diagnostics-{stamp}.zip"
    n = 1
    while path.exists():
        path = out_dir / f"diagnostics-{stamp}-{n}.zip"
        n += 1
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("diagnostics.json",
                   json.dumps(report, ensure_ascii=False, indent=1))
        z.writestr("errors.log", "\n".join(
            scrub(line, store, data_dir) for line in log_tail(data_dir, 500)))
        z.writestr("README.txt",
                   "Personal Markdown Library diagnostics export.\n"
                   "Secrets and local paths were scrubbed before export.\n"
                   "Nothing was sent anywhere; this file was created locally.\n")
    return path
