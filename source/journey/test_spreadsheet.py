"""Offline checks for the prepared-response CSV and elapsed-time controls."""
import unittest

import test_json_default


class SpreadsheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the same small DOM and real JS sources as the JSON-first tests.
        test_json_default.JsonDefaultTests.setUpClass()
        cls.program = test_json_default.JsonDefaultTests.program

    run_js = test_json_default.JsonDefaultTests.run_js

    def test_csv_encoding_and_spreadsheet_text(self):
        self.run_js(r"""
const values={a:'Delhi, "India"\nदिल्ली',b:0,c:null,d:false,e:-2.4};
const csv=tableCSV({rows:[values],cols:Object.keys(values).map(k=>[k,k])});
assert.equal(csv,'\uFEFF"a","b","c","d","e"\r\n"Delhi, ""India""\nदिल्ली","0","","false","-2.4"\r\n');
for(const risky of ['=1+1','+SUM(A1)','-1+2','@name','\t +1','\r\n=1','\u200b=1','＝1','﹣1+1']){
  const body=tableCSV({cols:[[risky,'v']],rows:[{v:risky},{v:'-12.0'}]});
  assert.equal(body,'\uFEFF"\''+risky+'"\r\n"\''+risky+'"\r\n"-12.0"\r\n');
}
""")

    def test_tabular_exports_use_all_matching_rows_and_numeric_values(self):
        self.run_js(r"""
const items=Array.from({length:14},(_,i)=>({id:i,name:'Name '+i}));
const result=renderRows({items});
assert.doesNotMatch(result.html,/Name 13/);
assert.match(tableCSV(result),/"Name 13","13"/);
view.provider='community-1';
assert.match(tableCSV(renderRows([{},[{country:{value:'India'},date:'2020',value:1200000}]])),/"1200000"/);
view.provider='community-0';
const hourly={time:['2026-01-01T00:00'],temperature_2m:[0]};
assert.match(tableCSV(renderRows({hourly})),/"2026-01-01T00:00","0"/);
view.provider='in-reclaim-cpi';
const centres=[{id:1,title:'Delhi'},{id:2,title:'Mumbai'}];
view.centreFilter='mum';
const filtered=tableCSV(renderRows({centres}));
assert.match(filtered,/Mumbai/);
assert.doesNotMatch(filtered,/Delhi/);
""")

    def test_download_uses_current_response_and_real_timing_only(self):
        self.run_js(r"""
const button=nodes.downloadTable={};
let file,blob,clicked=false;
globalThis.document={createElement:()=>file={click(){clicked=true},remove(){}},body:{append(){}}};
URL.createObjectURL=value=>{blob=value;return 'blob:local'};
URL.revokeObjectURL=()=>{};
const timer=setTimeout;
globalThis.setTimeout=callback=>callback();
examples[url]=payload;
paintResponse();
verifyJSON(payload);
assert.match(panel.html,/Download table CSV/);
assert.doesNotMatch(panel.html,/ ms|HTTP /);
button.onclick();
assert.ok(clicked);
assert.match(file.download,/demo-saved\.csv$/);
assert.match(await blob.text(),/"<safe>","0"/);
globalThis.setTimeout=timer;
const clock=[50,175];
globalThis.performance={now:()=>clock.shift()};
globalThis.fetch=async()=>({ok:true,json:async()=>({url,http:200,data:payload})});
await runLive();
assert.match(panel.html,/Live response.*HTTP 200 · 125 ms/s);
verifyJSON(payload);
switchToTable();
assert.match(panel.html,/Download table CSV/);
for(const data of [null,{},[],{nested:{items:[]}}]){
  view.response={data,http:200};
  paintResponse();
  verifyJSON(data);
  assert.doesNotMatch(panel.html,/Download table CSV| ms/);
}
""")
