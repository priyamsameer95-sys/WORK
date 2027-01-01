"""Offline checks of the fields used by search cards, filters and typed aliases."""
from copy import deepcopy
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from catalog_atlas import search
from catalog_search import MANIFEST
from search_evidence import public_evidence
from test_catalog_search import build, record


class SearchEvidence(unittest.TestCase):
    def test_instant_action_matches_full_record_without_copying_input_defaults(self):
        from atlas_engine.retrieval import card
        row = record("api", "weather", "Weather", 202, source="https://api.meteo.lt/",
                     access="No API key required", previewControls=[{"default": "private test value"}])
        hit = card(row, 1, [])
        self.assertNotIn("private test value", json.dumps(hit))
        for payload in (row, hit):
            self.assertEqual(public_evidence(payload)["actionUrl"], "/#view=s&id=202&section=request")
        row.pop("previewControls")
        self.assertEqual(public_evidence(card(row, 1, []))["actionUrl"], row["source"])

    def test_reviewed_sample_and_health_are_independent_of_observation_dates(self):
        row = record("api", "water-001", "Groundwater", 0, provider="Central Ground Water Board",
                     source="https://nwdp.nwic.gov.in/dataset/gwl", access="No API key required",
                     date="2025-01-01", snapshot="2026-03-27", evidence=[{"type": "citation"}])
        health = dict(check_scope="api_sample", last_verified_at="2025-11-03T12:00:00Z", source_status="stale")
        with patch("source_health.lookup", return_value=health), patch("source_coverage.lookup_coverage", return_value={}):
            summary = public_evidence(row)
        self.assertEqual(summary["verification_tier"], "observed")
        self.assertEqual(summary["health_status"], "stale")
        self.assertEqual(summary["auth_type"], "none")
        self.assertEqual(summary["actionUrl"], "/#view=s&id=0&task=well")
        self.assertEqual(summary["sourceHost"], "nwdp.nwic.gov.in")
        self.assertIn("Five complete years have not been verified", summary["coverageNote"])
        self.assertIsNone(summary["obs_start"])
        self.assertIsNone(summary["obs_end"])
        self.assertIsNone(summary["spdx"])

    def test_metadata_index_does_not_imply_keyless_data_or_successful_checks(self):
        row = record("api", "catalog-a", "Weather", 184, source="https://weather.gov/collections",
                     access="Keyless index", protocol="OGC API Features", license="Check resource terms")
        hit = dict(row)
        hit["evidence"] = {key: hit.pop(key) for key in ("protocol", "license")}
        hit["evidence"].update(source_status="verified", private="internal")
        summary = public_evidence(hit)
        self.assertEqual(summary, public_evidence(row))
        self.assertEqual(summary["verification_tier"], "spec_backed")
        self.assertEqual(summary["auth_type"], "metadata_only")
        self.assertEqual(summary["health_status"], "unverified")
        self.assertEqual(summary["actionUrl"], "/#view=s&id=184&section=request")
        self.assertIn("may require credentials", summary["accessNote"])
        self.assertIsNone(summary["spdx"])
        self.assertNotIn("internal", json.dumps(summary))

    def test_unknown_or_invalid_evidence_is_never_promoted(self):
        row = record("dataset", "dates", "2012–2020 release", access="Check access",
                     source="https://huggingface.co/datasets/org/data", license="cc-by-4.0",
                     coverage_start="2018-02", coverage_end="2019")
        summary = public_evidence(row)
        self.assertEqual((summary["obs_start"], summary["obs_end"]), ("2018-02", "2019"))
        self.assertEqual(summary["verification_tier"], "stub")
        self.assertEqual(summary["auth_type"], "unverified")
        self.assertEqual(summary["sourceRole"], "repository")
        self.assertNotIn("originalPublisher", summary)
        self.assertEqual(summary["spdx"], "CC-BY-4.0")
        for first, last in (("2019", "2018-04"), ("2019-02-29", "2019"), ("2019", None)):
            with self.subTest(first=first, last=last):
                summary = public_evidence(dict(row, coverage_start=first, coverage_end=last))
                self.assertIsNone(summary["obs_start"])
                self.assertIsNone(summary["obs_end"])

    def test_credential_or_untrusted_action_does_not_leak_into_source_links(self):
        for url in ("https://user:pass@weather.gov/", "https://weather.gov/?api%255Fkey=secret",
                    "https://weather.gov/?next=https%3A%2F%2Fprivate.test", "javascript:alert(1)"):
            with self.subTest(url=url):
                row = record("api", "example", "Weather", source=url, actionUrl=url, access="API key required")
                summary = public_evidence(row)
                self.assertEqual(summary["auth_type"], "api_key")
                self.assertFalse({"sourceHost", "source_url", "actionUrl", "originalUrl"}.intersection(summary))

    def test_instant_filters_cover_every_hit_without_resolving_packed_records(self):
        hits = [record("dataset", f"weather-{i}", "Weather", i, source="https://data.gov/weather",
                       provider="Office", access="Open access", description="Monthly rainfall",
                       matchStatus="partial", unconfirmed=["place"], scopeNote="Location uncertain.",
                       evidence={"coverage_start": "2010", "coverage_end": "2020", "license": "mit"},
                       components={"diagnostics": "internal"}) for i in range(16)]
        saved = deepcopy(hits)
        assets = build(hits)
        ranked = {"release": json.loads(assets[MANIFEST])["release"], "ranker": "v1",
                  "results": hits, "answer": {"status": "partial", "text": "Review", "citations": []},
                  "notes": []}
        runtime = SimpleNamespace(is_enabled=lambda: True, ranked_search=Mock(return_value=ranked))
        resolve = Mock(side_effect=AssertionError("Unexpected packed-record access"))
        read = Mock(side_effect=assets.__getitem__)
        with patch.dict(sys.modules, atlas_runtime=runtime):
            page = search("q=weather", read, resolve, resolve, resolve, instant=True)
        read.assert_called_once_with(MANIFEST)
        resolve.assert_not_called()
        self.assertEqual(hits, saved)
        self.assertEqual(len(page["items"]), len(hits))
        for hit, item in zip(hits, page["items"]):
            self.assertEqual(item["id"], hit["id"])
            self.assertEqual(item["url"], hit["canonicalUrl"])
            self.assertEqual(item["description"], hit["description"])
            self.assertEqual(item["source_url"], hit["source"])
            self.assertEqual(item["obs_start"], "2010")
            self.assertEqual(item["spdx"], "MIT")
            self.assertEqual(item["unconfirmed"], ["place"])
            self.assertEqual(item["matchStatus"], "partial")
            self.assertNotIn("evidence", item)
            self.assertNotIn("components", item)
