"""Build-time checks for the public machine-readable service catalog."""
import json
import re
import unittest
from urllib.parse import urlsplit

import discovery_apis as discovery


class DiscoveryAPIs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(discovery.iter_apis())
        cls.by_id = {r["id"]: r for r in cls.rows}

    def test_search_membership_and_deep_links(self):
        pack = json.loads((discovery.ROOT / "expansion.json").read_bytes())
        stats = pack["stats"]
        positions = {r["position"] for r in self.rows}
        hidden = set(map(int, pack["suppressed"]["s"]))
        self.assertEqual(len(self.rows), stats["apis"])
        self.assertEqual(len(self.by_id), len(self.rows))
        self.assertEqual(positions, set(range(stats["original"]["apis"] + stats["added"]["apis"])) - hidden)
        self.assertTrue(all(r["source"] and r["title"] and r["provider"] for r in self.rows))

    def test_documented_examples_and_guide_mapping(self):
        forecast = self.by_id["community-0"]
        self.assertIn("Rain forecast", forecast["tasks"])
        self.assertEqual(forecast["format"], "JSON")
        self.assertIn("latitude", forecast["parameters"])
        self.assertEqual(urlsplit(forecast["exampleUrl"]).path, "/v1/forecast")
        self.assertEqual(forecast["endpoint"], "https://api.open-meteo.com/v1/forecast")
        for record in self.rows:
            if "exampleUrl" in record:
                self.assertEqual(record["method"], "GET")
                self.assertIn(record["access"], {"No API key required", "No key"})
            for control in record.get("previewControls", ()):
                self.assertIn(control["name"], record["parameters"])
                self.assertNotIn("default", control)
        self.assertIn("Temperature (AoC)", self.by_id["water-004"]["outputs"])
        self.assertNotIn("exampleUrl", self.by_id["api-0034"])
        self.assertNotIn("inputNotes", self.by_id["api-0130"])

    def test_workbook_examples_require_evidence(self):
        for key in ("public-fi-001","api-0003","api-0028","public-dk-006-2","public-dk-001"):
            self.assertNotIn("exampleUrl", self.by_id[key])
        for key in ("api-0319","api-0158"):
            self.assertEqual(self.by_id[key]["exampleCheck"]["http"],200)
            self.assertIn("SELECT",self.by_id[key]["exampleUrl"])
        self.assertEqual(self.by_id["api-0084"]["listingType"],"Access reference")
        self.assertEqual(self.by_id["public-in-034"]["operationCount"],80)

    def test_credentials_and_local_addresses_omitted(self):
        for url in ("http://localhost:5000/test", "https://127.0.0.1/", "https://user@example.org/",
                    "https://example.org/?to=user%40example.org", "https://test.localhost/foo",
                    "https://example.org/lookup?token=fake", "https://example.org/?a%70i-key=test",
                    "https://example.org/?callback=https%3A%2F%2Fexample.org",
                    "https://example.org/?q=%73ession%3Dtest", "javascript:alert(1)"):
            self.assertEqual(discovery._link(url), "")
        unsafe = re.compile(r"localhost|127\.0\.0\.1|api[-_]?key\s*=|[?&](?:token|signature|session)=", re.I)
        for record in self.rows:
            text = json.dumps(record, ensure_ascii=False)
            self.assertIsNone(unsafe.search(text), record["id"])
            self.assertIsNone(discovery._EMAIL.search(text), record["id"])

    def test_reviewed_metadata_reports_distinct_preview_outcomes(self):
        namedesk = self.by_id["community-1901"]
        self.assertEqual(namedesk["previewCheck"]["result"], "passed")
        self.assertEqual(namedesk["documentedOperations"]["source"], "https://namedesk.app/openapi.json")
        self.assertEqual(namedesk["documentedOperations"]["operations"][0]["path"], "/v1/stats/tlds/{tld}/months")
        self.assertEqual(self.by_id["community-1798"]["previewCheck"]["result"], "server")
        retired = self.by_id["community-54"]
        self.assertEqual(retired["previewCheck"]["result"], "withdrawn")
        self.assertNotIn("exampleUrl", retired)

    def test_documentation_for_common_search_tasks(self):
        uk = self.by_id["community-1579"]
        self.assertEqual(uk["access"], "API key required")
        self.assertTrue(uk["source"].endswith("/search/search-companies"))
        for key, field in (("community-1579", "company_number"),
                           ("community-1720", "promptFeedback.blockReason"),
                           ("us-govinfo", "offsetMark=*")):
            row = self.by_id[key]
            note = row["providerNote"]
            self.assertIn(field, " ".join(note["facts"]))
            self.assertTrue(note["source"].startswith("https://"))
            self.assertFalse(row["reviewed"])
            self.assertNotIn("exampleUrl", row)

    def test_eligibility_and_provenance(self):
        self.assertTrue(discovery.indexable(self.by_id["community-0"]))
        self.assertTrue(discovery.indexable(self.by_id["api-0001"]))
        self.assertFalse(discovery.indexable(dict(self.by_id["api-0001"], sharedDescription=True)))
        self.assertFalse(discovery.indexable(dict(self.by_id["api-0001"], description="API data")))
        self.assertEqual(self.by_id["kr-15086823"]["format"], "XML")
        attributed = [r for r in self.rows if r["id"].startswith("world-v3-")]
        self.assertTrue(attributed)
        self.assertTrue(all(r["metadataSource"] and "CC BY" in r["metadataCredit"] for r in attributed))
        self.assertFalse(any(map(discovery.indexable, attributed)))


if __name__ == "__main__":
    unittest.main()
