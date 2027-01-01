"""Check the delivered HTML independently of JavaScript or the providers."""
from html import escape, unescape
import json
from pathlib import Path
import re
import unittest

from catalog_records import public_html
from ci_analytics import instrument
from discovery_pages import SITE, guide
from index_delivery import Decision
from record_edition import render_record
from serve import pilot_html
from test_discovery_output import Document


class RecordEdition(unittest.TestCase):
    def render(self, kind="dataset", *, preview=False, **changes):
        row = dict(kind=kind, id="Case:1", provider='Lab & "Partners"', topic="Water",
                   title='Analysis <script> & "coverage"', access="Check access",
                   source="https://data.gov.in/catalog/tables?a=1&b=3",
                   canonicalUrl=SITE + f"/record/{kind}/Case:1",
                   metadataUrl=SITE + f"/api/v2/records/{kind}/Case:1",
                   interactiveUrl=SITE + "/#view=" + ("s" if kind == "api" else "d") + "&id=4")
        row.update(changes)
        decision = Decision("noindex", row["canonicalUrl"], True) if preview else None
        original, redirect = public_html(row, decision=decision)
        self.assertIsNone(redirect)
        body = instrument(original, row["kind"], row["id"], row["title"])
        before = row.copy()
        result = render_record(body, row)
        self.assertEqual(before, row)
        self.assertEqual(result, render_record(result, row))
        doc = Document(result.decode())
        self.assertEqual([row["canonicalUrl"]], doc.canonicals)
        self.assertEqual({row["metadataUrl"]}, doc.alternates)
        self.assertIn(row["metadataUrl"].removeprefix(SITE), doc.anchors)
        self.assertEqual(result.count(b'<script defer src="/ci-analytics.js"'), 1)
        self.assertIn("/record-edition.css", doc.assets)
        self.assertIn("/ai_setup.js", doc.assets)
        self.assertIn(escape(row["title"]), result.decode())
        cite = rb'<script id="ci-references" type="application/json">(.+?)</script>'
        self.assertEqual(re.search(cite, body)[1], re.search(cite, result)[1])
        return result.decode(), doc

    def test_record_and_mcp_links_preserve_kind_and_id(self):
        for kind, prefix in (("api", "api_"), ("dataset", "ds_")):
            with self.subTest(kind=kind):
                html, doc = self.render(kind)
                call = json.loads(unescape(re.search(r'data-copy-mcp="([^"]+)"', html)[1]))
                self.assertEqual(call["method"], "tools/call")
                self.assertEqual(call["params"], {
                    "name": "get_record_details", "arguments": {"id": prefix + "Case:1"}})
                self.assertIn('data-ai-provider="Lab &amp; &quot;Partners&quot;"', html)
                self.assertIn('data-ai-id="Case:1"', html)
                self.assertNotIn('Analysis <script>', html)
                self.assertIn('https://data.gov.in/catalog/tables?a=1&b=3', doc.anchors)
                self.assertIn("record-source-heading", doc.ids)

    def test_preview_does_not_restore_filtered_source(self):
        html, doc = self.render(source="https://data.gov.in/resource?api_key=forbidden", preview=True)
        self.assertIn("noindex", doc.robots)
        self.assertNotIn("forbidden", html)
        self.assertIn("Provider link unavailable.", html)
        self.assertIn("Flag for enrichment", html)
        self.assertNotIn("Open provider page", html)
        self.assertNotIn('"@type":"Dataset"', html)

    def test_published_source_and_server_preview_notice_survive(self):
        html, doc = self.render(preview=True)
        self.assertIn('class="metadata-notice"', html)
        self.assertIn("Open provider page", html)
        self.assertIn("noindex", doc.robots)

    def test_reviewed_guide_keeps_examples_and_task_deep_link(self):
        item = json.loads(Path(__file__).with_name("pilot-catalog.v1.json").read_bytes())["items"]["community-0"]
        record = dict(kind="api", id=item["stableId"], provider=item["provider"],
                      topic="Weather", country="Global", title=item["title"], source=item["source"])
        page = guide(pilot_html(item).decode(), item, record=record)
        html = render_record(instrument(page.encode(), "api", record["id"], item["title"]), record, item).decode()
        doc = Document(html)
        self.assertIn("Inspect forecast request", html)
        self.assertIn(item["interactiveUrl"] + "&task=temperature&from=%2Fitems%2Fcommunity-0", doc.anchors)
        self.assertIn(item["interactiveUrl"] + "&from=%2Fitems%2Fcommunity-0", doc.anchors)
        self.assertEqual(html.count("<figure"), page.count("<figure"))
        self.assertEqual(html.count('<dl class="catalog-facts">'), 1)
        self.assertIn(item["source"], doc.anchors)
