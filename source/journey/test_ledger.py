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
