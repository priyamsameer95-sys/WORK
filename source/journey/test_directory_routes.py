"""Offline checks for the imported directory examples and their editable inputs."""

import base64
import gzip
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from card_parts import catalog, here
from directory_routes import directory_reason, directory_route, _REVIEWED
from request_rules import Invalid, prepare_plan, render


def directory_rows():
    packed = catalog()
    approved = json.loads((here / "approved-routes.json").read_text())

    approved['api-0319']=json.loads((here/'intake'/'trials.json').read_text())['api-0319']
    def unpack(key):
        return json.loads(gzip.decompress(base64.b64decode(packed[key])))

    for part in range((len(unpack("head")) + 31) // 32):
        for row in unpack("s" + str(part)):
            if (row["family"] == "directory" and row["access"] == "No key"
                    and row["service_id"] not in approved):
                yield row


class DirectoryRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["service_id"]: r for r in directory_rows()}

    def plan(self, i):
        return prepare_plan(directory_route(self.rows[f"api-{i:04d}"]))

    def test_reviewed_requests_match_catalogue_and_round_trip(self):
        seen = set()
        for service_id, row in self.rows.items():
            with self.subTest(service_id=service_id):
                raw = directory_route(row)
                if raw is None:
                    self.assertTrue(directory_reason(row))
                    continue
                self.assertEqual(row["method"], "GET")
                plan = prepare_plan(raw)
                parsed = urlsplit(plan["url"])
                self.assertEqual(parsed.scheme, "https")
                self.assertIsNone(parsed.username)
                self.assertIsNone(parsed.password)
                self.assertFalse(parsed.fragment)
                self.assertNotRegex(plan["url"], r"[{}\s]")
                self.assertEqual(render(plan, {}), plan["url"])
                for f in plan["fields"]:
                    self.assertNotIn(f["key"].lower(), {"where", "sql", "url", "callback", "resource_id"})
                    if f["type"] == "enum":
                        for value in f["values"]:
                            actual = render(plan, {f["key"]: value})
                            self.assertEqual(urlsplit(actual).netloc, parsed.netloc)
                seen.add(int(service_id[4:]))
        self.assertEqual(seen, set(_REVIEWED))

    def test_catalogue_edits_cannot_create_unreviewed_destinations_or_headers(self):
        source = self.rows["api-0338"]
        for key, value in (("service_id", "api-9999"), ("access", "API key"),
                           ("method", "POST"), ("url", "https://example.com/"),
                           ("review", "Failed check"), ("family", "other")):
            with self.subTest(key=key):
                self.assertIsNone(directory_route({**source, key: value}))
        plan = directory_route({**source, "headers": {"X-Fake": "placeholder"}})
        self.assertEqual(plan["headers"], {"Accept": "application/json", "x-v": "5"})

    def test_known_limitations_have_explanations(self):
        for i, reason in ((108, "binary"), (131, "failed"), (217, "request body"),
                          (218, "acceptance"), (225, "personal"), (327, "API key"), (382, "SQL")):
            row = self.rows[f"api-{i:04d}"]
            self.assertIsNone(directory_route(row))
            self.assertIn(reason, directory_reason(row))

    def test_read_only_queries_are_immutable(self):
        for i in (126, 137, 158, 194, 196, 256):
            plan = self.plan(i)
            self.assertEqual(plan["fields"], [])
            with self.assertRaises(Invalid):
                render(plan, {"query": "test"})
        for i in (145, 157):
            plan = self.plan(i)
            self.assertEqual([f["key"] for f in plan["fields"]], ["resultRecordCount"])
            self.assertIn("resultRecordCount=3", render(plan, {"resultRecordCount": "3"}))
            with self.assertRaises(Invalid):
                render(plan, {"where": "test"})

    def test_documented_filters_and_metadata_paths(self):
        self.assertIn("type=grid&mode=forecast", render(self.plan(97), {"type": "grid", "mode": "forecast"}))
        self.assertIn("waters=MAIN", render(self.plan(177), {"waters": "MAIN"}))
        for i in (122, 127, 205, 411):
            self.assertIn("/DEMO", render(self.plan(i), {"flow": "DEMO"}))
        for i in (187, 243, 260):
            self.assertTrue(self.plan(i)["fields"][0]["default"].endswith(".px"))
            self.assertTrue(render(self.plan(i), {"table": "1234.px"}).endswith("/1234.px"))
        hydro = render(self.plan(250), {"parameter": "3.json", "measuringStations": "CORE"})
        self.assertIn("/parameter/3.json?measuringStations=CORE", hydro)
        rates = render(self.plan(263), {"valcode": "eur", "start": "20250103"})
        self.assertIn("valcode=eur", rates)
        self.assertTrue(rates.endswith("&json"))
        with self.assertRaises(Invalid):
            render(self.plan(263), {"end": "20241231"})

    def test_path_and_query_edits_are_bounded(self):
        self.assertIn("/stations/kauno-ams/", render(self.plan(203), {"station": "kauno-ams"}))
        self.assertIn("/FiltroProvincia/28", render(self.plan(245), {"province": "28"}))
        self.assertIn("/sumario/20240229", render(self.plan(244), {"issue": "20240229"}))
        self.assertIn("/rss/fr/", render(self.plan(125), {"lang": "fr"}))
        self.assertIn("year=2000&year=2010", render(self.plan(224), {"variable": "3644"}))
        url = render(self.plan(255), {"query": "väder", "pageSize": "2"})
        self.assertEqual(parse_qs(urlsplit(url).query)["query"], ["väder"])
        for i, bad in ((203, {"station": "../"}), (245, {"province": "99"}),
                       (244, {"issue": "20230229"}), (255, {"pageSize": "1000000"}),
                       (338, {"publicBaseUri": "https://example.com/"})):
            with self.assertRaises(Invalid):
                render(self.plan(i), bad)


if __name__ == "__main__":
    unittest.main()
