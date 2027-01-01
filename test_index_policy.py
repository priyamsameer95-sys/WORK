"""Offline Day 1 fixtures. Never use a provider account or network client."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from index_policy import ACCESS, CONTEXT, DESCRIPTION, HEALTH, score_record, safe_provider_url


AT = datetime(2027, 1, 1, tzinfo=timezone.utc)
DESCRIPTION_120 = (
    "Compare monthly precipitation measurements across reporting districts. "
    "Each row includes observation dates, station identifiers and rainfall totals."
)[:120]
BASE = dict(kind="api", id="rain", title="Monsoon",
            source="https://data.gov.in/catalog/rainfall", access="Free API key",
            description=DESCRIPTION_120, provider="Weather Office", topic="Weather",
            endpoint="https://api.data.gov.in/observations?region=west")
PROBE = dict(check_scope="api_sample", source_status="verified", url=BASE["endpoint"],
             last_checked_at=AT.isoformat(), last_verified_at="2027-01-01T00:00:00Z")


class TestRecordPolicy(unittest.TestCase):
    def test_all_64_prd_fixtures(self):
        # Literal expected values from the QA matrix T00 through T31.
        ordinary = (0, 15, 15, 30, 20, 35, 35, 50, 25, 40, 40, 55, 45, 60, 60, 75,
                    25, 40, 40, 55, 45, 60, 60, 75, 50, 65, 65, 80, 70, 85, 85, 100)
        featured = (15, 15, 30, 30, 35, 35, 50, 50, 40, 40, 55, 55, 60, 60, 75, 75,
                    40, 40, 55, 55, 60, 60, 75, 75, 65, 65, 80, 80, 85, 85, 100, 100)
        self.assertEqual(len(DESCRIPTION_120), 120)
        for member, scores in ((False, ordinary), (True, featured)):
            for case, points in enumerate(scores):
                with self.subTest(case=f"T{case:02}", featured=member):
                    row = BASE.copy()
                    for flag, field in [(16, "source"), (8, "description"), (4, "access"), (2, "topic")]:
                        if not case & flag:
                            del row[field]
                    result = score_record(row, featured=member, as_of=AT, health=PROBE if case & 1 else None)
                    self.assertEqual(result.score, points)
                    self.assertEqual(result.flags, case)
                    self.assertEqual(result.tier, 2 if member or case in {15, 23, 27, 28, 29, 30, 31} else 3)
                    self.assertEqual(result.eligible, case in {29, 31})
                    self.assertEqual(result.verified_api, case in {29, 31})

    def test_traffic_independent_and_no_mutation(self):
        record = dict(BASE, clicks=12, position=456)
        self.assertEqual(score_record(record), score_record(BASE))
        self.assertEqual(record, dict(BASE, clicks=12, position=456))

    def test_safe_provider(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("network lookup")):
            for value in [BASE["source"], BASE["endpoint"], "http://www.data.gov.in:8080/",
                          "https://data.gov.in/lists?filters%5Bname%5D=rain%20data",
                          "https://www.école.fr/docs", "HTTPS://DATA.GOV.IN/"]:
                self.assertTrue(safe_provider_url(value), value)
                self.assertEqual(score_record(dict(BASE, source=value)).provider_url, value)

    def test_unsafe_or_invalid_provider(self):
        for value in [None, {}, 1, "", "abc", "https://", "/file", "//data.gov.in", "ftp://data.gov.in",
                      "https://localhost:81", "https://a.localhost./", "https://router.lan",
                      "https://a.example.com/", "https://EXAMPLE.org", "https://x.example/",
                      "http://10.0.0.1/a", "https://127.1/", "http://2130706433/", "http://[::1]",
                      "https://[fc00::1]", "http://[::ffff:127.0.0.1]", "https://192.0.2.1/",
                      "https://u:p@data.gov.in/", "https://@data.gov.in/", "https://data.gov.in:65536",
                      "http://data.gov.in:", "https://data.gov.in:0/", "http://data.gov.in:bad",
                      "https://data.gov.in/?api%5Fkey=abc", "https://data.gov.in/?token=abc",
                      "https://data.gov.in/?%2574oken=abc", "https://data.gov.in/?redirect=something",
                      "https://data.gov.in/path%zz", "https://-bad.gov.in/", "https://bad-.gov.in/",
                      "https://data..gov.in", "https://data.gov.in/\n", "https://data.gov.in/%0a",
                      "https://data.gov.in/[<>]", "https://data.gov.in\\evil.com"]:
            with self.subTest(url=value):
                self.assertFalse(safe_provider_url(value))
                self.assertFalse(score_record(dict(BASE, source=value)).provider_url)

    def test_description_cleaning(self):
        minimum = DESCRIPTION_120
        for valid, raw in [(True, minimum), (False, minimum[:-1]), (True, minimum[:-1] + "."),
                           (True, "<p>" + minimum + "</p>"),
                           (False, "monsoon " * 30), (False, "MONSOON " + minimum[:-1]),
                           (False, "<script>" + minimum + "</script>"),
                           (False, minimum[:-1] + "&nbsp;"),
                           (False, "e\u0301" * 119), (True, "é" * 120),
                           (True, "रेखा" * 30), (False, "!" * 160),
                           (False, "Explore this data in India. The records include " + minimum),
                           (False, "Government publishes a REST API covering " + minimum),
                           (False, "Archived API Setu contract " + minimum)]:
            with self.subTest(raw=raw[:30]):
                result = score_record(dict(BASE, description=raw))
                self.assertEqual(bool(result.flags & DESCRIPTION), valid)
        self.assertFalse(score_record(dict(BASE, sharedDescription=True)).flags & DESCRIPTION)

    def test_auth_requires_explicit_provider_policy(self):
        for value in ["Free API key", "Account required", "No API key required", "OAuth required",
                      "API key for records", {"label": "Open access"}, "No auth"]:
            self.assertTrue(score_record(dict(BASE, access=value)).flags & ACCESS, value)
        for value in ["Keyless index", "Check access", "Check eligibility", "Other or unconfirmed",
                      "Access varies", "None", "", "Unknown", None, False, {}]:
            self.assertFalse(score_record(dict(BASE, access=value)).flags & ACCESS, value)
        for tag in ("none", "free_api_key", "paid_or_approval"):
            self.assertTrue(score_record(dict(BASE, auth_type=tag)).flags & ACCESS)
        self.assertFalse(score_record(dict(BASE, auth_type="unknown")).flags & ACCESS)

    def test_publisher_plus_context(self):
        for field, value in [("country", "India"), ("topic", "Water"), ("temporal_coverage", "1990–2020")]:
            row = dict(provider="Survey office", **{field: value})
            self.assertEqual(score_record(row).score, 15)
            self.assertEqual(score_record({field: value}).score, 0)
        self.assertEqual(score_record(dict(provider="Survey office")).score, 0)
        self.assertEqual(score_record(dict(provider="Unknown", topic="Earth")).score, 0)
        self.assertEqual(score_record(dict(provider="Office", topic="Earth", country="India")).score, 15)
        self.assertFalse(score_record(dict(BASE, catalog=BASE["provider"], catalog_key="archive")).flags & CONTEXT)
        self.assertTrue(score_record(dict(BASE, catalog=BASE["provider"], catalog_key="intake")).flags & CONTEXT)

    def test_verified_requires_latest_correct_resource(self):
        for changes in [{"url": ""}, {"url": BASE["endpoint"] + "&page=1"}, {"check_scope": "docs"},
                        {"kind": "dataset"}, {"id": "different"}, {"source_status": "temporary_error"},
                        {"source_status": "rate_limited"}, {"last_checked_at": None},
                        {"last_verified_at": "2026-12-31T22:00:00Z"}, {"http_status": 301},
                        {"http_status": 401}, {"http_status": 403}, {"http_status": 404},
                        {"http_status": 429}, {"http_status": 503}]:
            with self.subTest(changes=changes):
                result = score_record(BASE, health=dict(PROBE, **changes), as_of=AT)
                self.assertFalse(result.flags & HEALTH)
                self.assertFalse(result.eligible)
                self.assertFalse(result.verified_api)
        new_endpoint = dict(BASE, exampleUrl="https://data.gov.in/other")
        self.assertIn("health_unbound", score_record(new_endpoint, health=PROBE, as_of=AT).reasons)
        moved = dict(BASE, exampleUrl=BASE["endpoint"], endpoint="https://api.data.gov.in/moved")
        self.assertIn("health_unbound", score_record(moved, health=PROBE, as_of=AT).reasons)

    def test_clock_is_explicit_and_frozen(self):
        for date in [None, AT.replace(tzinfo=None), AT - timedelta(seconds=1),
                     AT + timedelta(hours=48, seconds=1), "invalid"]:
            self.assertIn("health_stale", score_record(BASE, health=PROBE, as_of=date).reasons)
        for date in [AT + timedelta(hours=48), "2027-01-01T05:30:00+05:30"]:
            self.assertTrue(score_record(BASE, health=PROBE, as_of=date).verified_api)

    def test_auth_gates_are_not_open_access(self):
        for code in (401, 403):
            gated = dict(PROBE, source_status="access_required", http_status=code)
            self.assertFalse(score_record(BASE, health=gated, as_of=AT).verified_api)
            confirmed = dict(gated, expected_auth=True)
            decision = score_record(BASE, health=confirmed, as_of=AT)
            self.assertEqual(decision.score, 85)
            self.assertFalse(decision.flags & HEALTH)
            self.assertTrue(decision.verified_api)
            self.assertFalse(score_record(dict(BASE, access="Open access"), health=confirmed, as_of=AT).verified_api)

    def test_featured_note_and_verification_are_distinct(self):
        self.assertFalse(score_record(BASE, featured=True).eligible)
        self.assertTrue(score_record(BASE, curated=True).eligible)
        self.assertFalse(score_record(BASE, curated=True).verified_api)
        self.assertTrue(score_record(dict(BASE, reviewed=True)).eligible)
        self.assertEqual(score_record({"reviewed": True}).tier, 2)
        self.assertFalse(score_record({"reviewed": True}).eligible)
        note = {"source": BASE["source"], "facts": ["Requires provider account."]}
        self.assertTrue(score_record(dict(BASE, providerNote=note)).eligible)
        self.assertFalse(score_record(dict(BASE, providerNote=dict(note, contract="unconfirmed"))).eligible)
        correction = dict(BASE, source_note="Recorded correction.", source_references=[{"url": BASE["source"]}])
        self.assertTrue(score_record(correction).eligible)
        self.assertFalse(score_record(dict(correction, source_references=[])).eligible)
        self.assertFalse(score_record(dict(BASE, kind="dataset"), curated=True).verified_api)


if __name__ == "__main__":
    unittest.main()
