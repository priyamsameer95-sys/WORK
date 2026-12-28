"""Exercise catalog routes without sockets, provider requests, or external services."""
import html
import json
import re
import unittest
from urllib.parse import urlsplit

from catalog_guidance import entry
from catalog_http import dispatch, local_catalog
from discovery_pages import BRAND, SITE
from test_comparison_pages import references
from test_discovery_output import DIST, Document, resolve


# Real stable IDs cover sparse and rich records, including datasets whose
# descriptions only exist after server-side rendering.
DYNAMIC = (
    ("api", "fr-1702177564e8a744", "detailed", "api-operation"),
    ("api", "kr-15075883", "detailed", "api-fields"),
    ("api", "world-v3-037100b631c972", "detailed", "api-catalog"),
    ("api", "in-setu-megedistrict", "reference", "api-reference"),
    ("dataset", "6609437bb958c37011684ca8", "detailed", "dataflow"),
    ("dataset", "39077b135487272a1462bdbb", "detailed", "world-bank"),
    ("dataset", "8f536d8ab4edcde8418bcbf2", "detailed", "repository"),
    ("dataset", "5677cbf901281d4bdcd36e74", "reference", "doi"),
    ("dataset", "aa168b0c070ffd393c066c79", "reference", "reference"),
    ("api", "community-1579", "editorial", "written-answer"),
)


@unittest.skipUnless(DIST.is_dir(), "Build dist with python3 -B publish.py first")
class GuidanceDelivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = local_catalog(DIST)

    def metadata(self, path, query=""):
        status, headers, body = dispatch(self.catalog, path, query)
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("application/json"))
        self.assertEqual(headers["X-Robots-Tag"], "noindex")
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        if "include=guidance" in query:
            self.assertEqual(headers["Cache-Control"], "no-store")
        else:
            self.assertIn("public", headers["Cache-Control"])
        return json.loads(body)

    def test_public_metadata_only_changes_on_opt_in(self):
        for kind, key, level, rule in DYNAMIC:
            with self.subTest(key=key):
                path = f"/api/v2/records/{kind}/{key}"
                raw = self.metadata(path)
                self.assertEqual(raw, self.catalog.record(kind, key))
                self.assertNotIn("rule", raw)
                note = self.metadata(path, "include=guidance")
                self.assertEqual(note, entry(raw))
                self.assertEqual((note["level"], note["rule"]), (level, rule))
                self.assertEqual(note["canonicalUrl"], SITE+f"/record/{kind}/{key}")
                self.assertEqual(self.metadata(path), raw)
                query = f"_route=metadata&_kind={kind}&_record={key}&include=guidance"
                self.assertEqual(self.metadata("/api/catalog", query), note)

    def test_real_html_schema_and_citations_match_the_machine_response(self):
        for kind, key, level, rule in DYNAMIC:
            with self.subTest(key=key):
                api = f"/api/v2/records/{kind}/{key}"
                note = self.metadata(api, "include=guidance")
                status, headers, body = dispatch(self.catalog, f"/record/{kind}/{key}")
                self.assertEqual(status, 200)
                self.assertTrue(headers["Content-Type"].startswith("text/html"))
                self.assertNotIn("noindex", headers.get("X-Robots-Tag", ""))
                text = body.decode("utf-8")
                page = Document(text)
                self.assertEqual(page.canonicals, [note["canonicalUrl"]])
                self.assertEqual(page.alternates, {SITE + api})
                self.assertIn(note["source"], page.anchors)
                # Only count visible server markup, never embedded JSON or scripts.
                section, = re.findall(r'<(?:section|article) id="answer".*?</(?:section|article)>', text, re.S)
                for field in ("question", "answer", "caution"):
                    self.assertIn(html.escape(note[field]), section)
                if level != "editorial":
                    self.assertIn(html.escape(note["action"]), section)
                    self.assertIn("Generated from catalog metadata", section)
                    for label, value in note["facts"]:
                        self.assertIn(html.escape(label), section)
                        self.assertIn(html.escape(value), section)
                else:
                    self.assertNotIn("Generated from catalog metadata", section)
                graph = json.loads(page.schemas[0])["@graph"]
                web, = [node for node in graph if node["@type"] == "WebPage"]
                part = web["hasPart"]
                self.assertEqual(part["@id"], note["canonicalUrl"] + "#answer")
                self.assertEqual(part["name"], note["question"])
                self.assertEqual(part["text"], note["answer"])
                self.assertEqual(part["isBasedOn"], note.get("reference", note["source"]))
                self.assertEqual(part["author"], {"@id": SITE + "/#organization"})
                self.assertIn(f'name="citation_public_url" content="{note["canonicalUrl"]}"', text)
                self.assertIn('name="citation_author" content="Common Indices"', text)
                self.assertIn(' [Catalog record]">', text)
                listing, original = references(text)
                self.assertEqual((listing["author"], listing["url"]), (BRAND, note["canonicalUrl"]))
                self.assertEqual(original["url"], note["source"])
                self.assertNotEqual(original["author"], BRAND)
                if rule == "doi":
                    self.assertEqual(original["doi"], note["identifier"])
                    self.assertNotIn("doi", listing)

    def test_canonical_redirect_and_editorial_precedence(self):
        for key, level, destination in (
                ("api-0004", "detailed", "/directory/apis/api-0004"),
                ("community-1358", "editorial", "/directory/apis/community-1358"),
                ("community-0", "editorial", "/items/community-0")):
            with self.subTest(key=key):
                note = self.metadata("/api/v2/records/api/"+key, "include=guidance")
                self.assertEqual(note["level"], level)
                self.assertEqual(note["canonicalUrl"], SITE + destination)
                status, headers, body = dispatch(self.catalog, "/record/api/"+key)
                self.assertEqual((status, headers["Location"], body), (308, destination, b""))
                path = urlsplit(note["canonicalUrl"]).path
                page = resolve(path).read_text(encoding="utf-8")
                self.assertEqual(Document(page).canonicals, [note["canonicalUrl"]])
                self.assertEqual(references(page)[0]["url"], note["canonicalUrl"])

    def test_missing_record_and_disallowed_method_keep_error_contract(self):
        for method, expected in (("GET", 404), ("POST", 405)):
            with self.subTest(method=method):
                status, headers, data = dispatch(
                    self.catalog, "/api/v2/records/api/no-such-scale-entry", "include=guidance", method)
                self.assertEqual(status, expected)
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(set(json.loads(data)), {"error"})
