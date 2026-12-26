"""Independent negative controls for the offline release parity audit."""
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import audit_catalog_release as audit
from catalog_search import SearchIndexBuilder
from catalog_records import LocatorBuilder


def encoded(value):
    return json.dumps(value, separators=(",", ":")).encode()


class OfflineAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.base = self.home / "base"
        self.candidate = self.home / "candidate"
        self.pack = self.home / "catalog.pack"
        self.pack.write_bytes(b"fixture")
        self.evidence = self.home / "evidence"
        self.rows = [
            {"id": "api-0108", "kind": "api", "title": "Weather",
             "canonicalUrl": audit.SITE + "/record/api/api-0108",
             "metadataUrl": audit.SITE + "/api/v2/records/api/api-0108"},
            {"id": "a" * 24, "kind": "dataset", "title": "Observations",
             "canonicalUrl": audit.SITE + "/record/dataset/" + "a" * 24,
             "metadataUrl": audit.SITE + "/api/v2/records/dataset/" + "a" * 24},
        ]
        self.base.mkdir()
        children = []
        for group, urls in (
            ("apis", [self.rows[0]["canonicalUrl"]]),
            ("datasets", [self.rows[1]["canonicalUrl"]]),
            ("pages", [audit.SITE + "/"]),
        ):
            name = "sitemap-" + group + "-1.xml.gz"
            xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                   "".join("<url><loc>" + url + "</loc></url>" for url in urls) + "</urlset>").encode()
            (self.base / name).write_bytes(gzip.compress(xml, mtime=0))
            children.append(audit.SITE + "/" + name)
        xml = ('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
               "".join("<sitemap><loc>" + url + "</loc></sitemap>" for url in children) +
               "</sitemapindex>").encode()
        (self.base / "sitemap.xml").write_bytes(xml)
        (self.base / "googleb8eb0fb552c3fe7f.html").write_bytes(b"verification")
        manifest = {"counts": {"apis": 1, "datasets": 1}, "apis": {"parts": []},
                    "datasets": {"parts": []}, "lookup": {}}
        for kind, row in zip(("api", "dataset"), self.rows):
            name = "catalog/services/0001.json" if kind == "api" else "catalog/data/0001.jsonl.gz"
            raw = encoded({"records": [row]}) if kind == "api" else gzip.compress(encoded(row) + b"\n", mtime=0)
            self.write(name, raw)
            manifest[kind + "s"]["parts"].append({"url": audit.SITE + "/" + name, "bytes": len(raw),
                                                  "sha256": hashlib.sha256(raw).hexdigest(), "count": 1})
            builder = LocatorBuilder(kind)
            builder.add([row], 1)
            manifest["lookup"][kind] = sorted(builder.buckets)
            for asset, content in builder.assets():
                self.write(asset, content)
        self.write("catalog/index.json", encoded(manifest))
        builder = SearchIndexBuilder()
        for row in self.rows:
            builder.add(row)
        for name, value in builder.assets():
            self.write(name, value)
        shutil.copytree(self.base, self.candidate)
        self.actual = {(row["kind"], row["id"]): dict(row) for row in self.rows}
        self.corrupt_private_terms = False
        self.wrong_ordinal = False

    def write(self, path, data):
        target = self.base / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def check(self):
        test = self
        class FakeReader:
            def manifest(self):
                return json.loads((test.candidate / "catalog/index.json").read_bytes())
            def record(self, kind, identity):
                return test.actual.get((kind, identity))
            def record_at(self, ordinal):
                if test.wrong_ordinal:
                    return test.rows[1 - ordinal]
                row = test.rows[ordinal]
                return test.actual[(row["kind"], row["id"])]
            def read_asset(self, name):
                data = (test.candidate / name).read_bytes()
                if "/search/" in name and "/terms/" in name:
                    return b"corrupt" if test.corrupt_private_terms else lzma.compress(gzip.decompress(data))
                if "/search/" in name and "/rows/" in name:
                    raise AssertionError("Packed search summaries should not be accessed")
                return data
        with patch.dict(sys.modules, {"catalog_pack": types.SimpleNamespace(open_catalog=lambda _: FakeReader())}):
            return audit.run(self.base, self.candidate, self.pack, self.evidence,
                             expected_counts={"apis": 1, "datasets": 1},
                             expected_sitemap={"apis": 1, "datasets": 1, "pages": 1},
                             do_benchmark=False)

    def test_matching_release_passes(self):
        result = self.check()
        self.assertEqual(result["api_records"], 1)
        self.assertEqual(result["dataset_records"], 1)

    def test_wrong_id_is_rejected(self):
        self.actual[("api", "api-0108")]["id"] = "wrong-id"
        with self.assertRaisesRegex(ValueError, "Record differs"):
            self.check()

    def test_changed_url_is_rejected(self):
        self.actual[("dataset", "a" * 24)]["canonicalUrl"] = audit.SITE + "/other"
        with self.assertRaisesRegex(ValueError, "Record differs"):
            self.check()

    def test_missing_sitemap_is_rejected(self):
        (self.candidate / "sitemap-datasets-1.xml.gz").unlink()
        with self.assertRaisesRegex(ValueError, "child file set"):
            self.check()

    def test_packaged_search_corruption_is_rejected(self):
        search_file = next((self.candidate / "catalog/search").rglob("*.json.gz"))
        search_file.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "Asset mismatch"):
            self.check()

    def test_corrupt_private_search_terms_are_rejected(self):
        self.corrupt_private_terms = True
        with self.assertRaisesRegex(ValueError, "Private search term is corrupt"):
            self.check()

    def test_ordinal_record_mismatch_is_rejected(self):
        self.wrong_ordinal = True
        with self.assertRaisesRegex(ValueError, "Ordinal record differs"):
            self.check()

    def test_json_type_comparison_is_strict(self):
        self.assertFalse(audit.same_json({"value": True}, {"value": 1}))
        self.assertFalse(audit.same_json({"value": 1}, {"value": 1.0}))


if __name__ == "__main__":
    unittest.main()
