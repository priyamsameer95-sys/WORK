"""Follow-up proofs and trial checks are independent. Local tests only."""
import unittest
from collections import Counter
from request_rules import NSW_PLANS, NSW_HEADERS, Invalid, prepare_plan
from pack_evidence import BASE, load_json
from test_ui_release import node
from card_parts import here
import json

class RefreshTests(unittest.TestCase):
    def test_documentation_is_not_permission_to_run(self):
        batch=load_json(BASE/'followup.json')
        self.assertEqual(len(batch['checks']),2063)
        self.assertTrue(set(batch['proof'])<=set(batch['checks']))
        demos=Counter(c['demo'] for c in batch['checks'].values())
        self.assertEqual(demos['passed'],82)
        self.assertEqual(demos['withdrawn'],4)
        for k,c in batch['checks'].items():
            e=batch['proof'].get(k,{})
            if c['source']=='fields':
                self.assertTrue(any(op.get('inputs') or op.get('outputs') for op in [e]+e.get('operations',[])),k)
            if c['source']=='metadata':
                self.assertTrue(e['observed']['formats'])
            if c.get('fields'):self.assertIn(c['demo'],['passed','server'])
            if e.get('protocol'):self.assertTrue(e['request'])
        self.assertEqual(batch['checks']['api-0034']['source'],'template')
        self.assertNotIn('community-867',batch['proof'])
        self.assertNotIn('community-2458',batch['proof'])
        self.assertIn('2021',batch['proof']['community-1594']['purpose'])
        self.assertEqual(batch['checks']['community-1182']['source'],'parked')
    def test_exact_planning_headers(self):
        test=[]
        for u in NSW_PLANS:
            p=dict(url=u,headers=NSW_HEADERS)
            self.assertEqual(prepare_plan(p)['headers'],NSW_HEADERS)
            for bad in [dict(p,url=u+'?x=y'),dict(p,headers={**NSW_HEADERS,'filters':'{}'}),dict(p,url='https://other.example.org')]:
                with self.assertRaises(Invalid):prepare_plan(bad)
            test.append(p)
        node((here/'direct.js').read_text()+"""
const assert=require('node:assert/strict');
for(const example of """+json.dumps(test)+"""){
  assert.deepEqual(browserRequest(example).init.headers,example.headers);
  assert.throws(()=>browserRequest({...example,url:example.url+'?q=a'}));
  assert.throws(()=>browserRequest({...example,headers:{...example.headers,filters:'{}'}}));
}""")
    def test_protocol_labels_are_not_page_plans(self):
        node((here/'evidence_ui.js').read_text()+"""
const assert=require('node:assert/strict');
for(const protocol of ['SOAP','Python','GraphQL'])assert.equal(evidenceType({protocol,inputs:['query']}),'fields');
""")
