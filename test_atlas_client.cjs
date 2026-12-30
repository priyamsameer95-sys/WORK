const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, 'atlas_client.js'), 'utf8');
const api = {kind:'api', id:'a', position:0};
const dataset = {kind:'dataset', id:'d', position:1};
const page = (items, extra={}) => ({ranking:'atlas', items, ...extra});
function client(...responses) {
  const requests = [], scope = {tab:'all'}, lookupCache = {};
  const globals = {
    head:[['a']], stats:{datasets:5}, hiddenAPIs:new Set(), hiddenData:new Set([3]),
    scope, lookupCache, intake:{collection:q=>q==='new sources', row:()=>null},
    hasFilters:()=>false, esc:s=>s.replaceAll('<','&lt;'),
    async fetch(url, options) {
      requests.push({url, options});
      const value = responses.shift();
      if (value instanceof Error) throw value;
      return {ok:!!value, json:async()=>value};
    }
  };
  const search = new Function(...Object.keys(globals), source+'\nreturn atlasSearch;')(...Object.values(globals));
  return {search, scope, lookupCache, requests};
}

test('both pages use the same query and preserve API and dataset positions in rank order', async () => {
  const c = client(page([dataset,api],{nextCursor:'next'}),
                   page([{...dataset,id:'second',position:0}]));
  const query='भूजल & rainfall?', options={};
  await c.search.begin(query,false,options);
  assert.deepEqual(options.atlas.s,[0]);
  assert.deepEqual(options.atlas.d,[1,0]);
  assert.equal(options.atlas.first,'d');
  assert.equal(c.requests.length,2);
  for(const [i,{url,options}] of c.requests.entries()){
    assert.ok(url.startsWith('/api/v2/search?'));
    const params=new URLSearchParams(url.split('?')[1]);
    assert.equal(params.get('q'),query);
    assert.equal(params.get('limit'),'50');
    assert.equal(params.get('cursor'),i?'next':null);
    assert.equal(params.get('kind'),null);
    assert.equal(options.mode,'same-origin');
    assert.equal(options.redirect,'error');
    assert.equal(options.cache,'no-store');
    assert.equal(options.referrerPolicy,'no-referrer');
    assert.ok(options.signal instanceof AbortSignal);
  }
  c.lookupCache.atlas=options.atlas;
  const filtered={patch:{country:'India'}};
  await c.search.begin(query,false,filtered);
  assert.equal(filtered.atlas,options.atlas);
  assert.equal(c.requests.length,2);
});

test('an abstention stays empty and guidance is escaped', async () => {
  const c=client(page([],{answer:{status:'abstain',text:'<no result>'},notes:['<note>']}));
  const options={patch:{tab:'datasets'}};
  await c.search.begin('elephant inflation',false,options);
  assert.match(c.requests[0].url,/kind=dataset/);
  assert.deepEqual(options.atlas.s,[]);
  assert.deepEqual(options.atlas.d,[]);
  assert.match(c.search.notice(options.atlas),/&lt;no result>/);
  assert.doesNotMatch(c.search.notice(options.atlas),/<note>/);
});

test('browse, literal searches, direct suggestions and local collections stay local', async () => {
  const c=client();
  await c.search.begin('',false,{});
  await c.search.begin('weather',true,{});
  await c.search.begin('weather',false,{directMatch:api});
  await c.search.begin('new sources',false,{});
  assert.equal(c.requests.length,0);
});

test('network failures, native fallback and mismatched releases resume local search once', async () => {
  for (const value of [null, new DOMException('Timeout','TimeoutError'), {items:[]},
                       page([{...api,id:'wrong'}]),page([{...dataset,position:3}]),
                       page([{...dataset,position:5}]),page([api,api])]) {
    const c=client(value), options={};
    await c.search.begin('weather',false,options);
    assert.equal(options.atlas,null);
    await c.search.begin('weather',false,options);
    assert.equal(c.requests.length,1);
  }
});
