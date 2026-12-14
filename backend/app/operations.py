"""Safe file operations (v0.2): create, edit with conflict detection,
frontmatter write-back, rename/move with link-impact preview, archive,
recoverable trash, and document history.

Invariants: never overwrite silently, atomic writes, encoding/BOM and
line endings preserved, recovery copy before every overwrite, every
operation audit-logged, index updated after each operation.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import uuid
from datetime import date
from pathlib import Path

import yaml

_YAML_LOADER = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)

from .parser import parse_document
from .store import DEFAULT_EXCLUSIONS, MAX_INDEX_BYTES, Store, is_within, now_iso

ARCHIVE_DIR = "_archive"
TRASH_DIR = ".pml-trash"
RECOVERY_KEEP = 20
CLASSIFY_KEYS = ("type", "domain", "status", "purpose", "tags", "tools", "intents", "tasks", "platforms")
_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(\r?\n)?", re.S)


class OpError(Exception):
    def __init__(self, status: int, detail):
        super().__init__(str(detail))
        self.status = status
        self.detail = detail


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".pml-tmp-{uuid.uuid4().hex}"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    try:  # best-effort directory fsync (not available on Windows)
        fd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def create_exclusive(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".pml-tmp-{uuid.uuid4().hex}"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)  # fails if destination exists: no overwrite
    except FileExistsError:
        raise OpError(409, {"error": "file_exists", "path": path.name})
    finally:
        if tmp.exists():
            tmp.unlink()


# ---------- encoding / line endings ----------
def decode_preserving(data: bytes) -> tuple[str, str, str]:
    """Return (text, encoding_label, newline). Raises OpError if the
    file cannot be decoded losslessly enough for safe editing."""
    if data.startswith(b"\xef\xbb\xbf"):
        enc, raw = "utf-8-sig", data[3:]
    elif data.startswith(b"\xff\xfe"):
        enc, raw = "utf-16-le", data[2:]
    elif data.startswith(b"\xfe\xff"):
        enc, raw = "utf-16-be", data[2:]
    else:
        enc, raw = "utf-8", data
    codec = {"utf-8-sig": "utf-8", "utf-16-le": "utf-16-le",
             "utf-16-be": "utf-16-be", "utf-8": "utf-8"}[enc]
    try:
        text = raw.decode(codec)
    except UnicodeDecodeError:
        raise OpError(422, {"error": "undecodable_file",
                            "message": "file is not valid UTF-8/UTF-16; refusing to edit"})
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    newline = "\r\n" if crlf > lf else "\n"
    return text, enc, newline


def encode_like(text: str, enc: str, newline: str) -> bytes:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if newline == "\r\n":
        normalized = normalized.replace("\n", "\r\n")
    if enc == "utf-8-sig":
        return b"\xef\xbb\xbf" + normalized.encode("utf-8")
    if enc == "utf-16-le":
        return b"\xff\xfe" + normalized.encode("utf-16-le")
    if enc == "utf-16-be":
        return b"\xfe\xff" + normalized.encode("utf-16-be")
    return normalized.encode("utf-8")


def unified_diff(old: str, new: str, old_name: str = "current", new_name: str = "proposed") -> str:
    return "".join(difflib.unified_diff(
        old.replace("\r\n", "\n").splitlines(keepends=True),
        new.replace("\r\n", "\n").splitlines(keepends=True),
        fromfile=old_name, tofile=new_name))


# ---------- shared helpers ----------
def audit(store: Store, action: str, document_id: str | None,
          detail: dict, result: str = "ok") -> None:
    with store.lock:
        store.conn.execute(
            "INSERT INTO audit_log(action,document_id,detail_json,result,created_at)"
            " VALUES(?,?,?,?,?)",
            (action, document_id, json.dumps(detail, ensure_ascii=False), result, now_iso()))
        store.conn.commit()


def doc_and_path(store: Store, doc_id: str) -> tuple[dict, dict, Path]:
    doc = store.get_document(doc_id)
    if not doc:
        raise OpError(404, {"error": "document_not_found"})
    lib = store.get_library(doc["library_id"])
    if not lib:
        raise OpError(404, {"error": "library_not_found"})
    root = Path(lib["root_path"])
    path = root / doc["rel_path"]
    if not is_within(root, path):
        raise OpError(400, {"error": "path_escapes_root"})
    return doc, lib, path


def reindex(store: Store, lib: dict, doc_id: str) -> None:
    root = Path(lib["root_path"])
    with store.lock:
        row = store.conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not row:
        return
    existing = dict(row)
    existing["mtime"] = 0  # force re-read
    path = root / existing["rel_path"]
    if path.is_file():
        store._index_file(lib, root, existing["rel_path"], path, existing)
    store._resolve_links(lib["id"])


def _safe_id_component(value: str) -> str:
    # IDs come from the DB, which a restored backup can craft; never let
    # one become a path traversal component.
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(value))[:100] or "unknown"


def save_recovery(store: Store, doc_id: str, data: bytes, reason: str) -> dict:
    rec_dir = store.db_path.parent / "recovery" / _safe_id_component(doc_id)
    rec_dir.mkdir(parents=True, exist_ok=True)
    digest = sha256(data)
    stamp = now_iso().replace(":", "").replace("+", "_")
    name = f"{stamp}-{digest[:10]}.md"
    atomic_write(rec_dir / name, data)
    with store.lock:
        store.conn.execute(
            "INSERT INTO recovery_copies(document_id,filename,content_hash,size,reason,created_at)"
            " VALUES(?,?,?,?,?,?)", (doc_id, name, digest, len(data), reason, now_iso()))
        rows = store.conn.execute(
            "SELECT id,filename FROM recovery_copies WHERE document_id=?"
            " ORDER BY id DESC LIMIT -1 OFFSET ?", (doc_id, RECOVERY_KEEP)).fetchall()
        for r in rows:
            store.conn.execute("DELETE FROM recovery_copies WHERE id=?", (r["id"],))
            old = rec_dir / Path(r["filename"]).name
            if old.exists():
                old.unlink()
        store.conn.commit()
    return {"filename": name, "content_hash": digest, "size": len(data)}


_WINDOWS_RESERVED = {"con", "prn", "aux", "nul",
                     *(f"com{i}" for i in range(1, 10)),
                     *(f"lpt{i}" for i in range(1, 10))}
_WINDOWS_BAD_CHARS = set('<>:"|?*')


def _validate_path_component(part: str) -> bool:
    """Windows-safe single path component (the shipped app is Windows)."""
    if not part or part in (".", "..") or part.startswith("."):
        return False
    if part != part.strip() or part.endswith(".") or part.endswith(" "):
        return False
    if any(c in _WINDOWS_BAD_CHARS or ord(c) < 32 for c in part):
        return False
    if part.split(".")[0].strip().lower() in _WINDOWS_RESERVED:
        return False
    return True


def validate_rel_folder(folder: str, exclusions: set[str] | None = None) -> Path:
    folder = (folder or "").strip().replace("\\", "/").strip("/")
    if not folder or folder == ".":
        return Path(".")
    parts = folder.split("/")
    excluded = DEFAULT_EXCLUSIONS | (exclusions or set())
    if any(not _validate_path_component(p) or p in excluded for p in parts):
        raise OpError(400, {"error": "invalid_folder", "folder": folder,
                            "message": "folder must be Windows-safe and not an excluded folder"})
    return Path(*parts)


def validate_filename(filename: str) -> str:
    name = (filename or "").strip()
    if not _validate_path_component(name):
        raise OpError(400, {"error": "invalid_filename", "filename": filename})
    if Path(name).suffix.lower() not in (".md", ".markdown"):
        raise OpError(400, {"error": "invalid_extension",
                            "message": "filename must end with .md or .markdown"})
    return name


def move_exclusive(src: Path, dest: Path) -> None:
    """Move without ever overwriting: hardlink+unlink on the same
    filesystem (fails if dest appeared since the existence check),
    exclusive copy across devices."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dest)
    except FileExistsError:
        raise OpError(409, {"error": "destination_exists", "path": dest.name})
    except OSError:
        # Cross-device or filesystem without hardlinks.
        try:
            with open(src, "rb") as fin, open(dest, "xb") as fout:
                shutil.copyfileobj(fin, fout)
                fout.flush()
                os.fsync(fout.fileno())
        except FileExistsError:
            raise OpError(409, {"error": "destination_exists", "path": dest.name})
    src.unlink()


