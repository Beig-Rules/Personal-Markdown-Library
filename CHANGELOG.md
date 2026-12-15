# Changelog

## 1.0.7 — Inject panel redesign: two clean states + typography polish

User feedback: the Inject panel was a cluttered wall of text with
terrible UX. Rebuilt to the approved plan:

- **Not installed**: one small card, one sentence, three short steps
  with buttons (download extension → open extensions page, Developer
  mode + Load unpacked → select folder, copy-path helper). Installs
  on the user's SAME Chrome; the dashboard detects activation live
  and flips state without a reload. No separate window/profile in
  the primary flow.
- **Active**: ONE row — tab dropdown listing this Chrome's open tabs
  + Inject button. New extension bridge (bridge.js content script on
  127.0.0.1 ↔ background.js service worker): dashboard requests the
  tab list, user picks a tab, document payload goes through the
  bridge and is injected into that tab's file-upload field or AI
  chat box. Inject code and all intermediate steps are hidden;
  never auto-sends. First inject per site opens a one-button
  «اجازه و اینجکت» permission page (Chrome prompts need an extension
  page click). Copy/prompt/download + separate-window fallback live
  only in a small «راه‌های دیگر» menu; popup code flow remains as
  extension-internal fallback.
- `open-extensions-page` now opens chrome://extensions in the
  user's own Chrome (no dedicated profile flags).
- **Typography/polish**: Vazirmatn 400/500/700/800/900 bundled and
  applied consistently (headings 900/800, buttons 800, body 400,
  no letter-spacing on Persian script, tabular numbers); Vazirmatn
  woff2 now ships inside the extension so popup/permission pages
  render it too. Button/card hover, focus and shadow polish;
  magical-library theme and AA contrast kept.

## 1.0.6 — audit-medium fixes: token on every API route, crafted-ID paths

The full backend audit report (86 routes enumerated) landed after
v1.0.5 shipped and carried two medium findings; both are fixed here
so the delivered file is the fully audited one.

