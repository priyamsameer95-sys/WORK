// Only the row summaries and facet columns are needed to show the first page.
// Full examples, endpoint plans, and extended service records load on open.
const firstSearch = (() => {
  const paths = __CATALOG_FILES__, {read}=firstLoad;
  const candidates = apiCandidates(paths.terms,read);
  const quick = new Map(), names = new Map();
  let engineLoad, full, samples, files;
  const key = (query,flags) => JSON.stringify([query,flags]);
  const both = (a,b) => {
    const first = a.filter(i=>!hiddenAPIs.has(i));
    const result = new Uint32Array(first.length+b.length);
    result.set(first);
    for(let n=0;n<b.length;n++) result[first.length+n]=b[n]+coreCounts.apis;
    return result;
  };
  function complete() {
    if (!engineLoad) engineLoad = Promise.all(paths.engines.map(async hash=>
      engine(packed.engine,await read(hash,'bytes'),0)
    )).then(([a,b])=>{
      full=(query,flags)=>both(a(query,flags),b(query,flags));
    }).catch(error=>{engineLoad=undefined;throw error;});
    return engineLoad;
  }
  function ensure(raw,strict) {
    if (full || !raw.trim()) return null;
    const parsed=prepare(raw);
    const query=strict ? parsed.term : parsed.corrected;
    const flags=parsed.flags | (strict?4:0);
    const id=key(query,flags);
    const required = [...new Set([parsed.base,query])].filter(Boolean);
    if (quick.has(id) && required.every(word=>names.has(word))) return null;
    return Promise.all([candidates(query,flags), ...required.map(candidates.names)])
      .catch(()=>[null]).then(([ids,...exact])=>{
      if (!ids || (!ids.length && parsed.tokens.length>1)) return complete();
      if (names.size>=32) names.clear();
      required.forEach((word,i)=>names.set(word,exact[i].filter(n=>!hiddenAPIs.has(n))));
      if (quick.size>=12) quick.delete(quick.keys().next().value);
      quick.set(id,ids.filter(i=>!hiddenAPIs.has(i)));
    });
  }
  function lookupIds(query,flags) {
    if (full) return full(query,flags);
    const ids=quick.get(key(query,flags));
    if (!ids) throw Error('Missing API lookup');
    return ids;
  }
  async function service(position) {
    const n=position-coreCounts.apis;
    const rows=await read(paths.detail[Math.floor(n/64)]);
    const r=rows[n%64];
    if (!r || r.id!==head[position][0]) throw Error('API detail mismatch');
    return {...r,extension:true,service_id:r.id,service:r.name,publisher:r.provider,area:r.country,docs_url:r.docs};
  }
  function tester() {
    return samples ||= read(paths.tester).then(data=>{
      // Always reapply the browser-side request checks to the complete plans.
      configureHostedPlans(data.plans,cardIndex.api,testerGaps);
      Object.assign(plans,data.plans);
      Object.assign(examples,data.examples);
    }).catch(error=>{samples=undefined;throw error;});
  }
  function references() {
    return files ||= read(paths.files).then(data=>Object.assign(packed.files,data))
      .catch(error=>{files=undefined;throw error;});
  }
  async function load() {
    const route=new URLSearchParams(location.hash.slice(1));
    const raw=(route.get('q')||q.value).trim().slice(0,200);
    const first=route.has('view') ? null : ensure(raw,route.has('literal'));
    const [meta,rows,encoded,categories]=await Promise.all([
      read(paths.metadata), Promise.all(paths.rows.map(hash=>read(hash))),
      read(paths.labels,'bytes'), unpack('cats'), first
    ]);
    cardIndex.geo=meta.geo;
    cardIndex.api=Object.create(null);
    Object.assign(plans,meta.plans);
    Object.assign(extension,{publicItems:meta.publicItems,regional:meta.regional,coverageNotes:meta.coverageNotes});
    cat=categories;
    head=[];
    byID=new Map();
    for (const batch of rows) for (const [row,card,protocol] of batch) {
      byID.set(row[0],head.length);
      if (head.length>=coreCounts.apis) additionalServices.push({protocol});
      cardIndex.api[row[0]]=card;
      head.push(row);
    }
    const total=coreCounts.datasets+extension.stats.added.datasets;
    if (head.length!==paths.terms.rules.total || encoded.byteLength!==total+2*extension.stats.added.datasets)
      throw Error('Unexpected catalog revision');
    datasetSkin=new Uint8Array(encoded,0,total);
    const formats = new DataView(encoded,total);
    const codes = new Uint16Array(extension.stats.added.datasets);
    for (let i=0;i<codes.length;i++) codes[i]=formats.getUint16(2*i,true);
    cardIndex.fileFormats={offset:coreCounts.datasets,codes,labels:extension.formats.labels};
    for (const [end,key,area] of extension.groups) {
      cardIndex.geo.datasets.push([end,regionIndex(area)]);
      const file=key==='public'&&Object.values(extension.publicItems||{}).find(r=>r.datasetPosition===end-1);
      cardIndex.delivery.push([end,supplementalDatasetAccess(key,file),key==='archive'?'DOI metadata':'Catalog metadata']);
    }
    stats.datasets=total;
    stats.services=head.length;
    indexer=lookupIds;
    if(new URLSearchParams(location.search).has('library')){
      await tester();
      showLibrary(location.pathname,cardLive);
      return false;
    }
    return true;
  }
  return {load,ensure,service,complete,references,tester,names,hasEngine:()=>!!full};
})();
