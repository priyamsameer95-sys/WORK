"""Offline checks for the reviewed India and Nordic intake and its released files."""
import csv
import gzip
import hashlib
import unittest
from collections import Counter, defaultdict, deque
from unittest.mock import patch
from urllib.parse import urlsplit

import public_sources as sources
from card_parts import dest
from expansion.export import decode
from pack_evidence import load_json, validate
from request_rules import Invalid, prepare_plan, render


# The workbooks number sources, not endpoints. Only rows that split into
# multiple services or reuse previous IDs need an explicit mapping here.
COUNTRIES = {
    'IN': ('India', 36), 'EU': ('Europe', 1), 'SE': ('Sweden', 11),
    'FI': ('Finland', 10), 'NO': ('Norway', 7), 'DK': ('Denmark', 8),
}
SPECIAL = {
    'DK-004': 'api-0121', 'DK-006': 'public-dk-006-1 public-dk-006-2',
    'DK-007': 'api-0119', 'EU-001': 'api-0089 api-0158',
    'FI-007': 'api-0166', 'FI-008': 'public-fi-008-1 public-fi-008-2', 'FI-009': 'api-0164',
    'IN-001': 'api-0064', 'IN-002': 'public-in-002-directory api-0084', 'IN-003': 'api-0073',
    'IN-005': 'community-6 in-ondc-mobility in-ondc-finance',
    'IN-007': 'community-1096', 'IN-009': 'api-0034', 'IN-010': 'api-0038 public-in-010-2',
    'IN-016': 'public-in-016-1 public-in-016-2 public-in-016-3',
    'IN-017': 'api-0083', 'IN-018': 'api-0057', 'IN-020': 'public-in-020-1 public-in-020-2',
    'IN-021': 'community-2473 api-0036', 'IN-022': 'public-in-022-1 api-0046',
    'IN-023': 'api-0077', 'IN-024': 'api-0003 api-0028',
    'IN-025': 'public-in-025-1 public-in-025-2 public-in-025-3',
    'IN-032': 'public-in-032-1 public-in-032-2', 'IN-036': 'public-in-036-1 public-in-036-2',
    'NO-004': 'world-v3-b00f1b9bf19e74', 'NO-005': 'public-no-005-1 public-no-005-2',
    'NO-006': 'api-0221', 'NO-007': 'api-0216',
    'SE-001': 'api-0319', 'SE-006': 'public-se-006-1 public-se-006-2', 'SE-009': 'api-0255',
    'SE-010': 'public-se-010-1 public-se-010-2',
}

# Deliberately independent of trials.json. Changing the set of callable
# providers requires reviewing their permissions, even when a sample exists.
APPROVED = set("""
    public-dk-002 api-0121 api-0119 api-0158 public-fi-006 api-0166 public-fi-008-2
    api-0164 public-fi-010 community-1096 public-in-010-2 community-2473 public-in-034
    public-no-005-1 api-0221 api-0319 public-se-003 public-se-005 public-se-007
    api-0255 public-se-010-1 public-se-010-2 public-se-011
""".split())


class PublicSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = sources.read()
        cls.cards = {r['id']: r for r in cls.items}
        cls.trials = load_json(sources.STORE / 'trials.json')
        cls.requests = load_json(dest / 'requests.json')
        cls.meta = load_json(dest / 'expansion.json')

    def test_review_tracks_actual_sources_and_limits(self):
        from public_report import edition
        entries,operations=edition()
        self.assertEqual(len(entries),93)
        self.assertEqual(len({(r['sheet'],r['row']) for r in entries}),73)
        self.assertEqual(len(operations),158)
        self.assertEqual([op['url_or_template'].split('/api/v11/')[-1] for op in operations if op['id']=='public-fi-008-1'],
                         ['ServiceChannel/type/{type}','ServiceChannel/{id}'])
        self.assertEqual({r['id'] for r in entries if r['browser_default_day']}, APPROVED)
        self.assertEqual(sum(bool(r['editable']) for r in entries),16)
        self.assertEqual(sum(r['evidence'].startswith('Documented') and r['key']=='IN-034' for r in operations),78)
        self.assertTrue(all(not r['browser_url'] for r in entries if r['http']==403))

    def test_every_workbook_row_maps_to_the_intended_records(self):
        groups = defaultdict(set)
        self.assertEqual(len(self.items), 93)
        self.assertEqual(len(self.cards), len(self.items))
        self.assertEqual(Counter(r['kind'] for r in self.items),
                         dict(api=58, dataset=6, restricted=13, portal=15, unresolved=1))
        for sid, r in self.cards.items():
            groups[r['key']].add(sid)
            self.assertEqual(r['country'], COUNTRIES[r['key'][:2]][0], sid)
            self.assertEqual(r['existing'], '' if sid.startswith('public-') else sid, sid)
        expected = {f'{cc}-{i:03}' for cc, (_, n) in COUNTRIES.items() for i in range(1, n + 1)}
        self.assertEqual(set(groups), expected)
        for key in expected:
            self.assertEqual(groups[key], set(SPECIAL.get(key, 'public-' + key.lower()).split()), key)

    def test_documentation_survives_validation_without_losing_operations(self):
        endpoints = []
        for sid, r in self.cards.items():
            with self.subTest(sid=sid):
                self.assertGreaterEqual(len({a.casefold() for a, b in r['concepts']}), 2)
                self.assertGreaterEqual(len({b.casefold() for a, b in r['concepts']}), 2)
                self.assertEqual(bool(r['operations']), r['kind'] == 'api')
                self.assertEqual(bool(r['endpoint']), r['kind'] == 'api')
                if r['kind'] != 'api':
                    self.assertNotIn(sid, self.requests)
                    continue
                endpoints.append(r['endpoint'])
                packed = validate(sources.doc(r), {'id': sid, 'documentation': r['url']})
                # OAI-PMH verbs may share one URL. Preserve every operation.
                def routes(record):
                    return [(op['method'], op['path']) for op in record['operations']]
                self.assertEqual(routes(packed), routes(r))
                self.assertEqual(len({op['title'] for op in r['operations']}), len(r['operations']))
                self.assertEqual(packed.get('sample'), r.get('sample'))
        self.assertEqual(len(endpoints), len(set(endpoints)))

    def test_loader_rejects_duplicate_unattributed_or_unsafe_records(self):
        for sid, changes in [
            ('api-0057', {'id': 'api-0034'}),
            ('api-0057', {'id': 'community-4'}),
            ('api-0057', {'operations': []}),
            ('api-0057', {'url': 'javascript:void(0)'}),
            ('api-0057', {'endpoint': 'https://user:pw@example.org/data'}),
            ('public-in-008', {'sampleSource': ''}),
            ('public-in-011', {'sample': {'synthetic': True}, 'sampleSource': 'https://example.org'}),
        ]:
            with self.subTest(sid=sid, changed=list(changes)):
                candidate = [{**r, **changes} if r['id'] == sid else r for r in self.items]
                with patch.object(sources, 'load_json', return_value=candidate):
                    with self.assertRaises(ValueError):
                        sources.read()

    def test_samples_and_restricted_services_do_not_enable_requests(self):
        self.assertEqual(set(self.trials), APPROVED)
        self.assertEqual(set(self.cards).intersection(self.requests), APPROVED)
        for sid, r in self.cards.items():
            check = r.get('check', {})
            if r.get('sample'):
                self.assertEqual(urlsplit(r['sampleSource']).scheme, 'https', sid)
            if r['kind'] in ('portal', 'restricted', 'unresolved'):
                self.assertFalse(r.get('sample') or r.get('checkedURL'), sid)
            if r.get('checkedURL'):
                self.assertTrue(check['valid'], sid)
                self.assertEqual(check['http'], 200, sid)
            if check.get('http') == 403:
                self.assertFalse(check['valid'], sid)
                self.assertNotIn(sid, self.trials)
                self.assertFalse(r.get('checkedURL'), sid)
        for sid in ('api-0003', 'api-0028', 'public-fi-001'):
            self.assertEqual(self.cards[sid]['check']['http'], 403)
            self.assertTrue(self.cards[sid]['sample'])
        self.assertEqual(self.cards['api-0077']['sample'], {'found': 864, 'total': 2021760})
        self.assertEqual(self.cards['api-0077']['sampleSource'], self.cards['api-0077']['url'])
        self.assertEqual(self.cards['public-in-025-1']['kind'], 'unresolved')
        self.assertEqual(self.cards['public-fi-002']['access'], 'OAuth 2.0 client credentials required')

    def test_only_reviewed_public_gets_reach_the_tester(self):
        for sid, trial in self.trials.items():
            with self.subTest(sid=sid):
                r = self.cards[sid]
                self.assertEqual((r['kind'], r['access'], r['operations'][0]['method']),
                                 ('api', 'No API key required', 'GET'))
                self.assertEqual(trial['url'], r['checkedURL'])
                self.assertEqual(trial['format'], r['check']['format'])
                self.assertIn(r['check']['access-control-allow-origin'], ('*', 'https://commonindices.com'))
                self.assertEqual(trial.get('method', 'GET'), 'GET')
                self.assertNotIn('body', trial)
                plan = prepare_plan(trial)
                published, = self.requests[sid]
                for key in ('url', 'fields', 'format'):
                    self.assertEqual(published[key], plan[key])
                self.assertEqual(render(published, {}), r['checkedURL'])
                with self.assertRaises(Invalid):
                    render(published, {'unknown_parameter': '1'})

    def test_indian_data_project_files_are_one_service_and_one_demo(self):
        card = self.cards['public-in-034']
        self.assertEqual({r['id'] for r in self.items if r['key'] == 'IN-034'}, {card['id']})
        files = {o['url'] for o in card['operations']}
        self.assertEqual(len(files), 80)
        for op in card['operations']:
            self.assertEqual(op['url'], 'https://indiandataproject.org' + op['path'])
            self.assertTrue(op['path'].startswith('/data/') and op['path'].endswith('.json'))
        self.assertIn(card['checkedURL'], files)
        self.assertEqual(self.trials[card['id']]['fields'], [])

    def test_export_uses_reviewed_names_fields_access_and_canonical_ids(self):
        with gzip.open(dest / 'Searchable-APIs.csv.gz', 'rt', encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        ids = {row['id'] for row in rows}
        self.assertEqual(len(ids), len(rows))
        self.assertFalse(ids.intersection(sources.MERGED))
        self.assertTrue(set(sources.MERGED.values()) <= ids)
        expected = {sid for sid, r in self.cards.items() if r['kind'] == 'api' or r['existing']}
        self.assertEqual(ids.intersection(self.cards), expected)
        for row in rows:
            sid = row['id']
            if sid in {'community-54', 'community-643', 'community-710', 'community-786',
                       'community-953', 'community-1181', 'community-1182', 'community-1297',
                       'community-2130'}:
                self.assertEqual(row['access'], 'Service unavailable', sid)
                self.assertEqual(row['source'], row['documentation'], sid)
                self.assertEqual(row['review'], 'Archived reference', sid)
                self.assertFalse(row['url_or_example'], sid)
                self.assertNotIn(sid, self.requests)
            if sid not in expected:
                continue
            r = self.cards[sid]
            with self.subTest(sid=sid):
                for field in ('title', 'provider', 'access', 'summary'):
                    self.assertEqual(row[field], r[field])
                self.assertEqual(row['documentation'], r['url'])
                self.assertEqual(row['url_or_example'], r.get('checkedURL') or r['endpoint'])
                self.assertEqual(row['review'] == 'Prepared public GET', sid in APPROVED)
                if r['kind'] == 'restricted':
                    self.assertEqual(row['review'], 'Access reference')
                    self.assertFalse(row['method'] or row['inputs'] or row['outputs'])
                if sid == 'api-0057':
                    outputs = set(row['outputs'].split(', '))
                    self.assertTrue({'pollutant_min', 'pollutant_max', 'pollutant_avg'} <= outputs)
                    self.assertFalse({'min_value', 'max_value', 'avg_value'} & outputs)

    def test_all_cited_pages_have_receipts_independent_of_execution(self):
        receipts=load_json(sources.STORE/'source-receipts.json')
        by_url={r['url']:r for r in receipts}
        self.assertEqual(len(receipts),len(by_url))
        for r in receipts:
            if r['result']=='fetched':
                self.assertRegex(r['sha256'],r'^[0-9a-f]{64}$')
                self.assertGreater(r['bytes'],0)
                self.assertTrue(r['content'])
            else:
                self.assertEqual((r['sha256'],r['bytes'],r['content']),('',0,''))
        for row in self.items:
            n=row['providerNote']
            self.assertIn(row['id'],by_url[n['source'].split('#')[0]]['ids'])
            self.assertGreaterEqual(len(n['facts']),2)
            if n.get('contract')=='unconfirmed':
                self.assertNotIn(row['id'],self.requests)
        self.assertEqual(sum(n['providerNote'].get('contract')=='unconfirmed' for n in self.items),6)
        self.assertEqual(self.cards['public-fi-001']['access'],'Check access')

    def test_schema_matches_listing_and_cannot_grant_a_tester(self):
        schemas=load_json(sources.STORE/'spec-fields.json')
        self.assertEqual(len(schemas),11)
        self.assertEqual(sum(len(routes) for routes in schemas.values()),13)
        self.assertEqual(sum(len(op['inputs']) for routes in schemas.values() for op in routes),185)
        for sid,routes in schemas.items():
            for spec in routes:
                ops=self.cards[sid]['operations']
                target=next(op for op in ops if op['method']==spec['method'] and op['path']==spec['route'])
                self.assertLessEqual({i[0] for i in target['inputs']},{p['name'] for p in spec['inputs']})
        self.assertIn('teemaUuid',{p['name'] for p in schemas['public-fi-008-2'][1]['inputs'] if p['location']=='body'})
        self.assertEqual(len(self.requests['public-fi-008-2']),1)
        self.assertEqual(self.requests['public-fi-008-2'][0]['url'],self.cards['public-fi-008-2']['checkedURL'])

    def test_held_domains_are_absent_from_search_and_presets(self):
        with gzip.open(dest/'Searchable-APIs.csv.gz','rt',encoding='utf-8-sig') as f:
            self.assertFalse(sources.HELD & {row['id'] for row in csv.DictReader(f)})
        self.assertFalse(sources.HELD & self.requests.keys())
        self.assertEqual(sum(v=='held' for v in self.meta['suppressed']['s'].values()),len(sources.HELD))

    def test_packed_additions_preserve_dataset_access_and_api_identity(self):
        services = [r for r in decode(self.meta['services']) if r['lane'] == 'public_sources']
        new = [r for r in self.items if r['kind'] == 'api' and not r['existing']]
        self.assertEqual([s['id'] for s in services], [r['id'] for r in new])
        for service, card in zip(services, new):
            self.assertEqual(service['url'], self.trials.get(card['id'], {}).get('url', ''))
        datasets = [r for r in self.items if r['kind'] == 'dataset']
        self.assertEqual(self.meta['stats']['datasetSources']['public'], len(datasets))
        # Only the final compressed page is needed for these six dataset rows.
        with (dest / 'datasets.js').open('rb') as f:
            last = deque(f, maxlen=2)[0].strip()[1:-2]
        self.assertEqual(hashlib.sha256(last).hexdigest(), self.meta['checksums'][-1])
        tail = decode(last)[-len(datasets):]
        self.assertEqual([s[0] for s in tail], [r['id'] for r in datasets])
        for row, card in zip(tail, datasets):
            self.assertEqual((row[1], row[3], row[4], row[6], row[9]),
                             (card['title'], card['provider'], card.get('license', ''), card['url'], card['access']))
            self.assertIn(card['key'], row[8])


if __name__ == '__main__':
    unittest.main()
