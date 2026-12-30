const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, 'atlas_client.js'), 'utf8');
const api = {kind:'api', id:'a', position:0};
const dataset = {kind:'dataset', id:'d', position:1};
const page = (items, extra={}) => ({ranking:'atlas', items, ...extra});
function client(...responses) {
  const events={}, globalThis={};
  const status={textContent:''};
  const panel={dataset:{rating:'s0'},querySelectorAll:()=>[],querySelector:()=>status};
  const results={addEventListener:(event,fn)=>events[event]=fn,querySelector:()=>panel};
  const click=(outcome,isTrusted=true)=>events.click({isTrusted,
    target:{closest:()=>({dataset:{vote:outcome},closest:()=>panel})}});
  const requests = [], scope = {tab:'all'}, lookupCache = {};
  const globals = {
    globalThis, results,datasetSkin:[0,1],topicKeys:['weather'],head:[['a']], stats:{datasets:5}, hiddenAPIs:new Set(), hiddenData:new Set([3]),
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
  return {search, scope, lookupCache, requests, click, status, globalThis};
}

test('one request preserves API and dataset positions in rank order', async () => {
  const c = client(page([dataset,api,{...dataset,id:'second',position:0}]));
  const query='भूजल & rainfall?', options={};
  await c.search.begin(query,false,options);
  assert.deepEqual(options.atlas.s,[0]);
  assert.deepEqual(options.atlas.d,[1,0]);
  assert.equal(options.atlas.first,'d');
  assert.equal(c.requests.length,1);
  for(const [i,{url,options}] of c.requests.entries()){
    assert.ok(url.startsWith('/api/v2/instant?'));
    const params=new URLSearchParams(url.split('?')[1]);
    assert.equal(params.get('q'),query);
    assert.equal(params.get('limit'),null);
    assert.equal(params.get('cursor'),null);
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
  assert.equal(c.requests.length,1);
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
                       page([{...dataset,position:5}]),page([api,api]), page([api],{nextCursor:'next'}),page([api],{total:2})]) {
    const c=client(value), options={};
    await c.search.begin('weather',false,options);
    assert.equal(options.atlas,null);
    await c.search.begin('weather',false,options);
    assert.equal(c.requests.length,1);
  }
});

test('bootstrap response is reused without a second request or detail lookup', async () => {
  const c=client(), options={patch:{tab:'datasets'}};
  const row={...dataset,id:'a'.repeat(24),title:'Measurements',provider:'Weather center',format:'CSV'};
  c.globalThis.ciInstant=async params=>{
    assert.equal(params.toString(),'q=weather&kind=dataset');
    return {ok:true,json:async()=>page([row])};
  };
  await c.search.begin('weather',false,options);
  c.lookupCache.atlas=options.atlas;
  assert.equal(c.search.dataset(1).title,row.title);
  assert.equal(c.search.dataset(1).id,row.id);
  assert.equal(c.search.dataset(0),undefined);
  assert.equal(c.requests.length,0);
});

test('feedback requires a token and trusted choice and never contains raw search text', async () => {
  const token='opaque-test-token';
  const c=client(page([{...api,feedback_token:token},dataset]),{accepted:true});
  const options={};
  await c.search.begin('private phrase',false,options);
  c.lookupCache.atlas=options.atlas;
  const markup='<div></div><div class="rc-foot"></div>';
  assert.equal(c.search.card(markup,'d1'),markup);
  const card=c.search.card(markup,'s0');
  assert.match(card,/Helpful/);
  assert.match(card,/Not relevant/);
  assert.ok(!card.includes(token));
  await c.click('helpful',false);
  await c.click('unknown');
  assert.equal(c.requests.length,1);
  await Promise.all([c.click('helpful'),c.click('irrelevant')]);
  await c.click('irrelevant');
  assert.equal(c.requests.length,2);
  const post=c.requests[1];
  assert.equal(post.url,'/api/v2/feedback');
  assert.equal(post.options.mode,'same-origin');
  assert.equal(post.options.redirect,'error');
  assert.equal(post.options.method,'POST');
  assert.equal(post.options.referrerPolicy,'no-referrer');
  assert.deepEqual(JSON.parse(post.options.body),{token,outcome:'helpful'});
  assert.match(c.status.textContent,/Thanks/);
});

test('a rejected vote offers retry and never claims success',async()=>{
  const c=client(page([{...api,feedback_token:'test'}]),{accepted:false},{accepted:true});
  const options={};
  await c.search.begin('weather',false,options);
  c.lookupCache.atlas=options.atlas;
  await c.click('irrelevant');
  assert.match(c.status.textContent,/Try again/);
  await c.click('irrelevant');
  assert.match(c.status.textContent,/Thanks/);
  assert.equal(JSON.parse(c.requests[2].options.body).outcome,'irrelevant');
});
