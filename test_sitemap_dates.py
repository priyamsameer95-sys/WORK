"""Exercise actual snapshot diffs and sitemap publishing without a full catalog build."""
from contextlib import closing
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from discovery import NS, SITE, maps, robots_txt
import release_assets
from scale_diff import ChangeIndex
from scale_pipeline import STATE
from sitemap_dates import apply_lastmod, LEDGER


class SitemapDates(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.previous = self.root / "none"

    def build(self, label, records):
        dist = self.root / label / "dist"
        private = dist.parent / "catalog_runtime"
        dist.mkdir(parents=True)
        private.mkdir()
        if self.previous.exists():
            shutil.copy2(self.previous / STATE, private / STATE)
        with ChangeIndex(private / STATE) as index:
            for path, digest in records.items():
                _, _, kind, identity = path.split("/")
                index.add(kind, identity, SITE + path, digest)
            index.finish()
        groups = {kind + "s": [p for p in records if p.startswith("/record/" + kind + "/")]
                  for kind in ("api", "dataset")}
        controls = dict(maps(groups))
        controls["googleb8eb0fb552c3fe7f.html"] = b"google-site-verification: googleb8eb0fb552c3fe7f.html"
        controls["robots.txt"] = robots_txt()
        original = sha256()
        for name, payload in sorted(controls.items()):
            (dist / name).write_bytes(payload)
            fingerprint = (bytes.fromhex(release_assets.OLD_ROBOTS) if name == "robots.txt"
                           else sha256(payload).digest())
            original.update(name.encode() + b"\0" + fingerprint)
        apply_lastmod(dist, private, self.previous)
        self.previous = private
        self.pin = original.hexdigest()
        with patch.object(release_assets, "DISCOVERY_TREE", self.pin):
            release_assets.verify_discovery_files(dist)
        return dist

    @staticmethod
    def dates(dist):
        result = {}
        for path in dist.glob("sitemap-*.xml*"):
            raw = path.read_bytes()
            records = ET.fromstring(gzip.decompress(raw) if path.suffix == ".gz" else raw)
            for record in records:
                value = record.findtext(f"{{{NS}}}lastmod")
                if value:
                    result[record.findtext(f"{{{NS}}}loc")] = value
        return result

    def test_cold_then_changed_added_unchanged_and_removed(self):
        today = datetime.now(timezone.utc).date().isoformat()
        records = {f"/record/dataset/{i:05}": "initial" for i in range(10001)}
        self.assertEqual(self.dates(self.build("cold", records)), {})
        dataset, api = "/record/dataset/10000", "/record/api/api-0108"
        records[dataset] = "changed"
        records[api] = "added"
        dist = self.build("revised", records)
        self.assertEqual(self.dates(dist), {SITE + dataset: today, SITE + api: today})
        self.assertEqual(len(ET.parse(dist / "sitemap.xml").getroot()), 3)
        with closing(sqlite3.connect(self.previous / LEDGER)) as db, db:
            db.execute("UPDATE dates SET modified='2022-03-04'")
        del records[api]
        self.assertEqual(self.dates(self.build("unchanged", records)), {SITE + dataset: "2022-03-04"})

    def test_only_exact_verified_dates_may_change_pinned_bytes(self):
        records = {"/record/api/api-0108": "initial"}
        self.build("cold", records)
        records["/record/api/api-0108"] = "changed"
        dist = self.build("revised", records)
        with patch.object(release_assets, "DISCOVERY_TREE", self.pin):
            for name, old, new in (("robots.txt", b"Disallow", b"Allow"),
                                   ("sitemap-apis-1.xml", b"api-0108", b"api-0109"),
                                   ("sitemap-apis-1.xml", b"<lastmod>", b"<lastmod>2020-01-02</lastmod><lastmod>"),
                                   ("sitemap-apis-1.xml", self.dates(dist).popitem()[1].encode(), b"2022-03-04")):
                with self.subTest(name=name, change=old):
                    path = dist / name
                    raw = path.read_bytes()
                    path.write_bytes(raw.replace(old, new))
                    with self.assertRaises(ValueError):
                        release_assets.verify_discovery_files(dist)
                    path.write_bytes(raw)
