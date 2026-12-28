"""Source periods retain their published precision and provenance."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from discovery_datasets import act_metadata
from source_coverage import reviewed_coverage


class CoveragePrecisionTests(unittest.TestCase):
    def test_all_act_periods_match_reviewed_publisher_evidence(self):
        actual = reviewed_coverage()
        source = act_metadata()
        for native_id, evidence in source.items():
            identity = sha256(("act\0" + native_id).encode()).hexdigest()[:24]
            row = actual["dataset:" + identity]
            self.assertEqual([row["coverage_start"], row["coverage_end"]], evidence["period"])
            self.assertEqual(row["coverage_source_url"],
                             "https://www.data.act.gov.au/api/views/" + native_id + ".json")
        self.assertEqual(len(source), 45)
        self.assertEqual(len(actual), 46)

    def test_precision_and_invalid_intervals(self):
        def row(start, end):
            return {"coverage_start": start, "coverage_end": end,
                    "coverage_source_url": "https://example.org/metadata"}
        data = {"version": 1, "records": {
            "dataset:year": row("2014", "2016"),
            "dataset:month": row("2015-06", "2015-07"),
            "dataset:mixed": row("2015-06", "2015"),
            "dataset:bad-month": row("2015-13", "2016"),
            "dataset:reversed": row("2016", "2015"),
            "dataset:bad-day": row("2015-02-29", "2016"),
        }}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "snapshot.json"
            path.write_text(json.dumps(data))
            result = reviewed_coverage(path)
        self.assertEqual(result["dataset:year"]["coverage_start"], "2014")
        self.assertEqual(result["dataset:month"]["coverage_end"], "2015-07")
        self.assertEqual(result["dataset:mixed"]["coverage_end"], "2015")
        self.assertNotIn("dataset:bad-month", result)
        self.assertNotIn("dataset:reversed", result)
        self.assertNotIn("dataset:bad-day", result)


if __name__ == "__main__":
    unittest.main()
