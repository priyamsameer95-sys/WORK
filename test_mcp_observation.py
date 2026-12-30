"""Offline checks of MCP attribution at the production WSGI boundary."""
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import os
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, call, patch

import agent_gateway as gateway
from api.catalog import app
from catalog_http import dispatch


KEY = "ci1_" + "b" * 41 + "_-"
PRIVATE = "synthetic-private-marker"
RECORD = "test-canonical-id"


def tool(name, **arguments):
    return {"jsonrpc": "2.0", "id": PRIVATE, "method": "tools/call",
            "params": {"name": name, "arguments": arguments}}


class MCPObservationTests(unittest.TestCase):
    def setUp(self):
        ledger = ModuleType("agent_ledger")
        self.observe = ledger.observe = Mock()
        for context in (patch.dict(sys.modules, agent_ledger=ledger),
                        patch.dict(os.environ, VERCEL_ENV="production")):
            context.start()
            self.addCleanup(context.stop)

    def request(self, request, key=KEY, **headers):
        data = request if isinstance(request, bytes) else json.dumps(request).encode()
        env = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/catalog",
               "QUERY_STRING": "_route=mcp", "CONTENT_TYPE": "application/json",
               "CONTENT_LENGTH": str(len(data)), "wsgi.input": BytesIO(data),
               "HTTP_USER_AGENT": PRIVATE, "REMOTE_ADDR": "192.0.2.123"}
        if key is not None:
            env["HTTP_X_CI_INTEGRATION_KEY"] = key
        env.update(headers)
        replies = []
        log = StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            body = b"".join(app(env, lambda status, fields: replies.append((int(status[:3]), fields))))
        (status, fields), = replies
        self.assertEqual(dict(fields)["Cache-Control"], "no-store")
        for marker in (PRIVATE, KEY, RECORD, "192.0.2.123"):
            self.assertNotIn(marker, log.getvalue())
        self.assertNotIn(KEY.encode(), body)
        if os.environ.get("VERCEL_ENV") == "production":
            self.event = json.loads(log.getvalue())
            self.assertEqual(set(self.event), {"event", "status", "method", "tool", "outcome", "key_present"})
            self.assertEqual(self.event["event"], "ci_mcp_outcome")
            self.assertIs(self.event["key_present"], key == KEY)
            self.assertEqual(self.event["status"], status)
        else:
            self.assertEqual(log.getvalue(), "")
        return status, fields, body

    def test_compact_search_and_alias_details_use_returned_records(self):
        rows = [{"type": "api", "id": RECORD, "url": PRIVATE},
                {"kind": "dataset", "id": "second-id", "title": PRIVATE}]
        with patch("agent_gateway.search_catalog", return_value={"results": rows, "query": PRIVATE}):
            req = tool("search_catalog", query=PRIVATE)
            self.assertEqual(self.request(req, key=None), self.request(req))
            self.assertEqual(self.event["outcome"], "ok")
        for kind, identity in (("api", RECORD), ("dataset", "second-id")):
            with patch("catalog_public._aliases", return_value={(kind, PRIVATE): identity}), \
                    patch("catalog_public._details", return_value={"kind": kind, "id": identity}) as details:
                self.request(tool(f"get_{kind}_details", slug_or_id=PRIVATE))
                self.assertEqual(details.call_args.args[1:], (kind, identity))
        self.assertEqual(self.observe.call_args_list, [
            call(KEY, "search_catalog", "ok", [("api", RECORD), ("dataset", "second-id")]),
            call(KEY, "get_api_details", "ok", [("api", RECORD)]),
            call(KEY, "get_dataset_details", "ok", [("dataset", "second-id")]),
        ])

    def test_legacy_results_and_guidance(self):
        row = {"kind": "api", "id": RECORD, "title": PRIVATE}
        with patch("catalog_search.search", return_value={"items": [row]}):
            self.request(tool("search_catalog", q=PRIVATE))
        with patch("api.catalog.store") as store, patch("catalog_guidance.entry", return_value=row):
            self.request(tool("get_guidance", id=RECORD, record_type="api"))
            store.record.assert_called_once_with("api", RECORD)
        self.assertEqual(self.observe.call_args_list, [
            call(KEY, "search_catalog", "ok", [("api", RECORD)]),
            call(KEY, "get_guidance", "ok", [("api", RECORD)]),
        ])

    def test_empty_results_use_server_rows_not_the_total(self):
        req = tool("search_catalog", query=PRIVATE)
        req["params"]["_meta"] = {gateway.VERSION_KEY: gateway.STATELESS, gateway.CAPABILITIES_KEY: {}}
        suggestions = [{"q": PRIVATE, "reason": "fewer terms", "total": 12}]
        with patch("agent_gateway.search_catalog", return_value={"results": [], "total": 8,
                                                                  "suggestions": suggestions}):
            status, _, body = self.request(req, HTTP_MCP_PROTOCOL_VERSION=gateway.STATELESS,
                                           HTTP_MCP_METHOD="tools/call", HTTP_MCP_NAME="search_catalog")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["result"]["resultType"], "complete")
            self.assertEqual(self.event["outcome"], "empty")
        with patch("catalog_search.search", return_value={"items": [], "total": 12, "suggestions": suggestions}):
            self.request(tool("search_catalog", q=PRIVATE))
            self.assertEqual(self.event["outcome"], "empty")
        self.assertEqual(self.observe.call_args_list, [call(KEY, "search_catalog", "empty", [])] * 2)

    def test_partial_or_invalid_result_ids_never_enter_a_run(self):
        row = {"kind": "api", "id": RECORD}
        for bad in (None, {}, {"kind": "api", "id": "../" + PRIVATE},
                    {"kind": "api", "type": "dataset", "id": RECORD}):
            with patch("agent_gateway.search_catalog", return_value={"results": [row, bad]}):
                self.request(tool("search_catalog", query=PRIVATE))
            self.assertEqual(self.event["outcome"], "tool_error")
            self.observe.assert_called_once_with(KEY, "search_catalog", "error", [])
            self.observe.reset_mock()

    def test_failed_calls_do_not_count_as_success(self):
        status, _, body = self.request(tool("search_catalog", query=PRIVATE, limit=0))
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["result"]["isError"])
        self.assertEqual(self.event["outcome"], "tool_error")
        self.observe.assert_called_once_with(KEY, "search_catalog", "error", [])
        status, _, body = self.request(tool(PRIVATE))
        self.assertEqual(status, 200)
        self.assertIn("error", json.loads(body))
        self.assertEqual(self.event["outcome"], "rpc_error")
        self.assertIsNone(self.event["tool"])
        self.assertEqual(self.observe.call_count, 1)
        self.request(tool("get_guidance", id=RECORD, kind="api"), HTTP_MCP_PROTOCOL_VERSION=PRIVATE)
        self.assertEqual(self.event["outcome"], "rpc_error")
        self.observe.assert_called_with(KEY, "get_guidance", "error", [])

    def test_setup_notifications_and_invalid_requests_are_unlinked(self):
        for method in ("ping", "tools/list", "initialize"):
            self.request({"jsonrpc": "2.0", "id": PRIVATE, "method": method})
            self.assertEqual((self.event["method"], self.event["outcome"]), (method, "setup"))
        req = tool("search_catalog", query=PRIVATE)
        del req["id"]
        self.assertEqual(self.request(req)[0], 202)
        self.assertEqual(self.event["method"], "notification")
        self.request({"jsonrpc": "2.0", "id": PRIVATE, "method": PRIVATE})
        self.assertEqual((self.event["method"], self.event["outcome"]), ("other", "rpc_error"))
        for data, headers, status in ((b"{", {}, 400), (req, {"REQUEST_METHOD": "GET"}, 405),
                                      (req, {"HTTP_ORIGIN": PRIVATE}, 403),
                                      (req, {"CONTENT_TYPE": "text/plain"}, 415)):
            self.assertEqual(self.request(data, **headers)[0], status)
            self.assertEqual(self.event["outcome"], "http_error")
        self.observe.assert_not_called()

    def test_missing_or_invalid_keys_skip_ledger_import(self):
        original = __import__
        with patch("builtins.__import__", wraps=original) as imports, \
                patch("agent_gateway.search_catalog", return_value={"results": []}):
            for key in (None, "", KEY[:-1], KEY + "a", KEY + "\n", KEY[:-1] + "+", " " + KEY):
                self.request(tool("search_catalog", query=PRIVATE), key=key, HTTP_AUTHORIZATION=KEY)
                self.assertEqual(self.event["outcome"], "empty")
        self.assertFalse(any(c.args[0] == "agent_ledger" for c in imports.call_args_list))
        self.observe.assert_not_called()

    def test_ledger_failure_preserves_public_response_and_headers(self):
        self.observe.side_effect = RuntimeError(KEY + PRIVATE)
        req = tool("search_catalog", query=PRIVATE)
        with patch("agent_gateway.search_catalog", return_value={"results": [{"kind": "api", "id": RECORD}]}):
            without_key = self.request(req, key=None)
            self.assertEqual(self.request(req), without_key)
            self.assertEqual(self.event["outcome"], "ok")
            with patch.dict(os.environ, VERCEL_ENV="preview"):
                self.assertEqual(self.request(req), without_key)
        self.assertEqual(self.observe.call_count, 2)

    def test_unavailable_aggregate_stream_does_not_break_linked_calls(self):
        with patch("agent_gateway.search_catalog", return_value={"results": []}), \
                patch("builtins.print", side_effect=OSError(PRIVATE)):
            data = json.dumps(tool("search_catalog", query=PRIVATE)).encode()
            headers = {"HTTP_X_CI_INTEGRATION_KEY": KEY, "REQUEST_METHOD": "POST",
                       "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(data)),
                       "wsgi.input": BytesIO(data)}
            response = gateway.serve_mcp(None, headers, lambda status, _: self.assertEqual(status, "200 OK"))
            self.assertFalse(json.loads(b"".join(response))["result"]["isError"])
            self.observe.assert_called_once_with(KEY, "search_catalog", "empty", [])

    def test_privacy_includes_optional_attribution(self):
        status, _, body = dispatch(None, "/api/v2/privacy")
        self.assertEqual(status, 200)
        notice = json.loads(body)
        self.assertIn("X-CI-Integration-Key", notice["verification"])
        for duration in ("30 minutes", "30 days", "90 days"):
            self.assertIn(duration, notice["verification_privacy"])


if __name__ == "__main__":
    unittest.main()
