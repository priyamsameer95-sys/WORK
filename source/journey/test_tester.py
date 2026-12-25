'''Cross-check the published form, report and server using offline data.'''
import csv
import json
import subprocess
import unittest
from collections import Counter
from urllib.parse import urlsplit
from card_parts import dest, here
from request_rules import prepare_plan, render, Invalid
from serve import choose, check_url, Problem, decode, MAX_INPUT

def node_test(script,source):
    result=subprocess.run(['node','-e',script],input=json.dumps(source,ensure_ascii=False),
        text=True,cwd=here,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if result.returncode:raise AssertionError(result.stderr[-1800:])
    return json.loads(result.stdout)

def read(filename):return json.loads((dest/filename).read_text())

class Tester(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans=read('requests.json')

    def test_inventory(self):
        report=read('report.json')
        with (dest/'Tester-coverage.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        self.assertEqual(len({r['ID'] for r in rows}),len(rows))
        self.assertEqual(len(rows),report['apis']+report['expansion']['excluded']['coreAPIs'])
        active=[r for r in rows if r['Visibility']=='Searchable']
        self.assertEqual(len(active),report['apis'])
        self.assertEqual(Counter(r['Tester'] for r in active),report['tester']['active'])
        self.assertEqual(sum(r['Tester'] in ('Editable','Fixed GET','Browser POST') for r in active),report['availableTesterListings'])
        self.assertEqual(Counter(r['Tester'] for r in rows),report['tester']['modes'])
        self.assertGreaterEqual(len(self.plans),1357+1181+46+21)
        self.assertEqual(sum(len(opts) for opts in self.plans.values()),report['presets'])
        self.assertGreaterEqual(report['tester']['active']['Editable'],1900)
        shell=(dest/'index.html').read_text()
        gaps,_=json.JSONDecoder().raw_decode(shell.split('const testerGaps=',1)[1])
        for r in rows:
            sid=r['ID']
            self.assertEqual(sid in self.plans,r['Tester'] in ('Editable','Fixed GET'),sid)
            self.assertEqual(gaps.get(sid)=='manual',r['Tester']=='Browser only',sid)
            self.assertEqual(gaps.get(sid)=='post',r['Tester']=='Browser POST',sid)
            if sid in self.plans:
                self.assertNotIn(sid,gaps)
                for p in self.plans[sid]:
                    self.assertEqual(prepare_plan(p),p)
                    self.assertEqual(r['Format'],p['format'])
            else:
                with self.assertRaises(Problem):choose(self.plans,dict(id=sid,choice=0))

    def test_browser_and_server_agree(self):
        cases=[]
        for sid,group in self.plans.items():
            for i,p in enumerate(group):
                def add(changes):
                    route=choose(self.plans,dict(id=sid,choice=i,params=changes))
                    self.assertEqual(check_url(route),check_url(p['url']),sid)
                    cases.append([sid,i,changes,route])
                add({})
                for f in p['fields']:
                    v=f['default'];kind=f['type']
                    if kind=='enum':alt=next((x for x in f['values'] if x!=v),v)
                    elif kind in ('number','year','integer'):
                        low,high=f.get('min',0),f.get('max',100)
                        alt=str(low if v!=str(low) else high)
                    elif kind in ('compact','modis'):alt=v
                    else:
                        alt={'date':'2022-02-28','month':'2023-02','country':'IND;BRA','iso':'FR',
                             'range':'2022-01-01T00:00:00Z/2022-01-02T00:00:00Z','bbox':'1,2,3,4',
                             'text':"L'eau à दिल्ली" if 'path' not in f else 'abc'}.get(kind,'abc')
                    # Keep this URL encoding comparison distinct from invalid range tests.
                    if kind=='date':
                        for pair in p.get('dateRanges',[]):
                            if f['key'] in (pair['start'],pair['end']):
                                partner=pair['end'] if f['key']==pair['start'] else pair['start']
                                alt=next(field['default'] for field in p['fields'] if field['key']==partner)
                    add({f['key']:alt})
        cases.extend([['community-0',0,{'latitude':'0','longitude':'-77.28','hourly':'cloud_cover','timezone':'Europe/London'},
                      render(self.plans['community-0'][0],{'latitude':'0','longitude':'-77.28','hourly':'cloud_cover','timezone':'Europe/London'})]])
        result=node_test(r'''
            const fs=require('node:fs'),assert=require('node:assert/strict');
            const {requestURL,displayInput,providerInput,checkParameter,requestCode}=
              Function(fs.readFileSync('editor.js','utf8')+'\nreturn {requestURL,displayInput,providerInput,checkParameter,requestCode}')();
            const [plans,cases]=JSON.parse(fs.readFileSync(0));
            for(const [id,i,params,url] of cases){
              const p=plans[id][i];
              assert.equal(requestURL(p,params),url,id);
              if(!Object.keys(params).length){
                for(const f of p.fields){
                  assert.equal(providerInput(f,displayInput(f)),f.default,id);
                  assert.equal(checkParameter(f,f.default),'',id+' '+f.key);
                }
                const code=requestCode(p);
                for(const v of Object.values(code))for(const h of Object.keys(p.headers||{}))assert.ok(v.includes(h),id);
              }
            }
            console.log(JSON.stringify(cases.length))
        ''',[self.plans,cases])
        self.assertEqual(result,len(cases))
        print(result,'browser and server URL comparisons passed')

    def test_queries(self):
        form=dict(id='water-001',choice=0)
        self.assertTrue(choose(self.plans,{**form,'params':dict(limit='7',offset='0',q='New Delhi')}).endswith('&limit=7&q=New%20Delhi&offset=0'))
        for params in [dict(limit=-1),{'limit':True},dict(limit='51'),dict(limit='1.5'),dict(offset='-5'),
                       dict(resource_id='x'),dict(headers={}),dict(q='https://example.org'),dict(q='a&key=x'),
                       dict(q='a\nb'),{'url':'https://example.org/'},dict(q=['x']),None,[]]:
            with self.assertRaises(Problem):choose(self.plans,{**form,'params':params})
        for sid,param in [('community-0',{'latitude':'-91'}),('community-0',{'hourly':'unknown'}),
                          ('community-7',{'post':'../1'}),('community-7',{'post':'1/2'}),
                          ('community-1',{'countries':'x'}),('sat-ornl',{'startDate':'A2024370'}),
                          ('sat-ornl',{'endDate':'A2024020'}),('sat-earth-search',{'bbox':'100,110,10,12'})]:
            with self.assertRaises(Problem):choose(self.plans,dict(id=sid,choice=0,params=param))
        with self.assertRaises(Invalid):prepare_plan(dict(url='https://example.org/',headers={'Authorization':'key'}))
        self.assertLess(len(json.dumps({**form,'params':dict(q='गोवा',limit='50')})),MAX_INPUT)
        self.assertTrue(choose(self.plans,dict(id='community-7',choice=0,params={'post':'42'})).endswith('/posts/42'))

    def test_restricted_variants(self):
        from post_reads import POST_URLS
        for sid,url in POST_URLS.items():
            plans=self.plans[sid]
            self.assertGreaterEqual(len({p['body'] for p in plans}),2)
            for i,p in enumerate(plans):
                self.assertEqual(p['url'],url)
                for patch in [dict(body='{}'),dict(url=url+'?new=1'),dict(headers={}),dict(method='GET')]:
                    with self.assertRaises(Invalid):prepare_plan({**p,**patch})
                with self.assertRaises(Problem):choose(self.plans,dict(id=sid,choice=i,params={'body':'{}'}))
        png=bytes.fromhex('89504e470d0a1a0a')
        self.assertTrue(decode(0,png+b'\n200\timage/jpeg','image')[1].startswith('data:image/png;base64,'))
        for sample in (b'<svg/>',b'<html>',b'not an image'):
            with self.assertRaises(Problem):decode(0,sample+b'\n200\timage/jpeg','image')

    def test_extension(self):
        from pathlib import Path
        from expansion.verify import decode
        meta=read('expansion.json')
        new=decode(meta['services'])
        self.assertGreaterEqual(len({r['country'] for r in new if r['lane']=='global_v3'}),148)
        self.assertGreaterEqual(sum(r['country']=='India' and r['auth']=='No key' for r in new),50)
        for r in new:
            sid=r['id']
            if r['lane']=='public_sources':
                self.assertEqual(sid in self.plans,sid in json.loads((Path(__file__).parent/'intake/trials.json').read_text()),sid)
            elif sid=='world-v3-b00f1b9bf19e74':
                self.assertNotIn(sid,self.plans)
            else:self.assertEqual(sid in self.plans,r['auth']=='No key',sid)
            if r['lane'].endswith('_v3') and sid in self.plans:
                self.assertTrue(self.plans[sid][0]['fields'],sid)
            if sid.startswith('in-setu-'):
                self.assertNotIn(sid,self.plans)
                self.assertTrue(r['description'].startswith('Archived'))
        self.assertEqual(len({r['id'] for r in new}),len(new))

    def test_content(self):
        for kind,value in [('csv',b'a,b\n1,2'),('xml',b'<r/>'),('text',b'sample')]:
            self.assertEqual(decode(0,value+b'\n200\ttext/plain',kind),(200,value.decode()))
            for mime,data in [(b'text/plain',b'<html>'),(b'text/html',b'login'),(b'text/plain',b'binary\x00')]:
                with self.assertRaises(Problem):decode(0,data+b'\n200\t'+mime,kind)

    def test_direct_and_csv(self):
        result=node_test(r'''
            const fs=require('node:fs'),assert=require('node:assert/strict');
            const validate=Function(fs.readFileSync('direct.js','utf8')+'\nreturn directURL')();
            for(const bad of ['http://example.org','https://127.0.0.1','https://[::1]/','https://localhost',
                'https://host.internal','https://example.org:8000','https://a@b.io','https://example.org/?api_key=secret',
                'https://example.org/?callback=x','https://example.org/delete','https://example.org/?q=https://x.io']){
              assert.equal(validate(bad),null,bad);
            }
            assert.ok(validate('https://example.org/data?limit=2'));
            const csv=Function('esc',fs.readFileSync('readings.js','utf8')+'\nreturn csvPreview')(s=>s.replaceAll('<','&lt;'));
            const sample=csv('a,b,c\r\n1,"Hello, ""world""",3\r\n2,"<img>\nfoo",0\n');
            assert.equal(sample.n,2);assert.ok(!sample.html.includes('<img>'));
            assert.ok(sample.html.includes('Hello, "world"'));
            assert.equal(csv('x;y\n1;2').n,1);
            assert.equal(csv('x,y\n1,2,3').html,undefined);
            console.log('true');
        ''',[])
        self.assertTrue(result)

if __name__=='__main__':unittest.main()
