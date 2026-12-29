from collections import Counter
import lzma
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from catalog_search import MANIFEST, ROW_BLOCK, SearchError, SearchIndexBuilder, search, _asset


def record(kind, key, title, position=0, **fields):
    return {
        "kind": kind, "id": key, "position": position, "title": title,
        "canonicalUrl": f"https://commonindices.com/{kind}s/{key}",
        "metadataUrl": f"https://commonindices.com/api/v2/records/{kind}/{key}",
        **fields,
    }


def fixture():
    return [
        record("api", "api-a", "Public observations", description="Weather by station",
               access="No key, header required", country="India", format="JSON and CSV"),
        record("api", "api-b", "Weather releases", access="API key required", country="India"),
        record("dataset", "dataset-a", "Mumbai observations", topic="Weather and climate",
               access="Open access", country="India"),
        record("dataset", "dataset-b", "Pune observations", description="Weather observations",
               access="Check access", country="India"),
        record("dataset", "dataset-c", "Rainfall archive", description="Weather extremes",
               access="Keyless index", country="UK"),
        record("dataset", "dataset-d", "जल गुणवत्ता", access="Open access",
               provider="Ministère des Eaux", country="France"),
    ]


def build(rows):
    builder = SearchIndexBuilder()
    for row in rows:
        builder.add(row)
    return dict(builder.assets())


def ids(page):
    return [item["id"] for item in page["items"]]


class CatalogSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = build(fixture())

    def test_shared_indexing_preserves_previous_assets_and_separate_ordinals(self):
        rows = fixture()
        previous, current = SearchIndexBuilder(), SearchIndexBuilder()
        for i, row in enumerate(rows):
            current.add(row, also=() if i in (1, 4) else (previous,))
        self.assertEqual(dict(previous.assets()), build([row for i, row in enumerate(rows) if i not in (1, 4)]))
        self.assertEqual(dict(current.assets()), self.assets)

    def test_enumerates_mixed_rank_groups_without_losing_rows(self):
        first = search("q=weather&limit=3", self.assets.__getitem__)
        self.assertEqual(ids(first), ["api-b", "api-a", "dataset-a"])
        self.assertEqual(first["counts"], {"apis": 2, "datasets": 3})
        self.assertEqual(first["total"], 5)
        following = search(urlencode({"q": "weather", "limit": 3, "cursor": first["nextCursor"]}),
                           self.assets.__getitem__)
        self.assertEqual(ids(following), ["dataset-b", "dataset-c"])
        self.assertIsNone(following["nextCursor"])

    def test_complete_browse_uses_only_requested_result_blocks(self):
        rows = [record("dataset", f"d-{i}", "Records", position=i) for i in range(ROW_BLOCK + 3)]
        assets = build(rows)
        opened = Counter()

        def read(path):
            opened[path] += 1
            return assets[path]

        params = {"kind": "dataset", "limit": 50}
        first = search(urlencode(params), read)
        self.assertEqual(first["total"], len(rows))
        self.assertEqual(len(opened), 2)
        self.assertIn(MANIFEST, opened)
        self.assertFalse(any("/terms/" in asset for asset in opened))
        results = ids(first)
        page = first
        while page["nextCursor"]:
            page = search(urlencode({**params, "cursor": page["nextCursor"]}), read)
            self.assertEqual(page["total"], len(rows))
            results.extend(ids(page))
        self.assertEqual(results, [row["id"] for row in rows])
        self.assertTrue(all("/terms/" not in asset for asset in opened))

    def test_keyless_search_checks_both_kinds_and_respects_access_evidence(self):
        page = search(urlencode({"q": "weather without an API key"}), self.assets.__getitem__)
        self.assertEqual(ids(page), ["api-a", "dataset-a"])
        self.assertEqual(page["counts"], {"apis": 1, "datasets": 1})
        page = search("kind=dataset&access=index", self.assets.__getitem__)
        self.assertEqual(ids(page), ["dataset-c"])
        page = search("kind=dataset&access=unknown", self.assets.__getitem__)
        self.assertEqual(ids(page), ["dataset-b"])
        legacy = build([record("api", "api-legacy", "Weather", access="No key")])
        self.assertEqual(ids(search("q=weather+without+a+key", legacy.__getitem__)), ["api-legacy"])

    def test_casefold_format_and_accented_or_non_latin_title_terms(self):
        page = search("format=csv&country=india", self.assets.__getitem__)
        self.assertEqual(ids(page), ["api-a"])
        page = search(urlencode({"q": "जल गुणवत्ता", "provider": "Ministère des Eaux"}), self.assets.__getitem__)
        self.assertEqual(ids(page), ["dataset-d"])
        page = search("q=ministere+qualite", self.assets.__getitem__)
        self.assertEqual(page["total"], 0)
        page = search("q=ministere", self.assets.__getitem__)
        self.assertEqual(ids(page), ["dataset-d"])

    def test_published_stable_id_uses_exact_record_without_opening_postings(self):
        stable_id = "b" * 24
        row = record("dataset", stable_id, "Population measures", access="Open access")
        visited = []

        def resolve(kind, key):
            visited.append((kind, key))
            return row if (kind, key) == ("dataset", stable_id) else None

        def read(path):
            self.assertEqual(path, MANIFEST)
            return self.assets[path]

        page = search("q=" + stable_id.upper(), read, resolve)
        self.assertEqual(ids(page), [stable_id])
        self.assertEqual(visited, [("dataset", stable_id)])
        page = search(f"q={stable_id}&access=index", read, resolve)
        self.assertEqual(page["total"], 0)

    def test_invalid_or_old_cursors_and_unavailable_assets_return_errors(self):
        page = search("limit=1", self.assets.__getitem__)
        with self.assertRaises(SearchError) as wrong_query:
            search(urlencode({"q": "weather", "cursor": page["nextCursor"]}), self.assets.__getitem__)
        self.assertEqual(wrong_query.exception.status, 400)
        different_assets = build(fixture()[:-1])
        with self.assertRaises(SearchError) as expired:
            search(urlencode({"cursor": page["nextCursor"]}), different_assets.__getitem__)
        self.assertEqual(expired.exception.status, 409)
        for q in ("q=x&q=y", "q=%FF", "cursor=", "kind=records", "limit=0"):
            with self.subTest(q=q), self.assertRaises(SearchError) as invalid:
                search(q, self.assets.__getitem__)
            self.assertEqual(invalid.exception.status, 400)
        with self.assertRaises(SearchError) as unavailable:
            search("q=weather", {}.__getitem__)
        self.assertEqual(unavailable.exception.status, 503)

    def test_xz_decompression_is_bounded_and_rejects_damage(self):
        encoded = lzma.compress(b'{"ok":true}', preset=6)
        self.assertEqual(_asset(lambda _: encoded, "fixture", compressed=True), {"ok": True})
        for data in (encoded[:-4], encoded + b"trailing", encoded[:-2] + b"\x00\x00"):
            with self.subTest(size=len(data)), self.assertRaises(SearchError):
                _asset(lambda _: data, "fixture", compressed=True)
        with patch("catalog_search.MAX_ASSET_TEXT", 8):
            with self.assertRaises(SearchError):
                _asset(lambda _: encoded, "fixture", compressed=True)
        with patch("catalog_search.MAX_XZ_MEMORY", 1024 * 1024):
            with self.assertRaises(SearchError):
                _asset(lambda _: encoded, "fixture", compressed=True)


if __name__ == "__main__":
    unittest.main()