def _check_content_size(content: str | None) -> None:
    if content is not None and len(content) > MAX_INDEX_BYTES:
        raise OpError(413, {"error": "content_too_large",
                            "message": f"content exceeds {MAX_INDEX_BYTES} characters"})


def _read_capped(path: Path) -> bytes:
    if path.stat().st_size > MAX_INDEX_BYTES:
        raise OpError(413, {"error": "file_too_large_to_edit",
                            "message": "file is larger than the 10MB editing limit; "
                                       "edit it in your external editor"})
    return path.read_bytes()


# ---------- create ----------
def create_document(store: Store, library_id: str, folder: str, filename: str,
                    template: str = "frontmatter", title: str | None = None,
                    content: str | None = None) -> dict:
    lib = store.get_library(library_id)
    if not lib:
        raise OpError(404, {"error": "library_not_found"})
    root = Path(lib["root_path"])
    rel_dir = validate_rel_folder(folder, set(lib["exclusions"]))
    name = validate_filename(filename)
    dest = root / rel_dir / name
    if not is_within(root, dest):
        raise OpError(400, {"error": "path_escapes_root"})
    if dest.exists():
        raise OpError(409, {"error": "file_exists", "rel_path": dest.relative_to(root).as_posix()})
    _check_content_size(content)
    doc_title = title or Path(name).stem.replace("-", " ").replace("_", " ")
    if content is not None:
        text = content
    elif template == "blank":
        text = f"# {doc_title}\n\n"
    else:
        today = date.today().isoformat()
        # safe_dump: a title containing quotes/newlines must not inject YAML.
        front = yaml.safe_dump(
            {"id": str(uuid.uuid4()), "title": doc_title,
             "created": today, "updated": today},
            allow_unicode=True, sort_keys=False)
        text = f"---\n{front}---\n\n# {doc_title}\n\n"
    create_exclusive(dest, text.encode("utf-8"))
    rel = dest.relative_to(root).as_posix()
    store.reconcile_paths(library_id, [str(dest)])
    with store.lock:
        row = store.conn.execute(
            "SELECT id FROM documents WHERE library_id=? AND rel_path=?",
            (library_id, rel)).fetchone()
    audit(store, "create", row["id"] if row else None, {"rel_path": rel, "template": template})
    return store.get_document(row["id"])


