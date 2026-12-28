// Each view is a URL. Only the page depth and scroll position belong to a history entry.
let matches, lookupCache, shown, paintNumber=0;
function readScope(params) {
  const state=freshScope();
  if(Object.hasOwn(modes,params.get('tab'))) state.tab=params.get('tab');
  for(const key of facetKeys) {
    const value=params.get(key);
    if(facets.values[key].includes(value)) state[key]=value;
  }
  // Saved source-ranking URLs now open all eligible results, keeping user filters.
  if(params.get('tab')==='popular')state.tab='explore';
  state.guides=state.tab==='explore' && (params.get('guides')==='1'||params.get('metric')==='guides');
  state.literal=params.has('literal');
  state.try=cardLive && state.tab!=='datasets' && params.has('try');
  return state;
}
function routeURL(term,kind='',id='',state=scope) {
  const params=new URLSearchParams();
  if(term) params.set('q',term);
  if(state.tab!=='all'||!term) params.set('tab',state.tab);
  for(const key of facetKeys) if(state[key] && !(key==='type'&&state.inferredType)) params.set(key,state[key]);
  if(state.tab==='explore'&&state.guides)params.set('guides','1');
  if(state.try&&state.tab!=='datasets') params.set('try','1');
  if(state.literal) params.set('literal','1');
  if(kind) { params.set('view',kind); params.set('id',id); }
  return '#'+params;
}
function tabURL(tab,guides=false) {
  return routeURL(active,'','',{...scope,tab,guides:tab==='explore'&&guides});
}
function remember() {
  if(!results.hidden && history.state?.search)
    history.replaceState({...history.state,y:scrollY,focused:document.activeElement?.id||'',place:el('findPlace')?.value||'',shown},'');
}
function resolveSearchScope(raw,state=scope,explicitType=false) {
  const type=state.inferredType?'':state.type;
  const intent=state.literal?null:formatIntent(raw);
  if(intent && !explicitType)
    return {...state,type:intent.type,inferredType:true};
  return {...state,type,inferredType:false};
}
function search(raw,strict=false,options={}) {
  if(!ready)return readyPromise.then(()=>{
    if(ready)return search(raw,strict,options);
    results.focus({preventScroll:true});
  });
  const term=raw.trim().slice(0,200);
  const topic=strict?term:formatIntent(term)?.term??term;
  if(!term && !options.browse) return reset(true);
  cancelTrial();
  closeList();
  const v=++routeVersion;
  if(!options.restore) remember();
  const patchType=Object.hasOwn(options.patch||{},'type');
  const explicitType=patchType || !!scope.type && !scope.inferredType &&
    (options.restore || options.browse && !options.directMatch);
  const state={...scope,...options.patch,literal:strict};
  if(patchType)state.inferredType=false;
  scope=resolveSearchScope(term,state,explicitType);
  options.place=options.restore ? history.state?.place || '' :
    active===term ? el('findPlace')?.value || '' : '';
  if(scope.tab!=='explore')scope.guides=false;
  if(scope.tab==='datasets')scope.try=false;
  if(!options.restore) history.pushState({search:true},'',routeURL(term));
  else {
    const params=new URLSearchParams(location.hash.slice(1));
    if(!history.state?.search||params.get('tab')==='popular'||scope.tab==='datasets'&&params.has('try'))
      history.replaceState({...history.state,search:true},'',routeURL(term));
  }
  active=term;
  shown=options.restore && history.state?.shown ? {...history.state.shown} : {};
  q.removeAttribute('aria-describedby');
  q.value=term;
  q.blur();
  clear.hidden=!term;
  document.body.classList.remove('start');
  placeholder();
  detail.hidden=true;
  // Back restores the full search through navigate(). Don't load both dataset
  // indexes or render cards for a results page that is immediately hidden.
  if(options.directMatch){
    results.hidden=true;
    return openPage(options.directMatch.kind||'s',options.directMatch.i);
  }
  results.hidden=false;
  document.title=(term||(scope.guides?'Reviewed guides':modes[scope.tab]))+' · '+productTitle;
  if(!options.restore) window.scrollTo(0,0);

  // A tab or filter change reuses catalog lookups, including workers in flight.
  const key=JSON.stringify([topic,strict]);
  if(lookupCache?.key!==key) {
    current=topic?lookup(topic,false,strict):{ids:facets.s.ids,tokens:[],rules:[]};
    lookupCache={key,ids:topic?(normalize(topic)?null:[]):facets.d.ids};
    if(typeof publicQuery==='function'&&publicQuery(topic))lookupCache.ids=publicData(topic);
  }
  const cache=lookupCache;
  const needsDatasets=scope.tab!=='apis' && !scope.try;
  if(needsDatasets && !cache.ids && !cache.loading){
    const pair=current;
    cache.loading=datasetLookup(pair)
      .then(({ids,unavailable,exact})=>{
        const extra=typeof publicData==='function'&&extension.publicItems?
          publicData(pair.base||topic,true).filter(id=>datasetAccessMatches(id,pair.flags)):[];
        cache.ids=extra.length?Uint32Array.from(new Set([...extra,...ids])):ids;
        cache.unavailable=unavailable;
        cache.exact=exact;
      })
      .catch(()=>{cache.unavailable=['Dataset search'];cache.ids=[]});
  }
  // The API view has no dependency on the dataset worker. In All,
  // merge late rows without disturbing the mounted API links.
  const pending=needsDatasets && cache.ids===null;
  paintResults(v,{...options,pending,needsDatasets});
  if(pending)cache.loading.then(()=>{
    if(v===routeVersion)paintResults(v,{...options,pending:false,needsDatasets,late:true});
  });
}
function refine(patch,focus) {
  const term=!scope.literal&&Object.hasOwn(patch,'type')?formatIntent(active)?.term??active:active;
  search(term,scope.literal,{browse:true,patch,focus});
}
function switchTab(tab) {
  refine({tab,guides:false},'tab-'+tab);
}
function clearFilters() {
  refine({...freshScope(),tab:scope.tab,guides:scope.guides},'tab-'+scope.tab);
}
function hasFilters() { return scope.try || facetKeys.some(k=>scope[k]); }

