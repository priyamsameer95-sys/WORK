"""Offline checks for the static comparisons and public catalog. Build with publish.py first."""
import html
import json
import re
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

import citations
import comparison_pages as compare
from catalog_http import dispatch, local_catalog
from discovery_pages import SITE, BRAND
from test_discovery_output import DIST, NS, Document, resolve


def references(body):
    payload, = re.findall(r'<script id="ci-references" type="application/json">(.*?)</script>', body, re.S)
    return json.loads(payload)


class References(unittest.TestCase):
    def test_source_doi_requires_a_matching_doi_url(self):
        data = dict(kind="dataset", title="Sample", provider="Data center", catalog_key="archive",
                    identifier="10.1234/some:data", source="https://doi.org/10.1234/some%3Adata",
                    date="2011-02-01", snapshot="2022-01-01")
        original = citations.source(data)
        self.assertEqual(original["doi"], data["identifier"])
        self.assertNotIn("date", original)
        self.assertNotIn("doi", citations.source(dict(data,source="https://example.org/download")))
        self.assertNotIn("doi", citations.source(dict(data,catalog_key="hub")))

    def test_unsafe_or_missing_original_preserves_the_listing(self):
        title = 'Five < six & "</script><script>untrusted()</script>'
        for source in ("", "javascript:invalid", "https://user:secret@example.org/"):
            body = citations.record_controls(dict(kind="api", title=title, source=source,
                 id="sample", provider="test", canonicalUrl=SITE+"/record/api/sample"))
            self.assertNotIn("<script>untrusted",body)
            self.assertNotIn("secret",body)
            ref, = references(body)
            self.assertEqual(ref["title"], title)
            self.assertEqual(ref["author"], BRAND)
            self.assertIn(html.escape(ref["formats"]["apa"]),body)

    def test_bad_pairs_are_rejected(self):
        pilot = compare.pilot_guides()[0]
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            compare.resolve_guides([pilot,pilot],{},{})
        duplicate = dict(pilot,options=pilot["options"][:1]*2)
        with self.assertRaisesRegex(ValueError,"distinct"):
            compare.resolve_guides([duplicate],{},{})


