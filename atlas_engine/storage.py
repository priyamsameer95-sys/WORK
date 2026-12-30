"""One pinned catalog pack behind both the upstream and experimental retrieval paths."""

from pathlib import Path
import hashlib
import json
import sqlite3
import threading

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "catalog_runtime"

import catalog_search as v2
from catalog_pack import open_catalog
from catalog_facts import facts as facts
from catalog_guidance import clean_source as clean_source
from source_citations import load_corrections, apply_correction
from source_coverage import reviewed_coverage as reviewed_coverage
from source_health import read_snapshot as read_snapshot, rank_status as rank_status

SCHEMA = 1
fold = v2._fold


def key(row):
    return row["kind"] + ":" + row["id"]


class Catalog:
    def __init__(self, path=DATA / "catalog.pack"):
        self.raw = open_catalog(path)
        self.release = self.raw.info["searchRelease"]
        self.counts = self.raw.info["counts"]
        self.total = sum(self.counts.values())
        self.edits = load_corrections()
        self.version = (
            self.release
            + "."
            + hashlib.sha256(json.dumps(self.edits, sort_keys=True).encode()).hexdigest()[:10]
        )

    def correct(self, row):
        if row and key(row) in self.edits:
            return apply_correction(row, self.edits.copy())
        return row

    def by_id(self, kind, identity):
        return self.correct(self.raw.record(kind, identity))

    def at(self, index):
        return self.correct(self.raw.record_at(index))

    def close(self):
        self.raw.close()


class Store(Catalog):
    def __init__(self, directory=DATA):
        super().__init__(directory / "catalog.pack")
        self.path = directory / "index.sqlite"
        self.local = threading.local()
        self.meta = dict(self.db.execute("select name,value from meta"))
        if self.meta["catalog"] != self.version or int(self.meta["schema"]) != SCHEMA:
            raise ValueError("Index and catalog differ. Run build.py before starting.")

    @property
    def db(self):
        if not hasattr(self.local, "db"):
            db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA cache_size=-16000")
            db.execute("PRAGMA mmap_size=134217728")
            self.local.db = db
        return self.local.db

    @property
    def atlas(self):
        if not hasattr(self.local, "atlas"):
            from .atlas_index import VERSION

            uri = (self.path.parent / "atlas.sqlite").resolve().as_uri()
            db = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)
            db.row_factory = sqlite3.Row
            info = dict(db.execute("SELECT k,v FROM meta"))
            if info["catalog"] != self.version or info["schema"] != VERSION:
                db.close()
                raise ValueError("Rebuild the Atlas evidence index with atlas_index.py")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA mmap_size=536870912")
            db.execute("PRAGMA cache_size=-12000")
            self.local.atlas = db
        return self.local.atlas

    def close_reader(self):
        if hasattr(self.local, "atlas"):
            self.local.atlas.close()
            del self.local.atlas
        if hasattr(self.local, "db"):
            self.local.db.close()
            del self.local.db

    def close(self):
        self.close_reader()
        super().close()
