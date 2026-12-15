# 📚 Personal Markdown Library

**A local-first library for your scattered Markdown files — explainable Persian/English search, zero account, zero cloud.**

[![Latest release](https://img.shields.io/github/v/release/Beig-Rules/Personal-Markdown-Library)](https://github.com/Beig-Rules/Personal-Markdown-Library/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/Beig-Rules/Personal-Markdown-Library?style=social)](https://github.com/Beig-Rules/Personal-Markdown-Library)

![Dashboard](docs/screenshot-dashboard.png)

Your Markdown files stay exactly where they are. Personal Markdown Library adds
a discovery and governance layer on top: a rebuildable SQLite + FTS5 index,
search that explains *why* each document matched, inbox classification with
reasons, duplicate / missing / broken-link reports, safe in-app editing,
backup & restore, and a browser extension that injects a document into any
web chat. Persian RTL and English, fully offline, no account, no mandatory AI —
suggestions are local rules with visible reasons, not a black box.

## ⬇️ Download (Windows)

Grab the ready-to-run build from the
[latest release](https://github.com/Beig-Rules/Personal-Markdown-Library/releases/latest):
`PersonalMarkdownLibrary.exe` (zero-dependency) or the installer.
The exe is unsigned, so SmartScreen may ask once: **More info → Run anyway**
(SHA-256 sums are published with every release).

## ✨ Highlights

- 🔍 **Explainable fa/en search** — every result shows why it matched
- 🗂️ **Files stay put** — multi-root registry over your existing folders
- 📥 **Inbox classification** — rule-based suggestions with reasons, you decide
- 🩺 **Library health** — duplicates, missing files, broken links
- ✏️ **Safe editing** — in-app editor, backup & restore, first-run wizard
- 🧩 **Browser extension** — inject a document into any web chat in one click
- 🌙 **Magical night-library theme** — Persian RTL default + English, light theme included

---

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
has a Browse button for the native Windows folder picker. Every
classification field is a dropdown fed by taxonomy terms (suggestions
highlighted ✨, new terms created on save), and all dropdowns are custom
themed components readable in both themes.

**Inject into a browser tab** (v1.0.3): the document page's «اینجکت به
تب مرورگر» button opens a panel that mints a short-lived code for the
companion MV3 extension in `browser-extension/` (load-unpacked once).
The extension lists your open tabs and injects the chosen document into
a file-upload field or an AI chat composer (ChatGPT/Claude/Gemini/
generic), never auto-submitting. Local only; the code grants access to
that one document for 10 minutes. Copy/download fallbacks need no
extension. See `browser-extension/README.md`.

**Delivery (standing rule):** every correction/update ships as ONE complete
bundle zip (`personal-markdown-library-v<version>-bundle.zip`) that extracts
into its own versioned folder (`PersonalMarkdownLibrary-v<version>/`)
containing the ready zero-dependency Windows exe at that folder's top
level, README-START, the installer, SHA256SUMS, and `source/` with the
full source, docs and audit report — plus the GitHub Release assets. The
versioned folder means extracting beside a previous (possibly still
running) version never overwrites a locked exe (v1.0.3 hotfix).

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

## Code signing & SmartScreen (honest status)

The exe/installer are currently **unsigned**, so Windows SmartScreen
shows "Windows protected your PC / unrecognized app" on first run.
That is a reputation prompt for a new unsigned app, not a virus
detection. There is **no licence file that can be embedded in code**
to remove it, and a **self-signed certificate does not help** —
SmartScreen trust comes only from an Authenticode code-signing
certificate issued to a verified identity. We deliberately do not
fake-sign or self-sign releases.

What is already in place:

- Windows version-resource metadata on the exe (CompanyName,
  FileDescription, ProductName, FileVersion/ProductVersion,
  OriginalFilename, LegalCopyright — via the PyInstaller spec) and on
  the installer (Inno Setup `VersionInfo*`), so the binaries carry
  proper identity info.
- A CI signing pipeline (`scripts/sign-windows.ps1`, wired into the
  Windows workflow for the one-folder exe, installer and single-file
  exe, timestamped SHA-256) that activates **only** when these GitHub
  Actions secrets are configured, and otherwise logs a clear skip:
  - `WINDOWS_CERT_PFX_BASE64` — base64 of the `.pfx` certificate
  - `WINDOWS_CERT_PASSWORD` — the `.pfx` password

Certificate options (purchase + identity validation are the owner's
step; prices/eligibility change, verify before buying):

- **Microsoft Azure Artifact Signing** (formerly Trusted Signing):
  Microsoft-managed, subscription-priced, identity validation by
  Microsoft; signed binaries get SmartScreen reputation quickly.
  Requires an Azure account and eligibility (region/organization
  rules apply). Integration uses Microsoft's signing action instead
  of a `.pfx` secret.
- **OV (Organization Validation) certificate** from a public CA:
  cheaper, identity-validated; SmartScreen reputation builds up over
  downloads/time, so early users may still see the warning.
- **EV (Extended Validation) certificate**: stricter validation,
  usually hardware-token/cloud-HSM backed; historically grants
  immediate SmartScreen reputation.

Until a real certificate is configured, first-run guidance is in
README-START (More info → Run anyway) with SHA-256 verification
against `SHA256SUMS.txt` before running.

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
  Windows runner on every release (private repo
  Beig-Rules/Personal-Markdown-Library; latest Release carries the
  single-file exe + installer + extension zip + SHA256SUMS.txt).
  v1.0.5 is the full final audit release — see AUDIT-REPORT.md. The exe is unsigned,
  so SmartScreen warns on first run — see "Code signing &
  SmartScreen" above; the warning remains until a real Authenticode
  certificate is purchased and configured in CI secrets.
- Semantic search/AI is v2 (see DECISIONS.md §8).

## License

MIT — see `LICENSE`.
Third-party components and their licences: see `THIRD_PARTY_NOTICES.md`
(Vazirmatn font under SIL OFL-1.1, React/CodeMirror MIT, pystray LGPL-3.0
optional tray extra, PyInstaller GPL with bootloader exception).

---

© 2026 [Beig-Rules](https://github.com/Beig-Rules) — follow for more Persian/RTL and local-first tools ⭐

ساخته‌شده توسط [Beig-Rules](https://github.com/Beig-Rules) — برای ابزارهای فارسی/راست‌به‌چپ و آفلاین بیشتر دنبالم کنید ⭐
