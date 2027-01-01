"""Check the public examples against direct and Vercel-rewritten paths."""
import json
from pathlib import Path
import unittest
from urllib.parse import quote
from unittest.mock import patch
from types import SimpleNamespace

from agent_gateway import TOOLS, call_tool, _result_records
from api import catalog
from audit_crawl_delivery import request, rewrite
from catalog_http import dispatch
from catalog_search import SearchError
from compact_records import resolve


def record(kind, identity):
    return dict(kind=kind, id=identity, title="Quarterly observations", provider="Water Board",
                canonicalUrl=f"https://commonindices.com/record/{kind}/{identity}",
                source="https://water.example.org/observations", access="No API key required")


class CompactLookups(unittest.TestCase):
    def setUp(self):
        rows = {("api", "Water"): record("api", "Water"), ("dataset", "Case:1"): record("dataset", "Case:1")}
        self.store = SimpleNamespace(record=lambda k, i: rows.get((k, i)))
        active = patch.object(catalog, "store", self.store)
        active.start()
        self.addCleanup(active.stop)

    def test_prefix_kind_and_unambiguous_id_resolve_same_citation(self):
        for ident, prefixed, kind in (("Water", "api_Water", "api"), ("Case:1", "ds_Case:1", "dataset")):
            path = "/api/v1/records/" + prefixed
            status, headers, raw = request(catalog.app, path)
            self.assertEqual(status, 200)
            self.assertEqual(headers["cache-control"], "no-store")
            self.assertEqual(headers["x-robots-tag"], "noindex")
            data = json.loads(raw)
            self.assertEqual((data["kind"], data["id"]), (kind, prefixed))
            self.assertIn(data["source_url"], data["citation"])
            for url in (path, path + "?_route=compact-record&_record=" + prefixed,
                        "/api/v1/records/" + ident, "/api/v1/records/" + ident + "?kind=" + kind):
                self.assertEqual(request(catalog.app, url)[2], raw)
            self.assertEqual(request(catalog.app, rewrite(path))[2], raw)
            capture = "id=" + quote(prefixed, safe="")
            for url in (path + "?" + capture,
                        path + "?_route=compact-record&_record=" + prefixed + "&" + capture,
                        rewrite(path) + "&" + capture):
                self.assertEqual(request(catalog.app, url), (200, headers, raw))
                self.assertEqual(request(catalog.app, url + "&kind=" + kind), (200, headers, raw))
                self.assertEqual(request(catalog.app, url + "&" + capture)[0], 400)
                self.assertEqual(request(catalog.app, url.replace(capture, "id=other"))[0], 400)
                self.assertEqual(request(catalog.app, url + "&extra=1")[0], 400)
            self.assertEqual(request(catalog.app, rewrite(path), method="HEAD"), (200, headers, b""))
            self.assertEqual(request(catalog.app, path, method="POST")[0], 405)
            for alias in ("type", "record_type", "kind"):
                result = call_tool(self.store, "get_record_details", {"id": ident, alias: kind})
                self.assertFalse(result["isError"])
                self.assertEqual(json.loads(result["content"][0]["text"]), data)
                self.assertEqual(_result_records("get_record_details", result, True), ("ok", [(kind, ident)]))

    def test_unknown_ambiguous_and_contradictory_ids(self):
        for suffix, code in (("api_", 400), ("api_Water?kind=dataset", 400), ("water", 404),
                             ("Water?kind=api&kind=api", 400), ("Water?other=1", 400),
                             ("Water?_route=compact-record&_record=other", 400),
                             ("Water?kind=", 400), ("ds_a%2Fb", 400), ("x"*201, 400)):
            self.assertEqual(request(catalog.app, "/api/v1/records/" + suffix)[0], code, suffix)
        with self.assertRaises(SearchError) as failed:
            resolve(SimpleNamespace(record=record), "both", None)
        self.assertEqual(failed.exception.status, 409)
        for args in ({"id": "Water", "type": "api", "kind": "dataset"},
                     {"id": "api_Water", "url": "https://example.org/"}, {"id": []}, {"id": "ds_Water"}):
            self.assertTrue(call_tool(self.store, "get_record_details", args)["isError"])

    def test_stored_health_reports_no_live_request(self):
        for name in ("get_record_details", "check_source_health"):
            spec = next(t for t in TOOLS if t["name"] == name)
            self.assertTrue(spec["annotations"]["readOnlyHint"])
        reply = call_tool(self.store, "check_source_health", {"id": "api_Water"})
        self.assertFalse(reply["isError"])
        data = json.loads(reply["content"][0]["text"])
        self.assertFalse(data["live"])
        self.assertIsNone(data["checked_at"])

    def test_agent_search_returns_usable_typed_id_and_preserves_legacy_type(self):
        row = dict(kind="api", type="api", title="Quarterly observations", id="Water",
                   summary="Water", source_url="https://water.example.org/observations",
                   url="https://commonindices.com/record/api/Water")
        page = dict(results=[row], count=1, total=1)
        with patch("agent_gateway.search_catalog", return_value=page):
            result = call_tool(self.store, "search_catalog", {"query":"groundwater","kind":"api"})
            self.assertFalse(result["isError"])
            self.assertEqual(_result_records("search_catalog", result, True), ("ok", [("api", "Water")]))
            hit = json.loads(result["content"][0]["text"])["results"][0]
            self.assertEqual(hit["id"], "api_Water")
            detail = call_tool(self.store, "get_record_details", {"id": hit["id"]})
            self.assertEqual(json.loads(detail["content"][0]["text"])["source_url"], hit["source_url"])
            legacy = call_tool(self.store, "search_catalog", {"query":"groundwater","type":"api"})
            self.assertEqual(json.loads(legacy["content"][0]["text"]), page)
            for bad in ({"limit":16}, {"type":"dataset"}, {"limit":True}):
                self.assertTrue(call_tool(self.store, "search_catalog", {"query":"test","kind":"api",**bad})["isError"])

    def test_search_and_detail_share_publisher_and_evidence(self):
        self.store.read_asset = lambda path: None
        def ranked(query, read, *, resolve, **kwargs):
            row = resolve("api", "Water")
            return {"total": 1, "items": [{"id": row["id"], "kind": row["kind"], "matchStatus": "partial"}]}
        with patch("catalog_public.search", side_effect=ranked):
            reply = call_tool(self.store, "search_catalog", {"query": "water", "kind": "api"})
        hit = json.loads(reply["content"][0]["text"])["results"][0]
        self.assertEqual(hit["publisher"], "Water Board")
        self.assertEqual(hit["matchStatus"], "partial")
        detail = call_tool(self.store, "get_record_details", {"id": hit["id"]})
        body = json.loads(detail["content"][0]["text"])
        for field in ("id", "publisher", "health", "tier", "auth", "source_url", "obs_range"):
            self.assertEqual(hit[field], body[field])

    @unittest.skipUnless((Path(__file__).parent / "catalog_runtime/catalog.pack").exists(), "Build the catalog first")
    def test_published_examples(self):
        store = catalog.deployment_catalog()
        for identity in ("api_water-001", "ds_22843f395ee050e846f6f8fb"):
            path = "/api/v1/records/" + identity
            code, _, body = dispatch(store, path)
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(body)["id"], identity)
