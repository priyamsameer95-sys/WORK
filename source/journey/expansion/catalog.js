// Append to the original search snapshot without changing any published positions.
const coreCounts=extension.stats.original;
const hiddenAPIs=new Set(Object.keys(extension.suppressed.s).map(Number));
const hiddenData=new Set(Object.keys(extension.suppressed.d).map(Number));
let additionalServices=[], pagesReady;
const unpackJSON=async b=>JSON.parse(new TextDecoder().decode(await inflate(b)));
function supplementalDatasetAccess(key,file){
  if(key==='hub')return 'Keyless index'; // The source snapshot contains public, ungated repositories.
  return file?.access||'Check access';
}
function regionIndex(label) {
  const regions=cardIndex.geo.names;
  const i=regions.indexOf(label);
  return i>=0?i:regions.push(label)-1;
}
function serviceAuth(auth) {
  if (/^(?:no key|none|no API key(?: required)?)$/i.test(auth))return 'No API key required';
  if(auth==='Check access')return auth;
  if (/api key/i.test(auth))return 'API key required';
  if (/oauth/i.test(auth))return 'OAuth required';
  return auth?'Registration required':'Check access';
}
async function extendCatalog(fn) {
  const [services, encoded] = await Promise.all([
    unpackJSON(extension.services),
    extension.formats ? inflate(extension.formats.codes) : null
  ]);
  additionalServices=services;
  if(encoded){
    const bytes = new DataView(encoded);
    const n = extension.stats.added.datasets;
    if(bytes.byteLength!==n*2)throw Error('Dataset format index length mismatch');
    const codes = new Uint16Array(n);
    for(let i=0;i<n;i++)codes[i]=bytes.getUint16(i*2,true);
    cardIndex.fileFormats={offset:coreCounts.datasets,codes,labels:extension.formats.labels};
  }
  const country=[...bytes(cardIndex.geo.api)];
  const terms=additionalServices.map((r,i)=>{
    const row=addServiceCard(r,i), access=row[4], about=row[6];
    head.push(row);
    country.push(regionIndex(r.country||'Unspecified'));
    const token=s=>normalize(s||'');
    return ['38',+(access==='No API key required'),token(r.id),token(r.name),
      token([r.provider,r.country,r.topic].join(' ')),token(about),token(r.inputs.slice(0,260)+' '+r.outputs.slice(0,260))].join('\t');
  }).join('\n');
  if(extension.regional)for(const [sid,entry] of Object.entries(extension.regional)){
    const card=cardIndex.api[sid];
    if(card){card[5]=entry.purpose||card[5];card[6]=entry.access||card[6]}
  }
  if(extension.publicItems)head.forEach(([sid],i)=>{
    const item=extension.publicItems[sid],card=cardIndex.api[sid];
    if(!item||!card)return;
    card[0]=item.topic;
    card[2]=item.title;
    card[3]=item.provider;
    card[4]=item.country;
    card[5]=item.summary;
    card[6]=item.access;
    card[7]=item.format||'Reference';
    if(typeof plans!=='undefined')card[9]=Number(!!plans[sid]?.length);
    country[i]=regionIndex(item.country);
  });
  cardIndex.geo.api=btoa(String.fromCharCode(...country));
  const fn2=await engine(packed.engine,new TextEncoder().encode(terms),0);
  indexer=(query,flags)=>{
    const first=fn(query,flags).filter(i=>!hiddenAPIs.has(i));
    const second=fn2(query,flags).map(i=>i+coreCounts.apis);
    // Preserve the stable positions. Once task and topic matches have been added,
    // lookup applies rankAPIHits to this entire candidate set.
    const all=new Uint32Array(first.length+second.length);
    all.set(first);all.set(second,first.length);
    return all;
  };
  datasetSkin+=atob(extension.labels);
  for (const [end,key,area] of extension.groups) {
    cardIndex.geo.datasets.push([end,regionIndex(area)]);
    const file=key==='public'&&Object.values(extension.publicItems||{}).find(r=>r.datasetPosition===end-1);
    cardIndex.delivery.push([end,supplementalDatasetAccess(key,file),key==='archive'?'DOI metadata':'Catalog metadata']);
  }
  stats.datasets=coreCounts.datasets+extension.stats.added.datasets;
  stats.services=head.length;
}
function datasetGroup(id) {
  return extension.groups.find(([end])=>id<end);
}
// Defer the multi-megabyte metadata file until a dataset is needed. Never follow a provider URL here.
function loadPages() {
  if(!pagesReady)pagesReady=new Promise((resolve,reject)=>{
    const tag=document.createElement('script');
    tag.src=new URL(packed.files?.extendedDatasets||'datasets.js',location.href).href;
    tag.onload=()=>{
      tag.remove();
      if(globalThis.ciPages?.length===extension.checksums.length)resolve(globalThis.ciPages);
      else reject(Error('The local dataset pack and manifest differ.'));
    };
    tag.onerror=()=>{
      if(location.protocol==='file:'&&!tag.src.includes('/Common-Indices/datasets.js')){
        tag.src=new URL('Common-Indices/datasets.js',location.href).href;return;
      }
      tag.remove();
      reject(Error('Keep datasets.js with this edition of Common Indices.'));
    };
    document.head.append(tag);
  }).catch(error=>{pagesReady=undefined;throw error});
  return pagesReady;
}
async function readPage(chunk,expected){
  if(globalThis.crypto?.subtle){
    const hash=await crypto.subtle.digest('SHA-256', new TextEncoder().encode(chunk));
    const actual=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
    if(actual!==expected)throw Error('Dataset page belongs to another edition.');
  }
  return unpackJSON(chunk);
}
async function additionalDataset(id){
  const n=id-coreCounts.datasets,index=Math.floor(n/extension.size);
  const cacheKey='extra'+index;
  if(!cache.has(cacheKey)) {
    if(cache.size>=36)cache.delete(cache.keys().next().value);
    const checksum=extension.checksums[index];
    const prefix=packed.files?.extendedDatasetPrefix;
    // Text search already loaded every compressed page. Reuse its copy, but
    // never wait for the full download to open a detail link on its own.
    const shard=async()=>{
      const response=await fetch(prefix+checksum+'.txt');
      if(!response.ok)throw Error('Unable to load this dataset shard.');
      return readPage(await response.text(),checksum);
    };
    const loaded=prefix && pagesReady && !packError && globalThis.ciPages?.[index];
    const data=!prefix ? loadPages().then(pages=>readPage(pages[index],checksum))
      : loaded ? readPage(loaded,checksum).catch(shard) : shard();
    const read=data.catch(error=>{
      if(cache.get(cacheKey)===read)cache.delete(cacheKey);
      throw error;
    });
    cache.set(cacheKey,read);
  }
  const row=(await cache.get(cacheKey))[n%extension.size];
  const [,key,area,snapshot]=datasetGroup(id);
  const [code,service,asof,publisher,licence,format]=row;
  const escKey=encodeURIComponent(code);
  let docs,source,origin;
  if(key==='public'){
    docs=source=row[6];origin=publisher;
  }else if(key==='archive') {
    docs='https://doi.org/'+code.split('/').map(encodeURIComponent).join('/');
    origin='Google Dataset Search · DOI archive';
    source='https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets';
  }else if(key==='kr'){
    docs='https://www.data.go.kr/data/'+code+'/fileData.do';
    origin='Korea Public Data Portal';
    source='https://www.data.go.kr/data/15121937/fileData.do';
  }else if(key==='fr'){
    docs='https://www.data.gouv.fr/datasets/'+encodeURIComponent(row[8]);
    origin='data.gouv.fr';
    source='https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr';
  }else if(key==='hub'){
    docs='https://huggingface.co/datasets/'+code;
    source='https://huggingface.co/api/datasets/'+code;
    origin='Hugging Face';
  }else{
    docs='https://data.europa.eu/data/datasets/'+escKey;
    source='https://data.europa.eu/data/catalogues/'+encodeURIComponent(key);
    origin='data.europa.eu · '+key;
  }
  return {extension:true,family:'dataset',datasetID:id,key,code,service,area,publisher,
    raw:row,originName:origin,asof,snapshot,licence,format,docs_url:docs,source_url:source,
    access:supplementalDatasetAccess(key,key==='public'?{access:row[9]}:null),route_role:key==='archive'?'DOI metadata':'Catalog metadata'};
}
function additionalService(i){
  const r=additionalServices[i-coreCounts.apis];
  return {...r,extension:true,service_id:r.id,service:r.name,publisher:r.provider,area:r.country,docs_url:r.docs};
}
function extensionDetails(r,prepared=false) {
  detail.classList.add('guide-page');
  const data=r.family==='dataset', hub=r.key==='hub', doi=r.key==='archive';
  const model=data?modelForDataset(r,r.datasetID):modelForApi(head[byID.get(r.id)],byID.get(r.id),false);
  const label=data?(doi?'Open DOI record':hub?'Open dataset card':'Open dataset record'):'Open documentation';
  const notes=r.id?.startsWith('in-setu-')?'Archived 2021 contract. Current issuer availability is unverified. The original service requires partner credentials and consent.':
    r.protocol?'The public request reads catalog metadata. Individual datasets may have their own access rules.':
    r.lane==='asia'?'The Korean register lists field labels across operations. Confirm exact parameter names, required values and endpoint paths in the provider documentation.':
    data?(doi?'This archival record identifies a research dataset by DOI. Check the latest version, files, attribution and reuse terms at the repository.':
    'Use the source record to check files, reuse terms, availability and the most recent update.'):
    'Provider documentation describes the contract. Confirm current availability and credentials before sending a request.';
  const line=(value,index)=>value?'<span'+(!data&&index===0?' data-signal="'+accessSignal(value)+'"':'')+'>'+esc(value)+'</span>':'';
  const meta=data?[r.area,r.format,r.asof]:[model.access,r.area,model.info];
  const text=data?(hub?[r.raw[7],r.raw[6],r.raw[9]].filter(Boolean).join(' · ').replaceAll('_',' '):r.raw[7]||''):r.description;
  const example=typeof plans!=='undefined'&&plans[r.id]?.[0]?.url||r.url;
  const field=(title,value)=>value?.length>510?toggle(title,para(value)):sect(title,para(value));
  const links=[out(r.docs_url,label),r.spec&&r.spec!==r.docs_url&&out(r.spec,'Specification'),!prepared&&example&&r.method==='GET'&&model.access==='No API key required'&&!/[{}]/.test(example)&&out(example,'View provider response')].filter(Boolean).join(' ');
  const source=data?r.source_url:r.source;
  const sourceLink=source!==r.docs_url&&source!==r.spec?out(source,data?'Source metadata':'Source reference'):'';
  detail.innerHTML='<div class="above">'+action('back','← Back to results','back')+'</div>'+
    '<header class="identity rc-'+safeScene(model.topic,model.variant)+'"><div class="byline">'+
    resultIcon(model.icon)+esc(r.publisher)+(data?' · Dataset':' · API')+'</div><h1>'+esc(data?model.title:r.service)+'</h1>'+
    para((data&&typeof datasetDescription==='function'&&datasetDescription(r))||text)+'<div class="identityLine">'+meta.map(line).join('')+'</div></header>'+
    '<section class="accessPath"><h2>'+(data?'Find files and access terms':prepared?'Provider documentation':r.lane==='asia'?'Find the endpoint':'Check access')+'</h2>'+para(notes)+links+'</section>'+
    (data?sect('Dataset record',facts([['Identifier',r.code],...(model.title!==r.service?[['Original title',r.service]]:[]),['Catalog',r.originName],['Last modified',r.asof||'Not supplied'],
      ['Source format',r.format],
      ...(hub?[['Modality',r.raw[6]],['Task',r.raw[7]],['Language',r.raw[8]],['Size range',r.raw[9]],['Reported downloads at import',count(r.raw[10])]]:
        [['Update frequency',r.raw[6]]])])):
      sect('Access',facts([['Authentication',r.auth||'Check provider requirements'],['Method',r.method||'See individual operations in the documentation'],
          ['Endpoint',prepared?'See the current request above':example?'See the address below':'Provided in the service documentation or during onboarding'],
          ['License',r.license||'Provider terms apply']])+(!prepared&&example?code((r.method?r.method+' ':'')+example):''))+
        field('Inputs',r.inputs)+field('Outputs',r.outputs))+
    sect('Source',facts([['Reference',r.id],['Catalog snapshot',r.snapshot||r.updated],
        [data?'Catalog region':'Coverage',r.area],['Topic',topicName(model.topic)],...(r.verification?[['At import',r.verification]]:[])])+sourceLink+
        (r.lane==='global_v3'?para('Portal metadata adapted from the Dateno Data Portals Registry under CC BY 4.0. Coverage refers to the institution’s location.')+out('https://github.com/datenoio/dataportals-registry','Dateno registry')+' '+out('https://creativecommons.org/licenses/by/4.0/','Metadata license'):'')+
        (doi?para('Metadata adapted from Google AI, Dataset Search metadata for datasets, CC BY 4.0. The original dataset has its own terms.')+out('https://creativecommons.org/licenses/by/4.0/','Metadata license'):''));
}


function addServiceCard(r,i){
    const access=serviceAuth(r.auth);
    const about=r.description;
    const format=(about.match(/Response format: ([\w ]+)/)?.[1] ||
      r.outputs.match(/\b(?:GeoJSON|JSON|XML|CSV)\b/i)?.[0] || (r.spec?'API specification':'Reference'));
    const row=[r.id,r.name,r.provider,r.country,access,'API',about,0,'Provider documentation',r.method,'reference'];
    const trial=typeof plans!=='undefined'&&plans[r.id]?.[0];
    cardIndex.api[r.id]=[r.label,i%4+1,r.name,r.provider,r.country,about,access,trial?trial.format.toUpperCase():format,r.lane==='asia'?'agency':'provider',Number(!!trial)];
    return row;
}
async function openExpandedLibrary(home,local) {
  (await unpackJSON(extension.services)).forEach(addServiceCard);
  showLibrary(home,local);
}
