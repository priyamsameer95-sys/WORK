"""Offline checks for the 12 reviewed guides, discovery and per-operation export."""
from copy import deepcopy
import html
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from card_parts import catalog, dest
from expansion.export import decode, all_apis, operation_rows
from pilot_catalog import HERE, compile_guides
import serve
from test_serve import handler


class TestPilotCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packed=catalog()
        block=lambda k:decode(packed[k])
        cls.extension=json.loads((dest/'expansion.json').read_text())
        cls.plans=json.loads((dest/'requests.json').read_text())
        cls.guides=json.loads((HERE/'pilot_guides.json').read_text())
        db=json.loads((dest/'preview.js').read_text().split('const cardIndex=',1)[1].split(';\n',1)[0])
        cls.args=(block,block('head'),decode(cls.extension['services']),cls.extension,cls.plans,db)
        cls.ui,cls.items=compile_guides(cls.guides,*cls.args)
        cls.catalog=dict(schemaVersion='1.0', scope='reviewed guides', items=cls.items)

    def test_guide_directory(self):
        with patch.object(serve,"ROOT",dest):
            listing=serve.pilot_response("/items").decode()
            self.assertIn("Showing 12 of 12 guides",listing)
            self.assertNotIn("<script",listing)
            for item in self.items.values():
                self.assertIn('href="'+html.escape(item["canonicalUrl"])+'"',listing)
            result=serve.pilot_response("/items?q=weather").decode()
            self.assertIn('value="weather"',result)
            self.assertIn("Open-Meteo",result)
            self.assertNotIn("GitHub Readme Stats",result)
            missing=serve.pilot_response("/items?q=%22%3E%3Cscript%3E").decode()
            self.assertNotIn("<script>",missing)
            self.assertIn("No matching guide",missing)

    def test_complete_records_preserve_editorial_fields(self):
        self.assertEqual(len(self.items),12)
        self.assertEqual(sum(r['kind']=='dataset' for r in self.items.values()),2)
        for ref,source in self.guides.items():
            ui=self.ui[ref]
            self.assertEqual({k:ui[k] for k in source},source)
            item=self.items[ui['stableId']]
            self.assertEqual(item['outcome'],ui['outcome'])
            self.assertTrue(item['metadataUrl'].startswith('/api/v1/items/'))
            self.assertEqual(item['canonicalUrl'],'/items/'+item['stableId'])
            for task in item['tasks']:
                op=next(o for o in item['operations'] if task['operationId']==o['operationId'])
                if task.get('preset') is not None:
                    self.assertTrue(any(e['preset']==task['preset'] for e in op['examples']))
                for ex in op['examples']:
                    control=ex['localPreview']
                    if control:
                        p=self.plans[control['id']][control['choice']]
                        self.assertEqual(ex['url'],p['url'])
                        self.assertEqual(control['controls'],p['fields'])

    def test_task_sample_provenance_and_readable_fallback(self):
        for ref,guide in self.guides.items():
            if 'sample' not in guide:
                continue
            record=self.items[self.ui[ref]['stableId']]
            page=serve.pilot_html(record).decode()
            self.assertEqual(page.count('id="guide-example"'),1)
            self.assertIn(html.escape(guide['sample']['caption']),page)
            for i,task in enumerate(guide['tasks']):
                result=record['tasks'][i]
                sample=task.get('sample')
                if sample:
                    self.assertEqual(result['sample'],sample)
                    self.assertEqual(result['sampleRef'],f'#/tasks/{i}/sample')
                    self.assertIn(html.escape(sample['caption']),page)
                    self.assertIn('href="'+html.escape(sample['source'])+'"',page)
                else:
                    self.assertEqual(result['sampleRef'],'#/sample')
                    if i:self.assertIn('href="#guide-example"',page)
        self.assertIn(b'<th scope="col">',serve.pilot_html(self.items['water-001']))
        rain=serve.pilot_search(self.catalog,'q=rain+forecast')['items'][0]
        self.assertEqual(rain['task']['sampleRef'],'#/tasks/1/sample')

    def test_task_sample_validation(self):
        ref='community-0'
        for updates in [dict(source='javascript:bad()'), dict(rows=[['bad width']]),
                        dict(request=self.guides[ref]['sample']['request']), dict(observed=None)]:
            guide=deepcopy(self.guides[ref])
            guide['tasks'][1]['sample'].update(updates)
            with self.subTest(change=updates),self.assertRaises(ValueError):
                compile_guides({ref:guide},*self.args)
        sample=deepcopy(self.guides[ref]['tasks'][1]['sample'])
        sample['rows'][0][0]='<script>untrusted()</script>'
        page=serve.sample_html(sample,'test')
        self.assertIn('&lt;script&gt;',page)
        self.assertNotIn('<script>',page)

    def test_dataset_position_drift_is_rejected(self):
        ref='d:210024'
        with self.assertRaises(ValueError):
            compile_guides({ref:dict(self.guides[ref],datasetId='different:code')},*self.args)

    def test_metadata_only_and_keyed_examples(self):
        mosdac=self.items['sat-3simg_l2b_cmk:3SIMG_L2B_CMK']
        self.assertEqual(mosdac['access']['scope'],'metadata only')
        self.assertEqual(mosdac['access']['download'],'approval required')
        self.assertEqual(mosdac['operations'][0]['output']['kind'],'metadata')
        self.assertFalse(mosdac['operations'][0]['preview'])
        api=self.items['api-0034']
        self.assertTrue(api['access']['keyRequired'])
        self.assertIsNone(api['operations'][0]['examples'][0]['localPreview'])
        self.assertIn('{your_key}',api['operations'][0]['examples'][0]['urlTemplate'])
        self.assertEqual([v['name'] for v in api['operations'][0]['inputs'] if v['secret']],['api-key'])
        veg=self.items['sat-ndvi:MOD13Q1']
        self.assertTrue(all('MOD13Q1' in v['url'] for v in veg['operations'][0]['examples']))

    def test_distinct_card_operations(self):
        g=self.items['community-1963']
        self.assertEqual(g['maintenance'],'unmaintained')
        self.assertEqual(len(g['operations']),3)
        for index,(path,keys,required) in enumerate([
                ('/api',{'username','show_icons','theme'},{'username'}),
                ('/api/pin/',{'username','repo','theme'},{'username','repo'}),
                ('/api/top-langs/',{'username','layout','theme'},{'username'})]):
            op=g['operations'][index]
            self.assertEqual(op['endpoint'],'https://github-readme-stats.vercel.app'+path)
            self.assertEqual(op['output']['mediaType'],'image/svg+xml')
            self.assertEqual({f['name'] for f in op['inputs']},keys)
            self.assertEqual({f['name'] for f in op['inputs'] if f['required']},required)
            self.assertTrue(op['examples'][0]['captured'])

    def test_retail_observations_and_catalog_are_distinct(self):
        item=self.items['in-reclaim-cpi']
        meta,prices=item['operations']
        self.assertEqual([t['operationId'] for t in item['tasks']],
                         ['in-reclaim-cpi/read','in-reclaim-cpi/centres'])
        self.assertEqual([t['preset'] for t in item['tasks']],[1,0])
        self.assertEqual(prices['endpoint'],'https://cpi.reclaimchennai.city/api/map')
        self.assertEqual(prices['examples'][0]['url'],item['sample']['request'])
        self.assertEqual(prices['inputs'][0]['name'],'date')
        self.assertFalse(prices['inputs'][0]['required'])
        self.assertEqual(prices['inputs'][0]['format'],'date')
        self.assertEqual(prices['inputs'][0]['example'],'2025-07-15')
        self.assertEqual(prices['output']['kind'],'data')
        self.assertEqual(prices['output']['currency'],'INR')
        self.assertEqual(prices['output']['keys'],['centreId','commodityId'])
        self.assertEqual(prices['output']['lookupOperationId'],meta['operationId'])
        self.assertEqual(meta['endpoint'],'https://cpi.reclaimchennai.city/api/meta')
        self.assertEqual(meta['inputs'],[])
        self.assertEqual(meta['output']['kind'],'metadata')
        self.assertEqual(meta['examples'][0]['localPreview']['choice'],0)
        self.assertEqual(prices['examples'][0]['localPreview']['choice'],1)

    def test_task_lookup_and_unsupported_intent(self):
        for query,op in [('github profile card','community-1963/profile'),
                         ('feature a public repository','community-1963/pin'),
                         ('github language breakdown','community-1963/languages'),
                         ('github profle card','community-1963/profile'),
                         ('food prices','in-reclaim-cpi/read'), ('मंडी भाव','api-0034/read')]:
            matched=serve.pilot_search(self.catalog,urlencode(dict(q=query)))
            hit=matched['items'][0]
            self.assertEqual(hit['task']['operationId'],op)
            self.assertTrue(hit['interactiveUrl'].endswith('&task='+hit['task']['key']))
        for query in ['private commits as JSON','download private GitHub activity as JSON']:
            self.assertEqual(serve.pilot_search(self.catalog,urlencode(dict(q=query)))['items'],[])

    def test_scope_limit_and_filters(self):
        first=serve.pilot_search(self.catalog,'limit=5')
        second=serve.pilot_search(self.catalog,'limit=7&offset=5')
        self.assertEqual({x['stableId'] for x in first['items']+second['items']},set(self.items))
        self.assertEqual(serve.pilot_search(self.catalog,'kind=dataset')['total'],2)
        for query in ['q=a&q=b','q='+'x'*257,'limit=0','limit=51','offset=-1','kind=all','url=foo']:
            with self.subTest(query=query),self.assertRaises(serve.Problem):
                serve.pilot_search(self.catalog,query)

    def test_allowlist_readonly_routes(self):
        h=handler()
        h.command='GET'
        with patch.object(Path,'is_file',return_value=True), patch.object(Path,'read_bytes',
                return_value=json.dumps(self.catalog).encode()), patch.object(serve,'preview') as relay:
            for url in ('/api/v1/items','/api/v1/search?q=github+profile+card',
                        '/api/v1/items/community-1963','/api/v1/items/sat-ndvi%3AMOD13Q1'):
                h.path=url
                h.do_GET()
                status,data,mime=h.send_bytes.call_args.args[:3]
                self.assertEqual((status,mime),(200,'application/json'))
                self.assertEqual(json.loads(data)['schemaVersion'],'1.0')
            h.path='/items/community-1963'
            h.do_GET()
            status,data,mime=h.send_bytes.call_args.args[:3]
            self.assertEqual((status,mime),(200,'text/html'))
            self.assertIn(b'GitHub Readme Stats',data)
            self.assertIn(b'/#view=s&amp;id=3828',data)
            self.assertIn(b'/api/v1/items/community-1963',data)
            for url in ('/api/v1/items/%2e%2e','/api/v1/items/foo/community-1963',
                        '/items/%2e%2e%2fserve.py','/api/v1/not-a-route','/api/v1/items/not-a-record'):
                h.path=url
                h.do_GET()
                self.assertEqual(h.send_bytes.call_args.args[0],404)
            h.path='/api/v1/items'
            h.headers.replace_header('Host','example.org')
            h.do_GET()
            self.assertEqual(h.send_bytes.call_args.args[0],403)
            relay.assert_not_called()

    def test_html_escapes_provider_content(self):
        g=dict(self.items['community-1963'],title='<script>untrusted()</script>')
        self.assertNotIn(b'<script>',serve.pilot_html(g))
        self.assertIn(b'&lt;script&gt;',serve.pilot_html(g))

    def test_searchable_export_keeps_parameters_with_their_preset(self):
        row=next(x for x in all_apis(self.extension,self.args[0]) if x[0]=='community-1963')
        self.assertEqual(row[9],'username, show_icons, theme')
        count=list(operation_rows(self.plans,{'community-1963'}))
        self.assertEqual(len(count),3)
        for i,entry in enumerate(count):
            plan=self.plans['community-1963'][i]
            self.assertEqual(entry[1],i)
            self.assertEqual(entry[4],plan['url'])
            self.assertEqual(entry[5],plan['fields'])


if __name__=='__main__':
    unittest.main()