const tabIcons={
  all:'M20 20l-4.5-4.5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0',
  apis:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  datasets:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
  countries:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18',
  explore:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20 M16.5 7.5l-2.9 6.1-6.1 2.9 2.9-6.1z',
};
function navigationMarkup() {
  return '<nav class="views" aria-label="Result views">'+Object.entries(modes).map(([id,label])=>
    `<button type="button" id="tab-${id}" data-act="tab:${id}" ${scope.tab===id?'aria-current="page"':''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${tabIcons[id]}"/></svg>${label}</button>`
  ).join('')+'</nav>';
}
function moveIndicator(old) {
  const next=results.querySelector('[aria-current]');
  if(!old || !next || matchMedia('(prefers-reduced-motion:reduce)').matches) return;
  const rect=next.getBoundingClientRect();
  if(old.left===rect.left || !old.width || !rect.width) return;
  next.querySelector('i')?.remove();
  const line=document.createElement('i');
  line.className='view-line';
  next.append(line);
  line.animate?.([{transform:`translateX(${old.left-rect.left}px) scaleX(${old.width/rect.width})`},{transform:'none'}],
    {duration:220,easing:'cubic-bezier(0.2, 0, 0, 1)'});
}
// A lens changes presentation only. Filters and ranking remain part of the URL.
const lensPreference='common-indices.result-lens';
let ledgerLens='everyone';
try { if(localStorage.getItem(lensPreference)==='dev')ledgerLens='dev'; } catch {}
function lensMarkup(){
  results.dataset.lens=ledgerLens;
  return '<div class="rc-lens" role="group" aria-label="Display"><span>Display</span>'+
    ['everyone','dev'].map(id=>'<button type="button" aria-describedby="displayHint" data-lens-option="'+id+'" id="lens-'+id+'" aria-pressed="'+(ledgerLens===id)+'">'+
      (id==='dev'?'Dev':'Everyone')+'</button>').join('')+
    '<span id="displayHint">Everyone shows plain labels and copies endpoint links. Dev shows technical labels and copies curl commands when available.</span></div>';
}
function applyLens(lens){
  if(lens===ledgerLens)return;
  results.dataset.lens=ledgerLens=lens;
  try { localStorage.setItem(lensPreference,lens); } catch {}
  for(const choice of results.querySelectorAll('[data-lens-option]'))
    choice.setAttribute('aria-pressed',String(choice.dataset.lensOption===lens));
  for(const box of results.querySelectorAll('.rc-fallback'))box.remove();
  for(const button of results.querySelectorAll('.rc-transfer')){
    clearTimeout(button.feedbackTimer);
    button.copyRevision=(button.copyRevision||0)+1;
    button.removeAttribute('data-copied');
  }
  say(lens==='dev'?'Developer view. Technical labels and curl commands when available.':'Everyone view. Plain labels and endpoint links when available.');
}
async function copyLedgerRequest(button){
  const row=button.closest('[data-listing]');
  const url=ledgerEndpoint(row.dataset.listing);
  if(!url)return;
  const lens=ledgerLens, dev=lens==='dev';
  const payload=dev?"curl --globoff -- '"+url+"'":url;
  row.querySelector('.rc-fallback')?.remove();
  clearTimeout(button.feedbackTimer);
  button.removeAttribute('data-copied');
  const revision=button.copyRevision=(button.copyRevision||0)+1;
  try {
    await navigator.clipboard.writeText(payload);
    if(button.copyRevision!==revision || !button.isConnected || lens!==ledgerLens || results.hidden)return;
    button.setAttribute('data-copied','');
    clearTimeout(button.feedbackTimer);
    button.feedbackTimer=setTimeout(()=>button.removeAttribute('data-copied'),1500);
    say(dev?'Copied curl command.':'Copied endpoint.');
  } catch {
    if(button.copyRevision!==revision || !button.isConnected || lens!==ledgerLens || results.hidden)return;
    const box=document.createElement('input');
    box.className='rc-manual';
    box.setAttribute('aria-label',dev?'Copy curl command':'Copy endpoint');
    box.readOnly=true;
    box.value=payload;
    const label=document.createElement('label');
    label.className='rc-fallback';
    label.textContent='Use your device’s Copy command on the selected text.';
    label.append(box);
    row.append(label);
    box.focus();
    box.select();
    say('Text selected. Use your device’s Copy command.');
  }
}
function filterMarkup(groups,expanded=false) {
  const {s,d}=groups;
  const totals=(k,i)=>(scope.tab==='datasets'?0:s.totals[k][i])+(scope.tab==='apis'?0:d.totals[k][i]);
  const selected=[], fields=[];
  const hasMatches=scope.tab!=='datasets'&&s.ids.length || scope.tab!=='apis'&&d.ids.length;
  const cross='<svg aria-hidden="true" viewBox="0 0 16 16"><path d="M3 3l10 10M13 3L3 13"/></svg>';
  function remove(key,label,value) {
    const name=value?label+' · '+value:label;
    return `<button type="button" class="removeFilter" data-act="${key==='try'?'try':'removeFacet:'+key}" aria-label="Remove ${esc(name)}">${cross}</button>`;
  }
  for(const k of ['access','type','country','topic']) {
    const value=scope[k],label=facetLabels[k];
    if(!value&&(!hasMatches||k==='country'&&scope.tab==='countries'||k==='access'&&current.rules.length))continue;
    const choices=facets.values[k].map((name,i)=>({name,n:totals(k,i)}))
      .filter(x=>x.n||x.name===value).sort((a,b)=>a.name.localeCompare(b.name,'en'));
    if(!choices.length)continue;
    const items=choices.map(x=>`<option value="${esc(x.name)}" ${value===x.name?'selected':''}>${esc(x.name)} (${count(x.n)})</option>`).join('');
    const text=esc(value?label+' · '+value:label),clear=value?remove(k,label,value):'';
    if(value)selected.push(`<span class="filterPair"><span class="picked"><span class="fieldName">${label} · </span>${esc(value)}</span>${clear}</span>`);
    fields.push(`<span class="filterPair"><label class="facet${value?' picked':''}">
      <span aria-hidden="true">${text}</span>${svg('down')}
      <select id="f-${k}" data-facet="${k}" aria-label="${label}">
        <option value="">${k==='country'?'All countries and regions':'Any '+label.toLowerCase()}</option>${items}
      </select></label>${clear}</span>`);
  }
  if(scope.try || cardLive && scope.tab!=='datasets' && s.live && (s.live<s.ids.length || d.ids.length)){
    const label='Can test here';
    if(scope.try) selected.push('<span class="filterPair"><span class="picked">'+label+'</span>'+remove('try',label,'')+'</span>');
    fields.push(`<button type="button" id="filterTests" data-act="try" aria-pressed="${scope.try}">${label} · ${count(s.live)}</button>`);
  }
  const n=selected.length;
  const clear=n?action('clearFilters','Clear filters','reset-filters'):'';
  const opener=fields.length?`<button class="facet" type="button" id="extraFilters" aria-controls="facetPanel" aria-expanded="${expanded}">Filters${n?' ('+n+')':''} ${svg('down')}</button>`:'';
  const toggle=scope.tab==='explore'?'<button class="guide-toggle" type="button" data-act="toggleGuides">'+
    (scope.guides?'Search all':'<span class="long-label">Reviewed </span>Guides')+'</button>':'';
  return '<div class="rc-tools">'+opener+(scope.tab==='countries'?'':lensMarkup())+toggle+'</div>'+
    (n?'<div class="refine" id="activeFilters" role="group" aria-label="Applied filters" '+(expanded?'hidden':'')+'>'+selected.join('')+clear+'</div>':'')+
    (fields.length?'<div class="refine" id="facetPanel" role="group" aria-label="Filters" '+(expanded?'':'hidden')+'>'+fields.join('')+clear+'</div>':'')+
    (current.rules.length?'<div class="query-rule">No API key required · '+action('relax','Remove no-key condition')+'</div>':'');
}
function showFilterPanel(show) {
  const opener=el('extraFilters');
  if(!opener)return;
  opener.setAttribute('aria-expanded',String(show));
  el('facetPanel').hidden=!show;
  if(el('activeFilters'))el('activeFilters').hidden=show;
  if(!show)opener.focus();
}
function amount(n,kind) {
  return count(n)+' '+(kind==='s'?'API':'dataset')+(n===1?'':'s');
}
function countryMarkup(groups,place) {
  const rows=facets.values.country.map((name,i)=>({
    name,i,a:groups.s.totals.country[i],d:groups.d.totals.country[i]
  })).filter(r=>r.a+r.d && (!scope.country||scope.country===r.name));
  rows.sort((x,y)=>(y.a+y.d)-(x.a+x.d)||x.name.localeCompare(y.name));
  const entries=rows.map(({name,i,a,d})=>{
    const aliases=cardIndex.geo.aliases[name]||[];
    return `<button type="button" id="place-${i}" data-act="place:${i}" aria-label="${esc(name)}, ${amount(a,'s')}, ${amount(d,'d')}" data-places="${esc(normalize([name,...aliases].join(' ')))}">
      <span>${esc(name)}</span><span>${count(a)}</span><span>${count(d)}</span>${resultIcon('arrow')}</button>`;
  }).join('');
  return `<section class="geography">
    <p>Places use API coverage and dataset source catalogs. A listing can cover multiple places.</p>
    ${rows.length>6||place?`<div class="place-tools"><label for="findPlace">Filter these places</label>
      <input type="text" id="findPlace" value="${esc(place||'')}" autocomplete="off" aria-describedby="placeCount">
      <button id="placeClear" data-act="clearPlaces" type="button" ${place?'':'hidden'}>Clear</button>
      <span id="placeCount" role="status"></span></div>`:''}
    <div class="geo-head"><span>Place</span><span>APIs</span><span>Datasets</span></div>
    ${entries}<p id="placeEmpty" hidden>No matching place in these results.</p></section>`;
}
function groupMarkup(kind,preview) {
  const api=kind==='s', explore=kind==='p';
  const total=explore?matches.p.length:matches[kind].ids.length;
  if(!total) return '';
  const name=api?(typeof publicQuery==='function'&&publicQuery(active)&&matches.s.ids.some(i=>extension.publicItems[head[i][0]]?.kind==='restricted')?'APIs and access references':'APIs'):'Datasets', mode=api?'apis':'datasets';
  const link=!api&&lookupCache?.unavailable?.length?'View dataset results →':'View all '+count(total)+' →';
  const title=preview?`<div class="group-title"><h2>${name}</h2>${total>3?action('tab:'+mode,link):''}</div>`:'';
  const id=explore?'exploreResults':api?'apiResults':'datasetResults';
  return `<section>${title}<div class="listing-grid" id="${id}"></div>${preview?'':`<button type="button" class="more" id="more-${kind}" data-act="more:${kind}" hidden>More ${explore?(scope.guides?'guides':'results'):api?'APIs':'datasets'} ${svg('down')}</button>`}</section>`;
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
    const g=pilotGuides[key];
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
    return cardMarkup(model,routeURL(active,kind,id),true);
  };
  if(kind==='s')return asCard(modelForApi(head[id],id,Boolean(facets.s.live[id])));
  return drec(id).then(r=>asCard(modelForDataset(r,id)));
}
async function addPage(kind,limit,paint,append=false) {
  const group=el(kind==='p'?'exploreResults':kind==='s'?'apiResults':'datasetResults');
  if(!group) return;
  const more=el('more-'+kind);
  if(more?.getAttribute('aria-busy')==='true')return;
  more?.setAttribute('aria-busy','true');
  const from=append?shown[kind]:0;
  const list=kind==='p'?matches.p:matches[kind].ids;
  const slice=kind==='p'&&!scope.guides
    ?explorePage(matches,matches.featured,from,limit,Boolean(active))
    :Array.from(list.slice(from,from+limit));
  const entries=kind==='p'?slice:slice.map(id=>({kind,id}));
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
    shown[kind]=from+entries.length;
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
    button.closest('.partial').outerHTML=html;
    if(focus)el('hit-'+key)?.focus();
    say('Record loaded.');
  }catch{
    if(button.isConnected&&!results.hidden)say('The record is still unavailable. Try again later.');
  }finally{button.removeAttribute('aria-busy')}
}
// Interleave countries only when browsing. Never change relevance,
// card positions or counts. India has one highlighted slot per five available cards.
function discoverOrder(ids,table,names){
  const groups=new Map(),india=names.indexOf('India');
  for(const id of ids){
    const country=table.country[id];
    if(!groups.has(country))groups.set(country,{run:[],other:[],at:0});
    const g=groups.get(country);
    (table.live[id]?g.run:g.other).push(id);
  }
  const queue=[];
  for(const [code,g] of groups){
    g.rows=g.run.concat(g.other);
    if(code!==india)queue.push(g);
  }
  const local=groups.get(india),out=new Uint32Array(ids.length);
  let pos=0;
  for(let i=0;i<ids.length;i++){
    let g;
    if(local&&local.at<local.rows.length&&(!queue.length||pos===queue.length||i%5===0))g=local;
    else{
      g=queue[pos++];
      if(g.at+1<g.rows.length)queue.push(g);
    }
    out[i]=g.rows[g.at++];
  }
  return out;
}
function orderingExplanation() {
  if(scope.tab==='countries')return 'Places with the most matching records appear first. Ties are alphabetical. A listing may cover several places.';
  if(scope.guides)return 'Only reviewed guides are shown. Matching guides keep their editorial order, with unmaintained projects last.';
  const parts=[];
  if(scope.tab==='explore'){
    if(!active)parts.push('Up to four weekly featured guides come first.');
    parts.push('Explore alternates two APIs with one dataset while both are available.');
  }else if(scope.tab==='all')parts.push('APIs and datasets are ranked separately.');
  if(active){
    if(scope.literal)parts.push('This search uses your terms as typed.');
    if(scope.tab!=='datasets')parts.push('Exact API IDs and names lead, then matching tasks, titles and descriptions. Testability can break ties.');
    if(scope.tab!=='apis')parts.push('Datasets favor matching IDs, titles and reviewed tasks. Ties use a stable order based on the record ID.');
  }else{
    if(scope.tab!=='datasets')parts.push('APIs rotate across places. India gets one slot in five while available. APIs you can test here lead within each place.');
    if(scope.tab!=='apis')parts.push('Datasets follow catalog order.');
  }
  return parts.join(' ');
}
function emptyResults(a,d) {
  const dataset=scope.tab==='datasets',api=scope.tab==='apis';
  const incompatible=(dataset||api)&&!supportsFilters(dataset?'d':'s',scope);
  if(!hasFilters()&&!scope.guides&&!dataset&&!api)return noMatches();
  const message=incompatible?'This view cannot match the selected filters. Remove a filter above or switch views.':
    scope.type?'No matching listings report '+esc(scope.type)+' for this search.':
    scope.guides?'Try the full catalog or edit the search.':
    hasFilters()?'Remove a filter above or edit the search.':'Try a provider name or fewer words.';
  const alternative=scope.guides?'':incompatible?action(dataset?'tab:apis':'tab:datasets',dataset?'Show APIs':'Show datasets'):
    scope.type?action('removeFacet:type','Remove format filter'):
    dataset&&a?action('tab:apis','See matching APIs'):api&&!scope.try&&!current.rules.length?action('tab:all','Search all'):'';
  const request=out('https://github.com/priyamsameer95-sys/WORK/issues/new?title='+encodeURIComponent('Request a dataset'+(active?' · '+active:'')), 'Request a dataset on GitHub');
  return '<div class="empty"><h2>No matching '+(scope.guides?'guides':dataset?'datasets':api?'APIs':'results')+'</h2><p>'+
    message+'</p><div class="sub">'+action('edit','Edit search')+alternative+request+'</div></div>';
}
function datasetCount(n,pending,failed) {
  if(pending)return 'Checking datasets…';
  if(failed)return n?'At least '+amount(n,'d'):'Dataset search incomplete';
  return amount(n,'d');
}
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
    return narrow(kind,ids,scope);
  }
  const keepAPIs=late&&tab==='all'&&el('apiResults');
  matches={s:keepAPIs?matches.s:matching('s',current.ids),
    d:matching('d',needsDatasets&&lookupCache.ids||[])};
  if(!active&&(tab==='all'||tab==='apis'||tab==='explore')){
    matches.s.ids=discoverOrder(matches.s.ids,facets.s,facets.values.country);
  }
  const a=matches.s.ids.length, d=matches.d.ids.length;
  const preview=tab==='all' && a>0 && needsDatasets;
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
  } else {
    if(a && tab!=='datasets' && !keepAPIs)groups.push('s');
    if(d && tab!=='apis')groups.push('d');
    content=groups.map(k=>groupMarkup(k,preview)).join('');
  }
  const resources=typeof publicGuides==='function'?publicGuides(active,scope):'';
  if(!content&&!resources&&!keepAPIs&&!pending&&!failed)content=emptyResults(a,d);
  const correction=current.correction||scope.inferredType?'<p class="break">'+
    (current.correction?'Including <strong>'+esc(current.correction.replace(/\bindia\b/g,'India'))+'</strong> · ':'')+
    action('strict','Search as typed')+'</p>':'';
  const sourceNote=scope.country && tab!=='countries' && tab!=='apis' && d?
    '<p class="scope-note">Country uses the dataset’s source catalog. Individual records can cover other places.</p>':'';
  const failure=failed?'<div class="partial" role="alert">'+esc(unavailable.join(' and '))+
    (unavailable.length===1?' was':' were')+' unavailable. '+action('retryDatasets','Retry datasets')+'</div>':'';
  const external=active && (tab==='datasets'?
    out('https://datasetsearch.research.google.com/search?query='+encodeURIComponent(active),'Find more datasets on Google'):
    out('https://github.com/search?type=repositories&q='+encodeURIComponent(active+' API'),'Search GitHub repositories'));
  const footer='<div class="foot"><span>Access and terms can change.</span>'+(external||'')+'</div>';
  const keep=document.activeElement;
  const focused=results.contains(keep)?keep.id:'';
  const y=scrollY;
  const expanded=el('extraFilters')?.getAttribute('aria-expanded')==='true'&&
    (late||options.focus==='filterTests'||options.focus==='extraFilters'||options.focus?.startsWith('f-'));
  const filters=filterMarkup(matches,expanded);
  const heading=active?(scope.guides?'Guides':'Results')+' for “<bdi>'+esc(active)+'</bdi>”':
    tab==='all'?'Browse the index':scope.guides?'Reviewed guides':modes[tab];
  const art=active && typeof topicVignette==='function'?topicVignette(active):'';
  const tested=!scope.try&&tab!=='datasets'&&a&&a===matches.s.live&&!d&&!pending;
  const summary=scope.guides&&!pending&&!failed?count(a+d)+' reviewed '+(a+d===1?'guide':'guides'):
    (tab==='countries'?'Catalog · ':'')+total+(tested?' · Can test here':'');
  const comparison=/^(?:currency )?exchange rates? by country$/.test(current.query||'')&&!scope.literal?
    '<p class="scope-note">'+action('retry:exchange rates','Search “exchange rates”')+' · '+
    action('exchange-places','Choose a country')+'</p>':'';
  const weather=needsDatasets&&!pending&&!failed&&!d&&weatherForecast(current)?
    '<p class="scope-note">No datasets match this forecast search. '+
    action('retry:'+(current.rules.length?'weather no key':'weather'),'Search “weather”')+'</p>':'';
  const status=sourceNote+failure+comparison+weather+resources;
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
    results.innerHTML='<header class="rc-heading"><div><h1>'+heading+'</h1>'+
      '<div id="count"><span id="counts">'+summary+'</span>'+
      '<button id="resultOrder" class="mild" type="button" aria-controls="orderNote" aria-expanded="false" aria-label="How results are ordered">Order</button>'+
      action('about','Sources','mild')+'</div><p class="scope-note" id="orderNote" hidden>'+orderingExplanation()+'</p>'+
      navigationMarkup()+'</div>'+art+'</header><div id="resultFilters">'+filters+'</div>'+correction+
      '<div id="sourceNotice">'+status+'</div><div id="resultGroups">'+content+'</div>'+footer;
    if(options.focus?.startsWith('tab-'))moveIndicator(was);
  }
  if(el('findPlace'))filterPlaces(findPlace||'');
  results.setAttribute('aria-busy',String(pending));
  if(late && keep!==document.body&&!keep.isConnected && focused){
    (el(focused)||el('extraFilters')||el('tab-'+tab)).focus({preventScroll:true});
    if(focused==='findPlace')el('findPlace')?.setSelectionRange(keep.selectionStart,keep.selectionEnd);
  }
  await Promise.all(groups.map(k=>addPage(k,preview?3:Math.max(8,shown[k]||0),paint)));
  if(v!==routeVersion || paint!==paintNumber) return;
  if(!pending && document.activeElement!==q)say((scope.guides?'Reviewed guides':modes[tab])+'. '+total+(failed?'. Some dataset sources were unavailable.':''));
  // Later dataset responses never take focus away from a visitor.
  if(document.activeElement===q || document.activeElement!==document.body && document.activeElement!==results && document.activeElement!==keep)return;
  if(late&&(!options.restore||document.activeElement!==results))return;
  const target=options.restore?history.state?.focused:(options.focus||focused);
  const node=el(target);
  const fallback=tab==='countries'?el('findPlace')||el('tab-countries'):el('extraFilters')||el('tab-'+tab);
  const destination=node&&!node.closest('[hidden]')?node:target?fallback:results;
  (destination||results).focus({preventScroll:true});
  window.scrollTo(0,options.restore?(history.state?.y||0):y);
}
function filterPlaces(term) {
  let found=0;
  const text=normalize(term);
  const rows=results.querySelectorAll('[data-places]');
  for(const node of rows) {
    node.hidden=!node.dataset.places.includes(text);
    if(!node.hidden) found++;
  }
  el('placeEmpty').hidden=found>0;
  el('placeClear').hidden=!term;
  el('placeCount').textContent=count(found)+' of '+count(rows.length)+' places';
}
// Results receive focus after a search. Keep native Enter, Tab and form navigation.
results.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&event.target.closest?.('#facetPanel,#extraFilters')&&el('extraFilters')?.getAttribute('aria-expanded')==='true'){
    event.preventDefault();
    return showFilterPanel(false);
  }
  if(event.key!=='ArrowDown' && event.key!=='ArrowUp')return;
  if(results.hidden || event.defaultPrevented || event.isComposing || ime ||
     event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)return;
  // Resolve rows at keypress time so filtering, pagination and late matches are reflected.
  const rows=Array.from(results.querySelectorAll('.listing-grid .rc-next, .geography button[data-places]'))
    .filter(row=>!row.disabled && !row.closest('[hidden], [inert], [aria-disabled="true"]'));
  const index=rows.indexOf(event.target);
  if(index<0 && event.target!==results)return;
  const next=rows[index+(event.key==='ArrowDown'?1:-1)];
  if(!next)return;
  event.preventDefault();
  next.focus();
});
results.addEventListener('click',event=>{
  const lens=event.target.closest('[data-lens-option]');
  if(lens)return applyLens(lens.dataset.lensOption);
  const copy=event.target.closest('.rc-transfer');
  if(copy)return copyLedgerRequest(copy);
  const opener=event.target.closest('#extraFilters');
  if(opener)return showFilterPanel(opener.getAttribute('aria-expanded')!=='true');
  const order=event.target.closest('#resultOrder');
  if(order){
    const next=order.getAttribute('aria-expanded')!=='true';
    order.setAttribute('aria-expanded',String(next));
    el('orderNote').hidden=!next;
  }
});
results.addEventListener('input',event=>{
  if(event.target.id==='findPlace') filterPlaces(event.target.value);
});
results.addEventListener('change',event=>{
  const control=event.target;
  if(control.dataset.facet) refine({[control.dataset.facet]:control.value},control.id);
});
function browseCatalog(tab) {
  search('',false,{browse:true,patch:{...freshScope(),tab}});
}
document.querySelector('#homeIntro').addEventListener('click',event=>{
  const link=event.target.closest('[data-catalog]');
  if(link) browseCatalog(link.dataset.catalog);
});
function browseAction(cmd,arg,event) {
  switch(cmd) {
    case 'retryDatasets':
      retryDatasetSources();
      lookupCache=null;
      remember();
      return search(active,scope.literal,{browse:true,restore:true});
    case 'retryRow': return retryRecord(arg);
    case 'clearPlaces':
      el('findPlace').value='';
      filterPlaces('');
      return el('findPlace').focus();
    case 'exchange-places':
      return search('exchange rates',false,{browse:true,patch:{tab:'countries'},focus:'findPlace'});
    case 'reload': return location.reload();
    case 'home': return reset(!event?.detail||!matchMedia('(pointer:coarse)').matches);
    case 'tab': return switchTab(arg);
    case 'more': return addPage(arg,8,paintNumber,true);
    case 'place': return refine({tab:'all',country:facets.values.country[+arg]},'tab-all');
    case 'removeFacet': if(facetKeys.includes(arg))return refine({[arg]:''},arg==='country'&&scope.tab==='countries'?'findPlace':'extraFilters');break;
    case 'clearFilters': return clearFilters();
    case 'try': return refine({try:!scope.try},'filterTests');
    case 'browseIndia': return search('',false,{browse:true,patch:{...freshScope(),tab:'all',country:'India'}});
    case 'explore': return browseCatalog('explore');
    case 'toggleGuides': return scope.guides?switchTab('all'):refine({guides:true},'tab-explore');
  }
}
