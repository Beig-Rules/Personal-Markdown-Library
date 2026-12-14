import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ["PML_DISABLE_OPEN"] = "1"
os.environ["PML_DISABLE_PICKER"] = "1"

from backend.app.main import create_app  # noqa: E402

TOKEN = "test-token"
HEADERS = {"x-pml-token": TOKEN}


@pytest.fixture()
def library(tmp_path):
    root = tmp_path / "docs"
    (root / "guides").mkdir(parents=True)
    (root / "guides" / "docker-guide.md").write_text(
        "---\nid: doc-docker\ntitle: راهنمای نصب داکر\ntype: guide\ndomain: devops\n"
        "tags: [docker, شبکه]\ntools: [docker]\naliases: [Docker Guide]\n---\n"
        "# راهنمای نصب داکر\n\nنصب داکر روی ویندوز و شبکه‌بندی کانتینرها.\n\n"
        "## شبکه‌بندی\n\nDocker networking with bridge driver and port mapping.\n\n"
        "پیوند: [امنیت](../wp-security.md) و [گمشده](missing-file.md)\n",
        encoding="utf-8")
    (root / "wp-security.md").write_text(
        "# چک‌لیست امنیت وردپرس\n\nسخت‌سازی ورود و پشتیبان‌گیری. WordPress security checklist.\n",
        encoding="utf-8")
    (root / "prompt-logo.md").write_text(
        "# پرامپت ساخت لوگو\n\nقالب پرامپت برای لوگوی مینیمال با هوش مصنوعی.\n",
        encoding="utf-8")
    (root / "broken.md").write_text(
        "---\ntitle: [unclosed\n---\n# سند با فرانت‌متر خراب\n\nمتن سالم باید ایندکس شود.\n",
        encoding="utf-8")
    (root / "evil.md").write_text(
        "# سند مخرب\n\n<script>alert(1)</script>\n\n"
        "![tracker](https://evil.example/pixel.png)\n\n"
        "[click](javascript:alert(1))\n",
        encoding="utf-8")
    (root / "copy-of-security.md").write_text(
        "# چک‌لیست امنیت وردپرس\n\nسخت‌سازی ورود و پشتیبان‌گیری. WordPress security checklist.\n",
        encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "ignored.md").write_text("# ignored\n", encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "pkg.md").write_text("# ignored too\n", encoding="utf-8")
    return root


@pytest.fixture()
def client(tmp_path, library):
    app = create_app(data_dir=tmp_path / "data", port=8766, token=TOKEN,
                     start_watcher=False, reconcile_interval=3600)
    with TestClient(app, base_url="http://127.0.0.1:8766",
                    headers=HEADERS) as c:
        r = c.post("/api/v1/libraries", json={"path": str(library)}, headers=HEADERS)
        assert r.status_code == 200, r.text
        c.library = r.json()["library"]
        c.scan_result = r.json()["scan"]
        c.app_ref = app
        yield c
