"""Backup & restore (v1.0).

A backup is a timestamped folder containing the app state (SQLite copy via
the online backup API + JSON exports), an optional copy of every registered
root's Markdown files, and manifest.json with a SHA-256 per file. Restore
always previews first, takes a safety snapshot before replacing app state,
and never overwrites documents silently — the user picks the conflict
policy. Scheduled backups prune by retention; manual ones never do.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import APP_VERSION
from .operations import OpError, _safe_id_component, audit
from .store import DEFAULT_EXCLUSIONS, EXTENSIONS, Store, is_within, now_iso

FORMAT_VERSION = 1
DOC_EXCLUSIONS = DEFAULT_EXCLUSIONS - {"_archive", ".pml-trash"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.parent / f".pml-tmp-{uuid.uuid4().hex}"
    try:
        shutil.copyfile(src, tmp)
        with open(tmp, "rb+") as f:
            os.fsync(f.fileno())
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


class BackupManager:
    def __init__(self, store: Store, data_dir: Path):
        self.store = store
        self.data_dir = Path(data_dir)

    # ---------- settings / destinations ----------
    def default_root(self) -> Path:
        return self.data_dir / "backups"

    def backup_root(self) -> Path:
        dest = self.store.get_setting("backup_destination")
        return Path(dest).expanduser() if dest else self.default_root()

    def known_roots(self) -> list[Path]:
        # One-off custom destinations are remembered too: without this,
        # create(destination=X) wrote the backup then failed its own
        # verification lookup, and the backup was invisible/unrestorable.
        extra = self.store.get_setting("backup_known_roots") or []
        roots = [self.backup_root(), self.default_root(),
                 *(Path(str(r)).expanduser() for r in extra if isinstance(r, str))]
        out: list[Path] = []
        for r in roots:
            if r not in out:
                out.append(r)
        return out

    def _remember_root(self, root: Path) -> None:
        extra = [r for r in (self.store.get_setting("backup_known_roots") or [])
                 if isinstance(r, str)]
        if str(root) not in extra:
            extra.append(str(root))
            self.store.set_setting("backup_known_roots", extra[-10:])

    def settings(self) -> dict:
        s = self.store

        def _num(key, default, cast):
            try:
                return cast(s.get_setting(key, default))
            except (TypeError, ValueError):
                return cast(default)

        return {
            "destination": str(self.backup_root()),
            "schedule_enabled": bool(s.get_setting("backup_schedule_enabled", False)),
            "interval_hours": _num("backup_interval_hours", 24, float),
            "retention": _num("backup_retention", 7, int),
            "include_documents": bool(s.get_setting("backup_include_documents", False)),
            "last_scheduled_at": s.get_setting("backup_last_scheduled_at"),
        }

    def update_settings(self, values: dict) -> dict:
        if "destination" in values and values["destination"]:
            dest = Path(str(values["destination"])).expanduser()
            if not dest.is_absolute():
                raise OpError(400, {"error": "destination_must_be_absolute"})
            dest.mkdir(parents=True, exist_ok=True)
            self.store.set_setting("backup_destination", str(dest))
        if "schedule_enabled" in values:
            self.store.set_setting("backup_schedule_enabled", bool(values["schedule_enabled"]))
        if "interval_hours" in values:
            hours = float(values["interval_hours"])
            if not 0.05 <= hours <= 24 * 30:
                raise OpError(400, {"error": "interval_out_of_range"})
            self.store.set_setting("backup_interval_hours", hours)
        if "retention" in values:
            keep = int(values["retention"])
            if not 1 <= keep <= 365:
                raise OpError(400, {"error": "retention_out_of_range"})
            self.store.set_setting("backup_retention", keep)
        if "include_documents" in values:
            self.store.set_setting("backup_include_documents", bool(values["include_documents"]))
        return self.settings()

    # ---------- inventory ----------
    def _document_files(self, dest_root: Path) -> list[tuple[dict, Path, str]]:
        """(library, abs path, rel path) for every Markdown file in roots."""
        out = []
        for lib in self.store.list_libraries():
            root = Path(lib["root_path"])
            if not root.is_dir():
                continue
            exclusions = (set(lib["exclusions"]) | DOC_EXCLUSIONS)
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                # Prune the backup destination itself (and anything
                # inside it) so previous backups are never copied into
                # a new one; ancestors of the destination still descend.
                dirnames[:] = [d for d in dirnames
                               if d not in exclusions
                               and not Path(dirpath, d).is_symlink()
                               and not is_within(dest_root, Path(dirpath, d))]
                for fn in filenames:
                    if Path(fn).suffix.lower() in EXTENSIONS:
                        p = Path(dirpath, fn)
                        if p.is_symlink() and not is_within(root, p):
                            continue
                        out.append((lib, p, p.relative_to(root).as_posix()))
        return out

    def estimate(self, include_documents: bool) -> dict:
        app_bytes = self.store.db_path.stat().st_size if self.store.db_path.exists() else 0
        docs = self._document_files(self.backup_root()) if include_documents else []
        doc_bytes = 0
        for _, p, _ in docs:
            try:
                doc_bytes += p.stat().st_size
            except OSError:
                pass
        return {"include_documents": include_documents,
                "app_state_bytes": app_bytes,
                "document_count": len(docs), "document_bytes": doc_bytes,
                "total_bytes": app_bytes + doc_bytes}

    # ---------- create ----------
    def create(self, kind: str = "manual", include_documents: bool = False,
               destination: str | None = None) -> dict:
        if kind not in ("manual", "scheduled", "safety"):
            raise OpError(400, {"error": "unknown_backup_kind"})
        root = Path(destination).expanduser() if destination else self.backup_root()
        if not root.is_absolute():
            raise OpError(400, {"error": "destination_must_be_absolute"})
        root.mkdir(parents=True, exist_ok=True)
        self._remember_root(root)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        backup_id = str(uuid.uuid4())
        folder = root / f"backup-{stamp}-{kind}"
        n = 1
        while folder.exists():
            folder = root / f"backup-{stamp}-{kind}-{n}"
            n += 1
        try:
            (folder / "app").mkdir(parents=True)
            files: list[dict] = []

            def record(path: Path, kind_: str, **extra) -> None:
                files.append({"path": path.relative_to(folder).as_posix(),
                              "sha256": _sha256_file(path), "size": path.stat().st_size,
                              "kind": kind_, **extra})

            # App state: online SQLite backup (consistent while app runs).
            db_copy = folder / "app" / "library.db"
            with self.store.lock:
                dst = sqlite3.connect(str(db_copy))
                try:
                    self.store.conn.backup(dst)
                finally:
                    dst.close()
            record(db_copy, "app_db")
            with self.store.lock:
                exports = {
                    "settings.json": {r["key"]: json.loads(r["value"]) for r in
                                      self.store.conn.execute("SELECT key,value FROM settings")},
                    "taxonomy.json": [dict(r) for r in
                                      self.store.conn.execute("SELECT * FROM taxonomy_terms")],
                    "synonyms.json": [json.loads(r["terms_json"]) for r in
                                      self.store.conn.execute("SELECT terms_json FROM synonyms")],
                }
                counts = {
                    "documents": self.store.conn.execute(
                        "SELECT COUNT(*) c FROM documents WHERE status='active'").fetchone()["c"],
                    "libraries": self.store.conn.execute(
                        "SELECT COUNT(*) c FROM libraries").fetchone()["c"],
                    "audit_entries": self.store.conn.execute(
                        "SELECT COUNT(*) c FROM audit_log").fetchone()["c"],
                }
            for name, payload in exports.items():
                p = folder / "app" / name
                p.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
                record(p, "app_export")

            doc_count = 0
            if include_documents:
                for lib, src, rel in self._document_files(root):
                    dst = folder / "documents" / _safe_id_component(lib["id"]) / rel
                    if not is_within(folder, dst):
                        continue  # crafted rel/id must never escape the backup
                    _atomic_copy(src, dst)
                    record(dst, "document", library_id=lib["id"], rel_path=rel)
                    doc_count += 1

            manifest = {
                "format_version": FORMAT_VERSION,
                "id": backup_id,
                "created_at": now_iso(),
                "kind": kind,
                "app_version": APP_VERSION,
                "include_documents": include_documents,
                "document_count": doc_count,
                "counts": counts,
                "roots": [{"id": lib["id"], "name": lib["name"],
                           "root_path": lib["root_path"],
                           "managed_subdir": lib["managed_subdir"],
                           "document_count": lib["document_count"]}
                          for lib in self.store.list_libraries()],
                "files": files,
                "total_bytes": sum(f["size"] for f in files),
            }
            (folder / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
            result = self._summary(folder, manifest)
            result["verification"] = self.verify(backup_id)
            audit(self.store, "backup_create", None,
                  {"backup_id": backup_id, "kind": kind,
                   "include_documents": include_documents,
                   "documents": doc_count, "total_bytes": manifest["total_bytes"]})
            return result
        except Exception:
            # Never leave a half-written backup folder behind.
            shutil.rmtree(folder, ignore_errors=True)
            raise

    # ---------- list / verify / delete ----------
    def _summary(self, folder: Path, manifest: dict) -> dict:
        return {"id": manifest["id"], "folder": folder.name,
                "created_at": manifest["created_at"], "kind": manifest["kind"],
                "app_version": manifest.get("app_version"),
                "include_documents": manifest.get("include_documents", False),
                "document_count": manifest.get("document_count", 0),
                "total_bytes": manifest.get("total_bytes", 0),
                "roots": manifest.get("roots", [])}

    def _scan(self) -> list[tuple[Path, dict]]:
        out = []
        for root in self.known_roots():
            if not root.is_dir():
                continue
            for folder in sorted(root.iterdir()):
                mf = folder / "manifest.json"
                if folder.is_dir() and mf.is_file():
                    try:
                        manifest = json.loads(mf.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    if isinstance(manifest, dict) and manifest.get("id"):
                        out.append((folder, manifest))
        out.sort(key=lambda x: x[1].get("created_at", ""), reverse=True)
        return out

    def list_backups(self) -> list[dict]:
        return [self._summary(folder, mf) for folder, mf in self._scan()]

    def _find(self, backup_id: str) -> tuple[Path, dict]:
        for folder, mf in self._scan():
            if mf.get("id") == backup_id:
                # Folder must sit directly inside a known backup root.
                if any(folder.resolve().parent == r.resolve() for r in self.known_roots()):
                    return folder, mf
        raise OpError(404, {"error": "backup_not_found"})

    def verify(self, backup_id: str) -> dict:
        folder, mf = self._find(backup_id)
        bad, missing = [], []
        # A backup folder is untrusted input: the manifest must declare
        # a known format and actually list the app DB it will restore,
        # otherwise files:[] would "verify" an arbitrary library.db.
        if mf.get("format_version") != FORMAT_VERSION:
            bad.append("format_version")
        entries = mf.get("files")
        if not isinstance(entries, list):
            bad.append("files")
            entries = []
        paths = [e.get("path") for e in entries if isinstance(e, dict)]
        if len(paths) != len(set(paths)):
            bad.append("duplicate_entries")
        if "app/library.db" not in paths:
            bad.append("app/library.db:not_in_manifest")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str) \
                    or not isinstance(entry.get("sha256"), str):
                bad.append(str(entry)[:120])
                continue
            p = folder / entry["path"]
            if not is_within(folder, p):
                bad.append(entry["path"])
                continue
            if not p.is_file():
                missing.append(entry["path"])
            elif _sha256_file(p) != entry["sha256"]:
                bad.append(entry["path"])
        return {"backup_id": backup_id, "ok": not bad and not missing,
                "checked": len(entries),
                "corrupt": bad, "missing": missing}

    def delete(self, backup_id: str, confirm: bool) -> dict:
        if not confirm:
            raise OpError(400, {"error": "confirmation_required"})
        folder, mf = self._find(backup_id)
        shutil.rmtree(folder)
        audit(self.store, "backup_delete", None,
              {"backup_id": backup_id, "kind": mf.get("kind")})
        return {"deleted": backup_id}

    # ---------- scheduling ----------
    def run_scheduled_if_due(self, now: datetime | None = None) -> dict | None:
        cfg = self.settings()
        if not cfg["schedule_enabled"]:
            return None
        now = now or datetime.now(timezone.utc)
        last = cfg["last_scheduled_at"]
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
                if now - last_dt < timedelta(hours=cfg["interval_hours"]):
                    return None
            except ValueError:
                pass
        result = self.create(kind="scheduled",
                             include_documents=cfg["include_documents"])
        self.store.set_setting("backup_last_scheduled_at", now.isoformat())
        pruned = self.prune_scheduled(cfg["retention"])
        result["pruned"] = pruned
        return result

    def prune_scheduled(self, retention: int) -> list[str]:
        """Retention applies to scheduled backups only, never manual/safety."""
        scheduled = [(f, mf) for f, mf in self._scan() if mf.get("kind") == "scheduled"]
        pruned = []
        for folder, mf in scheduled[retention:]:
            shutil.rmtree(folder, ignore_errors=True)
            pruned.append(mf["id"])
        if pruned:
            audit(self.store, "backup_prune", None, {"pruned": pruned})
        return pruned

    @staticmethod
    def _valid_document_rel(rel: object) -> bool:
        # Restored documents are Markdown inside the library only:
        # no executables, no .git hooks, no trash/archive internals.
        if not isinstance(rel, str) or not rel:
            return False
        parts = Path(rel).parts
        if Path(rel).is_absolute() or any(
                part.startswith(".") or part in ("_archive", ".pml-trash")
                for part in parts):
            return False
        return Path(rel).suffix.lower() in EXTENSIONS

    # ---------- restore ----------
    def restore_preview(self, backup_id: str) -> dict:
        folder, mf = self._find(backup_id)
        verification = self.verify(backup_id)
        current_libs = {lib["id"]: lib for lib in self.store.list_libraries()}
        roots = []
        for r in mf.get("roots", []):
            cur = current_libs.get(r["id"])
            roots.append({**r, "registered_now": bool(cur),
                          "root_exists": Path(r["root_path"]).is_dir(),
                          "current_document_count": cur["document_count"] if cur else None})
        identical = conflict = missing = unregistered = 0
        conflicts: list[dict] = []
        for entry in mf.get("files", []):
            if not isinstance(entry, dict) or entry.get("kind") != "document":
                continue
            lib = current_libs.get(entry.get("library_id"))
            if not lib:
                unregistered += 1
                continue
            if not self._valid_document_rel(entry.get("rel_path")):
                conflict += 1
                continue
            target = Path(lib["root_path"]) / entry["rel_path"]
            if not is_within(Path(lib["root_path"]), target):
                conflict += 1
                continue
            if not target.is_file():
                missing += 1
            elif _sha256_file(target) == entry["sha256"]:
                identical += 1
            else:
                conflict += 1
                if len(conflicts) < 50:
                    conflicts.append({"library_id": entry["library_id"],
                                      "rel_path": entry["rel_path"]})
        with self.store.lock:
            current_counts = {
                "documents": self.store.conn.execute(
                    "SELECT COUNT(*) c FROM documents WHERE status='active'").fetchone()["c"],
                "libraries": len(current_libs),
            }
        return {"backup": self._summary(folder, mf), "verification": verification,
                "roots": roots, "backup_counts": mf.get("counts", {}),
                "current_counts": current_counts,
                "documents": {"identical": identical, "conflict": conflict,
                              "missing_on_disk": missing,
                              "unregistered_library": unregistered,
                              "conflicts": conflicts}}

    def restore(self, backup_id: str, restore_app_state: bool,
                restore_documents: bool, conflict_policy: str = "skip",
                rescan=None) -> dict:
        if conflict_policy not in ("skip", "overwrite", "copy"):
            raise OpError(400, {"error": "unknown_conflict_policy"})
        if not restore_app_state and not restore_documents:
            raise OpError(400, {"error": "nothing_selected_to_restore"})
        folder, mf = self._find(backup_id)
        verification = self.verify(backup_id)
        if not verification["ok"]:
            raise OpError(422, {"error": "backup_verification_failed",
                                "verification": verification})
        report: dict = {"backup_id": backup_id, "safety_backup_id": None,
                        "app_state_restored": False,
                        "documents": {"restored": 0, "identical": 0, "skipped": 0,
                                      "overwritten": 0, "copied_as_new": 0,
                                      "unregistered_library": 0, "failed": []},
                        "rescanned": []}

        if restore_documents:
            current_libs = {lib["id"]: lib for lib in self.store.list_libraries()}
            for entry in mf.get("files", []):
                if entry.get("kind") != "document":
                    continue
                lib = current_libs.get(entry["library_id"])
                if not lib:
                    report["documents"]["unregistered_library"] += 1
                    continue
                root = Path(lib["root_path"])
                if not self._valid_document_rel(entry.get("rel_path")):
                    report["documents"]["failed"].append(
                        {"rel_path": str(entry.get("rel_path")),
                         "error": "invalid_document_path"})
                    continue
                target = root / entry["rel_path"]
                src = folder / entry["path"]
                if not is_within(root, target) or not is_within(folder, src):
                    report["documents"]["failed"].append(entry["rel_path"])
                    continue
                try:
                    if target.is_file() and _sha256_file(target) == entry["sha256"]:
                        report["documents"]["identical"] += 1
                        continue
                    if target.exists():
                        if conflict_policy == "skip":
                            report["documents"]["skipped"] += 1
                            continue
                        if conflict_policy == "copy":
                            stem, suffix = target.stem, target.suffix
                            n = 1
                            candidate = target.with_name(f"{stem} (restored){suffix}")
                            while candidate.exists():
                                n += 1
                                candidate = target.with_name(f"{stem} (restored {n}){suffix}")
                            _atomic_copy(src, candidate)
                            if _sha256_file(candidate) != entry["sha256"]:
                                raise IOError("hash mismatch after copy")
                            report["documents"]["copied_as_new"] += 1
                            continue
                        # Explicit overwrite choice, but keep a recovery
                        # copy of what was replaced (never silent loss).
                        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
                        keep = (self.data_dir / "recovery" / "restore-overwrite"
                                / stamp / entry["rel_path"])
                        _atomic_copy(target, keep)
                        _atomic_copy(src, target)
                        report["documents"]["overwritten"] += 1
                    else:
                        _atomic_copy(src, target)
                        report["documents"]["restored"] += 1
                    if _sha256_file(target) != entry["sha256"]:
                        raise IOError("hash mismatch after restore")
                except Exception as e:  # per-file failure is reported, not hidden
                    report["documents"]["failed"].append(
                        {"rel_path": entry["rel_path"], "error": str(e)})

        if restore_app_state:
            safety = self.create(kind="safety", include_documents=False)
            report["safety_backup_id"] = safety["id"]
            self.store.replace_database(folder / "app" / "library.db")
            report["app_state_restored"] = True

        # Reindex after restore so registry/search match the files on disk.
        for lib in self.store.list_libraries():
            if not Path(lib["root_path"]).is_dir():
                report["rescanned"].append({"library_id": lib["id"],
                                            "error": "root_missing"})
                continue
            try:
                scan = self.store.scan_library(lib["id"])
                report["rescanned"].append({"library_id": lib["id"], "scan": scan})
                if rescan:
                    rescan(lib)
            except Exception as e:
                report["rescanned"].append({"library_id": lib["id"], "error": str(e)})
        audit(self.store, "backup_restore", None,
              {"backup_id": backup_id, "app_state": restore_app_state,
               "documents": restore_documents, "policy": conflict_policy,
               "safety_backup_id": report["safety_backup_id"],
               "result": report["documents"]})
        return report
