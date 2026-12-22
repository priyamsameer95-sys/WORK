"""Check catalog audience identities and offline imports, without calling providers."""
from datetime import date
import hashlib
import json
import unittest

from card_parts import catalog
from french_signals import (
    CATALOG, LATEST, OUT, PREFIX, RESOURCE, compile_snapshot, service_ids
)


class FrenchSignalsTests(unittest.TestCase):
    def test_shipped_metrics_are_exact_service_matches(self):
        snapshot = json.loads(OUT.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["source"], CATALOG)
        self.assertEqual(snapshot["latest_url"], LATEST)
        self.assertRegex(snapshot["sha256"], r"^[a-f0-9]{64}$")
        date.fromisoformat(snapshot["observed_at"])
        expected = service_ids(catalog())
        seen = set()
        self.assertTrue(snapshot["rows"])
        for sid, row in snapshot["rows"].items():
            self.assertNotIn(row["id"], seen)
            seen.add(row["id"])
            self.assertEqual(expected[row["id"]], (sid, row["source"]))
            self.assertTrue(row["source"].startswith(PREFIX))
            for metric in ("views", "reuses", "followers"):
                value = row[metric]
                self.assertTrue(value is None or (type(value) is int and value >= 0))

    def fixture(self, body):
        snapshot = json.loads(OUT.read_text(encoding="utf-8"))
        return {"license": "lov2", "resources": [{
            "id": RESOURCE, "format": "csv", "latest": LATEST, "url": snapshot["export_url"],
            "filesize": len(body), "last_modified": "2026-12-20T06:10:16.830000+00:00",
            "checksum": {"type": "sha1", "value": hashlib.sha1(body).hexdigest()},
            "extras": {"csv-export:model": "dataservice"},
        }]}

    def test_no_name_matching_missing_measurement_or_invalid_url(self):
        body = (
            "id;url;title;archived;metric.views;metric.reuses;metric.followers\n"
            f"1;{PREFIX}one;Example;False;0;;-1\n"
            f"2;{PREFIX}other;Example;False;100;100;100\n"
            f"3;{PREFIX}three;Example;True;100;100;100\n"
            f"4;{PREFIX}four;Example;False;;;invalid\n"
            f"5;{PREFIX}one;Example;False;100;100;100\n"
        ).encode()
        ids = {str(i): (f"fr-{i}", PREFIX + path) for i, path in
               enumerate(["one", "two", "three", "four"], 1)}
        result = compile_snapshot(self.fixture(body), body, ids)
        self.assertEqual(result["rows"], {"fr-1": {
            "id": "1", "source": PREFIX + "one", "views": 0, "reuses": None, "followers": None
        }})
        self.assertEqual(result["observed_at"], "2026-12-20")

    def test_reject_mismatched_export(self):
        metadata = self.fixture(b"abc")
        with self.assertRaisesRegex(ValueError, "does not match"):
            compile_snapshot(metadata, b"xyz", {})
        metadata["resources"][0]["url"] = "https://other.example/export.csv"
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            compile_snapshot(metadata, b"abc", {})


if __name__ == "__main__":
    unittest.main()
