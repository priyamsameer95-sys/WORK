"""Script-free UI regressions. Uses the canonical source before packaging."""
import html
import importlib.util
import json
from pathlib import Path
import re
import unittest

import discovery
import discovery_apis
from discovery_pages import preview_fields, record_links, request_details, specifications

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("guide_source", ROOT / "source/journey/serve.py")
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)


class DirectoryTests(unittest.TestCase):
    def test_safe_query_and_preview(self):
        url = "https://example.org/42?id=1&id=2&q=red%20apple&empty="
        fields = [
            {"key":"x","path":0,"label":"Record number","min":1,"max":50},
            {"key":"q","label":"Search","values":["<test>", "red apple"]},
            {"key":"empty","optional":True},
            {"key":"other","optional":True,"default":"private"},
        ]
        api = dict(kind="api")
        row = {"method":"GET","access":"No API key required","url_or_example":url}
        sample = {"url":url,"fields":fields}
        discovery_apis._operation(row,api,sample)
        rendered = request_details(api)
        self.assertIn(html.escape(url),rendered)
        self.assertIn("Required for this preview",rendered)
        self.assertIn("Record number",rendered)
        self.assertIn("Range 1 to 50",rendered)
        self.assertIn("Example <code>42</code>",rendered)
        self.assertIn("Example <code>red apple</code>",rendered)
        self.assertIn("&lt;test&gt;",rendered)
        self.assertIn("<summary>Optional inputs (2)</summary>",rendered)
        self.assertIn("Empty in the example",rendered)
        self.assertIn("Omitted in the example",rendered)
        self.assertNotIn("private",repr(api))
        self.assertNotIn("Optional inputs",preview_fields([{"name":"required","optional":False}]))
        for change in ({"method":"POST"},{"access":"API key required"},{"url_or_example":url+"&token=private"}):
            target = dict(kind="api")
            discovery_apis._operation({**row,**change},target,sample)
            self.assertNotIn("exampleUrl",target)
            self.assertNotIn("previewControls",target)
            self.assertNotIn("private",request_details(target))

    def test_specification_labels(self):
        for paths, labels in [
            (("auth/apis/spec","cat/apis/spec"),["Authentication specification","Catalog specification"]),
            (("api/sample-v1","api/sample-v2"),["Specification v1","Specification v2"]),
        ]:
            urls = ["https://example.org/"+path for path in paths]
            self.assertEqual(specifications(dict(specifications=urls)),dict(zip(urls,labels)))

    def test_duplicate_titles_and_languages(self):
        pages = [dict(title="Data",provider=provider,kind=kind,path=f"/{i}",id=str(i))
                 for i,(provider,kind) in enumerate((("Brisbane","api"),("Melbourne","api"),
                                                     ("Brisbane","dataset"),("Brisbane","dataset")))]
        links = record_links(pages)
        self.assertEqual(len(set(re.findall(r'>([^<]+)</span>',links))),len(pages))
        ko = record_links([dict(pages[0],title="한국어")])
        self.assertIn('lang="ko">한국어</span>',ko)
        self.assertEqual(ko.count("<a "),1)
        self.assertRegex(ko,r'<a [^>]*><span class="row-title".*?</span>\s+<span class="row-note".*?</span></a>')
        mixed = record_links([dict(pages[0],title="비짓제주 (VISIT JEJU)",provider="제주관광공사")])
        self.assertIn('<span class="row-title" dir="auto"><span lang="ko">비짓제주</span> (VISIT JEJU)</span>', mixed)
        self.assertIn('<span class="row-note" dir="auto" lang="ko">제주관광공사</span>', mixed)

    def test_facet_fallback_and_jump(self):
        facets = {"topic":{"Finance"},"country":{"India"}}
        self.assertIn("#tab=all&amp;country=India",discovery.search_link("country","India",facets))
        self.assertIn("#tab=all&amp;topic=Finance",discovery.search_link("topic","Finance",facets))
        self.assertIn("for the words",discovery.search_link("country","Other",facets))
        topic = {"finance":[dict(topic="Finance",kind=k) for k in ("api","dataset")]}
        for kind in ("api","dataset"):
            self.assertEqual(discovery.overview(topic,"topic","topics",kind)[0][1],"/directory/topics/finance#"+kind+"s")
        self.assertNotRegex((ROOT/"Catalog-coverage.md").read_text(),r"https?://(?:localhost|127\.0\.0\.1)")

    def test_captions_recovery_and_comparisons(self):
        catalog = json.loads((ROOT/"pilot-catalog.v1.json").read_bytes())
        self.assertNotIn(b"Show all",serve.guide_directory(catalog,""))
        self.assertIn(b"Show all",serve.guide_directory(catalog,"q=zznomatches"))
        for item in catalog["items"].values():
            doc = serve.pilot_html(item).decode()
            for figure in re.findall(r'<figure .+?</figure>',doc,re.S):
                caption = re.search(r'<figcaption id="(.+?)">(.+?)</figcaption>',figure)
                if 'Sample source' in figure:
                    self.assertIn('aria-label="Sample source · '+caption[2]+'"',figure)
                if 'Saved JSON excerpt' in figure:
                    self.assertIn('role="region" aria-labelledby="'+caption[1]+' ',figure)
                    self.assertIn('aria-label="Show summary · '+caption[2]+'"',figure)
                    self.assertLess(figure.index('<pre '),figure.index('<details>'))
        questions = json.loads((ROOT/"discovery_guides.json").read_bytes())
        for path,doc in discovery.comparisons(questions, catalog["items"]):
            if path != discovery.QUESTIONS:
                labels = re.findall(r'class="primary">([^<]+)</a>',doc.decode())
                self.assertGreaterEqual(len(labels),2)
                self.assertEqual(len(labels),len(set(labels)))


if __name__ == "__main__":
    unittest.main()