# ---------- edit / save ----------
def editor_payload(store: Store, doc_id: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    data = _read_capped(path)
    text, enc, newline = decode_preserving(data)
    return {"document": doc, "content": text, "base_hash": sha256(data),
            "encoding": enc, "newline": "CRLF" if newline == "\r\n" else "LF",
            "mtime": path.stat().st_mtime}


def save_document(store: Store, doc_id: str, content: str, base_hash: str,
                  force: bool = False, save_as_copy: bool = False) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    _check_content_size(content)
    current = _read_capped(path)
    current_hash = sha256(current)
    current_text, enc, newline = decode_preserving(current)

    if save_as_copy:
        stem, ext = path.stem, path.suffix
        n = 1
        dest = path.parent / f"{stem} (copy){ext}"
        while dest.exists():
            n += 1
            dest = path.parent / f"{stem} (copy {n}){ext}"
        create_exclusive(dest, encode_like(content, enc, newline))
        rel = dest.relative_to(Path(lib["root_path"])).as_posix()
        store.reconcile_paths(lib["id"], [str(dest)])
        with store.lock:
            row = store.conn.execute(
                "SELECT id FROM documents WHERE library_id=? AND rel_path=?",
                (lib["id"], rel)).fetchone()
        audit(store, "save_as_copy", doc_id, {"new_rel_path": rel})
        return {"status": "saved_as_copy", "document": store.get_document(row["id"])}

    if current_hash != base_hash and not force:
        audit(store, "save_conflict", doc_id,
              {"base_hash": base_hash, "current_hash": current_hash}, result="conflict")
        raise OpError(409, {
            "error": "external_change_conflict",
            "current_hash": current_hash,
            "current_content": current_text,
            "diff": unified_diff(current_text, content, "on-disk", "your-edit"),
            "options": ["reload", "overwrite", "save_as_copy"],
        })

    recovery = save_recovery(store, doc_id, current, "before_save")
    atomic_write(path, encode_like(content, enc, newline))
    reindex(store, lib, doc_id)
    audit(store, "save", doc_id,
          {"rel_path": doc["rel_path"], "forced": force, "recovery": recovery["filename"]})
    return {"status": "saved", "document": store.get_document(doc_id),
            "base_hash": sha256(path.read_bytes())}


def preview_render(content: str, doc_id: str) -> str:
    _check_content_size(content)
    from .render import render_markdown
    parsed = parse_document(content, "preview.md")
    return render_markdown(parsed.body, doc_id)


# ---------- frontmatter write-back ----------
def _frontmatter_new_text(text: str, values: dict) -> str:
    m = _FRONTMATTER_RE.match(text)
    if m and len(m.group(1)) > 64 * 1024:
        raise OpError(422, {"error": "frontmatter_too_large",
                            "message": "existing frontmatter is too large to rewrite safely"})
    if m:
        try:
            loaded = yaml.load(m.group(1), Loader=_YAML_LOADER)
        except Exception:
            raise OpError(422, {"error": "frontmatter_yaml_error",
                                "message": "existing frontmatter is broken; fix it in the editor first"})
        data = loaded if isinstance(loaded, dict) else {}
        body = text[m.end():]
    else:
        data, body = {}, text
    for key in CLASSIFY_KEYS:
        if key in values and values[key] not in (None, "", []):
            data[key] = values[key]
    dumped = yaml.safe_dump(data, allow_unicode=True, sort_keys=False,
                            default_flow_style=False)
    return f"---\n{dumped}---\n\n{body.lstrip(chr(10))}" if body.strip() else f"---\n{dumped}---\n"


def frontmatter_preview(store: Store, doc_id: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    data = _read_capped(path)
    text, _, _ = decode_preserving(data)
    eff = doc["effective"]
    values = {k: eff[k] for k in CLASSIFY_KEYS if eff.get(k)}
    new_text = _frontmatter_new_text(text, values)
    return {"base_hash": sha256(data), "values": values,
            "diff": unified_diff(text, new_text, "current", "with-frontmatter"),
            "changed": new_text != text}


def frontmatter_apply(store: Store, doc_id: str, base_hash: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    data = _read_capped(path)
    if sha256(data) != base_hash:
        raise OpError(409, {"error": "external_change_conflict",
                            "current_hash": sha256(data),
                            "options": ["reload"]})
    text, enc, newline = decode_preserving(data)
    eff = doc["effective"]
    values = {k: eff[k] for k in CLASSIFY_KEYS if eff.get(k)}
    new_text = _frontmatter_new_text(text, values)
    if new_text == text:
        return {"status": "unchanged", "document": doc}
    save_recovery(store, doc_id, data, "before_frontmatter_writeback")
    atomic_write(path, encode_like(new_text, enc, newline))
    reindex(store, lib, doc_id)
    audit(store, "frontmatter_writeback", doc_id, {"values": values})
    return {"status": "applied", "document": store.get_document(doc_id)}


# ---------- rename / move ----------
def _link_impact(store: Store, doc: dict, lib: dict, dest_lib: dict,
                 dest_rel: str) -> dict:
    with store.lock:
        incoming_rows = store.conn.execute(
            "SELECT l.raw_target, d.id, d.title, d.rel_path, d.library_id FROM links l"
            " JOIN documents d ON d.id=l.document_id"
            " WHERE l.resolved_document_id=? AND d.id!=? AND d.status='active'",
            (doc["id"], doc["id"])).fetchall()
        outgoing_rows = store.conn.execute(
            "SELECT raw_target, resolved_document_id, broken FROM links WHERE document_id=?",
            (doc["id"],)).fetchall()
    incoming = [dict(r) for r in incoming_rows]
    old_dir = Path(doc["rel_path"]).parent
    new_dir = Path(dest_rel).parent
    outgoing = []
    for r in outgoing_rows:
        target = r["raw_target"]
        if "/" not in target and not target.startswith("."):
            continue  # wiki/name links resolve by filename, folder-independent
        old_target = Path(lib["root_path"], old_dir, target)
        new_target = Path(dest_lib["root_path"], new_dir, target)
        if old_target.exists() and not new_target.exists():
            outgoing.append({"raw_target": target, "would_break": True})
    return {"incoming": incoming, "outgoing_would_break": outgoing}


def move_preview(store: Store, doc_id: str, dest_library_id: str,
                 folder: str, filename: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    dest_lib = store.get_library(dest_library_id)
    if not dest_lib:
        raise OpError(404, {"error": "library_not_found"})
    rel_dir = validate_rel_folder(folder, set(dest_lib["exclusions"]))
    name = validate_filename(filename)
    dest_rel = (rel_dir / name).as_posix()
    dest = Path(dest_lib["root_path"]) / dest_rel
    if not is_within(Path(dest_lib["root_path"]), dest):
        raise OpError(400, {"error": "path_escapes_root"})
    return {
        "from": {"library_id": lib["id"], "rel_path": doc["rel_path"]},
        "to": {"library_id": dest_lib["id"], "rel_path": dest_rel},
        "destination_exists": dest.exists() and dest.resolve() != path.resolve(),
        "same_location": dest_lib["id"] == lib["id"] and dest_rel == doc["rel_path"],
        "impact": _link_impact(store, doc, lib, dest_lib, dest_rel),
    }


_MD_LINK_FULL_RE = re.compile(r"(!?\[[^\]\[]{0,500}\]\()([^)\s(\[]{1,1000})((?:\s+\"[^\"]{0,500}\")?\))")
_WIKI_FULL_RE = re.compile(r"(\[\[)([^\]|#\[]{1,500})((?:#[^\]|\[]{0,500})?(?:\|[^\]\[]{0,500})?\]\])")


def _rewrite_links_in_text(text: str, source_dir: Path, old_abs: Path,
                           new_abs: Path, old_name: str, new_name: str) -> str:
    def md_repl(m: re.Match) -> str:
        target = m.group(2).strip("<>")
        if re.match(r"^(https?|mailto|ftp):", target, re.I) or target.startswith("#"):
            return m.group(0)
        target_path = (source_dir / target.split("#")[0]).resolve()
        if target_path != old_abs.resolve():
            return m.group(0)
        rel = os.path.relpath(str(new_abs), str(source_dir)).replace(os.sep, "/")
        frag = "#" + target.split("#", 1)[1] if "#" in target else ""
        return f"{m.group(1)}{rel}{frag}{m.group(3)}"

    text = _MD_LINK_FULL_RE.sub(md_repl, text)
    if Path(old_name).stem != Path(new_name).stem:
        def wiki_repl(m: re.Match) -> str:
            t = m.group(2).strip()
            stem = re.sub(r"\.(md|markdown|mdx)$", "", Path(t).name, flags=re.I)
            if stem.lower() != Path(old_name).stem.lower():
                return m.group(0)
            return f"{m.group(1)}{Path(new_name).stem}{m.group(3)}"
        text = _WIKI_FULL_RE.sub(wiki_repl, text)
    return text


def _rewrite_outgoing(text: str, old_dir: Path, new_dir: Path) -> str:
    def md_repl(m: re.Match) -> str:
        target = m.group(2).strip("<>")
        if re.match(r"^(https?|mailto|ftp):", target, re.I) or target.startswith("#"):
            return m.group(0)
        if "/" not in target and not target.startswith("."):
            return m.group(0)
        abs_target = (old_dir / target.split("#")[0]).resolve()
        if not abs_target.exists():
            return m.group(0)
        rel = os.path.relpath(str(abs_target), str(new_dir)).replace(os.sep, "/")
        frag = "#" + target.split("#", 1)[1] if "#" in target else ""
        return f"{m.group(1)}{rel}{frag}{m.group(3)}"
    return _MD_LINK_FULL_RE.sub(md_repl, text)


def move_document(store: Store, doc_id: str, dest_library_id: str,
                  folder: str, filename: str, update_links: bool = False) -> dict:
    preview = move_preview(store, doc_id, dest_library_id, folder, filename)
    if preview["same_location"]:
        return {"status": "unchanged", "document": store.get_document(doc_id)}
    if preview["destination_exists"]:
        raise OpError(409, {"error": "destination_exists", "to": preview["to"]})
    doc, lib, path = doc_and_path(store, doc_id)
    dest_lib = store.get_library(dest_library_id)
    dest_rel = preview["to"]["rel_path"]
    dest = Path(dest_lib["root_path"]) / dest_rel
    incoming = preview["impact"]["incoming"]
    old_abs, old_name = path, doc["filename"]
    old_dir_abs = path.parent

    if not is_within(Path(dest_lib["root_path"]), dest):
        raise OpError(400, {"error": "path_escapes_root"})
    move_exclusive(path, dest)
    with store.lock:
        store.conn.execute(
            "UPDATE documents SET library_id=?, rel_path=?, filename=? WHERE id=?",
            (dest_lib["id"], dest_rel, dest.name, doc_id))
        store.conn.commit()

    updated_sources = []
    link_update_failures = []
    if update_links:
        # The move itself already succeeded; a link-rewrite failure on
        # one file (undecodable, too large) is reported, not fatal.
        try:
            data = _read_capped(dest)
            text, enc, newline = decode_preserving(data)
            new_text = _rewrite_outgoing(text, old_dir_abs, dest.parent)
            if new_text != text:
                save_recovery(store, doc_id, data, "before_link_update")
                atomic_write(dest, encode_like(new_text, enc, newline))
        except Exception as e:
            link_update_failures.append({"rel_path": dest_rel, "error": str(e)})
        for inc in incoming:
            try:
                src_lib = store.get_library(inc["library_id"])
                if not src_lib:
                    continue
                src_path = Path(src_lib["root_path"], inc["rel_path"])
                if not src_path.is_file() or not is_within(Path(src_lib["root_path"]), src_path):
                    continue
                src_data = _read_capped(src_path)
                src_text, s_enc, s_nl = decode_preserving(src_data)
                new_src = _rewrite_links_in_text(src_text, src_path.parent, old_abs, dest,
                                                 old_name, dest.name)
                if new_src != src_text:
                    save_recovery(store, inc["id"], src_data, "before_link_update")
                    atomic_write(src_path, encode_like(new_src, s_enc, s_nl))
                    updated_sources.append(inc["rel_path"])
                    reindex(store, src_lib, inc["id"])
            except Exception as e:
                link_update_failures.append({"rel_path": inc["rel_path"], "error": str(e)})

    reindex(store, dest_lib, doc_id)
    if lib["id"] != dest_lib["id"]:
        store._resolve_links(lib["id"])
    audit(store, "move", doc_id,
          {"from": preview["from"], "to": preview["to"],
           "update_links": update_links, "updated_sources": updated_sources})
    return {"status": "moved", "document": store.get_document(doc_id),
            "updated_sources": updated_sources,
            "link_update_failures": link_update_failures,
            "impact": preview["impact"]}


# ---------- archive / trash ----------
def archive_document(store: Store, doc_id: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if doc["status"] == "archived":
        return {"status": "already_archived", "document": doc}
    if doc["status"] != "active":
        raise OpError(400, {"error": "not_active",
                            "message": f"only active documents can be archived (status: {doc['status']})"})
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    root = Path(lib["root_path"])
    dest = root / ARCHIVE_DIR / doc["rel_path"]
    if not is_within(root, dest):  # symlinked _archive must not escape
        raise OpError(400, {"error": "path_escapes_root"})
    if dest.exists():
        raise OpError(409, {"error": "destination_exists",
                            "rel_path": dest.relative_to(root).as_posix()})
    move_exclusive(path, dest)
    new_rel = dest.relative_to(root).as_posix()
    with store.lock:
        store.conn.execute(
            "UPDATE documents SET rel_path=?, status='archived', archived_from=? WHERE id=?",
            (new_rel, doc["rel_path"], doc_id))
        store.conn.commit()
    store._resolve_links(lib["id"])
    audit(store, "archive", doc_id, {"from": doc["rel_path"], "to": new_rel})
    return {"status": "archived", "document": store.get_document(doc_id)}


def unarchive_document(store: Store, doc_id: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if doc["status"] != "archived":
        raise OpError(400, {"error": "not_archived"})
    root = Path(lib["root_path"])
    original = doc.get("archived_from") or Path(doc["rel_path"]).name
    dest = root / original
    if not is_within(root, dest):
        raise OpError(400, {"error": "path_escapes_root"})
    if dest.exists():
        raise OpError(409, {"error": "destination_exists", "rel_path": original})
    move_exclusive(path, dest)
    with store.lock:
        store.conn.execute(
            "UPDATE documents SET rel_path=?, status='active', archived_from=NULL WHERE id=?",
            (original, doc_id))
        store.conn.commit()
    reindex(store, lib, doc_id)
    audit(store, "unarchive", doc_id, {"to": original})
    return {"status": "unarchived", "document": store.get_document(doc_id)}


def trash_document(store: Store, doc_id: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if doc["status"] == "trashed":
        raise OpError(400, {"error": "already_trashed"})
    if doc["status"] != "active":
        raise OpError(400, {"error": "not_active",
                            "message": f"only active documents can be trashed (status: {doc['status']}); unarchive first"})
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    root = Path(lib["root_path"])
    trash_rel = f"{TRASH_DIR}/{_safe_id_component(doc_id)}/{Path(doc['filename']).name}"
    dest = root / trash_rel
    if not is_within(root, dest):  # symlinked .pml-trash must not escape
        raise OpError(400, {"error": "path_escapes_root"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise OpError(409, {"error": "destination_exists", "rel_path": trash_rel})
    hasher = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            hasher.update(chunk)
    digest = hasher.hexdigest()
    move_exclusive(path, dest)
    manifest = {"document_id": doc_id, "original_rel_path": doc["rel_path"],
                "library_id": lib["id"], "filename": doc["filename"],
                "content_hash": digest, "trashed_at": now_iso()}
    atomic_write(dest.parent / "manifest.json",
                 json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    with store.lock:
        store.conn.execute(
            "INSERT INTO trash_items(document_id,library_id,original_rel_path,trash_rel_path,"
            "filename,content_hash,trashed_at,status) VALUES(?,?,?,?,?,?,?,'trashed')",
            (doc_id, lib["id"], doc["rel_path"], trash_rel, doc["filename"], digest, now_iso()))
        store.conn.execute(
            "UPDATE documents SET rel_path=?, status='trashed' WHERE id=?", (trash_rel, doc_id))
        store.conn.commit()
    store._resolve_links(lib["id"])
    audit(store, "trash", doc_id, {"from": doc["rel_path"], "to": trash_rel})
    return {"status": "trashed", "document": store.get_document(doc_id)}


def list_trash(store: Store) -> list[dict]:
    with store.lock:
        rows = store.conn.execute(
            "SELECT t.*, d.title FROM trash_items t JOIN documents d ON d.id=t.document_id"
            " WHERE t.status='trashed' ORDER BY t.id DESC LIMIT 500").fetchall()
    return [dict(r) for r in rows]


def list_archived(store: Store) -> list[dict]:
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM documents WHERE status='archived' ORDER BY title LIMIT 500").fetchall()
    return store.doc_dicts(rows)


def restore_trash(store: Store, trash_id: int) -> dict:
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM trash_items WHERE id=? AND status='trashed'", (trash_id,)).fetchone()
    if not row:
        raise OpError(404, {"error": "trash_item_not_found"})
    item = dict(row)
    lib = store.get_library(item["library_id"])
    if not lib:
        raise OpError(404, {"error": "library_not_found",
                            "message": "the library was removed; the file remains in .pml-trash on disk"})
    root = Path(lib["root_path"])
    if Path(item["trash_rel_path"]).parts[:1] != (TRASH_DIR,) \
            or len(Path(item["trash_rel_path"]).parts) < 3:
        raise OpError(400, {"error": "invalid_trash_path"})
    src = root / item["trash_rel_path"]
    dest = root / item["original_rel_path"]
    if not is_within(root, dest) or not is_within(root, src):
        raise OpError(400, {"error": "path_escapes_root"})
    if not src.is_file():
        raise OpError(404, {"error": "trash_file_missing"})
    if dest.exists():
        raise OpError(409, {"error": "destination_exists",
                            "rel_path": item["original_rel_path"],
                            "message": "original location is occupied; resolve it first"})
    move_exclusive(src, dest)
    manifest = src.parent / "manifest.json"
    if manifest.exists():
        manifest.unlink()
    try:
        src.parent.rmdir()
    except OSError:
        pass
    with store.lock:
        store.conn.execute("UPDATE trash_items SET status='restored' WHERE id=?", (trash_id,))
        store.conn.execute(
            "UPDATE documents SET rel_path=?, status='active' WHERE id=?",
            (item["original_rel_path"], item["document_id"]))
        store.conn.commit()
    reindex(store, lib, item["document_id"])
    audit(store, "trash_restore", item["document_id"], {"to": item["original_rel_path"]})
    return {"status": "restored", "document": store.get_document(item["document_id"])}


def permanent_delete(store: Store, trash_id: int, confirm: bool) -> dict:
    if not confirm:
        raise OpError(400, {"error": "confirmation_required",
                            "message": "permanent deletion requires explicit confirmation"})
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM trash_items WHERE id=? AND status='trashed'", (trash_id,)).fetchone()
    if not row:
        raise OpError(404, {"error": "trash_item_not_found"})
    item = dict(row)
    lib = store.get_library(item["library_id"])
    if not lib:
        raise OpError(404, {"error": "library_not_found"})
    root = Path(lib["root_path"])
    if Path(item["trash_rel_path"]).parts[:1] != (TRASH_DIR,) \
            or len(Path(item["trash_rel_path"]).parts) < 3:
        raise OpError(400, {"error": "invalid_trash_path"})
    src = root / item["trash_rel_path"]
    if not is_within(root, src):
        raise OpError(400, {"error": "path_escapes_root"})
    if src.exists():
        src.unlink()
    manifest = src.parent / "manifest.json"
    if manifest.exists():
        manifest.unlink()
    try:
        src.parent.rmdir()
    except OSError:
        pass
    store.purge_document_refs([item["document_id"]])
    with store.lock:
        store.conn.execute("UPDATE trash_items SET status='deleted' WHERE id=?", (trash_id,))
        store.conn.execute("DELETE FROM documents WHERE id=?", (item["document_id"],))
        store.conn.commit()
    audit(store, "permanent_delete", item["document_id"],
          {"original_rel_path": item["original_rel_path"]})
    return {"status": "permanently_deleted"}


# ---------- history ----------
def list_history(store: Store, doc_id: str) -> list[dict]:
    doc_and_path(store, doc_id)
    with store.lock:
        rows = store.conn.execute(
            "SELECT id,filename,content_hash,size,reason,created_at FROM recovery_copies"
            " WHERE document_id=? ORDER BY id DESC", (doc_id,)).fetchall()
    return [dict(r) for r in rows]


def history_diff(store: Store, doc_id: str, copy_id: int) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM recovery_copies WHERE id=? AND document_id=?",
            (copy_id, doc_id)).fetchone()
    if not row:
        raise OpError(404, {"error": "recovery_copy_not_found"})
    copy_path = store.db_path.parent / "recovery" / _safe_id_component(doc_id) / Path(row["filename"]).name
    if not copy_path.is_file():
        raise OpError(404, {"error": "recovery_file_missing"})
    old_text, _, _ = decode_preserving(_read_capped(copy_path))
    current_text = decode_preserving(_read_capped(path))[0] if path.is_file() else ""
    return {"copy": dict(row), "content": old_text,
            "diff": unified_diff(old_text, current_text, "recovery-copy", "current")}


def history_restore(store: Store, doc_id: str, copy_id: int, base_hash: str) -> dict:
    doc, lib, path = doc_and_path(store, doc_id)
    if not path.is_file():
        raise OpError(404, {"error": "file_missing"})
    current = _read_capped(path)
    if sha256(current) != base_hash:
        raise OpError(409, {"error": "external_change_conflict",
                            "current_hash": sha256(current), "options": ["reload"]})
    with store.lock:
        row = store.conn.execute(
            "SELECT * FROM recovery_copies WHERE id=? AND document_id=?",
            (copy_id, doc_id)).fetchone()
    if not row:
        raise OpError(404, {"error": "recovery_copy_not_found"})
    copy_path = store.db_path.parent / "recovery" / _safe_id_component(doc_id) / Path(row["filename"]).name
    if not copy_path.is_file():
        raise OpError(404, {"error": "recovery_file_missing"})
    save_recovery(store, doc_id, current, "before_history_restore")
    atomic_write(path, _read_capped(copy_path))
    reindex(store, lib, doc_id)
    audit(store, "history_restore", doc_id, {"copy_id": copy_id})
    return {"status": "restored", "document": store.get_document(doc_id),
            "base_hash": sha256(path.read_bytes())}
