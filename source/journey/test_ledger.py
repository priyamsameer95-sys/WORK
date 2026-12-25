"""Exercise delegated result keys and tab motion from the browser source in Node."""
import subprocess
import unittest
from pathlib import Path


class LedgerTests(unittest.TestCase):
    def run_js(self, assertions):
        source = Path(__file__).with_name('browse.js').read_text(encoding='utf-8')
        setup = """
const assert = require('node:assert/strict');
let ime=false, rows=[], focused=null;
const events={};
const results={
  addEventListener(type, fn){events[type]=fn},
  querySelectorAll(selector){
    assert.match(selector,/\\.rc-next/);
    assert.match(selector,/button\\[data-places\\]/);
    return rows;
  }
};
const document={querySelector:()=>({addEventListener(){}})};
function row(){return {focus(){focused=this},closest(){return this.hidden?this:null}}}
function key(target, name, expected=null, flags={}){
  focused=null;
  let cancelled=false;
  events.keydown({target,key:name,...flags,preventDefault(){cancelled=true}});
  assert.equal(focused,expected);
  assert.equal(cancelled,expected!==null);
}
"""
        result = subprocess.run(['node', '-'], input=setup+source+'\n'+assertions,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_move_only_between_current_visible_rows(self):
        self.run_js("""
const api=row(), dataset=row(), country=row(), other=row();
key(results,'ArrowDown');
rows=[api];
key(results,'ArrowDown',api);
key(api,'ArrowUp');
key(api,'ArrowDown');
rows.push(dataset);
key(api,'ArrowDown',dataset);
key(dataset,'ArrowUp',api);
key(dataset,'ArrowDown');
rows=[country,{...row(),hidden:true},{...row(),disabled:true},other];
key(api,'ArrowDown');
key(country,'ArrowDown',other);
key(other,'ArrowUp',country);
results.hidden=true;
key(country,'ArrowDown');
""")

    def test_leave_other_controls_and_shortcuts_alone(self):
        self.run_js("""
rows=[row(),row()];
for(const keyName of ['Enter','Tab','ArrowLeft','ArrowRight','Escape',' '])
  key(rows[0],keyName);
for(const flag of ['defaultPrevented','isComposing','ctrlKey','altKey','shiftKey','metaKey'])
  key(rows[0],'ArrowDown',null,{[flag]:true});
for(const tagName of ['INPUT','SELECT','BUTTON','TEXTAREA','A'])
  key({tagName},'ArrowDown');
ime=true;
key(rows[0],'ArrowDown');
""")

    def test_motion_respects_reduced_motion_and_zero_width(self):
        self.run_js("""
let reduced=true, timing;
const matchMedia=()=>({matches:reduced});
results.querySelector=()=>({
  getBoundingClientRect:()=>({left:120,width:72}),querySelector:()=>null,append(){}
});
document.createElement=()=>({animate(frames,options){timing=options}});
moveIndicator({left:10,width:64});
assert.equal(timing,undefined);
reduced=false;
moveIndicator({left:10,width:0});
assert.equal(timing,undefined);
moveIndicator({left:10,width:64});
assert.deepEqual(timing,{duration:220,easing:'cubic-bezier(0.2, 0, 0, 1)'});
""")

    def test_preserve_results_when_switching_lens(self):
        self.run_js("""
const previous={ids:[33,12,6]};
matches=previous;
const spoken=[];
function say(msg){spoken.push(msg)}
results.dataset={};
results.querySelectorAll=()=>[];
assert.match(lensMarkup(),/lens-everyone" aria-pressed="true"/);
applyLens('dev');
assert.equal(matches,previous);
assert.equal(results.dataset.lens,'dev');
assert.match(lensMarkup(), /lens-dev" aria-pressed="true"/);
applyLens('everyone');
assert.equal(results.dataset.lens,'everyone');
assert.equal(spoken.length,2);
""")

    def test_lens_change_invalidates_pending_copy(self):
        self.run_js("""
const spoken=[];
const say=message=>spoken.push(message);
const ledgerEndpoint=()=> 'https://example.org/data';
const card={dataset:{listing:'sample'},querySelector:()=>null};
const button={isConnected:true,closest:()=>card,setAttribute(){this.copied=true},
  removeAttribute(){this.copied=false}};
results.dataset={};
results.querySelectorAll=selector=>selector==='.rc-transfer'?[button]:[];
let finish;
Object.defineProperty(globalThis,'navigator',{value:{clipboard:{
  writeText:()=>new Promise(resolve=>finish=resolve)
}},configurable:true});
(async()=>{
  const pending=copyLedgerRequest(button);
  applyLens('dev');
  applyLens('everyone');
  finish();
  await pending;
  assert.equal(button.copied,false);
  assert.equal(spoken.length,2);
})().catch(error=>{console.error(error);process.exitCode=1});
""")

    def test_copy_only_for_documented_public_get_examples(self):
        source=Path(__file__).with_name("result.js").read_text(encoding="utf-8")
        app=(Path(__file__).parent.parent/"app/web/app.js").read_text(encoding="utf-8")
        self.run_js(app[app.index("function href("):app.index("function out(")]
                    + source[source.index("function ledgerEndpoint("):source.index("function ledgerAccess(")]
                    + """
const cardIndex={api:{sample:{6:'No API key required',9:true}}};
const ok={url:'https://api.example.org/forecast?hours=4&days=2',evidence:'Original example'};
const plans={sample:[ok]};
assert.equal(ledgerEndpoint('sample'),ok.url);
for (const patch of [{method:'POST'},{headers:{Authorization:'required'}},{body:{}},{evidence:''},
  {url:ok.url+'&api_key=notPublic'}, {url:ok.url+'&%74oken=fake'}, {url:ok.url+'#fragment'},
  {url:'https://user@example.org/path'},{url:'https://example.org/{city}'},
  {url:"https://example.org/path'unsafe"},{url:'http://localhost:8766/'}]){
  plans.sample[0]={...ok,...patch};
  assert.equal(ledgerEndpoint('sample'),'');
}
plans.sample[0]=ok;
cardIndex.api.sample[6]='Check access';
assert.equal(ledgerEndpoint('sample'),'');
""")

    def test_partial_page_retries_first_failed_record_in_place(self):
        self.run_js("""
const spoken=[], targets={};
const el=id=>targets[id];
const say=msg=>spoken.push(msg), count=String;
let html='',fail=true;
renderCard=async(kind,id)=>{if(fail&&id===18)throw Error('broken page');return '<p>'+id+'</p>'};
const holder={outerHTML:''};
targets.datasetResults={insertAdjacentHTML:(where,text)=>{html+=text}};
const button={setAttribute(){},removeAttribute(){},getAttribute(){},isConnected:true,closest:()=>holder};
targets['more-d']=document.activeElement=button;
targets['hit-d19']=row();
targets['hit-d18']=row();
matches={d:{ids:[17,18,19,20]}};
shown={d:1};
(async()=>{
  await addPage('d',2,paintNumber,true);
  assert.equal(focused,targets['hit-d19']);
  assert.match(html,/data-act="retryRow:d18"/);
  assert.match(spoken[0],/^1 more result\. 1 failed/);
  assert.equal(shown.d,3);
  assert.equal(button.hidden,false);
  fail=false;
  targets['retry-d18']=button;
  await retryRecord('d18');
  assert.equal(focused,targets['hit-d18']);
  assert.equal(holder.outerHTML,'<p>18</p>');
  assert.equal(shown.d,3);
})().catch(e=>{console.error(e);process.exitCode=1});
""")

    def test_scope_aware_menu_and_filter_visibility(self):
        self.run_js("""
const active='water';
const scope={tab:'apis',country:'India',guides:false,try:true,access:'No API key'};
const facetKeys=['country','topic','access','type'];
assert.equal(tabURL('explore',true),'#q=water&tab=explore&country=India&access=No+API+key&guides=1&try=1');
assert.equal(scope.tab,'apis');
const current={rules:[]},cardLive=true;
const facetLabels={country:'Country',access:'Access',type:'Format',topic:'Topic'};
const facets={values:{country:['India'],topic:['Water'],access:['No API key'],type:['JSON']}};
const none={ids:[],totals:{country:[0],topic:[0],access:[0],type:[0]}};
const esc=String,count=String,svg=()=>'',action=(k,label)=>label;
results.dataset={};
const filters=filterMarkup({s:none,d:none});
assert.match(filters,/aria-controls="facetPanel"/);
assert.match(filters,/Remove Country · India/);
assert.match(filters,/Clear filters/);
assert.doesNotMatch(filters,/disabled|f-topic|f-type/);
const controls={};
const el=id=>controls[id];
controls.facetPanel={};
controls.activeFilters={};
controls.extraFilters={setAttribute(){},focus(){focused=this}};
showFilterPanel(true);
assert.equal(controls.facetPanel.hidden,false);
assert.equal(controls.activeFilters.hidden,true);
showFilterPanel(false);
assert.equal(focused,controls.extraFilters);
assert.equal(controls.facetPanel.hidden,true);
""")

    def test_switching_to_datasets_removes_the_tester_filter(self):
        self.run_js("""
const modes={all:'All',apis:'APIs',datasets:'Datasets'};
const facetKeys=['country','topic','access','type'];
let scope={tab:'apis',country:'India',guides:false,try:true}, active='', ready=true, routeVersion=0;
const q={value:'',removeAttribute(){},blur(){}}, clear={}, detail={}, productTitle='Catalog';
const noop=()=>{};
const cancelTrial=noop, closeList=noop, placeholder=noop, scrollY=0;
const location={hash:'#tab=apis&country=India&try=1'};
const history={state:{search:true,focused:''},replaceState(state,unused,url){this.state=state;if(url)location.hash=url},
  pushState(state,unused,url){this.state=state;location.hash=url}};
const window={scrollTo(){}};
const el=()=>null;
document.activeElement={};
document.body={classList:{remove(){}}};
const facets={s:{ids:[0]},d:{ids:[1,2,3]}};
let painted;
paintResults=(version,options)=>painted=options;
switchTab('datasets');
assert.equal(scope.try,false);
assert.equal(location.hash,'#tab=datasets&country=India');
assert.equal(painted.needsDatasets,true);
assert.deepEqual(lookupCache.ids,[1,2,3]);
scope={...scope,try:true};
location.hash='#tab=datasets&country=India&try=1';
search('',false,{browse:true,restore:true});
assert.equal(location.hash,'#tab=datasets&country=India');
assert.equal(painted.needsDatasets,true);
""")
