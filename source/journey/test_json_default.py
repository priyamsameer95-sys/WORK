"""Exercise the actual preview renderers and form callbacks offline in Node."""
import subprocess
import unittest

from card_parts import dest, here
from test_browse import section


class JsonDefaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        web = here.parent / 'app' / 'web'
        cls.program = (
            section((web / 'input.js').read_text(), 'const esc =', 'const searchIdeas')
            + section((web / 'app.js').read_text(), 'const count =', 'function href')
            + section((web / 'app.js').read_text(), 'const action =', 'const meta')
            + section((web / 'detail.js').read_text(), 'const has =', 'function copyBlock')
            + '\n'.join((here / name).read_text() for name in
                        ['readings.js', 'editor.js', 'direct.js', 'preview.js'])
            + r"""
const assert=require('node:assert/strict');
const examples={}, cardLive=true, say=()=>{}, out=()=>'', announcer=null;
const history={state:{},replaceState(){}},detail={querySelector:()=>null};
const url='https://example.org/v1?limit=2';
const field={key:'limit',label:'Rows',default:'2',type:'integer'};
const plan={url,label:'First',format:'json',fields:[field]};
view={r:{},i:0,provider:'demo',options:[plan,{...plan,url:url+'&page=2',label:'Second'}]};
const payload={items:[{id:0,name:'<safe>'},{id:1,name:null}],meta:{count:2}};
const panel={
  setAttribute(){},replaceChildren(){this.innerHTML=''},
  set innerHTML(html){
    this.html=html;
    this.buttons=Array.from(html.matchAll(/<button [^>]*aria-pressed="(\w+)"[^>]*>(\w+)<\/button>/g),
      ([,state,name])=>({state,name,focus(){}}));
  },
  querySelectorAll:()=>panel.buttons
};
const nodes={responsePanel:panel,goLive:{focus(){}},loadExample:{}};
const el=id=>nodes[id];
const formats=()=>panel.buttons.map(b=>b.name+':'+b.state);
function verifyJSON(data){
  assert.ok(panel.html.includes(code(JSON.stringify(data,null,2),'Copy JSON')));
  assert.ok(!panel.html.includes('<table'));
  assert.ok(!panel.html.includes('<safe>'));
}
function switchToTable(){
  assert.deepEqual(formats(),['JSON:true','Table:false']);
  panel.buttons[1].onclick();
  assert.deepEqual(formats(),['JSON:false','Table:true']);
  assert.match(panel.html,/<table>/);
}
(async()=>{
""")

    def run_js(self, body):
        result = subprocess.run(
            ['node', '-'], input=self.program + body +
            '\n})().catch(e=>{console.error(e);process.exit(1)});\n',
            text=True, capture_output=True, cwd=dest, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])

    def test_saved_examples_and_retry(self):
        self.run_js("""
examples[url]=payload;
paintResponse();
assert.match(panel.html,/Saved example/);
verifyJSON(payload);
switchToTable();
panel.buttons[0].onclick();
verifyJSON(payload);
switchToTable();
view.response={error:'Offline'};
paintResponse();
assert.match(panel.html,/Show saved example/);
nodes.loadExample.onclick();
verifyJSON(payload);
delete examples[url];
view.r={variants:[{url,sample:payload}]};
paintResponse();
assert.match(panel.html,/Saved excerpt/);
verifyJSON(payload);
""")

    def test_edit_reset_task_change_and_live_rerun(self):
        self.run_js("""
// Only the form fields and format buttons need DOM stand-ins.
syncCode=()=>{};
const input={value:'2',validity:{valid:true},dataset:{field:0},setAttribute(){},focus(){}};
const form={querySelectorAll:()=>[input],querySelector:()=>input};
const grid={parentNode:form,querySelectorAll:()=>[],insertAdjacentHTML(){input.value='2'}};
Object.assign(nodes,{tryForm:form,trialFields:grid,viewCode:{},resetParams:{},announce:{},
  region:{},advancedParams:{},inputError:{}});
examples[url]=payload;
examples[url+'&page=2']=[{second:true}];
examples[url.replace('2','3')]=[{edited:true}];
createTrial({querySelector:()=>({})});
verifyJSON(payload);
switchToTable();
input.value='3';
form.oninput({target:{hasAttribute:()=>true}});
verifyJSON([{edited:true}]);
switchToTable();
nodes.resetParams.onclick();
verifyJSON(payload);
switchToTable();
view.pickExample(1);
verifyJSON([{second:true}]);
switchToTable();
globalThis.fetch=async()=>({ok:true,json:async()=>({url:chosen().url,http:200,data:payload})});
await runLive();
assert.match(panel.html,/Live response/);
verifyJSON(payload);
switchToTable();
await runLive();
verifyJSON(payload);
""")

    def test_non_tabular_json_and_direct_requests(self):
        self.run_js("""
for(const data of [null,0,false,'text',[],{}, {nested:{items:[1,2]}}]){
  examples[url]=data;
  paintResponse();
  verifyJSON(data);
  assert.deepEqual(formats(),[]);
  assert.ok(!panel.html.includes('Open JSON'));
}
for(const mime of ['application/json','application/geo+json; charset=utf-8']){
  const body=new Response(JSON.stringify(payload),{headers:{'Content-Type':mime}});
  assert.equal(await directData(body),JSON.stringify(payload,null,2));
}
""")

    def test_csv_and_xml_preserve_existing_controls(self):
        self.run_js("""
plan.format='csv';
view.response={http:200,data:'id,name\\n1,India'};
paintResponse();
assert.deepEqual(formats(),['Table:true','CSV:false']);
assert.match(panel.html,/<table>/);
panel.buttons[1].onclick();
assert.ok(panel.html.includes(code(view.response.data,'Copy CSV')));
plan.format='xml';
view.response={http:200,data:'<xml/>'};
paintResponse();
assert.deepEqual(formats(),[]);
assert.ok(panel.html.includes(code(view.response.data,'Copy XML')));
""")

    def test_every_archived_request(self):
        self.run_js("""
const page=require('node:fs').readFileSync('index.html','utf8');
const line=page.split('\\n').find(x=>x.startsWith('const plans='));
const [plansText,exampleText]=line.slice('const plans='.length,-1).split(', examples=');
Object.assign(examples,JSON.parse(exampleText));
let seen=0;
for(const [id,options] of Object.entries(JSON.parse(plansText))){
  options.forEach((option,i)=>{
    if(!Object.hasOwn(examples,option.url))return;
    view={r:id.startsWith('water-')?{variants:[]}: {},i,provider:id,options};
    paintResponse();
    verifyJSON(examples[option.url]);
    if(panel.buttons.length)switchToTable();
    seen++;
  });
}
assert.ok(seen>0);
""")
