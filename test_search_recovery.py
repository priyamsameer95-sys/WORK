"""Search suggestions are opt-in alternatives with independently reproducible counts."""
from types import SimpleNamespace
import unittest
from urllib.parse import urlencode

from catalog_public import search_http
from catalog_search import SearchError, search
from test_catalog_search import build, record


class SearchRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [
            record("api", "ci-rain", "Rainfall", country="India", access="No API key required", format="CSV"),
            record("api", "ci-pk", "Rivers", country="Pakistan", access="API key required", format="JSON"),
            record("api", "ci-us", "Rainfall", country="US", access="API key required", format="CSV"),
            record("dataset", "d-pk", "Precipitation archive", country="Pakistan", access="Open access", format="CSV"),
            record("dataset", "d-city", "Please show me rivers", country="Ireland", format="CSV"),
        ]
        for row in cls.rows:
            row["provider"] = "Example"
        cls.assets = build(cls.rows)
        cls.store = SimpleNamespace(read_asset=cls.assets.__getitem__, record_at=cls.rows.__getitem__,
                                    record=lambda kind, key: next((r for r in cls.rows if
                                         r["kind"] == kind and r["id"] == key), None))

    def check_choices(self, **params):
        page = search_http(self.store, urlencode(params))
        self.assertEqual((page["total"], page["results"]), (0, []))
        self.assertNotIn("nextCursor", page)
        self.assertTrue(0 < len(page["suggestions"]) <= 3)
        for choice in page["suggestions"]:
            retry = dict(params, q=choice["q"])
            if "removeFilter" in choice:
                self.assertEqual(choice["removeFilter"], "country")
                retry.pop("country")
            result = search_http(self.store, urlencode(retry))
            self.assertGreater(choice["total"], 0)
            self.assertEqual(result["total"], choice["total"])
        return page["suggestions"]

    def test_original_request_does_not_mix_in_different_places_or_related_words(self):
        choices = self.check_choices(q="Rainfall Pakistan")
        self.assertEqual([s["q"] for s in choices], ["precipitation pakistan", "rainfall", "pakistan"])
        self.assertEqual([s["total"] for s in choices], [1, 2, 2])

    def test_explicit_country_is_only_relaxed_in_labelled_suggestion(self):
        choices = self.check_choices(q="rainfall without an API key", country="Pakistan", format="CSV")
        self.assertEqual([s["reason"] for s in choices], ["related terms", "all countries"])
        self.assertTrue(all(s["total"] == 1 and "without an API key" in s["q"] for s in choices))
        self.assertNotIn("removeFilter", choices[0])
        choices = self.check_choices(q="rainfall", country="Pakistan", type="api")
        self.assertEqual(choices, [{"q": "rainfall", "reason": "all countries",
                                    "removeFilter": "country", "total": 2}])

    def test_conversational_prefix_fallback_retains_filters_and_pagination(self):
        args = dict(q="Please show me rainfall", type="api", format="CSV", limit=1)
        page = search_http(self.store, urlencode(args))
        self.assertEqual(page["matchedQuery"], "rainfall")
        self.assertEqual(page["total"], 2)
        second = search_http(self.store, urlencode(dict(args, cursor=page["nextCursor"])))
        self.assertNotEqual(page["results"][0]["id"], second["results"][0]["id"])
        self.assertNotIn("nextCursor", second)
        narrowed = search_http(self.store, urlencode(dict(args, country="India")))
        self.assertEqual([r["id"] for r in narrowed["results"]], ["ci-rain"])

    def test_literal_hits_win_and_do_not_read_alternative_index_buckets(self):
        page = search_http(self.store, "q=Please+show+me+rivers")
        self.assertEqual([r["id"] for r in page["results"]], ["d-city"])
        self.assertNotIn("matchedQuery", page)
        self.assertNotIn("suggestions", page)

    def test_no_unverifiable_alternatives_or_silent_constraint_removal(self):
        for query in ("q=xyzzy", "q=rainfall+2021", "q=rainfall+not+India", "q=rainfall&format=XML",
                      "q=ci-rain&country=Pakistan", "q=rainfall&country=Pakistan&access=account"):
            page = search(query, self.store.read_asset, self.store.record)
            self.assertEqual(page["total"], 0)
            self.assertNotIn("suggestions", page)

    def test_filter_validation(self):
        for query in ("country=", "format=%00", "cursor=1", "country=India&country=India",
                      "format=" + "a"*101, "country=%3F"):
            with self.assertRaises(SearchError) as error:
                search_http(self.store, "q=rainfall&" + query)
            self.assertEqual(error.exception.status, 400)
