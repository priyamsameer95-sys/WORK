"""Check the exact public assets and policy without calling a deployed endpoint."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unittest
from unittest.mock import patch

from catalog_http import PUBLIC_PAGE_REPORT_POLICY, PUBLIC_PAGE_RULES, PUBLIC_SCRIPT_POLICY, send_html, send_json
from hosted_delivery import native_dialog_buttons, preview_client, search_client, search_worker
from hosted_search import hosted_client, worker_source

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "dist"
POLICY = "Content-Security-Policy-Report-Only"


def headers(path):
    return [header for rule in json.loads((ROOT / "vercel.json").read_bytes())["headers"]
            if re.fullmatch(rule["source"], path) for header in rule["headers"]]


class PublicDeliveryTests(unittest.TestCase):
    def test_static_documents_use_their_report_only_policy(self):
        for path in ["/", "/index.html", "/agents", "/agents/index.html", "/browse",
                     "/browse/api/1", "/browse/dataset/1", "/directory", "/directory/guides",
                     "/items", "/items/example", "/guide/index.html", "/discovery/index.html"]:
            with self.subTest(path=path):
                values = [h["value"] for h in headers(path) if h["key"] == POLICY]
                self.assertEqual(len(values), 1)
                if path in ("/", "/index.html"):
                    self.assertEqual(re.sub(r" 'sha256-[A-Za-z0-9+/=]+'", "", values[0]), PUBLIC_SCRIPT_POLICY)
                else:
                    self.assertEqual(values[0], PUBLIC_PAGE_REPORT_POLICY)
                self.assertFalse(any(h["key"] in ("Content-Security-Policy", "Reporting-Endpoints",
                                                  "X-Robots-Tag") for h in headers(path)))
        for path in ["/api/v2/search", "/contribute", "/admin", "/auth", "/requests",
                     "/agents/openapi.json", "/llms.txt", "/robots.txt", "/records/a.bin", "/sitemap.xml"]:
            self.assertFalse(any(h["key"] == POLICY for h in headers(path)), path)
        self.assertIn("https://www.googletagmanager.com", PUBLIC_SCRIPT_POLICY)
        self.assertIn("worker-src 'self' blob:", PUBLIC_SCRIPT_POLICY)
        self.assertIn("'wasm-unsafe-eval'", PUBLIC_SCRIPT_POLICY)
        self.assertNotIn("connect-src", PUBLIC_SCRIPT_POLICY)
        self.assertNotIn("'unsafe-inline'", PUBLIC_SCRIPT_POLICY)
        self.assertNotIn("report-uri", PUBLIC_SCRIPT_POLICY)

    def test_runtime_policy_enforcement_is_preview_html_only(self):
        enforced = "Content-Security-Policy"
        for environment in ("", "production", "preview"):
            with self.subTest(environment=environment), patch.dict(os.environ, {"VERCEL_ENV": environment}):
                for status in (200, 404):
                    fields = send_html(status, b"sample")[1]
                    if environment == "preview":
                        self.assertEqual(fields[enforced], PUBLIC_PAGE_RULES)
                        self.assertNotIn(POLICY, fields)
                    else:
                        self.assertEqual(fields[POLICY], PUBLIC_PAGE_REPORT_POLICY)
                        self.assertNotIn(enforced, fields)
                    self.assertNotIn("Reporting-Endpoints", fields)
                    machine = send_json(status, {})[1]
                    self.assertNotIn(enforced, machine)
                    self.assertNotIn(POLICY, machine)
        self.assertIn("default-src 'none'", PUBLIC_PAGE_RULES)
        self.assertIn("connect-src 'self' https://www.googletagmanager.com", PUBLIC_PAGE_RULES)
        self.assertIn("frame-ancestors 'none'", PUBLIC_PAGE_RULES)
        self.assertNotIn("wasm-unsafe-eval", PUBLIC_PAGE_RULES)

    def test_agent_example_has_no_inline_script(self):
        page = (ROOT / "agents/index.html").read_text()
        self.assertEqual(re.findall(r"<script\b[^>]*>", page),
                         ['<script defer src="/agents/catalog.js">'])
        self.assertIn('run.addEventListener("click"', (ROOT / "agents/catalog.js").read_text())
        if (SITE / "agents/index.html").exists():
            self.assertEqual((SITE / "agents/catalog.js").read_bytes(),
                             (ROOT / "agents/catalog.js").read_bytes())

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

    def test_empty_search_retries_are_local_and_explicit(self):
        source = (ROOT / "index.html").read_text().split('<script src="/preview.js"></script><script>')[1]
        previous = hosted_client(source, ["a"*64]).decode()
        # Reproduce the guard added for the hosted compact search engine.
        previous = previous.replace("current.tokens.length > 1) {",
                                    "current.tokens.length > 1 && firstSearch.hasEngine()) {")
        self.assertNotIn("retrySearches", search_client(previous, retries=False))
        client = search_client(previous)

        def section(start, end="\n"):
            i = client.index(start)
            return client[i:client.index(end, i)]

        # Run the shipped renderer without a search engine, network or storage.
        js = "\n".join([
            section("const normalize =", "function formatIntent("),
            section("function prepare(raw)", "function lookup("),
            section("const taskNoise="), section("const esc =", "const paths ="),
            section("const action =", "const meta ="),
            section("const facetLabels =", "function accessGroup("),
            section("function hasFilters()"),
            section("function emptyResults(", "function datasetCount("),
            section("function retrySearches()", "// Retain a small stack"),
        ])
        subprocess.run(["node", "-"], text=True, check=True, input=js + r"""
const assert = require('node:assert/strict');
const out = () => '', supportsFilters = () => true;
let active, current;
function retries(text, state = {}) {
  scope = {...freshScope(), ...state};
  active = text;
  current = prepare(active);
  const html = emptyResults(0, 0);
  assert.match(html, /Edit search/);
  return Array.from(html.matchAll(/data-act="retry:([^"]+)">Try “\1”/g), m => m[1]);
}
assert.deepEqual(retries('Pakistan rainfall'), ['Pakistan', 'rainfall']);
assert.deepEqual(retries('Can you find datasets for rainfall in Pakistan?'),
                 ['rainfall Pakistan', 'rainfall', 'Pakistan']);
assert.deepEqual(retries('rainfall in South Africa'), ['rainfall South Africa', 'rainfall', 'South Africa']);
assert.deepEqual(retries('जल भारत'), ['भारत']);
assert.deepEqual(retries('Rainfall rainfall 2023'), ['Rainfall']);
assert.deepEqual(retries('Pakistan monthly rainfall'), ['Pakistan', 'rainfall']);
assert.equal(retries('one two three four five').length, 3);
for (const text of ['rainfall', 'a', 'in', 'UK US', 'an api for me', 'Pakistan rainfall no key',
                    'rainfall except Pakistan', 'not Pakistan rainfall', 'rainfall without signup',
                    'free rainfall APIs', 'CSV rainfall Pakistan', 'open data for rainfall', 'January 2020',
                    'https://example.org/rainfall', '<b>Pakistan</b> rainfall', '"Pakistan rainfall"'])
  assert.deepEqual(retries(text), [], text);
for (const state of [{literal:true}, {guides:true}, {try:true}, {country:'Pakistan'},
                     {type:'JSON'}, {topic:'water'}, {access:'Open access'}, {tab:'datasets'}, {tab:'apis'}])
  assert.deepEqual(retries('Pakistan rainfall', state), [], JSON.stringify(state));
""")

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
