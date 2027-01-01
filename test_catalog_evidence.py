"""Regression tests for shared evidence on agent-facing catalog endpoints."""
import unittest
import json
from unittest.mock import patch

from catalog_facts import _guide_terms, compact, evidence_date, facts
from catalog_guidance import SITE, entry
from catalog_search import SearchIndexBuilder, search
from scale_pipeline import generate


def record(**changes):
    row = {"kind": "api", "id": "water-001", "title": "Groundwater",
           "provider": "Water Agency", "canonicalUrl": SITE + "/items/water-001",
           "source": "https://example.org/data", "reviewed": True,
           "description": "Look up groundwater levels.", "access": "No key"}
    row.update(changes)
    return row


class EvidenceTests(unittest.TestCase):
    def test_reviewed_groundwater_guidance_restores_action_and_sample(self):
        endpoint = "https://nwdp.nwic.gov.in/api/3/action/datastore_search"
        row = record(source="https://nwdp.nwic.gov.in/dataset/gwl", position=414,
                     endpoint=endpoint, exampleUrl=endpoint + "?resource_id=sample-id")
        guidance = entry(row)
        self.assertEqual(guidance["actionUrl"], "/#view=s&id=414&task=well")
        self.assertIn("Five complete years have not been verified", guidance["coverageNote"])
        self.assertEqual(guidance["preparedRequest"]["endpoint"], endpoint)
        self.assertEqual(guidance["preparedRequest"]["inputs"],
                         {"resource_id": "sample-id", "limit": "1", "q": "Rajasthan"})
        self.assertIn("Station", guidance["preparedRequest"]["output"]["exampleFields"])
        for bad in ("https://evil.example/api/3/action/datastore_search?resource_id=sample-id",
                    endpoint + "?token=secret&resource_id=sample-id", endpoint + "?limit=1"):
            self.assertNotIn("preparedRequest", entry({**row, "exampleUrl": bad}))
        self.assertNotIn("preparedRequest", entry({**row, "id": "other"}))

    def test_bulk_guidance_preserves_legacy_bytes_and_live_adds_evidence(self):
        row = record(id="fixture", canonicalUrl=SITE + "/items/fixture")
        expected = {"kind": "api", "id": "fixture", "title": "Groundwater",
                    "canonicalUrl": SITE + "/items/fixture", "provider": "Water Agency",
                    "source": "https://example.org/data", "level": "editorial",
                    "rule": "reviewed-guide", "question": "Groundwater",
                    "answer": "Look up groundwater levels.", "facts": [],
                    "action": "Read the examples and access notes in the guide.",
                    "caution": "Saved examples describe an earlier snapshot."}
        output, data = next(generate("api", json.dumps({"records": [row]}).encode()))
        self.assertEqual(output, expected)
        self.assertEqual(data, json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode())
        self.assertEqual(entry(row)["reuse_status"], "unknown")

    def test_real_water_guide_licence_reaches_agent_results(self):
        row = record()
        with patch("catalog_facts._reviewed_terms", return_value=_guide_terms()):
            search, guide = compact(row), entry(row)
        self.assertEqual(search["license"], guide["license"])
        self.assertIn("resource-specific reuse terms", guide["license"])

    def test_indexed_search_contains_same_reviewed_licence_as_guidance(self):
        row = record(metadataUrl=SITE + "/api/v2/records/api/water-001")
        with patch("catalog_facts._reviewed_terms", return_value=_guide_terms()):
            builder = SearchIndexBuilder()
            builder.add(row)
            assets = dict(builder.assets())
            page = search("q=groundwater", assets.__getitem__, resolve_ordinal=lambda ordinal: row)
            self.assertEqual(page["items"][0]["license"], entry(row)["license"])
            self.assertEqual(page["items"][0]["reuse_status"], "unknown")

    def test_exact_id_search_contains_reviewed_licence_and_health(self):
        row = record(metadataUrl=SITE + "/api/v2/records/api/water-001")
        health = {"source_status": "verified", "check_scope": "api_sample",
                  "last_checked_at": "2026-12-28T12:00:00Z",
                  "last_verified_at": "2026-12-28T12:00:00Z"}
        with patch("catalog_facts._reviewed_terms", return_value=_guide_terms()), \
             patch("catalog_search.lookup", return_value=health):
            builder = SearchIndexBuilder()
            builder.add(row)
            assets = dict(builder.assets())
            result = search("q=water-001", assets.__getitem__,
                            resolve=lambda kind, key: row)["items"][0]
        self.assertIn("resource-specific reuse terms", result["license"])
        self.assertEqual(result["reuse_status"], "unknown")
        self.assertEqual(result["source_status"], "verified")

    @patch("catalog_facts._reviewed_terms", return_value={
        "/items/water-001": {"license": "Other (Open); check resource terms"}})
    def test_reviewed_terms_are_consistent_across_search_and_guidance(self, _terms):
        row = record()
        search, guide = compact(row), entry(row)
        self.assertEqual(search["kind"], search["type"])
        self.assertEqual(search["license"], guide["license"])
        self.assertEqual(search["license"], "Other (Open); check resource terms")

    def test_source_coverage_is_not_confused_with_check_date(self):
        row = record(coverage_start="2010", coverage_end="2014-02", license="CC BY 4.0",
                     license_url="https://example.org/license")
        health = {"last_checked_at": "2026-12-28T10:00:00Z", "source_status": "verified",
                  "check_scope": "download"}
        with patch("catalog_facts._reviewed_terms", return_value={}), patch("source_health.lookup", return_value=health):
            search, guide = compact(row), entry(row)
        for key in ("coverage_start", "coverage_end", "last_checked_at", "source_status",
                    "check_scope", "license", "license_url"):
            self.assertEqual(search[key], guide[key])
        self.assertEqual(guide["coverage_end"], "2014-02")
        self.assertNotIn("last_verified_at", guide)
        self.assertNotIn("updated_at", guide)

    def test_missing_or_invalid_facts_remain_unknown(self):
        row = record(coverage_end="2025-02-30", published_at="nonsense",
                     license_url="https://user:password@example.org/",
                     last_verified_at="2026-01-01T10:00:00")
        with patch("catalog_facts._reviewed_terms", return_value={}):
            result = facts(row, health={})
        for key in ("coverage_end", "published_at", "license_url", "last_verified_at",
                    "license"):
            self.assertNotIn(key, result)
        self.assertEqual(result["reuse_status"], "unknown")

    def test_date_validation_preserves_precision(self):
        self.assertEqual(evidence_date("2020"), "2020")
        self.assertEqual(evidence_date("2020-02"), "2020-02")
        self.assertEqual(evidence_date("2020-02-29"), "2020-02-29")
        self.assertIsNone(evidence_date("2019-02-29"))


if __name__ == "__main__":
    unittest.main()
