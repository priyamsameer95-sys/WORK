"""Check the newly published series in all three public representations."""

from collections import defaultdict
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
        self.assertEqual(self.counts, {"apis": 13121, "datasets": 1012667})
        self.assertEqual([len(self.groups[k]) for k in ("api", "dataset")], [1256, 438])
        records = self.groups["api"] + self.groups["dataset"]
        for key in ("id", "title"):
            self.assertEqual(len({r[key].casefold() for r in records}), len(records))
        for r in records:
            self.assertTrue(r["source"].startswith("https://"))
            self.assertTrue(r["docs"] and r["verification"] and r["visual"]["source"])
            self.assertGreaterEqual(len(r["uses"]), 2)
            if r["endpoint"].startswith("http:"):
                self.assertNotIn("exampleUrl", r)

    def test_shared_endpoints_have_distinct_publisher_resources(self):
        by_url = defaultdict(list)
        by_id = {}
        for group in self.groups.values():
            for r in group:
                by_url[r["endpoint"].casefold()].append(r["id"])
                by_id[r["id"]] = r
        workbooks = {
            "ci-agri-in-crop-master": "Crops Master.xlsx",
            "ci-agri-in-crop-vernacular": "Vernacular names.xlsx",
        }
        exports = {
            "ci-agri-in-central-map-registry": "ci-agri-map-coverage",
            "ci-agri-in-district-map-quality": "ci-agri-district-coverage",
            "ci-agri-in-district-map-status": "ci-agri-district-status",
            "ci-agri-in-village-map-status": "ci-agri-district-village",
        }
        shared = {frozenset(ids) for ids in by_url.values() if len(ids) > 1}
        self.assertEqual(shared, {frozenset(workbooks)} | {frozenset(p) for p in exports.items()})
        for key, filename in workbooks.items():
            self.assertEqual(by_id[key]["kind"], "dataset")
            self.assertIn("Archive member " + filename, by_id[key]["inputs"])
        for download, service in exports.items():
            self.assertEqual(by_id[download]["kind"], "dataset")
            self.assertIn("XLSX", by_id[download]["format"])
            self.assertEqual(by_id[service]["kind"], "api")
            self.assertEqual(by_id[service]["format"], "JSON")

    def test_agricultural_references_contain_only_metadata(self):
        apis = self.groups["api"][1234:]
        datasets = self.groups["dataset"][384:]
        self.assertEqual((len(apis), len(datasets)), (22, 54))
        self.assertEqual([r["id"] for r in apis if r["access"] == "API key required"],
                         ["ci-agrodatacube-fields"])
        for row in apis + datasets:
            self.assertEqual(row["visual"]["type"], "structure")
            self.assertNotIn("sample", row)
            self.assertNotIn("points", row["visual"])
            self.assertEqual(row["source_url"], row["source"])
            self.assertEqual(row["documentation"], row["docs"])
        for row in apis:
            if row["access"] == "API key required":
                self.assertNotIn("exampleUrl", row)
            else:
                self.assertIn(row["access"], {"Keyless index", "No API key required"})

    @unittest.skipUnless(
        (DIST / "intake/summary.json").is_file(), "Run publish.py first"
    )
    def test_feed_search_and_interactive_identity(self):
        def read(name):
            return (DIST / name).read_bytes()

        store = Catalog(read)
        self.assertEqual(store.manifest()["counts"], self.counts)
        index = {r["id"]: r for r in json.loads(read("intake/summary.json"))}
        self.assertEqual(len(index), 1694)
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
