// Create search snapshots from the same normalized inputs, WASM, and JS
// ranking functions as the public client. Never collect visitor query text.
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const {createHash} = require('node:crypto');
const {datasetReader} = require('./dataset_shards.js');

function encode(info, ids, labels, offset, total) {
  // Keep positions in rank order. Three bytes suffice for the whole catalog.
  // Store the matching columns alongside the IDs to avoid a full label fetch.
  const json=Buffer.from(JSON.stringify(info)), n=ids.length;
  const buf=Buffer.alloc(4+json.length+6*n);
  buf.writeUInt32LE(json.length);
  json.copy(buf,4);
  const start=4+json.length;
  for(let i=0;i<n;i++){
    const id=ids[i];
    if(id>=total || id>=0x1000000)throw Error('Invalid dataset position');
    buf.writeUIntLE(id,start+3*i,3);
    buf[start+3*n+i]=labels[id];
    if(id>=offset)buf.writeUInt16LE(labels.readUInt16LE(total+2*(id-offset)),start+4*n+2*i);
  }
  return buf;
}
function section(source, start, end) {
  const i=source.indexOf(start), j=source.indexOf(end,i);
  if(i<0||j<0)throw Error('Missing local function '+start);
  return source.slice(i,j);
}
function components(site){
  const read=name=>fs.readFileSync(path.join(site,name));
  const html=read('index.html').toString();
  const file=name=>read(html.match(new RegExp('data-'+name+'="/([^"]+)"'))[1]).toString();
  const js=file('search'), preview=file('preview'), worker=file('worker');
  const parse=(src,marker)=>JSON.parse(section(src,marker,';\n').slice(marker.length));
  const packed=parse(js,'const packed = ');
  const extension=parse(js,'const extension=');
  const guides=parse(js,'const pilotGuides=');
  const cardIndex=parse(preview,'const cardIndex=');
  const files=JSON.parse(js.match(/const paths = (.+), \{read\}=firstLoad;/)[1]);
  const dataset=JSON.parse(worker.split('serveDatasetSearch(').at(-1).split(');')[0]);
  const get=key=>zlib.gunzipSync(read('records/start/'+key+'.bin'));
  const data=key=>JSON.parse(get(key));
  const meta=data(files.metadata);
  const rows=files.rows.map(data).flat();
  const labels=get(files.labels);
  const head=rows.map(([row])=>row);
  cardIndex.api=Object.fromEntries(rows.map(([row,card])=>[row[0],card]));
  const hiddenAPIs=new Set(Object.keys(extension.suppressed.s).map(Number));
  const hiddenData=new Set(Object.keys(extension.suppressed.d).map(Number));
  // Only checked-in function definitions are executed. All record data is JSON.
  const functions=new Function('head','cardIndex','hiddenAPIs',[
    '"use strict";',
    section(js,'function bytes(b)','const cache = new Map()'),
    section(js,'const normalize = (s)','function lookup(s,'),
    section(js,'function datasetTerms(query)','function datasetKeyless('),
    section(preview,'let topicBuckets;','// This inspection view'),
    'return {engine,prepare,normalize,datasetTerms,withTopicMatches};'
  ].join('\n'))(head,cardIndex,hiddenAPIs);
  const lookup=datasetReader(dataset.rules,dataset.manifest,async key=>
    zlib.gunzipSync(read('records/lookup/'+key+'.bin')).toString(),functions.datasetTerms);
  const pages=new Map();
  function record(id){
    const first=id<dataset.rules.offset;
    const n=first?id:id-dataset.rules.offset;
    const size=first?384:extension.size;
    const file=first?dataFiles['d'+Math.floor(n/size)].slice(1):
      'records/'+extension.checksums[Math.floor(n/size)]+'.txt';
    if(!pages.has(file)){
      if(pages.size>=24)pages.delete(pages.keys().next().value);
      pages.set(file,JSON.parse(zlib.gunzipSync(Buffer.from(read(file).toString(),'base64'))));
    }
    const row=pages.get(file)[n%size];
    if(!row)throw Error('Missing preview row '+id);
    return row;
  }
  const dataFiles=data(files.files);
  return {html,rows,hiddenData,hiddenAPIs,meta,cardIndex,guides,dataset,files,get,labels,lookup,functions,packed,record};
}

