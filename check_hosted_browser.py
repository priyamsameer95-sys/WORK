"""Run against a staged release using the runner's Chrome. Intercept every URL."""
from collections import Counter
import json
import os
from urllib.parse import urlsplit
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from catalog_http import dispatch, local_catalog
from test_hosted_delivery import SITE, headers


class HostedBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(channel="chrome", args=["--disable-background-networking"])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context(service_workers="block")
        self.addCleanup(self.context.close)
        self.files, self.errors = Counter(), []
        self.fault = self.block = None
        self.tag_down = False
        self.host = "catalog.test"
        self.catalog = local_catalog(SITE)
        self.context.route("**/*", self.serve)
        self.context.add_init_script("""
            window.observed = [];
            document.addEventListener('securitypolicyviolation', event => {
              observed.push([event.disposition, event.effectiveDirective, event.blockedURI]);
            });
        """)
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.set_default_timeout(30000)

    def serve(self, route):
        url = urlsplit(route.request.url)
        # Serve both tags from memory. Never forward a request to either provider.
        if self.host == "commonindices.com" and url.netloc == "www.googletagmanager.com" and url.path == "/gtm.js":
            return route.fulfill(content_type="application/javascript", body="/* Google fixture */")
        if url.netloc != self.host:
            self.errors.append("unexpected remote request")
            return route.abort()
        path = url.path
        self.files[path] += 1
        if path == "/_vercel/insights/script.js":
            return route.fulfill(content_type="application/javascript", body="""
              (() => {
                if (!document.currentScript.dataset.disableAutoTrack) throw Error('automatic tracking on');
                window.measured = [];
                let redact, path;
                window.va = (type, value) => {
                  if (type === 'beforeSend') { redact = value; return; }
                  if (type === 'pageview') path = value.path;
                  const url = new URL(location.href);
                  url.pathname = path;
                  measured.push(redact({type, url:url.href, payload:type === 'event' ? value : undefined}));
                };
                window.vaq.forEach(args => window.va(...args));
              })();
            """)
        if path == "/_vercel/speed-insights/script.js":
            return route.fulfill(content_type="application/javascript", body="""
              const [, redact] = window.siq.find(([command]) => command === 'beforeSend');
              window.speedMetric = redact({type:'vital', url:location.href});
            """)
        if self.tag_down and path == "/ci-analytics.js":
            return route.fulfill(status=503, body="")
        if path.startswith(("/record/", "/api/v2/")):
            status, fields, body = dispatch(self.catalog, path, url.query)
            return route.fulfill(status=status, headers=fields, body=body)
        if path.startswith("/records/lookup/"):
            self.block = self.block or path
            if self.block == path and self.fault:
                if self.fault == "once":
                    self.fault = None
                return route.fulfill(status=503, body="")
        name = "agents/index.html" if path in ("/agents", "/agents/") else path.lstrip("/") or "index.html"
        target = (SITE / name).resolve()
        if not target.is_relative_to(SITE.resolve()) or not target.is_file():
            return route.fulfill(status=404, body="")
        fields = {h["key"]: h["value"] for h in headers(path)}
        return route.fulfill(path=target, headers=fields)

    def open(self, fragment=""):
        self.page.goto(f"https://{self.host}/" + fragment, wait_until="domcontentloaded")

    def results(self):
        for kind in ("api", "dataset"):
            self.page.wait_for_selector(
                f'#results[aria-busy="false"] #mixedResults [data-ci-kind="{kind}"] .rc-next')
        self.assertFalse(self.page.locator('[data-act="retryDatasets"]').count())
        return self.page.evaluate("""() => [
          document.getElementById('counts').textContent,
          Array.from(matches.s.ids.slice(0,50)), Array.from(matches.d.ids.slice(0,50))
        ]""")

    def assert_small(self):
        for url in self.page.evaluate("[packed.files.datasets, packed.files.extendedDatasets]"):
            self.assertTrue(url)
            self.assertNotIn(url, self.files)
        self.assertNotIn("/datasets.js", self.files)
        self.assertNotIn("/api/v2/search", self.files)
        if self.page.evaluate("scope.literal || !scope.top"):
            self.assertNotIn("/api/v2/instant", self.files)
        else:
            self.assertIn("/api/v2/instant", self.files)
        self.assertEqual(self.errors, [])
        self.assertEqual(self.page.evaluate("window.observed"), [])
        self.assertEqual(self.page.locator('#results [data-act^="retryRow:"]').count(), 0)

    def test_feedback_requires_a_choice_on_the_result_card(self):
        # Intercept both endpoints. Never send a test vote to a live service.
        seen, submissions = [], []
        record = self.catalog.record("api", "community-0")
        item = {k: record[k] for k in ("kind", "id", "position", "title", "provider")}
        item.update(url=record["canonicalUrl"], feedback_token="fixture-only")

        def instant(route):
            seen.append(urlsplit(route.request.url).query)
            route.fulfill(json={"ranking": "atlas", "total": 1, "items": [item], "notes": []})

        def feedback(route):
            submissions.append(route.request.post_data_json)
            route.fulfill(json={"accepted": True})

        self.page.route("**/api/v2/instant?*", instant)
        self.page.route("**/api/v2/feedback", feedback)
        self.open("#q=weather&rank=top")
        choice = self.page.locator("#mixedResults [data-vote=helpful]")
        choice.wait_for()
        self.assertEqual(seen, ["q=weather"])
        self.assertNotIn("fixture-only", self.page.locator("#mixedResults").inner_html())
        choice.evaluate("button => button.click()")
        self.assertFalse(submissions)
        choice.click()
        self.page.get_by_text("Thanks for your feedback.", exact=True).wait_for()
        self.assertEqual(submissions, [{"token": "fixture-only", "outcome": "helpful"}])
        self.assertFalse(self.errors)

    def test_recovery_and_ranking(self):
        # Literal mode exercises the worker instead of the precomputed snapshot.
        fragment = "#q=weather&literal=1"
        self.open(fragment)
        expected = self.results()
        self.assert_small()
        for mode in ("once", "persistent"):
            with self.subTest(mode=mode):
                self.files.clear()
                self.block, self.fault = None, mode
                self.page.reload(wait_until="domcontentloaded")
                if mode == "persistent":
                    retry = self.page.locator('[data-act="retryDatasets"]')
                    retry.wait_for()
                    self.page.wait_for_selector('#results [data-ci-kind="api"] .rc-next')
                    self.assertEqual(self.files[self.block], 2)
                    self.assert_small()
                    self.fault = None
                    retry.click()
                self.assertEqual(self.results(), expected)
                self.assertTrue(self.block)
                for path, count in self.files.items():
                    if path.startswith("/records/lookup/"):
                        self.assertEqual(count, (2 if mode == "once" else 3) if path == self.block else 1, path)
                self.assert_small()

    def test_idle_then_ranked_and_report_only(self):
        self.open()
        self.page.wait_for_load_state("load")
        self.assertFalse(any(p.startswith("/records/lookup/") or p.startswith("/records/start/") for p in self.files))
        self.page.locator("#q").fill("weather")
        self.assertNotIn("/api/v2/instant", self.files)
        self.page.locator("#searchForm").evaluate("form => form.requestSubmit()")
        self.results()
        self.assert_small()
        self.assertEqual(self.page.locator('link[rel="canonical"]').get_attribute("href"), "https://commonindices.com/")
        self.assertEqual(self.files["/ci-analytics.js"], 1)
        # This harmless marker must generate a local report and still run.
        self.page.evaluate("""() => {
          observed.length = 0;
          const script = document.createElement('script');
          script.textContent = 'window.reportOnlyMarker = true';
          document.head.append(script);
        }""")
        self.page.wait_for_function("observed.some(([mode,rule,uri]) => mode==='report' && rule.startsWith('script-src') && uri==='inline')")
        self.assertTrue(self.page.evaluate("window.reportOnlyMarker"))

    def test_agent_example_loads_the_public_catalog_under_report_only(self):
        self.page.goto("https://catalog.test/agents", wait_until="domcontentloaded")
        self.assertEqual(self.page.locator('[data-ai-page] .ci-ai-endpoint').inner_text(),
                         "https://commonindices.com/api/mcp")
        self.page.get_by_role("button", name="Run example").click()
        self.page.wait_for_function("document.querySelectorAll('#results article').length === 2")
        self.assertEqual(self.page.locator("#results article code").all_text_contents(), ["water-001", "water-004"])
        self.assertEqual(self.files["/agents/catalog.js"], 1)
        self.assertEqual(self.page.evaluate("window.observed"), [])
        self.assertEqual(self.errors, [])

    def test_preview_record_enforces_policy_and_keeps_citations_available(self):
        self.host = "commonindices.com"
        dataset_id = "6609437bb958c37011684ca8"
        with patch.dict(os.environ, {"VERCEL_ENV": "preview"}):
            response = self.page.goto(f"https://{self.host}/record/dataset/{dataset_id}#cite")
        self.assertIn("content-security-policy", response.headers)
        self.page.get_by_role("dialog").get_by_role("button", name="Copy citation").wait_for()
        self.page.wait_for_function("window.speedMetric?.url")
        self.assertEqual(self.page.evaluate("window.observed"), [])
        self.page.evaluate("""() => {
          const script = document.createElement('script');
          script.textContent = 'window.enforcedPolicyMarker = true';
          document.head.append(script);
        }""")
        self.page.wait_for_function(
            "observed.some(([mode, rule, uri]) => mode === 'enforce' && rule.startsWith('script-src') && uri === 'inline')"
        )
        self.assertIsNone(self.page.evaluate("window.enforcedPolicyMarker"))
        self.assertEqual(self.errors, [])

    def test_native_close_never_submits_a_guide(self):
        self.open()
        self.page.evaluate("""() => {
          window.exportsAttempted = 0;
          document.getElementById('exportGuide').addEventListener('submit', event => {
            event.preventDefault();
            window.exportsAttempted++;
          });
        }""")
        for dialog in ("info", "terms"):
            self.page.evaluate("name => document.getElementById(name).showModal()", dialog)
            self.page.locator(f'#{dialog} button[aria-label="Close"]').click()
            self.assertFalse(self.page.locator(f"#{dialog}").evaluate("dialog => dialog.open"))
        self.assertEqual(self.page.evaluate("window.exportsAttempted"), 0)
        self.assertFalse(self.page.locator("#exportGuide").evaluate("form => form.checkValidity()"))
        self.assertEqual(self.page.evaluate("window.observed"), [])
        self.assertEqual(self.errors, [])

    def test_manual_analytics_search_detail_and_back(self):
        self.host = "commonindices.com"
        self.open("#q=weather")
        before = self.results()
        self.page.wait_for_function("window.measured?.length > 0")
        self.page.locator('#results [data-ci-kind="api"] .rc-next').first.click()
        self.page.wait_for_selector('#detail:not([hidden]) h1')
        self.page.wait_for_function("measured.some(e => e.url.includes('/record/api/'))")
        self.page.go_back()
        self.assertEqual(self.results(), before)
        events = self.page.evaluate("window.measured")
        views = [event["url"] for event in events if event["type"] == "pageview"]
        self.assertEqual(len(views), 3, views)
        self.assertEqual(views[0], "https://commonindices.com/search/all")
        self.assertTrue(views[1].startswith("https://commonindices.com/record/api/"))
        self.assertEqual(views[2], views[0])
        self.assertFalse(any("#" in event["url"] or "?" in event["url"] for event in events))
        self.assertEqual(self.files["/_vercel/insights/script.js"], 1)
        self.assertEqual(self.files["/_vercel/speed-insights/script.js"], 1)
        self.assertEqual(self.page.evaluate("speedMetric.url"), "https://commonindices.com/")
        self.assert_small()

    def test_citation_actions_on_canonical_and_tabbed_records(self):
        self.host = "commonindices.com"
        row = next(r for r in json.loads((SITE / "intake/summary.json").read_text()) if r["kind"] == "api")
        self.context.add_init_script("""
            Object.defineProperty(navigator.clipboard, 'writeText', {value: async () => {
              if (window.rejectClipboard) throw Error('Clipboard unavailable');
            }});
            document.addEventListener('click', event => {
              if (event.target.closest('a[data-ci-action="open_original_source"]')) event.preventDefault();
            });
        """)
        dataset_id = "6609437bb958c37011684ca8"
        cases = [
            (f'/record/dataset/{dataset_id}#cite', dataset_id, 'dialog .ci-copy', '.ci-status',
             'Citation copied.', 'Citation selected'),
            (f'/#view=s&id={row["index"]}', row['id'], '#detail [data-copy="citation"]',
             '#detail [data-copy="citation"]', 'Copied', 'Copy unavailable'),
        ]
        for path, resource_id, selector, status, success, failure in cases:
            with self.subTest(path=path):
                self.page.goto(f'https://{self.host}{path}', wait_until="domcontentloaded")
                if path.startswith('/#'):
                    self.page.locator('#ciTab-sources').click()
                self.page.locator(selector).click()
                self.page.wait_for_function("([s, message]) => document.querySelector(s)?.textContent.includes(message)",
                                            arg=[status, success])
                self.page.evaluate("window.rejectClipboard = true")
                self.page.locator(selector).click()
                self.page.wait_for_function("([s, message]) => document.querySelector(s)?.textContent.includes(message)",
                                            arg=[status, failure])
                if path.startswith('/record/'):
                    self.page.locator('dialog .ci-close').click()
                    source = self.page.locator('.actions a[data-ci-action="open_original_source"]')
                else:
                    source = self.page.locator('#ci-sources a[data-ci-action="open_original_source"]').first
                source.click()
                actions = self.page.evaluate("""
                    dataLayer.filter(entry => entry[0] === 'event' &&
                      ['copy_citation', 'open_original_source', 'copy_example'].includes(entry[1]))
                    .map(entry => [entry[1], entry[2].resource_id])
                """)
                self.assertEqual(actions, [["copy_citation", resource_id], ["open_original_source", resource_id]])
        self.assertEqual(self.errors, [])

    def test_search_and_detail_still_work_without_analytics(self):
        self.tag_down = True
        self.open("#q=weather")
        before = self.results()
        self.page.locator('#results [data-ci-kind="api"] .rc-next').first.click()
        self.page.wait_for_selector('#detail:not([hidden]) h1')
        self.page.wait_for_selector(
            '#detail .source-actions a[href^="/record/api/"], '
            '#detail.ciIntake a[data-ci-action="download_metadata"][href^="/intake/"][href$=".json"]',
            state="attached")
        self.page.go_back()
        self.assertEqual(self.results(), before)
        self.assertEqual(self.files["/ci-analytics.js"], 1)
        self.assert_small()

    def test_provider_text_copy_table_and_json(self):
        self.open("#q=weather")
        self.results()
        self.assertIsNone(self.block)
        example = '{"items":[{"name":"<em>Rain & जल</em>","id":9007199254740993}]}'
        output = self.page.evaluate("""raw => {
          const manual = document.createElement('div');
          providerText(manual, raw, 'Copy response', raw);
          const controls = document.createElement('div');
          controls.innerHTML = '<button id="goLive"></button><div id="responsePanel"></div>';
          document.body.append(controls);
          view = {r:{},i:0,provider:'fixture',options:[{format:'json'}],
                  response:{data:projectJSON(raw),rawJSON:raw,http:200}};
          paintResponse();
          const panel = document.getElementById('responsePanel');
          const before = panel.querySelector('pre').copySource;
          panel.querySelectorAll('.formats button')[1].click();
          const cell = panel.querySelector('tbody').textContent;
          const download = !panel.querySelector('#downloadTable').disabled;
          const markup = manual.querySelector('em') || panel.querySelector('em');
          panel.querySelectorAll('.formats button')[0].click();
          return [manual.querySelector('pre').textContent,before,cell,download,!!markup,
                  panel.querySelector('pre').copySource,panel.querySelector('pre').textContent];
        }""", example)
        self.assertEqual(output[:2], [example, example])
        self.assertIn("<em>Rain & जल</em>", output[2])
        self.assertEqual(output[3:6], [True, False, example])
        self.assertIn("9007199254740993", output[6])
        self.assert_small()


if __name__ == "__main__":
    unittest.main(verbosity=2)
