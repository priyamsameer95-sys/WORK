// Rank the union of Rust candidates using the same evidence for every source.
// Source batch, popularity and browser history are deliberately absent.
const taskNoise=new Set(('a an and api apis are at by can could data dataset datasets do does find for from get give how i in is it list me my of on our please public search show the this to use using want with you your').split(' '));
const wordForms={
  पानी:'water',जल:'water',pani:'water',भूजल:'groundwater',भारत:'india',indian:'india',bharat:'india',
  demographic:'population',agricultural:'agriculture',
  मौसम:'weather',mausam:'weather',meteo:'weather',वर्षा:'rainfall',बारिश:'rainfall',
  मूल्य:'price',भाव:'price',मंडी:'mandi',जनसंख्या:'population',प्रदूषण:'pollution',
};
function rankWord(word){
  const singular=word.length>3 && /s$/.test(word) && !/(ss|us|is|ies|ics|news|nss)$/.test(word) ? word.slice(0,-1) : word;
  return Object.hasOwn(wordForms,singular)?wordForms[singular]:singular;
}
function rankTerms(q) {
  return [...new Set(q.split(' ').filter(w=>w&&!taskNoise.has(w)).slice(0,20).map(rankWord))];
}
function taskTypo(a,b) {
  // One transposition, insertion, deletion or substitution. Never correct IDs or numbers.
  if(a.length<5||b.length<5||Math.abs(a.length-b.length)>1||!/^[a-z]+$/.test(a)||!/^[a-z]+$/.test(b))return false;
  let i=0;
  while(i<a.length&&a[i]===b[i])i++;
  if(a.length!==b.length)return a.slice(i+Number(a.length>b.length))===b.slice(i+Number(b.length>a.length));
  return a.slice(i+1)===b.slice(i+1)||
    (a[i]===b[i+1]&&a[i+1]===b[i]&&a.slice(i+2)===b.slice(i+2));
}
let taskIndex;
function reviewedTasks() {
  if(taskIndex)return taskIndex;
  taskIndex=new Map();
  if(typeof pilotGuides!=='undefined'){
    for(const [id,guide] of Object.entries(pilotGuides)){
      const phrases=[];
      for(const task of guide.tasks||[])for(const phrase of [task.name,...(task.aliases||[])]){
        if(!phrase)continue;
        const words=rankTerms(prepare(phrase).base);
        if(words.length)phrases.push({task,words});
      }
      taskIndex.set(id,phrases);
    }
  }
  return taskIndex;
}
function matchReviewedTask(id,words) {
  if(!words.length)return null;
  let best=null,confidence=0;
  // A single approved phrase must cover the entire request. Don't merge
  // unrelated examples, drop geographic qualifiers, or guess missing capabilities.
  for(const candidate of reviewedTasks().get(id)||[]){
    const list=candidate.words;
    if(words.length>list.length||words.length*3<list.length*2)continue;
    const missing=words.filter(w=>!list.includes(w));
    if(missing.length && (missing.length>1 || !list.some(w=>!words.includes(w)&&taskTypo(missing[0],w))))continue;
    const score=(words.length===list.length?4:2)-missing.length;
    if(score>confidence){best=candidate.task;confidence=score;}
    if(score===4)break;
  }
  return best;
}
function matchedTask(id,query) {
  if(!query||!reviewedTasks().has(id))return null;
  return matchReviewedTask(id,rankTerms(prepare(query).base));
}