- **Token on every /api/* route, reads included.** Previously only
  state-changing routes required the session token and the token was
  injected into served HTML, so any local process could read document
  contents or extract the token. Now the launcher passes the token in
  the URL fragment (`#token=...`, never sent to the server, never in
  HTML); the dashboard stores it in sessionStorage and strips it from
  the address bar. Exemptions are capability/status only: health
  probe, short-lived inject code fetch, extension announce. A tab
  opened without the token shows clear fa/en guidance to re-run the
  exe. Desktop shortcut launches the exe with --chrome (never a URL,
  so no rotating token is baked into a shortcut file). CI smoke tests
  assert the token is absent from HTML and unauthenticated reads 403.
- **Crafted-DB IDs cannot become path components** in backup document
  copies (sanitized component + containment check) or trash
  (sanitized component + basename filename), matching the existing
  recovery-copy invariant.
- **Performance**: dimension-filtered document lists prefilter via
  doc_meta EXISTS before materialising; health report uses batched
  metadata; suggestion engine caps section text in SQL.
- Tests: backend 140 (3 new), frontend 14; live walkthrough with
  fragment bootstrap: dashboard loads, fragment stripped, no-token
  guidance shown, zero console errors.

## 1.0.5 — full final audit: functions, callbacks, syntax, page speed, pipelines, dependencies

User instruction (14 Dec 2026): before final delivery, audit everything
and ensure 100% correctness — all functions, all callbacks, all syntax
and cleanliness, loading speed of all pages, all pipelines and all
dependencies. Full evidence in AUDIT-REPORT.md (v1.0.5 section).

- **Wrong-document risk fixed**: document page (classify form + Inject
  panel) is now keyed by document id; unsaved edits or a minted inject
  code can no longer carry over to a related document.
- **Search correctness**: manual intent override survives typing and
  filter changes; stale search responses can no longer overwrite newer
  results; active filter values stay visible in their dropdowns.
- **Backup page**: toggling include-documents no longer wipes unsaved
  backup settings; restore choices reset per backup preview.
- **Extension**: never attaches a .md to image-only/disabled file
  inputs (chat box is used instead); editing inject code/port
  invalidates the fetched document; tab-list failures are visible.
- **Page speed**: documents list paginates in SQL (90ms -> ~15ms median
  at 2,000 docs), today-shelf uses a SQL prefilter instead of scanning
  every document, dashboard recent/viewed use batched metadata, new
  indexes (status+mtime, status+classification, doc_meta key+value),
  archive/trash lists capped.
- **Cleanliness**: ruff gate (F/E9/I) added and clean across backend,
  scripts and tests; unused imports and a duplicated normalization key
  removed; frontend typecheck/tests/build clean; extension JS syntax
  checked; zero console errors in the full page walkthrough.
- **Pipelines hardened**: workflow concurrency serialization, 40-min
  timeout, pip/npm caches keyed on lockfiles, Chocolatey Inno Setup
  install retries; no unpinned pip self-upgrade in the local build.
- **Dependencies**: pip-audit clean; npm audit endpoint is policy-
  blocked in this environment (stated honestly); package-lock root
  version corrected to match package.json (was stale at 1.0.3);
  version consistency across config/package/lock/manifest/installer/
  pyproject is now test-enforced. Stable deps deliberately not churned
  (React 18, Vite 6 lines are current within their majors and clean).
- Tests: backend 137, frontend 14 (see AUDIT-REPORT for exact counts
  at ship time).

## 1.0.4 — hotfix: decided suggestions never reappear; Inject activation guaranteed

User reports (14 Dec 2026): accepted classification suggestions were
shown again after saving; the dropdown section should come first; and
the Inject extension never came up for installation / injection into
other tabs did not work.

- **Suggestions bug root cause**: the classify form held stale state,
  so «طبقه‌بندی و ذخیره» (replace save) wiped the accepted user
  classification, and `suggestions_for` only filtered *rejected*
  feedback — accepted suggestions regenerated. Fixes: accepted AND
  rejected decisions filter permanently (survive restart + index
  rebuild), form saves record accepted decisions for saved suggested
  values, and the form merge-syncs newly accepted values into the
  dropdowns so saving can no longer wipe them.
- **«پذیرفتن همه» / «رد کردن همه»** (accept-all / reject-all) with the
  same permanent persistence, plus a clear fa/en guidance line at the
  top of the classification area explaining what suggestions do.
- **Layout priority**: dropdown classification section first,
  suggestions underneath — inbox and document page (screenshot QA
  fa/en, night/parchment).
- **Inject activation root cause**: `--load-extension` into the
  user's main Chrome profile is silently ignored while Chrome is
  already running (the normal case). Automatic mode now launches a
  dedicated library Chrome window (`--user-data-dir=<app-data>/
  chrome-profile` + `--load-extension`), which always loads the
  extension regardless of the main Chrome; dashboard status is live,
  failures are visible with retry. Desktop shortcut and installer
  shortcut use the same guaranteed path. Verified end-to-end in
  headless Chromium: extension announce/status, popup code fetch +
  tab listing, chat-box insertion, file-input attach (also fixed a
  contenteditable verification false-negative).
- **Manual mode fallback**: standalone
  `PersonalMarkdownLibrary-Extension-v1.0.4.zip` (manifest.json at
  zip root) at the bundle top level and as a Release asset; panel
  surfaces step-by-step manual install (extract → chrome://extensions
  → Developer mode → Load unpacked) with «باز کردن صفحه‌ی افزونه‌های
  کروم» and «کپی مسیر پوشه‌ی افزونه» helper buttons when automatic
  activation fails or stays inactive.

## 1.0.3 — hotfix: update extraction can no longer hit a locked exe

User report (14 Dec 2026): extracting the v1.0.2 bundle over the
previous extraction failed in WinRAR — "Cannot create
…\PersonalMarkdownLibrary.exe: The process cannot access the file
because it is being used by another process" — because the old exe
was still running and Windows locks a running exe. The bundle itself
was intact. Fixes so this cannot bite again:

- **Versioned bundle folder**: the bundle zip now extracts into
  `PersonalMarkdownLibrary-v1.0.3/` (exe at that folder's top level,
  plus installer, README-START, SHA256SUMS, `source/`). Extracting
  beside any previous version never overwrites a running exe.
- **Single-instance clarity**: launching the exe while an instance is
  already running opens the existing dashboard with a fa/en banner.
  If the running version differs from the launched one, the banner
  says so and offers the shutdown button, instead of silently
  opening the old version. No second server is started.
- **Obvious shutdown**: a labelled «بستن برنامه / Shut down app»
  button in the dashboard top bar (with confirmation), plus guidance
  text in Settings explaining closing the tab is not enough and to
  shut down before updating.
- **Installer**: Inno Setup `CloseApplications` (Restart Manager)
  gracefully closes a running instance during install/upgrade
  instead of failing on the locked exe.
- **README-START + user guides**: explicit update steps — shut down
  the running app, extract (own versioned folder), run the new exe;
  data in `%LOCALAPPDATA%` is preserved across versions; the old
  folder can be deleted afterwards.
- `scripts/make_bundle.py` builds the bundle/source/windows zips
  reproducibly with the versioned-folder structure.
- **SmartScreen honesty**: the exe is unsigned, so "Windows
  protected your PC" appears on first run. No embedded licence can
  remove it and self-signing does not help; only an Authenticode
  certificate issued to a verified identity does. Added everything
  legitimately possible now: Windows version-resource metadata on
  exe + installer, a CI signing pipeline (`scripts/sign-windows.ps1`)
  that signs (timestamped) only when `WINDOWS_CERT_PFX_BASE64` /
  `WINDOWS_CERT_PASSWORD` secrets are configured and otherwise skips
  with a clear log line, certificate options documented in README
  (Azure Artifact Signing / OV / EV), and step-by-step first-run
  guidance with SHA-256 verification in README-START. The warning
  remains until a real certificate is purchased/configured.
- **Classification dropdowns**: every classification field is now a
  dropdown above the «طبقه‌بندی و ذخیره» button, in inbox and on the
  document page — single-select for type/domain/status/project/
  purpose, multi-select chips for tags/tools/intents/tasks/platforms,
  all populated from taxonomy terms (project/tags became taxonomy
  dimensions; in-use values surface automatically), current values
  preselected, suggestion-engine recommendations highlighted ✨ and
  listed first, «+ افزودن گزینه‌ی تازه…» creates a new taxonomy term
  on save, empty selection is never an error.
- **Readable dropdowns everywhere**: all native `<select>` elements
  (search filters, intent override, classification, settings,
  create/move dialogs, restore policy, taxonomy merge) were replaced
  by a custom themed dropdown with WCAG AA contrast in night and
  parchment themes (the native popup rendered light-grey with pale
  cream text), keyboard support, flip-up near the viewport bottom,
  and `color-scheme` per theme. Screenshot QA: open dropdowns in
  fa/en, both themes, zero horizontal overflow.
- **Inject into browser tab**: document page «اینجکت به تب مرورگر»
  button + panel with fa/en steps; companion MV3 extension in the
  bundle (`browser-extension/`, load-unpacked) lists open tabs and
  injects the chosen document into a file-upload field (attached as
  a File) or an AI chat composer (ChatGPT/Claude/Gemini/generic,
  proper input events), never auto-submitting. Auth is a short-lived
  (10 min) code granting read access to the one selected document;
  the main session token is never shared. Fallbacks without the
  extension: copy Markdown, copy as ready prompt, download .md.
  Extension zip also downloadable from the panel
  (`GET /api/v1/extension.zip`). One-click Chrome activation:
  launching the exe prepares the extension in app-data (versioned);
  «فعال‌سازی افزونه در کروم» in the Inject panel and Settings
  launches the user's Chrome with `--load-extension` (argv only,
  Chrome detected via registry/App Paths/common locations) and
  creates a desktop shortcut; the installer adds a
  «Personal Markdown Library — Chrome» shortcut (exe `--chrome`).
  Chrome blocks silent permanent extension installs for normal
  users, so no policy keys are written and Chrome is never made
  "managed"; the panel shows real active/not-active status via the
  extension's announce content script, and manual load-unpacked
  remains a documented fallback.

## 1.0.2 — correction #1: one-action add, UI order, copy, today's shelf, bundle

User correction #1 (14 Dec 2026): adding a file showed the raw English
error "term value must be 1-80 characters". Root cause: adding a file
required a pre-registered library; with none registered the UI bounced
the user to Settings, where the only "افزودن" (Add) button belonged to
the taxonomy manager and submitted an empty term. Fixes:

- **One-action add**: the dashboard has a compact "افزودن فایل جدید /
  Add a new file" card directly under the search box (first viewport,
  no scroll; also on All Documents). Drag-and-drop or click, multi-file,
  instant count feedback, documents appear immediately. No library,
  form or classification required: uploads go to an auto-created
  managed library (`app-data/library/_library-inbox`); classification
  stays optional later in the inbox. `POST /api/v1/imports` and
  create-document no longer require `library_id`.
- **Empty optional fields** are never sent as taxonomy terms (UI guards
  + disabled empty submits) and the backend ignores empty/whitespace
  classification values. All user-facing errors are mapped to friendly
  fa/en messages; raw English validation strings never show in fa mode.
- **Register folder** is one click (Windows picker → register + scan);
  manual path is secondary. Every local-path input (register folder,
  backup destination, create/move folder, wizard) has a Browse button
  opening the native folder picker.
- **UI order pass**: inline SVG icon set replaces emoji icons, aligned
  icon+label pairs, consistent spacing scale, logical RTL/LTR
  properties, parchment-theme contrast fixes, book-card text clear of
  the spine, toast centering in both directions, `all:unset`
  box-sizing fix that had inflated every button. Screenshot QA of
  every page (fa/en, night/parchment, 700/1280/1920 widths, short
  viewport) in `qa-screenshots/` (not in the source zip).
- **Copywriting pass**: dashboard title is now «دنبال کدام MD
  می‌گردی؟» / "Which MD are you looking for?"; guidance texts across
  inbox, shelves, health, backup, trash, wizard, settings and the
  user guides now say what this is, what to do now and what happens
  next, step by step.
- **قفسه‌ی امروز (Today's shelf)** is real: opened/added/edited today,
  favorites and inbox items (capped), via `GET /api/v1/today-shelf`;
  each spine is a document (colour/height encode type), hover/focus
  shows title + reason, click opens it, "+N" leads to the full list,
  empty state guides to adding a file. Refreshes after add/open/edit/
  classify/trash through the dashboard payload.
- **Interconnection audit**: search page always re-runs on entry (no
  stale results after add/remove/register/restore); permanent delete
  and library removal purge favorites/views/feedback/FTS rows (no
  orphans; diagnostics now counts orphan FTS/favorites); integration
  tests exercise add→search/inbox/shelves/counts, trash→restore→
  permanent, archive, move+link rewrite, taxonomy rename/delete,
  synonym add/delete, register/unregister, backup chain, and token
  guard on every state-changing route (enumerated).
- **Final bundle (standing rule)**: every correction ships as ONE
  complete bundle zip with the ready Windows exe at top level,
  README-START, installer, and `source/` with the full source, docs
  and audit report. GitHub Release assets remain as before.
- Tests: backend 107 passed (91 prior + 16 new), frontend 10 passed
  (6 prior + 4 new), typecheck + production build green, live UI
  smoke (add via card → shelf → open → search → inbox) verified.

## 1.0.1 — §11 final audit fixes + private launch

- Security: fenced-code language whitelist (was stored XSS via attribute
  injection in preview); CSP `script-src` nonce instead of
  `'unsafe-inline'`; `/api/v1/session` dev-only (`PML_DEV=1`); scripted
  SVG assets served with sandbox CSP; symlinked managed/archive/trash
  folders cannot escape the library root; create-document title can no
  longer inject YAML frontmatter; bounded render/parser regexes and
  YAML alias-bomb caps (crafted documents could hang scan/preview).
- Data integrity: watcher restarts correctly after backup restore;
  backup to a one-off custom destination verifies and lists correctly;
  backups inside a library no longer copy themselves or get indexed;
  move/archive/trash/restore never overwrite silently (exclusive move);
  archive/trash state guards; recreated file at an archived path keeps
  the archive; swapped filenames no longer crash scan; restore
  overwrite keeps a recovery copy; huge files are hashed by streaming
  and editing is capped at 10MB with a clear error.
- Build: PyInstaller entry is now root `launcher_entry.py` (the old
  package-relative entry would crash the frozen exe);
  `build-windows.ps1` fails on native-command errors; workflow zips the
  one-folder build before the one-file build, smoke-tests dashboard
  HTML, and runs with least-privilege permissions; user guides and
  `THIRD_PARTY_NOTICES.md` are bundled.
- Dependencies upgraded and pinned (FastAPI 0.168, Uvicorn 0.56,
  watchdog 7.1.1, PyYAML 6.0.4, python-multipart 0.0.34; Vite 6.4.6,
  Vitest 2.1.9, TypeScript 5.9.3, CodeMirror/Vazirmatn patch updates).
- Accessibility/UX: visible keyboard focus, keyboard-operable book
  cards and command palette (Escape closes), aria labels/live regions,
  local/wikilinks in document view now resolve and open, stale-token
  recovery after backend restart, light-theme contrast raised.
- Audit report: `AUDIT-REPORT.md` (findings, fixes, test counts,
  measured health/speed).
- Launched privately 14 Dec 2026 (DECISIONS.md §11 steps 6–8):
  private repo Beig-Rules/Personal-Markdown-Library; GitHub Actions
  Windows build green (backend 91 tests on Windows, one-folder +
  single-file exe health/dashboard smoke tests); Release v1.0.1 with
  PersonalMarkdownLibrary.exe (SHA-256
  b3dee6c4eaef4dcbac6ee99dcfc9e66b3b1eec573da3fb9a6a759ee8e194788e),
  installer, one-folder zip and SHA256SUMS.txt, read back from the
  GitHub API. No licence file (private; licence decided before any
  public distribution).

## 1.0.0 — backup, installer & release

- Backup system: manual + scheduled local backups (configurable
  interval/retention/destination in Settings; retention pruning applies
  to scheduled backups only, never manual), timestamped snapshots with
  manifest.json (SHA-256 per file, library-roots inventory), app state
  via SQLite online backup + JSON exports, optional full-document copy
  with size estimate before starting, hash verification on creation and
  on demand, backup list/delete with confirmation.
- Restore with preview (roots, counts, identical/conflict/missing
  documents), automatic safety snapshot before app-state restore,
  document conflict policies (skip / restore-as-copy / explicit
  overwrite), post-restore hash verification and reindex, audit log.
- First-run welcome wizard in theme (fa/en): language/theme, first
  folder or file import, managed-folder choice, backup schedule
  opt-in; skippable and resumable from Settings.
- Installer & packaging: Inno Setup script (per-user, no admin, Start
  Menu + optional desktop shortcut/autostart, uninstall keeps app data
  unless explicitly removed), build-windows.ps1 -Installer, GitHub
  Actions workflow builds one-folder + single-file + installer,
  smoke-tests the exe /health, uploads artifacts with SHA256SUMS.
  Original magical-library icon assets (scripts/make_icon.py) wired
  into the PyInstaller spec and installer.
- Tray icon via guarded optional pystray/Pillow (graceful absence),
  autostart toggle via Windows HKCU Run key (clean no-op elsewhere),
  single-instance verified.
- Local-only diagnostics: structured error log (DB + app-data/logs),
  diagnostics panel (version, DB integrity, index consistency, recent
  errors), scrubbed diagnostics zip export. No telemetry.
- User documentation: docs/USER-GUIDE.fa.md + docs/USER-GUIDE.en.md.
- Schema v4 (error_log); version 1.0.0 everywhere.
- Tests: 69 pytest backend tests (59 prior + 10 v1.0), 6 Vitest
  frontend tests, typecheck + production build.
- Still pending (final launch gate, DECISIONS.md §11): Windows
  exe/installer not yet built or run on real Windows (Linux dev env),
  tray/autostart untested on real Windows, GitHub upload after the
  final audit.

## 0.3.0 — deep classification & intent

- Taxonomy manager: user-customizable domain/type/purpose/intent/task/
  tools/platforms/status, seeded from the master spec, usage counts,
  add/rename (propagates to DB classifications, never files)/merge/
  delete with reassignment guard for in-use terms. Settings UI, fa/en.
- New document dimensions purpose, intents[], tasks[], platforms[]
  (DB-first, source-tracked, parsed from frontmatter, included in
  frontmatter write-back diff flow), full classification forms in inbox
  and document page, search/document filters per dimension, browse
  shelves by category/topic/task/type/tool/intent/purpose/platform.
- Rule-based automatic classification suggestions (local, no external
  AI, not ML): type/domain/purpose/tools/tasks/platforms/intents from
  title, path, headings, body, tags and code fences, each with
  confidence and fa/en reason; accept/reject in inbox, never applied
  silently, rejected suggestions suppressed per document.
- Intent detection v2 (fa/en): find, explain, filter, compare,
  find-prompt, related, create, fix, summarize, learn, implement, with
  detected type/tool/task/domain entities, manual override, and
  retrieval shaping (prompt boost, extracted filters, compare groups,
  related expansion). Intent, override and entities recorded in history.
- Related-document graph with explained reasons (direct links, shared
  tags/tasks/tools/intents/platforms, same domain/type) on the document
  page and via "everything related to X" search.
- Extensible fa/en synonym dictionary (seeded, user-editable in
  settings), applied symmetrically in search with synonym match reason.
- Schema v3 (taxonomy_terms, synonyms, suggestion_feedback,
  search_history intent_override/entities); index rebuild preserves
  user classification, taxonomy, synonyms and suggestion feedback.
- Tests: 59 pytest backend tests (47 prior + 12 v0.3), 4 Vitest
  frontend tests, typecheck + production build.
- Still pending: Windows exe not yet built (Linux dev env), tray icon,
  GitHub upload at the final launch gate (DECISIONS.md §11).

## 0.2.0 — safe management & editing

- Create documents from the dashboard (registered root + relative folder +
  filename, blank/frontmatter templates), never overwriting, atomic write,
  immediate indexing, opens in the editor.
- CodeMirror 6 editor (offline-bundled, lazy chunk) in the magical-library
  theme: live sanitized preview (remote images still blocked), dirty state,
  Ctrl+S, unsaved-changes guard, fa RTL + en, night/parchment.
- Safe save: hash-based external-change conflict with unified diff and
  reload / explicit overwrite / save-as-copy choices; atomic temp+fsync+
  replace writes; UTF-8/UTF-8-BOM/UTF-16 and CRLF/LF preservation; bounded
  recovery copies in app-data; transactional reindex after save.
- Frontmatter write-back of DB classification as an explicit action with
  diff preview, preserving unknown fields and body bytes.
- Rename/move with link-impact preview and optional approved rewriting of
  incoming/outgoing links; registry identity preserved; no overwrite;
  destination restricted to registered roots.
- Archive (`_archive/`) and recoverable trash (`.pml-trash/` + manifest)
  with conflict-safe restore; permanent delete only from trash with
  explicit confirmation. Version history list/diff/restore.
- Audit log of all file operations (DB + health page + API).
- Schema v2 (audit_log, trash_items, recovery_copies, archived_from);
  index rebuild preserves archived/trashed registry identity.
- Tests: 47 pytest backend tests (30 v0.1 + 17 v0.2), 3 Vitest frontend
  tests, typecheck + production build.
- Still pending: Windows exe not yet built (Linux dev env), tray icon,
  GitHub upload at the final launch gate (DECISIONS.md §11).

## 0.1.0 — discovery slice

- Local FastAPI backend + React/TypeScript/Vite frontend served same-origin,
  magical night-library theme, Persian RTL default + English, parchment theme.
- Register multiple library roots (manual path + native folder picker),
  recursive scan of `.md`/`.markdown`/`.mdx` with default exclusions,
  document registry (UUID, SHA-256), tolerant YAML frontmatter parsing.
- Section/heading index, internal link parsing with broken-link report,
  move/rename detection by frontmatter id + hash, ambiguous moves surfaced.
- Persian/Arabic/English normalization (symmetric index/query), FTS5 +
  trigram partial matching, weighted explainable ranking with match reasons,
  filters, suggestions, search history, rule-based intent detection.
- Inbox with DB-first classification (type/domain/tags/tools/status,
  source-tracked; no frontmatter write-back).
- Dashboard upload/import (drag-drop) into a managed folder with duplicate
  hash checks and no silent overwrite.
- Watchdog watcher with debounce queue, startup scan, periodic
  reconciliation, incremental indexing, full index rebuild, health report,
  favorites and recents.
- Local security: exact Host/Origin checks, per-run token header, CSP,
  traversal/symlink protection, remote images blocked, sanitized preview.
- Windows zero-dependency packaging pipeline: PyInstaller spec,
  `build-windows.ps1`/`.bat`, GitHub Actions windows workflow with exe
  smoke test. Exe itself not yet built (Linux dev environment).
- Tests: 30 pytest backend tests, 2 Vitest frontend tests, synthetic
  2,000-document benchmark script.
