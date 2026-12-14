"""Build the ONE final bundle zip (standing delivery rule).

The bundle extracts into its own versioned folder
``PersonalMarkdownLibrary-v<version>/`` so extracting beside a
previous version can never overwrite a still-running (Windows-locked)
exe — the v1.0.3 hotfix for the WinRAR "file is being used by another
process" extraction failure.

Usage:
    python scripts/make_bundle.py --exe PersonalMarkdownLibrary.exe \
        --installer PersonalMarkdownLibrary-Setup-1.0.3.exe \
        --sha256sums SHA256SUMS.txt [--out-dir .]

Produces in --out-dir:
    personal-markdown-library-v<version>-bundle.zip   (the deliverable)
    personal-markdown-library-v<version>.zip          (source only)
    personal-markdown-library-v<version>-windows.zip  (exe + README)
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {".venv", ".venv-build", "node_modules", "dist", "build",
                "__pycache__", ".pytest_cache", "qa-screenshots",
                "backups", "diagnostics", "recovery", "Output"}
EXCLUDE_SUFFIXES = {".zip", ".exe", ".pyc", ".db", ".db-wal", ".db-shm",
                    ".log", ".tsbuildinfo"}
EXCLUDE_FILES = {"SHA256SUMS.txt", "instance.json", ".env", ".DS_Store",
                 "Thumbs.db", ".coverage"}


def app_version() -> str:
    text = (ROOT / "backend" / "app" / "config.py").read_text(encoding="utf-8")
    return re.search(r'APP_VERSION = "([^"]+)"', text).group(1)


def source_files() -> list[Path]:
    out = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if rel.parts[0].startswith(".") and rel.parts[0] not in (".github", ".gitignore"):
            continue
        if p.suffix in EXCLUDE_SUFFIXES or p.name in EXCLUDE_FILES:
            continue
        if rel.parts[:2] == ("frontend", "dist"):
            continue
        out.append(rel)
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def readme_start(version: str, exe_hash: str) -> str:
    return f"""Personal Markdown Library v{version} — شروع سریع / Quick start
============================================================

فارسی:
1. فایل PersonalMarkdownLibrary.exe را دوبار کلیک کنید. هیچ نصب،
   Python، Node یا اینترنتی لازم نیست.
2. داشبورد خودش در مرورگر باز می‌شود. آدرس را دستی تایپ نکنید؛
   ورود امن از خود برنامه انجام می‌شود. اگر تبی گفت «وصل نیست»،
   exe را دوباره اجرا کنید تا داشبورد خودش باز شود.
3. افزودن فایل یک عمل واحد است: در داشبورد، زیر باکس جستجو کارت
   «افزودن فایل جدید» هست؛ فایل‌های MD را روی آن رها کنید یا رویش
   کلیک کنید. همان لحظه اضافه و قابل جستجو می‌شوند؛ هیچ فرم یا
   طبقه‌بندی‌ای لازم نیست. بعداً اگر خواستید در «صندوق ورودی»
   طبقه‌بندی‌شان کنید.
4. اگر فایل‌هایتان در یک پوشه‌اند، از «تنظیمات و پوشه‌ها» با دکمه‌ی
   انتخاب پوشه آن را ثبت کنید؛ فایل‌ها سر جایشان می‌مانند.
5. بستن تب مرورگر برنامه را نمی‌بندد؛ برای خاموش‌کردن کامل دکمه‌ی
   «بستن برنامه» در بالای داشبورد (یا در تنظیمات) را بزنید.

به‌روزرسانی به نسخه‌ی تازه:
1. اول برنامه‌ی در حال اجرا را با دکمه‌ی «بستن برنامه» ببندید.
   بستن تب مرورگر کافی نیست؛ ویندوز exe در حال اجرا را قفل می‌کند
   و باز کردن بسته‌ی تازه روی آن خطای «فایل توسط برنامه‌ی دیگری
   در حال استفاده است» می‌دهد.
2. زیپ بسته‌ی تازه را باز کنید؛ پوشه‌ی نسخه‌دار خودش را می‌سازد
   (PersonalMarkdownLibrary-v{version}) کنار پوشه‌ی قبلی، پس هیچ
   فایل در حال اجرایی بازنویسی نمی‌شود.
3. exe داخل پوشه‌ی تازه را اجرا کنید. داده‌هایتان در
   %LOCALAPPDATA%\\PersonalMarkdownLibrary بین نسخه‌ها حفظ می‌شوند؛
   بعد از اطمینان، پوشه‌ی قبلی را می‌توانید حذف کنید.
