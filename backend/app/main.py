"""FastAPI application: local security layer + /api/v1 endpoints +
serving the built React frontend from the same origin."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from . import backup as backup_mod
from . import classify as cls
from . import diagnostics as diag
from . import extension as ext_mod
from . import operations as ops
from . import system_extras
from .config import APP_VERSION, app_data_dir, frontend_dist, resource_path
from .operations import OpError
from .parser import parse_document
from .render import render_markdown
from .search import search as run_search
from .search import suggestions as run_suggestions
from .store import EXTENSIONS, MAX_INDEX_BYTES, Store, is_within, now_iso
from .watcher import LibraryWatcher

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".avif"}


class LibraryIn(BaseModel):
    path: str
    name: str | None = None
    exclusions: list[str] | None = None
    managed_subdir: str = "_library-inbox"


class SearchIn(BaseModel):
    query: str = ""
    filters: dict = {}
    limit: int = 30
    offset: int = 0
    intent: str | None = None


class ClassifyIn(BaseModel):
    type: str | None = None
    domain: str | None = None
    status: str | None = None
    project: str | None = None
    purpose: str | None = None
    tags: list[str] = []
    tools: list[str] = []
    intents: list[str] = []
    tasks: list[str] = []
    platforms: list[str] = []


class TermIn(BaseModel):
    value: str
    label_fa: str = ""
    label_en: str = ""


class RenameTermIn(BaseModel):
    new_value: str
    label_fa: str | None = None
    label_en: str | None = None


class MergeTermIn(BaseModel):
    source: str
    target: str


class SynonymIn(BaseModel):
    terms: list[str]


class SuggestionDecisionIn(BaseModel):
    dimension: str
    value: str
    decision: str


class SuggestionDecisionAllIn(BaseModel):
    decision: str


class OpenIn(BaseModel):
    action: str = "open"  # open | reveal


class SettingsIn(BaseModel):
    values: dict


class CreateDocIn(BaseModel):
    library_id: str | None = None
    folder: str = ""
    filename: str
    template: str = "frontmatter"
    title: str | None = None
    content: str | None = None


class SaveDocIn(BaseModel):
    content: str
    base_hash: str
    force: bool = False
    save_as_copy: bool = False


class PreviewIn(BaseModel):
    content: str


class BaseHashIn(BaseModel):
    base_hash: str


class MoveIn(BaseModel):
    dest_library_id: str
    folder: str = ""
    filename: str
    update_links: bool = False


class ConfirmIn(BaseModel):
    confirm: bool = False


class BackupCreateIn(BaseModel):
    include_documents: bool = False
    destination: str | None = None


class BackupSettingsIn(BaseModel):
    destination: str | None = None
    schedule_enabled: bool | None = None
    interval_hours: float | None = None
    retention: int | None = None
    include_documents: bool | None = None


class RestoreIn(BaseModel):
    restore_app_state: bool = False
    restore_documents: bool = False
    conflict_policy: str = "skip"


class FirstRunIn(BaseModel):
    language: str | None = None
    theme: str | None = None
    backup_schedule_enabled: bool | None = None
    backup_interval_hours: float | None = None
    backup_retention: int | None = None
    backup_include_documents: bool | None = None


class AutostartIn(BaseModel):
    enabled: bool


def _host_port(header: str) -> tuple[str, int | None]:
    header = (header or "").strip()
    if header.startswith("["):
        host, _, rest = header[1:].partition("]")
        port = rest[1:] if rest.startswith(":") else ""
        return host.lower(), int(port) if port.isdigit() else None
    host, sep, port = header.rpartition(":")
    if sep and port.isdigit():
        return host.lower(), int(port)
    return header.lower(), None


def create_app(data_dir: Path | None = None, port: int | None = None,
               token: str | None = None, start_watcher: bool = True,
               reconcile_interval: float | None = None) -> FastAPI:
    data_dir = Path(data_dir) if data_dir else app_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir / "library.db")
    cls.seed_taxonomy_and_synonyms(store)
    interval = reconcile_interval
    if interval is None:
        interval = float(os.environ.get("PML_RECONCILE_INTERVAL", "300"))
    watcher = LibraryWatcher(store, reconcile_interval=interval)
    backups = backup_mod.BackupManager(store, data_dir)
    scheduler_stop = threading.Event()

    def _backup_scheduler():
        while not scheduler_stop.wait(60):
            try:
                backups.run_scheduled_if_due()
            except Exception as e:
                diag.record_error(store, data_dir, "backup_scheduler", str(e))

    @asynccontextmanager
    async def lifespan(_app):
        if start_watcher:
            watcher.start()
            threading.Thread(target=_startup_scan, daemon=True).start()
            threading.Thread(target=_backup_scheduler, daemon=True).start()
        yield
        scheduler_stop.set()
        watcher.stop()

    def _startup_scan():
        for lib in store.list_libraries():
            try:
                store.scan_library(lib["id"])
            except Exception:
                pass

    app = FastAPI(title="Personal Markdown Library", version=APP_VERSION,
                  docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.state.data_dir = data_dir
    app.state.port = port
    app.state.token = token or secrets.token_urlsafe(32)
    app.state.shutdown_callback = None
    app.state.watcher = watcher
    app.state.backups = backups
    # Short-lived inject codes (v1.0.3): code -> {doc_id, expires}.
    # A code grants read access to ONE user-selected document for the
    # companion browser extension; the main session token is never
    # shared with the extension.
    app.state.inject_tokens = {}
    app.state.extension_seen = {"at": 0.0, "version": ""}
    # Prepare the companion extension in app-data on launch so the
    # one-click Chrome activation always points at a current copy.
    try:
        ext_mod.prepare_extension(data_dir)
    except Exception:
        pass

    def _default_library() -> dict:
        """The managed library behind one-action file adding.

        Adding a file must never require registering a folder first
        (correction #1): uploads land in app-data/library/_library-inbox,
        created on first use. Registered folders stay indexed in place.
        """
        root = (data_dir / "library").resolve()
        for lib in store.list_libraries():
            if Path(lib["root_path"]).resolve() == root:
                return lib
        root.mkdir(parents=True, exist_ok=True)
        name = "کتابخانه‌ی من" if store.get_setting("language", "fa") == "fa" else "My Library"
        lib = store.add_library(str(root), name)
        watcher.add_library(lib)
        return lib

    app.state.default_library = _default_library

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        diag.record_error(store, data_dir, "http",
                          f"{request.method} {request.url.path}: {exc!r}")
        return JSONResponse({"error": "internal_error"}, status_code=500)

    def _forbidden(message: str) -> JSONResponse:
        resp = JSONResponse({"error": message}, status_code=403)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.middleware("http")
    async def security(request: Request, call_next):
        host, host_port = _host_port(request.headers.get("host", ""))
        extra_hosts = {h.strip() for h in os.environ.get("PML_EXTRA_HOSTS", "").split(",") if h.strip()}
        if host not in ALLOWED_HOSTS | extra_hosts:
            return _forbidden("forbidden host")
        bound = app.state.port
        if bound and host_port and host_port != bound:
            return _forbidden("forbidden host port")
        origin = request.headers.get("origin")
        # Companion-extension inject fetch: the short-lived code in the
        # path is the capability; only extension origins are allowed,
        # and only for this read-only endpoint.
        inject_fetch = (request.method == "GET"
                        and request.url.path.startswith("/api/v1/inject/"))
        ext_origin = bool(origin) and origin.startswith(
            ("chrome-extension://", "moz-extension://"))
        if origin and not (inject_fetch and ext_origin):
            ok = set()
            for h in ("127.0.0.1", "localhost"):
                ok.add(f"http://{h}:{bound}" if bound else f"http://{h}")
                if host_port:
                    ok.add(f"http://{h}:{host_port}")
            if origin not in ok:
                return _forbidden("forbidden origin")
        # Token required on EVERY /api/* route (v1.0.6 audit): reads
        # included. Exemptions are capability/status only: health
        # (launcher/single-instance probe), inject code fetch (the
        # short-lived code is the capability), extension announce
        # (status-only, content script must never see the token) and
        # the dev-only session endpoint (404 unless PML_DEV=1).
        # The token reaches the dashboard via URL fragment from the
        # launcher (#token=...), never injected into served HTML, so
        # a local caller fetching / cannot extract it.
        path = request.url.path
        exempt = (
            path == "/api/v1/health"
            or path == "/api/v1/session"
            or inject_fetch
            or (request.method == "POST"
                and path == "/api/v1/extension/announce"))
        if path.startswith("/api/") and not exempt:
            supplied = request.headers.get("x-pml-token", "")
            # <img> asset loads cannot set headers; the dashboard
            # appends ?t=<token> only for the asset endpoint.
            if not supplied and path.endswith("/asset"):
                supplied = request.query_params.get("t", "")
            if not secrets.compare_digest(supplied.encode("utf-8", "replace"),
                                          app.state.token.encode()):
                return _forbidden("missing or invalid token")
        request.state.csp_nonce = secrets.token_urlsafe(16)
        response = await call_next(request)
        if "content-security-policy" not in response.headers:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                f"script-src 'self' 'nonce-{request.state.csp_nonce}'; connect-src 'self'; "
                "font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if inject_fetch and ext_origin:
            response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response


    # ---------- system ----------
    _integrity_cache: dict = {"at": 0.0, "value": "ok"}

    @app.get("/api/v1/health")
    def health():
        import time as _time
        with store.lock:
            docs = store.conn.execute(
                "SELECT COUNT(*) c FROM documents WHERE status='active'").fetchone()["c"]
            if _time.monotonic() - _integrity_cache["at"] > 60:
                _integrity_cache["value"] = store.conn.execute(
                    "PRAGMA integrity_check").fetchone()[0]
                _integrity_cache["at"] = _time.monotonic()
            integrity = _integrity_cache["value"]
        return {"status": "ok", "version": APP_VERSION, "documents": docs,
                "db_integrity": integrity, "port": app.state.port}

    @app.get("/api/v1/session")
    def session():
        # Dev only: production passes the token via URL fragment.
        # Leaving this on in the packaged app would hand the per-run token
        # to any local process that asks.
        if os.environ.get("PML_DEV") != "1":
            raise HTTPException(404, "not found")
        return {"token": app.state.token}

    @app.post("/api/v1/system/shutdown")
    def shutdown():
        cb = app.state.shutdown_callback
        if cb is None:
            raise HTTPException(501, "shutdown is only available in the packaged launcher")
        threading.Timer(0.3, cb).start()
        return {"status": "shutting_down"}

    @app.get("/api/v1/dashboard")
    def dashboard():
        with store.lock:
            q = lambda sql, *a: store.conn.execute(sql, a).fetchone()["c"]
            stats = {
                "documents": q("SELECT COUNT(*) c FROM documents WHERE status='active'"),
                "inbox": q("SELECT COUNT(*) c FROM documents WHERE status='active' AND classification='inbox'"),
                "missing": q("SELECT COUNT(*) c FROM documents WHERE status='missing'"),
                "libraries": q("SELECT COUNT(*) c FROM libraries"),
                "duplicates": q("SELECT COUNT(*) c FROM (SELECT content_hash FROM documents"
                                " WHERE status='active' GROUP BY content_hash HAVING COUNT(*)>1)"),
                "broken_links": q("SELECT COUNT(*) c FROM links WHERE broken=1"),
                "favorites": q("SELECT COUNT(*) c FROM favorites"),
                "archived": q("SELECT COUNT(*) c FROM documents WHERE status='archived'"),
                "trashed": q("SELECT COUNT(*) c FROM trash_items WHERE status='trashed'"),
            }
            recent_rows = store.conn.execute(
                "SELECT * FROM documents WHERE status='active' ORDER BY mtime DESC LIMIT 12").fetchall()
            viewed_rows = store.conn.execute(
                "SELECT d.* FROM recent_views v JOIN documents d ON d.id=v.document_id"
                " WHERE d.status='active' ORDER BY v.viewed_at DESC LIMIT 8").fetchall()
        recent = store.doc_dicts(recent_rows)
        viewed = store.doc_dicts(viewed_rows)
        return {"stats": stats, "recent": recent, "recently_viewed": viewed,
                "libraries": store.list_libraries(),
                "today_shelf": _today_shelf()}

    def _today_shelf(limit: int = 14) -> dict:
        """قفسه‌ی امروز: real documents, honestly labelled.

        Primary logic, in order: opened today (most recent first),
        added today, edited today, favorites (pinned), then inbox items
        awaiting classification (max 5). Local-timezone day boundary.
        """
        from datetime import datetime
        local_now = datetime.now().astimezone()
        midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        midnight_ts = midnight.timestamp()
        # SQL prefilter (audit v1.0.5): only documents that can earn a
        # shelf reason, instead of scanning every active document.
        from datetime import timezone as _tz
        midnight_utc = midnight.astimezone(_tz.utc).isoformat()
        with store.lock:
            rows = store.conn.execute(
                "SELECT d.*, v.viewed_at AS _viewed_at,"
                " (SELECT 1 FROM favorites f WHERE f.document_id=d.id) AS _fav"
                " FROM documents d LEFT JOIN recent_views v ON v.document_id=d.id"
                " WHERE d.status='active' AND ("
                "  v.viewed_at >= ? OR d.indexed_at >= ? OR d.mtime >= ?"
                "  OR d.classification='inbox'"
                "  OR EXISTS (SELECT 1 FROM favorites f WHERE f.document_id=d.id))",
                (midnight_utc, midnight_utc, midnight_ts)).fetchall()
        scored = []
        for r in rows:
            d = dict(r)
            reasons, rank, stamp = [], 99, 0.0
            viewed = d.pop("_viewed_at", None)
            fav = bool(d.pop("_fav", None))
            if viewed:
                try:
                    v_ts = datetime.fromisoformat(viewed).timestamp()
                except ValueError:
                    v_ts = 0.0
                if v_ts >= midnight_ts:
                    reasons.append("opened_today"); rank = min(rank, 0); stamp = max(stamp, v_ts)
            indexed_ts = 0.0
            try:
                indexed_ts = datetime.fromisoformat(d["indexed_at"]).timestamp()
            except (ValueError, TypeError):
                pass
            if indexed_ts >= midnight_ts:
                reasons.append("added_today"); rank = min(rank, 1); stamp = max(stamp, indexed_ts)
            if d["mtime"] >= midnight_ts:
                reasons.append("edited_today"); rank = min(rank, 2); stamp = max(stamp, d["mtime"])
            if fav:
                reasons.append("favorite"); rank = min(rank, 3)
            if d["classification"] == "inbox":
                reasons.append("inbox"); rank = min(rank, 4)
            if reasons:
                scored.append((rank, -stamp, d, reasons))
        scored.sort(key=lambda x: (x[0], x[1]))
        # Inbox contribution is capped so it cannot crowd out today's work.
        picked, inbox_used = [], 0
        for rank, neg, d, reasons in scored:
            if rank == 4:
                if inbox_used >= 5:
                    continue
                inbox_used += 1
            picked.append((d, reasons))
        total = len(picked)
        items = []
        for doc, reasons in zip(store.doc_dicts([d for d, _ in picked[:limit]]),
                                [r for _, r in picked[:limit]]):
            doc["shelf_reasons"] = reasons
            items.append(doc)
        return {"date": midnight.date().isoformat(), "total": total,
                "overflow": max(0, total - limit), "items": items}

    @app.get("/api/v1/today-shelf")
    def today_shelf():
        return _today_shelf()

    # ---------- libraries ----------
    @app.get("/api/v1/libraries")
    def libraries():
        return {"libraries": store.list_libraries()}

    @app.post("/api/v1/libraries")
    def add_library(body: LibraryIn):
        try:
            lib = store.add_library(body.path.strip(), (body.name or "").strip() or None,
                                    body.exclusions,
                                    (body.managed_subdir or "").strip() or "_library-inbox")
        except ValueError as e:
            raise HTTPException(400, str(e))
        watcher.add_library(lib)
        result = store.scan_library(lib["id"])
        return {"library": store.get_library(lib["id"]), "scan": result}

    @app.delete("/api/v1/libraries/{lib_id}")
    def remove_library(lib_id: str):
        if not store.delete_library(lib_id):
            raise HTTPException(404, "library not found")
        return {"status": "removed_registry_only_files_untouched"}

    @app.post("/api/v1/libraries/pick-folder")
    def pick_folder():
        if os.environ.get("PML_DISABLE_PICKER") == "1":
            raise HTTPException(501, "native folder picker disabled")
        try:
            import tkinter
            from tkinter import filedialog
        except Exception:
            raise HTTPException(501, "native folder picker unavailable on this system; type the path instead")
        try:
            root = tkinter.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            chosen = filedialog.askdirectory(title="Personal Markdown Library")
            root.destroy()
        except Exception as e:
            raise HTTPException(501, f"native folder picker unavailable: {e}")
        return {"path": chosen or None}

    @app.post("/api/v1/libraries/{lib_id}/scan")
    def scan(lib_id: str):
        try:
            return store.scan_library(lib_id)
        except KeyError:
            raise HTTPException(404, "library not found")

    # ---------- imports ----------
    @app.post("/api/v1/imports")
    async def imports(library_id: str | None = Form(None),
                      files: list[UploadFile] = File(...)):
        # One-action add: no library, classification or form required.
        lib = store.get_library(library_id) if (library_id or "").strip() else _default_library()
        if not lib:
            raise HTTPException(404, "library not found")
        library_id = lib["id"]
        root = Path(lib["root_path"])
        dest_dir = root / lib["managed_subdir"]
        # Check before mkdir: a symlinked managed folder must not create
        # directories outside the library root.
        if not is_within(root, dest_dir):
            raise HTTPException(400, "managed folder escapes library root")
        dest_dir.mkdir(parents=True, exist_ok=True)
        report = []
        for f in files:
            name = Path(f.filename or "").name
            ext = Path(name).suffix.lower()
            if ext not in EXTENSIONS or not name:
                report.append({"filename": name, "status": "rejected_extension"})
                continue
            data = await f.read(MAX_INDEX_BYTES + 1)
            if len(data) > MAX_INDEX_BYTES:
                report.append({"filename": name, "status": "rejected_too_large"})
                continue
            digest = hashlib.sha256(data).hexdigest()
            with store.lock:
                dup = store.conn.execute(
                    "SELECT id,rel_path FROM documents WHERE content_hash=? AND status='active' LIMIT 1",
                    (digest,)).fetchone()
            if dup:
                report.append({"filename": name, "status": "duplicate",
                               "existing_document_id": dup["id"], "existing_rel_path": dup["rel_path"]})
                continue
            safe = re.sub(r"[^\w.\- \u0600-\u06ff]+", "_", name).strip(" .") or f"document{ext}"
            if Path(safe).stem.lower() in {"con", "prn", "aux", "nul"}:
                safe = f"_{safe}"
            dest = dest_dir / safe
            renamed = False
            n = 1
            while True:
                try:
                    ops.create_exclusive(dest, data)
                    break
                except OpError:
                    dest = dest_dir / f"{Path(safe).stem} ({n}){ext}"
                    renamed = True
                    n += 1
            rel = dest.relative_to(root).as_posix()
            store.reconcile_paths(library_id, [str(dest)])
            with store.lock:
                row = store.conn.execute(
                    "SELECT id FROM documents WHERE library_id=? AND rel_path=?",
                    (library_id, rel)).fetchone()
            report.append({"filename": name, "status": "imported_renamed" if renamed else "imported",
                           "rel_path": rel, "document_id": row["id"] if row else None})
        counts = {
            "imported": sum(1 for r in report if r["status"].startswith("imported")),
            "duplicates": sum(1 for r in report if r["status"] == "duplicate"),
            "rejected": sum(1 for r in report if r["status"].startswith("rejected")),
        }
        return {"results": report, "counts": counts,
                "library": store.get_library(library_id)}

    # ---------- documents ----------
    @app.get("/api/v1/documents")
    def documents(limit: int = 50, offset: int = 0, library_id: str | None = None,
                  classification: str | None = None, sort: str = "recent",
                  type: str | None = None, domain: str | None = None,
                  purpose: str | None = None, status: str | None = None,
                  tag: str | None = None, tool: str | None = None,
                  task: str | None = None, intent: str | None = None,
                  platform: str | None = None):
        where = ["status='active'"]
        args: list = []
        if library_id:
            where.append("library_id=?"); args.append(library_id)
        if classification:
            where.append("classification=?"); args.append(classification)
        order = "title COLLATE NOCASE" if sort == "title" else "mtime DESC"
        dim_filters = {"type": type, "domain": domain, "purpose": purpose,
                       "status": status, "tags": [tag] if tag else None,
                       "tools": [tool] if tool else None,
                       "tasks": [task] if task else None,
                       "intents": [intent] if intent else None,
                       "platforms": [platform] if platform else None}
        offset = max(offset, 0)
        limit = min(max(limit, 1), 500)
        active = {k: v for k, v in dim_filters.items() if v}
        if not active:
            # Fast path (audit v1.0.5): paginate in SQL instead of
            # materialising every document + its metadata in Python.
            with store.lock:
                total = store.conn.execute(
                    f"SELECT COUNT(*) c FROM documents WHERE {' AND '.join(where)}",
                    args).fetchone()["c"]
                rows = store.conn.execute(
                    f"SELECT * FROM documents WHERE {' AND '.join(where)}"
                    f" ORDER BY {order} LIMIT ? OFFSET ?",
                    [*args, limit, offset]).fetchall()
            return {"total": total, "documents": store.doc_dicts(rows)}
        # Candidate prefilter (v1.0.6): dimension filters resolve via
        # doc_meta first so only matching documents are materialised;
        # _passes_filters still decides exact effective-meta semantics.
        cand_where = list(where)
        cand_args = list(args)
        for key, val in active.items():
            values = val if isinstance(val, list) else [val]
            for v in values:
                cand_where.append(
                    "EXISTS (SELECT 1 FROM doc_meta m WHERE m.document_id=documents.id"
                    " AND m.key=? AND m.value=?)")
                cand_args += [key, v]
        with store.lock:
            rows = store.conn.execute(
                f"SELECT * FROM documents WHERE {' AND '.join(cand_where)} ORDER BY {order}",
                cand_args).fetchall()
        docs = store.doc_dicts(rows)
        from .search import _passes_filters
        docs = [d for d in docs if _passes_filters(d, active)]
        return {"total": len(docs), "documents": docs[offset:offset + limit]}

    def _doc_or_404(doc_id: str) -> dict:
        doc = store.get_document(doc_id)
        if not doc:
            raise HTTPException(404, "document not found")
        return doc

    @app.get("/api/v1/documents/{doc_id}")
    def document(doc_id: str):
        doc = _doc_or_404(doc_id)
        with store.lock:
            doc["sections"] = [dict(r) for r in store.conn.execute(
                "SELECT idx,heading,heading_path,level,start_offset,end_offset FROM sections"
                " WHERE document_id=? ORDER BY idx", (doc_id,)).fetchall()]
            doc["links"] = [dict(r) for r in store.conn.execute(
                "SELECT raw_target,resolved_document_id,broken FROM links WHERE document_id=?",
                (doc_id,)).fetchall()]
            doc["related"] = cls.related_documents(store, doc_id, limit=10)
        return doc

    @app.get("/api/v1/documents/{doc_id}/content")
    def content(doc_id: str):
        doc = _doc_or_404(doc_id)
        lib = store.get_library(doc["library_id"])
        path = Path(lib["root_path"], doc["rel_path"])
        if not is_within(Path(lib["root_path"]), path) or not path.is_file():
            raise HTTPException(404, "file missing on disk")
        with open(path, "rb") as fh:
            text = fh.read(MAX_INDEX_BYTES).decode("utf-8-sig", errors="replace")
        parsed = parse_document(text, path.name)
        return {"document": doc, "markdown": text,
                "html": render_markdown(parsed.body, doc_id)}

    # ---------- inject into a browser tab (v1.0.3) ----------
    INJECT_TTL = 600  # seconds

    @app.post("/api/v1/documents/{doc_id}/inject-token")
    def inject_token(doc_id: str):
        """Dashboard-only (main token required): mint a short-lived
        code the companion extension uses to fetch THIS document."""
        import time as _time
        doc = _doc_or_404(doc_id)
        now = _time.time()
        app.state.inject_tokens = {
            c: v for c, v in app.state.inject_tokens.items()
            if v["expires"] > now}
        code = secrets.token_urlsafe(24)
        app.state.inject_tokens[code] = {"doc_id": doc_id,
                                         "expires": now + INJECT_TTL}
        return {"code": code, "expires_in": INJECT_TTL,
                "port": app.state.port, "title": doc["title"],
                "filename": doc["filename"]}

    @app.get("/api/v1/inject/{code}")
    def inject_fetch(code: str):
        """Extension fetch: code is the capability (see middleware).
        Returns only the one document the user selected."""
        import time as _time
        entry = app.state.inject_tokens.get(code)
        if not entry or entry["expires"] <= _time.time():
            app.state.inject_tokens.pop(code, None)
            raise HTTPException(404, "inject code expired or invalid")
        doc = _doc_or_404(entry["doc_id"])
        lib = store.get_library(doc["library_id"])
        path = Path(lib["root_path"], doc["rel_path"])
        if not is_within(Path(lib["root_path"]), path) or not path.is_file():
            raise HTTPException(404, "file missing on disk")
        with open(path, "rb") as fh:
            text = fh.read(MAX_INDEX_BYTES).decode("utf-8-sig", errors="replace")
        return {"title": doc["title"], "filename": doc["filename"],
                "markdown": text}

    @app.get("/api/v1/extension.zip")
    def inject_extension_zip():
        """Download the companion extension (load-unpacked) as a zip.
        Contains only extension source — no user data."""
        import io
        import zipfile

        from fastapi.responses import Response
        ext_dir = resource_path("browser-extension")
        if not (ext_dir / "manifest.json").exists():
            raise HTTPException(404, "extension not bundled")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(ext_dir.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(ext_dir).as_posix())  # manifest at zip root
        return Response(buf.getvalue(), media_type="application/zip", headers={
            "Content-Disposition":
                f'attachment; filename="PersonalMarkdownLibrary-Extension-v{APP_VERSION}.zip"'})

    @app.get("/api/v1/extension/status")
    def extension_status():
        import time as _time
        ext = ext_mod.extension_target(data_dir)
        chrome = ext_mod.find_chrome()
        seen = app.state.extension_seen
        return {
            "prepared": (ext / "manifest.json").exists(),
            "extension_path": str(ext),
            "version": APP_VERSION,
            "chrome_found": chrome is not None,
            "chrome_path": str(chrome) if chrome else None,
            "active": bool(seen["at"]) and _time.time() - seen["at"] < 3600,
            "active_version": seen["version"] or None,
            "profile": str(ext_mod.profile_dir(data_dir)),
            "mode": "dedicated-profile",
        }

    @app.post("/api/v1/extension/announce")
    def extension_announce(body: dict | None = None):
        """Content script on the dashboard origin announces the
        companion extension is active in this browser."""
        import time as _time
        app.state.extension_seen = {
            "at": _time.time(),
            "version": str((body or {}).get("version") or "")[:20]}
        return {"status": "ok"}

    @app.post("/api/v1/extension/activate")
    def extension_activate():
        """One-click activation: launch the user's Chrome with the
        prepared extension loaded, opening the dashboard, and drop a
        desktop shortcut for day-to-day use. Chrome cannot be silently
        permanently installed into from an exe (see extension.py)."""
        url = f"http://127.0.0.1:{app.state.port}/#token={app.state.token}"
        try:
            result = ext_mod.launch_chrome_with_extension(data_dir, url)
        except FileNotFoundError as e:
            raise HTTPException(404, str(e))
        shortcut = ext_mod.create_desktop_shortcut(data_dir)
        result["shortcut"] = str(shortcut) if shortcut else None
        return result

    @app.post("/api/v1/extension/open-extensions-page")
    def extension_open_page():
        """Manual-install helper: open chrome://extensions in the
        library Chrome window (dedicated profile) for Load unpacked."""
        try:
            return ext_mod.launch_chrome_with_extension(
                data_dir, "chrome://extensions")
        except FileNotFoundError as e:
            raise HTTPException(404, str(e))

    @app.get("/api/v1/documents/{doc_id}/asset")
    def asset(doc_id: str, path: str):
        doc = _doc_or_404(doc_id)
        lib = store.get_library(doc["library_id"])
        root = Path(lib["root_path"])
        target = (root / Path(doc["rel_path"]).parent / path)
        if Path(path).suffix.lower() not in IMAGE_EXTS or not is_within(root, target) \
                or not target.is_file():
            raise HTTPException(404, "asset not found")
        return FileResponse(target, headers={
            "Content-Security-Policy": "default-src 'none'; sandbox"})

    @app.post("/api/v1/documents/{doc_id}/open-external")
    def open_external(doc_id: str, body: OpenIn):
        if body.action not in ("open", "reveal"):
            raise HTTPException(400, "action not allowed")
        doc = _doc_or_404(doc_id)
        lib = store.get_library(doc["library_id"])
        path = Path(lib["root_path"], doc["rel_path"])
        if not is_within(Path(lib["root_path"]), path):
            raise HTTPException(400, "path escapes library root")
        if path.suffix.lower() not in EXTENSIONS:
            raise HTTPException(400, "only Markdown documents can be opened")
        if os.environ.get("PML_DISABLE_OPEN") == "1":
            return {"status": "would_open", "action": body.action, "path": str(path)}
        try:
            if sys.platform.startswith("win"):
                if body.action == "reveal":
                    subprocess.Popen(["explorer", f"/select,{path}"])
                else:
                    os.startfile(str(path))  # noqa: S606 - user-initiated, validated path
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(path)] if body.action == "reveal" else ["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path.parent if body.action == "reveal" else path)])
        except Exception as e:
            raise HTTPException(500, f"could not open: {e}")
        return {"status": "opened", "action": body.action}

    @app.post("/api/v1/documents/{doc_id}/favorite")
    def favorite(doc_id: str):
        _doc_or_404(doc_id)
        with store.lock:
            exists = store.conn.execute("SELECT 1 FROM favorites WHERE document_id=?", (doc_id,)).fetchone()
            if exists:
                store.conn.execute("DELETE FROM favorites WHERE document_id=?", (doc_id,))
            else:
                store.conn.execute("INSERT INTO favorites(document_id,created_at) VALUES(?,?)",
                                   (doc_id, now_iso()))
            store.conn.commit()
        return {"favorite": not bool(exists)}

    @app.post("/api/v1/documents/{doc_id}/view")
    def view(doc_id: str):
        _doc_or_404(doc_id)
        with store.lock:
            store.conn.execute(
                "INSERT INTO recent_views(document_id,viewed_at) VALUES(?,?)"
                " ON CONFLICT(document_id) DO UPDATE SET viewed_at=excluded.viewed_at",
                (doc_id, now_iso()))
            store.conn.commit()
        return {"status": "ok"}


    # ---------- v0.2 safe management & editing ----------
    def _op(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except OpError as e:
            raise HTTPException(e.status, e.detail)

    @app.post("/api/v1/documents")
    def create_document(body: CreateDocIn):
        library_id = (body.library_id or "").strip() or _default_library()["id"]
        return _op(ops.create_document, store, library_id, (body.folder or "").strip(),
                   body.filename.strip(), body.template,
                   (body.title or "").strip() or None, body.content)

    @app.get("/api/v1/documents/{doc_id}/editor")
    def editor(doc_id: str):
        return _op(ops.editor_payload, store, doc_id)

    @app.put("/api/v1/documents/{doc_id}/content")
    def save_document(doc_id: str, body: SaveDocIn):
        return _op(ops.save_document, store, doc_id, body.content, body.base_hash,
                   body.force, body.save_as_copy)

    @app.post("/api/v1/documents/{doc_id}/preview")
    def preview(doc_id: str, body: PreviewIn):
        _doc_or_404(doc_id)
        return {"html": ops.preview_render(body.content, doc_id)}

    @app.post("/api/v1/documents/{doc_id}/frontmatter/preview")
    def frontmatter_preview(doc_id: str):
        return _op(ops.frontmatter_preview, store, doc_id)

    @app.post("/api/v1/documents/{doc_id}/frontmatter/apply")
    def frontmatter_apply(doc_id: str, body: BaseHashIn):
        return _op(ops.frontmatter_apply, store, doc_id, body.base_hash)

    @app.post("/api/v1/documents/{doc_id}/move/preview")
    def move_preview(doc_id: str, body: MoveIn):
        return _op(ops.move_preview, store, doc_id, body.dest_library_id,
                   body.folder, body.filename)

    @app.post("/api/v1/documents/{doc_id}/move")
    def move_document(doc_id: str, body: MoveIn):
        return _op(ops.move_document, store, doc_id, body.dest_library_id,
                   body.folder, body.filename, body.update_links)

    @app.post("/api/v1/documents/{doc_id}/archive")
    def archive(doc_id: str):
        return _op(ops.archive_document, store, doc_id)

    @app.post("/api/v1/documents/{doc_id}/unarchive")
    def unarchive(doc_id: str):
        return _op(ops.unarchive_document, store, doc_id)

    @app.get("/api/v1/archive")
    def archive_list():
        return {"documents": ops.list_archived(store)}

    @app.post("/api/v1/documents/{doc_id}/trash")
    def trash(doc_id: str):
        return _op(ops.trash_document, store, doc_id)

    @app.get("/api/v1/trash")
    def trash_list():
        return {"items": ops.list_trash(store)}

    @app.post("/api/v1/trash/{trash_id}/restore")
    def trash_restore(trash_id: int):
        return _op(ops.restore_trash, store, trash_id)

    @app.post("/api/v1/trash/{trash_id}/permanent-delete")
    def trash_delete(trash_id: int, body: ConfirmIn):
        return _op(ops.permanent_delete, store, trash_id, body.confirm)

    @app.get("/api/v1/documents/{doc_id}/history")
    def history(doc_id: str):
        return {"copies": _op(ops.list_history, store, doc_id)}

    @app.get("/api/v1/documents/{doc_id}/history/{copy_id}")
    def history_diff(doc_id: str, copy_id: int):
        return _op(ops.history_diff, store, doc_id, copy_id)

    @app.post("/api/v1/documents/{doc_id}/history/{copy_id}/restore")
    def history_restore(doc_id: str, copy_id: int, body: BaseHashIn):
        return _op(ops.history_restore, store, doc_id, copy_id, body.base_hash)

    @app.get("/api/v1/audit-log")
    def audit_log(limit: int = 100):
        with store.lock:
            rows = [dict(r) for r in store.conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                (min(max(limit, 1), 500),)).fetchall()]
        for r in rows:
            r["detail"] = json.loads(r.pop("detail_json"))
        return {"entries": rows}

    # ---------- search ----------
    @app.post("/api/v1/search")
    def do_search(body: SearchIn):
        return run_search(store, body.query, body.filters,
                          limit=min(max(body.limit, 1), 200), offset=max(body.offset, 0),
                          intent_override=body.intent)

    @app.get("/api/v1/search/suggestions")
    def get_suggestions(q: str = ""):
        return {"suggestions": run_suggestions(store, q)}

    # ---------- inbox / classification ----------
    @app.get("/api/v1/inbox")
    def inbox(limit: int = 100, offset: int = 0):
        with store.lock:
            rows = store.conn.execute(
                "SELECT * FROM documents WHERE status='active' AND classification='inbox'"
                " ORDER BY mtime DESC LIMIT ? OFFSET ?",
                (min(max(limit, 1), 500), max(offset, 0))).fetchall()
            total = store.conn.execute(
                "SELECT COUNT(*) c FROM documents WHERE status='active' AND classification='inbox'"
            ).fetchone()["c"]
        docs = store.doc_dicts(rows)
        for d in docs:
            d["suggestions"] = cls.suggestions_for(store, d["id"])
        return {"total": total, "documents": docs}

    @app.post("/api/v1/inbox/{doc_id}/classify")
    @app.post("/api/v1/documents/{doc_id}/classify")
    def classify(doc_id: str, body: ClassifyIn):
        _doc_or_404(doc_id)
        try:
            return cls.apply_classification(store, doc_id, body.model_dump())
        except ValueError as e:
            raise HTTPException(400, str(e))

    # ---------- v0.3 taxonomy / synonyms / suggestions / browse ----------
    def _cls_op(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except KeyError as e:
            raise HTTPException(404, f"not found: {e.args[0] if e.args else ''}")
        except PermissionError as e:
            raise HTTPException(409, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/v1/taxonomy")
    def taxonomy():
        return {"dimensions": cls.taxonomy_with_counts(store)}

    @app.post("/api/v1/taxonomy/{dimension}")
    def taxonomy_add(dimension: str, body: TermIn):
        return _cls_op(cls.add_term, store, dimension, body.value,
                       body.label_fa, body.label_en)

    @app.put("/api/v1/taxonomy/{dimension}/{value}")
    def taxonomy_rename(dimension: str, value: str, body: RenameTermIn):
        return _cls_op(cls.rename_term, store, dimension, value, body.new_value,
                       body.label_fa, body.label_en)

    @app.post("/api/v1/taxonomy/{dimension}/merge")
    def taxonomy_merge(dimension: str, body: MergeTermIn):
        return _cls_op(cls.merge_term, store, dimension, body.source, body.target)

    @app.delete("/api/v1/taxonomy/{dimension}/{value}")
    def taxonomy_delete(dimension: str, value: str, reassign_to: str | None = None):
        return _cls_op(cls.delete_term, store, dimension, value, reassign_to)

    @app.get("/api/v1/synonyms")
    def synonyms():
        return {"synonyms": cls.list_synonyms(store)}

    @app.post("/api/v1/synonyms")
    def synonym_add(body: SynonymIn):
        return _cls_op(cls.add_synonym, store, body.terms)

    @app.put("/api/v1/synonyms/{sid}")
    def synonym_update(sid: int, body: SynonymIn):
        return _cls_op(cls.update_synonym, store, sid, body.terms)

    @app.delete("/api/v1/synonyms/{sid}")
    def synonym_delete(sid: int):
        return _cls_op(cls.delete_synonym, store, sid)

    @app.get("/api/v1/documents/{doc_id}/suggestions")
    def doc_suggestions(doc_id: str):
        return {"suggestions": _cls_op(cls.suggestions_for, store, doc_id)}

    @app.post("/api/v1/documents/{doc_id}/suggestions/decision")
    def suggestion_decision(doc_id: str, body: SuggestionDecisionIn):
        return _cls_op(cls.suggestion_decision, store, doc_id, body.dimension,
                       body.value, body.decision)

    @app.post("/api/v1/documents/{doc_id}/suggestions/decision-all")
    def suggestion_decision_all(doc_id: str, body: SuggestionDecisionAllIn):
        return _cls_op(cls.suggestion_decision_all, store, doc_id, body.decision)

    @app.get("/api/v1/documents/{doc_id}/related")
    def doc_related(doc_id: str, limit: int = 10):
        return {"related": _cls_op(cls.related_documents, store, doc_id,
                                   min(max(limit, 1), 50))}

    @app.get("/api/v1/browse/{dimension}")
    def browse(dimension: str):
        return {"dimension": dimension,
                "terms": _cls_op(cls.browse_counts, store, dimension)}

    # ---------- health / indexing ----------
    @app.get("/api/v1/health-report")
    def health_report():
        with store.lock:
            dup_rows = store.conn.execute(
                "SELECT content_hash, COUNT(*) c FROM documents WHERE status='active'"
                " GROUP BY content_hash HAVING c>1").fetchall()
            duplicates = []
            for r in dup_rows:
                docs = store.doc_dicts(store.conn.execute(
                    "SELECT * FROM documents WHERE content_hash=? AND status='active'",
                    (r["content_hash"],)).fetchall())
                duplicates.append({"content_hash": r["content_hash"], "documents": docs})
            missing = store.doc_dicts(store.conn.execute(
                "SELECT * FROM documents WHERE status='missing' ORDER BY title LIMIT 200").fetchall())
            broken = [dict(r) for r in store.conn.execute(
                "SELECT l.raw_target, d.id AS document_id, d.title, d.rel_path FROM links l"
                " JOIN documents d ON d.id=l.document_id WHERE l.broken=1 AND d.status='active' LIMIT 200").fetchall()]
            warnings = store.doc_dicts(store.conn.execute(
                "SELECT * FROM documents WHERE status='active' AND warnings_json!='[]' LIMIT 200").fetchall())
            events = [dict(r) for r in store.conn.execute(
                "SELECT * FROM health_events WHERE status='open' ORDER BY id DESC LIMIT 100").fetchall()]
            for e in events:
                e["detail"] = json.loads(e.pop("detail_json"))
            integrity = store.conn.execute("PRAGMA integrity_check").fetchone()[0]
            audit_rows = [dict(r) for r in store.conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT 100").fetchall()]
            for a in audit_rows:
                a["detail"] = json.loads(a.pop("detail_json"))
        return {"duplicates": duplicates, "missing": missing, "broken_links": broken,
                "warnings": warnings, "events": events, "db_integrity": integrity,
                "audit_log": audit_rows}

    @app.get("/api/v1/indexing/status")
    def indexing_status():
        return watcher.status()

    @app.post("/api/v1/indexing/rebuild")
    def rebuild():
        return store.rebuild_index()

    # ---------- settings ----------
    @app.get("/api/v1/settings")
    def get_settings():
        return {"language": store.get_setting("language", "fa"),
                "theme": store.get_setting("theme", "night"),
                "reconcile_interval_s": watcher.reconcile_interval,
                "backup": backups.settings(),
                "autostart": system_extras.autostart_status(),
                "tray_available": system_extras.tray_available()}

    @app.put("/api/v1/settings")
    def put_settings(body: SettingsIn):
        if body.values.get("language") in ("fa", "en"):
            store.set_setting("language", body.values["language"])
        if body.values.get("theme") in ("night", "light"):
            store.set_setting("theme", body.values["theme"])
        return get_settings()

    # ---------- v1.0 backup & restore ----------
    def _bk_op(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except OpError as e:
            raise HTTPException(e.status, e.detail)

    @app.get("/api/v1/backups")
    def backups_list():
        return {"backups": backups.list_backups(), "settings": backups.settings()}

    @app.get("/api/v1/backups/estimate")
    def backups_estimate(include_documents: bool = False):
        return backups.estimate(include_documents)

    @app.post("/api/v1/backups")
    def backups_create(body: BackupCreateIn):
        return _bk_op(backups.create, "manual", body.include_documents,
                      (body.destination or "").strip() or None)

    @app.put("/api/v1/backups/settings")
    def backups_settings(body: BackupSettingsIn):
        values = {k: (v.strip() or None) if isinstance(v, str) else v
                  for k, v in body.model_dump().items() if v is not None}
        return _bk_op(backups.update_settings, values)

    @app.post("/api/v1/backups/{backup_id}/verify")
    def backups_verify(backup_id: str):
        return _bk_op(backups.verify, backup_id)

    @app.post("/api/v1/backups/{backup_id}/delete")
    def backups_delete(backup_id: str, body: ConfirmIn):
        return _bk_op(backups.delete, backup_id, body.confirm)

    @app.post("/api/v1/backups/{backup_id}/restore/preview")
    def backups_restore_preview(backup_id: str):
        return _bk_op(backups.restore_preview, backup_id)

    @app.post("/api/v1/backups/{backup_id}/restore")
    def backups_restore(backup_id: str, body: RestoreIn):
        watcher.stop()
        try:
            result = _bk_op(backups.restore, backup_id, body.restore_app_state,
                            body.restore_documents, body.conflict_policy,
                            rescan=watcher.add_library)
        finally:
            if start_watcher:
                watcher.start()
        return result

    # ---------- v1.0 first-run ----------
    @app.get("/api/v1/first-run")
    def first_run():
        libraries = store.list_libraries()
        completed = bool(store.get_setting("first_run_completed", False))
        return {"needed": not libraries and not completed,
                "completed": completed,
                "libraries": len(libraries),
                "language": store.get_setting("language", "fa"),
                "theme": store.get_setting("theme", "night"),
                "backup": backups.settings()}

    @app.post("/api/v1/first-run/complete")
    def first_run_complete(body: FirstRunIn):
        if body.language in ("fa", "en"):
            store.set_setting("language", body.language)
        if body.theme in ("night", "light"):
            store.set_setting("theme", body.theme)
        bk = {}
        if body.backup_schedule_enabled is not None:
            bk["schedule_enabled"] = body.backup_schedule_enabled
        if body.backup_interval_hours is not None:
            bk["interval_hours"] = body.backup_interval_hours
        if body.backup_retention is not None:
            bk["retention"] = body.backup_retention
        if body.backup_include_documents is not None:
            bk["include_documents"] = body.backup_include_documents
        if bk:
            _bk_op(backups.update_settings, bk)
        store.set_setting("first_run_completed", True)
        return first_run()

    @app.post("/api/v1/first-run/skip")
    def first_run_skip():
        store.set_setting("first_run_completed", True)
        return first_run()

    @app.post("/api/v1/first-run/reset")
    def first_run_reset():
        store.set_setting("first_run_completed", False)
        return first_run()

    # ---------- v1.0 diagnostics & system ----------
    @app.get("/api/v1/diagnostics")
    def diagnostics():
        return diag.collect(store, data_dir, watcher.status())

    @app.post("/api/v1/diagnostics/export")
    def diagnostics_export():
        path = diag.export_zip(store, data_dir, watcher.status())
        return {"filename": path.name,
                "download_url": f"/api/v1/diagnostics/export/{path.name}"}

    @app.get("/api/v1/diagnostics/export/{filename}")
    def diagnostics_download(filename: str):
        folder = data_dir / "diagnostics"
        target = folder / Path(filename).name
        if target.suffix != ".zip" or target.is_symlink() \
                or not is_within(folder, target) or not target.is_file():
            raise HTTPException(404, "diagnostics export not found")
        return FileResponse(target, filename=target.name,
                            media_type="application/zip")

    @app.get("/api/v1/system/status")
    def system_status():
        return {"version": APP_VERSION, "platform": sys.platform,
                "frozen": bool(getattr(sys, "frozen", False)),
                "tray_available": system_extras.tray_available(),
                "autostart": system_extras.autostart_status()}

    @app.post("/api/v1/system/autostart")
    def system_autostart(body: AutostartIn):
        return system_extras.set_autostart(body.enabled)

    # ---------- frontend ----------
    dist = frontend_dist()

    @app.get("/{full_path:path}")
    def spa(full_path: str, request: Request):
        if full_path.startswith("api/"):
            raise HTTPException(404, "not found")
        candidate = (dist / full_path)
        if full_path and candidate.is_file() and is_within(dist, candidate):
            return FileResponse(candidate)
        index = dist / "index.html"
        if index.exists():
            # No token in served HTML (v1.0.6): the launcher passes it
            # in the URL fragment, which never reaches the server.
            return HTMLResponse(index.read_text(encoding="utf-8"))
        return HTMLResponse(
            "<h1>Personal Markdown Library</h1><p>Frontend not built yet. "
            "Run <code>npm run build</code> in frontend/.</p>", status_code=503)

    return app


def __getattr__(name: str):
    # Lazy default app for `uvicorn backend.app.main:app`; importing this
    # module (e.g. in tests) must not create data directories.
    if name == "app":
        return create_app(start_watcher=os.environ.get("PML_NO_WATCHER") != "1")
    raise AttributeError(name)
