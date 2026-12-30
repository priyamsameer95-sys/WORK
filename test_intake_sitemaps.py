"""Regression checks for the append-only API sitemap projection."""
import gzip
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from discovery import maps
from discovery_pages import SITE
from intake_sitemaps import normalized_intake_maps
from sitemap_dates import LEDGER, normalized_maps


class IntakeSitemapTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dist = Path(temp.name)
        self.ledger = self.dist / "runtime" / LEDGER
        self.groups = {
            "pages": ["/", "/browse", "/directory"],
            "apis": [f"/record/api/ci-{2*i:06d}" for i in range(13099)],
            "datasets": [f"/record/dataset/{i:06d}" for i in range(10001)],
        }
        self.original = sorted(maps(self.groups))

    def write(self, keys):
        groups = dict(self.groups, apis=self.groups["apis"] + ["/record/api/" + key for key in keys])
        for name, raw in maps(groups):
            (self.dist / name).write_bytes(raw)

    def read(self, keys):
        return list(normalized_intake_maps(self.dist, self.ledger, keys))

    def test_new_chunk_and_sorted_interleaving(self):
        keys = [f"ci-{2*i+1:06d}" for i in reversed(range(6902))]
        self.write(keys)
        extra = self.dist / "sitemap-apis-3.xml.gz"
        self.assertTrue(extra.is_file())
        before = sorted(normalized_maps(self.dist, self.ledger))
        self.assertEqual(self.read([]), before)
        self.assertEqual(self.read(keys), self.original)
        self.assertEqual(self.read([]), before)

    def test_dates_checked_before_omitting_new_records(self):
        keys = ["ci-000001", "ci-099999"]
        self.write(keys)
        self.ledger.parent.mkdir()
        with sqlite3.connect(self.ledger) as db:
            db.execute("CREATE TABLE dates(url TEXT PRIMARY KEY, modified TEXT NOT NULL)")
            for path in ["/record/api/" + key for key in keys] + [
                    self.groups["apis"][0], self.groups["datasets"][-1], "/browse"]:
                db.execute("INSERT INTO dates VALUES (?, ?)", (SITE + path, "2025-01-02"))
        db.close()
        list(normalized_maps(self.dist, self.ledger, write=True))
        self.assertEqual(self.read(keys), self.original)
        path = self.dist / "sitemap-apis-1.xml"
        link = b"ci-000001</loc><lastmod>2025-01-02"
        self.assertIn(link, path.read_bytes())
        path.write_bytes(path.read_bytes().replace(link, link[:-1] + b"3"))
        with self.assertRaisesRegex(ValueError, "dated sitemap"):
            self.read(keys)

    def test_missing_repeated_and_invalid_ids(self):
        self.write(["ci-000001"])
        for keys in (["ci-000003"], ["ci-000001"] * 2, ["../directory"], ["ci-000001#"]):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                self.read(keys)
        path = self.dist / "sitemap-apis-1.xml"
        row = next(line for line in path.read_bytes().splitlines(True) if b"ci-000001" in line)
        path.write_bytes(path.read_bytes().replace(row, row + row))
        with self.assertRaisesRegex(ValueError, "duplicate canonical"):
            self.read(["ci-000001"])

    def test_does_not_hide_unapproved_changes(self):
        keys = ["ci-000001"]
        self.write(keys + ["ci-000003"])
        self.assertNotEqual(self.read(keys), self.original)
        self.write(keys)
        index = self.dist / "sitemap.xml"
        index.write_bytes(index.read_bytes().replace(b"apis-2.xml.gz", b"apis-7.xml.gz"))
        with self.assertRaisesRegex(ValueError, "sitemap index entries"):
            self.read(keys)
        self.write(keys)
        api = self.dist / "sitemap-apis-2.xml.gz"
        raw = api.read_bytes()
        changed = raw[:9] + b"\xff" + raw[10:]
        self.assertEqual(gzip.decompress(raw), gzip.decompress(changed))
        api.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "sitemap bytes"):
            self.read(keys)


if __name__ == "__main__":
    unittest.main()
