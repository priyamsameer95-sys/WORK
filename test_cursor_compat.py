"""Continuation URLs issued by the pre-correction catalog must remain usable."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
import json
import unittest

from catalog_search import MANIFEST, SearchError, search
from test_catalog_search import build, record


def snapshot(release, access):
    # Use the actual ordinal and both sides of each access list. Stand in for
    # the full catalog by binding this small fixture to its release namespace.
    rows = [record("api", f"filler-{i}", "Unrelated") for i in range(1150)]
    rows.extend([
        record("api", "account-first", "House", access="OAuth required"),
        record("api", "key-first", "House", access="API key required"),
        record("api", "community-1579", "UK Companies House", access=access),
        record("api", "account-last", "Records", description="House", access="OAuth required"),
        record("api", "key-last", "Records", description="House", access="API key required"),
    ])
    assets = build(rows)
    manifest = json.loads(assets[MANIFEST])
    digest = manifest["release"]
    assets[MANIFEST] = assets[MANIFEST].replace(digest.encode(), release.encode())
    renamed = {path.replace(digest, release): data for path, data in assets.items()}
    return renamed.__getitem__, rows.__getitem__


def with_release(cursor, release):
    parts = json.loads(urlsafe_b64decode(cursor + "=="))
    parts[0] = release
    return urlsafe_b64encode(json.dumps(parts).encode()).decode().rstrip("=")


class CursorCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, _ = snapshot("18d546cff24814c56ad715ed", "OAuth required")
        cls.new, cls.resolve = snapshot("d213b9a719f462d3dd489759", "API key required")

    def test_every_continuation_matches_previous_snapshot(self):
        for query in ("q=house", "access=account", "access=key",
                      "kind=api&q=house&access=OAuth+required", "q=house&access=key"):
            with self.subTest(query=query):
                first = query + "&limit=1"
                page = search(first, self.old)
                self.assertIsNotNone(page["nextCursor"])
                while page["nextCursor"]:
                    url = first + "&cursor=" + page["nextCursor"]
                    page = search(url, self.old)
                    self.assertEqual(search(url, self.new), page)
                    self.assertEqual(search(url, self.new, resolve_ordinal=self.resolve), page)

    def test_new_search_and_new_cursors_keep_the_correction(self):
        first = search("access=key&limit=1", self.new)
        page = search("access=key&limit=1&cursor=" + first["nextCursor"], self.new)
        self.assertEqual(page["release"], "d213b9a719f462d3dd489759")
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["items"][0]["id"], "community-1579")
        self.assertEqual(page["items"][0]["access"], "API key required")
        self.assertEqual(search("access=account", self.new)["total"], 2)

    def test_compatibility_is_one_way_and_still_checks_query_and_membership(self):
        old = search("access=key&limit=1", self.old)["nextCursor"]
        new = search("access=key&limit=1", self.new)["nextCursor"]
        wrong_row = search("access=key&limit=2", self.new)["nextCursor"]
        # The corrected key row cannot be used as a previous key cursor.
        forged = with_release(wrong_row, "18d546cff24814c56ad715ed")
        unknown = with_release(old, "0" * 24)
        for url, read, status in (
            ("access=account&cursor=" + old, self.new, 400),
            ("access=key&cursor=" + forged, self.new, 400),
            ("access=key&cursor=" + unknown, self.new, 409),
            ("access=key&cursor=" + new, self.old, 409),
        ):
            with self.subTest(url=url), self.assertRaises(SearchError) as error:
                search(url, read)
            self.assertEqual(error.exception.status, status)
