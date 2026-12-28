"""Check the newly published series in all three public representations."""

import json
from pathlib import Path
import unittest
from urllib.parse import urlencode

from catalog_records import Catalog, public_html
from catalog_search import search
from serve_extra import publication_rows

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


class PublishedListings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups, cls.counts = publication_rows(
            json.loads((ROOT / "report.json").read_bytes())
        )

    def test_checked_and_deduplicated(self):
        self.assertEqual(self.counts, {"apis": 13099, "datasets": 1012613})
        self.assertEqual([len(self.groups[k]) for k in ("api", "dataset")], [1234, 384])
        records = self.groups["api"] + self.groups["dataset"]
        for key in ("id", "title", "endpoint"):
            self.assertEqual(len({r[key].casefold() for r in records}), len(records))
        for r in records:
            self.assertTrue(r["source"].startswith("https://"))
            self.assertTrue(r["docs"] and r["verification"] and r["visual"]["source"])
            self.assertGreaterEqual(len(r["uses"]), 2)
            if r["endpoint"].startswith("http:"):
                self.assertNotIn("exampleUrl", r)

    @unittest.skipUnless(
        (DIST / "intake/summary.json").is_file(), "Run publish.py first"
    )
    def test_feed_search_and_interactive_identity(self):
        def read(name):
            return (DIST / name).read_bytes()

        store = Catalog(read)
        self.assertEqual(store.manifest()["counts"], self.counts)
        index = {r["id"]: r for r in json.loads(read("intake/summary.json"))}
        self.assertEqual(len(index), 1618)
        for kind, group in self.groups.items():
            for expected in group:
                key = expected["id"]
                row = store.record(kind, key)
                ui = json.loads(read("intake/" + key + ".json"))
                self.assertEqual(row["position"], index[key]["index"])
                for field in (
                    "id",
                    "position",
                    "kind",
                    "title",
                    "docs",
                    "uses",
                    "visual",
                    "interactiveUrl",
                    "canonicalUrl",
                    "metadataUrl",
                ):
                    self.assertEqual(row[field], ui[field], (key, field))
                self.assertNotIn("globalRow", ui)
            for sample in (group[0], group[-1]):
                key = sample["id"]
                page = search(urlencode({"q": key}), read, resolve=store.record)
                self.assertEqual([r["id"] for r in page["items"]], [key])
                self.assertIn(key.encode(), public_html(store.record(kind, key))[0])
