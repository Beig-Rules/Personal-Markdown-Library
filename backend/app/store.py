"""SQLite registry + FTS5 index. Files are the source of truth;
everything here is rebuildable from the registered library roots."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .normalize import base_normalize, detect_language, index_text
from .parser import parse_document

EXTENSIONS = {".md", ".markdown", ".mdx"}
DEFAULT_EXCLUSIONS = {".git", "node_modules", ".venv", "__pycache__", ".obsidian", ".trash", "_archive", ".pml-trash"}
MAX_INDEX_BYTES = 10 * 1024 * 1024
SCHEMA_VERSION = 5

SCHEMA = """
CREATE TABLE IF NOT EXISTS libraries(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, root_path TEXT NOT NULL UNIQUE,
  exclusions_json TEXT NOT NULL DEFAULT '[]',
  managed_subdir TEXT NOT NULL DEFAULT '_library-inbox',
  created_at TEXT NOT NULL, last_scan_at TEXT);
CREATE TABLE IF NOT EXISTS documents(
  id TEXT PRIMARY KEY, library_id TEXT NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
  rel_path TEXT NOT NULL, filename TEXT NOT NULL, title TEXT NOT NULL,
  extension TEXT NOT NULL, content_hash TEXT NOT NULL, file_size INTEGER NOT NULL,
  mtime REAL NOT NULL, frontmatter_id TEXT, language TEXT NOT NULL DEFAULT 'unknown',
  status TEXT NOT NULL DEFAULT 'active',
  classification TEXT NOT NULL DEFAULT 'inbox',
  metadata_json TEXT NOT NULL DEFAULT '{}', warnings_json TEXT NOT NULL DEFAULT '[]',
  indexed_at TEXT NOT NULL, UNIQUE(library_id, rel_path));
