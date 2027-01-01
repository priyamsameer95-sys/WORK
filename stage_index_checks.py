"""Add the real instant-search bootstrap to an offline browser test fixture.

The normal non-Atlas build does not inject instant_boot.js. Testing that HTML
against the production CSP would reject an inline script with a different hash.
Build the fixture from local public catalogue results. Never modify a deployment,
the production policy, an Atlas build, the pack, ranking or a search endpoint.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
import zlib

from atlas_snapshots import bootstrap, public_topics
from catalog_http import LazyCatalog, dispatch


def stage(root):
    site = root / "dist"
    home = site / "index.html"
    runtime = root / "catalog_runtime"
    if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV") or (runtime / "atlas-ready.json").exists()
            or home.is_symlink() or site.is_symlink()):
        raise ValueError("Use a disposable non-Atlas local build for this fixture")
    original = home.read_text()
    if 'id="ci-public-topics"' in original:
        raise ValueError("Start from a freshly staged homepage")
    catalog = LazyCatalog(runtime / "catalog.pack")
    try:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "public-topics.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE snapshots(q TEXT PRIMARY KEY, kind TEXT, payload BLOB)")
                for topic in public_topics(site):
                    query = urlencode({"q": topic, "limit": 4})
                    status, _, data = dispatch(catalog, "/api/v2/search", query)
                    if status != 200:
                        raise ValueError("Cannot build the offline topic fixture")
                    hits = json.loads(data)["items"]
                    payload = zlib.compress(json.dumps({"results": hits}).encode())
                    db.execute("INSERT INTO snapshots VALUES (?, 'all', ?)", (topic, payload))
            staged = bootstrap(original, path)
    finally:
        if catalog._store:
            catalog._store.close()
    # Write only the disposable test output. The application build is unchanged.
    home.write_text(staged)


if __name__ == "__main__":
    stage(Path(__file__).resolve().parent)
