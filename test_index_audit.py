"""Offline feed -> audit -> release candidate -> record policy integration."""
from contextlib import closing, redirect_stdout
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import index_audit as audit
from index_delivery import lookup
from index_preview import classify, export, summary
from index_sitemaps import NS, SITE, iter_sitemap_entries

AT = "2025-04-03T12:00:00+00:00"
HOME = SITE + "/"
DESCRIPTION = ("Station observations include hourly water depth, reporting dates, measurement units "
               "and river names. Compare readings across regions and check seasonal variations.")


def record(kind, name, **extra):
    return dict({"kind": kind, "id": name, "title": name,
                 "canonicalUrl": f"{SITE}/record/{kind}/{name}"}, **extra)


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.base / "dist"
        self.out = self.base / "preview"
        self.core = self.root / "sitemap-pages-1.xml"
        self.index = self.root / "catalog/index.json"
        self.pages = self.root / "catalog/pages.json"
        for folder in ("catalog/services", "catalog/data", "guide"):
            (self.root / folder).mkdir(parents=True)
        self.enterContext(patch.object(audit, "BASE", self.base))
        self.enterContext(redirect_stdout(io.StringIO()))
        # Only synthetic evidence and local files. No production snapshots or probes.
        for name in ("index_audit.py", "index_policy.py", "index_sitemaps.py"):
            (self.base / name).write_text("# fixture\n")
        self.health = self.base / "source_health_snapshot.json"
        write_json(self.base / "source_health_manifest.json", {})
        strong = dict(source="https://data.gov.in/water", provider="Water Survey", topic="Water",
                      access="Open access", description=DESCRIPTION)
        self.verified = record("api", "verified", **strong)
        self.stale = record("api", "stale", **dict(strong, description=DESCRIPTION + " Earlier survey."))
        shared = [record("api", name, description=DESCRIPTION + " Repeated.")
                  for name in ("shared-a", "shared-b")]
        health = {f"api:{key}": dict(source_status="verified", check_scope="api_sample",
                                     last_checked_at=stamp, last_verified_at=stamp, url=strong["source"])
                  for key, stamp in (("verified", AT), ("stale", "2020-01-01T00:00:00Z"))}
        write_json(self.health, {"records": health})
        self.featured = record("dataset", "guide", canonicalUrl=SITE + "/items/guide", reviewed=True, **strong)
        self.curated = record("dataset", "curated", source_note="Published release",
                              source_references=[{"url": strong["source"]}], **strong)
        self.protected = record("dataset", "protected")
        self.stub = record("dataset", "stub")
        self.zero = record("dataset", "zero")
        self.duplicates = [record("dataset", name, title="Same series", source=strong["source"])
                           for name in ("dupe-a", "dupe-b")]
        editions = [record("dataset", "edition-" + year, title="Survey", source=strong["source"], edition=year)
                    for year in ("2021", "2022")]
        apis = [self.verified, self.stale, *shared]
        datasets = [self.featured, self.curated, self.protected, self.stub, self.zero, *self.duplicates, *editions]
        self.rows = apis + datasets
        self.manifest = {"counts": {"apis": len(apis), "datasets": len(datasets)}}
        for name, rows in (("apis", apis), ("datasets", datasets)):
            parts = []
            for i, batch in enumerate((rows[:-1], rows[-1:]), 1):
                if name == "apis":
                    rel = f"catalog/services/{i}.json"
                    data = json.dumps({"records": batch}).encode()
                else:
                    rel = f"catalog/data/{i}.jsonl.gz"
                    data = gzip.compress(b"".join(json.dumps(r).encode() + b"\n" for r in batch), mtime=0)
                (self.root / rel).write_bytes(data)
                parts.append(dict(url=HOME + rel, count=len(batch), bytes=len(data), sha256=sha256(data).hexdigest()))
            self.manifest[name] = {"parts": parts}
        write_json(self.index, self.manifest)
        write_json(self.pages, {"records": [self.featured], "count": 1, "allCount": len(self.rows)})
        entries = {"pages": [HOME, SITE + "/agents"], "apis": [r["canonicalUrl"] for r in apis],
                   "datasets": [r["canonicalUrl"] for r in datasets]}
        children = []
        for group, urls in entries.items():
            name = "sitemap-" + group + "-1.xml"
            children.append(f"<sitemap><loc>{HOME}{name}</loc></sitemap>")
            body = ""
            for url in sorted(urls):
                date = "" if url == self.curated["canonicalUrl"] else "<lastmod>2024-02-12</lastmod>"
                body += f"<url><loc>{url}</loc>{date}</url>"
            (self.root / name).write_text(f'<urlset xmlns="{NS}">{body}</urlset>')
        (self.root / "sitemap.xml").write_text(f'<sitemapindex xmlns="{NS}">{"".join(children)}</sitemapindex>')
        for relative, url in (("index.html", HOME), ("guide/guide.html", self.featured["canonicalUrl"])):
            (self.root / relative).write_text(
                f'<html><head><link rel="canonical" href="{url}"><meta name="robots" content="index,follow">'
                '</head><body>Fixture</body></html>')
        self.db = sqlite3.connect(self.base / "audit.sqlite")
        self.addCleanup(self.db.close)
        audit.setup(self.db)

    def begin(self, at=AT):
        return audit.begin(self.root, self.root, at, self.db)

    def test_full_candidate_protects_clicks_holds_duplicates_and_binds_runtime(self):
        self.assertEqual(self.begin(), self.manifest)
        clicks = {self.protected["canonicalUrl"]: 5, self.zero["canonicalUrl"]: 0,
                  self.duplicates[1]["canonicalUrl"]: 3, SITE + "/retired": 1}
        classify(self.db, clicks, [HOME])
        report = export(self.db, self.out, self.root)
        self.assertEqual(report, json.loads((self.out / "report.json").read_bytes()))
        self.assertIs(report["production_ready"], False)
        self.assertEqual(report["record_count"], len(self.rows))
        self.assertEqual(report["clicked_tier_3"], 2)
        self.assertEqual(report["unobserved_records"], len(self.rows) - 3)
        self.assertEqual(report["unmapped_clicks"], 1)
        self.assertEqual(report["unresolved_identity_groups"], 1)
        self.assertEqual(report["distinct_edition_groups"], 1)
        self.assertEqual(report["static_count"], 2)
        self.assertEqual(report["xml"]["missing_lastmod"], 1)
        self.assertEqual(report["xml"]["missing_families"], [])
        self.assertEqual(report["xml"]["counts"], {"core": 1, "featured": 2, "apis-verified": 1})
        self.assertEqual({url: date for _, url, date in iter_sitemap_entries(self.out / "xml")},
                         {HOME: "2024-02-12", self.featured["canonicalUrl"]: "2024-02-12",
                          self.verified["canonicalUrl"]: "2024-02-12", self.curated["canonicalUrl"]: None})
        self.assertIn(b"max-snippet:-1", (self.out / "static/guide/guide.html").read_bytes())
        self.assertNotIn(b"max-snippet", (self.root / "guide/guide.html").read_bytes())
        changes = {r["id"]: r for r in read_csv(self.out / "url_changes.csv")}
        self.assertEqual(len(changes), len(self.rows))
        self.assertEqual(changes["protected"]["disposition"], "protected")
        self.assertEqual(changes["stale"]["disposition"], "review_minimums")
        self.assertIn("health_stale", changes["stale"]["reasons"])
        for name in ("shared-a", "shared-b"):
            self.assertIn("description", changes[name]["reasons"])
        self.assertEqual(changes["stub"]["clicks"], "")
        self.assertEqual(changes["zero"]["clicks"], "0")
        self.assertEqual([r["id"] for r in read_csv(self.out / "duplicate_review.csv")], ["dupe-a", "dupe-b"])
        self.assertEqual(read_csv(self.out / "missing_traffic_owners.csv"), [{"url": SITE + "/retired", "clicks": "1"}])
        self.assertEqual(read_csv(self.out / "core_review.csv")[1]["disposition"], "keep_pending_review")
        runtime = self.out / "index-policy.sqlite"
        digest = sha256(self.index.read_bytes()).hexdigest()
        with closing(sqlite3.connect(runtime)) as decisions:
            self.assertEqual([r[1] for r in decisions.execute("PRAGMA table_info(decisions)")],
                             ["kind", "id", "canonical_url", "action"])
        for row in (self.protected, self.stale, *self.duplicates):
            self.assertIsNone(lookup(runtime, digest, row))
        for row in (self.zero, self.stub):
            self.assertEqual(lookup(runtime, digest, row).action, "noindex")
        for row in (self.verified, self.curated):
            self.assertEqual(lookup(runtime, digest, row).action, "index")
        for bad_digest, row in (("wrong", self.stub), (digest, record("dataset", "missing")), (digest, self.featured)):
            with self.assertRaises(ValueError):
                lookup(runtime, bad_digest, row)
        with self.assertRaises(ValueError):
            export(self.db, self.out)

    def test_click_import_preserves_case_state_and_protects_new_owners(self):
        first, second = (self.base / name for name in ("pages.csv", "overlap.csv"))
        url = self.stub["canonicalUrl"]
        first.write_text(f'\ufeffTop pages,Clicks\n{url}?utm_source=test&ref=left,"1,234"\n'
                         f'{url}?q=details,2\n{url}#section,1\n{url.upper()},8\n')
        second.write_text(f"URL,clicks\n{url},0\n{url}?gclid=abc,9\n")
        clicks = audit.read_clicks([first, second])
        self.assertEqual(clicks, {url: 1234, url + "?q=details": 2, url + "#section": 1,
                                  SITE + "/RECORD/DATASET/STUB": 8})
        self.begin()
        classify(self.db, {}, [HOME])
        before = summary(self.db)
        classify(self.db, clicks, [HOME])
        after = summary(self.db)
        self.assertEqual(after["proposed"]["protected"], 1)
        self.assertEqual(before["proposed"]["stub_preview"] - 1, after["proposed"]["stub_preview"])
        self.assertEqual(after["unmapped_clicks"], 3)
        alias = SITE + "/record/" + self.featured["kind"] + "/" + self.featured["id"]
        classify(self.db, {alias: 2, self.featured["canonicalUrl"]: 1, url + '/': 3}, [HOME])
        mapped = summary(self.db)
        self.assertEqual((mapped["clicked_records"], mapped["unmapped_clicks"]), (2, 0))
        self.assertEqual(self.db.execute("SELECT clicks FROM plan WHERE featured=1").fetchone()[0], 2)
        for invalid in ("Query,Clicks\nkeyword,3\n", "Page,Clicks\n,-1\n", f"Page,Clicks\n{url},-1\n"):
            first.write_text(invalid)
            with self.assertRaises(ValueError):
                audit.read_clicks([first])

    def test_resume_after_partial_failure_commits_each_batch_once(self):
        part = self.root / "catalog/data/2.jsonl.gz"
        original = part.read_bytes()
        part.write_bytes(original[:-1])
        with patch.object(audit, "BATCH", 1), self.assertRaises(ValueError):
            self.begin()
        self.assertEqual(audit.checkpoint(self.db, "dataset"), "1")
        self.assertIsNone(audit.checkpoint(self.db, "complete"))
        with self.assertRaises(ValueError):
            classify(self.db, {}, [HOME])
        part.write_bytes(original)
        for _ in range(2):
            self.begin()
            self.assertEqual(audit.checkpoint(self.db, "dataset"), "2")
            self.assertEqual(audit.checkpoint(self.db, "complete"), audit.checkpoint(self.db, "signature"))
            self.assertEqual(self.db.execute("SELECT count(*) FROM records").fetchone()[0], len(self.rows))

    def test_completed_parts_must_still_match_manifest_on_resume(self):
        self.begin()
        for rel in ("catalog/data/1.jsonl.gz", "catalog/services/1.json"):
            path = self.root / rel
            original = path.read_bytes()
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.subTest(path=rel), self.assertRaises(ValueError):
                self.begin()
            path.write_bytes(original)

    def test_snapshot_drift_rejected(self):
        with self.assertRaises(ValueError):
            self.begin("2025-04-03T12:00:00")
        self.begin()
        with self.assertRaises(ValueError):
            self.begin("2025-04-03T13:00:00Z")
        for path in (self.core, self.pages, self.index, self.health, self.base / "index_policy.py"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                self.begin()
            path.write_bytes(original)

    def test_reject_moved_featured_canonical(self):
        write_json(self.pages, {"count": 1, "allCount": len(self.rows),
                                "records": [dict(self.featured, canonicalUrl=HOME + "items/moved")]})
        with self.assertRaises(ValueError):
            self.begin()
        self.assertIsNone(audit.checkpoint(self.db, "complete"))

    def test_bad_part_origin_size_count_or_kind_rejected(self):
        part = self.manifest["apis"]["parts"][0]
        for changes in ({"url": HOME + "catalog/services/../1.json"},
                        {"url": "https://other.invalid/catalog/services/1.json"},
                        {"count": 999}, {"bytes": 0}, {"sha256": "0" * 64}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit.read_part(self.root, dict(part, **changes), "api")
        bad = json.dumps({"records": [self.stub]}).encode()
        (self.root / "catalog/services/1.json").write_bytes(bad)
        with self.assertRaises(ValueError):
            audit.read_part(self.root, dict(part, count=1, bytes=len(bad), sha256=sha256(bad).hexdigest()), "api")

    def test_reconcile_inventory_and_reject_noncore_inputs(self):
        self.begin()
        for url in (self.verified["canonicalUrl"], SITE + "/nobody"):
            with self.assertRaises(ValueError):
                classify(self.db, {}, [url])
        with self.db:
            self.db.execute("DELETE FROM inventory WHERE url=?", (self.stub["canonicalUrl"],))
            self.db.execute("INSERT INTO inventory VALUES(?,?,NULL)", (HOME + "missing", "sitemap-apis-1.xml"))
        with self.assertRaises(ValueError):
            classify(self.db, {}, [HOME])

    def test_missing_static_staging_creates_no_partial_candidate(self):
        self.begin()
        classify(self.db, {}, [HOME])
        (self.root / "index.html").unlink()
        with self.assertRaises(ValueError):
            export(self.db, self.out, self.root)
        self.assertFalse(self.out.exists())
        report = export(self.db, self.out)
        self.assertTrue(any("Static" in gate for gate in report["gates"]))
        self.assertFalse((self.out / "static").exists())


if __name__ == "__main__":
    unittest.main()
