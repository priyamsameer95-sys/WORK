function groupMarkup(kind,preview) {
  const api=kind==='s', explore=kind==='p';
  const total=explore?matches.p.length:matches[kind].ids.length;
  if(!total) return '';
  const name=api?(typeof publicQuery==='function'&&publicQuery(active)&&matches.s.ids.some(i=>extension.publicItems[head[i][0]]?.kind==='restricted')?'APIs and access references':'APIs'):'Datasets', mode=api?'apis':'datasets';
  const link=!api&&lookupCache?.unavailable?.length?'View dataset results →':'View all '+count(total)+' →';
  const title=preview?`<div class="group-title"><h2>${name}</h2>${total>3?action('tab:'+mode,link):''}</div>`:'';
  const id=explore?'exploreResults':api?'apiResults':'datasetResults';
  return `<section>${title}<div class="listing-grid" id="${id}"></div>${preview?'':`<p class="ci-result-progress" id="ci-progress-${kind}"></p><button type="button" class="more" id="more-${kind}" data-act="more:${kind}" hidden>More ${explore?(scope.guides?'guides':'results'):api?'APIs':'datasets'} ${svg('down')}</button>`}</section>`;
}
function renderCard(kind,id) {
  const asCard=model=>{
    const key=kind==='s'?model.id:'d:'+id;
    if(kind==='s'&&id>=coreCounts.apis&&additionalServices[id-coreCounts.apis]?.protocol){
      model={...model,info:'Catalog metadata · '+model.info};
    }
    if(kind==='s' && /repository metadata/i.test(model.title) && /ListMetadataFormats/i.test(plans[key]?.[0]?.url||model.summary||'')){
      const short=model.title.split(/ · | [–—] /)[0];
      model={...model,title:short+' · Repository metadata',summary:'List the metadata formats supported by '+short+(model.region&&model.region!=='Global'?' in '+model.region:'')+'.'};
    }
    const row=lookupCache?.atlas?.rows?.get(kind+id)?.row;
    const g=pilotGuides[key];
    model={...model,title:row?.displayTitle||model.title,evidence:row||localEvidence(model,g)};
    // Keep what comes back visible even if the matched task only explains why to use it.
    if(g){
      const description=kind==='s' && id<coreCounts.apis && model.summary ? model.summary : g.outcome;
      model={...model,summary:description,notice:g.notice};
    }
    const coverage=typeof extension!=='undefined'&&kind==='s'&&extension.coverageNotes?.[key];
    if(coverage&&!model.notice)model.notice=coverage;
    const record=typeof extension!=='undefined'&&extension.publicItems?.[key];
    if(record?.kind==='restricted'){
      model.reference=true;
      model.notice='Access reference · No public endpoint';
    }
    const reason=kind==='d'&&lookupCache?.exact===id?'Exact dataset ID':
      active && !scope.literal ? searchReason(key,active,model) : '';
    if(reason && reason!==model.summary && reason!==model.title)model.reason=reason;
    if(matches.lead?.has(kind+id))model.reason='Featured guide';
    return atlasSearch.card(cardMarkup(model,routeURL(active,kind,id),true),kind+id);
  };
  if(intake.row(kind,id))return asCard(intake.model(kind,id));
  if(kind==='s')return asCard(modelForApi(head[id],id,Boolean(facets.s.live[id])));
  const instant=atlasSearch.dataset(id);
  if(instant)return asCard(instant);
  return drec(id).then(r=>asCard(modelForDataset(r,id)));
}
// Expose one mixed list without materializing a row for every catalogue result.
function mergeEditionResults(apis,datasets){
  const pairs=Math.min(apis.length,datasets.length), leading=pairs*2;
  const tail=apis.length>datasets.length?apis:datasets;
  const length=apis.length+datasets.length;
  return {length,slice(from,to){
    const rows=[];
    for(let position=from;position<Math.min(length,to);position++){
      if(position<leading){
        const dataset=position%2===1, index=Math.floor(position/2);
        rows.push({kind:dataset?'d':'s',id:dataset?datasets[index]:apis[index]});
      }else{
        rows.push({kind:tail===apis?'s':'d',id:tail[position-pairs]});
      }
    }
    return rows;
  }};
}
function editionProgress(kind){
  const group=el(kind==='m'?'mixedResults':kind==='p'?'exploreResults':kind==='s'?'apiResults':'datasetResults');
  const progress=el('ci-progress-'+kind);
  const list=kind==='m'?matches.m:kind==='p'?matches.p:matches[kind]?.ids;
  if(!group||!progress||!list)return;
  const displayed=group.querySelectorAll('.edition-result').length;
  const noun=kind==='s'?'APIs':kind==='d'?'datasets':'results';
  progress.textContent='Showing '+count(displayed)+' of '+count(list.length)+' '+noun;
}
async function addPage(kind,limit,paint,append=false) {
  const group=el(kind==='m'?'mixedResults':kind==='p'?'exploreResults':kind==='s'?'apiResults':'datasetResults');
  if(!group) return;
  const more=el('more-'+kind);
  if(more?.getAttribute('aria-busy')==='true')return;
  more?.setAttribute('aria-busy','true');
  const from=append?shown[kind]:0;
  const list=kind==='m'?matches.m:kind==='p'?matches.p:matches[kind].ids;
  const slice=kind==='p'&&!scope.guides
    ?explorePage(matches,matches.featured,from,limit,Boolean(active))
    :Array.from(list.slice(from,from+limit));
  const entries=kind==='p'||kind==='m'?slice:slice.map(id=>({kind,id}));
  try {
    const batch=await Promise.allSettled(entries.map(async row=>renderCard(row.kind,row.id)));
    if(paint!==paintNumber || results.hidden) return;
    let success=0,first;
    const html=batch.map((result,index)=>{
      const row=entries[index],key=row.kind+row.id;
      if(result.status==='fulfilled'){
        success++;
        first ||= 'hit-'+key;
        return result.value;
      }
      return `<div class="partial">Could not load this ${row.kind==='s'?'API':'dataset'}.
        <button type="button" id="retry-${key}" data-act="retryRow:${key}">Retry</button></div>`;
    });
    group.insertAdjacentHTML('beforeend',html.join(''));
    for(const {kind,id} of entries){
      const item=lookupCache?.atlas?.rows.get(kind+id);
      if(item?.pending||item?.vote||item?.failed)atlasSearch.refresh(kind+id,item);
    }
    shown[kind]=from+entries.length;
    editionProgress(kind);
    if(append && entries.length) {
      const failed=entries.length-success;
      if(!more || document.activeElement===more || document.activeElement===document.body)
        el(first||'retry-'+entries[0].kind+entries[0].id)?.focus();
      say(count(success)+' more '+(success===1?'result':'results')+(failed?'. '+count(failed)+' failed to load. Retry each missing record.':''));
    }
    if(more) more.hidden=shown[kind]>=list.length;
  } finally { more?.removeAttribute('aria-busy'); }
}
async function retryRecord(key) {
  const button=el('retry-'+key);
  if(!button||button.getAttribute('aria-busy')==='true')return;
  button.setAttribute('aria-busy','true');
  try{
    const html=await renderCard(key[0],Number(key.slice(1)));
    if(!button.isConnected||results.hidden)return;
    const focus=document.activeElement===button;
    const group=button.closest('.listing-grid');
    const progressKind=({mixedResults:'m',exploreResults:'p',apiResults:'s',datasetResults:'d'})[group?.id];
    button.closest('.partial').outerHTML=html;
    if(progressKind)editionProgress(progressKind);
    if(focus)el('hit-'+key)?.focus();
    say('Record loaded.');
  }catch{
    if(button.isConnected&&!results.hidden)say('The record is still unavailable. Try again later.');
  }finally{button.removeAttribute('aria-busy')}
}
