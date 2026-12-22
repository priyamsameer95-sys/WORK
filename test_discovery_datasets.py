"""Validate the public feed against the shipped catalog without writing a copy."""
import json
import unittest
from collections import Counter

import discovery_datasets as ds


class PublicDatasets(unittest.TestCase):
    def test_public_text_and_urls(self):
        self.assertEqual(ds._clean("A <i>plant</i><br>survey"), "A plant survey")
        self.assertEqual(ds._clean("Mail test@example.com"), "Mail [email omitted]")
        self.assertEqual(ds._clean("भूजल &amp; तापमान"), "भूजल & तापमान")
        for value in ("javascript:alert(1)", "//example.org", "https://user@example.org",
                      "https://127.0.0.1/x", "https://a.internal/x", "https://localhost/x",
                      "https://example.org?api-key=secret", "https://example.org/?%74oken=a"):
            self.assertFalse(ds._core_url(value))

    def test_catalog_ids_survive_reordering(self):
        row = ["10.123/a/b", "A dataset", "", "Example"]
        group = [2, "archive", "Global", "2020-08-17"]
        first = ds._extra(row, 0, group, "Science")
        row[1] = "Renamed dataset"
        second = ds._extra(row, 1, group, "Climate")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["source"], "https://doi.org/10.123/a/b")
        self.assertEqual(ds.choose_featured([first]), [])
        self.assertNotIn("license", first)  # Metadata terms are not dataset terms.

    def test_full_export_and_featured_selection(self):
        manifest = json.loads((ds.ROOT / "expansion.json").read_bytes())
        expected = manifest["stats"]
        hidden = {int(p) for p in manifest["suppressed"]["d"]}
        extra = Counter()
        identifiers = set()

        def audited():
            previous = -1
            for r in ds.iter_datasets():
                pos = r["position"]
                if pos <= previous or pos in hidden or not r["source"].startswith("https://"):
                    self.fail(f"Invalid public record at position {pos}")
                if pos >= expected["original"]["datasets"]:
                    extra[r["catalog_key"]] += 1
                identifiers.add(r["id"])
                previous = pos
                yield r

        selected = ds.choose_featured(audited())
        self.assertEqual(len(identifiers), expected["datasets"])
        self.assertEqual(extra, expected["datasetSources"])
        self.assertLessEqual(len(selected), 400)
        self.assertTrue(all(row.get("description") and row["catalog_key"] != "archive"
                            for row in selected))
        self.assertTrue({"India", "Global"} <= {r["country"] for r in selected})
        guides = json.loads((ds.ROOT / "pilot-catalog.v1.json").read_bytes())["items"]
        by_position = {r["position"]: r for r in selected}
        for item in guides.values():
            if item["kind"] == "dataset":
                r = by_position[item["position"]]
                self.assertEqual(r["catalog_key"] + ":" + r["identifier"], item["stableId"])


if __name__ == "__main__":
    unittest.main()
