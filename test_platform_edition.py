"""Layout tests using the public templates, independent of the published data."""
import json
import re
import unittest

from ci_analytics import instrument
from discovery_pages import directory_page, SITE
from platform_edition import HEADER, render_browse, render_platform


def schema(document):
    text = re.search(rb'<script type="application/ld\+json">(.*?)</script>', document, re.S)
    return json.loads(text[1])["@graph"]


class PlatformEditionTests(unittest.TestCase):
    def test_entry_and_pagination_share_the_same_layout(self):
        for page in (1, 2, 523):
            path = f"/browse/dataset/{page}"
            next_page = f'<a href="/browse/dataset/{page + 1}">Next page</a>'
            original = directory_page(path, f"Page {page}", "Browse", next_page,
                                      parent=("Full catalog", "/browse"), collection=True)
            document = render_browse(instrument(original))
            self.assertEqual(document, instrument(render_browse(original)))
            self.assertEqual(document, render_platform("catalog-entry/dataset.html", instrument(original)))
            self.assertEqual(document, render_browse(document))
            self.assertIn(next_page.encode(), document)
            self.assertIn(f'rel="canonical" href="{SITE}{path}"'.encode(), document)
            self.assertIn(b'<nav aria-label="Breadcrumb"><a href="/">Search</a>', document)
            self.assertIn(b'<a href="/browse">Full catalog</a>', document)
            self.assertNotIn(b'<a href="/directory">', document)
            self.assertEqual(document.count(HEADER.encode()), 1)
            self.assertEqual(document.count(b'src="/ci-analytics.js"'), 1)
            self.assertEqual(document.count(b'src="/ai_setup.js"'), 1)
            trail = next(node["itemListElement"] for node in schema(document)
                         if node["@type"] == "BreadcrumbList")
            self.assertEqual([(item["position"], item["name"]) for item in trail],
                             [(1, "Search"), (2, "Full catalog"), (3, f"Page {page}")])

    def test_keep_provider_text_policy_and_interactive_links(self):
        path = "/directory/apis/Case-Sensitive"
        title = 'Water & "</script><script>unsafe()</script>"'
        link = '<a href="/#view=s&amp;id=2&amp;from=%2Fdirectory%2Fapis%2FCase-Sensitive">Test</a>'
        original = directory_page(path, title, "Example", link, parent=("APIs", "/directory/apis"),
                                  entity={"@type": "WebAPI", "name": title}, robots="noindex, follow")
        document = render_platform("discovery/apis/Case-Sensitive.html",
                                   instrument(original, "api", "Case-Sensitive", title))
        self.assertNotIn(b"<script>unsafe()", document)
        self.assertIn(b'<meta name="robots" content="noindex, follow">', document)
        self.assertIn(b'data-kind="api" data-id="Case-Sensitive"', document)
        self.assertIn(link.encode(), document)
        self.assertEqual([node for node in schema(original) if node["@type"] != "BreadcrumbList"],
                         [node for node in schema(document) if node["@type"] != "BreadcrumbList"])

    def test_non_catalog_files_and_partial_responses_pass_through(self):
        html = directory_page("/test", "Label", "Summary", "Text")
        for name in ("index.html", "about.html", "agents/index.html", "contribute/index.html",
                     "discovery/data.json", "records/ui/index.html", "api/catalog.py"):
            self.assertIs(render_platform(name, html), html)
        for body in (b"", b'{"results":[]}', b"<header></header>", b"<html>Not found</html>"):
            self.assertIs(render_browse(body), body)

    def test_catalog_normalization_is_scoped_to_our_dataset_catalog(self):
        for name, url, expected in (
            ("Common Indices", SITE + "/directory", SITE + "/"),
            ("Common Indices", SITE + "/catalog/index.json", SITE + "/catalog/index.json"),
            ("Public portal", SITE + "/directory", SITE + "/directory"),
        ):
            catalog = {"@type": "DataCatalog", "name": name, "url": url}
            entity = {"@type": "Dataset", "includedInDataCatalog": catalog}
            page = directory_page("/record/dataset/x", "City data", "Survey", "", entity=entity)
            dataset = next(n for n in schema(render_browse(page)) if n["@type"] == "Dataset")
            self.assertEqual(dataset["includedInDataCatalog"], {**catalog, "url": expected})

    def test_comparison_counts_have_one_live_region(self):
        content = ('<div class="cmp-toolbar"><h2>API answers</h2></div>'
                   '<div class="cmp-toolbar"><h2>Field guides <span id="cmp-total">7</span></h2></div>')
        original = directory_page("/directory/guides", "Compare", "Examples", content)
        document = render_platform("discovery/guides.html", original)
        self.assertIn(b'<h2>API answers</h2>', document)
        self.assertIn(b'<h2 aria-live="polite" aria-atomic="true">Field guides <span id="cmp-total">7', document)
        self.assertEqual(document.count(b'aria-live="polite"'), 1)
        self.assertIn(b'<a href="/catalog/citations.json">Citations (JSON)</a>', document)


if __name__ == "__main__":
    unittest.main()
