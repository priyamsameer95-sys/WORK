"""Offline tests for the public dataset counters."""
import base64
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import dataset_signals as signals
from card_parts import catalog


CODE = "abcd-1234"


def packed_rows(*codes):
    block = [["act", code] + [None] * 9 + ["https://www.data.act.gov.au/d/" + code]
             for code in codes]
    return {"d0": base64.b64encode(gzip.compress(json.dumps(block).encode())).decode()}


def response(downloads=12, views=43):
    return {"resultSetSize": 1, "results": [{
        "resource": {"id": CODE, "type": "dataset", "download_count": downloads,
                     "page_views": {"page_views_total": views, "page_views_last_month": 10}},
        "metadata": {"domain": signals.DOMAIN},
    }]}


class DatasetSignalsTests(unittest.TestCase):
    def test_shipped_signals_and_exact_source_attribution(self):
        packed = catalog()
        codes = signals._positions(packed)
        self.assertEqual(len(codes), 380)
        items = signals.load_dataset_signals(packed)
        self.assertGreaterEqual(len({r["index"] for r in items}), 342)
        self.assertEqual(len({(r["id"], r["metric"]) for r in items}), len(items))
        self.assertEqual({r["metric"] for r in items}, {"downloads", "views"})
        for row in items:
            code = row["id"].split(":")[1]
            self.assertEqual(row["index"], codes[code])
            self.assertEqual(row["url"], signals.CATALOG + "&ids=" + code)
            self.assertGreater(row["value"], 0)

    def test_lookup_uses_id_even_when_position_changes(self):
        data = signals.build_snapshot(response(), {CODE: 0}, "2025-12-12")
        relocated = signals._positions(packed_rows("wxyz-1234", CODE))
        rows = signals._expand(data, relocated)
        self.assertEqual([(r["metric"], r["value"]) for r in rows],
                         [("downloads", 12), ("views", 43)])
        self.assertTrue(all(r["index"] == 1 and r["period"] == "lifetime" for r in rows))
        self.assertEqual(signals._expand(data, {}), [])
        self.assertRaises(ValueError, signals._positions, packed_rows(CODE, CODE))

    def test_zero_counts_missing_data_and_invalid_values(self):
        positions = {CODE: 3}
        empty = signals.build_snapshot(response(0, 0), positions, "2025-05-21")
        self.assertEqual(signals._expand(empty, positions), [])
        for invalid in (None, -1, "12", 1.2, 2**53, True):
            self.assertRaises(ValueError, signals.build_snapshot, response(invalid),
                              positions, "2025-05-21")
        self.assertRaises(ValueError, signals.build_snapshot, response(), positions, "3000-01-01")
        wrong_site = response()
        wrong_site["results"][0]["metadata"]["domain"] = "other.example"
        self.assertRaises(ValueError, signals.build_snapshot, wrong_site, positions, "2025-05-21")
        partial = response()
        partial["resultSetSize"] += 1
        self.assertRaises(ValueError, signals.build_snapshot, partial, positions, "2025-05-21")
        self.assertRaises(ValueError, signals.build_snapshot, response(),
                          {CODE: 3, "efgh-5678": 6}, "2025-05-21")

    def test_refresh_uses_http_date_and_retains_previous_snapshot_on_failure(self):
        headers = (b"HTTP/1.1 200 Connection established\r\n\r\nHTTP/2 200\r\n"
                   b"Date: Sun, 04 Jan 2026 18:00:00 GMT\r\n\r\n")
        with TemporaryDirectory() as root, patch.object(signals.subprocess, "run") as run:
            path = Path(root) / "snapshot.json"
            with patch.object(signals, "SNAPSHOT", path):
                run.return_value.stdout = headers + json.dumps(response()).encode()
                signals.refresh(packed_rows(CODE))
                before = path.read_bytes()
                self.assertEqual(json.loads(before)["observed_at"], "2026-01-04")
                run.side_effect = subprocess.CalledProcessError(28, ["curl"])
                self.assertRaises(subprocess.CalledProcessError, signals.refresh, packed_rows(CODE))
                self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
