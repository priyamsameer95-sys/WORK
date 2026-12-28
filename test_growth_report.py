import io
import json
import unittest

import growth_report as growth


WEEK = growth.monday("2026-12-21")


def request(stamp, name="Googlebot", status=200):
    return json.dumps({"type": "request", "data": {
        "clientUserAgent": name + "/1.0", "timestamp": stamp, "httpStatus": status,
        "requestPath": "/record/api/secret?private=1", "cacheResult": "HIT"}})


class GrowthReportTests(unittest.TestCase):
    def test_missing_and_zero_are_distinct(self):
        csv = io.StringIO("week_start,human_users,share_clicks,confirmed_chat_starts\n"
                          "2026-12-14,100,0,\n2026-12-21,110,5,0\n")
        rows = growth.report(WEEK, csv)["metrics"]
        self.assertEqual(rows["human_users"], {"previous": 100, "current": 110,
                                               "change": 10, "change_pct": 10})
        self.assertIsNone(rows["share_clicks"]["change_pct"])
        self.assertEqual(rows["share_clicks"]["change"], 5)
        self.assertIsNone(rows["confirmed_chat_starts"]["change"])
        self.assertEqual(rows["confirmed_chat_starts"]["current"], 0)
        self.assertIsNone(rows["bot_requests"]["current"])

    def test_raw_cdn_bounds_and_no_chat_inference(self):
        lines = [request("2026-12-14T00:00:00Z"),
                 request("2026-12-21T00:30:00+01:00"),
                 request("2026-12-21T00:00:00Z", "ChatGPT-User", 404),
                 request("2026-12-27T23:59:59Z", "OAI-SearchBot"),
                 request("2026-12-27T23:59:59Z", "Mozilla"),
                 request("2026-12-28T00:00:00Z"), '{"type":"summary"}']
        result = growth.report(WEEK, cdn=lines, complete=True)
        rows = result["metrics"]
        self.assertEqual(rows["bot_requests"]["previous"], 2)
        self.assertEqual(rows["bot_requests"]["current"], 2)
        self.assertEqual(rows["bot_4xx_5xx"]["current"], 1)
        self.assertEqual(rows["bot_2xx"]["current"], 1)
        self.assertEqual(rows["ChatGPT-User"]["current"], 1)
        for key in ("human_users", "chat_referral_sessions", "confirmed_chat_starts"):
            self.assertIsNone(rows[key]["current"])
        self.assertNotIn("secret", json.dumps(result))
        self.assertNotIn("private", growth.markdown(result))

    def test_normalized_and_origin_records(self):
        stamp = int(growth.datetime(2026, 12, 21, tzinfo=growth.timezone.utc).timestamp() * 1000)
        event = growth.cdn_event(json.loads(request(stamp)))
        logs = [json.dumps(dict(event, source=source)) for source in ("cdn", "origin", "local")]
        self.assertEqual(growth.report(WEEK, cdn=logs, complete=True)["metrics"]["bot_requests"]["current"], 1)
        partial = growth.report(WEEK, cdn=logs)
        self.assertIsNone(partial["metrics"]["bot_requests"]["current"])
        self.assertEqual(partial["partial_observations"][str(WEEK)], 1)
        self.assertIn("Partial CDN", growth.markdown(partial))

    def test_invalid_inputs(self):
        for csv in ("week_start,email\n", "week_start,human_users\n2026-12-21,-4\n",
                    "week_start\n2026-12-21\n2026-12-21\n", "week_start\n2026-12-22\n",
                    "week_start,human_users,returning_users\n2026-12-21,5,8\n"):
            with self.subTest(csv=csv), self.assertRaises(ValueError):
                growth.report(WEEK, io.StringIO(csv))
        with self.assertRaises(ValueError):
            growth.report(WEEK, complete=True)
        with self.assertRaisesRegex(ValueError, "line 1"):
            growth.report(WEEK, cdn=[request("2026-12-21T12:00:00")])


if __name__ == "__main__":
    unittest.main()
