"""Offline checks of MCP attribution at the production WSGI boundary."""
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import os
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import Mock, call, patch

import agent_gateway as gateway
import search_learning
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
        self.real_submit = search_learning.submit
        self.submit = Mock(return_value={"accepted": True, "private": PRIVATE})
        for context in (patch.dict(sys.modules, agent_ledger=ledger),
                        patch.dict(os.environ, VERCEL_ENV="production", CI_FEEDBACK_DISABLED="1"),
                        patch("search_learning.submit", self.submit)):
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
        rows = [{"type": "api", "id": RECORD, "url": PRIVATE, "feedback_token": PRIVATE},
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
        self.submit.assert_not_called()

    def test_legacy_results_and_guidance(self):
        row = {"kind": "api", "id": RECORD, "title": PRIVATE, "feedback_token": PRIVATE}
        with patch("catalog_atlas.search", return_value={"items": [row]}):
            self.request(tool("search_catalog", q=PRIVATE))
        with patch("api.catalog.store") as store, patch("catalog_guidance.entry", return_value=row):
            self.request(tool("get_guidance", id=RECORD, record_type="api"))
            store.record.assert_called_once_with("api", RECORD)
        self.assertEqual(self.observe.call_args_list, [
            call(KEY, "search_catalog", "ok", [("api", RECORD)]),
            call(KEY, "get_guidance", "ok", [("api", RECORD)]),
        ])
        self.submit.assert_not_called()

    def test_feedback_is_an_optional_write_in_discovery(self):
        _, _, body = self.request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tools = {t["name"]: t for t in json.loads(body)["result"]["tools"]}
        feedback = tools.pop("report_search_feedback")
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools.values()))
        self.assertFalse(feedback["annotations"]["readOnlyHint"])
        self.assertFalse(feedback["annotations"]["destructiveHint"])
        self.assertFalse(feedback["annotations"]["idempotentHint"])
        self.assertIn("opt-in", feedback["description"])
        schema = feedback["inputSchema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["required"]), {"token", "outcome"})
        self.assertEqual(schema["properties"]["token"]["maxLength"], 1024)
        self.assertEqual(schema["properties"]["outcome"]["enum"], ["helpful", "irrelevant"])
        self.submit.assert_not_called()

    def test_feedback_legacy_and_modern_are_redacted_and_unlinked(self):
        name = "report_search_feedback"
        for modern, outcome, key in ((False, "helpful", KEY), (True, "irrelevant", None)):
            req = tool(name, token=PRIVATE, outcome=outcome)
            req["id"] = 1
            headers = {}
            if modern:
                req["params"]["_meta"] = {gateway.VERSION_KEY: gateway.STATELESS, gateway.CAPABILITIES_KEY: {}}
                headers = {"HTTP_MCP_PROTOCOL_VERSION": gateway.STATELESS, "HTTP_MCP_METHOD": "tools/call",
                           "HTTP_MCP_NAME": name}
            status, _, body = self.request(req, key=key, **headers)
            self.assertEqual(status, 200)
            self.assertNotIn(PRIVATE.encode(), body)
            result = json.loads(body)["result"]
            self.assertFalse(result["isError"])
            self.assertEqual(json.loads(result["content"][0]["text"]), {"accepted": True})
            if modern:
                self.assertEqual(result["resultType"], "complete")
            self.assertEqual((self.event["tool"], self.event["outcome"]), (name, "ok"))
            self.assertNotIn(outcome, json.dumps(self.event))
        self.assertEqual(self.submit.call_args_list, [
            call(PRIVATE, "helpful", channel="ai"), call(PRIVATE, "irrelevant", channel="ai")])
        self.observe.assert_not_called()

    def test_feedback_check_uses_the_http_context_and_rolls_back(self):
        # Keep verification isolated from deployed state, including its refresh thread.
        def search(store, query):
            result = {"results": [{"kind": "api", "id": RECORD}]}
            search_learning.prepare(result, query, "all", {})
            return result

        self.submit.side_effect = self.real_submit
        with TemporaryDirectory() as tmp, patch.dict(os.environ, VERCEL="0"), \
                patch.object(search_learning, "_ready", False), \
                patch.object(search_learning, "_window", search_learning.Window()), \
                patch.object(search_learning, "refresh_if_due"), \
                patch.object(search_learning, "config", return_value=(b"x"*32, tmp + "/test.sqlite", True)), \
                patch("agent_gateway.search_catalog", side_effect=search):
            _, _, body = self.request(tool("search_catalog", query=PRIVATE), key=None, HTTP_X_CI_FEEDBACK_CHECK="1")
            token = json.loads(json.loads(body)["result"]["content"][0]["text"])["results"][0]["feedback_token"]
            _, _, reply = self.request(tool("report_search_feedback", token=token, outcome="helpful"), key=None)
            self.assertNotIn(token.encode(), reply)
            self.assertEqual(json.loads(json.loads(reply)["result"]["content"][0]["text"]),
                             {"accepted": True, "test_only": True})
            with search_learning.transaction(search_learning.config()) as db:
                self.assertEqual(db("SELECT COUNT(*) FROM listing_feedback_v1").fetchone()[0], 0)
            self.assertIsNone(search_learning.request.get())

    def test_malformed_feedback_and_notifications_never_submit(self):
        name = "report_search_feedback"
        args = {"token": PRIVATE, "outcome": "helpful"}
        for bad in ({}, {"token": PRIVATE}, {"outcome": "helpful"}, dict(args, query=PRIVATE),
                    dict(args, channel="human"), dict(args, outcome="other"), dict(args, outcome=[]),
                    dict(args, token=True), dict(args, token=" "), dict(args, token="x"*1025)):
            with self.subTest(bad=bad):
                _, _, body = self.request(tool(name, **bad))
                self.assertTrue(json.loads(body)["result"]["isError"])
                self.assertEqual(self.event["outcome"], "tool_error")
        req = tool(name, **args)
        del req["id"]
        self.assertEqual(self.request(req)[0], 202)
        self.submit.assert_not_called()
        self.observe.assert_not_called()

    def test_feedback_failures_do_not_echo_tokens_or_backend_errors(self):
        req = tool("report_search_feedback", token=PRIVATE, outcome="irrelevant")
        req["id"] = 1
        for exc, word in ((ValueError(PRIVATE), "expired"), (OverflowError(PRIVATE), "rate limit"),
                          (RuntimeError(PRIVATE), "unavailable"),
                          (OSError(PRIVATE), "unavailable"), (None, "not accepted")):
            self.submit.side_effect = exc
            self.submit.return_value = {"accepted": False, "error": PRIVATE}
            _, _, body = self.request(req)
            result = json.loads(body)["result"]
            self.assertTrue(result["isError"])
            self.assertNotIn(PRIVATE.encode(), body)
            self.assertIn(word, result["content"][0]["text"])
            self.assertEqual(self.event["outcome"], "tool_error")
        self.observe.assert_not_called()

    def test_empty_results_use_server_rows_not_the_total(self):
        req = tool("search_catalog", query=PRIVATE)
        req["params"]["_meta"] = {gateway.VERSION_KEY: gateway.STATELESS, gateway.CAPABILITIES_KEY: {}}
        with patch("agent_gateway.search_catalog", return_value={"results": [], "total": 8}):
            status, _, body = self.request(req, HTTP_MCP_PROTOCOL_VERSION=gateway.STATELESS,
                                           HTTP_MCP_METHOD="tools/call", HTTP_MCP_NAME="search_catalog")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["result"]["resultType"], "complete")
            self.assertEqual(self.event["outcome"], "empty")
        with patch("catalog_atlas.search", return_value={"items": [], "total": 12}):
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
