"""Offline checks for human-readable dataset pages and their machine-readable facts."""
from html import escape
import json
from pathlib import Path
import re
import unittest

from catalog_records import DATASET_TOPIC_HUBS, public_html
from discovery_pages import SITE, clip, slug


ROOT = Path(__file__).resolve().parent
HUBS = ROOT / 'dist/discovery/topics'
RECORD = dict(
    id='demo', title='Station observations', provider='Harbour Lab',
    kind='dataset', catalog='Coastal Archive', topic='Water',
    canonicalUrl=SITE + '/record/dataset/demo',
    metadataUrl=SITE + '/api/v2/records/dataset/demo',
    interactiveUrl=SITE + '/#view=d&id=12',
    source='https://example.org/observations', country='Australia',
    snapshot='2020-10-15', access='Check access'
)


class RecordContextTests(unittest.TestCase):
    def render(self, **changes):
        row = dict(RECORD, **changes)
        original = row.copy()
        body, redirect = public_html(row)
        self.assertIsNone(redirect)
        self.assertEqual(row, original)
        html = body.decode()
        self.assertIn(f'<link rel="canonical" href="{row["canonicalUrl"]}">', html)
        self.assertIn(f'href="{row["metadataUrl"]}"', html)
        self.assertIn(f'href="{row["source"]}"', html)
        raw = re.search(r'<script type="application/ld\+json">(.*?)</script>', html)[1]
        graph = {entry['@type']: entry for entry in json.loads(raw)['@graph']}
        summary = graph['Dataset']['description']
        self.assertEqual(graph['WebPage']['description'], summary)
        self.assertEqual(graph['Dataset']['isBasedOn'], row['source'])
        self.assertIn(f'<p class="summary" dir="auto">{escape(summary)}</p>', html)
        # Preserve the existing search/social snippet even when the visible
        # answer and JSON-LD can provide richer context.
        snippet = row.get('description')
        if not snippet:
            snippet = f'Dataset from {row["provider"]}'
            if row.get("catalog") and row["catalog"] != row["provider"]:
                snippet += f' in {row["catalog"]}'
            snippet += "."
            if row.get("identifier"):
                snippet += f' Source identifier {row["identifier"]}.'
        short = escape(clip(snippet, 185))
        for tag in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
            self.assertIn(f'{tag} content="{short}"', html)
        return html, summary

    def test_published_topic_vocabulary(self):
        report = json.loads((ROOT / 'report.json').read_bytes())
        topics = [t['label'] for t in report['topics'].values()]
        self.assertEqual(DATASET_TOPIC_HUBS, {slug(label) for label in topics})
        for topic in topics:
            with self.subTest(topic=topic):
                html, _ = self.render(topic=topic)
                self.assertIn(f'href="/directory/topics/{slug(topic)}"', html)

    @unittest.skipUnless(HUBS.is_dir(), 'Validate built targets when the release is available')
    def test_all_topic_links_resolve_to_built_canonical_pages(self):
        for topic in DATASET_TOPIC_HUBS:
            path = HUBS / (topic + '.html')
            self.assertTrue(path.is_file(), path)
            self.assertIn(f'rel="canonical" href="{SITE}/directory/topics/{topic}"',
                          path.read_text(encoding='utf-8'))

    def test_absent_or_unknown_topic_and_sparse_metadata(self):
        for topic in ('', 'Undocumented subject'):
            html, text = self.render(topic=topic)
            self.assertNotIn('href="/directory/topics/', html)
            self.assertIn(RECORD['title'], text)
            self.assertIn(RECORD['provider'], text)
            self.assertIn(RECORD['catalog'], text)
            for unsupported in ('Australia', '2020', 'free', 'download', 'keyless'):
                self.assertNotIn(unsupported, text)
            self.assertIn('Check with the provider', html)

    def test_existing_description_and_canonical_redirect(self):
        supplied = 'Water quality series from river gauges, with daily station observations.'
        _, text = self.render(description=supplied, format='CSV')
        self.assertEqual(text, supplied)
        url = '/directory/datasets/demo'
        self.assertEqual(public_html(dict(RECORD, canonicalUrl=SITE + url)), (None, url))

    def test_format_and_record_specific_details(self):
        _, text = self.render(format='CSV,JSON', task='time-series-forecasting')
        self.assertIn('CSV, JSON', text)
        self.assertIn('time series forecasting', text)
        self.assertIn('API key', self.render(access='API key for records')[1])
        self.assertIn('DOI 10.1234/abc', self.render(catalog_key='archive', identifier='10.1234/abc')[1])
        _, text = self.render(catalog_key='wb', identifier='12 / SAMPLE.ID')
        self.assertIn('indicator code SAMPLE.ID', text)

    def test_untrusted_record_text_stays_data(self):
        title = 'Sea & wind </script><script>demo</script>'
        html, text = self.render(title=title, provider='Harbour "A"', topic='Water')
        self.assertIn(title, text)
        self.assertNotIn('<script>demo</script>', html)


if __name__ == '__main__':
    unittest.main()
