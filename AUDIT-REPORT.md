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
