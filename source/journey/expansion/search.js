// Both workers use the same ranking key. Only transferable numeric arrays come
// back to the UI thread. Ties use a deterministic hash of the public record ID,
// avoiding a systematic preference for records from the older catalog.
function datasetTerms(query) {
  const omit=/^(?:apis?|the|of|in|for|and|a|to|datasets?|data|all|show|me|public)$/;
  return [...new Set(query.split(' ').filter(w=>w&&!omit.test(w)).slice(0,20))];
}
function datasetKeyless(access) {
  return ['No API key required','No API key','No key, header required','Open access'].includes(access);
}
function datasetKeylessFlags(delivery,offset,length) {
  const allowed=new Uint8Array(length);
  let start=0;
  for(const [end,access] of delivery){
    if(end>offset&&datasetKeyless(access))
      allowed.fill(1,Math.max(0,start-offset),Math.min(length,end-offset));
    if(end>=offset+length)break;
    start=end;
  }
  return allowed;
}
function datasetAccessMatches(id,flags) {
  return !(flags&1)||datasetKeyless(facets.values.access[facets.d.access[id]]);
}
function weatherForecast({query,flags}) {
  return !(flags&4) && /\bweather\b/.test(query) && /\bforecasts?\b/.test(query);
}
function weatherDataset(id) {
  return ['weather','climate'].includes(topicKeys[facets.d.topic[id]]);
}
function scoredDatasets(ids,rows,offset,query) {
  const terms=datasetTerms(query);
  const words=terms.map(t=>' '+t+' ');
  const phrase=' '+terms.join(' ')+' ';
  const scores=new Float64Array(ids.length);
  const order=new Uint32Array(ids.length);
  for(let i=0;i<ids.length;i++){
    // Record layout: space-padded normalized ID, title, then searchable details.
    const row=rows[ids[i]-offset], end=row.indexOf('\t');
    const code=row.slice(1,end-1),title=row.slice(end+1,row.indexOf('\t',end+1));
    let score=0;
    if(query&&code===query)score=64;
    else if(query&&title===' '+query+' ')score=63;
    else if(terms.length){
      if(title===phrase)score=62;
      else if(title.startsWith(phrase))score=61;
      else if(title.includes(phrase))score=60;
      else for(const term of words)if(title.includes(term))score++;
    }
    let hash=2166136261;
    for(let k=0;k<code.length;k++)hash=Math.imul(hash^code.charCodeAt(k),16777619);
    scores[i]=score*4294967296+(hash>>>0);
    order[i]=i;
  }
  order.sort((a,b)=>scores[b]-scores[a]||ids[a]-ids[b]);
  return {ids:order.map(i=>ids[i]),scores:Float64Array.from(order,i=>scores[i])};
}

// The original Rust index is already normalized. Read just the ID and title
// from the same inflated bytes once, without retaining a second full TSV.
async function coreDatasetIndex(binary,source,delivery) {
  const data=await inflate(source);
  const find=await engine(binary,data,1);
  const block=new Uint8Array(data),decoder=new TextDecoder(),rows=[];
  for(let start=0;start<block.length;){
    const a=block.indexOf(9,block.indexOf(9,start)+1)+1;
    const b=block.indexOf(9,a),c=block.indexOf(9,b+1),end=block.indexOf(10,start);
    if(a<=start||b<a||c<b||end!==-1&&c>end)throw Error('Invalid dataset row');
    rows.push(' '+decoder.decode(block.subarray(a,b))+' \t '+decoder.decode(block.subarray(b+1,c))+' \t');
    if(end<0)break;
    start=end+1;
  }
  const allowed=datasetKeylessFlags(delivery,0,rows.length);
  return (query,flags)=>{
    let ids=find(query,flags&~1);
    if(flags&1)ids=ids.filter(id=>allowed[id]);
    return scoredDatasets(ids,rows,0,query);
  };
}

// Build the additional text index lazily on first dataset search.
async function metadataIndex(pages,manifest) {
  const {offset,groups,checksums,delivery}=manifest;
  const rows=[];
  let group=0;
  for(let i=0;i<pages.length;i++){
    const block=await readPage(pages[i],checksums[i]);
    for(const row of block) {
      while(rows.length+offset>=groups[group][0])group++;
      const [,source,place]=groups[group];
      const [id,title,date,by]=row;
      const more=source==='public'?row.slice(7).join(' '):source==='hub'?row.slice(4,9).join(' '):source==='kr'?row[7]:'';
      const terms=[source==='hub'?'hugging face huggingface':source==='archive'?'doi':source,
        place==='United Kingdom'?'uk united kingdom':place,by,date?.slice(0,4),more];
      rows.push(' '+normalize(id)+' \t '+normalize(title)+' \t '+normalize(terms.join(' '))+' ');
    }
    pages[i]=null;
  }
  if(rows.length!==manifest.count)throw Error('Incorrect dataset count');
  const allowed=datasetKeylessFlags(delivery,offset,rows.length);
  return function(query,flags) {
    const terms=datasetTerms(query);
    const alternatives={water:['groundwater','hydrology','eau'],rainfall:['precipitation'],india:['indian','भारत'],groundwater:['aquifer','भूजल'],'पानी':['water','groundwater'],'जल':['water','groundwater']};
    const keys=terms.map(t=>[t,...(flags&4?[]:alternatives[t]||[])].map(v=>' '+v+' '));
    const hits=[];
    for(let i=0;i<rows.length;i++){
      if(flags&1&&!allowed[i])continue;
      const line=rows[i];
      let j=0;
      for(;j<keys.length;j++) {
        const words=keys[j];
        if(line.includes(words[0]))continue;
        let match=false;
        for(let k=1;k<words.length;k++)if(line.includes(words[k])){match=true;break}
        if(!match)break;
      }
      if(j===keys.length)hits.push(i+offset);
    }
    return scoredDatasets(hits,rows,offset,query);
  };
}

