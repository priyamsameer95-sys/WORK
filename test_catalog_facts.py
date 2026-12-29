"""Compare initial HTML and schema.org entities against actual catalog records."""
from html import unescape
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from catalog_http import dispatch, local_catalog
from catalog_records import public_html
from discovery_apis import iter_apis
from discovery_datasets import iter_datasets
from discovery_feeds import describe, public
from discovery_pages import record_page, slug
from test_discovery_output import Document, resolve

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def text(fragment):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


class CatalogFacts(unittest.TestCase):
    def check_nonempty(self, value):
        if isinstance(value, (list, dict)):
            self.assertTrue(value)
            for item in value.values() if isinstance(value, dict) else value:
                self.check_nonempty(item)
        else:
            self.assertIsNotNone(value)
            if isinstance(value, str):
                self.assertTrue(value.strip())

    def check_detail(self, record, source):
        page = Document(source)
        self.assertEqual(page.canonicals, [record["canonicalUrl"]])
        graph, = (json.loads(raw) for raw in page.schemas)
        self.assertEqual(graph["@context"], "https://schema.org")
        kind = "Dataset" if record["kind"] == "dataset" else "WebAPI"
        entity, = (node for node in graph["@graph"] if node["@type"] == kind)
        webpage, = (node for node in graph["@graph"] if node["@type"] == "WebPage")
        self.assertEqual(webpage["mainEntity"]["@id"], entity["@id"])
        self.check_nonempty(entity)
        self.assertEqual(entity["name"], record["title"])
        self.assertEqual(entity["url"], record["canonicalUrl"])
        self.assertTrue(entity["description"].strip())
        if kind == "Dataset":
            self.assertIn(record["topic"], entity["keywords"])
            self.assertEqual(entity["isBasedOn"], record["source"])
            self.assertEqual(entity["creditText"], record["provider"])
            if record.get("creator"):
                self.assertEqual(entity["creator"]["name"], record["creator"])
            else:
                self.assertNotIn("creator", entity, "A catalog host need not be the creator")
        else:
            self.assertEqual(entity["documentation"], record["source"])
            self.assertEqual(entity["provider"]["name"], record["provider"])
        for key in ("offers", "termsOfService", "isAccessibleForFree"):
            self.assertNotIn(key, entity, "Access without an API key does not establish pricing")
        if record.get("catalog_key") in ("hub", "fr"):
            self.assertEqual(entity["dateModified"], record["date"])
        else:
            self.assertNotIn("dateModified", entity, "Snapshot and check dates do not date a resource")
        if record.get("license"):
            self.assertEqual(entity["license"], record.get("license_url") or
                             {"@type": "CreativeWork", "name": record["license"]})
        else:
            self.assertNotIn("license", entity)
        if record.get("catalog_key") in ("hub", "fr"):
            self.assertEqual(entity["distribution"],
                             {"@type": "DataDownload", "encodingFormat": record["format"]})
        elif not record.get("format"):
            self.assertNotIn("distribution", entity)

        body = re.sub(r"<(script|style|template)\b[^>]*>.*?</\1>", "", source, flags=re.I | re.S)
        heading, = re.findall(r"<h1\b[^>]*>(.*?)</h1>", body, re.S)
        self.assertEqual(text(heading), record["title"])
        # A reviewed guide presents the first sentence as a heading without a full stop.
        sentences = entity["description"].split(". ", 1) if record.get("reviewed") else [entity["description"]]
        for sentence in sentences:
            self.assertIn(" ".join(sentence.split()), text(body))
        facts, = re.findall(r'<dl class="catalog-facts"[^>]*>(.*?)</dl>', body, re.S)
        fields = {text(label): text(value) for label, value in
                  re.findall(r"<dt>(.*?)</dt><dd\b[^>]*>(.*?)</dd>", facts, re.S)}
        self.assertEqual(fields["Last updated"], entity.get("dateModified", "Not reported"))
        self.assertEqual(fields["Reported license"], record.get("license", "Not reported"))
        self.assertEqual(fields["Pricing"], "Check with the provider")
        self.assertEqual(fields["Format"], record.get("format", "Check with the provider"))
        for label, key in (("Catalog snapshot", "snapshot"), ("Protocol", "protocol")):
            if record.get(key):
                self.assertEqual(fields[label], record[key])
        if record["access"] != "Check access":
            self.assertEqual(fields["Access"], record["access"])
        links = Document(facts).anchors
        self.assertIn(record["source"], links)
        self.assertIn("/directory/topics/" + slug(record["topic"]), links)
        return links

    def test_snapshot_only_records_before_build(self):
        # Use the repository's source feeds even in a checkout without dist.
        api = next(row for row in iter_apis() if row["id"] == "api-0002")
        featured = describe(api, "api", {}, True)
        topic = "/directory/topics/" + slug(featured["topic"])
        api_page = record_page(featured, (), topic).decode()
        self.check_detail(featured, api_page)
        dataset = next(row for row in iter_datasets() if row["id"] == "6609437bb958c37011684ca8")
        sparse = public(describe(dataset, "dataset", {}, False))
        body, redirect = public_html(sparse)
        self.assertIsNone(redirect)
        dataset_page = body.decode()
        self.check_detail(sparse, dataset_page)
        for page, label in ((api_page, 'Edit preview inputs'), (dataset_page, 'Open interactive details')):
            actions = page.index('<div class="actions">')
            self.assertLess(actions, page.index('<dl class="catalog-facts"'))
            self.assertIn(label, page[actions:page.index('</div>', actions)])

    @unittest.skipUnless(DIST.is_dir(), "Build dist with python3 -B publish.py first")
    def test_reviewed_terms_are_distinct_from_key_requirements(self):
        guides = json.loads((ROOT / "pilot-catalog.v1.json").read_bytes())["items"]
        for key in ("api-0034", "community-0", "community-3"):
            with self.subTest(key=key):
                item = guides[key]
                source = resolve(item["canonicalUrl"]).read_text(encoding="utf-8")
                graph, = (json.loads(raw) for raw in Document(source).schemas)
                entity, = (node for node in graph["@graph"] if node["@type"] == "WebAPI")
                facts, = re.findall(r'<dl class="catalog-facts"[^>]*>(.*?)</dl>', source, re.S)
                access = item["access"]
                self.assertIn(access["label"], text(facts))
                self.assertIn(access["cost"] or access["licence"], text(facts))
                if access["cost"] == "Free":
                    self.assertEqual(entity["offers"], {"@type": "Offer", "price": 0})
                else:
                    self.assertNotIn("offers", entity)
                    self.assertEqual(entity["termsOfService"], access["cost"] or access["licence"])

    @unittest.skipUnless(DIST.is_dir(), "Build dist with python3 -B publish.py first")
    def test_published_dynamic_directory_and_reviewed_pages(self):
        catalog = local_catalog(DIST)
        directory = json.loads((DIST / "catalog/pages.json").read_bytes())["records"]
        topics = {urlsplit(row["canonicalUrl"]).path: row["topic"] for row in directory}
        for kind, identity in (
            ("api", "community-1579"), ("api", "world-v3-0032ebcd6cca19"),
            ("dataset", "922e995318c2ecb95c204e21"), ("dataset", "cdd90dead0a56337fda9b8cb"),
            ("api", "api-0002"), ("dataset", "021a0b697b2651ba3cd133a7"),
            ("api", "community-1963"), ("dataset", "df8ad425e1cf87b1620dd425"),
        ):
            with self.subTest(kind=kind, identity=identity):
                row = catalog.record(kind, identity)
                path = urlsplit(row["canonicalUrl"]).path
                if path.startswith("/record/"):
                    status, _, body = dispatch(catalog, path)
                    self.assertEqual(status, 200)
                    source = body.decode()
                else:
                    source = resolve(path).read_text(encoding="utf-8")
                links = self.check_detail(row, source)
                self.assertNotIn(path, links)
                alternatives = links.intersection(topics)
                self.assertTrue(alternatives)
                self.assertEqual({topics[url] for url in alternatives}, {row["topic"]})


if __name__ == "__main__":
    unittest.main()
