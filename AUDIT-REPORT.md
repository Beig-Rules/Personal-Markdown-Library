# گزارش آدیت نهایی و تست سلامت/سرعت — Personal Markdown Library

## خلاصه‌ی فارسی

آدیت کامل §11 (قدم‌های ۲ تا ۵: کد و معماری، امنیت لوکال و فایل‌سیستم،
یکپارچگی داده و بازسازی ایندکس، رابط کاربری و دسترس‌پذیری، وابستگی‌ها و
مجوزها، اسرار و داده‌ی شخصی) در ۱۴ دسامبر ۲۰۲۶ انجام شد و نسخه به 1.0.1
رسید. دو یافته‌ی بحرانی (XSS ذخیره‌شده از زبان بلوک کد در پیش‌نمایش، و
کرش exe ویندوز به‌خاطر ورودی نسبی PyInstaller) و همه‌ی یافته‌های مهم رفع و
با ۲۲ تست رگرسیون دوباره سنجیده شدند؛ یافته‌ی بحرانی/مهم بازی نمانده.
تست‌ها: بک‌اند ۹۱ پاس، فرانت‌اند ۶ پاس + تایپ‌چک + بیلد تولیدی. سرعت
(کورپوس مصنوعی): اسکن ۱۰٬۰۰۰ سند ۲۳٫۴ ثانیه، جستجو میانه ۱۱۶ و p95
برابر ۱۸۵ میلی‌ثانیه، ایندکس افزایشی ۱۲۰ میلی‌ثانیه، شروع تا health
حدود ۱٫۱ ثانیه. اسکن اسرار و داده‌ی شخصی تمیز بود. جزئیات کامل و اعداد
دقیق در ادامه‌ی همین فایل (انگلیسی) آمده است.

# Final Audit Report — Personal Markdown Library v1.0.1 (§11 launch gate)

Date: 14 Dec 2026. Scope: full code/architecture audit, localhost +
filesystem security, data integrity, UI/accessibility/RTL, dependencies
and licences, secrets/personal-data scan, dead/decorative controls.
All critical/high findings were fixed and retested; the version was
bumped 1.0.0 → 1.0.1 for the audit fixes.

## Findings by severity

### Critical — fixed
- **Stored XSS via fenced-code language** in preview (attribute
  injection). Language is now whitelisted; regression test added.
- **Frozen exe would crash**: PyInstaller entry was package-relative.
  Root `launcher_entry.py` is now the entry, importable as a top-level
  script (test-verified); user guides + `THIRD_PARTY_NOTICES.md` bundled.

### High — fixed
- **Vulnerable dependencies** (pip-audit): python-multipart 0.0.20
  (6 advisories) and starlette 0.41.3 (via FastAPI 0.115.6, 8
  advisories). Upgraded/pinned: FastAPI 0.168.0, Uvicorn 0.56.0,
  watchdog 7.1.1, PyYAML 6.0.4, python-multipart 0.0.34; frontend
  Vite 6.4.6, Vitest 2.1.9, TypeScript 5.9.3, CodeMirror/Vazirmatn
  patch updates. `pip-audit -r requirements.txt`: **no known
  vulnerabilities**. (npm audit endpoint was policy-blocked in the
  build environment; frontend deps were updated within their majors
  and the full test/build suite re-run.)
- **`/api/v1/session` handed the per-run token to any local process.**
  Now dev-only (`PML_DEV=1`); production injects the token into the
  served HTML after the Host check.
- **CSP `script-src 'unsafe-inline'`** replaced with a per-request
  nonce for the token-injection script.
- **Symlinked managed/archive/trash folders could escape the library
  root** on import/archive/trash. Destination is now containment-checked
  before any mkdir/move.
- **Create-document title could inject YAML frontmatter** (quotes /
  newlines). Frontmatter is now generated with `yaml.safe_dump`.
- **Crafted documents could hang scan/preview**: unbounded regex
  backtracking on bracket floods (measured 79s) and YAML alias bombs.
  Regexes are bounded, frontmatter size/alias expansion capped, huge
  files hashed by streaming with a 10MB edit cap.
