const test=require('node:test');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
const {encode,components}=require('./build_ranked.cjs');

const source=fs.readFileSync(path.join(__dirname,'ranked_search.js'),'utf8');
const decoder=stats=>new Function('extension',source+'\nreturn decodeRanked')({stats});
const buffer=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);

test('snapshots preserve order, positions and format codes above 255',()=>{
  const decode=decoder({original:{datasets:2},added:{datasets:2}});
  const info={q:'water',exact:1,rows:[[0,['a'],['nature'],true]],records:[[3,['river']]],aliases:[['water',[0]]],candidates:[0]};
  const data=encode(info,[3,0],Buffer.from([1,2,3,4,0,0,2,1]),2,4);
  const outline={directory:[['a','nature','Keyless','JSON',1]],extras:[[2,3,5]]};
  const boot=word=>decode(buffer(data),outline,{terms:{rules:{total:1}}},word);
  const page=boot('water');
  assert.deepEqual([...page.ids],[3,0]);
  assert.deepEqual([...new Uint8Array(page.encoded)],[1,0,3,4,5,0,2,1]);
  assert.equal(page.records.get(3)[0],'river');
  assert.equal(page.exact,1);
  assert.throws(()=>boot('other'),/Unexpected/);
  outline.directory[0][0]='b';
  assert.throws(()=>boot('water'),/Unexpected API/);
  assert.throws(()=>decode(buffer(data.subarray(0,-1)),null,null,'water'));
});
test('a missing or damaged snapshot does not block the normal search',async()=>{
  const bad={early:Promise.resolve([new ArrayBuffer(0),{}]),snapshot:()=> 'gone'};
  const factory=new Function('firstLoad','prepare',source+'\nreturn rankedCatalog')(bad,term=>({corrected:term,flags:0}));
  const ranked=factory({},async()=>{throw Error('offline')});
  assert.equal(await ranked.start('water',new URLSearchParams()),undefined);
  assert.equal(await ranked.lookup({query:'water',flags:0}),undefined);
  assert.equal(ranked.expand(),null);
  assert.equal(ranked.matches('water',false),false);
});

const site=process.env.CI_STAGED_SITE;
test('every generated snapshot matches the original catalog, API indexes and label columns',{skip:!site},async t=>{
  const {html,hiddenData,hiddenAPIs,functions,labels,rows,lookup,files,record,get,dataset,meta,guides,packed}=components(site);
  const {prepare,engine,normalize,withTopicMatches}=functions;
  const {offset,total}=dataset.rules;
  const decode=decoder({original:{datasets:offset},added:{datasets:total-offset}});
  const {manifest,outline}=JSON.parse(html.match(/const assets = (.*);/)[1]);
  function read(key){
    const bytes=fs.readFileSync(path.join(site,'records/start',key+'.bin'));
    assert.equal(createHash('sha256').update(bytes).digest('hex').slice(0,32),key);
    return get(key);
  }
  const directory=JSON.parse(read(outline));
  const [a,b]=await Promise.all(files.engines.map(k=>engine(packed.engine,get(k),0)));
  let hits=0,top=0,apis=0;
  const keys=new Set();
  const expectedNames=new Map();
  rows.forEach(([[id,name],card],i)=>{
    if(hiddenAPIs.has(i))return;
    for(const word of new Set([id,name,card[2]].map(normalize))){
      if(!expectedNames.has(word))expectedNames.set(word,[]);
      expectedNames.get(word).push(i);
    }
  });
  for(const [base,key] of Object.entries(manifest)){
    const {corrected:q}=prepare(base);
    const bytes=buffer(read(key));
    const page=decode(bytes,directory,files,q);
    assert.deepEqual(page.aliases.get(base),expectedNames.get(base)||[],base);
    if(keys.has(key))continue;
    keys.add(key);
    const original=await lookup(q,0);
    const follow=decode(bytes,null,null,q);
    assert.ok(Buffer.from(original.ids.buffer).equals(Buffer.from(page.ids.buffer)),q+' ordered IDs');
    assert.ok(Buffer.from(follow.ids.buffer).equals(Buffer.from(page.ids.buffer)),q+' next search');
    const columns=Buffer.from(page.encoded);
    let first=0;
    for(let i=0;i<original.ids.length;i++){
      const id=original.ids[i];
      if((i<page.exact)!==(original.scores[i]>=63*4294967296))assert.fail(q+' exact boundary');
      if(columns[id]!==labels[id])assert.fail(q+' topic');
      const pos=total+2*(id-offset);
      if(id>=offset&&columns.readUInt16LE(pos)!==labels.readUInt16LE(pos))assert.fail(q+' format');
      if(first<12&&!hiddenData.has(id)){
        assert.deepEqual(page.records.get(id),record(id),q+' record '+id);
        first++;top++;
      }
    }
    hits+=original.ids.length;
    const expected=[...a(q,0),...b(q,0).map(i=>i+files.terms.rules.offset)].filter(i=>!hiddenAPIs.has(i));
    assert.deepEqual([...page.candidates],expected,q+' API hits');
    const needed=new Set(withTopicMatches(expected,q,0));
    for(const matches of page.aliases.values())for(const i of matches)needed.add(i);
    for(const i of needed)assert.deepEqual(page.rows[0][i],rows[i],q+' API record '+i);
    apis+=needed.size;
    if(['india','weather'].includes(q)){
      assert.ok(bytes.byteLength<1600000);
      if(q==='india')assert.equal(original.ids.length,165859);
      for(let i=0;i<rows.length;i++){
        const [[id],card]=rows[i];
        if((meta.publicItems[id]||guides[id])&&!hiddenAPIs.has(i))assert.deepEqual(page.rows[0][i],rows[i]);
        for(const field of [0,6,7,9])assert.deepEqual(page.rows[0][i][1][field],card[field]);
      }
    }
  }
  assert.ok(keys.size>100);
  t.diagnostic(JSON.stringify({searches:keys.size,forms:Object.keys(manifest).length,hits,top,apis}));
});
