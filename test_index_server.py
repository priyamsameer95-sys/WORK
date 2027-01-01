"""Exercise the composed candidate over an actual loopback HTTP connection."""
from contextlib import closing, contextmanager
import gzip
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from index_policy import POLICY_VERSION
from index_server import open_preview
from index_sitemaps import NS, SITE, generate_sitemaps
from index_static import stage_static
from test_catalog_pack_reader import fixture


class ServerTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.dist = root / "dist"
        self.output = root / "private"
        self.output.mkdir()
        (self.dist / "catalog").mkdir(parents=True)
        pack = root / "catalog_runtime/catalog.pack"
        pack.parent.mkdir()

        def records(members):
            key = "blocks/dataset/0001/0000.jsonl.gz"
            rows = gzip.decompress(members[key]).splitlines()
            row = json.loads(rows[0])
            row.update(title="Water stations", provider="Weather office", source="https://data.gov.in/water",
                       canonicalUrl=SITE + "/record/dataset/data-0", topic="Water",
                       metadataUrl=SITE + "/api/v2/records/dataset/data-0",
                       interactiveUrl=SITE + "/#view=d&id=0", access="Check access")
            rows[0] = json.dumps(row).encode()
            members[key] = gzip.compress(b"\n".join(rows) + b"\n")
        fixture(pack, records)
        with ZipFile(pack) as archive:
            manifest = archive.read("catalog/index.json")
        (self.dist / "catalog/index.json").write_bytes(manifest)
        digest = sha256(manifest).hexdigest()
        (self.dist / "sitemap-pages-1.xml").write_text(
            f'<urlset xmlns="{NS}"><url><loc>{SITE}/</loc></url></urlset>')
        (self.dist / "index.html").write_text(
            f'<html><head><link rel="canonical" href="{SITE}/"><meta name="robots" content="index,follow">'
            '</head><body>public</body></html>')
        (self.dist / "robots.txt").write_text("User-agent: *\nAllow: /\n")
        staged = stage_static(self.dist, self.output / "static", [SITE + "/"])
        (self.output / "static-map.json").write_text(json.dumps(staged))
        self.xml = generate_sitemaps([("core", SITE + "/", "2025-02-03")],
                                     self.output / "xml", review_only=True)
        self.db = self.output / "index-policy.sqlite"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
            db.executemany("INSERT INTO meta VALUES (?,?)",
                           [("schema_version", "1"), ("catalog_sha256", digest), ("policy_version", POLICY_VERSION)])
            db.execute("CREATE TABLE decisions(kind,id,canonical_url,action,PRIMARY KEY(kind,id))")
            for kind, prefix, count in (("api", "api", 101), ("dataset", "data", 2501)):
                db.executemany("INSERT INTO decisions VALUES (?,?,?,?)",
                               ((kind, f"{prefix}-{n}", f"{SITE}/record/{kind}/{prefix}-{n}", "noindex")
                                for n in range(count)))
        report = dict(catalog_sha256=digest, policy=POLICY_VERSION, mode="offline_review_only",
                      runtime_sha256=sha256(self.db.read_bytes()).hexdigest(),
                      production_ready=False, static_count=len(staged), xml=self.xml, record_count=2602)
        (self.output / "report.json").write_text(json.dumps(report))
        (self.output / "url_changes.csv").write_text("PRIVATE")
        self.env = patch.dict(os.environ, {"VERCEL": "", "VERCEL_ENV": "development", "CI_INDEX_PREVIEW": "0"})
        self.env.start()
        self.addCleanup(self.env.stop)

    @contextmanager
    def running(self):
        with open_preview(self.output, self.dist) as server:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            self.port = server.server_port
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
            thread.start()
            try:
                yield
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(os.environ["CI_INDEX_PREVIEW"], "0")

    def request(self, path, method="GET", body=None, headers=None):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=10)) as connection:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.headers, response.read()

    def test_static_and_dynamic_overlay_and_unchanged_metadata(self):
        with self.running():
            status, headers, body = self.request("/?ref=test")
            self.assertEqual(status, 200)
            self.assertEqual(headers["X-Robots-Tag"], "index, follow")
            self.assertIn(b'max-snippet:-1', body)
            status, headers, body = self.request("/record/dataset/data-0")
            self.assertEqual((status, headers["X-Robots-Tag"]), (200, "noindex, follow"))
            self.assertIn(b"Metadata only.", body)
            status, headers, body = self.request("/record/dataset/data-0", "HEAD")
            self.assertEqual((status, headers["X-Robots-Tag"], body), (200, "noindex, follow", b""))
            status, headers, body = self.request("/api/v2/records/dataset/data-0")
            self.assertEqual((status, json.loads(body)["title"]), (200, "Water stations"))
            self.assertNotIn(b"noindex", body)
            self.assertEqual(self.request("/robots.txt")[2], (self.dist / "robots.txt").read_bytes())

    def test_only_candidate_maps_no_private_files(self):
        (self.dist / "sitemap-datasets-1.xml").write_text("old")
        (self.dist / "linked").symlink_to(self.output / "report.json")
        with self.running():
            for file in self.xml["files"]:
                self.assertEqual(self.request("/" + file)[2], (self.output / "xml" / file).read_bytes())
            for path in ("/sitemap-datasets-1.xml", "/sitemap-apis-verified.xml", "/linked",
                         "/index-policy.sqlite", "/report.json", "/%2e%2e/private/url_changes.csv",
                         "/%2573itemap-datasets-1.xml", "/sitemap%3fdatasets", "/%252e%252e/private",
                         "/static-map.json", "/static/static-headers.json", "/url_changes.csv"):
                with self.subTest(path=path):
                    self.assertEqual(self.request(path)[0], 404)
            self.assertEqual(self.request("/", headers={"Host": "example.com"})[0], 403)

    def test_legacy_redirects_and_mcp(self):
        with self.running():
            status, headers, body = self.request("/search/all?q=India%20rain")
            self.assertEqual((status, headers["Location"], body), (302, "/#q=India+rain", b""))
            self.assertEqual(self.request("/search/apis?q=x&q=y")[0], 400)
            self.assertEqual(self.request("/sources")[1]["Location"], "/directory/sources")
            req = {"jsonrpc": "2.0", "method": "tools/list", "id": 1}
            status, _, body = self.request("/api/mcp", "POST", json.dumps(req), {"Content-Type": "application/json"})
            self.assertEqual(status, 200)
            self.assertIn("search_catalog", [tool["name"] for tool in json.loads(body)["result"]["tools"]])

    def test_enrichment_queue_is_local_and_idempotent(self):
        path = "/record/dataset/data-0"
        action = "/review/enrich" + path
        with self.running():
            self.assertIn(f'action="{action}"'.encode(), self.request(path)[2])
            origin = {"Origin": f"http://127.0.0.1:{self.port}"}
            self.assertEqual(self.request(action, "POST")[0], 403)
            self.assertEqual(self.request(action, "POST", "private", origin)[0], 400)
            self.assertEqual(self.request(action + "-missing", "POST", "", origin)[0], 404)
            self.assertEqual(self.request(action, "POST", "", origin)[0], 201)
            self.assertEqual(self.request("/enrichment.sqlite")[0], 404)
        with self.running():
            origin = {"Origin": f"http://127.0.0.1:{self.port}"}
            self.assertEqual(self.request(action, "POST", "", origin)[0], 200)
            with closing(sqlite3.connect(self.output / "enrichment.sqlite")) as db, db:
                self.assertEqual(db.execute("SELECT kind,id FROM flags").fetchall(), [("dataset", "data-0")])
                db.execute("DELETE FROM flags")
                db.executemany("INSERT INTO flags VALUES ('dataset',?,strftime('%s','now'))",
                               [(f"test-{i}",) for i in range(20)])
            status, headers, _ = self.request(action, "POST", "", origin)
            self.assertEqual((status, headers["Retry-After"]), (429, "60"))
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE decisions SET action='keep' WHERE id='data-0'")
        report_file = self.output / "report.json"
        report = json.loads(report_file.read_bytes())
        report["runtime_sha256"] = sha256(self.db.read_bytes()).hexdigest()
        report_file.write_text(json.dumps(report))
        with self.running():
            self.assertNotIn(b"Flag for enrichment", self.request(path)[2])
            headers = {"Origin": f"http://127.0.0.1:{self.port}"}
            self.assertEqual(self.request(action, "POST", "", headers)[0], 409)

    def test_preflight_rejects_tampered_input(self):
        for path in (self.dist / "catalog/index.json", self.output / "static/index.html",
                     self.output / "xml/sitemap-core.xml"):
            old = path.read_bytes()
            path.write_bytes(old + b" ")
            with self.subTest(path=path), self.assertRaises(ValueError), open_preview(self.output, self.dist):
                self.fail("Must not bind a mixed preview")
            path.write_bytes(old)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE meta SET value='different' WHERE key='catalog_sha256'")
        with self.assertRaises(ValueError), open_preview(self.output, self.dist):
            self.fail("Must not bind a mismatched runtime")

    def test_production_and_private_nesting_rejected(self):
        with patch.dict(os.environ, {"VERCEL_ENV": "production"}):
            with self.assertRaises(ValueError), open_preview(self.output, self.dist):
                self.fail("Do not run in production")
        with self.assertRaises(ValueError), open_preview(self.dist / "catalog", self.dist):
            self.fail("Do not expose candidate files")
