"""Exercise the shipped browser helpers with the real catalog and Node, offline."""
import json
import subprocess
import unittest

from card_parts import catalog, dest


def section(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)] + "\n"


class BrowseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shell = (dest / "index.html").read_text(encoding="utf-8")
        ctl = (dest / "preview.js").read_text(encoding="utf-8")
        # Load the generated code, not a separate implementation of the filters.
        # Only the packed API header is needed. Dataset facets use the card index.
        cls.program = (
            "const assert=require('node:assert/strict');\n"
            "const packed={head:" + json.dumps(catalog()["head"]) + "};\n"
            + section(shell, "const stats=", "\n")
            + section(shell, "const plans=", "\n")
            + section(shell, "function bytes(", "let background;")
            + section(ctl, "const cardLive=", "\n")
            + section(ctl, "const cardIndex=", "const safeScene")
            + section(shell, "const modes =", "function remember()")
            + section(shell, "function resolveSearchScope(", "function search(raw,")
            + section(shell, "function amount(", "function countryMarkup(")
            + section(shell, "function discoverOrder(", "async function paintResults(")
            + section(shell, "function browseAction(", "\n}")
            + "}\n"
            + """
const count=String;
let active='';
(async () => {
  head = await unpack('head');
  byID = new Map(head.map(([id],i) => [id,i]));
  facets = makeFacets();
  const {s,d,values} = facets;
  const label = (table,key,id) => values[key][table[key][id]];
  const ids = result => Array.from(result.ids);
"""
        )

    def check_js(self, body):
        # The generated scripts exceed shell argument limits. Pipe them to Node.
        result = subprocess.run(
            ["node", "-"], input=self.program + body + """
})().catch(e => { console.error(e); process.exitCode=1; });
""", capture_output=True, encoding="utf-8", timeout=30
        )
        self.assertEqual(result.returncode, 0, result.stderr[-2500:])

    def test_country_distribution_keeps_all_filtered_results(self):
        self.check_js("""
const countries=['South Korea','India','Kenya','Singapore','Brazil'];
const table={country:[0,0,0,0,0,0,0,1,1,1,2,3,4],live:[0,0,0,0,0,0,0,0,1,1,1,0,1]};
const original=Uint32Array.from(table.country.keys());
const mixed=discoverOrder(original,table,countries);
assert.deepEqual([...mixed].sort((a,b)=>a-b),[...original]);
assert.deepEqual([...mixed.slice(0,6)],[8,0,10,11,12,9]);
assert.deepEqual([...discoverOrder([7,8,9],table,countries)],[8,9,7]);
assert.deepEqual([...discoverOrder([],table,countries)],[]);
assert.deepEqual([...discoverOrder([4,2],table,countries)],[4,2]);
""")

    def test_facet_columns_match_packed_order(self):
        self.check_js("""
assert.equal(s.ids.length, stats.services);
assert.equal(d.ids.length, stats.datasets);
assert.equal(s.ids.length, 4656);
assert.equal(d.ids.length, 210042);
assert.equal(datasetSkin.length, stats.datasets);
assert.equal(s.country.length, stats.services);
for (const table of [s,d]) {
  for (const i of table.ids) {
    assert.equal(table.ids[i], i);
    for (const k of facetKeys) assert.ok(label(table,k,i));
  }
}
for (const i of s.ids) {
  const id=head[i][0], row=cardIndex.api[id];
  assert.equal(label(s,'topic',i),topicName(row[0]));
  assert.equal(label(s,'type',i),listingType(row[7]));
  assert.equal(label(s,'access',i),accessGroup(row[6]));
  assert.equal(Boolean(s.live[i]),Boolean(row[9] && plans[id]?.length));
}
let cursor=0;
for (const [end,code] of cardIndex.geo.datasets) {
  assert.ok(end>cursor);
  for (;cursor<end;cursor++) assert.equal(d.country[cursor],code);
}
assert.equal(cursor,stats.datasets);
cursor=0;
for (const [end,access,role] of cardIndex.delivery) {
  assert.ok(end>cursor);
  for (;cursor<end;cursor++) {
    assert.equal(label(d,'access',cursor),accessGroup(access));
    assert.equal(label(d,'type',cursor),listingType(role));
    assert.equal(label(d,'topic',cursor),topicName(topicKeys[datasetSkin.charCodeAt(cursor)>>2]));
  }
}
assert.equal(cursor,stats.datasets);
""")

    def test_combined_filters_keep_ranking_and_inputs(self):
        self.check_js("""
const state=Object.freeze({...freshScope(),country:'India',topic:'Water',type:'JSON',
                           access:'No API key',try:true});
const ranks=Uint32Array.from(['water-004','community-0','api-0001','water-001','community-2502'],
                            id=>byID.get(id));
const before=ranks.slice();
const result=narrow('s',ranks,state);
assert.deepEqual(ids(result),[byID.get('water-004'),byID.get('water-001')]);
assert.equal(result.live,2);
assert.equal(result.totals.topic[values.topic.indexOf('Health')],1);
assert.equal(result.totals.topic[values.topic.indexOf('Weather')],0);
assert.deepEqual(ranks,before);
assert.notEqual(result.ids.buffer,ranks.buffer);
assert.equal(narrow('d',d.ids,state).ids.length,0);
assert.equal(narrow('s',ranks,{...state,access:'API key'}).ids.length,0);
assert.equal(narrow('s',ranks,{...state,type:'CSV'}).ids.length,0);
const all=narrow('s',s.ids,state);
assert.ok(all.ids.includes(byID.get('water-004')));
assert.equal(all.live,all.ids.length);
const previews={...state,try:false,topic:'Satellite data',type:'Metadata',access:'Keyless index only'};
assert.deepEqual(ids(narrow('d',d.ids,previews)),[210039,210040,210041]);
assert.equal(narrow('d',d.ids,{...previews,try:true}).ids.length,0);
assert.deepEqual(narrow('s',ranks,freshScope()).ids,before);
""")

    def test_secondary_countries_count_once_and_keep_other_choices(self):
        self.check_js("""
const ev=byID.get('community-2502');
const state={...freshScope(),country:'New Zealand'};
const region=values.country.indexOf(state.country);
for (const [kind,table,id] of [['s',s,ev],['d',d,210031]]) {
  assert.equal(label(table,'country',id),'Australia');
  assert.ok(table.extra.get(id).includes(region));
  const matches=narrow(kind,table.ids,state);
  assert.equal(ids(matches).filter(n=>n===id).length,1);
  assert.equal(matches.totals.country[region],matches.ids.length);
  assert.deepEqual(matches.totals.country,narrow(kind,table.ids,freshScope()).totals.country);
  assert.equal(narrow(kind,[id],{...state,country:'India'}).ids.length,0);
}
const csv={...state,topic:'Satellite data',access:'No API key',type:'CSV'};
assert.deepEqual(ids(narrow('d',d.ids,csv)),[210031]);
assert.deepEqual(ids(narrow('s',[ev],{...state,try:true})),[ev]); // Live ChargeAlong preset
assert.equal(narrow('s',[byID.get('community-0')],{...state,country:'India'}).ids.length,0);
""")

    def test_explore_never_filters_by_public_counts(self):
        self.check_js("""
const groups={s:{ids:Uint32Array.of(0,1,2,3,4,5)},d:{ids:Uint32Array.of(1,2)}};
const all=explorePage(groups,[],0,8,false);
assert.equal(all.length,8);
assert.deepEqual(all.filter(x=>x.kind==='s').map(x=>x.id),[0,1,2,3,4,5]);
assert.deepEqual(all.filter(x=>x.kind==='d').map(x=>x.id),[1,2]);
assert.ok(!facets.signals);
""")

    def test_public_counts_stay_on_individual_guides(self):
        self.check_js("""
const records=cardIndex.popularity;
const openMeteo=records['s'+byID.get('community-0')];
assert.equal(openMeteo.stars.source,'open-meteo/open-meteo');
assert.equal(openMeteo.sdk.source,'openmeteo');
assert.equal(records['s'+byID.get('community-41')],undefined);
""")

    def test_multiformat_membership_and_compatibility(self):
        self.check_js("""
const offset=stats.datasets-3;
cardIndex.fileFormats={offset,codes:[1,2,3],labels:['','CSV,csv,application/json','GeoJSON','json']};
facets=makeFacets();
assert.deepEqual(reportedFormats('csv,CSV,application/json'),['CSV','JSON']);
assert.deepEqual(reportedFormats(''),[]);
const candidates=[offset,offset+1,offset+2];
const json=narrow('d',candidates,{...freshScope(),type:'JSON'});
assert.deepEqual(ids(json),[offset,offset+2]);
assert.deepEqual(ids(narrow('d',candidates,{...freshScope(),type:'CSV'})),[offset]);
assert.equal(json.totals.type[facets.values.type.indexOf('CSV')],1);
assert.equal(json.totals.type[facets.values.type.indexOf('JSON')],2);
assert.ok(!supportsFilters('d',{...freshScope(),try:true}));
assert.ok(supportsFilters('d',{...freshScope(),access:'No API key'}));
""")

    def test_route_roundtrip_and_invalid_parameters(self):
        self.check_js("""
const q='भूजल & water + #1';
for (const tab of ['all','apis','countries','datasets','explore']) {
  scope={...freshScope(),tab,country:'New Zealand',type:'CSV',topic:'Satellite data',
         access:'No API key',literal:true,try:tab!=='datasets'};
  const params=new URLSearchParams(routeURL(q,'s',0).slice(1));
  assert.equal(params.get('q'),q);
  assert.equal(params.get('view'),'s');
  assert.equal(params.get('id'),'0');
  assert.deepEqual(readScope(params),scope);
}
scope={...freshScope(),tab:'explore',guides:true};
assert.deepEqual(readScope(new URLSearchParams(routeURL('').slice(1))),scope);
assert.deepEqual(readScope(new URLSearchParams('tab=popular&metric=guides')),scope);
for (const m of ['stars','views','sdk','downloads','__proto__']){
  scope=readScope(new URLSearchParams('tab=popular&country=India&metric='+m));
  assert.deepEqual(scope,{...freshScope(),tab:'explore',country:'India'});
  assert.equal(routeURL('rain'),'#q=rain&tab=explore&country=India');
}
assert.deepEqual(readScope(new URLSearchParams('tab=apis&metric=stars')),{...freshScope(),tab:'apis'});
scope=freshScope();
assert.equal(routeURL(''),'#tab=all');
assert.equal(routeURL('water'),'#q=water');
assert.deepEqual(readScope(new URLSearchParams('tab=__proto__&country=Atlantis&topic=0&access=bad')),
                 freshScope());
assert.deepEqual(readScope(new URLSearchParams('tab=datasets&try=1')),
                 {...freshScope(),tab:'datasets'});
scope={...freshScope(),tab:'apis',try:true,country:'New Zealand'};
assert.equal(tabURL('datasets'),'#tab=datasets&country=New+Zealand');
assert.equal(tabURL('apis'),'#tab=apis&country=New+Zealand&try=1');
""")

    def test_typed_format_roundtrip_and_literal_search(self):
        self.check_js("""
const query='Population in CSV';
const formatted=formatIntent(query);
assert.deepEqual(formatted,{term:'Population',type:'CSV'});
assert.deepEqual(formatIntent('exchange rates ndjson'),{term:'exchange rates',type:'JSONL'});
for(const raw of ['CSV','"Population CSV"','population.csv','population CSV downloads']){
  assert.equal(formatIntent(raw),null);
}
const inferred=resolveSearchScope(query,freshScope());
const explicit=resolveSearchScope('Population',{...freshScope(),type:'CSV'},true);
assert.equal(inferred.type,explicit.type);
assert.ok(inferred.inferredType);
for(const kind of ['s','d']){
  const rows=facets[kind].ids;
  assert.deepEqual(narrow(kind,rows,inferred).ids,narrow(kind,rows,explicit).ids);
}
const params=new URLSearchParams(routeURL(query,'','',inferred).slice(1));
assert.equal(params.get('q'),query);
assert.equal(params.get('type'),null);
assert.deepEqual(resolveSearchScope(params.get('q'),readScope(params)),inferred);
assert.equal(resolveSearchScope('Population',inferred).type,'');
assert.equal(resolveSearchScope(query,{...inferred,literal:true}).type,'');
""")

    def test_dataset_result_count_distinguishes_incomplete_search(self):
        self.check_js("""
assert.equal(datasetCount(3,true,false),'Checking datasets…');
assert.equal(datasetCount(3,false,true),'At least 3 datasets');
assert.equal(datasetCount(0,false,true),'Dataset search incomplete');
assert.equal(datasetCount(0,false,false),'0 datasets');
assert.equal(datasetCount(1,false,false),'1 dataset');
""")


if __name__ == "__main__":
    unittest.main()