// Generated function declarations must be self-contained in both worker scopes.
function datasetWorkerProgram(core) {
  const common=[bytes,inflate,datasetTerms,datasetKeyless,datasetKeylessFlags,scoredDatasets];
  const specific=core?[engine,coreDatasetIndex]:
    ['const normalize='+normalize.toString()+';', 'const unpackJSON='+unpackJSON.toString()+';',readPage,metadataIndex];
  return [...common,...specific].map(String).join('\n')+
    '\nlet boot;onmessage=async({data:m})=>{try{'+
    (core?'if(m.binary){boot=coreDatasetIndex(m.binary,m.source,m.delivery);return}':'if(m.pages){boot=metadataIndex(m.pages,m.manifest);return}')+
    'const run=await boot,result=run(m.query,m.flags);postMessage({n:m.n,result},[result.ids.buffer,result.scores.buffer])}catch(e){postMessage({error:true})}}';
}
let metadataWorker,metadataCount=0,metadataPending=new Map(),packError=false;
function startMetadataWorker(pages) {
  const url=URL.createObjectURL(new Blob([datasetWorkerProgram(false)],{type:'text/javascript'}));
  const w=new Worker(url);
  URL.revokeObjectURL(url);
  function fail(){
    packError=true;
    for(const resolve of metadataPending.values())resolve(null);
    metadataPending.clear();
    w.terminate();
  }
  w.onerror=fail;
  w.onmessage=({data})=>{
    if(data.error)return fail();
    metadataPending.get(data.n)?.(data.result);
    metadataPending.delete(data.n);
  };
  w.postMessage({pages,manifest:{groups:extension.groups,checksums:extension.checksums,delivery:cardIndex.delivery,
     offset:coreCounts.datasets,count:extension.stats.added.datasets}});
  return w;
}
async function searchMetadata(pair){
  if(packError)return null;
  try{
    const pages=await loadPages();
    if(!metadataWorker)metadataWorker=startMetadataWorker(pages);
    return await new Promise(resolve=>{
      const n=++metadataCount;
      metadataPending.set(n,resolve);
      metadataWorker.postMessage({query:pair.query,flags:pair.flags,n});
    });
  }catch(e){packError=true;return null}
}
function mergeDatasetHits(left,right,pair) {
  // Exact code and title matches outrank even an explicit task match.
  const a=left?.ids||[],b=right?.ids||[],tasks=[];
  const query=pair.base||pair.query;
  const forecast=weatherForecast(pair);
  for(const [key] of reviewedTasks()){
    if(!key.startsWith('d:'))continue;
    const id=Number(key.slice(2));
    if(!Number.isInteger(id)||id<0||id>=stats.datasets||hiddenData.has(id)||!datasetAccessMatches(id,pair.flags))continue;
    if(id<coreCounts.datasets?!datasetsOK:packError)continue;
    const g=pilotGuides[key];
    if(query&&(query===normalize(g.stableId)||query===normalize(g.title)))tasks.unshift(id);
    else if(!(pair.flags&4)&&matchedTask(key,query))tasks.push(id);
  }
  const ids=new Uint32Array(a.length+b.length+tasks.length);
  let i=0,j=0,n=0,inserted=false;
  while(i<a.length||j<b.length){
    const useLeft=j>=b.length||i<a.length&&left.scores[i]>=right.scores[j];
    const score=useLeft?left.scores[i]:right.scores[j];
    const id=useLeft?a[i++]:b[j++];
    // A weather forecast must match the subject or the full phrase in the title.
    if(hiddenData.has(id)||forecast && score<60*4294967296 && !weatherDataset(id))continue;
    if(tasks.length&&!inserted&&score<63*4294967296){
      ids.set(tasks,n);n+=tasks.length;inserted=true;
    }
    const task=tasks.indexOf(id);
    if(task>=0){
      if(inserted)continue;
      tasks.splice(task,1);
    }
    ids[n++]=id;
  }
  if(!inserted){ids.set(tasks,n);n+=tasks.length}
  return ids.subarray(0,n);
}
async function publishedDataset(id) {
  const response=await fetch('/api/v2/records/dataset/'+id,{
    signal:AbortSignal.timeout(12000),headers:{Accept:'application/json'},
  });
  if(response.status===404)return null;
  if(!response.ok)throw Error('Unable to check the dataset ID');
  const record=await response.json();
  if(record.id!==id||record.kind!=='dataset'||!Number.isInteger(record.position)||
    record.position<0||record.position>=stats.datasets||hiddenData.has(record.position))
    throw Error('Dataset ID lookup returned a different catalog revision');
  return record;
}
async function datasetLookup(pair){
  const unavailable=[];
  if(typeof hostedIndex!=='undefined'&&hostedIndex&&/^[a-f0-9]{24}$/.test(pair.query)){
    try {
      const record=await publishedDataset(pair.query);
      if(record)return {ids:datasetAccessMatches(record.position,pair.flags)?Uint32Array.of(record.position):
        new Uint32Array(),unavailable,exact:record.position};
    }catch{unavailable.push('Published dataset IDs');}
  }
  const settled=await Promise.allSettled([coreLookup(pair),searchMetadata(pair)]);
  const hits=settled.map((source,i)=>{
    if(source.status==='fulfilled'&&source.value!==null)return source.value;
    unavailable.push(i===0?'Original dataset index':'Supplemental dataset index');
    return null;
  });
  return {ids:mergeDatasetHits(...hits,pair),unavailable};
}
