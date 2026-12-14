# Personal Markdown Library — کتابخانه‌ی شخصی اسناد

Local-first Markdown library: a discovery and governance layer over scattered
Markdown folders. Files stay where they are; SQLite + FTS5 is only a rebuildable
registry/search index. Persian/English explainable search, inbox classification,
duplicate/missing/broken-link reports, dashboard upload/import, (v0.2) safe
in-app editing and document management, (v0.3) deep classification, and
(v1.0) backup/restore, first-run wizard, installer and diagnostics:
customizable taxonomies, purpose/intent/task/platform dimensions,
rule-based classification suggestions with reasons, richer fa/en intent
detection that shapes retrieval, explained related-document graph and a
fa/en synonym dictionary — all offline, no account, no mandatory AI.
Suggestions are local rules, not ML and not an external AI service.

کتابخانه‌ی محلی اسناد مارک‌داون: فایل‌ها سر جایشان می‌مانند، جستجوی فارسی/انگلیسی
با دلیل تطابق، صندوق ورودی طبقه‌بندی، گزارش تکراری و گمشده و لینک شکسته،
بارگذاری از داشبورد — کاملاً آفلاین و بدون حساب کاربری.

Design: magical night-library hall (inspired-by, original assets), Persian RTL
default + English, parchment light theme. Governing decisions: `DECISIONS.md`.

**Adding files is one action** (v1.0.2): the "افزودن فایل جدید / Add a new
file" card sits directly under the dashboard search box — drop MD files or
click to pick; they are added and searchable immediately, no folder
registration, form or classification required (a managed library is created
automatically; classification stays optional in the inbox). The sidebar
"قفسه‌ی امروز / Today's shelf" shows real documents (opened/added/edited
today, favorites, inbox) as clickable book spines. Every local-path field
has a Browse button for the native Windows folder picker.

**Delivery (standing rule):** every correction/update ships as ONE complete
bundle zip (`personal-markdown-library-v<version>-bundle.zip`) containing
the ready zero-dependency Windows exe at top level, README-START, the
installer, and `source/` with the full source, docs and audit report —
plus the GitHub Release assets.

