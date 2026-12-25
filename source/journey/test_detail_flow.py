"""Test real catalog decisions without contacting providers."""
import base64
import json
import unittest
from unittest.mock import patch

from card_parts import catalog, here, dest, mvp
from test_browse import section
from test_ui_release import node
from test_serve import handler
import serve


class DetailFlowTests(unittest.TestCase):
    def test_limited_records_start_with_a_use_or_access_step(self):
        node((here/'detail_flow.js').read_text() + """
const assert=require('node:assert/strict');
const model={access:'API key required'},r={service_id:'community-101'};
const steps=flowStartSteps(r,model,'https://github.com/harvardartmuseums/api-docs');
assert.deepEqual(steps.map(item=>item[0]),['Access','Source']);
assert.match(steps[0][2],/Request a key/);
assert.ok(!JSON.stringify(steps).includes(r.service_id));
assert.equal(flowStartSteps({...r,uses:['Explore artworks']},model,'')[0][2],'Explore artworks');
assert.equal(flowStartSteps(r,{access:'No API key required'},'')[0][0],'Access');
assert.doesNotMatch(flowStartSteps(r,{access:'No API key required'},'')[0][2],/Request a key/);
assert.deepEqual(flowStartSteps({family:'dataset',code:'doi-example'},{},'').map(item=>item[0]),['Access','Record']);
""")

    def test_record_sections(self):
        node((here/'detail_flow.js').read_text() + """
const assert=require('node:assert/strict');
function keys(access,request,profile,r={}) {
  return flowSections({model:{access},request,profile,r}).map(t=>t[0]).join('/');
}
for(const access of ['No API key required','No key','No key, header required','Check access','Open access'])
  assert.equal(keys(access,true),'overview/request/sources');
for(const access of ['API key required','OAuth required','API token','Registration required'])
  assert.equal(keys(access,true),'overview/request/access/sources');
assert.equal(keys('Check access',false),'overview/sources');
assert.equal(keys('API key required',false),'overview/access/sources');
assert.equal(keys('Keyless index',true,{steps:['Approval for files']},{family:'dataset'}),'overview/request/access/sources');
""")

    def test_catalog_decisions(self):
        ui=(dest/'index.html').read_text()
        js=(dest/'preview.js').read_text()
        packed={k:v for k,v in catalog().items() if k in ('head','engine') or (k.startswith('s') and k[1:].isdigit())}
        node("const assert=require('node:assert/strict');\nconst packed="+json.dumps(packed)+";\n"
             + ''.join(section(ui,'const '+k+'=',"\n") for k in ('stats','testerGaps','plans','extension','pilotGuides'))
             + section(ui,'function bytes(', 'let background;')
             + section(ui,'const srec =','async function drec(')
             + section(ui,'const coreCounts=', 'function datasetGroup(')
             + section(ui,'function additionalService(', 'function extensionDetails(')
             + section(ui,'function addServiceCard(', 'async function openExpandedLibrary(')
             + section(js,'const cardIndex=', 'const safeScene')
             + section(js,'function accessSignal(', 'function modelForDataset(')
             + section(js,'function directURL(', 'function hostedError(')
             + section(js,'function specimenFacts(', 'function specimenCitation(')
             + section(js,'const detailProfiles=',"\n")
             + (here/'detail_flow.js').read_text() + """
const href=s=>s||'',shortDay=d=>d;
(async()=>{
  head=await unpack('head');
  configureHostedPlans(plans,cardIndex.api,testerGaps);
  await extendCatalog(()=>[]);
  let total=0,live=0,visuals=0;
  for(const [i,[key]] of head.entries()){
    if(hiddenAPIs.has(i))continue;
    const r=await srec(i),guide=pilotGuides[key],model=modelForApi(head[i],i,false),profile=detailProfile(r);
    const record=detailRecord(specimenFacts(r,guide,model),profile,r,model);
    const available=!!(plans[key]?.length||testerGaps[key]==='post');
    const request=available||profile?.request;
    const tabs=flowSections({r,model,guide,profile,request});
    assert.equal(r.service_id,key);
    assert.equal(tabs[0][0],'overview',key);
    assert.equal(tabs.at(-1)[0],'sources',key);
    assert.ok(record.primary.length,key);
    if(model.access==='No API key required')assert.ok(!tabs.some(([id])=>id==='access'),key);
    if(available){assert.equal(tabs[1][0],'request',key);live++}
    if(profile?.visual)visuals++;
    total++;
  }
  assert.equal(total,EXPECTED_TOTAL);
  assert.ok(live>2000);
  assert.equal(visuals,5);
  console.log({total,live,visuals});
})().catch(e=>{console.error(e);process.exitCode=1});
""".replace('EXPECTED_TOTAL',str(json.loads((dest/'report.json').read_text())['apis'])))

    def test_local_examples_and_media(self):
        profiles=json.loads((here/'detail_profiles.json').read_text())
        self.assertEqual(len(profiles),10)
        for item in profiles.values():
            for label,url,description in item.get('sources',[]):
                self.assertTrue(label and url.startswith('https://') and description)
        self.assertEqual(len(profiles['community-0']['forecast']['hourly']['time']),24)
        self.assertEqual(len(profiles['community-89']['palettes']),3)
        self.assertEqual(len(profiles['community-6']['flow'][2]['products']),3)
        self.assertEqual(len(profiles['community-868']['stages']),5)
        self.assertEqual(sum(x['excerpt']['size'] for x in profiles['archive:10.5061/dryad.8602']['files']),1469972)
        html=mvp.read_bytes()
        for work in profiles['community-87']['works']:
            self.assertTrue(work['data']['is_public_domain'])
            with patch.object(serve,'ROOT',dest):
                h=handler()
                h.command='GET'
                h.path=work['image']
                h.do_GET()
                status,image,mime=h.send_bytes.call_args.args
                self.assertEqual((status,mime),(200,'image/jpeg'))
                self.assertIn(b'data:image/jpeg;base64,'+base64.b64encode(image),html)
