async function paintResults(v,options) {
  const {pending,needsDatasets,late}=options;
  const paint=++paintNumber;
  const was=results.querySelector('[aria-current]')?.getBoundingClientRect();
  const {tab}=scope;
  const selected=scope.guides?guideSelection('guides'):null;
  function matching(kind,ids) {
    if(selected){
      const valid=new Set(selected.filter(t=>t.kind===kind).map(t=>t.id));
      ids=ids.filter(i=>valid.has(i));
    }
    if(lookupCache?.atlas?.rows&&decisionKeys.some(key=>scope[key])){
      ids=ids.filter(id=>{
        const row=lookupCache.atlas.rows.get(kind+id)?.row;
        if(!row)return false;
        const fields=decisionFields(row);
        return decisionKeys.every(key=>!scope[key]||scope[key]===fields[key]);
      });
    }
    return narrow(kind,ids,scope);
  }
  const keepAPIs=false;
  matches={s:keepAPIs?matches.s:matching('s',current.ids),
    d:matching('d',needsDatasets&&lookupCache.ids||[])};
  if(!active&&(tab==='all'||tab==='apis'||tab==='explore')){
    matches.s.ids=discoverOrder(matches.s.ids,facets.s,facets.values.country);
  }
  const a=matches.s.ids.length, d=matches.d.ids.length;
  const atlasOrder=tab==='all'?lookupCache.atlas?.order:null;
  const mixed=tab==='all'&&!pending&&(atlasOrder||a&&d);
  const preview=false;
  const unavailable=needsDatasets&&!pending?lookupCache.unavailable||[]:[];
  const failed=unavailable.length>0;
  const datasetSummary=datasetCount(d,pending,failed);
  const refs=typeof extension!=='undefined'&&extension.publicItems?
    Object.values(extension.publicItems).filter(v=>v.existing&&v.kind==='restricted'&&matches.s.ids.includes(byID.get(v.id))).length:0;
  const apiSummary=refs?[a>refs?amount(a-refs,'s'):'',count(refs)+' access reference'+(refs===1?'':'s')].filter(Boolean).join(' · '):amount(a,'s');
  const total=tab==='apis'||(!needsDatasets&&tab!=='datasets')?apiSummary:tab==='datasets'?datasetSummary:
    apiSummary+' · '+datasetSummary;
  let groups=[];
  const findPlace=late?(el('findPlace')?.value??options.place):options.place;
  let content='';
  if(tab==='explore') {
    matches.featured=active||selected?[]:guideSelection('explore');
    matches.lead=new Set(matches.featured.filter(({kind,id})=>explorePosition(matches[kind].ids,id)>=0).slice(0,4).map(({kind,id})=>kind+id));
    matches.p=selected?selected.filter(item=>matches[item.kind].ids.includes(item.id)):{length:a+d};
    if(!pending && (a||d)){
      content=groupMarkup('p',false);
      groups=['p'];
    }
  } else if(tab==='countries'){
    if(a||d)content=countryMarkup(matches,findPlace);
  } else if(mixed && (a||d)){
    // Filter by stable positions without re-sorting by kind or publisher.
    if(atlasOrder){
      const visible={s:new Set(matches.s.ids),d:new Set(matches.d.ids)};
      matches.m=atlasOrder.filter(row=>visible[row.kind].has(row.id));
    }else{
      matches.m=mergeEditionResults(matches.s.ids,matches.d.ids);
    }
    groups=['m'];
    content='<section aria-label="Ranked sources"><div class="listing-grid" id="mixedResults"></div>'+
      '<p class="ci-result-progress" id="ci-progress-m"></p><button type="button" class="more" id="more-m" data-act="more:m" hidden>More results '+svg('down')+'</button></section>';
  } else {
    if(a && tab!=='datasets' && !keepAPIs)groups.push('s');
    if(d && tab!=='apis')groups.push('d');
    content=groups.map(k=>groupMarkup(k,preview)).join('');
  }
  const resources=!lookupCache.atlas&&!intake.collection(active)&&typeof publicGuides==='function'?publicGuides(active,scope):'';
  if(!content&&!resources&&!keepAPIs&&!pending&&!failed)content=emptyResults(a,d);
  if(active&&!pending&&(tab==='apis'?a:tab==='datasets'?d:a+d)<3)content+=recoveryMarkup();
  const correction=current.correction||scope.inferredType?'<p class="break">'+
    (current.correction?'Including <strong>'+esc(current.correction.replace(/\bindia\b/g,'India'))+'</strong> · ':'')+
    action('strict','Search as typed')+'</p>':'';
  const sourceNote=publisherReference(active)+(scope.country && tab!=='countries' && tab!=='apis' && d?
    '<p class="scope-note">Country uses the dataset’s source catalog. Individual records can cover other places.</p>':'');
  const interrupted=lookupCache.interrupted?'<div class="partial" role="status">Ranked search is unavailable. Local matches may miss your constraints. '+
    action('retrySearch','Retry search')+'</div>':'';
  const failure=interrupted+(failed?'<div class="partial" role="alert">'+esc(unavailable.join(' and '))+
    (unavailable.length===1?' was':' were')+' unavailable. '+action('retryDatasets','Retry datasets')+'</div>':'');
  const external='<button type="button" data-home-panel="report" aria-haspopup="dialog">Report a broken link or suggest a source</button>';
  const footer='<div class="foot">'+(external||'')+'</div>';
  const keep=document.activeElement;
  const focused=results.contains(keep)?keep.id:'';
  const y=scrollY;
  const expanded=el('extraFilters')?.getAttribute('aria-expanded')==='true'&&
    (late||options.focus==='filterTests'||options.focus==='extraFilters'||options.focus?.startsWith('f-'));
  const filters=filterMarkup(matches,expanded);
  const heading=intake.collection(active)?(normalize(active)==='recovered sources'?'Recovered sources':'New sources'):active?(scope.guides?'Guides':'Results')+' for “<bdi>'+esc(active)+'</bdi>”':
    tab==='all'?'Browse the index':scope.guides?'Reviewed guides':modes[tab];
  const art='';
  const tested=!scope.try&&tab!=='datasets'&&a&&a===matches.s.live&&!d&&!pending;
  const summary=scope.guides&&!pending&&!failed?count(a+d)+' reviewed '+(a+d===1?'guide':'guides'):
    (tab==='countries'?'Catalog · ':lookupCache.atlas?'Top matches · ':'')+total+(tested?' · Can test here':'');
  const comparison=/^(?:currency )?exchange rates? by country$/.test(current.query||'')&&!scope.literal?
    '<p class="scope-note">'+action('retry:exchange rates','Search “exchange rates”')+' · '+
    action('exchange-places','Choose a country')+'</p>':'';
  const weather=needsDatasets&&!pending&&!failed&&!d&&weatherForecast(current)?
    '<p class="scope-note">No datasets match this forecast search. '+
    action('retry:'+(current.rules.length?'weather no key':'weather'),'Search “weather”')+'</p>':'';
  const status=lookupCache.atlas?sourceNote+atlasSearch.notice(lookupCache.atlas):
    sourceNote+failure+comparison+weather+resources;
  if(late){
    el('counts').textContent=summary;
    el('resultFilters').innerHTML=filters;
    const note=el('sourceNotice');
    const expandedSources=Array.from(note.querySelectorAll('details[open]'),d=>d.dataset.source||'');
    note.innerHTML=status;
    if(expandedSources.length)for(const d of note.querySelectorAll('details')){
      d.open=expandedSources.includes(d.dataset.source||'');
    }
    if(keepAPIs)el('resultGroups').insertAdjacentHTML('beforeend',content);
    else el('resultGroups').innerHTML=content;
  }else{
    results.innerHTML='<h1 class="sr">'+heading+'</h1><div id="resultFilters">'+filters+'</div>'+
      '<header class="rc-heading"><div id="count"><span id="counts">'+summary+'</span>'+
      '<details class="edition-search-tools"><summary id="searchOptions" aria-label="Search options">Search options</summary><div>'+
      '<button id="resultOrder" class="mild" type="button" aria-controls="orderNote" aria-expanded="false" aria-label="How results are ordered">Order</button>'+
      (active && tab!=='countries' && !scope.guides ? '<button id="search-rank" type="button" class="mild" data-act="search-rank">'+
      (scope.top?'Search full catalogue':'Top matches')+'</button>' : '')+
      action('about','Sources','mild')+'</div></details></div>'+art+'</header>'+
      '<p class="scope-note" id="orderNote" hidden>'+orderingExplanation()+'</p>'+correction+
      '<div id="sourceNotice">'+status+'</div><div id="resultGroups">'+content+'</div>'+footer;
    if(options.focus?.startsWith('tab-'))moveIndicator(was);
  }
  if(expanded)showFilterPanel(true);
  if(el('findPlace'))filterPlaces(findPlace||'');
  results.setAttribute('aria-busy',String(pending));
  if(late && keep!==document.body&&!keep.isConnected && focused){
    (el(focused)||el('extraFilters')||el('tab-'+tab)).focus({preventScroll:true});
    if(focused==='findPlace')el('findPlace')?.setSelectionRange(keep.selectionStart,keep.selectionEnd);
  }
  await Promise.all(groups.map(k=>addPage(k,Math.max(8,shown[k]||0),paint)));
  if(v!==routeVersion || paint!==paintNumber) return;
  if(!pending && !performance.getEntriesByName('ci-results-rendered').length){
    performance.mark('ci-results-rendered');
  }
  if(!pending && document.activeElement!==q)say((scope.guides?'Reviewed guides':modes[tab])+'. '+total+(failed?'. Some dataset sources were unavailable.':''));
  if(!pending && !preview && active){
    const totalShown=tab==='apis'?a:tab==='datasets'?d:a+d;
    const state=failed||lookupCache.interrupted?'incomplete':!totalShown?'empty':
      lookupCache.atlas?.answer?.status==='partial'?'partial':lookupCache.atlas?'listed':'local';
    document.dispatchEvent(new CustomEvent('ci:results',{detail:{
      state,kind:tab,count:totalShown,filtered:hasFilters(),fallback:!!lookupCache.interrupted
    }}));
  }
  // Later dataset responses never take focus away from a visitor.
  if(document.activeElement===q || document.activeElement!==document.body && document.activeElement!==results && document.activeElement!==keep)return;
  if(late&&(!options.restore||document.activeElement!==results))return;
  const early=results.dataset.earlyFocus;
  delete results.dataset.earlyFocus;
  const target=early || (options.restore?history.state?.focused:(options.focus||focused));
  const node=el(target);
  const fallback=tab==='countries'?el('findPlace')||el('tab-countries'):el('extraFilters')||el('tab-'+tab);
  const destination=node&&!node.closest('[hidden]')?node:target?fallback:results;
  (destination||results).focus({preventScroll:true});
  window.scrollTo(0,options.restore?(history.state?.y||0):y);
}
