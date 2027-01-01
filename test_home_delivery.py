"""Offline regression tests for the hosted home shell and static catalog entries."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from ci_analytics import instrument
from catalog_http import dispatch
from catalog_records import Catalog, part_asset
from discovery_pages import home
from platform_edition import render_platform
from publish import publish_home, shared_fonts, with_browse_entries
from hosted_search import PAGE_SIZE, detail_blocks, hosted_client, worker_source

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT/'vercel.json').read_text())


class DeliveryTests(unittest.TestCase):
    def test_static_caches_never_match_sessions_or_private_pages(self):
        rules = [r['source'] for r in CONFIG['headers'] if any(
            h['key']=='Cache-Control' and 'public' in h['value'] for h in r['headers'])]
        for path in ['/contribute', '/contribute/history', '/contribute/mine', '/contribute/contact',
                     '/contribute/check', '/contribute/listings', '/auth/v1/client', '/api/contribute']:
            self.assertFalse(any(re.fullmatch(rule, path) for rule in rules), path)
        for path in ['/', '/records/lookup/example.bin', '/directory/guides', '/browse',
                     '/comparison.js', '/contribute/style.css', '/directory.css']:
            self.assertTrue(any(re.fullmatch(rule, path) for rule in rules), path)

    def test_common_fonts_reuse_the_home_cache(self):
        font = ROOT/'fonts/inter.woff2'
        digest = hashlib.sha256(font.read_bytes()).hexdigest()[:20]
        for name in ('directory.css', 'contributions/style.css'):
            text = shared_fonts((ROOT/name).read_text()).decode()
            self.assertIn('/records/ui/inter-' + digest + '.woff2', text)
            self.assertNotIn('/fonts/', text)

    def test_hosted_detail_order_and_integrity(self):
        rows = [[i, "जल"] for i in range(PAGE_SIZE*2+1)]
        def page(block):
            return b'"'+base64.b64encode(gzip.compress(json.dumps(block).encode()))+b'",\n'
        with TemporaryDirectory() as tmp:
            data = Path(tmp)/'rows.js'
            data.write_bytes(page(rows[:96])+page(rows[96:]))
            blocks = list(detail_blocks(data, len(rows)))
            self.assertEqual(len(blocks), 3)
            result = []
            for name, body in blocks:
                self.assertEqual(name, 'records/'+hashlib.sha256(body).hexdigest()+'.txt')
                result.extend(json.loads(gzip.decompress(base64.b64decode(body))))
            self.assertEqual(result, rows)
            with self.assertRaises(ValueError):
                list(detail_blocks(data, len(rows)+1))

    def test_online_client_retains_recovery_and_exact_id_paths(self):
        source = (ROOT/'index.html').read_text().split('<script src="/preview.js"></script><script>')[1]
        client = hosted_client(source, ['a'*64]).decode()
        self.assertLess(client.index('await publishedDataset('), client.index('await hostedDatasets.lookup('))
        self.assertLess(client.index('await hostedDatasets.lookup('), client.index('allSettled([coreLookup('))
        self.assertIn('const {ids} = await datasetLookup(lookup(term))', client)
        self.assertIn('small||(await cache.get(cacheKey))', client)
        self.assertNotIn('Uint32Array.from({length:n}', client)
        worker = worker_source(source, '{}')
        self.assertIn(b'function datasetTerms(', worker)
        self.assertIn(b'function prepare(', worker)
        self.assertNotIn(b'/api/v2/search', worker)

    def test_home(self):
        source = (ROOT/'index.html').read_text().split('<script id="packed"', 1)[0]
        files = dict(publish_home(home(source), '</body></html>', b'preview', b'search'))
        doc = files.pop('index.html').decode()
        self.assertNotIn('<script defer src=', doc)
        self.assertEqual(doc.count('data-preview="/records/ui/'), 1)
        self.assertEqual(doc.count('data-search="/records/ui/'), 1)
        self.assertEqual(doc.count('id="searchBoot"'), 1)
        self.assertEqual(doc.count('rel="canonical" href="https://commonindices.com/"'), 1)
        self.assertEqual(doc.count('href="/directory/guides#compare"'), 1)
        initial = doc.split('<nav class="home-nav"', 1)[1].split('</nav>', 1)[0]
        self.assertIn('href="/contribute"', initial)
        self.assertNotIn('Compare', initial)
        tools = doc.split('<nav class="result-tools"', 1)[1].split('</nav>', 1)[0]
        self.assertIn('href="/directory/guides#compare"', tools)
        self.assertEqual(doc.count('href="/contribute"'), 3)
        self.assertNotIn("Suggest%20an%20index", doc)
        self.assertIn('data-catalog-actions', doc)
        footer = doc.split('<footer class="home-footer">')[1].split('</footer>')[0]
        for path in ('/items', '/directory/guides', '/directory', '/directory/guides#compare'):
            self.assertNotIn('href="' + path + '"', footer)
        for path in ('/contribute/terms', '/contribute/notice'):
            self.assertIn('href="' + path + '"', footer)
        self.assertNotIn('data-home-panel="privacy"', footer)
        for title in ('About', 'Index coverage', 'Terms &amp; Conditions', 'Privacy Policy'):
            self.assertIn(title, footer)
        css = next(data.decode() for name, data in files.items() if name.endswith('.css'))
        for path, body in files.items():
            self.assertTrue(path.startswith('records/ui/'))
            self.assertIn(hashlib.sha256(body).hexdigest()[:20], path)
            self.assertIn('/'+path, css if path.endswith('.woff2') else doc)
        self.assertNotIn('url("fonts/', css)
        rule = next(r for r in CONFIG['headers'] if r['source']=='/records/(.*)')
        self.assertTrue(any(h['key']=='Cache-Control' and 'immutable' in h['value'] for h in rule['headers']))

    def test_search_bootstrap_precedes_css_and_keeps_home_demand_driven(self):
        source = (ROOT/'index.html').read_text().split('<script id="packed"', 1)[0]
        critical = dict(metadata='a'*32, rows=['b'*32], labels='c'*32)
        files = dict(publish_home(home(source), '</body></html>', b'preview', b'search',
                                  'records/ui/datasets-test.js', critical))
        doc = files['index.html'].decode()
        self.assertNotIn('__START_FILES__', doc)
        self.assertNotIn('src="/records/ui/search-', doc)
        self.assertNotIn('src="/records/ui/preview-', doc)
        self.assertEqual(doc.count('const hostedDatasets ='), 1)
        self.assertLess(doc.index('const firstLoad ='), doc.index('rel="stylesheet"'))
        self.assertIn('data-worker="/records/ui/datasets-test.js"', doc)
        self.assertIn('.field-key{font-family:ui-monospace,monospace}', doc)
        for asset in ('preview','search'):
            self.assertEqual(doc.count('/records/ui/'+asset+'-'+hashlib.sha256(asset.encode()).hexdigest()[:20]+'.js'),2)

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
            # Mirror both publication passes before comparing the full HTTP response.
            name = rule['destination'][1:]
            published = render_platform(name, instrument(static[name]))
            self.assertEqual(published, body)
            self.assertEqual(body.count(b'href="/platform.css"'), 1)
            self.assertEqual(body.count(b'src="/ci-analytics.js"'), 1)
        self.assertTrue(any(r['source']=='/browse/:kind/:page' and r['destination'].startswith('/api/catalog?')
                            for r in CONFIG['rewrites']))
