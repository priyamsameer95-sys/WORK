"""Exercise the actual release inputs in a temporary workspace, never the checkout."""
import csv
from datetime import date, timedelta
import gzip
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import add_apis
import release_assets
from discovery_feeds import describe, public
from serve_extra import publication_rows
from test_catalog_search import build, fixture
from catalog_search import search, SearchIndexBuilder, MANIFEST


def candidate(**overrides):
    return dict({
        "title": "Sample station readings", "provider": "Example Observatory", "country": "Pakistan",
        "topic": "weather", "summary": "Daily rainfall totals by station.", "source": "https://example.org/",
        "docs": "https://example.org/docs", "endpoint": "https://api.example.org/stations/readings",
        "method": "GET", "format": "JSON", "protocol": "REST", "access": "No API key required",
        "price": "Free", "license": "Example terms", "caution": "Station coverage varies.",
        "uses": ["Compare station readings", "Report rainfall totals"], "steps": ["Select a station"],
        "inputs": ["station"], "outputs": ["rainfall_mm"], "tags": ["rainfall"],
        "evidence": "https://example.org/docs", "checked": "2025-01-01", "scope": "docs",
        "verification": "Reviewed example documentation", "reviewed": "yes",
    }, **overrides)


class ApiImportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "intake").mkdir()
        self.names = [add_apis.ARCHIVE, add_apis.LISTINGS, add_apis.REPORT,
                      "Searchable-APIs.csv.gz", "expansion.json"]
        for name in self.names:
            shutil.copyfile(add_apis.ROOT / name, self.root / name)
        self.original = self.snapshot()
        self.path = self.root / "batch.json"

    def snapshot(self):
        return {name: (self.root / name).read_bytes() for name in self.names}

    def batch(self, *records):
        self.path.write_text(json.dumps(records), encoding="utf8")
        return self.path

    def test_csv_dry_run_json_apply_and_repeat(self):
        rows = [candidate(), candidate(title="Station directory", endpoint="https://api.example.org/stations",
                                       scope="tested", verification="Checked response"),
                candidate(method="POST", title="Station lookup")]
        batch = self.root / "batch.csv"
        with batch.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, add_apis.FIELDS)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: "|".join(v) if isinstance(v, list) else v for k, v in row.items()})
        self.assertEqual(batch.read_text(encoding="utf-8-sig").splitlines()[0],
                         (add_apis.ROOT / "intake/api-template.csv").read_text().strip())
        ids = add_apis.run(batch, root=self.root)
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(self.original, self.snapshot())
        self.assertEqual(ids, add_apis.run(self.batch(*rows), apply=True, root=self.root))
        applied = self.snapshot()
        self.assertEqual(add_apis.release_additions(self.root), ids)
        old = json.loads(self.original[add_apis.REPORT])
        report = json.loads(applied[add_apis.REPORT])
        self.assertEqual(report, dict(old, apis=old["apis"] + 3))
        self.assertEqual(json.loads(gzip.decompress(applied[add_apis.ARCHIVE]))[:-3],
                         json.loads(gzip.decompress(self.original[add_apis.ARCHIVE])))
        extra, counts = publication_rows(report, archive=self.root / add_apis.ARCHIVE,
                                         expansion=self.root / "expansion.json")
        new = extra["api"][-3:]
        self.assertEqual(counts["apis"], report["apis"])
        self.assertEqual([r["id"] for r in new], ids)
        self.assertNotIn("exampleUrl", new[0])
        self.assertEqual(new[1]["exampleUrl"], rows[1]["endpoint"])
        self.assertNotIn("exampleUrl", new[2])
        new = [public(describe(r, "api", {}, False)) for r in new]
        page = search("kind=api&q=rainfall&country=Pakistan&format=json", build(new).__getitem__)
        self.assertEqual({r["id"] for r in page["items"]}, set(ids))
        with self.assertRaisesRegex(ValueError, "Duplicate endpoint"):
            add_apis.run(batch, apply=True, root=self.root)
        self.assertEqual(self.snapshot(), applied)

    def test_existing_records_cannot_change_during_append(self):
        archive = self.root / add_apis.ARCHIVE
        original = json.loads(gzip.decompress(archive.read_bytes()))
        original[0]["title"] += " changed"
        archive.write_bytes(gzip.compress(json.dumps(original).encode()))
        with self.assertRaisesRegex(ValueError, "changed or moved"):
            add_apis.release_additions(self.root)

    def test_search_build_retains_legacy_fingerprint_after_api_insert(self):
        source = fixture()
        prior = json.loads(build(source)[MANIFEST])
        self.assertNotIn("baselineRelease", prior)
        extra = dict(source[0], id="ci-new", title="New API")
        def extended(rows):
            builder = SearchIndexBuilder(baseline_apis=prior["api"])
            for row in rows:
                builder.add(row)
            return json.loads(dict(builder.assets())[MANIFEST])
        rows = [*source[:2], extra, *source[2:]]
        current = extended(rows)
        self.assertNotEqual(current["release"], prior["release"])
        self.assertEqual(current["baselineRelease"], prior["release"])
        with patch.multiple(release_assets, BASE_APIS=prior["api"], BASE_DATASETS=prior["dataset"],
                            EXPANDED="v2-" + prior["release"]):
            self.assertTrue(release_assets._approved_search(prior, []))
            self.assertTrue(release_assets._approved_search(current, ["ci-new"]))
            self.assertFalse(release_assets._approved_search(current, []))
            for index in (0, -1):
                changed = list(rows)
                changed[index] = dict(changed[index], title="Changed")
                self.assertFalse(release_assets._approved_search(extended(changed), ["ci-new"]))

    def test_bad_batch_including_core_and_intake_duplicates_leaves_release_intact(self):
        rows = json.loads(gzip.decompress(self.original[add_apis.ARCHIVE]))
        listed = next(r for r in rows if r["kind"] == "api" and r["method"] == "GET"
                      and add_apis._safe_url(r["endpoint"], "endpoint"))
        with gzip.open(self.root / "Searchable-APIs.csv.gz", "rt", encoding="utf-8-sig") as f:
            core = next(r for r in csv.DictReader(f) if r["method"] == "GET"
                        and add_apis._safe_url(r["url_or_example"], "endpoint"))
        batch = self.batch(candidate(), candidate(endpoint="https://API.example.org:443/stations/readings/?city=a"),
                           candidate(endpoint=listed["endpoint"]), candidate(endpoint=core["url_or_example"]),
                           candidate(reviewed="no"))
        with self.assertRaises(ValueError) as raised:
            add_apis.run(batch, apply=True, root=self.root)
        self.assertEqual(str(raised.exception).count("Duplicate endpoint"), 3)
        self.assertIn("Record 5", str(raised.exception))
        self.assertEqual(self.snapshot(), self.original)

    def test_rejects_unsafe_unverified_or_incomplete_rows(self):
        topics = json.loads(self.original[add_apis.REPORT])["topics"]
        for edits in (dict(source="http://example.org"), dict(docs="https://127.0.0.1/docs"),
                      dict(endpoint="https://example.org/data?access_token=example"),
                      dict(evidence="https://user:password@example.org/"), dict(title="=SUM(2,3)"),
                      dict(endpoint="https://example.org/{id}", scope="tested"),
                      dict(checked=(date.today() + timedelta(days=1)).isoformat()),
                      dict(reviewed="no"), dict(uses=["one"]), dict(outputs=[]), dict(topic="not-a-topic"),
                      dict(license=""), dict(scope="inferred"), dict(verification="")):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                add_apis._record(candidate(**edits), topics)

    def test_write_failure_restores_previous_files(self):
        replace = os.replace

        def fail_once(source, destination):
            if Path(source).name == "listings.csv":
                raise OSError("simulated write error")
            return replace(source, destination)

        with patch("add_apis.os.replace", side_effect=fail_once), self.assertRaisesRegex(OSError, "simulated"):
            add_apis.run(self.batch(candidate()), root=self.root, apply=True)
        self.assertEqual(self.snapshot(), self.original)
        self.assertFalse((self.root / "intake/.add-apis-backup").exists())