4. اگر exe تازه را وقتی نسخه‌ی قبلی هنوز اجراست باز کنید، داشبورد
   به شما می‌گوید و دکمه‌ی بستن را پیشنهاد می‌دهد.

6. داده‌ی برنامه در %LOCALAPPDATA%\\PersonalMarkdownLibrary ذخیره
   می‌شود؛ اسناد شما هرگز بدون تأییدتان جابه‌جا یا حذف نمی‌شوند.
7. هشدار SmartScreen در اجرای اول: چون exe هنوز امضای دیجیتال
   (گواهی Authenticode) ندارد، ویندوز پنجره‌ی آبی «Windows
   protected your PC» را نشان می‌دهد. این هشدارِ «برنامه‌ی ناشناخته»
   است، نه شناسایی ویروس؛ برای هر برنامه‌ی تازه‌ی بدون امضا می‌آید.
   برای اجرا دقیقاً این کار را کنید:
   الف) روی «More info» کلیک کنید.
   ب) دکمه‌ی «Run anyway» ظاهر می‌شود؛ رویش کلیک کنید.
   قبل از اجرا می‌توانید سالم بودن فایل را بررسی کنید: در پوشه‌ی
   برنامه، در PowerShell یا CMD این دستور را بزنید:
   certutil -hashfile PersonalMarkdownLibrary.exe SHA256
   خروجی باید دقیقاً این هش باشد (و با SHA256SUMS.txt یکی باشد):
   {exe_hash}
8. این بسته کامل است: exe آماده، نصب‌کننده
   (PersonalMarkdownLibrary-Setup-{version}.exe) و پوشه‌ی source با
   سورس کامل، راهنمای کاربر و گزارش آدیت.
9. اینجکت سند به تب مرورگر — دو راه:
   راه خودکار (اصلی): در داشبورد سند را باز کنید، «اینجکت به تب
   مرورگر» و دکمه‌ی «باز کردن پنجره‌ی کروم کتابخانه» را بزنید. یک
   پنجره‌ی کروم جدا با پروفایل خودش و افزونه‌ی فعال باز می‌شود
   (کروم اصلی‌تان دست نمی‌خورد و لازم نیست بسته شود). تب‌های هوش
   مصنوعی و چت را در همان پنجره باز کنید؛ بار اول شاید لازم باشد
   آنجا وارد حسابتان شوید. بعد «ساخت کد اینجکت» را بزنید، کد را در
   افزونه بچسبانید و تب مقصد را انتخاب کنید. سند هرگز خودکار
   ارسال نمی‌شود.
   راه دستی (جایگزین): فایل
   PersonalMarkdownLibrary-Extension-v{version}.zip داخل همین بسته
   را اول استخراج کنید، بعد در کروم به chrome://extensions بروید،
   Developer mode را روشن کنید، Load unpacked را بزنید و پوشه‌ی
   استخراج‌شده‌ی افزونه را انتخاب کنید.

English:
1. Double-click PersonalMarkdownLibrary.exe. No install, Python,
   Node, or internet needed.
2. The dashboard opens in your browser by itself. Do not type the
   address manually; secure sign-in is handled by the app. If a tab
   says it is not connected, run the exe again.
3. Adding files is one action: on the dashboard, right under the
   search box, drop MD files on the "Add a new file" card or click
   it to pick files. They are added and searchable immediately; no
   form or classification is required. Classify later in the Inbox
   only if you want.
4. If your files live in one folder, register it from
   "Settings & Folders" with the folder picker; files stay in place.
5. Closing the browser tab does not stop the app; use the
   "Shut down app" button in the dashboard top bar (or Settings)
   to quit completely.

Updating to a new version:
1. Close the running app first with the "Shut down app" button.
   Closing the browser tab is not enough — Windows locks a running
   exe, and extracting a new bundle over it fails with "the file is
   being used by another process".
2. Extract the new bundle zip. It creates its own versioned folder
   (PersonalMarkdownLibrary-v{version}) beside the old one, so
   nothing running is ever overwritten.
3. Run the exe inside the new folder. Your data in
   %LOCALAPPDATA%\\PersonalMarkdownLibrary is preserved across
   versions; once the new version runs fine, delete the old folder.
4. If you launch the new exe while the old version is still
   running, the dashboard tells you and offers the shutdown button.

6. App data lives in %LOCALAPPDATA%\\PersonalMarkdownLibrary. Your
   documents are never moved or deleted without your confirmation.
