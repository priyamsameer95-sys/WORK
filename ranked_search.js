// A snapshot is only a shortcut for the same query in the same catalog.
// Missing or damaged data falls through to the existing worker and readers.
function decodeRanked(buffer, outline, paths, expected) {
  const view=new DataView(buffer);
  const size=view.getUint32(0,true), start=size+4;
  const info=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,4,size)));
  const count=(buffer.byteLength-start)/6;
  const {original,added}=extension.stats, offset=original.datasets, total=offset+added.datasets;
  if(info.q!==expected || !Number.isInteger(count) || count<1 || count>total ||
     info.exact<0 || info.exact>count || (outline && outline.directory.length!==paths.terms.rules.total))
    throw Error('Unexpected result snapshot');
  const ids=new Uint32Array(count);
  const columns=outline && new Uint8Array(total+2*added.datasets);
  const values=outline && new DataView(columns.buffer);
  function column(id,label,format){
    if(id>=total)throw Error('Invalid result position');
    columns[id]=label;
    if(id>=offset)values.setUint16(total+2*(id-offset),format,true);
  }
  for(let i=0;i<count;i++){
    const id=view.getUint16(start+3*i,true)+65536*view.getUint8(start+3*i+2);
    ids[i]=id;
    if(id>=total)throw Error('Invalid dataset position');
    if(outline)column(id,view.getUint8(start+3*count+i),view.getUint16(start+4*count+2*i,true));
  }
  if(!outline)return {ids,exact:info.exact,records:new Map(info.records),query:info.q};
  for(const row of outline.extras)column(...row);
  // Include the fields needed for global filters and tester coverage, even
  // for APIs outside this search. Only matches need a title and description.
  const rows=outline.directory.map(([id,topic,access,format,live])=>
    [[id],[topic,null,null,null,null,null,access,format,null,live],false]);
  for(const [i,row,card,protocol] of info.rows){
    if(row[0]!==rows[i][0][0])throw Error('Unexpected API position');
    rows[i]=[row,card,protocol];
  }
  return {ids,exact:info.exact,records:new Map(info.records),aliases:new Map(info.aliases),
    candidates:Uint32Array.from(info.candidates),query:info.q,rows:[rows],encoded:columns.buffer};
}

// This code is installed in firstSearch beside the original recovery path.
function rankedCatalog(paths,read) {
  let partial=false, active, loading;
  function matches(raw,strict){
    if(!active || strict)return false;
    const parsed=prepare(raw);
    return !parsed.flags && active.query===parsed.corrected && active.aliases.has(parsed.base);
  }
  async function start(raw,route) {
    const early=firstLoad.early;
    if(!early || route.has('view') || route.has('literal'))return;
    try{
      const parsed=prepare(raw);
      if(parsed.flags)return;
      const [buffer,outline]=await early;
      const data=decodeRanked(buffer,outline,paths,parsed.corrected);
      if(!data.aliases.has(parsed.base))return;
      active=data;
      partial=true;
      return data;
    }catch{ /* Complete catalog files stay available independently. */ }
  }
  function expand() {
    if(!partial)return null;
    if(!loading)loading=Promise.all([Promise.all(paths.rows.map(hash=>read(hash))),read(paths.labels,'bytes')])
      .then(([batches,encoded])=>{
        if(encoded.byteLength!==stats.datasets+2*extension.stats.added.datasets)throw Error('Catalog columns missing');
        let i=0;
        for(const batch of batches)for(const [row,card,protocol] of batch){
          if(head[i][0]!==row[0])throw Error('Unexpected API revision');
          head[i]=row;
          cardIndex.api[row[0]]=card;
          if(i>=coreCounts.apis)additionalServices[i-coreCounts.apis]={protocol};
          i++;
        }
        if(i!==head.length)throw Error('Incomplete API directory');
        datasetSkin=new Uint8Array(encoded,0,stats.datasets);
        const values=new DataView(encoded,stats.datasets);
        const codes=cardIndex.fileFormats.codes;
        for(let j=0;j<codes.length;j++)codes[j]=values.getUint16(2*j,true);
        facets=makeFacets();
        facets.s.ids=facets.s.ids.filter(n=>!hiddenAPIs.has(n));
        partial=false;
        active.rows=active.encoded=null;
      }).catch(e=>{loading=undefined;throw e});
    return loading;
  }
  const previews=new Map();
  async function lookup(pair){
    if(pair.flags)return;
    if(!active || pair.query!==active.query){
      const key=firstLoad.snapshot(pair.query);
      if(!key || partial)return;
      try{
        const data=decodeRanked(await read(key,'bytes'),null,paths,pair.query);
        if(previews.size>=72)previews.clear();
        for(const [id,row] of data.records)previews.set(id,row);
        return data;
      }catch{return;}
    }
    // Snapshot order already includes all score tie-breakers. The final merge
    // only needs the boundary between exact hits and reviewed task results.
    const {ids,exact}=active;
    return {ids,exact};
  }
  return {start,expand,lookup,matches,record:id=>active?.records.get(id)||previews.get(id)};
}
