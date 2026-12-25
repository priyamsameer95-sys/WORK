import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from card_parts import catalog, dest
from expansion.catalogue import collect, dataset_identity, groups
from expansion.dataset_review import load_alias_review, reconcile_aliases
from expansion.verify import decode


class DatasetIngestionTests(unittest.TestCase):
    def test_same_native_id_matches_across_input_tiers(self):
        original = ["fr", "dataset-native-id", "Original title", "", "Original agency"]
        title_equivalent = ["another-id", "Original title", "", "Different agency"]
        registered_revision = ["another-id~~2", "Original title v2", "", "Different agency"]
        self.assertNotEqual(dataset_identity("fr", "Alpha"), dataset_identity("fr", "alpha"))
        self.assertEqual(dataset_identity("archive", "10.1234/A.V1"), dataset_identity("archive", "10.1234/a.v1"))
        self.assertNotEqual(dataset_identity("archive", "10.1234/a.v1"), dataset_identity("archive", "10.1234/a.v2"))

        entries = [
            ("fr", "France", "2026-12-21", [
                ["dataset-native-id", "Revised French title", "", "Original agency", "", "CSV", "", "", "slug"],
                [*title_equivalent, "", "CSV", "", "", "another-slug"],
                [*registered_revision, "", "CSV", "", "", "another-slug-2"],
            ], "fr.gz"),
            ("data-gov-uk", "United Kingdom", "2026-12-21", [title_equivalent, ["tiny", "UK", "", ""]], "uk.gz"),
            ("zenodo", "Global", "2026-12-21", [title_equivalent, ["bad", "", "", ""]], "zenodo.gz"),
        ]
        ledger = []
        def record(kind, source, key, status, **attrs):
            ledger.append(dict(kind=kind, source=source, key=key, status=status, **attrs))

        with TemporaryDirectory() as folder, patch("expansion.catalogue.apis", return_value=([], {}, {}, {})):
            report = collect(lambda _: [original], [], 1, Path(folder), dry=True, record=record,
                             source_groups=entries, review=({}, {"restored":0, "pending":0}))
        stats = report["stats"]
        self.assertEqual(stats["datasets"], 6)
        self.assertEqual(stats["excluded"]["datasetCandidates"], {"duplicate identifier": 1, "incomplete": 1})
        self.assertEqual(stats["datasetSources"], {"fr": 2, "data-gov-uk": 2, "zenodo": 1})
        self.assertEqual(stats["datasetTitleReview"], {"short title": 1, "shared title": 4})
        self.assertEqual(ledger[1]["status"], "alias")
        self.assertEqual(ledger[1]["targetPosition"], 0)
        self.assertEqual(ledger[2]["status"], "accepted")
        self.assertEqual(ledger[2]["titleReview"], "shared title")

    def test_exact_replay_requires_original_verified_batch_bytes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            payload = ["fr", "France", "2026-12-21", [["fixture", "Dataset", "", "Publisher"]]]
            encoded = gzip.compress(json.dumps(payload).encode(), mtime=0)
            batch = root / "fr.000000.gz"
            manifest = {batch.name: {"sha256": hashlib.sha256(encoded).hexdigest(), "records": 1,
                                      "snapshot": "2026-12-21", "selected": True}}
            with self.assertRaisesRegex(ValueError, "missing selected batches"):
                list(groups(root, manifest, exact=True))
            batch.write_bytes(gzip.compress(b"unrelated"))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                list(groups(root, manifest, exact=True))
            batch.write_bytes(encoded)
            self.assertEqual(list(groups(root, manifest, exact=True)), [(*payload, batch.name)])
            manifest[batch.name]["selected"] = False
            decisions = []
            self.assertEqual(list(groups(root, manifest, lambda *args, **kw: decisions.append((args, kw)), exact=True)), [])
            self.assertEqual(decisions, [(("dataset", "fr", "fixture", "skipped"),
                                          {"reason":"Unselected batch", "batch":batch.name})])

    def test_release_review_restores_only_supported_positions(self):
        pack = catalog()
        snapshot = json.loads((dest / "expansion.json").read_bytes())
        stats = snapshot["stats"]
        decisions, counts = load_alias_review(lambda key: decode(pack[key]), stats["original"]["datasets"])
        self.assertEqual(counts, {"restored": 573, "pending": 103})
        self.assertEqual(len(decisions), 676)
        original = dict(snapshot["suppressed"]["d"])
        restore = {str(pos) for pos, (_, show, _) in decisions.items() if show}
        unchanged_groups = list(snapshot["groups"])
        unchanged_checksums = list(snapshot["checksums"])
        reconcile_aliases(snapshot, decisions, counts)
        self.assertEqual(snapshot["suppressed"]["d"], {pos: target for pos, target in original.items() if pos not in restore})
        self.assertEqual(stats["datasets"], 1012229)
        self.assertFalse(reconcile_aliases(snapshot, decisions, counts))
        self.assertEqual(snapshot["groups"], unchanged_groups)
        self.assertEqual(snapshot["checksums"], unchanged_checksums)
