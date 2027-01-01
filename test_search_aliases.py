"""Offline checks of the legacy search URLs and production rewrite contract."""
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from api.catalog import app
from audit_crawl_delivery import check_deployment, request, rewrite


class SearchAliases(unittest.TestCase):
    def test_deployed_rewrites_and_permanent_sources_alias(self):
        check_deployment()
        for path in ("/", "/search", "/search/explore", "/search/all/extra"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                rewrite(path)

    def test_direct_and_rewritten_searches_match_the_homepage_fragment(self):
        for url, location in (
            ("/search/all?q=rainfall", "/#q=rainfall"),
            ("/search/apis?q=rainfall", "/#q=rainfall&tab=apis"),
            ("/search/datasets?q=sea%20level", "/#q=sea+level&tab=datasets"),
            ("/search/all", "/#tab=all"),
            ("/search/apis?q=+", "/#tab=apis"),
            ("/search/datasets?q=", "/#tab=datasets"),
        ):
            for target in (url, rewrite(url)):
                with self.subTest(target=target):
                    response = request(app, target)
                    status, headers, body = response
                    self.assertEqual((status, body), (302, b""))
                    self.assertEqual(headers["location"], location)
                    self.assertEqual(headers["cache-control"], "no-store")
                    self.assertEqual(headers["referrer-policy"], "no-referrer")
                    self.assertEqual(headers["x-robots-tag"], "noindex, follow")
                    self.assertEqual(headers["content-length"], "0")
                    self.assertNotIn("cdn-cache-control", headers)
                    self.assertNotIn("vercel-cdn-cache-control", headers)
                    self.assertEqual(request(app, target, method="HEAD"), response)
                    self.assertEqual(request(app, target, cookie="session=demo"), response)

    def test_public_path_with_platform_rewrite_marker(self):
        for tab in ("all", "apis", "datasets"):
            path = "/search/" + tab
            marker = "_route=legacy-" + tab
            for q in ("", "q=rainfall", "q=sea%20level"):
                control = request(app, path + ("?" + q if q else ""))
                self.assertEqual(control[0], 302)
                for fields in ((marker, q), (q, marker)):
                    target = path + "?" + "&".join(filter(None, fields))
                    self.assertEqual(request(app, target), control)
                    self.assertEqual(request(app, target, method="HEAD"), control)
            for extra in ("_route=legacy-other", marker + "&" + marker,
                          marker + "&q=one&q=two", marker + "&token=private",
                          "_route=legacy-" + ("all" if tab != "all" else "apis")):
                code, headers, _ = request(app, path + "?" + extra)
                self.assertEqual(code, 400)
                self.assertNotIn("location", headers)

    def test_search_term_cannot_control_the_redirect_or_add_parameters(self):
        for term in ("//other.example", "मौसम & ملح", "A+B #x?&tab=explore", "💧" * 200):
            url = rewrite("/search/apis?" + urlencode({"q": term}))
            status, headers, _ = request(app, url)
            self.assertEqual(status, 302)
            target = urlsplit(headers["location"])
            self.assertEqual((target.scheme, target.netloc, target.path, target.query),
                             ("", "", "/", ""))
            self.assertEqual(parse_qs(target.fragment), {"q": [term], "tab": ["apis"]})

    def test_reject_ambiguous_invalid_or_unsupported_parameters(self):
        for query in ("q=a&q=b", "%71=a&q=b", "q=a&tab=apis", "q=a&_route=mcp",
                      "q=a&_kind=api", "q=a&next=https%3A%2F%2Fother.example",
                      "q=a&token=secret", "q=a&", "q=%", "q=%ZZ", "q=%FF", "q=%00",
                      "q=%0D%0ASet-Cookie%3A+test", "q", "q=" + "a" * 201, "q=" + "+" * 4097):
            url = "/search/all?" + query
            for target in (url, rewrite(url)):
                with self.subTest(query=query[:60], rewritten=target != url):
                    status, headers, _ = request(app, target)
                    self.assertEqual(status, 400)
                    self.assertNotIn("location", headers)
                    self.assertEqual(headers["cache-control"], "no-store")

    def test_non_read_methods_are_never_redirected(self):
        for method in ("POST", "PUT", "DELETE", "OPTIONS"):
            for target in ("/search/apis", rewrite("/search/apis")):
                with self.subTest(method=method, target=target):
                    status, headers, body = request(app, target, method=method)
                    self.assertEqual((status, body), (405, b""))
                    self.assertEqual(headers["allow"], "GET, HEAD")
                    self.assertEqual(headers["cache-control"], "no-store")
                    self.assertNotIn("location", headers)

    def test_bot_telemetry_reports_the_alias_without_query_terms(self):
        with patch("api.catalog.record_visit") as record:
            response = request(app, rewrite("/search/datasets?q=rainfall"), agent="Googlebot")
            self.assertEqual(response, request(app, "/search/datasets?q=rainfall"))
            record.assert_called_once()
            self.assertEqual(record.call_args.args[:3], ("Googlebot", "/search/datasets", 302))
