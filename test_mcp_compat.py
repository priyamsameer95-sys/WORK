import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent_gateway import CAPABILITIES_KEY, STATELESS, TOOLS, VERSION_KEY, rpc
from catalog_http import dispatch
from test_catalog_search import build, fixture


class SearchCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = [{"provider": "Example", **row} for row in fixture()]
        assets = build(rows)
        by_id = {(row["kind"], row["id"]): row for row in rows}
        cls.store = SimpleNamespace(read_asset=assets.__getitem__, record_at=rows.__getitem__,
                                    record=lambda kind, key: by_id.get((kind, key)))

    def call(self, args, *, modern=False, error=False):
        params = {"name": "search_catalog", "arguments": args}
        environ = {}
        if modern:
            params["_meta"] = {VERSION_KEY: STATELESS, CAPABILITIES_KEY: {}}
            environ = {"HTTP_MCP_PROTOCOL_VERSION": STATELESS, "HTTP_MCP_METHOD": "tools/call",
                       "HTTP_MCP_NAME": "search_catalog"}
        status, response = rpc(self.store, {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                            "params": params}, environ)
        self.assertEqual(status, 200)
        result = response["result"]
        self.assertEqual(result["isError"], error, result)
        text = result["content"][0]["text"]
        return text if error else json.loads(text)

    def test_advertised_inputs_are_simple_objects(self):
        for tool in TOOLS:
            schema = tool["inputSchema"]
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            self.assertFalse({"oneOf", "anyOf", "allOf"} & schema.keys())
        search = next(t for t in TOOLS if t["name"] == "search_catalog")["inputSchema"]
        self.assertEqual(set(search["properties"]),
                         {"query", "q", "type", "kind", "country", "format", "limit", "cursor"})
        self.assertEqual(search["properties"]["limit"]["maximum"], 25)

    def test_defaults_and_response_shapes_follow_the_query_key(self):
        compact = self.call({"query": "weather"})
        legacy = self.call({"q": "weather"})
        self.assertEqual((compact["limit"], compact["type"], compact["count"]), (10, "all", 5))
        self.assertEqual((legacy["limit"], legacy["total"]), (5, 5))
        self.assertNotIn("results", legacy)
        self.assertNotIn("items", compact)
        self.assertEqual([r["id"] for r in compact["results"]], [r["id"] for r in legacy["items"]])
        self.assertEqual(legacy, self.call({"q": "weather", "type": "all"}))

    def test_both_protocols_accept_type_and_kind_with_country_and_format(self):
        for modern in (False, True):
            for key, field in (("q", "items"), ("query", "results")):
                for aliases in ({"type": "api"}, {"kind": "api"}, {"type": "api", "kind": "api"}):
                    args = {key: "weather", "country": "India", "format": "JSON", **aliases}
                    with self.subTest(modern=modern, args=args):
                        page = self.call(args, modern=modern)
                        self.assertEqual([r["id"] for r in page[field]], ["api-a"])
                page = self.call({key: "weather", "type": "dataset", "country": "UK"}, modern=modern)
                self.assertEqual([r["id"] for r in page[field]], ["dataset-c"])

    def test_cursor_stays_bound_to_filters(self):
        for key, field in (("query", "results"), ("q", "items")):
            args = {key: "weather", "country": "India", "limit": 1}
            first = self.call({**args, "type": "api"})
            following = {**args, "kind": "api", "cursor": first["nextCursor"]}
            second = self.call(following)
            self.assertEqual([page[field][0]["id"] for page in (first, second)], ["api-b", "api-a"])
            self.assertFalse(second.get("nextCursor"))
            self.call({**following, "country": "UK"}, error=True)

    def test_filtered_compact_mcp_matches_public_http(self):
        status, _, body = dispatch(self.store, "/api/v1/search",
                                   "q=weather&type=api&country=India&format=CSV&limit=25")
        self.assertEqual(status, 200)
        page = self.call({"query": "weather", "kind": "api", "country": "India",
                          "format": "CSV", "limit": 25}, modern=True)
        self.assertEqual(json.loads(body), page)
        self.assertEqual(page["results"][0]["id"], "api-a")

    def test_suggestions_need_a_separate_call_and_keep_the_filter(self):
        for key, field in (("query", "results"), ("q", "items")):
            args = {key: "precipitation", "country": "UK", "type": "dataset"}
            page = self.call(args)
            self.assertEqual(page[field], [])
            suggestion = page["suggestions"][0]
            self.assertEqual(suggestion["reason"], "related terms")
            retried = self.call({**args, key: suggestion["q"]})
            self.assertEqual(retried["total"], suggestion["total"])
            self.assertEqual([row["id"] for row in retried[field]], ["dataset-c"])
            natural = self.call({**args, key: "please find me weather"})
            self.assertEqual(natural["matchedQuery"], "weather")
            self.assertEqual([row["id"] for row in natural[field]], ["dataset-c"])

    def test_ambiguous_and_invalid_arguments_fail_before_catalog_access(self):
        bad = [{}, {"q": "weather", "query": "weather"}, {"query": "water", "q": "weather"}]
        for key in ("q", "query"):
            bad.extend({key: text} for text in ("", " ", None, [], "x" * 201, "\x00", "\ud800"))
            bad.extend({key: "weather", **extra} for extra in (
                {"type": "api", "kind": "dataset"}, {"type": "all", "kind": "api"},
                {"type": []}, {"kind": "all"}, {"country": None}, {"country": "x" * 101},
                {"format": " "}, {"format": 1}, {"cursor": []}, {"cursor": "abc"}, {"cursor": "x" * 161},
                {"limit": True}, {"limit": 0}, {"limit": 26}, {"limit": "5"}, {"extra": "x"}))
        with patch("agent_gateway.dispatch") as dispatch, patch("agent_gateway.search_catalog") as compact:
            for args in bad:
                with self.subTest(args=args):
                    self.call(args, error=True)
            dispatch.assert_not_called()
            compact.assert_not_called()


