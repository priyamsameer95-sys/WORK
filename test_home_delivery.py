"""Offline regression tests for the hosted home shell and static catalog entries."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import unittest

from catalog_http import dispatch
from catalog_records import Catalog, part_asset
from discovery_pages import home
from publish import publish_home, with_browse_entries

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT/'vercel.json').read_text())


class DeliveryTests(unittest.TestCase):
    def test_home(self):
        source = (ROOT/'index.html').read_text().split('<script id="packed"', 1)[0]
        files = dict(publish_home(home(source), '</body></html>', b'preview', b'search'))
        doc = files.pop('index.html').decode()
        self.assertNotIn('<script defer src=', doc)
        self.assertEqual(doc.count('data-preview="/records/ui/'), 1)
        self.assertEqual(doc.count('data-search="/records/ui/'), 1)
        self.assertEqual(doc.count('id="searchBoot"'), 1)
        self.assertEqual(doc.count('rel="canonical" href="https://commonindices.com/"'), 1)
        self.assertEqual(doc.count('href="/directory/guides#compare"'), 2)
        self.assertEqual(doc.count('href="/contribute"'), 3)
        self.assertNotIn("Suggest%20an%20index", doc)
        self.assertIn('data-catalog-actions', doc)
        footer = doc.split('<footer class="home-footer">')[1].split('</footer>')[0]
        for path in ('/items', '/directory/guides', '/directory'):
            self.assertIn('href="' + path + '"', footer)
        css = next(data.decode() for name, data in files.items() if name.endswith('.css'))
        for path, body in files.items():
            self.assertTrue(path.startswith('records/ui/'))
            self.assertIn(hashlib.sha256(body).hexdigest()[:20], path)
            self.assertIn('/'+path, css if path.endswith('.woff2') else doc)
        self.assertNotIn('url("fonts/', css)
        rule = next(r for r in CONFIG['headers'] if r['source']=='/records/(.*)')
        self.assertTrue(any(h['key']=='Cache-Control' and 'immutable' in h['value'] for h in rule['headers']))

    def test_browse_matches_function(self):
        row = dict(title='Example', canonicalUrl='https://commonindices.com/record/api/example')
        files = {'catalog/index.json': b'{"counts":{"apis":1,"datasets":1}}',
                 part_asset('api',1): json.dumps({'records':[row]}).encode(),
                 part_asset('dataset',1): gzip.compress(json.dumps(dict(row, canonicalUrl=
                    'https://commonindices.com/record/dataset/example')).encode())}
        static = dict(with_browse_entries(files.items()))
        for path in ['/browse','/browse/api/1','/browse/dataset/1']:
            rule = next(r for r in CONFIG['rewrites'] if re.fullmatch(re.sub(r':\w+', '[^/]+', r['source']), path))
            status, _, body = dispatch(Catalog(files.__getitem__),path)
            self.assertEqual(status,200)
            self.assertEqual(static[rule['destination'][1:]],body)
        self.assertTrue(any(r['source']=='/browse/:kind/:page' and r['destination'].startswith('/api/catalog?')
                            for r in CONFIG['rewrites']))
