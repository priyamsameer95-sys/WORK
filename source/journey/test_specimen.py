"""Check what the details page can claim without a live provider request."""
from pathlib import Path
import subprocess
import unittest


class SpecimenTest(unittest.TestCase):
    def test_facts_cannot_invent_status_or_access(self):
        js = Path(__file__).with_name("specimen.js").read_text()
        program = Path(__file__).with_name("record_copy.js").read_text() + js + r"""
const assert=require('node:assert/strict');
const href=s=>/^https:\/\//.test(s||'')?s:'';
const shortDay=day=>day;
const accessSignal=v=>v==='No API key required'?'get':'';
const model={title:'Record',by:'Provider',info:'JSON',access:'No API key required'};
const values=(info)=>Object.fromEntries([...info.primary,...info.extra].map(r=>[r.label,r.value]));
const empty=specimenFacts({},null,model);
assert.equal(empty.citation,'');
assert.deepEqual(values(empty),{Access:'No API key required',Provider:'Provider',Format:'JSON'});
const weather=specimenFacts({service_id:'community-0'},{
  sample:{captured:'2026-01-01'},title:'Forecast',source:'https://example.org/docs'
},model);
const rows=values(weather);
assert.equal(rows['Example checked'],'2026-01-01');
assert.match(rows['Rate limit'],/10,000 calls/);
assert.match(rows.License,/CC BY 4.0/);
assert.equal(rows.Status,undefined);
assert.equal(rows['Last request'],undefined);
assert.match(weather.citation,/https:\/\/example.org\/docs/);
const dataset=specimenFacts({
  family:'dataset',code:'abc123',docs_url:'https://example.org/abc123',
  source_url:'https://example.org/catalog',asof:'2025-01-01'
},null,{title:'Climate',by:'University',access:'Check access'});
assert.equal(dataset.source,'https://example.org/abc123');
assert.match(dataset.citation,/Climate.*Dataset/);
assert.equal(values(dataset)['Catalog date'],'2025-01-01');
assert.equal(values(dataset)['Rate limit'],undefined);
assert.equal(values(dataset).Access,'Check access');
"""
        result = subprocess.run(["node", "-"], input=program, text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