class GuidanceCompatibilityTests(unittest.TestCase):
    def call(self, args):
        status, response = rpc(None, {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "get_guidance", "arguments": args},
        }, {})
        self.assertEqual(status, 200)
        return response["result"]

    def test_schema_and_handler_accept_search_aliases(self):
        schema = next(t for t in TOOLS if t["name"] == "get_guidance")["inputSchema"]
        self.assertEqual(schema["required"], ["id"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"kind", "type", "record_type", "id"})
        for kind in ("api", "dataset"):
            for alias in ("kind", "type", "record_type"):
                with self.subTest(kind=kind, alias=alias), patch("agent_gateway.dispatch") as dispatch:
                    args = {"id": "water-001", alias: kind}
                    self.assertIn(kind, schema["properties"][alias]["enum"])
                    dispatch.return_value = (200, {}, json.dumps({"kind": kind, "id": "water-001"}).encode())
                    result = self.call(args)
                    self.assertFalse(result["isError"])
                    self.assertEqual(json.loads(result["content"][0]["text"]), {"kind": kind, "id": "water-001"})
                    self.assertEqual(dispatch.call_args.args[1:], (f"/api/v2/records/{kind}/water-001", "include=guidance"))

    def test_equal_aliases_are_accepted_and_conflicts_are_rejected(self):
        with patch("agent_gateway.dispatch", return_value=(200, {}, b"{}")) as dispatch:
            result = self.call({"kind": "api", "type": "api", "record_type": "api", "id": "water-001"})
            self.assertFalse(result["isError"])
            result = self.call({"kind": "api", "record_type": "dataset", "id": "water-001"})
            self.assertTrue(result["isError"])
            self.assertIn("Conflicting", result["content"][0]["text"])
            self.assertEqual(dispatch.call_count, 1)

    def test_invalid_arguments_do_not_reach_catalogue(self):
        bad = [{"id": "water-001"}, {"kind": "api"}, {"kind": "oops", "id": "water-001"},
               {"type": [], "id": "water-001"}, {"type": "api", "id": "../bad"},
               {"kind": "api", "id": "water-001", "extra": "ignored"}]
        with patch("agent_gateway.dispatch") as dispatch:
            for args in bad:
                with self.subTest(args=args):
                    self.assertTrue(self.call(args)["isError"])
            dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
