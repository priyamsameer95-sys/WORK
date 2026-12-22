"""Exercise the guide selection, sample presentation and preview code in the release."""
import json
import subprocess
import unittest
from card_parts import dest, here
from test_browse import section


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shell = (dest / 'index.html').read_text()
        js = (dest / 'preview.js').read_text()
        cls.records = json.loads(section(shell, 'const pilotGuides=', '\n').split('=', 1)[1].strip(';\n'))
        cls.program = (
            "const assert=require('node:assert/strict');\n"
            + section(shell, 'const pilotGuides=', '\n')
            + section(shell, 'const measureNames=', 'const explorePositions =')
            + section(js, 'function guideKey(', 'function showTaskGuide(')
            + section(js, 'function tableValue(', 'function csvPreview(')
            + section(js, 'function renderRows(', 'function snapshot(')
            + """
const esc=v=>String(v).replaceAll('<','&lt;'),out=url=>url, text=String;
const code=(value,label)=>'<button>'+label+'</button><pre>'+esc(value)+'</pre>';
let view,active='',scope={},history={state:{}},location={hash:''};
""")

    def run_js(self, body):
        result = subprocess.run(['node', '-'], input=self.program + body, timeout=15,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr[-1300:])

    def test_guides_match_both_public_records_and_source(self):
        guides = json.loads((here / 'pilot_guides.json').read_text())
        records = json.loads((dest / 'pilot-catalog.v1.json').read_text())['items']
        self.assertEqual(len(self.records), 12)
        self.assertEqual(len(records), 12)
        for ref, item in self.records.items():
            self.assertEqual(guides[ref]['tasks'], item['tasks'])
            record = records[item['stableId']]
            for task, machine in zip(item['tasks'],record['tasks']):
                for key in task:
                    self.assertEqual(machine[key], task[key])

    def test_curated_order_is_global_deterministic_and_complete(self):
        self.run_js("""
const facets={s:{country:{}},values:{country:['Global','India']}};
for(const g of Object.values(pilotGuides))facets.s.country[g.position]=Number(g.coverage==='India');
const ids=(m,t)=>guideSelection(m,t).map(row=>row.key);
const all=ids('guides',0),first=ids('explore',0);
assert.equal(new Set(all).size,12);
assert.equal(first.length,11);
assert.ok(!first.includes('community-1963'));
assert.equal(all.at(-1),'community-1963');
assert.deepEqual(ids('explore',5000),first);
assert.notDeepEqual(ids('explore',604800000),first);
assert.deepEqual(new Set(first),new Set(all.slice(0,-1)));
""")

    def test_current_task_drives_sample_and_edited_inputs(self):
        self.run_js("""
for(const [key,g] of Object.entries(pilotGuides)){
  view={r:g.kind==='api'?{service_id:key}:{family:'dataset',datasetID:g.position}};
  assert.equal(guideKey(view.r),key);
  for(const task of g.tasks){
    history.state={guideTask:task.key};
    assert.equal(initialTask(g),task);
    if(!g.sample)continue;
    const markup=guideSample(g,task),s=task.sample||g.sample;
    if(s.request){
      assert.ok(markup.includes('data-example="json" aria-pressed="true"'));
      assert.ok(markup.includes('data-output="summary" hidden'));
      assert.ok(markup.includes(esc(JSON.stringify(g.responseExcerpts[s.request].data,null,2))));
      assert.ok(markup.includes('Copy JSON'));
    }else assert.ok(!markup.includes('Copy JSON'));
    assert.ok(markup.includes(s.caption));
    assert.ok(markup.includes(s.source||g.source));
    assert.ok(!markup.includes('undefined'));
  }
}
const g=pilotGuides['community-0'];
assert.ok(guideSample(g,g.tasks[1]).includes('Precipitation'));
assert.ok(!guideSample(g,g.tasks[1]).includes('Temperature'));
const ctx={i:0,options:[{},{},{},{}]};
history.state={guideTask:'rain'};
chooseGuidePreset(g,ctx);
assert.equal(ctx.i,3);
history.state.preset=0;
ctx.i=0;
chooseGuidePreset(g,ctx);
assert.equal(ctx.i,0);
location.hash='#view=s&id=1865&task=temperature';
assert.equal(initialTask(g).key,'temperature');
location.hash='#task=unknown';
history.state={};
assert.equal(initialTask(g).key,'temperature');
""")

    def test_price_table_uses_returned_date_and_distinguishes_missing(self):
        self.run_js("""
view={provider:'in-reclaim-cpi',r:{}};
const chosen=()=>({url:'https://cpi.reclaimchennai.city/api/map?date=2025-07-15'});
const satelliteTable=()=>null;
const data={kind:'retail',date:'2025-07-15',centres:{383:{1:42},443:{1:0}}};
const {html,n}=renderRows(data);
assert.equal(n,6);
assert.ok(html.includes('Mumbai')&&html.includes('>42<')&&html.includes('>0<'));
assert.ok(html.includes('aria-label="Missing"'));
assert.ok(renderRows({...data,date:'2025-07-14'}).notice);
assert.ok(renderRows({...data,kind:'wholesale'}).notice);
""")
