"""Offline regression tests for the public URL freeze guard."""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import audit_release_urls as guard


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())


def catalog(root, update=None):
    manifest = {"counts": {"apis": 1, "datasets": 1}}
    for kind, path in (("api", "catalog/services/0001.json"), ("dataset", "catalog/data/0001.jsonl.gz")):
        row = dict(id=kind + "-one", kind=kind, title="sample")
        row.update({key: f"{guard.SITE}/{kind}/{key}" for key in guard.ADDRESSES})
        if update:
            row.update(update.get(kind, {}))
        if kind == "api":
            data = json.dumps({"records": [row]}).encode()
        else:
            data = gzip.compress((json.dumps(row)+"\n").encode(), mtime=0)
        write(root, path, data)
        part = dict(count=1, url=guard.SITE+"/"+path, bytes=len(data), sha256=sha256(data).hexdigest())
        manifest[kind+"s"] = {"parts": [part]}
    write(root, "catalog/index.json", json.dumps(manifest))


class TestReleaseURLs(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base, self.new, self.out = [Path(tmp.name)/d for d in ("reference", "candidate", "evidence")]
        for name in (*guard.CONTROLS, "records/ui/app.js", "catalog/search/v2-001/rows/index", "old.css"):
            write(self.base, name, "original")
        self.html = ('<link rel="canonical" href="/old"><meta name="robots" content="index">'
                     '<a name="legacy"></a><div id="main"></div>')
        write(self.base, "index.html", self.html)
        namespace = guard.N[1:-1]
        index = []
        for collection, count in (("pages", 1), ("apis", 2), ("datasets", 102)):
            for part in range(1, count+1):
                name = f"sitemap-{collection}-{part}.xml" + (".gz" if part > 1 else "")
                xml = f'<urlset xmlns="{namespace}"><url><loc>{guard.SITE}/{collection}/{part}</loc></url></urlset>'
                write(self.base, name, gzip.compress(xml.encode(), mtime=0) if part > 1 else xml)
                index.append(f"<sitemap><loc>{guard.SITE}/{name}</loc></sitemap>")
        write(self.base, "sitemap.xml", f'<sitemapindex xmlns="{namespace}">{"".join(index)}</sitemapindex>')
        catalog(self.base)
        copytree(self.base, self.new)
        for key, value in (("TREE", guard.fingerprint(guard.inventory(self.base))), ("EXPECTED", {"api": 1, "dataset": 1})):
            mock = patch.object(guard, key, value)
            mock.start()
            self.addCleanup(mock.stop)

    def check(self, expected="FAIL"):
        result = guard.audit(self.base, self.new, self.out)
        self.assertEqual(result["status"], expected, result["errors"])
        self.assertEqual(result, json.loads((self.out / "release-urls.json").read_bytes()))
        return result

    def test_enrichment_and_new_assets(self):
        write(self.new, "index.html", self.html + '<div id="cite">Citation</div>')
        write(self.new, "catalog/search/v2-002/rows/index", "new")
        catalog(self.new, {"dataset": {"citation": "new"}, "api": {"title": "updated"}})
        result = self.check("PASS")
        self.assertEqual(result["catalog"]["identical"], dict.fromkeys(guard.ADDRESSES, 2))
        self.assertEqual(result["sitemaps"]["identical"], 106)
        with (self.out / "sitemap-hashes.csv").open(encoding="utf-8-sig") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 106)

    def test_frozen_files_and_missing_url(self):
        for name in (*guard.CONTROLS, "records/ui/app.js", "catalog/search/v2-001/rows/index"):
            write(self.new, name, "changed")
        (self.new / "old.css").unlink()
        self.assertEqual(self.check()["failureCount"], 5)

    def test_sitemap_bytes_and_inventory(self):
        names = ["sitemap.xml", "sitemap-apis-2.xml.gz", "sitemap-extra.xml"]
        for name in names:
            write(self.new, name, "different")
        self.assertEqual(set(self.check()["sitemaps"]["changed"]), set(names))

    def test_html_signal_loss(self):
        write(self.new, "index.html", self.html.replace("/old", "/new").replace("index", "noindex").replace("legacy", "other"))
        self.assertEqual(self.check()["failureCount"], 3)
        write(self.new, "index.html", self.html + '<div id="main"></div>')
        self.assertEqual(self.check()["staticHtml"]["anchorChanges"], 1)

    def test_existing_search_snippet_changes(self):
        write(self.new, "index.html", self.html + '<title>Changed</title><meta name="description" content="Override">')
        changes = self.check()["staticHtml"]
        self.assertEqual((changes["titleChanges"], changes["descriptionChanges"]), (1, 1))

    def test_changed_addresses(self):
        catalog(self.new, {"api": {"canonicalUrl": "/wrong"}, "dataset": {"metadataUrl": "/wrong", "interactiveUrl": "/wrong"}})
        self.assertEqual(self.check()["failureCount"], 3)

    def test_changed_identity_or_corrupt_data(self):
        catalog(self.new, {"dataset": {"id": "new-id"}})
        self.assertIn("ordinal 1", self.check()["errors"][0])
        write(self.new, "catalog/services/0001.json", "{}")
        self.assertIn("checksum", self.check()["errors"][0])

    def test_wrong_baseline_and_unsafe_output(self):
        write(self.base, "old.css", "tampered")
        self.assertIn("locked", self.check()["errors"][0])
        with self.assertRaises(ValueError):
            guard.audit(self.base, self.new, self.new / "evidence")


if __name__ == "__main__":
    unittest.main()
