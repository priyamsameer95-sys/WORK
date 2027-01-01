const atlasSearch=(()=>{
  const local={mode:'same-origin',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer'};
  async function load(params,kind){
    // The bootstrap can start a request before this script has downloaded.
    const response=await (globalThis.ciInstant?.(params) ?? fetch('/api/v2/instant?'+params,{
      ...local,signal:AbortSignal.timeout(5000)
    }));
    if(!response.ok)throw Error('Search unavailable');
    const data=await response.json();
    if(data.ranking!=='atlas'||!Array.isArray(data.items)||data.items.length>100||
       data.nextCursor||(data.total!=null&&data.total!==data.items.length))
      throw Error('Unexpected search response');
    const hit={key:params.toString(),s:[],d:[],order:[],rows:new Map(),answer:data.answer,
      notes:Array.isArray(data.notes)?data.notes.filter(note=>typeof note==='string'):[]};
    if(hit.answer?.status==='abstain')return hit;
    for(const row of data.items){
      const api=row.kind==='api',id=row.position,group=api?'s':'d';
      // Catalog ordinals are different from the positions used by the UI.
      // Reject a mismatched release instead of opening a different record.
      const extra=intake.row(group,id);
      if((!api&&row.kind!=='dataset')||(kind&&row.kind!==kind)||
         typeof row.id!=='string'||!row.id||!Number.isInteger(id)||id<0||
         (api?head[id]?.[0]!==row.id||hiddenAPIs.has(id):id>=stats.datasets||hiddenData.has(id))||
         (extra&&extra.id!==row.id)||hit.rows.has(group+id))
        throw Error('Search record mismatch');
      hit.rows.set(group+id,{row});
      hit.order.push({kind:group,id});
      hit.first ||= group;
      hit[group].push(id);
    }
    return hit;
  }
  function begin(topic,strict,options){
    if(!topic||strict||options.directMatch||intake.collection(topic)||Object.hasOwn(options,'atlas'))return;
    const tab=options.patch?.tab??scope.tab;
    const kind=tab==='apis'?'api':tab==='datasets'?'dataset':'';
    const params=new URLSearchParams({q:topic});
    if(kind)params.set('kind',kind);
    if(lookupCache?.atlas?.key===params.toString()){
      options.atlas=lookupCache.atlas;
      return;
    }
    // The search router discards stale replies after edits and navigation.
    return load(params,kind).then(hit=>{options.atlas=hit;},()=>{options.atlas=null;});
  }
  function notice(hit){
    if(scope.guides)return '';
    const notes=hit.notes.slice();
    if(hasFilters())notes.unshift('Filtering the top matches. Search APIs or datasets separately to check more sources.');
    if(hit.answer?.status==='abstain'&&typeof hit.answer.text==='string')notes.unshift(hit.answer.text);
    const visible=[...new Set(notes)].filter(note=>!(
      /^Unconfirmed requirements/i.test(note)&&hit.order?.length===1&&hit.rows.get(hit.order[0].kind+hit.order[0].id)?.row.unconfirmed?.length
    ));
    return visible.map(note=>'<p class="scope-note">'+esc(note)+'</p>').join('');
  }
  // The first dataset cards can render without waiting on detail shards.
  // Opening a card still loads its full record through the standard reader.
  function dataset(index){
    const row=lookupCache?.atlas?.rows.get('d'+index)?.row;
    if(!row||!/^[a-f0-9]{24}$/.test(row.id)||!row.title||!row.provider||
       ![row.title,row.provider,row.access,row.country,row.format,row.description].every(
         value=>value==null||typeof value==='string'))return;
    const code=datasetSkin[index];
    return {id:row.id,index,type:'d',topic:topicKeys[code>>2]||'data',variant:(code&3)+1,
      icon:'dataset',title:row.title,by:row.provider,region:row.country||'',
      summary:row.description||'',access:row.access||'Check access',info:row.format||'Dataset',live:false};
  }
  // Tokens stay in the active result set, out of markup, URLs and analytics.
  function card(html,key){
    const item=lookupCache?.atlas?.rows.get(key);
    if(typeof item?.row.feedback_token!=='string'||!item.row.feedback_token)return html;
    const title='hit-'+key+'-title';
    const controls='<div class="ci-rating" data-rating="'+key+'" role="group" aria-label="Result feedback">'+
      '<button type="button" data-vote="helpful" aria-describedby="'+title+'">Helpful</button>'+
      '<button type="button" data-vote="irrelevant" aria-describedby="'+title+'">Not relevant</button>'+
      '<span role="status"></span></div>';
    const boundary='</div><div class="rc-foot">';
    // Keep feedback after the useful action in reading and tab order.
    return html.endsWith('</article>') ? html.slice(0,-10)+controls+'</article>' :
      html.replace(boundary,controls+boundary);
  }
  function refresh(key,item){
    if(lookupCache?.atlas?.rows.get(key)!==item)return;
    const panel=results.querySelector('[data-rating="'+key+'"]');
    if(!panel)return;
    for(const button of panel.querySelectorAll('button')){
      button.setAttribute('aria-disabled',String(!!(item.pending||item.vote)));
      if(item.vote)button.setAttribute('aria-pressed',String(button.dataset.vote===item.vote));
    }
    panel.querySelector('[role=status]').textContent=item.vote?'Thanks for your feedback.':
      item.pending?'Saving…':item.failed?'Couldn’t save. Try again.':'';
  }
  results.addEventListener('click',async event=>{
    if(!event.isTrusted||results.hidden)return;
    const button=event.target.closest('button[data-vote]');
    const key=button?.closest('[data-rating]')?.dataset.rating;
    const item=key&&lookupCache?.atlas?.rows.get(key);
    if(!item||item.pending||item.vote)return;
    const token=item.row.feedback_token,outcome=button.dataset.vote;
    if(!token||!['helpful','irrelevant'].includes(outcome))return;
    item.pending=true;
    refresh(key,item);
    try{
      const response=await fetch('/api/v2/feedback',{...local,method:'POST',
        headers:{'Content-Type':'application/json'},body:JSON.stringify({token,outcome}),
        signal:AbortSignal.timeout(5000)});
      if(!response.ok||(await response.json()).accepted!==true)throw Error('Not accepted');
      item.vote=outcome;
    }catch{item.failed=true;}
    finally{item.pending=false;refresh(key,item);}
  });
  return {begin,notice,dataset,card,refresh};
})();