- **Scripted SVG assets** are served with a sandbox CSP.
- **Silent-overwrite paths** in move/archive/trash/restore closed
  (exclusive move semantics, state guards, restore-overwrite keeps a
  recovery copy, recreated file at an archived path keeps the archive,
  swapped filenames no longer crash scan).
- **Backup defects**: one-off custom destination now lists/verifies;
  a backup destination inside a library no longer copies itself or
  gets indexed; watcher restarts correctly after restore.
- **O(n²) initial scan**: FTS refresh deleted by the UNINDEXED
  `document_id` column, full-scanning FTS content per file. Fixed with
  an `fts_map` rowid table (schema v5, migrated from existing rows);
  normalization via translate table; YAML via CSafeLoader; SQLite
  `synchronous=NORMAL`, 64MB cache, `temp_store=MEMORY`.

### Medium — fixed
- Accessibility/UX: visible keyboard focus, keyboard-operable book
  cards and command palette (Escape closes), aria labels/live
  regions, local/wikilinks in document view resolve and open,
  stale-token recovery after backend restart, light-theme contrast.
- Windows reserved filenames and excluded-folder creation rejected;
  negative limits and garbage settings clamped.
- `build-windows.ps1` fails on native-command errors; workflow zips
  the one-folder build before the one-file build, smoke-tests
  dashboard HTML and the single-file exe, least-privilege permissions
  (`contents: write` only for the Release step).
- Benchmark script now cleans its temp corpus.

### Low / documented, not changed
- CSP `style-src 'unsafe-inline'` remains (React inline styles);
  script execution is nonce-locked.
- Frontmatter write-back reformats YAML (unknown fields preserved
  semantically; comments/formatting not preserved) — by design,
  diff-previewed and explicit.
- Suggestions/intent are rule-based, not ML.
- Tray icon and autostart are guarded and untested on real Windows
  until the Actions build + user run.
- No code signing: SmartScreen may warn on first run of the unsigned
  exe/installer (public-distribution decision, DECISIONS.md §2.1).

### Secrets / personal data scan
Clean: no tokens, keys, passwords, user paths or private data in the
source tree (only the account name Beig-Rules in DECISIONS.md launch
notes). No decorative controls found; every UI control is wired to a
backend operation.

## Test results (exact, after fixes)
- Backend: **91 passed** (69 at v1.0 + 22 audit regression tests in
  `backend/tests/test_audit.py`).
- Frontend: **6 passed** (Vitest), typecheck clean, production build
  succeeds (main ~217 kB / gzip ~67 kB; editor chunk lazy).
- `pip-audit`: no known vulnerabilities in pinned Python deps.

## Health & speed (measured on this Linux box, synthetic corpus)
- Startup to `/api/v1/health` 200: **1.11s** (source run; exe startup
  is smoke-tested on the Windows runner).
- 10,000 documents: scan+index **23.42s (427 docs/s)** — was 117.88s
  (85 docs/s) before the FTS rowid-map fix; unchanged rescan 1.07s.
- Search over 20 fa/en queries at 10k docs: **median 116.3ms,
  p95 184.9ms, max 195.1ms** (target <300ms: met).
- Incremental one-file reindex at 10k docs: **119.8ms** (target <2s: met).
- Peak RSS during 10k benchmark: **91MB**; DB size 35.47MB.
- DB integrity check: ok; index consistency: verified by rebuild
  equivalence tests and diagnostics endpoint.

## Launch outcome (14 Dec 2026, read back from GitHub API)
- Repo: https://github.com/Beig-Rules/Personal-Markdown-Library
  (`private=true`, default branch `main`, 68 source files).
- Workflow run 49253984837: **success** — frontend build+tests,
  backend 91 tests on Windows, one-folder exe smoke test, installer,
  single-file exe smoke test, Release creation. (Two earlier runs
  exposed Windows-only test issues and a windowed-exe stdout crash;
  all fixed and retested.)
