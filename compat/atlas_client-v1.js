// Only submitted searches reach the same-origin catalog. Suggestions, browse,
// literal matching and the two local collections keep their existing engines.
const atlasSearch=(()=>{
  async function load(params,kind){
    const hit={key:params.toString(),s:[],d:[],notes:[]};
    const seen=new Set();
    // Atlas ranks at most 100 rows. Keep both pages for the existing facet
    // counts, tab previews, keyboard navigation and More buttons.
    for(let page=0;page<2;page++){
      const response=await fetch('/api/v2/search?'+params,{
        mode:'same-origin',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer',
        signal:AbortSignal.timeout(5000)
      });
      if(!response.ok)throw Error('Search unavailable');
      const data=await response.json();
      if(data.ranking!=='atlas'||!Array.isArray(data.items)||data.items.length>50)
        throw Error('Unexpected search response');
      if(!page){
        hit.answer=data.answer;
        if(Array.isArray(data.notes))hit.notes=data.notes.filter(note=>typeof note==='string');
        if(hit.answer?.status==='abstain')break;
      }
      for(const row of data.items){
        const api=row.kind==='api', id=row.position, group=api?'s':'d';
        // Catalog ordinals are different from the positions used by the UI.
        // Reject a mismatched release instead of opening a different record.
        if((!api&&row.kind!=='dataset')||(kind&&row.kind!==kind)||
           typeof row.id!=='string'||!row.id||!Number.isInteger(id)||id<0||
           (api?head[id]?.[0]!==row.id||hiddenAPIs.has(id):id>=stats.datasets||hiddenData.has(id))||
           (intake.row(group,id)&&intake.row(group,id).id!==row.id)||seen.has(group+id))
          throw Error('Search record mismatch');
        seen.add(group+id);
        hit.first ||= group;
        hit[group].push(id);
      }
      if(!data.nextCursor)break;
      if(page||typeof data.nextCursor!=='string')throw Error('Unexpected search cursor');
      params.set('cursor',data.nextCursor);
    }
    return hit;
  }
  function begin(topic,strict,options){
    if(!topic||strict||options.directMatch||intake.collection(topic)||Object.hasOwn(options,'atlas'))return;
    const tab=options.patch?.tab??scope.tab;
    const kind=tab==='apis'?'api':tab==='datasets'?'dataset':'';
    const params=new URLSearchParams({q:topic,limit:50});
    if(kind)params.set('kind',kind);
    if(lookupCache?.atlas?.key===params.toString()){
      options.atlas=lookupCache.atlas;
      return;
    }
    // The search router already discards a stale wait when a visitor edits
    // the query or navigates away. Keep replies on that route's own options.
    return load(params,kind).then(hit=>{options.atlas=hit;},()=>{options.atlas=null;});
  }
  function notice(hit){
    if(hasFilters()||scope.guides)return '';
    const notes=hit.notes.slice();
    if(hit.answer?.status==='abstain'&&typeof hit.answer.text==='string')notes.unshift(hit.answer.text);
    return notes.map(note=>'<p class="scope-note">'+esc(note)+'</p>').join('');
  }
  return {begin,notice};
})();
