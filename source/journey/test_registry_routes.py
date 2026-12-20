"""Offline checks on the published Rust catalog, no provider calls."""
import base64
import gzip
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from card_parts import catalog
from registry_routes import registry_exceptions, registry_route
from request_rules import Invalid, prepare_plan, render
from serve import check_url


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packed = catalog()

        def block(key):
            return json.loads(gzip.decompress(base64.b64decode(packed[key])))

        cls.block = staticmethod(block)
        cls.services = {
            r["service_id"]: r
            for i in range((len(block("head")) + 31) // 32)
            for r in block("s" + str(i))
            if r.get("family") == "registry" and r.get("source_key") == "fr"
        }

    def test_catalog(self):
        plans = []
        for key, r in self.services.items():
            with self.subTest(key=key):
                route = registry_route(r, self.block)
                if route is None:
                    continue
                self.assertEqual(r["access"], "open")
                plan = prepare_plan(route)
                self.assertEqual(render(plan, {}), route["url"])
                edits = {f["key"]: f["values"][-1] if f["type"] == "enum"
                         else str(f.get("max", "Paris")) for f in plan["fields"]}
                self.assertEqual(check_url(render(plan, edits)), check_url(plan["url"]))
                url = urlsplit(plan["url"])
                self.assertEqual(url.scheme, "https")
                self.assertIsNone(url.username)
                self.assertNotIn("{", plan["url"])
                self.assertFalse({"callback", "url", "where", "apikey", "token"} & parse_qs(url.query).keys())
                plans.append(plan)
        self.assertGreaterEqual(len(plans), 797)
        self.assertGreaterEqual(sum(bool(p["fields"]) for p in plans), 767)

    def test_restricted_services_stay_with_provider(self):
        self.assertIn("fr-698ee52765346090", registry_exceptions)
        self.assertIn("fr-8d572c71d14272b2", registry_exceptions)
        for key, reason in registry_exceptions.items():
            with self.subTest(key=key):
                self.assertTrue(reason.strip())
                self.assertIsNone(registry_route(self.services[key], self.block))

    def test_data_fair_uses_only_public_line_reads(self):
        service = next(r for r in self.services.values()
                       if r.get("url") == "https://data.ademe.fr/data-fair/api/v1/datasets/base-carboner")
        plan = prepare_plan(registry_route(service, self.block))
        self.assertEqual(render(plan, {}), service["url"] + "/lines?size=3&page=1")
        self.assertEqual(render(plan, {"size": "1", "q": "eau potable"}),
                         service["url"] + "/lines?size=1&page=1&q=eau%20potable")
        for bad in ({"size": "51"}, {"page": "0"}, {"q": "a&size=300"}, {"callback": "script"}):
            with self.assertRaises(Invalid):
                render(plan, bad)
        op = next(op for op in self.block(service["spec_ids"][0])["ops"]
                  if op["path"] == "/lines" and op["method"] == "GET")
        for patch in (dict(method="POST"), dict(security=[{"ApiKey": []}]),
                      dict(parameters=[dict(name="token", required=True)] + op["parameters"]),
                      dict(url_template="https://example.org/lines"), dict(deprecated=True)):
            self.assertIsNone(registry_route(service, lambda ref: {"ops": [dict(op, **patch)]}))

    def test_explore_known_dataset_and_catalog(self):
        r = self.services["fr-139547171701b485"]
        plan = prepare_plan(registry_route(r, self.block))
        self.assertIn("/v2.1/catalog/datasets/fr-en-calendrier-scolaire/records?limit=2&offset=5",
                      render(plan, {"limit": "2", "offset": "5"}))
        portal = self.services["fr-a65d2dfefa277e4f"]
        self.assertTrue(registry_route(portal, self.block)["url"].endswith(
            "/catalog/datasets?limit=3&offset=0"))
        for patch in (dict(access="restricted"), dict(family="directory"), dict(source_key="gb"),
                      dict(url="https://example.org/api/explore/v2.1"),
                      dict(url="https://data.education.gouv.fr@other.test/api/explore/v2.1"),
                      dict(url=portal["url"] + "?token=secret")):
            self.assertIsNone(registry_route(dict(portal, **patch), self.block))

    def test_variants_do_not_inherit_sibling_access(self):
        self.assertIsNone(registry_route(self.services["fr-8d572c71d14272b2"], self.block))
        self.assertIsNone(registry_route(self.services["fr-c01940e7746bb7c1"], self.block))
        postal = prepare_plan(registry_route(self.services["fr-a4258af9d3c6e4a7"], self.block))
        self.assertTrue(render(postal, {"codePostal": "69001"}).endswith("/communes/69001"))
        with self.assertRaises(Invalid):
            render(postal, {"codePostal": "../other"})


if __name__ == "__main__":
    unittest.main()