7. SmartScreen warning on first run: because the exe has no
   Authenticode code-signing certificate yet, Windows shows the blue
   "Windows protected your PC" dialog. This is an "unrecognized app"
   reputation prompt, not a virus detection; it appears for any new
   unsigned app. To run it, exactly:
   a) Click "More info".
   b) A "Run anyway" button appears; click it.
   Before running, you can verify the file is intact: in the app
   folder, run this in PowerShell or CMD:
   certutil -hashfile PersonalMarkdownLibrary.exe SHA256
   The output must match this hash exactly (and SHA256SUMS.txt):
   {exe_hash}
8. This is the complete bundle: ready exe, installer
   (PersonalMarkdownLibrary-Setup-{version}.exe), and source/ with
   the full source, user guides and audit report.
9. Inject a document into a browser tab — two routes:
   Automatic (primary): open a document in the dashboard, press
   "Inject into browser tab" and "Open the library Chrome window".
   A separate Chrome window with its own profile and the extension
   active opens (your main Chrome is untouched and need not close).
   Open your AI/chat tabs in that window; the first time you may
   need to sign in there. Then press "Create inject code", paste
   the code into the extension and pick the target tab. The
   document is never auto-sent.
   Manual (fallback): first extract
   PersonalMarkdownLibrary-Extension-v{version}.zip from this
   bundle, then in Chrome go to chrome://extensions, turn on
   Developer mode, press Load unpacked and select the extracted
   extension folder.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--installer", type=Path)
    ap.add_argument("--sha256sums", type=Path)
    ap.add_argument("--extension-zip", type=Path,
                    help="released extension zip to embed verbatim "
                         "(so its hash matches SHA256SUMS)")
    ap.add_argument("--out-dir", type=Path, default=ROOT)
    args = ap.parse_args()

    version = app_version()
    folder = f"PersonalMarkdownLibrary-v{version}"
    exe_hash = sha256(args.exe)
    readme = readme_start(version, exe_hash)
    sources = source_files()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    bundle = args.out_dir / f"personal-markdown-library-v{version}-bundle.zip"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(args.exe, f"{folder}/PersonalMarkdownLibrary.exe")
        if args.installer:
            z.write(args.installer, f"{folder}/{args.installer.name}")
        z.writestr(f"{folder}/README-START.txt", readme)
        if args.sha256sums:
            z.write(args.sha256sums, f"{folder}/SHA256SUMS.txt")
        # Companion browser extension at the bundle top level so the
        # user can Load-unpacked it straight from the extracted folder,
        # plus a standalone extension zip (manifest.json at its root)
        # for manual install from Chrome's Extensions page.
        ext_dir = ROOT / "browser-extension"
        ext_buf = io.BytesIO()
        with zipfile.ZipFile(ext_buf, "w", zipfile.ZIP_DEFLATED) as ez:
            for p in sorted(ext_dir.rglob("*")):
                if p.is_file():
                    ez.write(p, p.relative_to(ext_dir).as_posix())
        ext_zip_name = f"PersonalMarkdownLibrary-Extension-v{version}.zip"
        ext_bytes = (args.extension_zip.read_bytes()
                     if args.extension_zip else ext_buf.getvalue())
        z.writestr(f"{folder}/{ext_zip_name}", ext_bytes)
        (args.out_dir / ext_zip_name).write_bytes(ext_bytes)
        for p in sorted(ext_dir.rglob("*")):
            if p.is_file():
                z.write(p, f"{folder}/browser-extension/{p.relative_to(ext_dir).as_posix()}")
        for rel in sources:
            z.write(ROOT / rel, f"{folder}/source/{rel.as_posix()}")

    source_zip = args.out_dir / f"personal-markdown-library-v{version}.zip"
    with zipfile.ZipFile(source_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for rel in sources:
            z.write(ROOT / rel, rel.as_posix())

    windows_zip = args.out_dir / f"personal-markdown-library-v{version}-windows.zip"
    with zipfile.ZipFile(windows_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(args.exe, f"{folder}/PersonalMarkdownLibrary.exe")
        z.writestr(f"{folder}/README-START.txt", readme)

    for p in (bundle, source_zip, windows_zip):
        with zipfile.ZipFile(p) as z:
            bad = z.testzip()
            names = z.namelist()
        print(f"{p.name}: {p.stat().st_size} bytes, {len(names)} files, "
              f"testzip={'OK' if bad is None else bad}")
    print(f"exe sha256: {exe_hash}")
    print("bundle top entries:")
    with zipfile.ZipFile(bundle) as z:
        for n in z.namelist()[:6]:
            print(" ", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
