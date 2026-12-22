"""No network or browsing data is needed to verify the shipped worldwide ranking."""
import base64
import gzip
import json
import unittest
from pathlib import Path

from card_parts import catalog, dest
from github_signals import batches, projects, select
from popularity import add, build_popularity


class PublicSignalsTests(unittest.TestCase):
    def test_exact_repositories(self):
        names = {v.lower() for v in projects().values()}
        self.assertNotIn("public-apis/public-apis", names)
        self.assertNotIn("alphagov/frontend", names)
        for batch in batches(names):
            self.assertLessEqual(len(batch), 250)
            self.assertLessEqual(len(batch.split()), 10)
        row = dict(full_name="Open-Meteo/open-meteo", id=1,
                   stargazers_count=15, archived=False, fork=False)
        self.assertEqual(select(row, names)['stars'], 15)
        for key in ("fork", "archived", "disabled", "private"):
            self.assertIsNone(select({**row,key:True}, names))
        self.assertIsNone(select({**row,'full_name':'unrelated/open-meteo'}, names))

    def test_missing_and_invalid_measurements(self):
        result = {}
        def insert(n, url='https://github.com/test/project'):
            add(result, 's0', 'stars', n, 'project', url, '2025-01-02')
        insert(None)
        insert(0)
        self.assertFalse(result)
        for value in (-1, 1.1, '9', False):
            with self.assertRaises(ValueError):
                insert(value)
        with self.assertRaises(ValueError):
            insert(3, 'https://github.com.example.com')
        insert(33)
        with self.assertRaises(ValueError):
            insert(34)

    def test_published_measurements(self):
        data = catalog()
        head = json.loads(gzip.decompress(base64.b64decode(data['head'])))
        signals, totals = build_popularity(data, head)
        report = json.loads((dest/'report.json').read_text())
        self.assertEqual(totals, report['popularity'])
        controller = (dest/'preview.js').read_text()
        self.assertEqual(signals, json.loads(controller.split("const cardIndex=",1)[1].split(";\n",1)[0])['popularity'])
        self.assertEqual(len(signals),totals['apis']+totals['datasets'])
        self.assertGreater(totals['apis'], 900)
        self.assertGreater(totals['datasets'], 300)
        for k, entry in signals.items():
            self.assertRegex(k,r'^[sd]\d+$')
            self.assertTrue(entry)
            for row in entry.values():
                self.assertGreater(row['n'],0)
                self.assertTrue(row['url'].startswith('https://'))
        for file in ('index.html','preview.js','Common-Indices-MVP.html'):
            shipped = (dest/file).read_text()
            for old in ('recordOpen(', 'common-indices.opened.', 'Popular on this browser', 'mostOpened('):
                self.assertFalse(old in shipped, f'Rebuild {file} to remove {old}')
        self.assertNotIn('localStorage',Path(__file__).with_name('popularity.js').read_text())
