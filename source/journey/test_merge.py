"""Offline checks for stable links and search records during imports."""
import json
import unittest

from merge import _raw, _store, merge


def snapshot():
    packed = {'engine': 'unchanged'}
    for key, value in [('head', []), ('cats', {}), ('services', b''), ('datasets', b'')]:
        _store(packed, key, value)
    return packed


def api(i):
    return dict(service_id=f'sat-{i}', service=f'Observation {i}', data='Land cover',
                publisher='Sample Observatory', area='Global', access='No key',
                keywords='satellite vegetation', method='GET', url=f'https://example.org/{i}')


def dataset(i):
    return dict(key=f'sat-series-{i}', code=f'OBS-{i}', service=f'Scene {i}', area='Global',
                publisher='Sample Observatory', access='No key', related_service_ids=['sat-0'],
                format='GeoJSON', keywords='satellite vegetation', topic='Earth observation')


class MergeTest(unittest.TestCase):
    def test_append_patch_and_replay_across_page_boundaries(self):
        base = merge(snapshot(), [api(i) for i in range(32)], [dataset(i) for i in range(384)])
        services = [api(32), dict(service_id='sat-0', keywords='Patna पटना NDVI', access='Mixed')]
        data = [dataset(384), dict(dataset(2), access='No key for index')]
        merged = merge(base, services, data)
        self.assertEqual(merged, merge(merged, services[::-1], data[::-1]))
        self.assertEqual(merged['engine'], 'unchanged')
        self.assertNotIn('s1', base)
        self.assertNotIn('d1', base)
        self.assertEqual(json.loads(_raw(merged, 's0'))[0]['url'], api(0)['url'])
        self.assertEqual(json.loads(_raw(merged, 's1'))[0]['service_id'], 'sat-32')
        self.assertEqual(json.loads(_raw(merged, 'd1'))[0][1], 'OBS-384')
        cat = json.loads(_raw(merged, 'cats'))['sat-series-384']
        self.assertEqual(cat['format'], 'GeoJSON')
        self.assertEqual(cat['related_service_ids'], ['sat-0'])
        services = _raw(merged, 'services').decode().splitlines()
        datasets = _raw(merged, 'datasets').decode().splitlines()
        self.assertEqual((len(services), len(datasets)), (33, 385))
        self.assertTrue(all(len(line.split('\t')) == 7 for line in services + datasets))
        self.assertIn('satellite vegetation', services[0])
        self.assertIn('patna पटना ndvi', services[0])
        self.assertEqual(services[0].split('\t')[1], '0')
        self.assertEqual(datasets[2].split('\t')[1], '0')
        self.assertEqual(datasets[384].split('\t')[1], '1')

    def test_reject_duplicates_and_dangling_links(self):
        for apis, data in (([api(0), api(0)], []), ([api(0)], [dataset(0)] * 2), ([], [dataset(0)])):
            with self.assertRaises(ValueError):
                merge(snapshot(), apis, data)


if __name__ == '__main__':
    unittest.main()
