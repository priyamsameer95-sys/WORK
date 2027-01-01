"""Exercise shared agent and HTTP queries against the built catalog snapshot."""
from pathlib import Path
import unittest

from catalog_facts import compact
from catalog_http import LazyCatalog
from catalog_public import get_details, search_catalog, search_http
from catalog_search import SearchError

PACK = Path(__file__).resolve().parent / "catalog_runtime/catalog.pack"


class SearchValidation(unittest.TestCase):
    def test_malformed_requests_fail_before_opening_the_catalog(self):
        for query in ("", "q=", "q=++", "q=a&q=b", "q=rain&type=all&type=api",
                      "q=rain&limit=", "q=rain&limit=0", "q=rain&limit=26", "q=rain&limit=5.5",
                      "q=rain&kind=api", "q=rain&type=unknown", "q=rain%00", "q=%ZZ",
                      "q=%FF", "q=rain&extra", "q=" + "x" * 201):
            with self.subTest(query=query), self.assertRaises(SearchError) as error:
                search_http(None, query)
            self.assertEqual(error.exception.status, 400)
        for value, kind, limit in (({}, "all", 1), ("  ", "api", 1), ("x", [], 1),
                                   ("x", "api", True), ("x", "all", "1"), ("x", "all", 2.0)):
            with self.subTest(query=value, kind=kind, limit=limit), self.assertRaises(SearchError):
                search_catalog(None, value, kind, limit)
        for slug in ("", "..", "/items/foo", "a" * 201, True):
            with self.subTest(slug=slug), self.assertRaises(SearchError):
                get_details(None, "api", slug)


class CountedCatalog(LazyCatalog):
    def __init__(self):
        super().__init__(PACK)
        self.by_id = 0
        self.by_ordinal = 0
        self.index_reads = 0

    def record(self, kind, identity):
        self.by_id += 1
        return super().record(kind, identity)

    def record_at(self, ordinal):
        self.by_ordinal += 1
        return super().record_at(ordinal)

    def read_asset(self, name):
        self.index_reads += 1
        return super().read_asset(name)


@unittest.skipUnless(PACK.is_file(), "Run publish.py to build the catalog snapshot")
class PublishedSearch(unittest.TestCase):
    def test_repeated_search_does_not_retain_query_result_cache(self):
        for kind in ("api", "dataset", "all"):
            store = CountedCatalog()
            result = search_http(store, f"limit=25&q=+weather+&type={kind}")
            self.assertEqual(result["count"], 25)
            self.assertGreaterEqual(result["total"], result["count"])
            self.assertEqual(store.by_id, 0)
            self.assertEqual(store.by_ordinal, 25)
            reads = store.index_reads
            self.assertGreater(reads, 0)
            repeated = search_catalog(store, "weather", kind, 25)
            self.assertGreater(store.index_reads, reads)
            self.assertEqual(store.by_ordinal, 50)
            for key in result.keys() - {"results"}:
                self.assertEqual(result[key], repeated[key])
            self.assertEqual([h["id"] for h in result["results"]],
                             [h["id"] for h in repeated["results"]])
            result["results"].clear()
            self.assertEqual(len(repeated["results"]), 25)
            for hit in repeated["results"]:
                self.assertIn(hit["type"], ("api", "dataset") if kind == "all" else (kind,))
                self.assertTrue(hit["url"].startswith("https://commonindices.com/"))
                self.assertTrue(compact(store.record(hit["type"], hit["id"])).items() <= hit.items())

    def test_direct_id_lookup_and_reviewed_slugs(self):
        store = CountedCatalog()
        page = search_http(store, "q=api-0108")
        self.assertEqual((page["limit"], page["type"]), (10, "all"))
        self.assertEqual(page["results"][0]["id"], "api-0108")
        self.assertEqual((store.by_id, store.by_ordinal), (1, 0))
        for slug in ("sat-ndvi:MOD13Q1", "sat-3simg_l2b_cmk:3SIMG_L2B_CMK"):
            detail = get_details(store, "dataset", slug)
            self.assertEqual(detail["url"], "https://commonindices.com/items/" + slug)
            self.assertNotEqual(slug, detail["id"])
            count = store.by_id
            self.assertEqual(detail, get_details(store, "dataset", detail["id"]))
            self.assertEqual(store.by_id, count + 1)
        for kind in ("api", "dataset"):
            hit = search_catalog(store, "weather", kind, 1)["results"][0]
            detail = get_details(store, kind, hit["id"])
            self.assertTrue(hit.items() <= detail.items())
            self.assertTrue(detail["guidance"]["answer"])
            self.assertTrue(detail["source_url"].startswith("https://"))
        with self.assertRaises(SearchError) as error:
            get_details(store, "dataset", "api-0108")
        self.assertEqual(error.exception.status, 404)
