"""v1.0.5 final audit regressions.

Covers: SQL-paginated documents list (perf fix), today-shelf SQL
prefilter correctness, extension target choice refusing incompatible
file inputs, version consistency across every shipped artifact, and
the token guard on EVERY state-changing route (enumerated live).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from conftest import HEADERS

ROOT = Path(__file__).resolve().parents[2]


def test_documents_pagination_sql_fast_path(client):
    r = client.get("/api/v1/documents?limit=2&offset=0").json()
    assert r["total"] >= 5
    assert len(r["documents"]) == 2
    r2 = client.get("/api/v1/documents?limit=2&offset=2").json()
    assert len(r2["documents"]) == 2
    assert {d["id"] for d in r["documents"]}.isdisjoint(
        {d["id"] for d in r2["documents"]})
    # Dimension-filter path still filters correctly.
    r3 = client.get("/api/v1/documents?type=guide").json()
    assert r3["total"] == 1
    assert r3["documents"][0]["filename"] == "docker-guide.md"


def test_today_shelf_prefilter_keeps_favorites_and_inbox(client):
    docs = client.get("/api/v1/documents?limit=100").json()["documents"]
    docker = next(d for d in docs if d["filename"] == "docker-guide.md")
    client.post(f"/api/v1/documents/{docker['id']}/favorite", headers=HEADERS)
    shelf = client.get("/api/v1/today-shelf").json()
    ids = {i["id"] for i in shelf["items"]}
    assert docker["id"] in ids
    fav = next(i for i in shelf["items"] if i["id"] == docker["id"])
    assert "favorite" in fav["shelf_reasons"]


def test_extension_choose_target_refuses_image_only_input():
    node = shutil.which("node")
    if not node:
        return  # node absent: syntax checked separately in audit
    script = """
const core = require(process.argv[1]);
const imgOnly = {kind:'file', accept:'image/*'};
const chat = {kind:'chat'};
const md = {kind:'file', accept:'.md,text/markdown'};
const disabled = {kind:'file', accept:'', disabled:true};
const out = {
  autoSkipsImage: core.chooseTarget([imgOnly, chat], 'auto').kind,
  fileModeNone: core.chooseTarget([imgOnly], 'file'),
  mdOk: core.chooseTarget([md, chat], 'auto').kind,
  disabledSkipped: core.chooseTarget([disabled, chat], 'auto').kind,
};
console.log(JSON.stringify(out));
"""
    r = subprocess.run(
        [node, "-e", script, str(ROOT / "browser-extension" / "inject-core.js")],
        capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out == {"autoSkipsImage": "chat", "fileModeNone": None,
                   "mdOk": "file", "disabledSkipped": "chat"}


def test_version_consistent_everywhere():
    config = (ROOT / "backend/app/config.py").read_text(encoding="utf-8")
    version = re.search(r'APP_VERSION = "([^"]+)"', config).group(1)
    pkg = json.loads((ROOT / "frontend/package.json").read_text())
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
    manifest = json.loads((ROOT / "browser-extension/manifest.json").read_text())
    assert pkg["version"] == version
    assert lock["version"] == version
    assert lock["packages"][""]["version"] == version
    assert manifest["version"] == version
    assert f'version = "{version}"' in (ROOT / "pyproject.toml").read_text()
    assert f'#define MyAppVersion "{version}"' in (ROOT / "installer.iss").read_text()


def test_every_state_changing_route_requires_token(client):
    app = client.app_ref
    checked = 0
    for route in app.routes:
        methods = getattr(route, "methods", None) or set()
        for method in methods & {"POST", "PUT", "PATCH", "DELETE"}:
            if route.path == "/api/v1/extension/announce":
                continue  # status-only, token-exempt by design
            path = re.sub(r"\{[^}]+\}", "x", route.path)
            r = client.request(method, path, json={}, headers={"x-pml-token": ""})
            assert r.status_code == 403, f"{method} {path} -> {r.status_code}"
            checked += 1
    assert checked >= 40
