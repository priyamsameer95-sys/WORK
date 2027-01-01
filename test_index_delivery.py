"""Exercise the opt-in HTML policy without fetching a provider or deploying a site."""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api import catalog as endpoint
from catalog_http import LazyCatalog, dispatch
from discovery_pages import SITE
from index_policy import POLICY_VERSION
from test_discovery_output import Document


def record(kind):
    return dict(kind=kind, id="Source:AbC", title="River observations <2020>", provider="Water Service",
                topic="Water", source="https://data.gov.in/catalog/observations?start=1&limit=3",
                canonicalUrl=SITE + "/record/" + kind + "/Source:AbC",
                metadataUrl=SITE + "/api/v2/records/" + kind + "/Source:AbC",
                interactiveUrl=SITE + "/#view=d&id=4", access="Check access", snapshot="2020-10-15")


class Delivery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "index-policy.sqlite"
        self.rows = {(k, "Source:AbC"): record(k) for k in ("api", "dataset")}
        self.item = self.rows["dataset", "Source:AbC"]
        self.cat = LazyCatalog(self.db.with_name("catalog.pack"))
        self.cat._store = SimpleNamespace(info={"catalogSha256": "a" * 64},
                                          record=lambda kind, key: self.rows.get((kind, key)))
        self.path = "/record/dataset/Source:AbC"
        self.api = "/record/api/Source:AbC"
        self.metadata = "/api/v2/records/dataset/Source:AbC"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
            db.executemany("INSERT INTO meta VALUES (?,?)", [
                ("catalog_sha256", "a" * 64), ("schema_version", "1"), ("policy_version", POLICY_VERSION)])
            db.execute("CREATE TABLE decisions(kind, id, canonical_url, action, PRIMARY KEY(kind,id)) WITHOUT ROWID")
            db.executemany("INSERT INTO decisions VALUES(?,?,?,?)", [
                ("dataset", "Source:AbC", SITE + self.path, "noindex"),
                ("api", "Source:AbC", SITE + self.api, "index")])
        self.life = patch.dict(os.environ, {"CI_INDEX_PREVIEW": "1", "VERCEL_ENV": "preview"})
        self.life.start()
        self.addCleanup(self.life.stop)

    def update(self, sql, args=()):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(sql, args)

    def render(self, path, *, expected="index", canonical=None):
        status, headers, body = dispatch(self.cat, path)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn("CDN-Cache-Control", headers)
        self.assertEqual(headers["X-Robots-Tag"], expected + ", follow")
        text = body.decode()
        doc = Document(text)
        self.assertEqual(doc.canonicals, [canonical or SITE + path])
        meta = expected + ", follow" + (", max-snippet:-1" if expected == "index" else "")
        self.assertEqual(re.findall(r'<meta name="(?:robots|googlebot)" content="([^"]*)">', text), [meta])
        self.assertIn('aria-current="page"', text)
        self.assertIn('aria-label="Breadcrumb"', text)
        self.assertIn('River observations &lt;2020&gt;', text)
        self.assertIn('/directory/topics/water', doc.anchors)
        self.assertIn('WebPage', {node["@type"] for node in json.loads(doc.schemas[0])["@graph"]})
        return text, doc

    def test_stable_key_includes_kind_and_case(self):
        before = dict(self.item)
        text, doc = self.render(self.path, expected="noindex")
        self.assertIn("Metadata only.", text)
        self.assertIn("min-height:44px", text)
        self.assertIn("Open provider page", text)
        self.assertIn(self.item["source"], doc.anchors)
        self.assertFalse({"Dataset", "WebAPI"} & {node["@type"] for node in json.loads(doc.schemas[0])["@graph"]})
        self.assertEqual(self.item, before)
        text, doc = self.render(self.api)
        self.assertNotIn("metadata-notice", text)
        self.assertIn('"@type":"WebAPI"', text)
        self.assertEqual(dispatch(self.cat, self.path.lower())[0], 404)
        self.assertEqual(dispatch(self.cat, self.path.replace(":", "%3A")), dispatch(self.cat, self.path))
        self.assertEqual(dispatch(self.cat, self.path.replace(":", "%253A"))[0], 404)

    def test_flag_off_production_and_held_pages_preserve_response(self):
        with patch.dict(os.environ, CI_INDEX_PREVIEW="0"):
            control = dispatch(self.cat, self.path)
        self.assertNotIn("X-Robots-Tag", control[1])
        self.assertIn(b'"@type":"Dataset"', control[2])
        script_pattern = rb"<script[^>]* src=[^>]+>"
        self.assertEqual(re.findall(script_pattern, control[2]),
                         re.findall(script_pattern, dispatch(self.cat, self.path)[2]))
        with patch.dict(os.environ, VERCEL_ENV="production"):
            self.assertNotIn("X-Robots-Tag", dispatch(self.cat, self.path)[1])
            self.assertEqual(dispatch(self.cat, self.path)[2], control[2])
        with patch.dict(os.environ, VERCEL="1"):
            del os.environ["VERCEL_ENV"]
            self.assertEqual(dispatch(self.cat, self.path)[2], control[2])
        self.update("UPDATE decisions SET action='keep'")
        self.assertEqual(dispatch(self.cat, self.path), control)

    def test_trailing_slash_preserves_case_and_original_attribution(self):
        status, headers, body = dispatch(self.cat, self.path + "/", "ref=source&utm_term=a%20b")
        self.assertEqual((status, headers["Location"], body), (308, self.path + "?ref=source&utm_term=a%20b", b""))
        self.assertEqual(dispatch(self.cat, self.path + "missing/")[0], 404)
        self.assertEqual(dispatch(self.cat, self.metadata + "/")[0], 200)

    def test_missing_db_does_not_block_json_redirects_or_unknown_ids(self):
        baseline = dispatch(self.cat, self.metadata)
        self.assertEqual(json.loads(baseline[2]), self.item)
        self.db.unlink()
        self.assertEqual(dispatch(self.cat, self.metadata), baseline)
        self.assertEqual(dispatch(self.cat, self.path + "x")[0], 404)
        self.assertIsNone(dispatch(self.cat, "/records/asset.bin"))
        self.assertIsNone(dispatch(self.cat, "/"))
        self.assertEqual(dispatch(self.cat, self.path)[0], 503)
        self.assertFalse(self.db.exists())
        self.item["canonicalUrl"] = SITE + "/items/sat-ndvi:MOD13Q1"
        status, headers, _ = dispatch(self.cat, self.path)
        self.assertEqual((status, headers["Location"]), (308, "/items/sat-ndvi:MOD13Q1"))

    def test_invalid_artifacts_fail_without_caching(self):
        for sql in ("UPDATE meta SET value='wrong' WHERE key='catalog_sha256'",
                    "UPDATE meta SET value='2' WHERE key='schema_version'",
                    "UPDATE meta SET value='stale' WHERE key='policy_version'",
                    "UPDATE decisions SET action='invalid'", "DELETE FROM decisions", "DROP TABLE decisions"):
            with self.subTest(sql=sql):
                original = self.db.read_bytes()
                self.update(sql)
                status, headers, body = dispatch(self.cat, self.path)
                self.assertEqual((status, headers["Cache-Control"]), (503, "no-store"))
                self.assertNotIn(b"sqlite", body)
                self.db.write_bytes(original)

    def test_duplicate_has_single_correct_canonical(self):
        owner = SITE + "/items/sat-ndvi:MOD13Q1"
        self.update("UPDATE decisions SET action='canonical', canonical_url=? WHERE kind='dataset'", (owner,))
        text, doc = self.render(self.path, canonical=owner)
        self.assertIn(f'<meta property="og:url" content="{owner}">', text)
        self.assertIn(self.metadata, doc.anchors)
        self.assertEqual(json.loads(dispatch(self.cat, self.metadata)[2])["canonicalUrl"], SITE + self.path)
        for url in (SITE + self.path, SITE + self.api, SITE + "/items/Test#X", SITE + "/items/Test?x=1",
                    SITE + "/items/../admin", "https://other.net/items/Test", "/items/Test"):
            with self.subTest(url=url):
                self.update("UPDATE decisions SET canonical_url=? WHERE kind='dataset'", (url,))
                self.assertEqual(dispatch(self.cat, self.path)[0], 503)

    def test_provider_link_only_for_public_sources(self):
        for source in (None, "https://localhost/private", "https://data.gov.in/a?api_key=hidden",
                       "javascript:alert(1)", "http://127.0.0.1/"):
            with self.subTest(source=source):
                self.item["source"] = source
                self.item["provenance"] = source
                self.item["source_references"] = [{"url": source, "label": "Documentation"}]
                text, doc = self.render(self.path, expected="noindex")
                self.assertIn("Provider link unavailable.", text)
                self.assertNotIn("Open provider page", text)
                self.assertNotIn(source, doc.anchors)
                self.assertNotIn("api_key=hidden", text)

    def test_no_fabricated_provider_or_topic_on_sparse_record(self):
        for field in ("provider", "topic", "source"):
            self.item.pop(field)
        status, _, body = dispatch(self.cat, self.path)
        self.assertEqual(status, 200)
        self.assertIn(b"Provider link unavailable.", body)
        self.assertNotIn(b"/directory/topics/", body)
        self.assertIn(b"/directory/datasets", body)
        self.assertNotIn(b'"@type":"Dataset"', body)

    def test_local_preview_reads_the_actual_pack_identity(self):
        import gzip
        from test_catalog_pack_reader import fixture

        def insert_record(members):
            block = "blocks/dataset/0001/0000.jsonl.gz"
            rows = gzip.decompress(members[block]).splitlines()
            row = dict(self.item, id="data-0", canonicalUrl=SITE + "/record/dataset/data-0",
                       metadataUrl=SITE + "/api/v2/records/dataset/data-0")
            rows[0] = json.dumps(row).encode()
            members[block] = gzip.compress(b"\n".join(rows) + b"\n")

        path = "/record/dataset/data-0"
        fixture(self.cat.path, insert_record)
        store = LazyCatalog(self.cat.path)
        self.addCleanup(store._catalog().close)
        with patch.dict(os.environ):
            os.environ.pop("VERCEL_ENV", None)
            os.environ.pop("VERCEL", None)
            self.update("INSERT INTO decisions VALUES ('dataset','data-0',?,'noindex')", (SITE + path,))
            self.assertEqual(dispatch(store, path)[0], 503)
            self.update("UPDATE meta SET value=? WHERE key='catalog_sha256'", (store._catalog().info["catalogSha256"],))
            status, headers, body = dispatch(store, path)
            self.assertEqual((status, headers["X-Robots-Tag"]), (200, "noindex, follow"))
            self.assertIn(b"Metadata only.", body)

    def test_wsgi_rewrite_head_and_tracking(self):
        def serve(method, query):
            response = []
            env = {"REQUEST_METHOD": method, "PATH_INFO": "/api/catalog",
                   "QUERY_STRING": "_route=page&_kind=dataset&_record=Source%3AAbC" + query}
            with patch.object(endpoint, "store", self.cat):
                body = endpoint.serve(env, lambda status, headers: response.append((status, headers)))
            return response[0], b"".join(body)
        headers, body = serve("GET", "")
        self.assertEqual(headers[0], "200 OK")
        self.assertEqual(dict(headers[1])["X-Robots-Tag"], "noindex, follow")
        self.assertEqual(serve("GET", "&ref=abc&utm_source=a&utm_source=b&gclid=123"), (headers, body))
        self.assertEqual(serve("HEAD", ""), (headers, b""))
