"""Offline change detection, atomicity and change-list safety checks."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scale_diff import ChangeIndex, iter_changes


class CatalogChanges(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "my catalog #1.sqlite"
        self.a = ("api", "same", "https://example.org/api", "first")
        self.b = ("dataset", "same", "https://example.org/dataset", b"second")
        self.c = ("dataset", "third", "https://example.org/third", "third")
        self.d = ("api", "fourth", "https://example.org/fourth", b"new")

    def run_snapshot(self, *rows):
        with ChangeIndex(self.path) as index:
            for row in rows:
                index.add(*row)
            return index.finish()

    def test_baseline_then_reordering_do_not_queue_work(self):
        with ChangeIndex(self.path) as index:
            self.assertTrue(index.baseline)
            index.add(*self.a)
            index.add(*self.b)
            self.assertEqual(index.finish(), dict(added=2, changed=0, unchanged=0, removed=0))
        self.assertEqual(list(iter_changes(self.path)), [])
        with ChangeIndex(self.path) as index:
            self.assertFalse(index.baseline)
            index.add(*self.b)
            index.add(*self.a[:3], b"first")
            self.assertEqual(index.finish(), dict(added=0, changed=0, unchanged=2, removed=0))
        self.assertEqual(list(iter_changes(self.path)), [])

    def test_content_url_addition_and_removal(self):
        self.run_snapshot(self.a, self.b, self.c)
        moved = self.a[:2] + ("https://example.org/promoted", self.a[3])
        edited = self.b[:3] + (b"revised",)
        self.assertEqual(self.run_snapshot(edited, self.d, moved),
                         dict(added=1, changed=2, unchanged=0, removed=1))
        rows = list(iter_changes(self.path))
        self.assertEqual(rows, [
            dict(kind="api", id="fourth", url=self.d[2], previous_url=None, change="added"),
            dict(kind="api", id="same", url=moved[2], previous_url=self.a[2], change="changed"),
            dict(kind="dataset", id="same", url=edited[2], previous_url=self.b[2], change="changed"),
            dict(kind="dataset", id="third", url=self.c[2], previous_url=self.c[2], change="removed")
        ])
        self.assertEqual(list(iter_changes(self.path, limit=2)), rows[:2])
        self.assertEqual(list(iter_changes(self.path, limit=0)), [])
        self.assertEqual(self.run_snapshot(self.d, moved, edited)["unchanged"], 3)
        self.assertEqual(list(iter_changes(self.path)), [])

    def test_bad_run_preserves_last_success_and_delta(self):
        self.run_snapshot(self.a)
        self.run_snapshot(self.a, self.b)
        original = list(iter_changes(self.path))
        for row, message in [
                (self.c[:2] + self.d[2:], "Duplicate identity"),
                (self.d[:2] + self.c[2:], "Duplicate canonical URL"),
                (self.d[:3] + ("",), "nonempty")]:
            with self.subTest(row=row):
                with ChangeIndex(self.path) as index:
                    index.add(*self.c)
                    with self.assertRaisesRegex(ValueError, message):
                        index.add(*row)
                    with self.assertRaises(RuntimeError):
                        index.finish()
                self.assertEqual(list(iter_changes(self.path)), original)
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with ChangeIndex(self.path) as index:
                index.add(*self.c)
                self.assertEqual(list(iter_changes(self.path)), original)
                raise RuntimeError("interrupted")
        self.assertEqual(self.run_snapshot(self.a, self.b)["unchanged"], 2)

    def test_close_alone_never_commits_and_can_repeat(self):
        pending = ChangeIndex(self.path)
        pending.add(*self.a)
        pending.close()
        pending.close()
        with ChangeIndex(self.path) as index:
            self.assertTrue(index.baseline)
            index.add(*self.b)
            index.finish()
        self.assertEqual(list(iter_changes(self.path)), [])

    def test_read_only_reader_and_invalid_limits(self):
        with self.assertRaises(sqlite3.OperationalError):
            list(iter_changes(self.path))
        self.assertFalse(self.path.exists())
        self.run_snapshot(self.a)
        for limit in (-1, "2", True, 0.5):
            with self.assertRaises(ValueError):
                list(iter_changes(self.path, limit=limit))

    def test_unrelated_database_is_never_used(self):
        db = sqlite3.connect(self.path)
        try:
            db.execute("CREATE TABLE another_project (value TEXT)")
            with self.assertRaises(ValueError):
                ChangeIndex(self.path)
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(),
                             [("another_project",)])
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