- Release: https://github.com/Beig-Rules/Personal-Markdown-Library/releases/tag/v1.0.1
  Assets: PersonalMarkdownLibrary.exe 23,377,875 bytes
  (SHA-256 b3dee6c4eaef4dcbac6ee99dcfc9e66b3b1eec573da3fb9a6a759ee8e194788e),
  PersonalMarkdownLibrary-Setup-1.0.1.exe 20,162,777 bytes,
  PersonalMarkdownLibrary-windows-folder.zip 23,966,126 bytes,
  SHA256SUMS.txt. Downloaded exe hash matches SHA256SUMS.txt and the
  API asset digest.
- Final user zip `personal-markdown-library-v1.0.1-windows.zip`
  contains the ready single-file exe at top level + README-START.


- Untrusted-backup/DB hardening (second-opinion audit): manifest must
  declare format v1 and list `app/library.db` with matching hash
  (`files: []` no longer verifies an arbitrary DB); document restore
  accepts Markdown paths inside the root only (no `.git/hooks`, no
  executables, no trash/archive internals), preview containment-checked;
  DB-derived path components (recovery/history/trash) are sanitized or
  shape-validated; open-external is Markdown-only; non-ASCII token
  headers return 403 (not 500); security headers + `Cache-Control:
  no-store` on error responses too; diagnostics settings/log tail
  scrubbed in the panel response; diagnostics download cannot follow
  a planted symlink.
- Accepted limitation (documented, DECISIONS.md D10 design): GET data
  routes rely on Host/Origin checks without the token, and the token
  is injected into the dashboard HTML. A malicious *website* and DNS
  rebinding are blocked, but another local process/OS user who can
  reach 127.0.0.1 can fetch the dashboard and token. Closing this
  needs a fragment-bootstrap token flow; revisit if multi-user
  machines become a target.

## Remaining limitations / open items (honest list)

- Own-code licence and public/private visibility: owner's decision
  before upload (default private); no `LICENSE` file until then.
  `THIRD_PARTY_NOTICES.md` covers bundled components (OFL font, MIT
  React/CodeMirror, LGPL-3.0 pystray optional extra, PyInstaller
  GPL with bootloader exception).
- No Python lockfile with hashes yet: transitive deps resolve at
  build time (JS side is fully locked). Pin before a public release.
- Accessibility remainder: not all form labels are programmatically
  associated (`htmlFor`/`id`); modals have no focus trap.
- Windows exe/installer, tray and autostart are unverified on real
  Windows until the Actions build and a user run; no code signing
  (SmartScreen may warn).
- Performance numbers are synthetic-corpus measurements on Linux;
  real user documents and exe startup on Windows are unmeasured.
- Documents list materializes all rows before filtering (fine at
  2k docs, ~104ms; revisit at larger scale). Empty-query search
  considers the 500 most recent documents before filters.

---

# v1.0.5 Full Final Audit (14 Dec 2026)

User instruction: before final delivery, audit everything — all
functions, all callbacks, all syntax and cleanliness, 100% loading
speed of all pages, all pipelines and all dependencies.

## Coverage

- **Backend**: all 86 routes enumerated live from the app; token guard
  verified by test on every state-changing route (announce exempt by
  design, status-only); Host/Origin middleware, traversal/symlink,
  XSS rendering, backup/restore round-trip, rebuild equivalence and
  secrets scan re-checked (clean; no tokens/keys/personal paths in
  source or bundle).
- **Frontend callbacks**: 229 `on*` assignments enumerated (112
  onClick, 43 onChange, 11 onKeyDown, 11 other, 52 callback props),
  102 buttons, 74 API endpoint templates — every action reaches a
  real handler/API; no dead buttons; fa/en string parity exact in all
  tables (App 84/84, classify 49/49, manage 54/54, release 68/68,
  inject 25/25, popup 22/22, errors 61/61).
- **Live walkthrough**: server + headless Chromium, 2,000-document
  corpus, every nav page clicked, shelf spines opened, en/light +
  fa/night, dropdown opened, document page + Inject button present;
  **zero console errors**.
