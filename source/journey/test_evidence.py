"""Exercise the released catalog and inert preview helpers. No provider traffic."""
import base64
import json
import gzip
import unittest
from collections import Counter
from card_parts import catalog, dest, here
from pack_evidence import compare, ingest, inventory, load_json, mode, validate, SENSITIVE, BASE
from test_ui_release import node


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = inventory()
        cls.docs = ingest(cls.rows)
        compare(cls.rows,cls.docs)

    def test_released_shards_match_active_inventory(self):
        packed=catalog()
        shards={int(name[2:]):json.loads(gzip.decompress(base64.b64decode(value)))
                for name,value in packed.items() if name.startswith('ev') and name[2:].isdigit()}
        seen=set()
        for row in self.rows:
            index=int(row['local_details'].rsplit('&id=',1)[1])
            key=row['id']
            self.assertNotIn(key,seen)
            seen.add(key)
            self.assertEqual(shards[index//64][key],self.docs[key],key)
        self.assertEqual(len(seen),sum(len(shard) for shard in shards.values()))
        self.assertEqual(len(seen),len(self.rows))
        summary=load_json(dest/'report.json')['detail_evidence']
        self.assertEqual(summary['total'],len(seen))
        self.assertEqual(summary['material'],Counter(map(mode,self.docs.values())))
        self.assertEqual(summary['sources'],Counter(e['status'] for e in self.docs.values()))

    def test_integrity_and_reference_routes(self):
        for key,e in self.docs.items():
            self.assertNotRegex(json.dumps(e,ensure_ascii=False),SENSITIVE)
            for other in e.get('related',[]):
                self.assertIn(other,self.docs)
                self.assertNotEqual(key,other)
            if key.startswith('kr-'):
                self.assertIn('/'+key[3:]+'/',e['extra'])
                self.assertTrue(e.get('inputs') and e.get('outputs'))
            if key.startswith('world-'):
                self.assertIn('request',e)
                self.assertNotEqual('observed' in e,'failure' in e)
            if e.get('catalogInputs'):
                self.assertIn('saved',e['note'])
            for op in e.get('operations',[]):
                self.assertNotIn('?',op['path'])
                self.assertFalse(op['path'].startswith('//'))

    def test_bad_references_are_never_promoted(self):
        protected={'status':'spec','url':'https://example.org/doc',
            'inputs':['language','Authorization: Bearer syntheticnotakey','<script>','language'],
            'sample':{'email':'person@example.com'},
            'operations':[{'method':'GET','path':'//unknown.invalid/path'},
                          {'method':'GET','path':'/path?secret=synthetichello'}]}
        safe=validate(protected,self.rows[0])
        self.assertEqual(safe['inputs'],['language'])
        self.assertNotIn('sample',safe)
        self.assertNotIn('operations',safe)
        for unsafe in ('javascript:alert(0)','https://127.0.0.1/','file:///tmp/a'):
            with self.assertRaises(ValueError):
                validate(dict(protected,url=unsafe),self.rows[0])

    def test_examples_guide_and_coverage(self):
        self.assertEqual(self.docs['community-2']['sample']['District'],'ADILABAD')
        self.assertEqual(self.docs['community-1096']['sample']['IFSC'],'HDFC0CAGSBK')
        self.assertEqual(self.docs['community-1096']['sample']['CITY'],'BANGALORE URBAN')
        self.assertIn('OAuth',self.docs['community-170']['access'])
        self.assertEqual(self.docs['community-101']['operations'][0]['path'],'/object')
        self.assertEqual(set(load_json(BASE/'world.json')), {k for k in self.docs if k.startswith('world-')})
        self.assertEqual(set(load_json(BASE/'korea.json')), {k for k in self.docs if k.startswith('kr-')})

    def test_paging_field_selection_and_status(self):
        node((here/'evidence_ui.js').read_text()+"""
const assert=require('node:assert/strict');
for(const [protocol,start,limit,value] of [
  ['ckan','start','rows','10'],['geonode','page','page_size','3'],
  ['nada','page','ps','3'],['dataverse','start','per_page','10'],
  ['opendatasoft','offset','limit','10']]){
  const page=evPaging({protocol,request:'https://example.org/api?keep=x'},3,5);
  assert.equal(page.first,11);
  assert.equal(page.last,15);
  const p=new URL(page.url).searchParams;
  assert.equal(p.get(start),value);
  assert.equal(p.get(limit),'5');
  assert.equal(p.get('keep'),'x');
}
const fields=[['address','Address'],['opening','Opening date'],['closed','Closing date'],['name','Facility name']];
assert.ok(evRank(['ARRIVALTIME','Arrival time'])<evRank(['pageNo','Page number']));
assert.ok(evRank(['title',''])<evRank(['totalCnt','Total results']));
const plans=evStrategies(fields);
assert.ok(plans.some(([name])=>name==='Compare dates'));
plans.forEach(([,names])=>names.forEach(k=>assert.ok(fields.some(([key])=>key===k))));
assert.ok(evMime({outputs:[['application/pdf','File format']]}));
assert.equal(evidenceType({protocol:'oai-pmh',observed:{}}),'formats');
assert.equal(evidenceType({protocol:'oai-pmh'}),'verbs');
assert.equal(evidenceType({status:'blocked'}),'compare');
assert.equal(evidenceType({operations:[{}]}),'operations');
assert.equal(evidenceType({sample:{a:1}}),'response');
""")
