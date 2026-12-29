"""Check cache reuse, invalidation and recovery using small offline fixtures."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from build_cache import ranked_fingerprint, restore_ranked, save_guidance, save_ranked
from catalog_guidance import SITE
import scale_pipeline


class BuildCacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def ranked_inputs(self, name):
        site = self.root / name
        (site / "records/start").mkdir(parents=True)
        (site / "records/lookup").mkdir()
        (site / "index.html").write_text(
            '<p>Search</p><script data-search="/records/ui/search.js" '
            'data-preview="/records/ui/preview.js" data-worker="/records/ui/worker.js"></script>'
            '<button data-query="weather">Weather</button>')
        (site / "records/start/input.bin").write_bytes(b"input")
        (site / "records/lookup/index.bin").write_bytes(b"lookup")
        return site

    def test_ranked_snapshots_reuse_only_matching_unmodified_inputs(self):
        first = self.ranked_inputs("first")
        fingerprint = ranked_fingerprint(first)
        outline, snapshot = b"outline bytes", b"ranked result bytes"
        a, b = (sha256(data).hexdigest()[:32] for data in (outline, snapshot))
        for key, data in ((a, outline), (b, snapshot)):
            (first / "records/start" / (key + ".bin")).write_bytes(data)
        assets = {"outline": a, "manifest": {"weather": b, "india": b}}
        cache = self.root / "ranked"
        save_ranked(first, cache, fingerprint, assets)

        second = self.ranked_inputs("second")
        page = second / "index.html"
        page.write_text(page.read_text().replace("<p>Search</p>", "<p>Search public records</p>"))
        self.assertEqual(ranked_fingerprint(second), fingerprint)
        self.assertEqual(restore_ranked(second, cache, fingerprint), assets)
        self.assertEqual((second / "records/start" / (b + ".bin")).read_bytes(), snapshot)
        cache_manifest = cache / fingerprint / "manifest.json"
        original_manifest = cache_manifest.read_bytes()
        damaged = json.loads(original_manifest)
        damaged["assets"]["manifest"]["india"] = a
        cache_manifest.write_text(json.dumps(damaged))
        self.assertIsNone(restore_ranked(second, cache, fingerprint))
        cache_manifest.write_bytes(original_manifest)

        changed = self.ranked_inputs("changed")
        (changed / "records/lookup/index.bin").write_bytes(b"changed lookup")
        changed_key = ranked_fingerprint(changed)
        self.assertNotEqual(changed_key, fingerprint)
        self.assertIsNone(restore_ranked(changed, cache, changed_key))
        changed_query = self.ranked_inputs("changed-query") / "index.html"
        changed_query.write_text(changed_query.read_text().replace('data-query="weather"', 'data-query="rain"'))
        self.assertNotEqual(ranked_fingerprint(changed_query.parent), fingerprint)

        (cache / fingerprint / (b + ".bin")).write_bytes(b"corrupt")
        third = self.ranked_inputs("third")
        self.assertIsNone(restore_ranked(third, cache, fingerprint))
        self.assertFalse((third / "records/start" / (a + ".bin")).exists())
        cache_manifest.write_text("[]")
        self.assertIsNone(restore_ranked(third, cache, fingerprint))

    def guidance_inputs(self, name, api=b"api source"):
        site = self.root / name
        catalog = site / "catalog"
        (catalog / "services").mkdir(parents=True)
        (catalog / "data").mkdir()
        dataset = b"dataset source"
        (catalog / "services/1.json").write_bytes(api)
        (catalog / "data/1.jsonl.gz").write_bytes(dataset)
        def part(path, body):
            return {"url": SITE + "/" + path, "sha256": sha256(body).hexdigest(),
                    "bytes": len(body), "count": 1}
        index = {"attribution": "Providers", "counts": {"apis": 1, "datasets": 1},
                 "apis": {"parts": [part("catalog/services/1.json", api)]},
                 "datasets": {"parts": [part("catalog/data/1.jsonl.gz", dataset)]}}
        (catalog / "index.json").write_text(json.dumps(index))
        return site

    def test_guidance_cache_reuses_and_recovers_corrupt_parts_and_manifest(self):
        def generate(kind, raw):
            row = {"kind": kind, "id": kind + "-1", "canonicalUrl": SITE + "/record/" + kind + "/1",
                   "source": "https://example.org/", "level": "detailed", "rule": "fixture"}
            yield row, scale_pipeline.as_bytes(row)

        cache = self.root / "guidance"
        first = self.guidance_inputs("guidance-first")
        private1 = self.root / "private1"
        with patch.object(scale_pipeline, "generate", side_effect=generate):
            _, cold = scale_pipeline.build(first, private1)
            self.assertEqual((cold["reused"], cold["rebuilt"]), (0, 2))
            save_guidance(first, cache)
            second = self.guidance_inputs("guidance-second")
            private2 = self.root / "private2"
            _, warm = scale_pipeline.build(second, private2, cache / "current", private1)
            self.assertEqual((warm["reused"], warm["rebuilt"]), (2, 0))
            self.assertEqual(warm["changes"]["unchanged"], 2)
            self.assertEqual((second / "catalog/guidance/api/1.jsonl.gz").read_bytes(),
                             (first / "catalog/guidance/api/1.jsonl.gz").read_bytes())

            changed = self.guidance_inputs("guidance-changed", api=b"updated API source")
            _, updated = scale_pipeline.build(changed, self.root / "private-changed", cache / "current", private2)
            self.assertEqual((updated["reused"], updated["rebuilt"]), (1, 1))

            (cache / "current/catalog/guidance/api/1.jsonl.gz").write_bytes(b"corrupt")
            third = self.guidance_inputs("guidance-third")
            _, partial = scale_pipeline.build(third, self.root / "private3", cache / "current", private2)
            self.assertEqual((partial["reused"], partial["rebuilt"]), (1, 1))
            self.assertEqual((third / "catalog/guidance/api/1.jsonl.gz").read_bytes(),
                             (first / "catalog/guidance/api/1.jsonl.gz").read_bytes())

            (cache / "current/catalog/guidance.json").write_text("not JSON")
            fourth = self.guidance_inputs("guidance-fourth")
            _, rebuilt = scale_pipeline.build(fourth, self.root / "private4", cache / "current", private2)
            self.assertEqual((rebuilt["reused"], rebuilt["rebuilt"]), (0, 2))


if __name__ == "__main__":
    unittest.main()
