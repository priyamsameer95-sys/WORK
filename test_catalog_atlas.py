"""Exercise both hosted search routes and both MCP forms without models or network."""
from io import BytesIO
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode

from api import catalog
from catalog_http import LazyCatalog
from catalog_search import MANIFEST, SearchError
from test_catalog_search import build, ids, record


class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            record("api", "weather-key", "Weather", 35, provider="Stations", country="India",
                   source="https://example.org/private", access="API key required"),
            record("api", "weather-free", "Weather stations", 0, provider="Stations", country="India",
                   source="https://example.org/stations", access="No API key required", format="JSON and CSV"),
            record("dataset", "weather-data", "Weather records", 108, provider="Archives",
                   source="https://example.org/records", country="France", access="Open access"),
        ]
        assets = build(self.rows)
        self.release = json.loads(assets[MANIFEST])["release"]
        self.store = SimpleNamespace(
            read_asset=assets.__getitem__, record_at=self.rows.__getitem__,
            record=lambda kind, key: next((r for r in self.rows if (r["kind"], r["id"]) == (kind, key)), None))
        self.runtime = SimpleNamespace(is_enabled=Mock(return_value=True), ranked_search=Mock())
        self.ranked([2, 1, 0])
        for context in (patch.dict(sys.modules, atlas_runtime=self.runtime), patch.object(catalog, "store", self.store)):
            context.start()
            self.addCleanup(context.stop)

    def ranked(self, order):
        first = self.rows[order[0]] if order else None
        self.runtime.ranked_search.return_value = {
            "release": self.release + ".review", "ranker": "012345abcdef",
            "semantic_enabled": True, "contextual_enabled": False,
            "results": [dict(kind=self.rows[n]["kind"], id=self.rows[n]["id"], ordinal=n,
                             components={"internal": True}, title="untrusted title") for n in order],
            "answer": {"status": "listing" if order else "abstain",
                       "citations": [first["canonicalUrl"], first["source"]] if first else [],
                       "text": first["title"] if first else "No reliable catalog match.", "private": True},
            "notes": ["Catalog metadata only."], "diagnostics": {"private": True},
        }

    def request(self, route="search", expected=200, **params):
        env = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/catalog", "QUERY_STRING": "_route=" + route}
        if route == "mcp":
            request = {"jsonrpc": "2.0", "method": "tools/call", "id": 1,
                       "params": {"name": "search_catalog", "arguments": params}}
            body = json.dumps(request).encode()
            env.update(REQUEST_METHOD="POST", CONTENT_TYPE="application/json", CONTENT_LENGTH=str(len(body)),
                       **{"wsgi.input": BytesIO(body)})
        elif params:
            env["QUERY_STRING"] += "&" + urlencode(params)
        replies = []
        data = json.loads(b"".join(catalog.app(env, lambda status, headers: replies.append((status, dict(headers))))))
        (status, headers), = replies
        self.assertEqual(int(status[:3]), expected)
        self.assertEqual(headers["Cache-Control"], "no-store")
        if route == "mcp":
            self.assertFalse(data["result"]["isError"])
            return json.loads(data["result"]["content"][0]["text"])
        return data

    def test_public_contracts_and_mcp_share_the_same_ranked_records(self):
        v2 = self.request(q="weather", limit=1)
        self.assertEqual(self.request("mcp", q="weather", limit=1), v2)
        self.assertEqual(v2["total"], 3)
        self.assertEqual(v2["counts"], {"apis": 2, "datasets": 1})
        self.assertEqual(v2["items"][0]["position"], 108)
        self.assertEqual(v2["items"][0]["title"], "Weather records")
        self.assertEqual(v2["items"][0]["source_url"], self.rows[2]["source"])
        compact = self.request("compact", q="weather", limit=1)
        self.assertEqual(self.request("mcp", query="weather", limit=1), compact)
        self.assertEqual(compact["count"], 1)
        self.assertEqual(compact["results"][0]["id"], "weather-data")
        self.assertEqual(compact["results"][0]["type"], "dataset")
        for result in (v2, compact):
            self.assertEqual(result["ranking"], "atlas")
            self.assertEqual(result["ranker"], "012345abcdef")
            self.assertTrue(result["semantic_enabled"])
            self.assertFalse(result["contextual_enabled"])
            self.assertEqual(result["notes"], ["Catalog metadata only."])
            self.assertEqual(result["answer"]["citations"][1], self.rows[2]["source"])
            for field in ("ordinal", "components", "diagnostics", "private"):
                self.assertNotIn(field, json.dumps(result))

    def test_cursors_bind_the_same_query_filters_release_and_order(self):
        first = self.request(q="weather", limit=1)
        cursor = first["nextCursor"]
        last = self.request(q="weather", cursor=cursor, limit=2)
        self.assertEqual(ids(first) + ids(last), ["weather-data", "weather-free", "weather-key"])
        self.assertIsNone(last["nextCursor"])
        for params in ({"q": "water"}, {"q": "weather", "country": "India"}, {"q": "weather", "kind": "api"}):
            self.request(expected=400, cursor=cursor, **params)
        self.assertEqual(self.runtime.ranked_search.call_count, 2)
        self.request(expected=400, cursor=cursor.rsplit("_", 1)[0] + "_42", q="weather")
        self.ranked([1, 2, 0])
        self.request(expected=409, cursor=cursor, q="weather")
        self.ranked([2, 1, 0])
        self.runtime.ranked_search.return_value["release"] = self.release + ".new"
        self.request(expected=409, cursor=cursor, q="weather")
        self.runtime.is_enabled.return_value = False
        self.request(expected=409, cursor=cursor, q="weather")

    def test_filters_and_partial_guidance(self):
        self.ranked([1])
        data = self.runtime.ranked_search.return_value
        data["results"][0].update(matchStatus="partial", scopeNote="Location uncertain.", unconfirmed=["place"])
        data["answer"].update(status="partial")
        data["answer"]["citations"].append("https://example.com/?token=secret")
        result = self.request(q="weather no key", kind="api", country="INDIA", format="CSV", access="No key")
        self.runtime.ranked_search.assert_called_once_with(
            "weather no key", "api", 100, {"country": "india", "format": "csv", "access": "keyless"})
        self.assertEqual(ids(result), ["weather-free"])
        self.assertEqual(result["items"][0]["unconfirmed"], ["place"])
        self.assertEqual(result["answer"]["status"], "partial")
        self.assertNotIn("secret", json.dumps(result))

    def test_empty_ranked_set_is_a_deliberate_abstention(self):
        self.ranked([])
        for route in ("search", "compact", "mcp"):
            page = self.request(route, **({"query": "weather"} if route == "mcp" else {"q": "weather"}))
            self.assertEqual(page["total"], 0)
            self.assertEqual(page["answer"]["status"], "abstain")
            self.assertEqual(page["answer"]["citations"], [])
            self.assertEqual(page.get("items", page.get("results")), [])

    def test_invalid_search_and_browse_never_initialize_atlas(self):
        for params in ({"q": "weather", "limit": 51}, {"q": "weather", "kind": "all"},
                       {"q": "weather", "access": "anything"}, {"q": "x" * 201},
                       {"q": "weather", "cursor": "A1_123"}, {"q": "weather", "cursor": "bad"}):
            self.request(expected=400, **params)
        self.request("compact", expected=400, q="weather", limit=26)
        page = self.request(kind="api", limit=1)
        self.assertEqual(ids(page), ["weather-key"])
        self.assertEqual(ids(self.request(kind="api", cursor=page["nextCursor"])), ["weather-free"])
        self.runtime.is_enabled.assert_not_called()

    def test_runtime_failure_is_redacted_and_native_cursors_remain_native(self):
        cursor = self.request(q="weather", limit=1)["nextCursor"]
        self.runtime.ranked_search.side_effect = SearchError(503, "private-url-and-query")
        with self.assertLogs("catalog_atlas") as lines:
            native = self.request(q="weather", limit=1)
            failed = self.request(q="weather", cursor=cursor, expected=503)
        self.assertNotIn("private-url-and-query", str((lines.output, native, failed)))
        self.assertEqual(ids(native), ["weather-key"])
        self.runtime.ranked_search.reset_mock(side_effect=True)
        last = self.request(q="weather", cursor=native["nextCursor"])
        self.assertEqual(ids(last), ["weather-free", "weather-data"])
        self.runtime.ranked_search.assert_not_called()

    def test_stale_or_ineligible_results_fall_back_to_the_current_catalog(self):
        with self.assertLogs("catalog_atlas"):
            self.ranked([0])
            self.assertEqual(ids(self.request(q="weather no key")), ["weather-free", "weather-data"])
            self.ranked([2])
            self.assertEqual(ids(self.request(q="weather", kind="api")), ["weather-key", "weather-free"])
            self.runtime.ranked_search.return_value["results"][0]["ordinal"] = 0
            self.assertNotIn("ranking", self.request(q="weather"))
            self.ranked([2])
            self.runtime.ranked_search.return_value["release"] = "obsolete"
            self.assertNotIn("ranking", self.request(q="weather"))

    def test_citation_corrections_follow_both_public_record_paths(self):
        store = LazyCatalog("unused")
        row = record("api", "community-397", "Hirak", source="https://rates.hirak.site/",
                     canonicalUrl="https://commonindices.com/directory/apis/community-397")
        with patch.object(store, "_catalog") as opened:
            opened.return_value.record.return_value = opened.return_value.record_at.return_value = row
            direct = store.record("api", "community-397")
            self.assertEqual(direct, store.record_at(0))
            self.assertTrue(direct["source"].startswith("https://web.archive.org/"))
            self.assertEqual(row["source"], "https://rates.hirak.site/")
