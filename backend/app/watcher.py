"""Filesystem watching: watchdog events -> debounced queue -> reconcile.
Periodic full reconciliation covers lost events and network drives."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from .store import EXTENSIONS, Store

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    from watchdog.observers.polling import PollingObserver
    HAS_WATCHDOG = True
except Exception:  # pragma: no cover
    HAS_WATCHDOG = False


class LibraryWatcher:
    def __init__(self, store: Store, debounce: float = 0.8, reconcile_interval: float = 300.0):
        self.store = store
        self.debounce = debounce
        self.reconcile_interval = reconcile_interval
        self._pending: dict[str, set[str]] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._observer = None
        self._threads: list[threading.Thread] = []
        self._scheduled: set[str] = set()
        self._running = False
        self.mode = "off"

    def start(self) -> None:
        if self._running:
            return
        # Restartable: restore stops and restarts the watcher; the stop
        # flag must clear or the debounce/reconcile loops exit at once
        # and live indexing silently dies (audit finding).
        self._stop.clear()
        self._running = True
        if HAS_WATCHDOG:
            try:
                self._observer = Observer()
                self.mode = "native"
            except Exception:
                self._observer = PollingObserver()
                self.mode = "polling"
            for lib in self.store.list_libraries():
                self._schedule(lib)
            self._observer.start()
        for target in (self._debounce_loop, self._reconcile_loop):
            t = threading.Thread(target=target, daemon=True)
            t.start()
            self._threads.append(t)

    def _schedule(self, lib: dict) -> None:
        if self._observer is None:
            return
        watcher = self

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event):
                paths = [getattr(event, "src_path", "")]
                dest = getattr(event, "dest_path", "")
                if dest:
                    paths.append(dest)
                for p in paths:
                    if p and Path(p).suffix.lower() in EXTENSIONS:
                        watcher.enqueue(lib["id"], p)

        if lib["id"] in self._scheduled:
            return
        try:
            self._observer.schedule(Handler(), lib["root_path"], recursive=True)
            self._scheduled.add(lib["id"])
        except Exception:
            pass

    def add_library(self, lib: dict) -> None:
        self._schedule(lib)

    def enqueue(self, lib_id: str, path: str) -> None:
        with self._lock:
            self._pending.setdefault(lib_id, set()).add(path)

    def flush(self) -> None:
        with self._lock:
            pending, self._pending = self._pending, {}
        for lib_id, paths in pending.items():
            self.store.reconcile_paths(lib_id, sorted(paths))

    def _debounce_loop(self) -> None:
        while not self._stop.wait(self.debounce):
            with self._lock:
                has = bool(self._pending)
            if has:
                try:
                    self.flush()
                except Exception:
                    pass  # a bad reconcile must not kill the loop

    def _reconcile_loop(self) -> None:
        while not self._stop.wait(self.reconcile_interval):
            try:
                libraries = self.store.list_libraries()
            except Exception:
                continue
            for lib in libraries:
                try:
                    self.store.scan_library(lib["id"])
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop.set()
        self._running = False
        self.mode = "off"
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=3)
            self._observer = None
            self._scheduled.clear()

    def status(self) -> dict:
        with self._lock:
            pending = sum(len(v) for v in self._pending.values())
        return {"mode": self.mode, "pending_events": pending,
                "reconcile_interval_s": self.reconcile_interval, **self.store.indexing}
