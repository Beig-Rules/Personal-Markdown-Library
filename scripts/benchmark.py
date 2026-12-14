"""Synthetic-corpus benchmark: scan/index + search latency.
Usage: python scripts/benchmark.py [count]"""
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.search import search
from backend.app.store import Store

count = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
tmp = Path(tempfile.mkdtemp(prefix="pml-bench-"))
root = tmp / "docs"; root.mkdir()
topics_fa = ["داکر", "وردپرس", "امنیت", "سئو", "شبکه", "پایگاه داده"]
topics_en = ["docker", "wordpress", "security", "seo", "network", "database"]
t0 = time.perf_counter()
for i in range(count):
    fa, en = topics_fa[i % 6], topics_en[i % 6]
    (root / f"doc-{i:05d}.md").write_text(
        f"---\ntitle: راهنمای {fa} شماره {i}\ntype: guide\ntags: [{en}]\n---\n"
        f"# راهنمای {fa} {i}\n\nاین سند درباره‌ی {fa} و {en} است. "
        f"بخش دوم با جزئیات شبکه‌بندی و پیکربندی شماره {i}.\n\n"
        f"## جزئیات\n\n{en} configuration details and troubleshooting steps {i}.\n",
        encoding="utf-8")
gen_s = time.perf_counter() - t0

store = Store(tmp / "data" / "library.db")
lib = store.add_library(str(root))
t0 = time.perf_counter(); result = store.scan_library(lib["id"]); scan_s = time.perf_counter() - t0
t0 = time.perf_counter(); store.scan_library(lib["id"]); rescan_s = time.perf_counter() - t0

queries = ["راهنمای داکر", "docker networking", "امنیت وردپرس", "seo configuration", "شبکه‌بندی"]
lat = []
for q in queries * 4:
    t0 = time.perf_counter(); r = search(store, q, record_history=False); lat.append((time.perf_counter() - t0) * 1000)
    assert r["total"] > 0, q

# incremental: touch one file
p = root / "doc-00001.md"
p.write_text(p.read_text(encoding="utf-8") + "\nخط تازه.\n", encoding="utf-8")
t0 = time.perf_counter(); store.reconcile_paths(lib["id"], [str(p)]); inc_ms = (time.perf_counter() - t0) * 1000

print(f"documents={count} generate={gen_s:.2f}s scan_index={scan_s:.2f}s "
      f"({count/scan_s:.0f} docs/s) rescan_unchanged={rescan_s:.2f}s")
print(f"search_ms median={statistics.median(lat):.1f} p95={sorted(lat)[int(len(lat)*0.95)-1]:.1f} max={max(lat):.1f} over {len(lat)} queries")
print(f"incremental_one_file={inc_ms:.1f}ms db_size_mb={(tmp/'data'/'library.db').stat().st_size/1e6:.2f}")
print("scan result:", result)

shutil.rmtree(tmp, ignore_errors=True)
