"""Test private overlays against a small copy of each static route class."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from index_static import SITE, NS, stage_static

PREVIOUS = '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">'
PROPOSED = '<meta name="robots" content="index, follow, max-snippet:-1">'
ROUTES = {
    "/": "index.html",
    "/agents": "agents/index.html",
    "/browse": "catalog-entry/index.html",
    "/directory": "discovery/index.html",
    "/directory/sources": "discovery/sources.html",
    "/directory/topics": "discovery/topics.html",
    "/directory/countries": "discovery/countries.html",
    "/directory/guides": "discovery/guides.html",
    "/directory/apis": "discovery/apis.html",
    "/directory/datasets": "discovery/datasets.html",
    "/directory/guides/rain-forecast": "discovery/guides/rain-forecast.html",
    "/directory/countries/india": "discovery/countries/india.html",
    "/directory/topics/finance": "discovery/topics/finance.html",
    "/items": "guide/index.html",
    "/items/sat-ndvi:MOD13Q1": "guide/sat-ndvi:MOD13Q1.html",
    "/directory/apis/api-0002": "discovery/apis/api-0002.html",
    "/directory/datasets/dataset-1": "discovery/datasets/dataset-1.html",
}


def page(path, robots=PREVIOUS, extra=""):
    return (f'<!doctype html>\r\n<html><head>\r\n<title>Guide &amp; test</title>{robots}\n'
            f'<link rel="canonical" href="{SITE}{path}">{extra}\r\n</head>'
            '<body><h1>हिन्दी</h1><script>const template=\'' + PREVIOUS + "';</script></body></html>")


class StaticPreviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.dist = root / "dist"
        self.output = root / "preview"
        for path, relative in ROUTES.items():
            file = self.dist / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(page(path).encode())
        self.inventory = self.dist / "catalog/pages.json"
        self.inventory.parent.mkdir()
        records = [{"kind": "dataset" if "/datasets/" in path else "api", "canonicalUrl": SITE + path}
                   for path in ROUTES if path.startswith(("/items/", "/directory/apis/", "/directory/datasets/"))]
        self.inventory.write_text(json.dumps({"count": len(records), "records": records}))
        hubs = "".join(f"<url><loc>{SITE}{path}</loc></url>" for path in ROUTES
                       if not path.startswith(("/items/", "/directory/apis/", "/directory/datasets/")))
        (self.dist / "sitemap-pages-1.xml").write_text(f'<urlset xmlns="{NS}">{hubs}</urlset>')

    def test_overlay_changes_only_robots_and_writes_explicit_header_map(self):
        files = {file: file.read_bytes() for file in self.dist.rglob("*") if file.is_file()}
        mapping = stage_static(self.dist, self.output, (SITE + path for path in ROUTES))
        self.assertEqual(mapping, ROUTES)
        for path, relative in ROUTES.items():
            actual = (self.output / relative).read_bytes()
            self.assertEqual(actual, page(path, PROPOSED).encode())
        self.assertEqual(json.loads((self.output / "static-headers.json").read_bytes()),
                         {path: {"X-Robots-Tag": "index, follow"} for path in ROUTES})
        self.assertEqual(files, {file: file.read_bytes() for file in self.dist.rglob("*") if file.is_file()})

    def test_every_input_is_explicit_and_public(self):
        for bad in ("", "/", SITE + "/admin", SITE + "/items/sat-ndvi:mod13q1",
                    SITE + "/agents/verify", SITE + "/record/api/a", SITE + "/records/a",
                    SITE + "/directory/topics/../finance", SITE + "/directory/guides/unlisted",
                    SITE + "/directory/apis/missing", SITE + "/search", SITE + "/#q=rain",
                    SITE + "/?ref=a", SITE + ".example.com/", SITE + "/browse/dataset/2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                stage_static(self.dist, self.output, [SITE + "/", bad])
            self.assertFalse(self.output.exists())

    def test_missing_or_conflicting_signals_block_the_entire_overlay(self):
        agent = self.dist / ROUTES["/agents"]
        for doc in (page("/agents", ""), page("/agents", PREVIOUS + PREVIOUS),
                    page("/agents", '<meta name="robots" content="noindex,follow">'),
                    page("/agents", '<meta name="robots" content="index,follow,nosnippet">'),
                    page("/agents", extra='<meta name="googlebot" content="noindex">'),
                    page("/agents", extra='<meta http-equiv="refresh" content="0;url=/">'),
                    page("/agents", extra='<link rel="canonical" href="https://commonindices.com/agents">'),
                    page("/agents", extra='<meta http-equiv="X-Robots-Tag" content="noindex">'),
                    page("/agents", extra='<meta name="robots" name="twitter:card">'),
                    page("/directory/sources"), page("/agents").replace("</head>", "")):
            agent.write_text(doc)
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                stage_static(self.dist, self.output, [SITE + "/", SITE + "/agents"])
            self.assertFalse(self.output.exists())

    def test_block_old_directory_path_when_absent_from_release(self):
        sitemap = self.dist / "sitemap-pages-1.xml"
        sitemap.write_text(sitemap.read_text().replace(f"<url><loc>{SITE}/directory</loc></url>", ""))
        with self.assertRaisesRegex(ValueError, "Unlisted"):
            stage_static(self.dist, self.output, [SITE + "/directory"])

    def test_unlisted_page_and_wrong_kind_cannot_be_promoted(self):
        path = "/directory/guides/unlisted"
        (self.dist / "discovery/guides/unlisted.html").write_text(page(path))
        with self.assertRaisesRegex(ValueError, "Unlisted"):
            stage_static(self.dist, self.output, [SITE + path])
        data = json.loads(self.inventory.read_text())
        for record in data["records"]:
            record["kind"] = "dataset"
        self.inventory.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "featured owner"):
            stage_static(self.dist, self.output, [SITE + "/directory/apis/api-0002"])

    def test_duplicate_missing_symlink_and_output_safety(self):
        for urls in ([], [SITE + "/"] * 2):
            with self.assertRaises(ValueError):
                stage_static(self.dist, self.output, urls)
        with self.assertRaises(ValueError):
            stage_static(self.dist, self.dist / "staged", [SITE + "/"])
        agent = self.dist / ROUTES["/agents"]
        agent.unlink()
        with self.assertRaises(ValueError):
            stage_static(self.dist, self.output, [SITE + "/agents"])
        agent.symlink_to(self.dist / "index.html")
        with self.assertRaises(ValueError):
            stage_static(self.dist, self.output, [SITE + "/agents"])
        stage_static(self.dist, self.output, [SITE + "/"])
        with self.assertRaises(ValueError):
            stage_static(self.dist, self.output, [SITE + "/directory"])
