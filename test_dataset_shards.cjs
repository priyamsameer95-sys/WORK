const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {gzipSync,gunzipSync} = require('node:zlib');
const {build} = require('./build_dataset_shards.cjs');
const {datasetReader,loadDatasetShard} = require('./dataset_shards.js');

function pack(value) { return gzipSync(value).toString('base64'); }
const source = fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
const terms = new Function(source.slice(source.indexOf('function datasetTerms('),
  source.indexOf('function datasetKeyless(')) + '\nreturn datasetTerms')();

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(),'ci-shards-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const core = pack([
    '0\t1\txyz 42\tweather\tstation\ttable\tindia',
    '0\t0\tx1\tweather and rain\tstation\tsurvey\tindia',
    '0\t1\tx2\twater level\tforecast\tlevel\tcanada',
    '0\t1\tx3\tstreets\tmaps\troad\tcanada'
  ].join('\n'));
  const page = [
    ['a','Weather observations','2024','Bureau'],
    ['b','Groundwater','2022','Office'],
    ['c','New weather and weather observations','2021','Météo'],
    ['d','Weather','2020','Samples']
  ];
  const data = path.join(root,'data.js');
  fs.writeFileSync(data,'"' + pack(JSON.stringify(page)) + '",\n');
  build(root,core,data,{stats:{original:{datasets:4},added:{datasets:4}},groups:[[8,'archive','United Kingdom']]});
  const {rules,manifest} = JSON.parse(fs.readFileSync(path.join(root,'index.json')));
  const reads = [];
  const load = async key => {
    assert.match(key,/^[a-f0-9]{64}$/);
    reads.push(key);
    const body = fs.readFileSync(path.join(root,key+'.bin'));
    assert.equal(createHash('sha256').update(body).digest('hex'),key);
    return gunzipSync(body).toString();
  };
  return {root,rules,manifest,load,reads,read:datasetReader(rules,manifest,load,terms)};
}

test('partial reads preserve exact IDs, title precedence, repeated terms, stemming and languages',async t=>{
  const {rules,read,reads} = fixture(t);
  assert.ok(rules.dense.includes('Cweather'));
  const ids = async (q,f=0)=>[...(await read(q,f)).ids];
  const all = async (q,f=0)=>(await ids(q,f)).sort((a,b)=>a-b);
  assert.deepEqual(await ids('xyz42'),[0]);
  assert.deepEqual(await ids('weather observations'),[4,6]);
  const before = reads.length;
  assert.deepEqual(await ids('weather observations'),[4,6]);
  assert.equal(reads.length,before);
  assert.deepEqual(await all('weather'),[0,1,2,4,6,7]);
  assert.deepEqual(await all('weather',4),[0,1,4,6,7]);
  assert.deepEqual(await all('street'),[3]);
  assert.deepEqual(await all('water'),[2,5]);
  assert.deepEqual(await all('जल'),[2,5]);
  assert.deepEqual(await all('meteo uk'),[6]);
  assert.deepEqual(await all('unknownword'),[]);
  assert.deepEqual(await all('all'),[0,1,2,3,4,5,6,7]);
  assert.deepEqual(await all('constructor'),[]);
  const match = await read('weather',0);
  assert.deepEqual([...match.scores].map(n=>Math.floor(n/4294967296)),[63,63,61,61,60,0]);
});

test('rejected shard loads can retry and concurrent searches share a request',async t=>{
  const {rules,manifest,load} = fixture(t);
  let attempts = 0;
  const read = datasetReader(rules,manifest,async id=>{
    if (++attempts===1) throw Error('offline');
    return load(id);
  },terms);
  await assert.rejects(read('water',0),/offline/);
  const before = attempts;
  const [a,b] = await Promise.all([read('water',0),read('water',0)]);
  assert.equal(attempts,before+1);
  assert.deepEqual(a,b);
  assert.deepEqual([...a.ids],[2,5]);
});

test('invalid filenames and corrupted bytes cannot be mistaken for zero hits',async t=>{
  await assert.rejects(loadDatasetShard('anything/else'),/Invalid shard/);
  const bytes = gzipSync('\nCweather\t[3,12]\n');
  const digest = createHash('sha256').update(bytes).digest('hex');
  t.mock.method(globalThis,'fetch',async url=>{
    assert.match(url,/^\/records\/lookup\/[a-f0-9]{64}\.bin$/);
    return new Response(bytes);
  });
  assert.equal(await loadDatasetShard(digest),gunzipSync(bytes).toString());
  await assert.rejects(loadDatasetShard('0'.repeat(64)),/match this release/);
});

const staged = process.env.CI_STAGED_SITE;
test('a missing ranking block preserves the other collection and retries only that block',
  {skip:!staged}, async t => {
    const {root,rules,manifest,read} = fixture(t);
    const doc = fs.readFileSync(path.join(staged,'index.html'),'utf8');
    const url = doc.match(/data-worker="\/([^"]+)"/)[1];
    const worker = fs.readFileSync(path.join(staged,url),'utf8');
    const program = worker.slice(0,worker.lastIndexOf('serveDatasetSearch('));
    let result, down = true;
    const self = {postMessage(message) { result = message.result; }};
    const missing = manifest['*c'];
    const calls = [];
    const fetch = async (url,options) => {
      const id = url.match(/^\/records\/lookup\/([0-9a-f]{64})\.bin$/)[1];
      calls.push([id,options.cache]);
      if (down && id === missing) return new Response(null,{status:503});
      return new Response(fs.readFileSync(path.join(root,id+'.bin')));
    };
    const serve = new Function('self','fetch',program+'\nreturn serveDatasetSearch;')(self,fetch);
    serve({rules,manifest});
    const request = n => self.onmessage({data:{n,query:'weather',flags:4}});
    await request(1);
    assert.equal(result.partial,true);
    assert.deepEqual([...result.ids].sort((a,b)=>a-b),[4,6,7]);
    assert.deepEqual(calls.filter(([k])=>k===missing).map(([,mode])=>mode),['default','reload']);
    calls.length = 0;
    down = false;
    await request(2);
    assert.equal(result.partial,false);
    assert.deepEqual(result.ids,(await read('weather',4)).ids);
    assert.deepEqual(calls,[[missing,'default']]);
  });