CREATE INDEX IF NOT EXISTS idx_docs_library ON documents(library_id, status);
CREATE INDEX IF NOT EXISTS idx_docs_hash ON documents(content_hash);
CREATE INDEX IF NOT EXISTS idx_docs_fmid ON documents(frontmatter_id);
CREATE INDEX IF NOT EXISTS idx_docs_status_mtime ON documents(status, mtime DESC);
CREATE INDEX IF NOT EXISTS idx_docs_status_class ON documents(status, classification, mtime DESC);
CREATE TABLE IF NOT EXISTS sections(
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  idx INTEGER NOT NULL, heading TEXT NOT NULL, heading_path TEXT NOT NULL,
  level INTEGER NOT NULL, start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
  text_norm TEXT NOT NULL, content_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS doc_meta(
  document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  key TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL,
  PRIMARY KEY(document_id, key, value, source));
CREATE INDEX IF NOT EXISTS idx_meta_key_value ON doc_meta(key, value);
CREATE TABLE IF NOT EXISTS links(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  raw_target TEXT NOT NULL, resolved_document_id TEXT, broken INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS favorites(document_id TEXT PRIMARY KEY, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recent_views(document_id TEXT PRIMARY KEY, viewed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS search_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL, intent TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS health_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, detail_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
  document_id UNINDEXED, title, filename, aliases, tags, headings, body,
  tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, document_id TEXT,
  detail_json TEXT NOT NULL DEFAULT '{}', result TEXT NOT NULL DEFAULT 'ok',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trash_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL,
  library_id TEXT NOT NULL, original_rel_path TEXT NOT NULL,
  trash_rel_path TEXT NOT NULL, filename TEXT NOT NULL,
  content_hash TEXT NOT NULL, trashed_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'trashed');
CREATE TABLE IF NOT EXISTS recovery_copies(
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL,
  filename TEXT NOT NULL, content_hash TEXT NOT NULL, size INTEGER NOT NULL,
  reason TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS taxonomy_terms(
  dimension TEXT NOT NULL, value TEXT NOT NULL,
  label_fa TEXT NOT NULL DEFAULT '', label_en TEXT NOT NULL DEFAULT '',
  seeded INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
  PRIMARY KEY(dimension, value));
CREATE TABLE IF NOT EXISTS synonyms(
  id INTEGER PRIMARY KEY AUTOINCREMENT, terms_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS suggestion_feedback(
  document_id TEXT NOT NULL, dimension TEXT NOT NULL, value TEXT NOT NULL,
  decision TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(document_id, dimension, value));
CREATE TABLE IF NOT EXISTS error_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL,
  message TEXT NOT NULL, detail_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS trigram_fts USING fts5(
  document_id UNINDEXED, title, filename, tokenize='trigram');
CREATE TABLE IF NOT EXISTS fts_map(
  document_id TEXT PRIMARY KEY, docs_rowid INTEGER, trigram_rowid INTEGER);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_within(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, RuntimeError):
        return False


class Store:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = self._connect()
        self._migrate()
        self.indexing = {"running": False, "last_run": None, "last_result": None, "events": 0}
        self._defer_commit = False
        # Serializes scan/reconcile/rebuild so watcher, scheduler and
        # manual scans cannot interleave index writes.
        self._scan_lock = threading.RLock()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def replace_database(self, source_db: Path) -> None:
        """Atomically swap the live DB with a verified backup copy.

        The source is copied through SQLite's online backup API into a
        temp file first, integrity-checked, then swapped in and reopened
        (schema migrations run on reopen). On failure the old DB is kept.
        """
        source_db = Path(source_db)
        tmp = self.db_path.with_suffix(".restore-tmp.db")
        old_copy = self.db_path.with_suffix(".pre-restore.db")
        for p in (tmp, old_copy):
            if p.exists():
                p.unlink()
        src = sqlite3.connect(str(source_db))
        try:
            dst = sqlite3.connect(str(tmp))
            try:
                src.backup(dst)
                ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                dst.close()
        finally:
            src.close()
        if ok != "ok":
            tmp.unlink(missing_ok=True)
            raise ValueError(f"backup database integrity check failed: {ok}")
        with self.lock:
            self.conn.commit()
            self.conn.close()
            try:
                if self.db_path.exists():
                    os.replace(self.db_path, old_copy)
                for suffix in ("-wal", "-shm"):
                    Path(str(self.db_path) + suffix).unlink(missing_ok=True)
                os.replace(tmp, self.db_path)
            except Exception:
                if old_copy.exists() and not self.db_path.exists():
                    os.replace(old_copy, self.db_path)
                self.conn = self._connect()
                raise
            self.conn = self._connect()
            self._migrate()
            old_copy.unlink(missing_ok=True)

    def _migrate(self) -> None:
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA busy_timeout=5000")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.execute("PRAGMA cache_size=-64000")
            self.conn.execute("PRAGMA temp_store=MEMORY")
            self.conn.executescript(SCHEMA)
            cols = {r[1] for r in self.conn.execute("PRAGMA table_info(documents)")}
            if "archived_from" not in cols:
                self.conn.execute("ALTER TABLE documents ADD COLUMN archived_from TEXT")
            hist_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(search_history)")}
            if "intent_override" not in hist_cols:
                self.conn.execute("ALTER TABLE search_history ADD COLUMN intent_override TEXT")
            if "entities_json" not in hist_cols:
                self.conn.execute("ALTER TABLE search_history ADD COLUMN entities_json TEXT NOT NULL DEFAULT '{}'")
            if not self.conn.execute("SELECT COUNT(*) FROM fts_map").fetchone()[0]:
                self.conn.execute(
                    "INSERT OR IGNORE INTO fts_map(document_id, docs_rowid)"
                    " SELECT document_id, rowid FROM docs_fts")
                self.conn.execute(
                    "INSERT INTO fts_map(document_id, trigram_rowid)"
                    " SELECT document_id, rowid FROM trigram_fts WHERE true"
                    " ON CONFLICT(document_id) DO UPDATE SET trigram_rowid=excluded.trigram_rowid")
            self.conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            self.conn.commit()

    # ---------- settings ----------
    def get_setting(self, key: str, default=None):
        with self.lock:
            row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except Exception:
            return row["value"]

    def set_setting(self, key: str, value) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)))
            self.conn.commit()

    # ---------- libraries ----------
    def add_library(self, root_path: str, name: str | None = None,
                    exclusions: list[str] | None = None, managed_subdir: str = "_library-inbox") -> dict:
        root = Path(root_path).expanduser()
        if not root.is_absolute():
            raise ValueError("library path must be absolute")
        root = root.resolve()
        if not root.is_dir():
            raise ValueError("library path is not an existing directory")
        if "/" in managed_subdir or "\\" in managed_subdir or managed_subdir in ("", ".", ".."):
            raise ValueError("managed_subdir must be a single folder name")
        if managed_subdir in DEFAULT_EXCLUSIONS or managed_subdir.startswith("."):
            raise ValueError("managed_subdir must not be an excluded/hidden folder")
        lib_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "pml-library:" + str(root)))
        with self.lock:
            self.conn.execute(
                "INSERT INTO libraries(id,name,root_path,exclusions_json,managed_subdir,created_at)"
                " VALUES(?,?,?,?,?,?) ON CONFLICT(root_path) DO UPDATE SET name=excluded.name,"
                " exclusions_json=excluded.exclusions_json, managed_subdir=excluded.managed_subdir",
                (lib_id, name or root.name, str(root),
                 json.dumps(exclusions or sorted(DEFAULT_EXCLUSIONS)),
                 managed_subdir, now_iso()))
            self.conn.commit()
        return self.get_library(lib_id)

    def get_library(self, lib_id: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM libraries WHERE id=?", (lib_id,)).fetchone()
        return self._lib_dict(row) if row else None

    def list_libraries(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM libraries ORDER BY name").fetchall()
        return [self._lib_dict(r) for r in rows]

    def _lib_dict(self, row) -> dict:
        d = dict(row)
        d["exclusions"] = json.loads(d.pop("exclusions_json") or "[]")
        with self.lock:
            d["document_count"] = self.conn.execute(
                "SELECT COUNT(*) c FROM documents WHERE library_id=? AND status='active'",
                (d["id"],)).fetchone()["c"]
        return d

    def purge_document_refs(self, doc_ids: list[str]) -> None:
        """Remove rows that reference documents without FK cascade
        (favorites, recent views, suggestion feedback, FTS rows), so
        permanent delete / library removal leave no orphans behind."""
        if not doc_ids:
            return
        with self.lock:
            for start in range(0, len(doc_ids), 500):
                chunk = doc_ids[start:start + 500]
                marks = ",".join("?" * len(chunk))
                for r in self.conn.execute(
                        f"SELECT docs_rowid, trigram_rowid FROM fts_map"
                        f" WHERE document_id IN ({marks})", chunk).fetchall():
                    if r[0] is not None:
                        self.conn.execute("DELETE FROM docs_fts WHERE rowid=?", (r[0],))
                    if r[1] is not None:
                        self.conn.execute("DELETE FROM trigram_fts WHERE rowid=?", (r[1],))
                for table in ("fts_map", "favorites", "recent_views", "suggestion_feedback"):
                    self.conn.execute(
                        f"DELETE FROM {table} WHERE document_id IN ({marks})", chunk)
            self.conn.commit()

    def delete_library(self, lib_id: str) -> bool:
        """Remove registry entry only; files on disk are never touched."""
        with self.lock:
            doc_ids = [r["id"] for r in self.conn.execute(
                "SELECT id FROM documents WHERE library_id=?", (lib_id,)).fetchall()]
        self.purge_document_refs(doc_ids)
        with self.lock:
            cur = self.conn.execute("DELETE FROM libraries WHERE id=?", (lib_id,))
            self.conn.commit()
            return cur.rowcount > 0

    # ---------- indexing ----------
    def _excluded(self, rel_parts: tuple[str, ...], exclusions: set[str]) -> bool:
        return any(part in exclusions or part.startswith(".") and part not in (".",)
                   for part in rel_parts[:-1])

    def scan_library(self, lib_id: str) -> dict:
        with self._scan_lock:
            return self._scan_library_locked(lib_id)

    def _scan_library_locked(self, lib_id: str) -> dict:
        lib = self.get_library(lib_id)
        if not lib:
            raise KeyError(lib_id)
        root = Path(lib["root_path"])
        exclusions = set(lib["exclusions"]) | DEFAULT_EXCLUSIONS
        self.indexing["running"] = True
        result = {"library_id": lib_id, "seen": 0, "indexed": 0, "unchanged": 0,
                  "missing": 0, "moved": 0, "ambiguous": 0, "warnings": 0}
        try:
            # A backup destination inside the library must not be indexed
            # (its document copies would pollute the registry).
            backup_dest = self.get_setting("backup_destination")
            backup_dest = Path(backup_dest).expanduser() if backup_dest else None
            if backup_dest and not is_within(root, backup_dest):
                backup_dest = None  # outside this root: nothing to prune
            found: dict[str, Path] = {}
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                dirnames[:] = [d for d in dirnames
                               if d not in exclusions and not d.startswith(".")
                               and not Path(dirpath, d).is_symlink()
                               and not (backup_dest and is_within(
                                   backup_dest, Path(dirpath, d)))]
                for fn in filenames:
                    if Path(fn).suffix.lower() in EXTENSIONS:
                        p = Path(dirpath, fn)
                        found[p.relative_to(root).as_posix()] = p
            with self.lock:
                existing = {r["rel_path"]: dict(r) for r in self.conn.execute(
                    "SELECT * FROM documents WHERE library_id=?", (lib_id,)).fetchall()}
            # Files that vanished from their old path are move candidates.
            vanished = {rp: d for rp, d in existing.items() if rp not in found}
            self._defer_commit = True
            try:
                for rel, path in sorted(found.items()):
                    result["seen"] += 1
                    outcome = self._index_file(lib, root, rel, path, existing.get(rel), vanished)
                    result[outcome] = result.get(outcome, 0) + 1
                    if result["seen"] % 200 == 0:
                        with self.lock:
                            self.conn.commit()
            finally:
                self._defer_commit = False
                with self.lock:
                    self.conn.commit()
            with self.lock:
                for rel, doc in vanished.items():
                    row = self.conn.execute("SELECT rel_path,status FROM documents WHERE id=?",
                                            (doc["id"],)).fetchone()
                    if row and row["rel_path"] == rel and row["status"] == "active":
                        self.conn.execute("UPDATE documents SET status='missing' WHERE id=?", (doc["id"],))
                        result["missing"] += 1
                self.conn.execute("UPDATE libraries SET last_scan_at=? WHERE id=?", (now_iso(), lib_id))
                self.conn.commit()
            self._resolve_links(lib_id)
        finally:
            self.indexing["running"] = False
            self.indexing["last_run"] = now_iso()
            self.indexing["last_result"] = result
        return result

    def _index_file(self, lib: dict, root: Path, rel: str, path: Path,
                    existing: dict | None, vanished: dict | None = None) -> str:
        warnings: list[str] = []
        if path.is_symlink() and not is_within(root, path):
            self._health("symlink_escape", {"library_id": lib["id"], "rel_path": rel})
            return "warnings"
        try:
            stat = path.stat()
        except OSError:
            return "warnings"
        if existing and existing["status"] == "active" and abs(existing["mtime"] - stat.st_mtime) < 0.001 \
                and existing["file_size"] == stat.st_size:
            return "unchanged"
        # Stream the hash and keep only the indexable prefix: reading a
        # multi-GB .md whole would OOM the app during scan.
        hasher = hashlib.sha256()
        chunks: list[bytes] = []
        kept = 0
        try:
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 256), b""):
                    hasher.update(chunk)
                    if kept < MAX_INDEX_BYTES:
                        take = chunk[:MAX_INDEX_BYTES - kept]
                        chunks.append(take)
                        kept += len(take)
        except OSError:
            return "warnings"
        data = b"".join(chunks)
        content_hash = hasher.hexdigest()
        if existing and existing["content_hash"] == content_hash and existing["status"] == "active":
            with self.lock:
                self.conn.execute("UPDATE documents SET mtime=? WHERE id=?", (stat.st_mtime, existing["id"]))
                if not self._defer_commit:
                    self.conn.commit()
            return "unchanged"
        if stat.st_size > MAX_INDEX_BYTES:
            warnings.append("file_too_large_indexed_partially")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
            warnings.append("invalid_utf8_replaced")
        parsed = parse_document(text, path.name)
        warnings.extend(parsed.warnings)

        doc_id = existing["id"] if existing else None
        outcome = "indexed"
        if doc_id is None and vanished:
            cands = [d for d in vanished.values()
                     if d["status"] in ("active", "missing") and (
                         (parsed.frontmatter_id and d.get("frontmatter_id") == parsed.frontmatter_id)
                         or d["content_hash"] == content_hash)]
            uniq = {d["id"]: d for d in cands}
            if len(uniq) == 1:
                doc_id = next(iter(uniq))
                outcome = "moved"
            elif len(uniq) > 1:
                self._health("ambiguous_move", {
                    "library_id": lib["id"], "new_rel_path": rel,
                    "candidates": [{"id": d["id"], "rel_path": d["rel_path"]} for d in uniq.values()]})
                outcome = "ambiguous"
        if doc_id is None:
            doc_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"pml-doc:{lib['root_path']}:{rel}"))

        # Identity collisions (audit): a file recreated at an archived/
        # trashed document's original path must not silently un-archive
        # it, and a moved document landing on a stale row's path must
        # not crash the scan on UNIQUE(library_id, rel_path).
        with self.lock:
            same_id = self.conn.execute(
                "SELECT status, rel_path FROM documents WHERE id=?", (doc_id,)).fetchone()
            if same_id and same_id["status"] in ("archived", "trashed") \
                    and same_id["rel_path"] != rel:
                doc_id = str(uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"pml-doc:{lib['root_path']}:{rel}:{content_hash}"))
            occupant = self.conn.execute(
                "SELECT id, status FROM documents WHERE library_id=? AND rel_path=? AND id!=?",
                (lib["id"], rel, doc_id)).fetchone()
            if occupant:
                if occupant["status"] == "active":
                    doc_id = occupant["id"]
                else:
                    self.conn.execute("DELETE FROM documents WHERE id=?",
                                      (occupant["id"],))
                    if not self._defer_commit:
                        self.conn.commit()

        meta = parsed.frontmatter
        classified = any(meta.get(k) for k in ("type", "domain", "tags", "tools", "status", "purpose", "intents", "tasks", "platforms"))
        with self.lock:
            # Preserve user classification across reindex.
            user_meta = self.conn.execute(
                "SELECT COUNT(*) c FROM doc_meta WHERE document_id=? AND source='user'",
                (doc_id,)).fetchone()["c"]
            self.conn.execute(
                "INSERT INTO documents(id,library_id,rel_path,filename,title,extension,content_hash,"
                "file_size,mtime,frontmatter_id,language,status,classification,metadata_json,warnings_json,indexed_at)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,'active',?,?,?,?)"
                " ON CONFLICT(id) DO UPDATE SET library_id=excluded.library_id, rel_path=excluded.rel_path,"
                " filename=excluded.filename, title=excluded.title, extension=excluded.extension,"
                " content_hash=excluded.content_hash, file_size=excluded.file_size, mtime=excluded.mtime,"
                " frontmatter_id=excluded.frontmatter_id, language=excluded.language, status='active',"
                " classification=excluded.classification, metadata_json=excluded.metadata_json,"
                " warnings_json=excluded.warnings_json, indexed_at=excluded.indexed_at",
                (doc_id, lib["id"], rel, path.name, parsed.title, path.suffix.lower(),
                 content_hash, stat.st_size, stat.st_mtime, parsed.frontmatter_id,
                 meta.get("language") or detect_language(parsed.body),
                 "classified" if (classified or user_meta) else "inbox",
                 json.dumps(meta, ensure_ascii=False), json.dumps(warnings), now_iso()))
            self.conn.execute("DELETE FROM sections WHERE document_id=?", (doc_id,))
            for i, s in enumerate(parsed.sections):
                self.conn.execute(
                    "INSERT INTO sections(document_id,idx,heading,heading_path,level,start_offset,end_offset,text_norm,content_hash)"
                    " VALUES(?,?,?,?,?,?,?,?,?)",
                    (doc_id, i, s.heading, s.heading_path, s.level, s.start_offset, s.end_offset,
                     index_text(s.text), s.content_hash))
            self.conn.execute("DELETE FROM doc_meta WHERE document_id=? AND source!='user'", (doc_id,))
            for key in ("type", "domain", "status", "project", "language", "purpose"):
                if meta.get(key):
                    self._meta(doc_id, key, str(meta[key]), "frontmatter")
            for key in ("tags", "tools", "aliases", "intents", "tasks", "platforms"):
                for v in meta.get(key, []) or []:
                    self._meta(doc_id, key, str(v), "frontmatter")
            if not classified and not user_meta:
                for key, value in self._suggest(rel, path.name, parsed.title).items():
                    self._meta(doc_id, key, value, "suggestion")
            self.conn.execute("DELETE FROM links WHERE document_id=?", (doc_id,))
            for target in parsed.links:
                self.conn.execute("INSERT INTO links(document_id,raw_target) VALUES(?,?)", (doc_id, target))
            # FTS refresh by rowid via fts_map: DELETE by the UNINDEXED
            # document_id column full-scans the FTS content (O(n^2) scan).
            fts_row = self.conn.execute(
                "SELECT docs_rowid, trigram_rowid FROM fts_map WHERE document_id=?",
                (doc_id,)).fetchone()
            if fts_row:
                if fts_row[0] is not None:
                    self.conn.execute("DELETE FROM docs_fts WHERE rowid=?", (fts_row[0],))
                if fts_row[1] is not None:
                    self.conn.execute("DELETE FROM trigram_fts WHERE rowid=?", (fts_row[1],))
            headings = " ".join(s.heading_path for s in parsed.sections)
            body_norm = " ".join(index_text(s.text) for s in parsed.sections)
            docs_cur = self.conn.execute(
                "INSERT INTO docs_fts(document_id,title,filename,aliases,tags,headings,body) VALUES(?,?,?,?,?,?,?)",
                (doc_id, index_text(parsed.title), index_text(path.name),
                 index_text(" ".join(meta.get("aliases", []) or [])),
                 index_text(" ".join((meta.get("tags", []) or []) + (meta.get("tools", []) or []) + (meta.get("tasks", []) or []) + (meta.get("intents", []) or []) + (meta.get("platforms", []) or []) + ([meta["purpose"]] if meta.get("purpose") else []))),
                 index_text(headings), body_norm))
            tri_cur = self.conn.execute(
                "INSERT INTO trigram_fts(document_id,title,filename) VALUES(?,?,?)",
                (doc_id, base_normalize(parsed.title), base_normalize(path.name)))
            self.conn.execute(
                "INSERT INTO fts_map(document_id,docs_rowid,trigram_rowid) VALUES(?,?,?)"
                " ON CONFLICT(document_id) DO UPDATE SET docs_rowid=excluded.docs_rowid,"
                " trigram_rowid=excluded.trigram_rowid",
                (doc_id, docs_cur.lastrowid, tri_cur.lastrowid))
            if not self._defer_commit:
                self.conn.commit()
        if warnings and outcome == "indexed":
            return "indexed"
        return outcome

    def _meta(self, doc_id: str, key: str, value: str, source: str) -> None:
        self.conn.execute("INSERT OR IGNORE INTO doc_meta(document_id,key,value,source) VALUES(?,?,?,?)",
                          (doc_id, key, value, source))

    def _suggest(self, rel: str, filename: str, title: str) -> dict:
        hay = base_normalize(rel + " " + filename + " " + title)
        out = {}
        for kw, typ in (("prompt", "prompt"), ("پرامپت", "prompt"), ("checklist", "checklist"),
                        ("چک لیست", "checklist"), ("guide", "guide"), ("راهنما", "guide"),
                        ("playbook", "playbook"), ("template", "template"), ("قالب", "template")):
            if kw in hay:
                out["type"] = typ
                break
        for kw, dom in (("wordpress", "wordpress"), ("docker", "devops"), ("seo", "seo"),
                        ("api", "software"), ("security", "security"), ("امنیت", "security")):
            if kw in hay:
                out["domain"] = dom
                break
        return out

    def _health(self, kind: str, detail: dict) -> None:
        detail_json = json.dumps(detail, ensure_ascii=False)
        with self.lock:
            # Dedupe: a permanent symlink escape must not add one event
            # per scan forever.
            exists = self.conn.execute(
                "SELECT 1 FROM health_events WHERE kind=? AND detail_json=? AND status='open'",
                (kind, detail_json)).fetchone()
            if exists:
                return
            self.conn.execute("INSERT INTO health_events(kind,detail_json,created_at) VALUES(?,?,?)",
                              (kind, detail_json, now_iso()))
            if not self._defer_commit:
                self.conn.commit()

    def _resolve_links(self, lib_id: str) -> None:
        with self.lock:
            docs = self.conn.execute(
                "SELECT id,rel_path,filename,title FROM documents WHERE library_id=? AND status='active'",
                (lib_id,)).fetchall()
            by_rel = {d["rel_path"].lower(): d["id"] for d in docs}
            by_name = {}
            for d in docs:
                by_name.setdefault(d["filename"].lower(), d["id"])
                by_name.setdefault(base_normalize(d["title"]), d["id"])
            rows = self.conn.execute(
                "SELECT l.id,l.raw_target,d.rel_path FROM links l JOIN documents d ON d.id=l.document_id"
                " WHERE d.library_id=?", (lib_id,)).fetchall()
            for r in rows:
                target = r["raw_target"].replace("\\", "/")
                base = Path(r["rel_path"]).parent
                cand = os.path.normpath(str(base / target)).replace(os.sep, "/").lower()
                resolved = by_rel.get(cand) or by_rel.get(target.lower()) \
                    or by_name.get(Path(target).name.lower()) \
                    or by_name.get(base_normalize(Path(target).stem))
                self.conn.execute("UPDATE links SET resolved_document_id=?, broken=? WHERE id=?",
                                  (resolved, 0 if resolved else 1, r["id"]))
            self.conn.commit()

    def rebuild_index(self) -> dict:
        """Drop registry/index tables (settings, libraries, favorites kept
        by deterministic document ids) and rescan everything. Archived and
        trashed documents keep their registry rows: their files live in
        excluded folders and must not lose identity or trash manifests."""
        with self.lock:
            # User doc_meta rows survive and reattach to deterministic ids
            # after rescan, so FK enforcement pauses for the wipe.
            self.conn.execute("PRAGMA foreign_keys=OFF")
            keep = "SELECT id FROM documents WHERE status IN ('archived','trashed')"
            self.conn.execute(
                f"DELETE FROM fts_map WHERE document_id NOT IN ({keep})")
            for table in ("docs_fts", "trigram_fts", "links", "sections"):
                self.conn.execute(
                    f"DELETE FROM {table} WHERE document_id NOT IN ({keep})")
            # User classification survives rebuild; derived meta is rebuilt.
            self.conn.execute(
                f"DELETE FROM doc_meta WHERE source!='user' AND document_id NOT IN ({keep})")
            self.conn.execute(
                "DELETE FROM documents WHERE status NOT IN ('archived','trashed')")
            self.conn.commit()
            self.conn.execute("PRAGMA foreign_keys=ON")
        results = [self.scan_library(lib["id"]) for lib in self.list_libraries()]
        return {"libraries": results}

    def reconcile_paths(self, lib_id: str, paths: list[str]) -> dict:
        """Incremental update for watcher events."""
        with self._scan_lock:
            return self._reconcile_paths_locked(lib_id, paths)

    def _reconcile_paths_locked(self, lib_id: str, paths: list[str]) -> dict:
        lib = self.get_library(lib_id)
        if not lib:
            return {"error": "unknown library"}
        root = Path(lib["root_path"])
        changed = 0
        for p in paths:
            path = Path(p)
            if path.suffix.lower() not in EXTENSIONS or not is_within(root, path):
                continue
            rel = path.resolve().relative_to(root.resolve()).as_posix() \
                if path.exists() else os.path.relpath(str(path), str(root)).replace(os.sep, "/")
            # Files under excluded/hidden folders are never indexed,
            # matching scan behaviour (watcher sees them too).
            exclusions = set(lib["exclusions"]) | DEFAULT_EXCLUSIONS
            if any(part in exclusions or part.startswith(".")
                   for part in Path(rel).parts[:-1]):
                continue
            if path.exists() and path.is_file():
                with self.lock:
                    row = self.conn.execute(
                        "SELECT * FROM documents WHERE library_id=? AND rel_path=?", (lib_id, rel)).fetchone()
                self._index_file(lib, root, rel, path, dict(row) if row else None)
                changed += 1
            else:
                with self.lock:
                    cur = self.conn.execute(
                        "UPDATE documents SET status='missing' WHERE library_id=? AND rel_path=? AND status='active'",
                        (lib_id, rel))
                    self.conn.commit()
                    changed += cur.rowcount
        self._resolve_links(lib_id)
        self.indexing["events"] += changed
        self.indexing["last_run"] = now_iso()
        return {"changed": changed}

    # ---------- documents ----------
    def effective_meta(self, doc_id: str) -> dict:
        with self.lock:
            rows = self.conn.execute(
                "SELECT key,value,source FROM doc_meta WHERE document_id=? ORDER BY rowid", (doc_id,)).fetchall()
        rank = {"suggestion": 0, "frontmatter": 1, "user": 2}
        best: dict[str, tuple[int, list[str]]] = {}
        sources: dict[str, str] = {}
        for r in rows:
            r_rank = rank.get(r["source"], 1)
            cur = best.get(r["key"])
            if cur is None or r_rank > cur[0]:
                best[r["key"]] = (r_rank, [r["value"]])
                sources[r["key"]] = r["source"]
            elif r_rank == cur[0] and r["value"] not in cur[1]:
                cur[1].append(r["value"])
        meta = {}
        for key, (_, values) in best.items():
            meta[key] = values if key in ("tags", "tools", "aliases", "intents", "tasks", "platforms") else values[0]
        meta["_sources"] = sources
        return meta

    def doc_dict(self, row) -> dict:
        d = dict(row)
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
        d["effective"] = self.effective_meta(d["id"])
        with self.lock:
            d["favorite"] = bool(self.conn.execute(
                "SELECT 1 FROM favorites WHERE document_id=?", (d["id"],)).fetchone())
            lib = self.conn.execute("SELECT root_path FROM libraries WHERE id=?",
                                    (d["library_id"],)).fetchone()
        d["abs_path"] = str(Path(lib["root_path"], d["rel_path"])) if lib else d["rel_path"]
        return d

    def doc_dicts(self, rows) -> list[dict]:
        rows = [dict(r) for r in rows]
        if not rows:
            return []
        ids = [r["id"] for r in rows]
        favs: set[str] = set()
        meta_rows = []
        with self.lock:
            # Chunked IN lists: one placeholder per id hits SQLite's
            # bound-variable limit on large libraries.
            for start in range(0, len(ids), 500):
                chunk = ids[start:start + 500]
                marks = ",".join("?" * len(chunk))
                favs |= {r["document_id"] for r in self.conn.execute(
                    f"SELECT document_id FROM favorites WHERE document_id IN ({marks})", chunk).fetchall()}
                meta_rows.extend(self.conn.execute(
                    f"SELECT document_id,key,value,source FROM doc_meta WHERE document_id IN ({marks}) ORDER BY rowid", chunk).fetchall())
            libs = {r["id"]: r["root_path"] for r in self.conn.execute(
                "SELECT id,root_path FROM libraries").fetchall()}
        rank = {"suggestion": 0, "frontmatter": 1, "user": 2}
        per_doc: dict[str, dict] = {i: {} for i in ids}
        for r in meta_rows:
            r_rank = rank.get(r["source"], 1)
            best = per_doc[r["document_id"]]
            cur = best.get(r["key"])
            if cur is None or r_rank > cur[0]:
                best[r["key"]] = (r_rank, [r["value"]], r["source"])
            elif r_rank == cur[0] and r["value"] not in cur[1]:
                cur[1].append(r["value"])
        out = []
        for d in rows:
            d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
            d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
            eff, sources = {}, {}
            for key, (_, values, source) in per_doc[d["id"]].items():
                eff[key] = values if key in ("tags", "tools", "aliases", "intents", "tasks", "platforms") else values[0]
                sources[key] = source
            eff["_sources"] = sources
            d["effective"] = eff
            d["favorite"] = d["id"] in favs
            root = libs.get(d["library_id"])
            d["abs_path"] = str(Path(root, d["rel_path"])) if root else d["rel_path"]
            out.append(d)
        return out

    def get_document(self, doc_id: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        return self.doc_dict(row) if row else None
