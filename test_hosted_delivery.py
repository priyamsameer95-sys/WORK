"""Check the exact public assets and policy without calling a deployed endpoint."""
import base64
import hashlib
import json
from pathlib import Path
import re
import unittest

from catalog_http import PUBLIC_SCRIPT_POLICY, send_html, send_json
from hosted_delivery import native_dialog_buttons, preview_client, search_client, search_worker
from hosted_search import hosted_client, worker_source

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "dist"
POLICY = "Content-Security-Policy-Report-Only"


def headers(path):
    return [header for rule in json.loads((ROOT / "vercel.json").read_bytes())["headers"]
            if re.fullmatch(rule["source"], path) for header in rule["headers"]]


class PublicDeliveryTests(unittest.TestCase):
    def test_policy_only_observes_public_documents(self):
        for path in ["/", "/index.html", "/agents", "/agents/index.html", "/browse",
                     "/browse/api/1", "/browse/dataset/1", "/directory", "/directory/guides",
                     "/items", "/items/example", "/guide/index.html", "/discovery/index.html"]:
            with self.subTest(path=path):
                values = [h["value"] for h in headers(path) if h["key"] == POLICY]
                self.assertEqual(len(values), 1)
                self.assertEqual(re.sub(r" 'sha256-[A-Za-z0-9+/=]+'", "", values[0]), PUBLIC_SCRIPT_POLICY)
                self.assertFalse(any(h["key"] in ("Content-Security-Policy", "Reporting-Endpoints",
                                                  "X-Robots-Tag") for h in headers(path)))
        for path in ["/api/v2/search", "/contribute", "/admin", "/auth", "/requests",
                     "/agents/openapi.json", "/llms.txt", "/robots.txt", "/records/a.bin", "/sitemap.xml"]:
            self.assertFalse(any(h["key"] == POLICY for h in headers(path)), path)
        for status in (200, 404):
            fields = send_html(status, b"sample")[1]
            self.assertEqual(fields[POLICY], PUBLIC_SCRIPT_POLICY)
            self.assertNotIn("Content-Security-Policy", fields)
            self.assertNotIn(POLICY, send_json(status, {})[1])
        self.assertIn("https://www.googletagmanager.com", PUBLIC_SCRIPT_POLICY)
        self.assertIn("worker-src 'self' blob:", PUBLIC_SCRIPT_POLICY)
        self.assertIn("'wasm-unsafe-eval'", PUBLIC_SCRIPT_POLICY)
        self.assertNotIn("'unsafe-inline'", PUBLIC_SCRIPT_POLICY)
        self.assertNotIn("report-uri", PUBLIC_SCRIPT_POLICY)

    def test_native_close_controls(self):
        shell = (ROOT / "index.html").read_text().split('<script id="packed"', 1)[0]
        page = native_dialog_buttons(shell)
        self.assertNotRegex(page, r"(?i)\son[a-z]+\s*=")
        for name in ("terms", "info"):
            fragment = page.split(f'<dialog id="{name}"', 1)[1].split("</dialog>", 1)[0]
            self.assertIn(f'<form method="dialog" id="close-{name}" hidden></form>', fragment)
            self.assertIn(f'<button type="submit" form="close-{name}"', fragment)
        self.assertIn('<form id="exportGuide">', page)
        self.assertIn('<input id="agree" type="checkbox" required>', page)

    def test_only_new_hosted_assets_change(self):
        source = (ROOT / "index.html").read_text().split('<script src="/preview.js"></script><script>')[1]
        previous = hosted_client(source, ["a"*64]).decode()
        current = search_client(previous)
        self.assertIn("coreLookup(pair),searchMetadata(pair)", previous)
        self.assertNotIn("coreLookup(pair),searchMetadata(pair)", current)
        self.assertIn("await publishedDataset(", current)
        self.assertIn("await hostedDatasets.lookup(", current)
        self.assertIn("Retry datasets", current)
        self.assertIn("retry ? 'reload'", search_worker(worker_source(source, "{}").decode()))
        preview = preview_client((ROOT / "preview.js").read_text())
        self.assertIn("pre.textContent = text(value)", preview)
        self.assertNotIn("code(printable,", preview)
        self.assertNotIn("code(body,'Copy response')", preview)

    @unittest.skipUnless((SITE / "index.html").exists(), "Run publish.py first")
    def test_staged_assets_and_preloads(self):
        home = (SITE / "index.html").read_text()
        scripts = json.loads(re.search(r"const assets = (\{.+\});", home)[1])["scripts"]
        self.assertEqual(len(scripts), 2)
        for kind in ("search", "worker", "preview"):
            url = re.search(rf'data-{kind}="/([^"]+)"', home)[1]
            data = (SITE / url).read_bytes()
            self.assertIn(hashlib.sha256(data).hexdigest()[:20], url)
            if kind != "worker":
                self.assertEqual(scripts.count("/" + url), 1)
        self.assertEqual(home.count('src="/ci-analytics.js"'), 1)
        self.assertEqual(home.count('rel="canonical" href="https://commonindices.com/"'), 1)
        hashes = []
        for attrs, body in re.findall(r"<script\b([^>]*)>(.*?)</script>", home, re.S | re.I):
            if "src=" in attrs or "application/" in attrs or not body.strip():
                continue
            digest = hashlib.sha256(body.encode()).digest()
            hashes.append("'sha256-" + base64.b64encode(digest).decode() + "'")
        print("Hosted bootstrap hashes:", " ".join(hashes))
        self.assertGreaterEqual(len(hashes), 2)
        for path in ("/", "/index.html"):
            policy = next(h["value"] for h in headers(path) if h["key"] == POLICY)
            self.assertCountEqual(re.findall(r"'sha256-[A-Za-z0-9+/=]+'", policy), hashes)