- **Syntax/cleanliness**: `compileall` clean; ruff (F/E9/I) clean
  across backend+scripts+tests and now a configured gate
  (`pyproject.toml`, ruff==0.17.7 dev pin); `tsc --noEmit` clean;
  Vitest green; Vite production build clean (main 265 kB/gzip 82 kB,
  editor chunk 653 kB/gzip 222 kB lazy-loaded only on the editor
  page, language chunks on demand); `node --check` clean on all
  extension scripts; manifest valid.

## Findings fixed (medium and below; no critical/high found)

1. **Wrong-document risk (medium)**: classify form + Inject panel not
   keyed by document — unsaved edits / minted inject code could carry
   to a related document. Fixed with `key={doc.id}`.
2. **Manual intent override dropped** on typing/filter change; search
   race (stale response overwriting newer); active filter value
   vanishing from its dropdown. All fixed.
3. **Backup settings clobbered** by include-documents toggle; restore
   choices leaking between backup previews. Fixed.
4. **Extension** attached .md to image-only/disabled file inputs and
   reported success; popup could inject a stale fetched document;
   tab-list failure silent. Fixed + node unit test.
5. **Performance**: documents list materialised every row before
   pagination (90 ms median @2k docs) — SQL pagination fast path
   (~15 ms); today-shelf scanned all active documents in Python —
   SQL prefilter; dashboard per-row metadata — batched; added
   indexes; archive/trash capped at 500. (The documents-list
   limitation noted in the v1.0.1 audit is closed.)
6. **Cleanliness**: 9 unused imports, 1 duplicated normalization key
   (`ة`), import order — fixed by ruff; hardcoded English strings in
   fa mode (Audit log, SQLite integrity, modal close label, `٪` in
   en) fixed; Persian comma `،` now splits lists; keyboard
   double-activation on favorite star and mouse-only palette row
   fixed; theme/language persistence failures now surface.
7. **Lockfile drift**: package-lock root version was stale (1.0.3 vs
   package.json 1.0.4). Corrected; version consistency across
   config/package/lock/manifest/installer/pyproject is test-enforced.

Documented lows not churned: double-submit busy states on some
buttons (server operations are idempotent or conflict-checked),
no-confirm registry/taxonomy removal (non-file-destructive),
dead i18n strings (harmless), extension `_locales` (popup itself is
bilingual), empty-query search considers 500 most recent documents.

## Page loading measurements (2,000 docs, Linux, medians of 5)

| Page / endpoint | Median |
|---|---|
| Dashboard API | 33 ms |
| Today shelf API | 28 ms |
| Search fa / en | 54 / 47 ms |
| Search suggestions | 5 ms |
| Documents list (120) | 15 ms (was 90 ms) |
| Browse shelves | 3 ms |
| Inbox list | 3 ms |
| Health report (full integrity_check) | 76–85 ms |
| Settings / taxonomy / synonyms | 3 ms |
| Backups / trash / audit-log | 3 ms |
| Diagnostics (full integrity_check) | 76 ms |
| Document get / content / related / suggestions | 13 / 3 / 13 / 3 ms |
| Dashboard first load (networkidle, headless) | ~1.0–1.4 s |
| Nav page switch (click + settle, incl. 600 ms wait) | ~0.7 s |
| Startup to health (source run) | ~1.1–2.1 s |
| Register + scan/index 2,000 docs | ~2.7–3.2 s |

10,000-doc benchmark: scan+index 20.2 s (496 docs/s), unchanged
rescan 0.69 s, search median 97 ms / p95 135 ms, incremental
one-file 91 ms, DB 37 MB. Health/diagnostics keep the full
`PRAGMA integrity_check` on purpose (correctness over ~70 ms on an
explicitly opened page; the health endpoint itself caches 60 s).

## Pipelines

- **GitHub Actions windows workflow**: triggers (dispatch + `v*`
  tags), frontend `npm ci`/build/test, backend tests, one-folder +
  single-file PyInstaller, version resource, Inno Setup installer,
  extension zip, secrets-gated signing (clean skip logged when no
  certificate), smoke tests (health + token-injected dashboard) for
  both exe shapes, artifacts + SHA256SUMS, Release create/upload
  with clobber. Hardened in v1.0.5: concurrency serialization,
  40-minute timeout, pip/npm caches keyed on lockfiles, Chocolatey
  install retries. Action versions pinned by major (checkout v4,
  setup-python v5, setup-node v4, upload-artifact v4) — standard
  practice; SHA pinning deferred.