## Run (development, Linux/macOS/Windows)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
cd frontend && npm ci && npm run build && cd ..
.venv/bin/python -m backend.app                  # opens http://127.0.0.1:8766/
```

Frontend dev mode (hot reload, API proxied to :8766):

```bash
PML_DEV=1 .venv/bin/python -m backend.app --no-browser   # terminal 1 (PML_DEV enables the dev token endpoint)
cd frontend && npm run dev                       # terminal 2 -> http://127.0.0.1:5173
```

Environment overrides: `PML_DATA_DIR`, `PML_PORT`, `PML_NO_BROWSER=1`,
`PML_RECONCILE_INTERVAL` (seconds), `PML_FRONTEND_DIST`.

App data (database, settings, instance lock) lives in the platform app-data
directory — Windows `%LOCALAPPDATA%\PersonalMarkdownLibrary`, macOS
`~/Library/Application Support/PersonalMarkdownLibrary`, Linux
`~/.local/share/personal-markdown-library` — separate from your documents.

## Windows executable (zero-dependency for the end user)

PyInstaller cannot cross-compile, so build on Windows or via GitHub Actions
(`.github/workflows/windows-build.yml`, `windows-latest` runner):

```powershell
.\build-windows.ps1              # one-folder build (recommended)
.\build-windows.ps1 -OneFile     # single exe
.\build-windows.ps1 -Installer   # one-folder + Inno Setup installer
```

macOS/Linux: run from source as above (the launcher binds 127.0.0.1,
opens the browser, and keeps data in the platform app-data directory).
See `docs/USER-GUIDE.en.md` / `docs/USER-GUIDE.fa.md`.

The end user double-clicks the exe: no Python, no Node, no internet. It binds
127.0.0.1:8766 (free-port fallback), opens the dashboard in the default
browser, and is single-instance. One-folder is recommended: single-file
self-extracts to temp on every launch and draws more antivirus false
positives. Final choice after real Windows/AV testing.

## Backup, installer & release (v1.0)

- Manual + scheduled local backups (while the app runs) with retention
  for scheduled backups only; timestamped snapshots with a SHA-256
  manifest, optional full-document copy with size estimate first, hash
  verification on demand, configurable destination.
- Restore always previews first; app-state restore takes an automatic
  safety snapshot; document restore never overwrites silently
  (skip / restore-as-copy / explicit overwrite), verifies hashes and
  reindexes afterwards.
- First-run wizard (language/theme, first folder or upload, managed
  folder, backup opt-in), skippable and resumable from Settings.
- Windows installer: `installer.iss` (Inno Setup, per-user, no admin,
  Start Menu + optional desktop shortcut + optional autostart,
  uninstall keeps app data unless explicitly removed; documents are
  never touched). Build with `.\build-windows.ps1 -Installer` when Inno
  Setup is present. Original magical-library icon in `assets/`
  (regenerate with `scripts/make_icon.py`).
- Tray icon via optional pystray/Pillow (guarded; absence degrades
  gracefully), autostart toggle via the Windows HKCU Run key.
- Local-only diagnostics: structured error log, diagnostics page (DB
  integrity, index consistency, recent errors) and a scrubbed export
  zip. No telemetry ever.
- User guides: `docs/USER-GUIDE.fa.md`, `docs/USER-GUIDE.en.md`.

## Deep classification & intent (v0.3)

- Taxonomy manager in Settings (domain/type/purpose/intent/task/tools/
  platforms/status): add, rename (DB classifications follow, files
  untouched), merge, delete with reassignment for in-use terms.
- Documents carry purpose, intents, tasks and platforms alongside
  type/domain/tags/tools/status — DB-first, source-tracked, parsed from
  frontmatter and included in the frontmatter write-back diff flow.
- Inbox and document pages show rule-based suggestions with confidence
  and fa/en reasons; accept/reject is explicit and rejections are
  remembered per document. Nothing is classified silently.
- Search intent (fa/en) is detected with entities, can be overridden,
  and shapes results: prompt boost, extracted filters, compare groups,
  related expansion. Browse shelves drill down by category/topic/task.
- Synonyms (fa/en, editable in Settings) expand search symmetrically.

## Safe management & editing (v0.2)

- Create documents from the dashboard (root + folder + filename, blank or
  frontmatter template); never overwrites an existing file.
- CodeMirror 6 editor (bundled offline, lazy-loaded) with live sanitized
  preview, dirty state, Ctrl+S, unsaved-changes guard, Persian RTL + English.
- Safe save: external-change detection by hash with a structured conflict
  (unified diff; reload / explicit overwrite / save-as-copy), atomic writes
  (temp file + fsync + replace), encoding/BOM and CRLF/LF preservation, a
  bounded recovery copy of the previous version in app-data before every
  overwrite, transactional index update after save.
- Frontmatter write-back of the DB classification only as an explicit action
  with diff preview; unknown frontmatter fields and the body are preserved.
- Rename/move with link-impact preview (incoming links, outgoing links that
  would break) and optional approved link rewriting; identity preserved.
- Archive to `_archive/`, recoverable trash in `.pml-trash/` with manifest,
  restore (conflict-safe), permanent delete only from trash with explicit
  confirmation. Version history with diff and conflict-checked restore.
- Every file operation is audit-logged (health page + `/api/v1/audit-log`).

## Security model

Binds 127.0.0.1 only. Exact Host allowlist, exact Origin check, per-run token
in a custom header for state-changing requests, CSP, no wildcard CORS, path
traversal + symlink-escape protection, file operations restricted to
registered roots, remote images blocked in preview, raw HTML escaped,
open-in-editor without a shell. Uploads are extension/size validated, never
silently overwrite, and are hash-checked for duplicates.

## Tests & benchmark

```bash
.venv/bin/pip install pytest==8.3.4 httpx==0.28.1
.venv/bin/python -m pytest backend/tests -q
cd frontend && npm test && npm run build
.venv/bin/python scripts/benchmark.py 2000
```

## Known deviations / pending (honest list)

- SQLAlchemy/Alembic from the original spec are not used; the backend uses
  stdlib `sqlite3` with a versioned schema (`PRAGMA user_version`) to keep the
  frozen exe small and dependency-light. FTS5/trigram are raw SQL either way.
- Tray icon and autostart are guarded optional extras (pystray/Pillow,
  Windows Run key) and are untested on real Windows; dashboard shutdown
  always works.
- Windows exe/installer built and smoke-tested on a GitHub Actions
  Windows runner at the §11 launch gate (14 Dec 2026): private repo
  Beig-Rules/Personal-Markdown-Library, Release v1.0.1 with
  single-file exe + installer + SHA256SUMS.txt. The exe is unsigned,
  so SmartScreen may warn on first run.
- Semantic search/AI is v2 (see DECISIONS.md §8).

## License

Not decided yet (decided before public distribution, per DECISIONS.md §9/§11).
Third-party components and their licences: see `THIRD_PARTY_NOTICES.md`
(Vazirmatn font under SIL OFL-1.1, React/CodeMirror MIT, pystray LGPL-3.0
optional tray extra, PyInstaller GPL with bootloader exception).
