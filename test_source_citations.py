"""Keep verified citation evidence on the same record across HTML and JSON."""

import unittest

from catalog_facts import details_entity
from catalog_guidance import entry
from discovery_pages import fact_block
from source_citations import apply_correction, load_corrections


class SourceCitationTests(unittest.TestCase):
    def setUp(self):
        self.corrections = load_corrections()
        self.record = {
            "kind": "dataset",
            "id": "8bdc33b17520a5f166cc9e4c",
            "title": "Weather casualties in 2021",
            "provider": "Rajya Sabha",
            "catalog": "Open Government Data India",
            "catalog_key": "ogd",
            "identifier": "005d46a4-d358-480c-a4ca-921d1020c31f",
            "canonicalUrl": "https://commonindices.com/record/dataset/8bdc33b17520a5f166cc9e4c",
            "source": "https://api.data.gov.in/lists",
        }

    def test_provider_references_and_license_share_the_canonical_record(self):
        fixed = apply_correction(self.record, self.corrections)
        data = entry(fixed)
        self.assertEqual(data["canonicalUrl"], self.record["canonicalUrl"])
        self.assertEqual(data["source"], self.record["source"])
        self.assertEqual(data["source_references"], fixed["source_references"])
        self.assertEqual(data["license_url"], "https://data.gov.in/Godl")
        self.assertEqual(details_entity(fixed)["license"], data["license_url"])
        html = fact_block(fixed, (), None)
        self.assertIn("Rajya Sabha Question 976, Annexure II", html)
        self.assertIn("https://data.gov.in/Godl", html)

    def test_a_changed_canonical_prevents_the_correction(self):
        moved = {**self.record, "canonicalUrl": "https://commonindices.com/directory/datasets/other"}
        with self.assertRaisesRegex(ValueError, "canonical URL"):
            apply_correction(moved, self.corrections)

    def test_archive_replaces_hirak_live_claims_without_renaming_the_listing(self):
        original = {
            "kind": "api",
            "id": "community-397",
            "title": "Hirak Exchange Rates",
            "provider": "rates.hirak.site",
            "canonicalUrl": "https://commonindices.com/directory/apis/community-397",
            "source": "https://rates.hirak.site/",
            "access": "API key required",
        }
        fixed = apply_correction(original, self.corrections)
        self.assertEqual(fixed["canonicalUrl"], original["canonicalUrl"])
        self.assertEqual(fixed["provider"], original["provider"])
        self.assertEqual(fixed["access"], "Check with provider")
        self.assertTrue(fixed["source"].startswith("https://web.archive.org/"))
        self.assertIn("Archived Hirak documentation", fact_block(fixed, (), None))


if __name__ == "__main__":
    unittest.main()
