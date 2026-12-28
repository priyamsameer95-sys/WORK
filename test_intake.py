"""Regression checks for the isolated local import. Run after the standard static build."""

import collections
import csv
import json
import unittest
from urllib.parse import urlsplit

from intake.prepare import FIRST_USES, HERE, link, reasons
from preview_intake import DIST, build, read


@unittest.skipUnless((DIST / "index.html").exists(), "Build the base site first")
class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.new = read("catalog.json.gz")
        cls.removed = (
            read("review.json.gz") if (HERE / "review.json.gz").exists() else []
        )
        cls.routes = build()

    def test_accounting(self):
        self.assertEqual(
            collections.Counter(r["kind"] for r in self.new),
            dict(api=1234, dataset=384),
        )
        self.assertEqual(sum(bool(r.get("recovery")) for r in self.new), 296)
        if not self.removed:
            return
        rows = self.new + self.removed
        self.assertEqual(sorted(r["row"] for r in rows), list(range(1, 2569)))
        self.assertEqual(
            sorted(r["globalRow"] for r in rows if r.get("globalRow")),
            list(range(1, 2001)),
        )
        self.assertEqual(
            collections.Counter(r["status"] for r in rows),
            dict(ready=1618, hold=861, existing=40, internal=49),
        )
        for r in self.removed:
            self.assertTrue(r["reason"], r["row"])
            if r["status"] == "existing":
                self.assertTrue(r["existing"])
            if r["status"] == "internal":
                self.assertIn(r["keep"], range(1, 2569))
        self.assertEqual(
            collections.Counter(r["kind"] for r in self.new),
            dict(api=1234, dataset=384),
        )

    def test_hosted_preview(self):
        output = build(hosted=True)
        self.assertNotIn("/review", output)
        for path, (mime, body) in output.items():
            if mime == "text/html":
                self.assertEqual(body.count(b'<meta name="robots"'), 1, path)
                self.assertIn(b'content="noindex,nofollow"', body, path)
                self.assertNotIn(b'src="/ci-analytics.js"', body, path)
        self.assertNotIn(b"/intake/suggestions", output["/comparison.js"][1])
        for r in self.new:
            for suffix in (".json", ".html"):
                self.assertIn("/intake/" + r["id"] + suffix, output)
        exported = {
            json.loads(body)["row"]
            for path, (_, body) in output.items()
            if path.startswith("/intake/ci-") and path.endswith(".json")
        }
        self.assertTrue(exported.isdisjoint({r["row"] for r in self.removed}))

    def test_review_files(self):
        with (HERE / "listings.csv").open(encoding="utf-8", newline="") as stream:
            index = list(csv.DictReader(stream))
        self.assertEqual([r["id"] for r in index], [r["id"] for r in self.new])
        for row, record in zip(index, self.new):
            for field in ("docs", "endpoint", "checked"):
                self.assertEqual(row[field], record[field])
            self.assertEqual(row["visual"], record["visual"]["type"])
        queue = json.loads((HERE / "supplement.json").read_bytes())["records"]
        self.assertEqual(len(queue), 65)
        self.assertEqual(len({item["source_id"] for item in queue}), 65)
        known = {r["id"] for r in self.new}
        for item in queue:
            self.assertTrue(set(item["related_preview_ids"]) <= known)
            self.assertTrue(item["requires_verification"])
            self.assertTrue(item["documentation"])
            self.assertNotIn("/intake/" + item["source_id"] + ".json", self.routes)

    def test_identity(self):
        for key in ("id", "title", "endpoint"):
            self.assertEqual(
                len({r[key].casefold() for r in self.new}), len(self.new), key
            )
        self.assertEqual(len({tuple(r["uses"]) for r in self.new}), len(self.new))
        by_id = {r["id"]: r for r in self.new}
        for key, example in FIRST_USES.items():
            self.assertEqual(by_id[key]["uses"][0], example)
        ids = set(r["row"] for r in self.new)
        for r in self.removed:
            self.assertNotIn(r["row"], ids)
        self.assertFalse(any(url.startswith("/intake/review.") for url in self.routes))

    def test_metadata(self):
        summary = json.loads(self.routes["/intake/summary.json"][1])
        self.assertEqual(len(summary), len(self.new))
        for r, s in zip(self.new, summary):
            self.assertEqual(list(reasons(r)), [], r["row"])
            self.assertEqual(s["id"], r["id"])
            item = json.loads(self.routes["/intake/" + r["id"] + ".json"][1])
            self.assertEqual(item["position"], s["index"])
            self.assertEqual(item["status"], "ready")
            self.assertTrue(item["identifier"])
            path = urlsplit(item["canonicalUrl"]).path
            self.assertIn(b'id="ci-references"', self.routes[path][1])
            self.assertEqual(json.loads(self.routes[item["metadataPath"]][1]), item)
            self.assertEqual(item["parameters"], item["inputs"])
            self.assertEqual(item["pricing"], item["price"])
            self.assertTrue(item["checked"])
            self.assertNotIn("DEMO_KEY", str(item))
        self.assertNotIn(b'src="/ci-analytics.js"', self.routes["/"][1])

    def test_fail_closed(self):
        r = self.new[0]
        for bad in (
            dict(uses=[]),
            dict(docs="javascript:foo"),
            dict(visual={}),
            dict(evidence=[]),
            dict(license=""),
            dict(endpoint="http://127.0.0.1:8000/private"),
            dict(price="unknown"),
        ):
            self.assertTrue(list(reasons({**r, **bad})), bad)
        for address in (
            "/relative",
            "https://someone:secret@example.com",
            "https://example.org?token=value",
            "https://example.org?api_key=value",
        ):
            self.assertFalse(link(address))

    def test_evidence(self):
        rows = {r["row"]: r for r in self.new}
        self.assertEqual(
            dict(rows[569]["visual"]["points"]),
            {"Folders": 18, "MapServer": 2, "FeatureServer": 2},
        )
        self.assertEqual(rows[409]["visual"]["points"][-1], ["2026-11-30", 214758])
        self.assertIn("storage.dosm.gov.my", rows[264]["endpoint"])
        self.assertEqual(rows[2568]["access"], "API key required")
        self.assertEqual(
            sum(r["visual"]["type"] in ("bar", "line") for r in self.new), 1347
        )
        for r in self.new:
            if r.get("protocol") == "Socrata Discovery API":
                self.assertIn("domains=", r["endpoint"])


if __name__ == "__main__":
    unittest.main()