- **Local build** (`build-windows.ps1`/`.bat`): exit-code checked
  after every native call; unpinned pip self-upgrade removed.
- **Bundle packaging** (`scripts/make_bundle.py`): versioned folder,
  exe+installer+extension zip+folder+source+docs, testzip verified,
  hash printed; source file selection excludes venv/node_modules/
  dist/qa/backups/secrets.
- **Icon generation**: assets committed (ico + png set), wired into
  spec/installer/extension.
- **In-app background pipelines**: filesystem watcher + debounce +
  300 s reconciliation, scheduled-backup thread (60 s tick, errors
  recorded to diagnostics, retention prunes scheduled only),
  single-instance lock with version notice. All covered by tests.

## Dependencies

| Layer | Inventory | Audit result |
|---|---|---|
| Backend runtime | fastapi 0.168.0, uvicorn 0.56.0, watchdog 7.1.1, PyYAML 6.0.4, python-multipart 0.0.34 (all exact pins; multipart is FastAPI's upload runtime dep, not imported directly) | `pip-audit`: **no known vulnerabilities** |
| Backend dev/build | pytest 8.3.4, httpx 0.28.1, ruff 0.17.7 (new), PyInstaller 6.11.1, pystray 0.19.5 + Pillow 11.0.0 (tray extra) | pinned; only outdated are dev-only pytest/httpx minors — not churned |
| Frontend runtime | react/react-dom 18.3.1, codemirror 6.0.2, lang-markdown 6.5.3, language-data 6.5.2, vazirmatn 5.3.1 | exact pins + lockfile; `npm ci --dry-run` clean |
| Frontend dev | vite 6.4.6, vitest 2.1.9, typescript 5.9.3, plugin-react 4.7.0, @types/react 18.3.32 | majors behind latest (React 19/Vite 8 exist) — deliberately not churned without a migration reason; no known-vuln signal available |
| Extension | zero dependencies | manifest MV3, minimal permissions |
| Build tools | PyInstaller 6.11.1 (pinned), Inno Setup 6.x via Chocolatey (retried; version floats within 6.x) | documented |

`npm audit` could not run: the registry audit endpoint is
policy-blocked in this environment (`policy_denied`), stated
honestly rather than claimed clean. Licences: MIT/BSD/Apache/OFL
components, LGPL pystray optional unmodified, PyInstaller GPL with
bootloader exception — see THIRD_PARTY_NOTICES.md. No Python hash
lockfile yet (transitives resolve at build time; direct deps exact-
pinned) — pin before any public release. Python >=3.11, Node 20 in
CI; both verified by the Windows runner on every release.

## Tests at ship

Backend and frontend counts are stated in the release report;
suites must be green locally and on the Windows runner before the
bundle is delivered.

## v1.0.6 addendum — the two mediums from the full backend audit

The independent full-backend audit (86 routes enumerated, all 16
backend modules read) reported after v1.0.5 shipped. Its two medium
findings are fixed in v1.0.6 (see CHANGELOG): (1) GET routes were
tokenless and the token was injected into served HTML — now every
/api/* route requires the token and it bootstraps via URL fragment
only; (2) crafted-DB library/document IDs could become path
components in backup/trash — now sanitized with containment checks,
regression-tested. Its performance notes (dimension-filter
materialisation, health-report per-row metadata, inbox suggestion
text loading) are also addressed. Remaining accepted lows unchanged:
announce status spoofing (status-only), inject code reuse within its
10-minute window, PML_DEV session endpoint (never set in packaged
builds), no request-body size caps beyond per-file/content checks
(local token-holder only), TOCTOU symlink races inherent to the
design. The targeted re-audit confirmed no high/critical findings:
SQL injection, path traversal (normal inputs), XSS rendering and
secrets scans all clean.
