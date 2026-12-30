"""Build release-specific search artifacts in the private function directory.

Never publish indexes under dist. Every network fetch is pinned by revision and
digest. A failed release build leaves the preceding production deployment live.
"""
import json
import os
import shutil
import sqlite3
from pathlib import Path
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "catalog_runtime"
READY = DATA / "atlas-ready.json"


def run(module, *args):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               RAYON_NUM_THREADS="2", ATLAS_INDEX_BUILD="1")
    subprocess.run([sys.executable, "-B", "-u", "-m", "atlas_engine." + module, *args],
                   env=env, cwd=ROOT, check=True)


def models(directory):
    import numpy, tokenizers, onnxruntime, simsimd
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
    print("Atlas build dependencies ready", flush=True)
    from atlas_engine import semantics, rerank
    for fetch, name in ((rerank.download, "rerank"), (semantics.download, "semantic")):
        for attempt in range(3):
            try:
                fetch(directory / name)
                break
            except OSError as exc:
                # Never emit redirect URLs or signed download parameters.
                if attempt == 2:
                    status = getattr(exc, "code", type(exc).__name__)
                    raise RuntimeError(f"{name} model download failed ({status})") from None
                time.sleep(2 ** (attempt + 1))
    print("Verified pinned Atlas model downloads", flush=True)


def finish():
    from atlas_engine.retrieval import Engine
    from atlas_engine.storage import Store
    with_store = Store()
    try:
        engine = Engine(with_store)
        # Resolve alias and coverage IDs once here, not on every cold start.
        refs = {
            "tasks": [[n, [sorted(words) for words in phrases]] for n, phrases in engine.tasks],
            "public": {key: sorted(ns) for key,ns in engine.public.items()},
            "coverage": {str(n): item for n,item in engine.coverage.items() if n is not None},
            "health": [n for n in engine.health if n is not None],
        }
        meta = dict(release=with_store.version, ranker=engine.fingerprint, refs=refs)
        READY.write_text(json.dumps(meta, separators=(",",":")))
    finally:
        with_store.close()

    import atlas_runtime
    from catalog_http import deployment_catalog, dispatch
    from verify_agents import verify
    if not atlas_runtime.is_enabled():
        raise RuntimeError("Missing Atlas release marker")
    for q in ("q=weather&kind=api&limit=3", "q=WHO+foodborne+disability+adjusted+life+years+under+five&kind=dataset&limit=3"):
        status, _, body = dispatch(deployment_catalog(), "/api/v2/search", q)
        page = json.loads(body)
        if (status != 200 or page.get("ranking") != "atlas" or not page.get("semantic_enabled")
                or not page.get("contextual_enabled") or not page.get("items")
                or not page.get("answer", {}).get("citations")):
            raise RuntimeError("Atlas production search self-check failed")
    from atlas_snapshots import build as build_snapshots
    build_snapshots()
    from atlas_snapshots import bootstrap
    home = ROOT / "dist/index.html"
    home.write_text(bootstrap(home.read_text()))
    for q in ("weather","air+quality+in+India"):
        code, _, raw = dispatch(deployment_catalog(), "/api/v2/instant", f"q={q}")
        doc = json.loads(raw)
        if code != 200 or not doc.get("items") or doc["nextCursor"] or len(doc["items"])!=doc["total"]:
            raise RuntimeError("Single-request search check failed")
    verify(DATA/"catalog.pack")
    print("Atlas catalog, models, v2 and MCP verified:", meta["ranker"][:12], meta["release"], flush=True)


def build(prepared=None):
    if not (DATA / "catalog.pack").is_file() or any(p.is_symlink() for p in DATA.iterdir()):
        raise RuntimeError("Build against a newly published catalog directory")
    READY.unlink(missing_ok=True)
    started = time.monotonic()
    print("Building Atlas search artifacts", flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(run, name) for name in ("build", "atlas_index")]
        if prepared:
            for name in ("semantic", "rerank"):
                shutil.move(prepared / name, DATA / name)
        else:
            models(DATA)
        run("semantics", "--build", "--verify")
        for job in jobs:
            job.result()
    finish()
    print("Atlas build seconds:", round(time.monotonic()-started,1), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--prepare":
        models(Path(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        build()
    else:
        raise SystemExit("Expected --prepare or --build with a temporary model directory")
