"""Exercise throttling and telemetry separately from catalog content assertions."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from time import perf_counter
import unittest
from unittest.mock import patch

from api.catalog import app
from audit_crawl_delivery import ALLOWED, BLOCKED, request, rewrite
import bot_telemetry as logs
from catalog_limits import Window


class Delivery(unittest.TestCase):
    def test_bot_events(self):
        output = StringIO()
        logs._pending.join()
        with redirect_stdout(output):
            for name in ALLOWED:
                ua = "Mozilla/5.0 (compatible; " + name.lower() + "/1.0)"
                self.assertEqual(logs.bot_name(ua), name)
                status, headers, body = request(app, rewrite("/api/v1/search?q=redacted&limit=26"), ua)
                self.assertEqual(status, 400)
                self.assertEqual(headers["cache-control"], "no-store")
            logs._pending.join()
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([event["bot_name"] for event in events], list(ALLOWED))
        for event in events:
            self.assertEqual(event["path"], "/api/v1/search")
            self.assertEqual(event["status_code"], 400)
            self.assertGreaterEqual(event["latency_ms"], 0)
            self.assertIsNone(event["cache_status"])
            self.assertIn("timestamp", event)
        self.assertNotIn("redacted", output.getvalue())
        for name in (*BLOCKED, "notGooglebot", "SomeCrawler"):
            self.assertIsNone(logs.bot_name(name))

    def test_cdn_projection(self):
        row = {"type": "request", "data": {"clientUserAgent": "Googlebot/2.1",
               "requestPath": "/browse?cookie=secret", "httpStatus": 200,
               "cacheResult": "HIT", "timestamp": "2026-12-28T04:00:00Z"}}
        event = logs.cdn_event(row)
        self.assertEqual(event["path"], "/browse")
        self.assertEqual(event["cache_status"], "HIT")
        self.assertIsNone(event["latency_ms"])
        self.assertIsNone(logs.cdn_event({"type": "summary"}))

    def test_perplexity_report_counts_identities_and_statuses_separately(self):
        def cdn(bot, path, status):
            return logs.cdn_event({"clientUserAgent": f"{bot}/1.0",
                                   "requestPath": path, "httpStatus": status, "timestamp": "now"})

        report = logs.perplexity_report([
            cdn("PerplexityBot", "/robots.txt", 200),
            cdn("Perplexity-User", "/record/api/api-0363?test=private", 200),
            cdn("Perplexity-User", "/record/api/api-0363", 429),
            cdn("Googlebot", "/robots.txt", 200),
        ])
        self.assertEqual(report["identity_source"], "user_agent")
        self.assertEqual(report["bots"]["PerplexityBot"]["requests"], 1)
        self.assertEqual(report["bots"]["Perplexity-User"], {"requests": 2, "paths": [
            {"path": "/record/api/api-0363", "status_code": 200, "requests": 1},
            {"path": "/record/api/api-0363", "status_code": 429, "requests": 1},
        ]})
        self.assertEqual(logs.perplexity_report([])["bots"]["Perplexity-User"]["requests"], 0)

    def test_logging_drops_when_full(self):
        with patch.object(logs, "_pending", logs.Queue(maxsize=1)):
            for _ in range(2):
                logs.record_visit("Googlebot", "/browse", 200, perf_counter())
            self.assertEqual(logs._pending.qsize(), 1)

    def test_window_expiry_and_capacity(self):
        window = Window(1, 60, 2)
        with patch("catalog_limits.monotonic", side_effect=[1, 2, 61, 61, 61]):
            self.assertEqual(window.retry_after("127.0.0.1"), 0)
            self.assertEqual(window.retry_after("127.0.0.1"), 59)
            self.assertEqual(window.retry_after("127.0.0.1"), 0)
            self.assertEqual(window.retry_after("127.0.0.2"), 0)
            self.assertEqual(window.retry_after("127.0.0.3"), 0)
        self.assertEqual(len(window.visits), 2)

    @unittest.skipUnless(Path("catalog_runtime/catalog.pack").exists(), "Requires release catalog")
    def test_rate_limit_precedes_search_and_ignores_cookies(self):
        target = rewrite("/api/v1/search?q=water&type=dataset&limit=1")
        with patch("catalog_limits.search_limit", Window(limit=1)):
            first = request(app, target)
            self.assertEqual(first[0], 200)
            self.assertEqual(first[1]["cache-control"], "no-store")
            self.assertNotIn("cdn-cache-control", first[1])
            status, headers, _ = request(app, target, cookie="__session=other")
            self.assertEqual(status, 429)
            self.assertIn("retry-after", headers)
            self.assertEqual(headers["cache-control"], "no-store")
            self.assertEqual(request(app, target, "PerplexityBot"), first)
            logs._pending.join()
