"""Regression checks against the packed offline search order."""
import base64
from collections import Counter
import gzip
import hashlib
import json
import re
import unittest

from card_parts import catalog
from geography import _REVIEWED, build_geography


class GeographyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packed = catalog()
        cls.geo = build_geography(packed)
        cls.names = cls.geo["names"]
        cls.codes = base64.b64decode(cls.geo["api"], validate=True)

        def read(key):
            return json.loads(gzip.decompress(base64.b64decode(packed[key])))

        cls.head = read("head")
        cls.api = {h[0]: i for i, h in enumerate(cls.head)}
        cls.sources = {k: v for k, v in read("cats").items() if v["section"] == "Datasets"}
        blocks = sorted((k for k in packed if re.fullmatch(r"d\d+", k)), key=lambda k: int(k[1:]))
        cls.keys = [row[0] for key in blocks for row in read(key)]

    def labels(self, service):
        i = self.api[service]
        more = self.geo["secondary"]["api"].get(str(i), [])
        return {self.names[c] for c in [self.codes[i], *more]}

    def test_api_alignment_and_codes(self):
        self.assertEqual(len(self.codes), len(self.head))
        self.assertEqual(len(self.codes), 4656)
        self.assertEqual(self.names[:2], ["Unspecified", "Global"])
        self.assertEqual(self.names[2:], sorted(set(self.names[2:])))
        self.assertLess(max(self.codes), len(self.names))
        self.assertIn("USA", self.geo["aliases"]["United States"])
        self.assertIn("UK", self.geo["aliases"]["United Kingdom"])
        for index, more in self.geo["secondary"]["api"].items():
            self.assertEqual(len(set(more)), len(more))
            self.assertNotIn(self.codes[int(index)], more)
            self.assertLess(max(more), len(self.names))

    def test_explicit_scope_beats_provider_and_ambiguous_matches(self):
        self.assertEqual(self.labels("water-004"), {"India"})
        self.assertEqual(self.labels("api-0136"), {"Global"})  # editorial correction
        self.assertEqual(self.labels("community-0"), {"Global"})
        self.assertEqual(self.labels("community-36"), {"Unspecified"})
        self.assertEqual(self.labels("community-1402"), {"Netherlands"})
        self.assertEqual(self.labels("community-297"), {"United Kingdom"})  # Northern Ireland
        self.assertEqual(self.labels("community-1443"), {"Canada"})  # British Columbia
        self.assertEqual(self.labels("community-2717"), {"Global"})  # provider in Norway
        self.assertEqual(self.labels("community-938"), {"Unspecified"})
        self.assertEqual(self.labels("community-2502"), {
            "Australia", "Canada", "New Zealand", "United Kingdom", "United States"
        })
        self.assertEqual(self.labels("sat-firms"), {
            "Multiple regions", "Australia", "New Zealand", "South Asia", "Europe"
        })

    def test_every_dataset_matches_its_catalog_scope(self):
        self.assertEqual(len(self.keys), 210042)
        self.assertEqual(Counter(self.keys), {k: int(v["count"]) for k, v in self.sources.items()})
        primary = []
        for end, code in self.geo["datasets"]:
            self.assertGreater(end, len(primary))
            primary.extend([self.names[code]] * (end - len(primary)))
        self.assertEqual(len(primary), len(self.keys))
        extras = {}
        for i, key in enumerate(self.keys):
            scope = self.sources[key]["area"].split(" – ")[0]
            if scope == "Australia and New Zealand":
                scope = "Australia"
                extras[str(i)] = [self.names.index("New Zealand")]
            self.assertEqual(primary[i], scope)
        self.assertEqual(self.geo["secondary"]["datasets"], extras)

    def test_reviewed_source_text_has_not_changed(self):
        # Numeric IDs can be reused during an upstream refresh. A changed
        # fingerprint calls for checking the affected titles and descriptions
        # before refreshing this value and shipping the updated labels.
        ids = sorted({i for group in _REVIEWED.values() for i in group})
        rows = [self.head[self.api[f"community-{i}"]] for i in ids]
        text = "\n".join(f"{i}:{row[1]}|{row[6]}" for i, row in zip(ids, rows))
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(),
                         "89421d830b18da38b73d5d493a91ce8b01ef98f56f794e91ab1343fcf81856b9")


if __name__ == "__main__":
    unittest.main()
