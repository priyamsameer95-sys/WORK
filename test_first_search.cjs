const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {gunzipSync} = require('node:zlib');
const {buildTerms} = require('./build_first_search.cjs');
const {settings} = require('./build_dataset_shards.cjs');
const {apiCandidates} = require('./api_candidates.js');

test('API postings preserve ordinals, synonyms, names and the no-key filter', async () => {
  const blocks = [];
  const rules = settings({original:{datasets:2},added:{datasets:2}});
  const config = buildTerms([
    '1\t1\ta1\tweather stations\tindia\twind\tgroundwater\n1\t0\ta2\tweather\tcanada\twater\tmaps',
    '1\t0\tb1\tweather station\tindia\twater\tstorm\n1\t1\tb2\twater\tindia\tmaps\tweather'
  ],rules,block=>String(blocks.push(block)-1),[['weather stations'],['weather'],['weather station'],['water']]);
  const lookup = apiCandidates(config,async key=>blocks[key]);
  const ids = async (q,f=0)=>[...await lookup(q,f)].sort();
  assert.deepEqual(await ids('weather station'),[0,2]);
  assert.deepEqual(await ids('weather india',1),[0,3]);
  assert.deepEqual(await ids('water'),[0,1,2,3]);
  assert.deepEqual(await ids('water',4),[1,2,3]);
  assert.deepEqual(await ids('a 1',4),[0]);
  assert.deepEqual(await lookup.names('weather station'),[2]);
  for (const input of ['weathe','wetherr','all apis','']) assert.equal(await lookup(input,0),null);
  assert.equal(await lookup('weather',2),null);
  assert.deepEqual(await ids('constructor',4),[]);
});

test('failed reads can be retried', async () => {
  const rules = settings({original:{datasets:1},added:{datasets:1}});
  const config = buildTerms(['1\t0\ta\tmaps','1\t0\tb\tmaps'],rules,()=> 'block');
  let offline=true;
  const lookup=apiCandidates(config,async()=>{if(offline) throw Error('offline');return {Wmap:[0,1]};});
  await assert.rejects(lookup('maps',0),/offline/);
  offline=false;
  assert.deepEqual([...await lookup('maps',0)],[0,1]);
});

// Optional integration check against the actual two WASM catalogs in a staged build.
// CI_STAGED_SITE=dist node --test test_first_search.cjs
const root = process.env.CI_STAGED_SITE;
test('staged lookup agrees with both complete API indexes', {skip:!root}, async t=>{
  const home = fs.readFileSync(path.join(root,'index.html'),'utf8');
  const js = name => fs.readFileSync(path.join(root,home.match(new RegExp('data-'+name+'="([^"]+)"'))[1]),'utf8');
  const code=js('search');
  assert.ok(Buffer.byteLength(code)+Buffer.byteLength(js('preview')) < 1600000);
  const files=JSON.parse(code.match(/const paths = (.+), \{read\}=firstLoad;/)[1]);
  function read(hash) {
    const compressed = fs.readFileSync(path.join(root,'records/start',hash+'.bin'));
    assert.equal(createHash('sha256').update(compressed).digest('hex').slice(0,32),hash);
    return gunzipSync(compressed);
  }
  const get = async key=>JSON.parse(read(key));
  const rows = (await Promise.all(files.rows.map(get))).flat();
  assert.equal(rows.length,files.terms.rules.total);
  for (const hash of files.detail) await get(hash);
  for (const hash of [files.metadata,files.tester,files.files,files.labels])read(hash);
  const source = (from,to)=>code.slice(code.indexOf(from),code.indexOf(to,code.indexOf(from)));
  const {engine,prepare,normalize} = new Function(source('function bytes(b)','const cache = new Map()')+
    source('const normalize = (s)','function lookup(s,')+'return {engine,prepare,normalize}')();
  const wasm=JSON.parse(source('const packed = ',';\n').slice('const packed = '.length)).engine;
  const [a,b]=await Promise.all(files.engines.map(key=>engine(wasm,read(key),0)));
  const lookup=apiCandidates(files.terms,get);
  const names=new Map();
  const words=new Set(('weather|weather india|weather without a key|rainfall|rainfal|wheather|india|forecast|maps|water|ground water|air quality|air quality index|water table india|दिल्ली|जल|भूजल|भारत|groundwater|singapore|economy|inflation|gdp|blood|temperature|climate|stations|price|maps|bank|housing|usa|country|health|open meteo|weather forecast|carbon|public transport|rain|railway|pincode|air|population|census|bitcoin|market|china|nyc|french|crop|flood|weathe|xyznotfound|api-0003|water-004|base station').split('|'));
  rows.forEach(([[id,original],card],i)=>{
    if(i%257===0)words.add(id);
    for(const name of [id,original,card[2]].map(normalize)){
      if(!names.has(name))names.set(name,new Set());
      names.get(name).add(i);
    }
  });
  let checked=0, fallback=0;
  for(const word of words){
    const {corrected:q}=prepare(word);
    assert.deepEqual(await lookup.names(q),[...names.get(q)||[]],word);
    for (const flag of [0,1,4,5]){
      const got=await lookup(q,flag);
      if(!got){fallback++;continue;}
      const expected=[...a(q,flag),...b(q,flag).map(n=>n+files.terms.rules.offset)];
      assert.deepEqual([...got].sort((x,y)=>x-y),expected.sort((x,y)=>x-y),word+' flags '+flag);
      checked++;
    }
  }
  for(const q of ['weather','rainfall','india'])assert.ok(await lookup(q,0),q);
  assert.ok(checked>200);
  t.diagnostic(checked+' matching sets and '+fallback+' delegated to the original search engine');
});
