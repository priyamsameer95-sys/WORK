"""Offline checks of curated examples against the catalog and read-only request plans."""
import base64
import gzip
import json
import unittest
from urllib.parse import urlsplit

from card_parts import catalog, dest, here
from request_rules import render


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def unpack(value):
    return json.loads(gzip.decompress(base64.b64decode(value)))


class PilotContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guides = read(here / 'pilot_guides.json')
        cls.plans = read(dest / 'requests.json')
        cls.extension = read(dest / 'expansion.json')
        cls.extra = {r['id']: r for r in unpack(cls.extension['services'])}
        packed = catalog()
        cls.head = {row[0]: i for i, row in enumerate(unpack(packed['head']))}
        cls.core = {}
        cls.datasets = {}
        for key in cls.guides:
            if key.startswith('d:'):
                i = int(key[2:])
                cls.datasets[key] = unpack(packed['d' + str(i // 384)])[i % 384]
            elif key in cls.head:
                i = cls.head[key]
                cls.core[key] = unpack(packed['s' + str(i // 32)])[i % 32]

    def test_active_api_and_dataset_identity(self):
        self.assertEqual(len(self.guides), 12)
        self.assertEqual(len(self.datasets), 2)
        for key, guide in self.guides.items():
            with self.subTest(key=key):
                if key in self.datasets:
                    row = self.datasets[key]
                    self.assertNotIn(key[2:], self.extension['suppressed']['d'])
                    self.assertEqual(guide['datasetId'], ':'.join(row[:2]))
                    self.assertEqual(guide['title'], row[2])
                    self.assertEqual(guide['source'], row[11])
                    self.assertEqual(guide['sample']['request'], row[10])
                elif key in self.core:
                    self.assertNotIn(str(self.head[key]), self.extension['suppressed']['s'])
                    self.assertEqual(self.core[key]['service_id'], key)
                else:
                    self.assertEqual(guide['title'], self.extra[key]['name'])
                    self.assertEqual(guide['source'], self.extra[key]['docs'])

    def test_tasks_are_actionable_and_unique(self):
        aliases = {}
        for key, guide in self.guides.items():
            with self.subTest(key=key):
                for field in ('title','provider','coverage','audience','outcome','next','action','caveat'):
                    self.assertTrue(guide[field].strip(), field)
                self.assertEqual(urlsplit(guide['source']).scheme, 'https')
                tasks = guide['tasks']
                self.assertGreaterEqual(len(tasks), 2)
                self.assertEqual(guide['next'], tasks[0]['next'])
                self.assertEqual(len(tasks), len({t['key'] for t in tasks}))
                for task in tasks:
                    for field in ('key','name','benefit','next'):
                        self.assertTrue(task[field].strip(), field)
                    self.assertGreaterEqual(len(task['aliases']), 2)
                    for term in task['aliases']:
                        phrase = term.strip().casefold()
                        self.assertTrue(phrase)
                        self.assertNotIn(phrase, aliases, term)
                        aliases[phrase] = key, task['key']
                    if key in self.plans:
                        preset = task['preset']
                        self.assertIs(type(preset), int)
                        self.assertGreaterEqual(preset, 0)
                        self.assertLess(preset, len(self.plans[key]))
                    else:
                        self.assertIsNone(task['preset'])
        for term, key in [('github profile card','community-1963'),
                          ('compare crop prices in maharashtra','api-0034'),
                          ('पानी','water-001'),('food prices','in-reclaim-cpi'),
                          ('मौसम','community-0'),('air quality maharashtra','in-public-india-air-quality')]:
            self.assertEqual(aliases[term][0], key)

    def test_saved_examples_link_to_the_correct_operation(self):
        for key, guide in self.guides.items():
            with self.subTest(key=key):
                if key == 'community-1963':
                    live = self.plans[key]
                    saved = read(here/'readme_stats_samples.json')['cards']
                    for t in guide['tasks']:
                        url = live[t['preset']]['url']
                        self.assertIn(url, saved)
                        self.assertEqual(urlsplit(url).path, {'profile':'/api','pin':'/api/pin/',
                                                              'languages':'/api/top-langs/'}[t['key']])
                    continue
                sample = guide['sample']
                self.assertTrue(sample['observed'])
                self.assertTrue(sample['caption'])
                self.assertEqual(urlsplit(sample['source']).scheme, 'https')
                if key in self.plans:
                    preset = guide['tasks'][0]['preset']
                    self.assertEqual(sample['request'], self.plans[key][preset]['url'])
                if sample['kind'] == 'number':
                    float(sample['value'])
                else:
                    self.assertIn(sample['kind'], ('table','fields'))
                    self.assertTrue(sample['rows'])
                    self.assertTrue(all(len(r)==len(sample['columns']) for r in sample['rows']))

    def test_task_samples_agree_with_rendered_request_and_outputs(self):
        for key, guide in self.guides.items():
            if key not in self.plans or key=='community-1963':
                continue
            for task in guide['tasks']:
                with self.subTest(key=key,task=task['key']):
                    plan = self.plans[key][task['preset']]
                    url = render(plan, task.get('params', {}))
                    sample = task.get('sample', guide['sample'])
                    self.assertEqual(sample['request'], url)
                    if 'sample' in task:
                        self.assertEqual(sample['kind'], 'table')
                        self.assertEqual(sample['source'], url)
                        for field in ('caption','captured','observed'):
                            self.assertTrue(sample[field])
                        self.assertTrue(sample['rows'])
                        self.assertTrue(all(len(r)==len(sample['columns']) for r in sample['rows']))
        rain = self.guides['community-0']['tasks'][1]['sample']
        self.assertIn('Mumbai', rain['caption'])
        self.assertEqual(rain['columns'][1], 'Precipitation')
        self.assertTrue(all(row[1].endswith(' mm') for row in rain['rows']))
        week = self.guides['community-8']['tasks'][1]['sample']
        self.assertIn('Weekly', week['caption'])
        self.assertEqual(week['columns'], ['UTC','Location','Magnitude'])
        season = self.guides['water-001']['tasks'][1]['sample']
        self.assertIn('limit=10', season['request'])
        self.assertEqual([row[0].split('-')[1] for row in season['rows']], ['01'] * 3)
        markers = self.guides['in-public-india-air-quality']['tasks'][1]['sample']
        stations = self.guides['in-public-india-air-quality']['sample']['rows']
        self.assertEqual([row[0] for row in markers['rows']], [row[0] for row in stations])
        for _,lat,lon in markers['rows']:
            self.assertTrue(-90 <= float(lat) <= 90 and -180 <= float(lon) <= 180)

    def test_task_parameters_select_the_promised_output(self):
        for key, guide in self.guides.items():
            if key in self.plans:
                for task in guide['tasks']:
                    with self.subTest(key=key,task=task['key']):
                        p = self.plans[key][task['preset']]
                        url = render(p, task.get('params', {}))
                        if task['key'] == 'rain':
                            self.assertEqual(p['label'], 'Mumbai')
                            self.assertIn('hourly=precipitation', url)
                        if task['key'] == 'timeline':
                            self.assertTrue(url.endswith('/significant_week.geojson'))

    def test_gated_and_metadata_only_cases_remain_explicit(self):
        ag = self.guides['api-0034']
        self.assertNotIn('api-0034', self.plans)
        self.assertIn('key', ag['caveat'])
        self.assertNotIn('request', ag['sample'])
        self.assertEqual(ag['sample']['kind'], 'fields')
        for task in ag['tasks']:
            for row in task.get('sample',ag['sample'])['rows']:
                self.assertIn(row[0], self.core['api-0034']['fields'])
        cloud = self.guides['d:210040']
        self.assertEqual(self.datasets['d:210040'][7], 'No key for index')
        self.assertIn('credentials', cloud['caveat'])
        item = read(here/'samples/24.json')['entries'][0]
        self.assertEqual(item['searchLink'], cloud['sample']['source'])
        self.assertEqual(item['id'], cloud['sample']['rows'][0][0])

    def test_retail_rice_price_sample_matches_product_and_reporting_centres(self):
        guide = self.guides['in-reclaim-cpi']
        compare, centre = guide['tasks']
        self.assertEqual((compare['key'], compare['preset']), ('compare', 1))
        self.assertEqual((centre['key'], centre['preset']), ('centre', 0))
        self.assertIn('food prices', compare['aliases'])
        self.assertIn('price collection centres', centre['aliases'])
        sample = guide['sample']
        metadata = centre['sample']
        self.assertEqual(sample['metadataSource'], 'https://cpi.reclaimchennai.city/api/meta')
        self.assertEqual(metadata['request'], sample['metadataSource'])
        self.assertEqual(metadata['commodity'], ['Rice', '1 kg', sample['commodityId']])
        self.assertEqual(metadata['rows'][0], ['Mumbai',sample['centreIds'][0]])
        self.assertEqual(sample['source'], sample['request'])
        self.assertEqual(sample['request'], 'https://cpi.reclaimchennai.city/api/map?date=2025-07-15')
        self.assertEqual(sample['observed'], '2025-07-15')
        self.assertEqual(sample['commodityId'], '1')
        self.assertEqual(len(sample['centreIds']), 6)
        self.assertEqual(len(sample['rows']), 6)
        # Check the actual centre IDs from /meta and the rice prices at /map on this date.
        self.assertEqual(dict(zip(sample['centreIds'], sample['rows'])), {
            '383': ['Mumbai','₹42'], '443': ['Pune','₹39'], '143': ['Delhi','₹40'],
            '118': ['Chennai','₹60'], '74': ['Bengaluru','₹46'], '2': ['Adilabad','₹55']
        })

    def test_groundwater_does_not_conflate_zero_and_missing(self):
        level = self.guides['water-001']['sample']
        raw = self.core['water-001']
        self.assertEqual(raw['url'], level['request'])
        self.assertIn('limit=1',level['request'])
        reading = raw['example']['result']['records'][0]
        self.assertEqual(reading['Groundwater Level Quarterly Manual (meter)'], level['value'])
        self.assertTrue(reading['Data Acquisition Time'].startswith(level['observed']))
        water = self.guides['water-004']['sample']
        source = read(here/'Maharashtra.json')
        self.assertEqual(source['url'], water['request'])
        expected = [[r[k] if r[k] is not None else 'Missing' for k in water['columns']]
                    for r in source['data']['result']['records']]
        self.assertEqual(expected, water['rows'])

    def test_vegetation_sample_excludes_unreliable_pixels(self):
        sample = self.guides['d:210024']['sample']
        raw = read(here/'samples/1.json')['subset']
        ndvi = [v['data'][0] for v in raw if v['band']=='250m_16_days_NDVI']
        flags = [v['data'][0] for v in raw if v['band']=='250m_16_days_pixel_reliability']
        for i, row in enumerate(sample['rows']):
            expected = f'{ndvi[i] / 10000:.4f}' if flags[i] == 0 else 'Excluded'
            self.assertEqual(row[2], expected)


if __name__ == '__main__':
    unittest.main()