@unittest.skipUnless(DIST.is_dir(),"Run python3 -B publish.py first")
class ComparisonOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = local_catalog(DIST)
        cls.feed = json.loads(resolve("/catalog/citations.json").read_bytes())["entries"]
        cls.guides = [r for r in cls.feed if r["kind"] == "comparison"]

    def test_citation_and_guide_agreement(self):
        self.assertEqual((len(self.guides),len(self.feed)),(13,25))
        self.assertEqual(len({e["url"] for e in self.feed}),len(self.feed))
        for entry in self.feed:
            with self.subTest(url=entry["url"]):
                body = resolve(urlsplit(entry["url"]).path).read_text()
                doc = Document(body)
                first, *sources = references(body)
                self.assertEqual(doc.canonicals,[entry["url"]])
                self.assertIn('name="citation_author" content="Common Indices"',body)
                self.assertEqual(first["author"],BRAND)
                self.assertEqual(first["url"],entry["url"])
                self.assertNotIn("#view=",first["url"])
                self.assertEqual(len(sources), 2 if entry in self.guides else 1)
                for ref, item in zip([first]+sources, [entry]+entry["sources"]):
                    for key in ("author","kind","title","date","url"):
                        self.assertEqual(ref.get(key),item.get(key))
                    self.assertEqual(set(ref["formats"]),{"apa","bibtex","ris","csl"})
                    self.assertIn(html.escape(ref["formats"]["apa"]),body)
                    csl, = json.loads(ref["formats"]["csl"])
                    self.assertEqual(csl["URL"],ref["url"])
                    self.assertEqual(csl["author"],[{"literal":ref["author"]}])
                if entry in self.guides:
                    article, = [r for r in json.loads(doc.schemas[0])["@graph"] if r["@type"]=="Article"]
                    self.assertEqual(article["author"],{"@id":SITE+"/#organization"})
                    self.assertEqual(article.get("dateModified"),entry.get("date"))
                    self.assertEqual(article["citation"],list(dict.fromkeys(o["reference"] for o in entry["sources"])))
                    self.assertIn(html.escape(entry["limitation"]), body)
                    self.assertIn('<table aria-label="Side by side comparison">', body)
                    for source in entry["sources"]:
                        self.assertIn(urlsplit(source["listing"]).path, doc.anchors)
                        self.assertIn(source["reference"], doc.anchors)

    def test_picker_matches_the_canonical_record_for_every_pair(self):
        body = resolve(compare.INDEX).read_text()
        self.assertTrue(resolve("/comparison.js").stat().st_size > 0)
        self.assertLess(body.index('id="cmp-form"'), body.index('class="cmp-guides'))
        self.assertIn('id="compare"', body)
        self.assertNotIn('Compare two catalog entries</summary>', body)
        choices = re.findall(r'data-choices="(.*?)"',body)
        self.assertEqual(len(choices),len(self.guides))
        for pair, entry in zip(choices,self.guides):
            options = json.loads(html.unescape(pair))
            self.assertEqual(len({o["key"] for o in options}),2)
            for option,source in zip(options,entry["sources"]):
                kind, key = option["key"].split(":",1)
                row = self.catalog.record(kind,key)
                self.assertEqual(row["canonicalUrl"],source["listing"])
                self.assertEqual(row["title"],option["title"])
                self.assertEqual(option["provider"],source["author"])

    def test_pilot_discovery_and_revision_dates(self):
        index = {node.findtext(NS+"loc"): node.findtext(NS+"lastmod")
                 for node in ElementTree.parse(resolve("/sitemap-pages-1.xml")).getroot()}
        text = resolve("/llms-full.txt").read_text()
        self.assertIn(SITE+"/catalog/citations.json",text)
        self.assertIn("/catalog/citations.json",json.loads(resolve("/openapi.json").read_bytes())["paths"])
        pilots = compare.pilot_guides()
        self.assertEqual(len(pilots),8)
        for q in pilots:
            uri = SITE+compare.INDEX+"/"+q["slug"]
            self.assertNotIn(uri, index)
            page = Document(resolve(urlsplit(uri).path).read_text())
            self.assertTrue({"noindex", "follow"} <= page.robots)
            self.assertIn(f'datetime="{q["date"]}"', resolve(urlsplit(uri).path).read_text())
            self.assertIn(uri,text)
            self.assertIn(q["caution"],text)
            for opt in q["options"]:
                self.assertIn(opt["how"],text)
                self.assertIn(opt["reference"],text)

    def test_dynamic_listings_expose_citations_and_comparison_links(self):
        for kind, key in [("api","community-1579"),("dataset","aa9c1df20f70bdd8d0845616")]:
            path = f"/record/{kind}/{key}"
            status,_,body = dispatch(self.catalog,path)
            self.assertEqual(status,200)
            doc = body.decode()
            primary, original = references(doc)
            self.assertEqual(primary["url"],SITE+path)
            self.assertNotEqual(original["author"],BRAND)
            if key == "community-1579":
                self.assertIn("answer",Document(doc).ids)
                self.assertIn(compare.INDEX+"/uk-france-company-ids", Document(doc).anchors)
            else:
                self.assertIn(compare.INDEX+"#build="+kind+":"+key, Document(doc).anchors)

    def test_preserved_dataset_links(self):
        preserved = json.loads((compare.ROOT/"catalog-canonicals.json").read_bytes())["dataset"]
        for key in ("3091b093eaf83bb9368c9d43", "6aaa9cd276e9f745bc238dfd",
                    "6deff62eb10a5c678b3c6f6a", "8c70b9d91ecb57d2d207181c",
                    "9bcdfad9c4ad525ad744ec50", "f56d8037a5e0c64fb11abbdf"):
            self.assertIn(key,preserved)
            canonical = self.catalog.record("dataset",key)["canonicalUrl"]
            self.assertEqual(canonical, SITE+"/directory/datasets/"+key)
            self.assertTrue(resolve(urlsplit(canonical).path).is_file())


if __name__ == "__main__":
    unittest.main()
