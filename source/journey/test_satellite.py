"""Regression checks against the released catalog. No network requests or rebuild."""

import hashlib
import json
import subprocess
import unittest
from urllib.parse import parse_qs, urlsplit

import satellite
from card_parts import catalog, dest, here
from merge import merge


# Existing bookmarks and newly published deep links must continue to resolve.
APIS = {'api-0071': 70, 'api-0136': 135, 'api-0285': 284, 'api-0348': 347,
        'sat-ornl': 4652, 'sat-firms': 4653, 'sat-earth-search': 4654, 'sat-dea-water': 4655}
SLUGS = """ndvi et lst land carbon south-asia europe anz s2 worldcover water history fractions
           sentinel-1-grd sentinel-2-l2a 3simg_l2b_hem 3simg_l2b_cmk 3simg_l2b_lst""".split()
DATA = {'sat-' + key: i for i, key in enumerate(SLUGS, 210024)}
QUERIES = {
    'satellite': ('sat-ornl', 'sat-ndvi'),
    'MODIS': ('sat-ornl', 'sat-et'),
    'NDVI': ('sat-ornl', 'sat-ndvi'),
    'NDVI Patna': ('sat-ornl', 'sat-ndvi'),
    'INSAT rainfall': ('api-0071', 'sat-3simg_l2b_hem'),
    'Sentinel': ('sat-earth-search', 'sat-s2'),
    'Sentinel-1': ('api-0136', 'sat-sentinel-1-grd'),
    'FIRMS': ('sat-firms', 'sat-europe'),
    'WorldCover': (None, 'sat-worldcover'),
    'Australia Landsat': ('api-0348', 'sat-fractions'),
    'उपग्रह': ('sat-ornl', 'sat-ndvi'),
    'वनस्पति': ('sat-ornl', None),
    'उपग्रह आग': ('sat-firms', None),
    'satellite no key': ('sat-earth-search', 'sat-s2'),
}


def browser_records(shell, pack):
    # Exercise the generated query parser, both Rust WASM indexes, and actual
    # srec/drec readers. Keep the large payload on stdin, off the command line.
    controller = (dest / 'preview.js').read_text()
    parts = [controller[controller.index('const cardIndex='):controller.index('// This inspection view')],
             shell[shell.index('function bytes('):shell.index('const el =')]]
    queries = list(QUERIES) + [row['code'] for row in satellite.datasets]
    runner = """
    (async () => {
      head = await unpack('head');
      cat = await unpack('cats');
      byID = new Map(head.map(([id],i) => [id,i]));
      indexer = await engine(packed.engine,packed.services,0);
      const records = await engine(packed.engine,packed.datasets,1);
      const results = {};
      for (const query of queries) {
        const r = lookup(query);
        results[query] = [Array.from(r.ids, i => head[i][0]), Array.from(records(r.query,r.flags))];
      }
      console.log(JSON.stringify({results, apis:await Promise.all(apiIDs.map(srec)),
                                  data:await Promise.all(dataIDs.map(drec))}));
    })().catch(error => { console.error(error); process.exit(1); });
    """
    payload = dict(packed=pack, queries=queries, apiIDs=list(APIS.values()), dataIDs=list(DATA.values()))
    script = 'const {packed,queries,apiIDs,dataIDs}=' + json.dumps(payload) + ';\n'
    result = subprocess.run(['node', '-'], input=(script + '\n'.join(parts) + runner).encode(),
                            check=True, stdout=subprocess.PIPE)
    return json.loads(result.stdout)


class SatelliteRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shell = (dest / 'index.html').read_text()
        cls.pack = catalog()
        output = browser_records(cls.shell, cls.pack)
        cls.results = output['results']
        cls.apis = dict(zip(APIS, output['apis']))
        cls.data = dict(zip(DATA, output['data']))

    def test_stable_ids_and_links_in_both_directions(self):
        self.assertEqual([r['service_id'] for r in self.apis.values()], list(APIS))
        for key, r in self.data.items():
            self.assertEqual(r['key'], key)
            self.assertEqual(r['datasetID'], DATA[key])
            self.assertEqual(self.results[r['code']][1], [DATA[key]])
            self.assertTrue(r['format'] and r['docs_url'])
            related = [APIS[sid] for sid, api in self.apis.items() if key in api.get('products', [])]
            self.assertEqual(related, r['linked'], key)
            self.assertEqual(len(related), 0 if key == 'sat-worldcover' else 1)
        repeat = merge(self.pack, satellite.services[::-1], satellite.datasets[::-1])
        self.assertFalse([k for k in set(self.pack) | set(repeat) if self.pack.get(k) != repeat.get(k)])

    def test_pdf_links_reach_details(self):
        report = json.loads((dest / 'report.json').read_text())['satellite']
        self.assertEqual(report['source_sha256'], satellite.sha256)
        # Freeze all 40 ordered annotations, including repeated examples.
        links = [satellite.links[i] for i in range(1, 41)]
        checksum = hashlib.sha256(json.dumps(links, separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(checksum, 'd0badb29fe479c0bea5798c8724b4be59905183349468be6c116f5677c1aa251')
        self.assertEqual(len(set(links)), 31)
        reached = set()
        for record in [*self.apis.values(), *self.data.values()]:
            reached.update(record.get(field) for field in ('url', 'docs_url', 'source_url'))
            for item in record.get('resources', []):
                self.assertTrue(item['label'].strip())
                reached.add(item['url'])
        self.assertFalse(set(links) - reached)

    def test_rust_search(self):
        for query, (sid, key) in QUERIES.items():
            with self.subTest(query=query):
                apis, data = self.results[query]
                if sid:
                    self.assertIn(sid, apis[:8])
                if key:
                    self.assertIn(DATA[key], data)
        self.assertEqual(self.results['satellite'][0][0], 'sat-ornl')
        self.assertTrue(set(APIS) <= set(self.results['satellite'][0]))
        self.assertTrue(set(DATA.values()) <= set(self.results['satellite'][1]))
        apis, data = self.results['satellite no key']
        self.assertNotIn('api-0071', apis)
        self.assertNotIn('api-0285', apis)
        self.assertNotIn(DATA['sat-3simg_l2b_hem'], data)
        self.assertNotIn(DATA['sat-worldcover'], data)

    def test_saved_examples_and_advertised_fields(self):
        routes = json.loads((dest / 'routes.json').read_text())
        saved, _ = json.JSONDecoder().raw_decode(self.shell.split(', examples=', 1)[1])
        self.assertEqual(set(routes) & set(APIS), set(satellite.play) | {'sat-firms'})
        self.assertEqual(routes['sat-firms'],[satellite.links[i] for i in (5,6,7)])
        self.assertTrue(set(routes['sat-firms']).isdisjoint(saved))
        self.assertEqual(set(saved) & set(satellite.links.values()),
                         {satellite.links[i] for i in (1, 2, 3, 9, 15, 17, 19, 20, 30)})
        for sid, entries in satellite.play.items():
            api = self.apis[sid]
            self.assertEqual((api['method'], api['access']), ('GET', 'No key'))
            self.assertEqual(routes[sid], [satellite.links[i] for i, _ in entries])
            for i, _ in entries:
                url = satellite.links[i]
                payload = json.loads((here / 'samples' / f'{i}.json').read_text())
                self.assertTrue(saved[url] == payload, f'Snapshot mismatch for link {i}')
                if sid == 'sat-ornl':
                    rows = payload['subset']
                    self.assertEqual(parse_qs(urlsplit(payload['header']).query), parse_qs(urlsplit(url).query))
                    bands = {r['band']: r['data'][0] for r in reversed(rows)}
                    if i == 3:
                        self.assertEqual(bands['ET_500m'], 136)
                    else:
                        self.assertEqual((bands['250m_16_days_NDVI'], bands['250m_16_days_pixel_reliability']),
                                         {1: (6141, 0), 30: (3329, 3), 2: (8944, 0)}[i])
                elif sid == 'api-0348':
                    rows = [item['bands'] for f in payload['features'] for item in f['properties']['data']]
                    self.assertEqual([rows[0][key] for key in ('pv_pc_50', 'npv_pc_50', 'bs_pc_50')],
                                     [44, 31, 25])
                else:
                    rows = [{**f, **f['properties']} for f in payload['features']]
                    if i == 15:
                        self.assertEqual(rows[0]['timeseries'], satellite.links[16])
                    else:
                        collection = parse_qs(urlsplit(url).query)['collections'][0]
                        self.assertEqual({r['collection'] for r in rows}, {collection})
                self.assertTrue(rows, i)
                for row in rows:
                    self.assertFalse(set(api['fields']) - row.keys(), i)


if __name__ == '__main__':
    unittest.main(verbosity=2)