let apiNameIndex;
function apiNames() {
  if(apiNameIndex)return apiNameIndex;
  const names=new Map();
  head.forEach(([id,original],i)=>{
    if(typeof hiddenAPIs!=='undefined'&&hiddenAPIs.has(i))return;
    for(const name of [id,original,cardIndex.api[id][2]]){
      const key=normalize(name);
      if(!key)continue;
      if(!names.has(key))names.set(key,new Set());
      names.get(key).add(i);
    }
  });
  apiNameIndex=names;
  return names;
}
function rankField(value) {
  return ' '+normalize(value||'').split(' ').map(rankWord).join(' ')+' ';
}
const apiFeatures=new Map();
function apiEvidence(i) {
  const [id,original]=head[i],intro=head[i][6];
  if(apiFeatures.has(id))return apiFeatures.get(id);
  const [topic,,title,provider,region,summary,access]=cardIndex.api[id];
  const secondary=cardIndex.geo.secondary.api[i]||[];
  const where=rankField([region,...secondary.map(j=>cardIndex.geo.names[j])].join(' '));
  const result={
    id, access, region, where, metadata:topic==='data'||/repository metadata|ListMetadataFormats/i.test(title+' '+original+' '+(intro||'')),
    named:[normalize(title),normalize(original)],
    title:rankField(title), original:rankField(original),
    provider:rankField(provider), text:rankField(summary+' '+(intro||'')),
    topic:rankField(topic+' '+(cardIndex.topics[topic]?.[0]||'')),
    runnable:!!cardIndex.api[id][9] || (typeof testerGaps!=='undefined'&&testerGaps[id]==='post'),
    retired:(typeof pilotGuides!=='undefined'&&pilotGuides[id]?.maintenance==='unmaintained')||/\b(no longer maintained|discontinued|deprecated|archived|retired)\b/i.test(summary),
  };
  apiFeatures.set(id,result);
  return result;
}
function rankingIntent(query,raw,flags) {
  const base=prepare(raw||query).base;
  const terms=rankTerms(query);
  return {query,base,terms,phrase:' '+terms.join(' ')+' ',flags,
    tasks:flags&4?[]:rankTerms(base)};
}
function evidenceRank(e,intent,task) {
  const {base,query,terms,phrase,flags}=intent;
  // Use discrete tiers so many weak signals cannot outweigh a precise match.
  const exactId=normalize(e.id);
  if(exactId===base||exactId===query)return [9,0,0,0,0,'Exact listing ID'];
  if(e.named.includes(base)||e.named.includes(query))return [8,0,0,0,0,'Exact API name'];
  const usable=Number(e.runnable)-2*Number(e.retired);
  if(task)return [7,0,0,0,usable,task.name];
  let named=0,region=0,related=0,covered=0,described=0;
  for(const t of terms){
    const word=' '+t+' ';
    const inTitle=e.title.includes(word)||e.original.includes(word);
    const place=e.where.includes(word);
    const topic=e.topic.includes(word);
    const partial=flags&2&&t===terms.at(-1)&&e.title.includes(' '+t);
    if(inTitle||partial)named++;
    if(place)region++;
    if(e.text.includes(word))described++;
    if(inTitle||partial||place||topic)related++;
    if(inTitle||partial||place||topic||e.text.includes(word)||e.provider.includes(word))covered++;
  }
  // A catalog pointer is less direct than an actual measurement unless the
  // query asks about the catalog itself.
  const metadataPenalty=e.metadata&&!/\b(catalogs?|catalogue|metadata|directory|portals?|index|repositories|repository|archives?|oai|pmh|listmetadataformats)\b/.test(base)?1:0;
  const contiguous=terms.length>1 && (e.title.includes(phrase)||e.original.includes(phrase));
  const tier=contiguous?6:terms.length===related?5:terms.length===covered?4:covered?3:2;
  const reason=region&&e.region&&terms.some(t=>rankField(e.region).includes(' '+t+' '))?'Covers '+e.region:
    contiguous?'Phrase in title':named===terms.length?'Title match':
    related===terms.length?'Topic match':covered===terms.length?'Description or provider match':'Related search terms';
  const starts=terms.length&&e.title.startsWith(phrase);
  // For a one-word topic, prefer a cataloged subject over an incidental
  // word in an institution's name. Exact IDs, names and tasks still lead.
  const subject=terms.length===1&&e.topic.includes(phrase);
  return [tier-metadataPenalty+(subject?0.25:0),region,covered,named,usable*4+Number(starts)*2+Number(described===terms.length),reason];
}
function searchReason(id,query,listing) {
  if(!query)return '';
  const task=matchedTask(id,query);
  const i=byID.get(id);
  if(i==null){
    const guide=typeof pilotGuides!=='undefined'&&pilotGuides[id];
    if(guide&&normalize(guide.stableId)===normalize(query))return 'Exact dataset ID';
    if(guide&&normalize(guide.title)===normalize(query))return 'Exact dataset name';
    if(task)return 'Matched task · '+task.name;
    if(!listing)return '';
    const q=prepare(query).corrected;
    if(!q)return '';
    const title=normalize(listing.title),code=normalize(listing.id);
    if(code===q||normalize(listing.id.split(':').slice(1).join(':'))===q)return 'Exact dataset ID';
    if(title===q)return 'Exact dataset name';
    const terms=datasetTerms(q),words=' '+title+' ';
    if(terms.length&&words.includes(' '+terms.join(' ')+' '))return terms.length===1?'Title match':'Phrase in title';
    if(terms.some(t=>words.includes(' '+t+' ')))return 'Search terms in title';
    return 'Catalog metadata match';
  }
  const a=prepare(query);
  if(!a.corrected)return a.flags&1?'No API key required':'';
  const reason=evidenceRank(apiEvidence(i),rankingIntent(a.corrected,query,a.flags),task)[5];
  return task&&reason===task.name?'Matched task · '+reason:reason;
}
function rankAPIHits(ids,query,flags,raw=query) {
  const intent=rankingIntent(query,raw,flags);
  const isKeyless=i=>['No API key required','No key, header required'].includes(cardIndex.api[head[i][0]][6]);
  if(!query&&!intent.base)return flags&1?ids.filter(isKeyless):ids;
  const found=new Set(ids),tasks=new Map();
  for(const q of [intent.base,query])if(q)for(const i of apiNames().get(q)||[])found.add(i);
  if(intent.tasks.length)for(const [id] of reviewedTasks()){
    const i=byID.get(id);
    if(i==null||typeof hiddenAPIs!=='undefined'&&hiddenAPIs.has(i))continue;
    const task=matchReviewedTask(id,intent.tasks);
    if(task){found.add(i);tasks.set(i,task);}
  }
  const rows=[];
  for(const i of found){
    if(flags&1 && !isKeyless(i))continue;
    const e=apiEvidence(i);
    rows.push({i,id:e.id,key:evidenceRank(e,intent,tasks.get(i))});
  }
  rows.sort((a,b)=>{
    for(let i=0;i<5;i++)if(a.key[i]!==b.key[i])return b.key[i]-a.key[i];
    return a.id<b.id?-1:a.id>b.id?1:0;
  });
  return Uint32Array.from(rows,row=>row.i);
}
