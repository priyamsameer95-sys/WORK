"""Exercise the request editor, including local/hosted boundaries, without provider traffic."""
import json
import unittest
from unittest.mock import patch

import serve
import test_json_default
from card_parts import here, dest
from request_rules import Invalid, prepare_plan, render
from test_browse import section
from test_serve import handler


class EditorRepair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_json_default.JsonDefaultTests.setUpClass()
        web = here.parent / 'app' / 'web'
        detail = (web / 'detail.js').read_text()
        cls.program = (
            section(detail, 'function copyBlock(', 'function table(')
            + test_json_default.JsonDefaultTests.program.replace(
                "out=()=>''", "out=(url,label)=>url+' '+label")
            + (here / 'post_trial.js').read_text()
            + section(detail, 'function drawOps(', 'function documentedInputs(')
        )

    run_js = test_json_default.JsonDefaultTests.run_js

    def test_local_relay_preserves_wire_text_and_rejects_invalid_data(self):
        wire = b' { "id":9007199254740993, "nested":[1.2030020010100000100001, "07"] } \n'
        for data, status in [(wire, 200), (b'{"value": NaN}', 502)]:
            serve.NEXT.clear()
            h = handler()
            h.headers['X-Preview-JSON'] = 'raw'
            with patch('serve.resolve', return_value='1.1.1.1'), \
                 patch('serve.curl', return_value=(0, data+b'\n200\tapplication/json')):
                h.do_POST()
            code, body, *_ = h.send_bytes.call_args.args
            self.assertEqual(code, status)
            if status == 200:
                result = json.loads(body)
                self.assertNotIn('data', result)
                self.assertEqual(result['rawJSON'], wire.decode())

    def test_json_tokens_and_csv_preserve_large_identifiers(self):
        self.run_js(r"""
const raw=' {"items":[{"id":9007199254740993,"value":1.2030020010100000100001,"name":"00074"}],'+
 '"edge":[9007199254740991,-9007199254740993,-0,1.0e+2,{"q":"\\\"15"}]} ';
const wire={};
const response=()=>new Response(raw,{headers:{'Content-Type':'application/json'}});
const readable=await directData(response(),wire);
assert.equal(wire.rawJSON,raw);
assert.equal(readable.replace(/\s/g,''),raw.replace(/\s/g,''));
assert.equal(prettyJSON('[[],{},[0],{"a":false}]'),JSON.stringify([[],{},[0],{a:false}],null,2));
globalThis.fetch=async()=>response();
const body=await (await hostedRead(plan)).json();
assert.equal(body.rawJSON,raw);
const projected=projectJSON(raw);
assert.equal(projected.edge[0],9007199254740991);
assert.deepEqual(projected.edge.slice(1,4),['-9007199254740993','-0','1.0e+2']);
assert.equal(projected.items[0].name,'00074');
assert.match(tableCSV(renderRows(projected)),/"9007199254740993","1.2030020010100000100001"/);
const pre={};
panel.querySelector=()=>pre;
globalThis.fetch=async(path,init)=>{
  assert.equal(init.headers['X-Preview-JSON'],'raw');
  return {ok:true,json:async()=>body};
};
await runLive();
assert.match(panel.html,/9007199254740993/);
assert.equal(pre.copySource,raw);
switchToTable();
assert.match(panel.html,/9007199254740993/);
assert.match(panel.html,/1.2030020010100000100001/);
await assert.rejects(directData(new Response('broken',{headers:{'Content-Type':'application/json'}})));
""")

    def test_dates_in_serialized_request_plans(self):
        groups = json.loads((dest / 'requests.json').read_text())
        kinds = set()
        for presets in groups.values():
            for preset in presets:
                p = prepare_plan(preset)
                for pair in p.get('dateRanges', []):
                    start, end = pair['start'], pair['end']
                    kind = next(f['type'] for f in p['fields'] if f['key'] == start)
                    kinds.add(kind)
                    dates = {'modis':['A2023365','A2024001','A2024060'],
                             'date':['2023-12-31','2024-01-01','2024-02-29'],
                             'compact':['20231231','20240101','20240229']}[kind]
                    render(p, {start:dates[0], end:dates[2]})
                    render(p, {start:dates[2], end:dates[2]})
                    with self.assertRaisesRegex(Invalid, 'end date'):
                        render(p, {start:dates[1], end:dates[0]})
        self.assertEqual(kinds, {'modis','date','compact'})
        self.run_js("""
const pair=[{start:'a',end:'b',maxDays:366}];
assert.equal(dateErrors(pair,{a:'2023-12-31',b:'2024-01-01'}).size,0);
assert.equal(dateErrors(pair,{a:'2024-02-29',b:'2024-02-29'}).size,0);
assert.match(dateErrors(pair,{a:'2024-03-01',b:'2024-02-29'}).get('b'),/after/);
assert.match(dateErrors(pair,{a:'2024-01-01',b:'2025-01-02'}).get('b'),/366/);
assert.equal(providerInput({type:'modis'},'2024-02-29'),'A2024060');
assert.equal(providerInput({type:'compact'},'2024-02-29'),'20240229');
""")

    def test_rain_presets_city_transitions_and_reset(self):
        self.run_js("""
const plans=JSON.parse(require('node:fs').readFileSync('requests.json'))['community-0'];
view={r:{},provider:'community-0',options:plans,i:3};
const inputs=plans[3].fields.map((field,i)=>({
  id:'param-'+i,validity:{valid:true},dataset:{field:i},setAttribute(){},focus(){}
}));
const form={querySelectorAll:()=>inputs,querySelector:()=>inputs[0]};
const grid={querySelectorAll:()=>[],insertAdjacentHTML(){
  inputs.forEach((x,i)=>x.value=displayInput(plans[view.i].fields[i]));
}};
Object.assign(nodes,{tryForm:form,trialFields:grid,viewCode:{},resetParams:{},announce:{},region:{},
  advancedParams:{},inputError:{}});
syncCode=()=>{};
createTrial({querySelector:()=>({})});
view.pickExample(3,{hourly:'precipitation'});
const change=(name,value)=>{
  inputs[plans[view.i].fields.findIndex(f=>f.key===name)].value=value;
  form.oninput({target:{hasAttribute:()=>true}});
};
change('forecast_hours','12');
for(const city of ['Bengaluru','Mumbai','New Delhi']){
  nodes.region.onchange({target:{value:city}});
  assert.equal(chosen().label,city);
  assert.equal(view.displayValues.hourly,'precipitation');
  assert.equal(view.displayValues.forecast_hours,'12');
  for(const code of Object.values(requestCode(chosen())))assert.match(code,/hourly=precipitation/);
}
change('hourly','temperature_2m');
assert.ok(view.customized);
nodes.resetParams.onclick();
assert.ok(!view.customized);
assert.equal(view.displayValues.hourly,'precipitation');
const rain=view.displayValues;
view.pickExample(0);
assert.equal(view.displayValues.hourly,'temperature_2m');
view.pickExample(0,{hourly:'precipitation'},rain);
globalThis.fetch=async(path,init)=>{
  assert.equal(JSON.parse(init.body).params.hourly,'precipitation');
  return {ok:true,json:async()=>({url:chosen().url,http:200,data:payload})}
};
await runLive();
assert.equal(view.response.http,200);
""")

    def test_direct_reasons_sandbox_and_recovery(self):
        self.run_js("""
const base='https://example.org/themes.json';
const pairs=Array(30).fill('lang=en').join('&');
assert.equal(directURL(base+'?'+pairs).href,base+'?'+pairs);
assert.match(inspectPublicURL(base+'?'+pairs+'&extra=1').error,/30/);
assert.match(inspectPublicURL(base+'?=x').error,/name/);
assert.match(inspectPublicURL(base+'?a=%broken').error,/syntax/);
assert.match(inspectPublicURL(base+'?q='+'a'.repeat(4096)).error,/4,096/);
const restricted=inspectPublicURL(base+'?api_key=TOPSECRET');
assert.ok(!restricted.url);
assert.doesNotMatch(restricted.error,/TOPSECRET/);
for(const code of Object.values(requestCode({url:directURL(base+'?lang=en').href}))){
  assert.match(code,/themes.json\\?lang=en/);
}
view.r.docs_url=base+'/docs';
assert.match(providerRecovery(plan),/Open request at provider/);
for(const opt of [{...plan,headers:{'x-v':'2'}},{...plan,method:'POST',body:'{"test":true}'}]){
  const recovery=providerRecovery(opt);
  assert.doesNotMatch(recovery,/Open request at provider/);
  assert.match(recovery,/Open provider documentation/);
  assert.match(recovery,/Copy full request/);
  assert.match(recovery,opt.body?/--data-raw/:/x-v: 2/);
}
""")

    def test_table_limits_and_zero_rows(self):
        self.run_js("""
for(const n of [319,320,321]){
  const value='a'.repeat(n-1)+'🌏';
  const cell=tableValue(value);
  assert.equal(cell.includes('Copy value'),n===321);
  assert.ok(cell.includes(value));
}
const long='a'.repeat(319)+'🌏'+'b';
const html=csvPreview('a,'+'h'.repeat(91)+'\\n1,'+long).html;
assert.equal(html.match(/Copy value/g).length,2);
assert.ok(!html.includes('�'));
assert.ok(html.includes(long));
const button=nodes.downloadTable={},summary=nodes.exportSummary={};
bindSpreadsheet({rows:[],n:0,cols:[]},{saved:true});
assert.ok(button.disabled);
assert.match(summary.textContent,/Clear the centre filter/);
bindSpreadsheet({rows:[{id:1}],n:1,cols:[['Centre ID','id']]},{saved:false});
assert.ok(!button.disabled);
assert.match(summary.textContent,/Live table · 1 row · Centre ID/);
const html2=renderRows({items:Array(11).fill({a:1,b:2,c:3,d:4,e:5,f:6})}).html;
assert.match(html2,/Showing the first 10 rows/);
assert.match(html2,/Showing 5 fields/);
""")

    def test_copy_timers_selection_fallback_and_old_result(self):
        self.run_js("""
let copied,finish,selected;
const button={textContent:'Copy URL',isConnected:true};
const fold={open:false};
const pre={textContent:'Shown',copySource:'exact raw',isConnected:true,closest:()=>fold};
const clipboard={writeText:async s=>{copied=s}};
Object.defineProperty(globalThis,'navigator',{value:{clipboard},configurable:true});
const timers=new Set();
globalThis.setTimeout=callback=>{timers.add(callback);return callback};
globalThis.clearTimeout=timer=>timers.delete(timer);
await copyText(button,pre);
await copyText(button,pre);
assert.equal(copied,'exact raw');
assert.equal(button.textContent,'Copied');
assert.equal(timers.size,1);
[...timers][0]();
assert.equal(button.textContent,'Copy URL');
clipboard.writeText=()=>new Promise(done=>finish=done);
const old=copyText(button,pre);pre.copySource='updated';finish();await old;
assert.equal(button.textContent,'Copy URL');
globalThis.document={createRange:()=>({selectNodeContents:n=>selected=n.textContent})};
globalThis.getSelection=()=>({removeAllRanges(){},addRange(){}});
clipboard.writeText=async()=>{throw Error('Denied')};
await copyText(button,pre);
assert.equal(selected,'updated');
assert.ok(fold.open);
assert.equal(button.textContent,'Selected');
resetCopy(button);
assert.equal(button.textContent,'Copy URL');
""")

    def test_cancel_and_stale_results(self):
        self.run_js("""
const status=nodes.trialStatus={dataset:{},removeAttribute(){}};
let resolve;
globalThis.fetch=()=>new Promise(done=>resolve=done);
const late=runLive();
assert.match(status.textContent,/Waiting/);
cancelTrial();
view.response={cancelled:true};
paintResponse();
resolve({ok:true,json:async()=>({url,http:200,data:payload})});
await late;
assert.match(status.textContent,/cancelled/);
assert.equal(view.response.http,undefined);
view.response={error:'Provider offline'};
paintResponse();
assert.equal(status.dataset.signal,'del');
assert.match(status.textContent,/Provider offline/);
""")

    def test_endpoint_counts_keyboard_and_clear(self):
        self.run_js("""
let operations=Array.from({length:58},(_,i)=>({op:{method:'GET',path:'/items/'+i}})),
  opRendered=[],shownOps=0,focused;
const normalize=s=>s.toLowerCase(),pill=()=>'',svg=()=>'';
const clear={},area=nodes.ops={children:[],appendChild(x){this.children.push(x)},
  set innerHTML(v){this.children=[]},querySelector:()=>clear};
Object.assign(nodes,{opCount:{},opMore:{},backToFilter:{},filterOps:{value:'',focus(){focused='filter'}}});
globalThis.document={createElement(){
  const index=area.children.length;
  return {querySelector:()=>({focus(){focused=index},scrollIntoView(){}}),addEventListener(){}};
}};
drawOps();
for(const [visible,first] of [[16,undefined],[32,16],[48,32],[58,48]]){
  if(visible>16)drawOps(false);
  assert.ok(nodes.opCount.textContent.includes(visible+' shown · 58 matching · 58 total'));
  assert.equal(focused,first);
}
assert.ok(nodes.opMore.hidden);
nodes.filterOps.value='zzzzz';
drawOps();
assert.match(nodes.opCount.textContent,/0 shown · 0 matching/);
clear.onclick();
assert.equal(focused,'filter');
assert.equal(area.children.length,16);
""")


    def test_field_errors_open_folds_focus_and_clear(self):
        self.run_js("""
const fields=[{...field,key:'a',label:'First'},{...field,key:'b',label:'Second'}];
plan.fields=fields;
const fold={open:false};
let focused;
const inputs=fields.map((_,i)=>({
  id:'param-'+i,dataset:{field:i},validity:{valid:true},
  closest:()=>fold,focus(){focused=i},setAttribute(k,v){this[k]=v}
}));
const form={querySelectorAll:()=>inputs,querySelector:()=>inputs[0]};
const grid={querySelectorAll:()=>[],insertAdjacentHTML(){inputs.forEach(n=>n.value='2')}};
const links=[];
const summary={set textContent(v){this.text=v;links.length=0},get textContent(){return this.text},append(node){links.push(node)}};
Object.assign(nodes,{tryForm:form,trialFields:grid,viewCode:{},resetParams:{},announce:{},region:{},
  advancedParams:{},inputError:summary,'param-0-error':{},'param-1-error':{}});
globalThis.document={createElement:()=>({setAttribute(){}})};
syncCode=()=>{};
createTrial({querySelector:()=>({})});
const edit=()=>form.oninput({target:{hasAttribute:()=>true}});
inputs[0].value='';inputs[1].value='';
edit();
assert.ok(view.invalid);
assert.ok(nodes.goLive.disabled);
assert.equal(links.length,2);
assert.ok(fold.open);
links[1].onclick();
assert.equal(focused,1);
assert.match(nodes['param-1-error'].textContent,/Second/);
inputs[1].value='9';edit();
assert.ok(nodes['param-1-error'].hidden);
assert.equal(links.length,1);
nodes.resetParams.onclick();
assert.equal(focused,0);
assert.ok(!view.invalid&&!nodes.goLive.disabled);
for(const f of fields)assert.match(parameterControl(f,1),/aria-describedby="param-1-error"/);
""")

    def test_manual_edits_duplicate_rows_repair_reset_and_stale_fetch(self):
        self.run_js("""
let focused,sent;
const control=()=>({setAttribute(k,v){this[k]=v},focus(){focused=this}});
const field=nodes.publicURL=control();
nodes.paramBudget={};
const grid={children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]}};
const add=control(),button={},reset={},clear={},pre={};
const status={dataset:{},removeAttribute(){}};
const snippets={replaceChildren(){this.innerHTML=''}},custom={querySelector:()=>snippets};
const output={replaceChildren(){this.innerHTML=''},querySelector:()=>pre};
const form={querySelector:q=>({'[type=submit]':button,'[type=reset]':reset,'.addParam':add,'.clearURL':clear})[q]};
const container={querySelector:q=>({form,'.queryRows':grid,'.jsonView':output,'.directStatus':status,'.customCode':custom})[q]};
globalThis.document={createElement(tag){
  if(tag!=='div')return container;
  const inputs=[control(),control()],remove=control();
  return {...control(),inputs,button:remove,querySelectorAll:()=>inputs,
    querySelector:q=>q==='button'?remove:inputs[0],
    get nextElementSibling(){return grid.children[grid.children.indexOf(this)+1]},
    get previousElementSibling(){return grid.children[grid.children.indexOf(this)-1]},
    remove(){grid.children.splice(grid.children.indexOf(this),1)}};
}};
const event={preventDefault(){}};
const base='https://example.org/themes.json';
manualTrial({after(){}},base,true);
add.onclick();
assert.ok(button.disabled);
assert.equal(focused,grid.children[0].inputs[0]);
assert.match(status.textContent,/name/);
grid.children[0].inputs[0].value='lang';
grid.children[0].inputs[1].value='en';
grid.oninput();
assert.ok(!button.disabled);
assert.equal(field.value,base+'?lang=en');
assert.equal(snippets.innerHTML.match(/themes.json\\?lang=en/g).length,4);
let done;
globalThis.fetch=async url=>{sent=url;return new Promise(resolve=>done=resolve)};
const late=form.onsubmit(event);
assert.equal(sent,field.value);
add.onclick();
assert.match(status.textContent,/cancelled/);
done({ok:true});await late;
assert.equal(output.innerHTML,'');
grid.children[1].inputs[0].value='lang';
grid.oninput();
assert.equal(grid.children[1].button['aria-label'],'Remove parameter 2 · lang');
const keep=grid.children[1];
grid.children[0].button.onclick();
assert.equal(focused,keep.inputs[0]);
assert.equal(keep.button['aria-label'],'Remove parameter 1 · lang');
keep.button.onclick();
assert.equal(focused,add);
field.value=base+'?'+Array(31).fill('x=1').join('&');field.oninput();
assert.ok(button.disabled&&add.disabled&&custom.hidden);
assert.match(status.textContent,/at most 30/);
grid.children[30].button.onclick();
assert.ok(!button.disabled&&add.disabled);
grid.children[29].button.onclick();
assert.ok(!add.disabled);
field.value='not a valid URL';field.oninput();
assert.ok(button.disabled&&custom.hidden);
clear.onclick();
assert.equal(focused,field);assert.equal(field.value,'');
form.onreset(event);
assert.equal(focused,field);assert.equal(field.value,base);
assert.ok(reset.hidden);
assert.ok(!button.disabled);
globalThis.fetch=async()=>new Response('{"value":9007199254740993}',{headers:{'Content-Type':'application/json'}});
await form.onsubmit(event);
assert.equal(pre.copySource,'{"value":9007199254740993}');
assert.match(status.textContent,/HTTP 200 · GET/);
assert.equal(status.dataset.signal,'get');
""")

    def test_public_post_resets_cancel_and_focus(self):
        self.run_js("""
const selects=[],status={dataset:{},removeAttribute(){}},btn={},reset={},request={},pre={};
let focused,sent;
const output={replaceChildren(){this.innerHTML=''},querySelector:()=>pre};
const form={querySelector:q=>({'.paramGrid':{append(){}},'[type=submit]':btn,'[type=reset]':reset})[q]};
const container={querySelector:q=>({form,'details div':request,'.jsonView':output,'.directStatus':status})[q]};
globalThis.Option=class {constructor(title,value){this.value=value}};
globalThis.document={createElement(tag){
  if(tag==='section')return container;
  if(tag==='label')return {append(){}};
  const select={add(o){this.value??=o.value},focus(){focused=this}};
  selects.push(select);return select;
}};
postTrial({after(){}},{service_id:'api-0217',access:'No key',method:'POST',
  url:'https://api.entur.io/journey-planner/v3/graphql',docs_url:'https://example.org/docs'});
const event={preventDefault(){}};
selects[0].value='269';form.onchange();
assert.match(request.innerHTML,/StopPlace:269/);
let done;
globalThis.fetch=async(url,init)=>{sent=init;return new Promise(resolve=>done=resolve)};
const late=form.onsubmit(event);
assert.equal(sent.method,'POST');
assert.match(sent.body,/StopPlace:269/);
form.onreset(event);
assert.match(status.textContent,/Request cancelled.*Inputs restored/);
assert.equal(focused,selects[0]);assert.ok(reset.hidden);
assert.match(request.innerHTML,/StopPlace:337/);
done({ok:true});await late;
assert.equal(output.innerHTML,'');
globalThis.fetch=async()=>new Response('{"id":9007199254740993}',{headers:{'Content-Type':'application/json'}});
await form.onsubmit(event);
assert.equal(pre.copySource,'{"id":9007199254740993}');
assert.match(status.textContent,/HTTP 200 · POST/);
selects[0].value='269';form.onchange();
globalThis.fetch=async()=>new Response('Unavailable',{status:503});
await form.onsubmit(event);
assert.match(status.textContent,/HTTP 503/);
assert.match(output.innerHTML,/https:\/\/example.org\/docs Open provider documentation/);
assert.match(output.innerHTML,/Copy full request[\s\S]*ET-Client-Name: commonindices-apitester/);
assert.match(output.innerHTML,/--data-raw[\s\S]*StopPlace:269/);
assert.doesNotMatch(output.innerHTML,/Open request at provider/);
""")

    def test_hide_reselect_switch_and_restore_each_task(self):
        source = (here / 'guide.js').read_text()
        self.run_js(source[source.index('function showTaskGuide('):] + """
const g=JSON.parse(require('node:fs').readFileSync('source/journey/pilot_guides.json'))['community-0'];
const modelForApi=()=>({}),head=[],resultIcon=()=>'',svg=()=>'';
const guideReason=()=>'',guideLinks=()=>'',guideSample=()=>'',initialTask=g=>g.tasks[0],
      rememberTask=()=>{},attachGuideExport=()=>{};
const buttons=g.tasks.map(()=>({setAttribute(k,v){this[k]=v},getAttribute(k){return this[k]}}));
const toggle={setAttribute(){}},preview={querySelectorAll:()=>[]},slot={append(){}},benefit={};
const host={querySelectorAll:()=>buttons,querySelector:q=>({
  '.taskControls':slot,'.guideAction':{querySelector:()=>toggle},'.taskPreview':preview,'.taskBenefit':benefit
})[q]||{}};
const trial={querySelector:()=>null,scrollIntoView(){}};
const root={replaceChildren(){},children:[trial],querySelector:q=>q==='#trial'?trial:null};
globalThis.document={createElement:()=>host};
view.options=JSON.parse(require('node:fs').readFileSync('requests.json'))['community-0'];
let picks=0;
view.pickExample=(i,params,values)=>{
  picks++;view.i=i;view.displayValues=values||{...params};clearResponse();
};
showTaskGuide(root,view,g);
assert.equal(picks,1);
toggle.onclick();
view.displayValues.hourly='cloud_cover';
view.response={http:200,data:payload};
buttons[0].onclick();
assert.equal(picks,1);
assert.equal(view.response.http,200);
view.controller=new AbortController();
toggle.onclick();
assert.ok(slot.hidden&&view.controller&&!view.controller.signal.aborted);
view.controller=null;
buttons[1].onclick();
assert.equal(view.displayValues.hourly,'precipitation');
assert.equal(benefit.textContent,g.tasks[1].benefit);
view.displayValues.forecast_hours='24';
buttons[0].onclick();
assert.equal(view.displayValues.hourly,'cloud_cover');
assert.equal(view.response.http,200);
buttons[1].onclick();
assert.equal(view.displayValues.forecast_hours,'24');
assert.equal(view.response,null);
""")

    def test_endpoint_disclosure_and_guide_provenance(self):
        source = (here / 'guide.js').read_text()
        self.run_js(section(source,'function guideSample(', 'function attachGuideExport(') + """
globalThis.svg=()=>'';globalThis.methodSignal=()=> 'get';
const holder={};
endpoint(holder,'https://example.org/?long='+'x'.repeat(900),'GET');
assert.equal(holder.innerHTML.match(/<summary>/g).length,1);
assert.match(holder.innerHTML,/Request URL/);
assert.ok(holder.innerHTML.includes('x'.repeat(900)));
assert.match(holder.innerHTML,/Copy URL/);
const shortDay=d=>d;
const sample={kind:'number',value:0,observed:'2024-02-29',request:'url',caption:'Measured',source:'https://example.org/'};
const guide={sample,responseExcerpts:{url:{captured:'2025-01-01',data:{value:0}}}};
assert.match(guideSample(guide,{}),/Captured 2025-01-01 · Observed 2024-02-29/);
assert.match(guideSample({sample},{}),/Capture date unavailable · Observed 2024-02-29/);
""")
