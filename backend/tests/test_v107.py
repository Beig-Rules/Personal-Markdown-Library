"""v1.0.7 Inject UX redesign + typography polish.

Panel is two clean states (one-time install card on the SAME Chrome,
then one tab dropdown + Inject button via the extension bridge).
The wall of text, inject code and separate-window primary path are
gone from the main flow; Vazirmatn ships inside the extension too.
"""
import json
from pathlib import Path

from conftest import HEADERS

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "browser-extension"


def test_manifest_bridge_background_and_version():
    m = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    assert m["version"] == "1.0.7"
    assert m["background"]["service_worker"] == "background.js"
    cs = m["content_scripts"][0]
    assert cs["matches"] == ["http://127.0.0.1/*"]
    assert cs["js"] == ["bridge.js"]
    for name in ("background.js", "bridge.js", "permission.html",
                 "permission.js", "inject-core.js", "popup.html"):
        assert (EXT / name).exists(), name
    assert not (EXT / "announce.js").exists()
    # Minimal permissions: no broad host access at install time.
    assert m["host_permissions"] == ["http://127.0.0.1/*"]
    assert set(m["permissions"]) <= {"tabs", "scripting", "activeTab",
                                      "storage"}


def test_background_only_dashboard_sender_and_never_autosend():
    bg = (EXT / "background.js").read_text(encoding="utf-8")
    assert "isDashboardSender" in bg and "127.0.0.1" in bg
    assert "listTabs" in bg and "excludeTabId" in bg
    assert "permission-pending" in bg
    core = (EXT / "inject-core.js").read_text(encoding="utf-8")
    assert ".submit(" not in core and "requestSubmit" not in core


def test_extension_bundles_vazirmatn():
    fonts = list((EXT / "fonts").glob("*.woff2"))
    assert len(fonts) >= 4
    for page in ("popup.html", "permission.html"):
        html = (EXT / page).read_text(encoding="utf-8")
        assert "@font-face" in html and "Vazirmatn" in html, page


def test_panel_has_no_wall_of_text():
    src = (ROOT / "frontend/src/inject.tsx").read_text(encoding="utf-8")
    # Approved copy present, old clutter gone from the main flow.
    assert "برای اینجکت، افزونه‌ی کتابخانه را یک بار روی همین کروم نصب کن" in src
    assert "راه‌های دیگر" in src
    for gone in ("ساخت کد اینجکت", "چرا پنجره‌ی جدا",
                 "باز کردن پنجره‌ی کروم کتابخانه", "inject-steps"):
        assert gone not in src, gone
    # One-row active state: dropdown + inject button via bridge.
    assert "bridge('list-tabs')" in src and "bridge('inject'" in src
    assert "Dropdown" in src


def test_open_extensions_page_uses_same_chrome(client, monkeypatch,
                                                tmp_path):
    import sys as _sys

    from backend.app import extension as ext
    monkeypatch.setenv("PML_CHROME_PATH", _sys.executable)
    launched = {}
    monkeypatch.setattr(ext.subprocess, "Popen",
                        lambda argv, **kw: launched.update(argv=argv))
    assert client.post("/api/v1/extension/open-extensions-page",
                       headers={"x-pml-token": ""}).status_code == 403
    r = client.post("/api/v1/extension/open-extensions-page",
                    headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["mode"] == "same-chrome"
    argv = launched["argv"]
    assert argv[-1] == "chrome://extensions"
    assert not any(a.startswith("--user-data-dir") for a in argv)
    assert not any(a.startswith("--load-extension") for a in argv)
    status = client.get("/api/v1/extension/status").json()
    assert status["mode"] == "same-chrome"
    assert status["version"] == "1.0.7"
