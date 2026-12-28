import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from urllib.parse import urlencode

from catalog_search import SearchError, SearchIndexBuilder, search
from source_health import check_one, lookup, rank_status, run_checks, _request
from test_catalog_search import record


NOW = datetime.now(timezone.utc).replace(microsecond=0)
STAMP = NOW.isoformat().replace("+00:00", "Z")
CONFIG = {"kind": "api", "id": "api-b", "host": "example.org",
          "url": "https://example.org/public/example", "required_fields": ["items"]}


class SourceHealthTests(unittest.TestCase):
    def test_sample_validation_and_failures_preserve_verification(self):
        good = check_one(CONFIG, {}, NOW, lambda *_: (200, "application/json", b'{"items":[]}'))
        self.assertEqual(good["source_status"], "verified")
        self.assertEqual(good["last_verified_at"], STAMP)
        for response, expected in [
            ((200, "text/html", b"<html>error</html>"), "mismatch_once"),
            ((200, "application/json", b'{"error":"bad"}'), "mismatch_once"),
            ((403, "application/json", b"{}"), "access_required"),
            ((429, "application/json", b"{}"), "rate_limited"),
            ((500, "application/json", b"{}"), "temporary_error"),
            ((404, "application/json", b"{}"), "unavailable_once"),
        ]:
            row = check_one(CONFIG, good, NOW + timedelta(hours=1), lambda *_, r=response: r)
            self.assertEqual(row["source_status"], expected)
            self.assertEqual(row["last_verified_at"], STAMP)
        first = check_one(CONFIG, good, NOW, lambda *_: (404, "", b""))
        too_soon = check_one(CONFIG, first, NOW + timedelta(minutes=1), lambda *_: (404, "", b""))
        self.assertEqual(too_soon["source_status"], "unavailable_once")
        second = check_one(CONFIG, first, NOW + timedelta(days=1), lambda *_: (404, "", b""))
        self.assertEqual(second["source_status"], "unavailable_confirmed")
        mismatch = check_one(CONFIG, good, NOW, lambda *_: (200, "text/html", b"error"))
        self.assertEqual(check_one(CONFIG, mismatch, NOW + timedelta(days=1),
                                   lambda *_: (200, "text/html", b"error"))["source_status"],
                         "unavailable_confirmed")

    def test_reviewed_manifest_matches_saved_examples(self):
        from pathlib import Path
        manifest = json.loads(Path("source_health_manifest.json").read_text())
        examples = json.loads(Path("source/journey/guide_excerpts.json").read_text())
        approved = json.loads(Path("source/journey/approved-routes.json").read_text())
        self.assertEqual(len(manifest["checks"]), 8)
        links = json.loads(Path("source/journey/satellite-links.json").read_text())
        satellite_files = {url: Path(f"source/journey/samples/{number}.json")
                           for number, url in links.items()
                           if Path(f"source/journey/samples/{number}.json").is_file()}
        for item in manifest["checks"]:
            self.assertIn(item["url"], approved[item["id"]])
            if item["url"] in examples:
                fixture = examples[item["url"]]["data"]
            else:
                fixture = json.loads(satellite_files[item["url"]].read_text())
            body = json.dumps(fixture).encode()
            self.assertEqual(check_one(item, {}, NOW, lambda *_: (200, "application/json", body))["source_status"], "verified")
        entry = manifest["checks"][0]
        error_body = b'{"success":false,"result":{"records":[]}}'
        self.assertEqual(check_one(entry, {}, NOW,
                                  lambda *_: (200, "application/json", error_body))["source_status"], "mismatch_once")

    def test_outbound_restrictions_and_limits(self):
        for url in ("http://example.org/path", "https://user@example.org/", "https://127.0.0.1/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _request(url, "example.org")
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(ValueError):
                _request(CONFIG["url"], CONFIG["host"])
        too_many = [{"kind":"api", "id":str(i), "host":"example.org", "url":CONFIG["url"]}
                    for i in range(101)]
        with self.assertRaises(ValueError):
            run_checks({"checks": too_many}, {}, NOW)

    def test_rate_limit_stops_further_requests_to_host(self):
        checks = [{"kind":"api", "id":identity, "host":"example.org", "url":CONFIG["url"]}
                  for identity in ("a", "b")]
        requests = []
        def limited(*args):
            requests.append(args)
            return 429, "", b""
        output = run_checks({"checks":checks}, {"records":{"api:b":{"source_status":"unknown"}}},
                            NOW, limited)
        self.assertEqual(len(requests), 1)
        self.assertEqual(output["records"]["api:a"]["source_status"], "rate_limited")
        self.assertEqual(output["records"]["api:b"]["source_status"], "unknown")

    def test_rank_below_usable_and_cursor_stability_then_expiry(self):
        snapshot = {"version": 1, "records": {
            "api:api-a": {"source_status":"unavailable_confirmed", "last_checked_at":STAMP},
            "api:api-b": {"source_status":"verified", "check_scope":"api_sample",
                          "last_checked_at":STAMP, "last_verified_at":STAMP}}}
        builder = SearchIndexBuilder()
        builder.add(record("api", "api-a", "Weather"))
        builder.add(record("api", "api-b", "Weather secondary"))
        builder.add(record("api", "api-c", "Weather old"))
        assets = dict(builder.assets())
        self.patch_snapshot = patch("catalog_search.read_snapshot", return_value=snapshot)
        self.patch_snapshot.start()
        self.addCleanup(self.patch_snapshot.stop)
        ordinal = lambda kind, identity: {"api-a":0, "api-b":1, "api-c":2}.get(identity) if kind == "api" else None
        def run(query):
            return search(query, assets.__getitem__, resolve_identity_ordinal=ordinal)
        first = run("q=weather&limit=1")
        self.assertEqual(first["items"][0]["id"], "api-b")
        second = run(urlencode({"q":"weather", "limit":1, "cursor": first["nextCursor"]}))
        self.assertEqual(second["items"][0]["id"], "api-c")
        third = run(urlencode({"q":"weather", "limit":1, "cursor": second["nextCursor"]}))
        self.assertEqual(third["items"][0]["id"], "api-a")

        class ExpiredDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return NOW + timedelta(hours=49)
        with patch("catalog_search.datetime", ExpiredDatetime):
            with self.assertRaises(SearchError) as ctx:
                run(urlencode({"q":"weather", "limit":1, "cursor":first["nextCursor"]}))
            self.assertEqual(ctx.exception.status, 409)
            page = run("q=weather&limit=1")
            self.assertEqual(page["items"][0]["id"], "api-a")

    def test_unknown_and_expired_not_promoted(self):
        good = {"source_status":"verified", "check_scope":"api_sample",
                "last_checked_at":STAMP, "last_verified_at":STAMP}
        self.assertEqual(rank_status(good, NOW), 0)
        self.assertEqual(rank_status(good, NOW + timedelta(hours=49)), 1)
        self.assertEqual(rank_status({**good, "check_scope":"documentation"}, NOW), 1)
        self.assertEqual(lookup("api", "missing", {"version":1,"records":{}}), {})
        snap = {"version":1, "records":{"api:api-b":good}}
        self.assertEqual(lookup("api", "api-b", snap, NOW)["source_status"], "verified")
        stale = lookup("api", "api-b", snap, NOW + timedelta(hours=49))
        self.assertEqual(stale["source_status"], "stale")
        self.assertEqual(stale["last_verified_at"], STAMP)
        self.assertEqual(snap["records"]["api:api-b"]["source_status"], "verified")


if __name__ == "__main__":
    unittest.main()

class PackedHealthTests(unittest.TestCase):
    def test_verified_order_survives_real_pack_reader(self):
        import tempfile
        from pathlib import Path
        from catalog_pack import open_catalog
        from catalog_pack_build import build_pack
        from test_catalog_pack_build import fixture

        snapshot = {"version": 1, "records": {
            "api:api-1-1": {"source_status": "verified", "check_scope": "api_sample",
                            "last_checked_at": STAMP, "last_verified_at": STAMP}}}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dist = fixture(root)
            output = root / "private" / "catalog.pack"
            build_pack(dist, output)
            cat = open_catalog(output)
            try:
                with patch("catalog_search.read_snapshot", return_value=snapshot):
                    page = search("q=cafe&kind=api", cat.read_asset, resolve=cat.record,
                                  resolve_ordinal=cat.record_at, resolve_identity_ordinal=cat.ordinal)
                self.assertEqual(page["items"][0]["id"], "api-1-1")
            finally:
                cat.close()
