"""Lazy, read-only Atlas search for the shared catalog function.

Only the build process downloads models and writes indexes. Each warm process
shares model state. Each request thread owns its SQLite connections.
"""
import json
import os
from pathlib import Path
import threading
import time

READY = Path(__file__).resolve().parent / "catalog_runtime" / "atlas-ready.json"
_lock = threading.Lock()
_engine = None
_retry_at = 0.0
_slots = threading.BoundedSemaphore(3)


def is_enabled():
    value = os.environ.get("ATLAS_ENABLED")
    return value == "1" if value is not None else READY.is_file()


def _load():
    global _engine, _retry_at
    if _engine is not None:
        return _engine
    with _lock:
        if _engine is not None:
            return _engine
        if time.monotonic() < _retry_at:
            raise RuntimeError("Atlas initialization cooldown")
        store = None
        try:
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            os.environ.setdefault("OMP_NUM_THREADS", "1")
            os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
            from atlas_engine.atlas import Atlas
            from atlas_engine.retrieval import Engine
            from atlas_engine.storage import Store
            store = Store()
            _ = store.atlas
            candidate = Engine(store)
            ranker = Atlas(candidate)
            if not ranker.semantic or not ranker.reranker:
                raise RuntimeError("Atlas models are incomplete")
            if READY.exists():
                meta = json.loads(READY.read_bytes())
                if meta["release"] != store.version or meta["ranker"] != candidate.fingerprint:
                    raise ValueError("Atlas build and current catalog disagree")
            _engine = ranker
        except Exception:
            _retry_at = time.monotonic() + 30.0
            if store:
                store.close()
            raise
        return _engine


def ranked_search(q, kind, limit, filters):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid Atlas window")
    from atlas_snapshots import lookup
    if limit == 100:
        snapshot = lookup(q, kind, filters)
        if snapshot is not None:
            return snapshot
    start = time.perf_counter()
    if not _slots.acquire(timeout=1.5):
        raise TimeoutError("Atlas search busy")
    try:
        # No raw query cache or local votes in the shared serverless runtime.
        return _load().search(q, kind, limit, filters, {}, start)
    finally:
        _slots.release()
