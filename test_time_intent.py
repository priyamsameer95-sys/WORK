import unittest
from datetime import date, timedelta
from urllib.parse import urlencode
from unittest.mock import patch

from catalog_search import SearchError, SearchIndexBuilder, search, _coverage_freshness
from catalog_pack import open_catalog
from catalog_facts import facts
from test_catalog_search import record

ROWS = [
    record("dataset", "old-data", "Rain observations", country="India"),
    record("dataset", "new-data", "Rain measurements", country="India"),
    record("dataset", "unknown-data", "Latest rain data", country="India"),
    record("dataset", "other-data", "Rain measurements", country="France"),
]
EVIDENCE = {
    "dataset:old-data": {"coverage_start":"2014-01-01", "coverage_end":"2015-12-31", "coverage_source_url":"https://example.org/a"},
    "dataset:new-data": {"coverage_start":"2020-01-01", "coverage_end":(date.today()-timedelta(days=30)).isoformat(), "coverage_source_url":"https://example.org/b"},
}


class TimeIntentTests(unittest.TestCase):
    def setUp(self):
        builder = SearchIndexBuilder()
        for row in ROWS:
            builder.add(row)
        self.assets = dict(builder.assets())
        self.by_id = {r["id"]:r for r in ROWS}
        self.ord = {r["id"]:i for i,r in enumerate(ROWS)}
        patcher = patch("catalog_search.reviewed_coverage", return_value=EVIDENCE)
        patcher.start()
        self.addCleanup(patcher.stop)
        item_patcher = patch("catalog_search.lookup_coverage",
                             side_effect=lambda kind, identity: EVIDENCE.get(f"{kind}:{identity}", {}))
        item_patcher.start()
        self.addCleanup(item_patcher.stop)

    def run_search(self, query):
        return search(query, self.assets.__getitem__,
                      resolve=lambda kind, ident: self.by_id.get(ident) if kind == "dataset" else None,
                      resolve_ordinal=lambda index: ROWS[index],
                      resolve_identity_ordinal=lambda kind, ident: self.ord.get(ident) if kind == "dataset" else None)

    def test_historical_range_unknowns_preserved_and_pagination(self):
        query = "q=rain+2014&country=india&limit=1"
        a = self.run_search(query)
        self.assertEqual(a["items"][0]["id"], "old-data")
        self.assertIs(a["items"][0]["coverage_match"], True)
        self.assertEqual(a["total"], 3)
        b = self.run_search(urlencode({"q":"rain 2014", "country":"india", "limit":1, "cursor":a["nextCursor"]}))
        c = self.run_search(urlencode({"q":"rain 2014", "country":"india", "limit":1, "cursor":b["nextCursor"]}))
        self.assertEqual([b["items"][0]["id"],c["items"][0]["id"]], ["unknown-data","new-data"])
        self.assertNotIn("coverage_match", b["items"][0])
        self.assertIs(c["items"][0]["coverage_match"], False)

    def test_latest_uses_known_end_dates_keeps_unknown_and_title(self):
        page = self.run_search("q=latest+rain&country=india")
        self.assertEqual([r["id"] for r in page["items"]], ["new-data","unknown-data","old-data"])
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["items"][0]["observation_freshness"],"within_365_days")
        self.assertNotIn("observation_freshness", page["items"][1])
        self.assertEqual(page["items"][2]["observation_freshness"],"older_than_365_days")

    def test_single_old_reviewed_source_does_not_outrank_unknown(self):
        with patch("catalog_search.reviewed_coverage", return_value={"dataset:old-data":EVIDENCE["dataset:old-data"]}):
            page = self.run_search("q=latest+rain&country=india")
        self.assertNotEqual(page["items"][0]["id"],"old-data")
        self.assertEqual(page["items"][-1]["id"],"old-data")

    def test_future_end_is_not_marked_fresh(self):
        future = {**EVIDENCE["dataset:new-data"],
                  "coverage_end":(date.today()+timedelta(days=10)).isoformat()}
        with patch("catalog_search.reviewed_coverage", return_value={"dataset:new-data":future}), patch(
                "catalog_search.lookup_coverage",
                side_effect=lambda kind, identity: future if identity == "new-data" else {}):
            page = self.run_search("q=latest+rain&country=india")
        result = next(item for item in page["items"] if item["id"] == "new-data")
        self.assertEqual(result["observation_freshness"], "unknown")

    def test_partial_precision_preserves_freshness_uncertainty(self):
        today = date(2026, 12, 28)
        for value, expected in [
            ("2024", "older_than_365_days"),
            ("2025-11", "older_than_365_days"),
            ("2025-12", "unknown"),
            ("2026-01", "within_365_days"),
            ("2026", "unknown"),
            ("2027", "unknown"),
            ("2026-12-28", "within_365_days"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(_coverage_freshness({"coverage_end":value}, today), expected)

    def test_year_and_month_coverage_overlaps_requested_year(self):
        evidence = {
            "dataset:old-data": {"coverage_start":"2014", "coverage_end":"2015-03",
                                 "coverage_source_url":"https://example.org/a"},
            "dataset:new-data": {"coverage_start":"2018-06", "coverage_end":"2021",
                                 "coverage_source_url":"https://example.org/b"},
        }
        with patch("catalog_search.reviewed_coverage", return_value=evidence), patch(
                "catalog_search.lookup_coverage",
                side_effect=lambda kind, identity: evidence.get(f"{kind}:{identity}", {})):
            page = self.run_search("q=rain+2014&country=india")
        self.assertEqual(page["items"][0]["id"], "old-data")
        self.assertIs(page["items"][0]["coverage_match"], True)
        self.assertIs(page["items"][-1]["coverage_match"], False)

    def test_original_time_word_titles_remain_searchable(self):
        page = self.run_search("q=latest+rain&country=india")
        self.assertIn("unknown-data", [item["id"] for item in page["items"]])

    def test_unrelated_years_or_no_reviewed_match_unchanged(self):
        page = self.run_search("q=rain+2014+2020")
        self.assertEqual(page["total"], 0)
        page = self.run_search("q=latest+unrelated")
        self.assertEqual(page["total"], 0)

    def test_cursors_restart_when_reviewed_evidence_changes(self):
        first = self.run_search("q=rain+2014&country=india&limit=1")
        changed = {**EVIDENCE, "dataset:old-data": {**EVIDENCE["dataset:old-data"], "coverage_start":"2016-01-01"}}
        with patch("catalog_search.reviewed_coverage", return_value=changed):
            with self.assertRaises(SearchError) as error:
                self.run_search(urlencode({"q":"rain 2014", "country":"india", "limit":1, "cursor":first["nextCursor"]}))
        self.assertEqual(error.exception.status, 409)

    def test_existing_record_publisher_coverage(self):
        cat = open_catalog("catalog_runtime/catalog.pack")
        self.addCleanup(cat.close)
        row = cat.record("dataset","cb45e90bf67afd186d289f8c")
        if row is None:
            self.skipTest("The release catalogue is not available.")
        values = facts(row)
        self.assertEqual(values["coverage_start"],"2019-01-01")
        self.assertEqual(values["coverage_end"],"2021-10-27")
        self.assertEqual(values["coverage_source_url"],"https://zenodo.org/records/15100345")
        with patch("catalog_search.reviewed_coverage", return_value={
                "dataset:cb45e90bf67afd186d289f8c": {
                    "coverage_start":"2019-01-01", "coverage_end":"2021-10-27",
                    "coverage_source_url":"https://zenodo.org/records/15100345"}}), patch(
                "catalog_search.lookup_coverage", return_value={
                    "coverage_start":"2019-01-01", "coverage_end":"2021-10-27",
                    "coverage_source_url":"https://zenodo.org/records/15100345"}):
            page = search("q=imerg+2024&kind=dataset",cat.read_asset,resolve=cat.record,
                          resolve_ordinal=cat.record_at,resolve_identity_ordinal=cat.ordinal)
        result = next(item for item in page["items"] if item["id"]=="cb45e90bf67afd186d289f8c")
        self.assertIs(result["coverage_match"], False)
        self.assertEqual(result["coverage_source_url"],"https://zenodo.org/records/15100345")


if __name__ == "__main__":
    unittest.main()
