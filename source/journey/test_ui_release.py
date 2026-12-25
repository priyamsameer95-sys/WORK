"""Exercise the generated browser adapter and the unedited public guide exports."""
import json
from pathlib import Path
import subprocess
import unittest

from card_parts import catalog, dest
from test_browse import section


def node(source):
    proc = subprocess.run(["node", "-"], input=source, text=True, capture_output=True, timeout=35)
    if proc.returncode:
        raise AssertionError(proc.stderr[-1800:])
    print(proc.stdout.strip())


class ReleaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = (dest / "index.html").read_text()
        cls.runtime = (dest / "preview.js").read_text()

    def test_hosted_facet_and_fetch_agree(self):
        ui, js = self.ui, self.runtime
        packed = catalog()
        self.assertLess(ui.index("if(hostedIndex)configureHostedPlans("), ui.index("openExpandedLibrary(location.pathname"))
        node(
            "const assert=require('node:assert/strict');\n"
            "const packed=" + json.dumps({k: packed[k] for k in ["head","engine"]}) + ";\n"
            + section(ui, "const stats=", "\n")
            + section(ui, "const testerGaps=", "\n")
            + section(ui, "const plans=", "\n")
            + section(ui, "const extension=", "\n")
            + section(ui, "function bytes(", "let background;")
            + section(ui, "const coreCounts=", "function datasetGroup(")
            + section(ui, "function addServiceCard(", "async function openExpandedLibrary(")
            + section(js, "const cardLive=", "\n")
            + section(js, "const cardIndex=", "const safeScene")
            + section(js, "function directURL(", "function hostedError(")
            + section(ui, "const modes =", "function remember()")
            + r"""
const reached=Error('Reached the network boundary');
let requests=0;
const fetch=(address,init)=>{
  assert.ok(address.startsWith('https://'));
  assert.equal(init.credentials,'omit');
  assert.equal(init.redirect,'error');
  assert.ok(!Object.keys(init.headers).some(k=>k.toLowerCase()==='user-agent'));
  requests++;
  throw reached;
};
(async()=>{
  head=await unpack('head');
  const original=structuredClone(plans);
  configureHostedPlans(plans,cardIndex.api,testerGaps);
  await extendCatalog(()=>[]);
  facets=makeFacets();
  let count=0, rejected=0, partial=0, special=0;
  const disabled=[];
  for(const [i,[id]] of head.entries()){
    if(hiddenAPIs.has(i))continue;
    const listed=facets.s.live[i], active=plans[id]||[], prev=original[id]||[];
    if(testerGaps[id]==='post'){
      assert.equal(listed,1);special++;continue;
    }
    assert.equal(Boolean(listed),Boolean(active.length),id);
    if(prev.length!==active.length){
      if(active.length)partial++;
      else assert.ok(testerGaps[id],id);
      for(const option of prev){
        if(active.some(x=>JSON.stringify(x)===JSON.stringify(option)))continue;
        if(extension.localOnly.includes(id)||extension.unavailableDefaults.includes(id)){
          assert.equal(active.length,0);
          assert.equal(listed,0);
          assert.match(testerGaps[id],/browser access failed|last request failed/);
        }else await assert.rejects(hostedRead(option,null),/Use the provider|cannot be previewed safely/);
        rejected++;
      }
      disabled.push([id,prev.length-active.length]);
    }
    if(!listed)continue;
    count++;
    for(const opt of active){
      await assert.rejects(hostedRead(opt,null),err=>err===reached);
    }
  }
  const chicago=plans['community-87'][0];
  assert.ok(chicago);
  assert.throws(()=>browserRequest({...chicago,headers:{'User-Agent':'Provider-required'}},null));
  assert.throws(()=>browserRequest({...chicago,method:'DELETE'},null));
  assert.throws(()=>browserRequest({...chicago,url:'http://localhost:8888'},null));
  assert.ok(count>2000&&requests>=count);
  assert.equal(special,4);
  for(const sid of ['community-24','community-41','community-54','community-1181','community-2637']){
    assert.ok(!original[sid]?.length&&testerGaps[sid]!=='manual',sid);
  }
  assert.equal(requests+rejected,2214);
  assert.equal(extension.localOnly.length,26);
  for(const id of extension.localOnly){
    assert.ok(original[id]?.length,id);
    assert.equal(plans[id].length,0,id);
  }
  for(const id of ['api-0158','api-0319','api-0121']){
    const preset=plans[id][0];
    assert.ok(preset);
    assert.equal(directURL(preset.url),null);
    assert.throws(()=>browserRequest({...preset,url:preset.url+'&key=invalid'}));
  }
  console.log(JSON.stringify({count,special,requests,rejected,partial,disabled}));
})().catch(err=>{console.error(err);process.exitCode=1});
""")

    def test_task_export_and_identity(self):
        node("const assert=require('node:assert/strict');\n"
             + section(self.ui, "const plans=", "\n")
             + section(self.runtime, "function attachGuideExport(", "function showTaskGuide(")
             + "const catalog=" + (dest/"pilot-catalog.v1.json").read_text() + ";\n"
             + r"""
const document={createElement:()=>({setAttribute(){}})};
let download,button,cases=0;
const downloadGuide=r=>download=r;
for(const g of Object.values(catalog.items)){
  for(const task of g.tasks){
    const user={url:'https://edited.invalid/',access:'secret marker'};
    attachGuideExport({prepend:btn=>button=btn},user,g,()=>task);
    button.onclick();
    assert.equal(download.service_id,g.stableId);
    assert.ok(download.notes.includes(task.name));
    const saved=task.sample||g.sample;
    if(saved?.request)assert.ok(download.notes.includes(saved.request));
    if(!saved)assert.ok(download.notes.includes(plans[g.stableId][task.preset].url));
    assert.doesNotMatch(JSON.stringify(download),/secret marker|edited\.invalid/);
    cases++;
  }
}
console.log(cases+' public task exports match the selected guide without entered data.');
""")

    def test_unavailable_and_nested_navigation(self):
        app=(Path(__file__).parent.parent/"app/web/app.js").read_text()
        node("const assert=require('node:assert/strict');\n"+
            section(app, "const parentDetails=", "async function openPage(")+r"""
const location={origin:'http://localhost:8777',assign(url){this.next=url}};
let destination='';
const document={referrer:''},history={state:{},length:2,back(){destination='parent'}};
const goBack=()=>destination='browse';
const back={},detail={querySelector:()=>back},libraryReturn=()=>'',active='';
for(const val of ['//evil.invalid','/directory/apis/../etc','/items/a/b','/items/%2F','https://other.invalid',
  '/record/api/../elsewhere','/record/api/%2Foutside','/record/api/a/b','/record/dataset/a?from=b',
  '/record/api/a#fragment','/record/api/a\n','/record/api/a\\outside','/record/x/a']){
  location.hash='#from='+encodeURIComponent(val);
  assert.equal(sourcePath(),'');
  returnFromDetail();
  assert.equal(destination,'browse');
}
for(const [path,label] of [
  ['/directory/apis/api-0001','directory'],['/items/community-0','guide'],['/directory/datasets/ogd-abc','directory'],
  ['/record/api/weather.provider.v2','record'],['/record/dataset/6609437bb958c37011684ca8','record'],
]){
  location.hash='#from='+encodeURIComponent(path);
  labelBack();
  assert.equal(back.textContent,'← Back to '+label);
  document.referrer='';
  returnFromDetail();
  assert.equal(location.next,path);
  document.referrer=location.origin+path;
  destination='';
  returnFromDetail();
  assert.equal(destination,'parent');
}
history.state={nested:true};
document.referrer='';
destination='';
labelBack();
returnFromDetail();
assert.equal(back.textContent,'← Back');
assert.equal(destination,'parent');
""")