async function build(site){
  const {html,rows,hiddenData,hiddenAPIs,meta,cardIndex,guides,dataset,files,get,labels,lookup,functions,packed,record}=components(site);
  const {prepare,normalize,withTopicMatches,engine,datasetTerms}=functions;
  const {offset,total}=dataset.rules;
  const root=path.join(site,'records','start');
  function save(content) {
    const bytes=zlib.gzipSync(content,{level:6});
    const key=createHash('sha256').update(bytes).digest('hex').slice(0,32);
    fs.writeFileSync(path.join(root,key+'.bin'),bytes);
    return key;
  }
  const [core,extra]=await Promise.all(files.engines.map(key=>engine(packed.engine,get(key),0)));
  const names=new Map(), pinned=[], pinnedData=new Set();
  for(const id of Object.keys(guides))if(id.startsWith('d:'))pinnedData.add(Number(id.slice(2)));
  for(const r of Object.values(meta.publicItems))if(Number.isInteger(r.datasetPosition))pinnedData.add(r.datasetPosition);
  const directory=rows.map(([[id,original],card],i)=>{
    if(!hiddenAPIs.has(i)){
      if(guides[id]||meta.publicItems[id])pinned.push(i);
      for(const name of new Set([id,original,card[2]].map(normalize))){
        if(!names.has(name))names.set(name,[]);
        names.get(name).push(i);
      }
    }
    return [id,card[0],card[6],card[7],card[9]];
  });
  const outline=save(JSON.stringify({directory,extras:[...pinnedData].map(i=>[
    i,labels[i],i<offset?0:labels.readUInt16LE(total+2*(i-offset))])}));
  // Select large posting lists and topic labels from every new catalog.
  // Include navigation examples and common multi-word searches, too.
  const words=new Set([...dataset.rules.dense.map(k=>k.slice(1)),
    ...Object.keys(dataset.manifest).filter(k=>/^@[CST]/.test(k)).map(k=>k.slice(2)),
    ...Object.keys(dataset.rules.synonyms),...Object.keys(dataset.rules.related),
    ...Object.keys(cardIndex.topics),...Object.values(cardIndex.topics).map(v=>v[0]),
    ...Array.from(html.matchAll(/data-query="([^"]+)"/g),m=>m[1]),
    ...'weather|rainfall|climate change|air quality|water quality|schools in india|population of india|indian population|food prices|water table india|groundwater level|india weather|weather forecast|agriculture|economy|singapore|australia|india|china|usa|uk|canada|health|europe|temperature|schools|railway|transport|education'.split('|')]);
  const terms=new Map();
  for(const raw of words){
    const {base,corrected:q,flags}=prepare(raw);
    if(!q || !datasetTerms(q).length || /^\d+$/.test(q) || flags&4)continue;
    if(!terms.has(q))terms.set(q,new Set([q]));
    terms.get(q).add(base);
  }
  const manifest=Object.create(null);
  let count=0;
  for(const [q,bases] of terms){
    const {ids,scores}=await lookup(q,0);
    if(ids.length===0||ids.length>500000)continue;
    let exact=0;
    while(exact<ids.length && scores[exact]>=63*4294967296)exact++;
    const candidates=[...core(q,0),...extra(q,0).map(i=>i+files.terms.rules.offset)].filter(i=>!hiddenAPIs.has(i));
    const include=new Set([...withTopicMatches(candidates,q,0),...pinned]);
    const aliases=[];
    for(const base of bases){
      const matches=names.get(base)||[];
      aliases.push([base,matches]);
      for(const i of matches)include.add(i);
    }
    const records=[];
    for(const id of ids){
      if(hiddenData.has(id))continue;
      records.push([id,record(id)]);
      if(records.length===12)break;
    }
    const info={q,exact,records,candidates,aliases,rows:[...include].map(i=>[i,...rows[i]])};
    const key=save(encode(info,ids,labels,offset,total));
    for(const base of bases)manifest[base]=key;
    count++;
  }
  if(!manifest.india || !manifest.weather)throw Error('Missing common query snapshot');
  console.error('Prepared',count,'searches for',Object.keys(manifest).length,'input forms');
  return {outline,manifest};
}
if(require.main===module)build(process.argv[2]).then(result=>process.stdout.write(JSON.stringify(result)))
  .catch(e=>{console.error(String(e.stack).slice(-950));process.exitCode=1});
module.exports={build,components,encode};
