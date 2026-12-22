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
  state.try=cardLive && params.has('try') && state.tab!=='datasets';
  return state;
}
function routeURL(term,kind='',id='') {
  const params=new URLSearchParams();
  if(term) params.set('q',term);
  if(scope.tab!=='all'||!term) params.set('tab',scope.tab);
  for(const key of facetKeys) if(scope[key]) params.set(key,scope[key]);
  if(scope.tab==='explore'&&scope.guides)params.set('guides','1');
  if(scope.try) params.set('try','1');
  if(scope.literal) params.set('literal','1');
  if(kind) { params.set('view',kind); params.set('id',id); }
  return '#'+params;
}
function remember() {
  if(!results.hidden && history.state?.search)
    history.replaceState({...history.state,y:scrollY,focused:document.activeElement?.id||'',place:el('findPlace')?.value||'',shown},'');
}
function search(raw,strict=false,options={}) {
  if(!ready)return readyPromise.then(()=>{
    if(ready)return search(raw,strict,options);
    results.focus({preventScroll:true});
  });
  const term=raw.trim().slice(0,200);
  if(!term && !options.browse) return reset(true);
  cancelTrial();
  closeList();
  const v=++routeVersion;
  if(!options.restore) remember();
  scope={...scope,...options.patch,literal:strict};
  // A new search should never inherit a reviewed-only restriction.
  if(term && !options.browse && scope.tab==='explore')scope.tab='all';
  if(scope.tab==='datasets') scope.try=false;
  if(scope.tab!=='explore')scope.guides=false;
  if(!options.restore) history.pushState({search:true},'',routeURL(term));
  else if(!history.state?.search||new URLSearchParams(location.hash.slice(1)).get('tab')==='popular')
    history.replaceState({...history.state,search:true},'',routeURL(term));
  active=term;
  shown=options.restore && history.state?.shown ? {...history.state.shown} : {};
  q.removeAttribute('aria-describedby');
  q.value=term;
  q.blur();
  clear.hidden=!term;
  document.body.classList.remove('start');
  placeholder();
  results.hidden=false;
  detail.hidden=true;
  document.title=(term||(scope.guides?'Reviewed guides':modes[scope.tab]))+' · '+productTitle;
  if(!options.restore) window.scrollTo(0,0);

  // A tab or filter change reuses both Rust lookups, including a worker in flight.
  const key=JSON.stringify([term,strict]);
  if(lookupCache?.key!==key) {
    current=term?lookup(term,false,strict):{ids:facets.s.ids,tokens:[],rules:[]};
    lookupCache={key,ids:term?(normalize(term)?null:[]):facets.d.ids};
    if(!lookupCache.ids) {
      const cache=lookupCache;
      cache.loading=datasetLookup(current).then(ids=>{cache.ids=ids;});
    }
  }
  const run=()=>{ if(v===routeVersion) paintResults(v,options); };
  if(lookupCache.ids) run();
  else {
    // Render the first API cards before the larger dataset index is ready.
    paintResults(v,options);
    lookupCache.loading.then(run);
  }
}
function refine(patch,focus) {
  search(active,scope.literal,{browse:true,patch,focus});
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
  return '<div class="rc-lens" role="group" aria-label="Result lens"><span>Lens</span>'+
    ['everyone','dev'].map(id=>'<button type="button" data-lens-option="'+id+'" id="lens-'+id+'" aria-pressed="'+(ledgerLens===id)+'">'+
      (id==='dev'?'Dev':'Everyone')+'</button>').join('')+'</div>';
}
function applyLens(lens){
  if(lens===ledgerLens)return;
  results.dataset.lens=ledgerLens=lens;
  try { localStorage.setItem(lensPreference,lens); } catch {}
  for(const choice of results.querySelectorAll('[data-lens-option]'))
    choice.setAttribute('aria-pressed',String(choice.dataset.lensOption===lens));
  for(const box of results.querySelectorAll('.rc-manual'))box.remove();
  for(const button of results.querySelectorAll('[data-copied]'))button.removeAttribute('data-copied');
  say(lens==='dev'?'Developer view. Technical labels and curl commands when available.':'Everyone view. Plain labels and endpoint links when available.');
}
async function copyLedgerRequest(button){
  const row=button.closest('[data-listing]');
  const url=ledgerEndpoint(row.dataset.listing);
  if(!url)return;
  const lens=ledgerLens, dev=lens==='dev';
  const payload=dev?"curl --globoff -- '"+url+"'":url;
  row.querySelector('.rc-manual')?.remove();
  try {
    await navigator.clipboard.writeText(payload);
    if(!button.isConnected || lens!==ledgerLens || results.hidden)return;
    button.setAttribute('data-copied','');
    clearTimeout(button.feedbackTimer);
    button.feedbackTimer=setTimeout(()=>button.removeAttribute('data-copied'),1500);
    say(dev?'Copied curl command.':'Copied endpoint.');
  } catch {
    if(!button.isConnected || lens!==ledgerLens || results.hidden)return;
    const box=document.createElement('input');
    box.className='rc-manual';
    box.setAttribute('aria-label',dev?'Copy curl command':'Copy endpoint');
    box.readOnly=true;
    box.value=payload;
    row.append(box);
    box.focus();
    box.select();
    say('Text selected. Use your device’s Copy command.');
  }
}
const ledgerFilters=[['access','No API key','No key'],['type','CSV','CSV'],['type','JSON','JSON']];
function filterMarkup(groups) {
  const {s,d}=groups;
  const expanded=el('extraFilters')?.getAttribute('aria-expanded')==='true';
  const totals=(k,i)=>(scope.tab==='datasets'?0:s.totals[k][i])+(scope.tab==='apis'?0:d.totals[k][i]);
  const quick=ledgerFilters.map(([k,value,label],i)=>{
    if(k==='access'&&current.rules.length&&!scope.access)return '';
    const selected=scope[k]===value;
    const ix=facets.values[k].indexOf(value);
    if(!selected&&(ix<0||!totals(k,ix)))return '';
    return '<button type="button" id="quick-'+i+'" data-quick="'+i+'" aria-pressed="'+selected+'">'+label+'</button>';
  }).join('');
  const options=facetKeys.map(k=>{
    const value=scope[k], label=facetLabels[k];
    const choices=facets.values[k].map((name,i)=>({name,n:totals(k,i)}))
      .filter(x=>x.n||x.name===value).sort((a,b)=>a.name.localeCompare(b.name,'en'));
    const items=choices.map(x=>`<option value="${esc(x.name)}" ${value===x.name?'selected':''}>${esc(x.name)} (${count(x.n)})</option>`).join('');
    return `<span class="filterPair${k!=='country'&&!value?' extraFacet':''}"><label class="facet${value?' picked':''}" title="${label}${value?' · '+esc(value):''}">
      <span aria-hidden="true">${esc(value||label)}</span>${svg('down')}
      <select id="f-${k}" data-facet="${k}" aria-label="${label}" ${!choices.length?'disabled':''}>
        <option value="">${k==='country'?'All countries and regions':'Any '+label.toLowerCase()}</option>${items}
      </select></label>${value?`<button type="button" class="removeFilter" data-act="removeFacet:${k}" aria-label="Remove ${label} filter ${esc(value)}">×</button>`:''}</span>`;
  });
  const secondary=options.splice(1);
  if(scope.tab==='countries'&&!scope.country)options.shift();
  if(cardLive && scope.tab!=='datasets' && (scope.try||s.live))
    options.push(`<button type="button" id="filterTests" data-act="try" aria-pressed="${scope.try}" title="Only APIs with a prepared request">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4l13 8-13 8z"/></svg>Testable APIs · ${count(s.live)}</button>`);
  if(facetKeys.some(key=>key!=='country'&&!scope[key]))
    options.push(`<button class="facet" type="button" id="extraFilters" aria-expanded="${expanded}" aria-label="More filters">More filters ${svg('down')}</button>`);
  options.push(...secondary);
  if(facetKeys.filter(k=>scope[k]).length+Number(scope.try)>1) options.push(action('clearFilters','Reset','reset-filters'));
  const shortcuts=quick?'<div class="rc-quick" role="group" aria-label="Quick result filters">'+quick+'</div>':'';
  return '<div class="rc-tools">'+shortcuts+'<div class="refine" role="group" aria-label="Filters">'+options.join('')+'</div>'+
    (scope.tab==='countries'?'':lensMarkup())+'</div>';
}
function amount(n,kind) {
  return count(n)+' '+(kind==='s'?'API':'dataset')+(n===1?'':'s');
}
function countryMarkup(groups) {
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
    <h2>Countries and regions</h2><p>Grouped by API coverage and dataset source catalog. Some listings cover multiple places.</p>
    ${rows.length>6?'<input type="search" id="findPlace" aria-label="Find a country or region" placeholder="Find a country or region">':''}
    <div class="geo-head"><span>Place</span><span>APIs</span><span>Datasets</span></div>
    ${entries}<p id="placeEmpty" role="status" hidden>No matching place in these results.</p></section>`;
}
function groupMarkup(kind,preview) {
  const api=kind==='s', explore=kind==='p';
  const total=explore?matches.p.length:matches[kind].ids.length;
  if(!total) return '';
  const name=api?'APIs':'Datasets', mode=api?'apis':'datasets';
  const title=preview?`<div class="group-title"><h2>${name}</h2>${total>3?action('tab:'+mode,'View all '+count(total)+' →'):''}</div>`:'';
  const id=explore?'exploreResults':api?'apiResults':'datasetResults';
  return `<section>${title}<div class="listing-grid" id="${id}"></div>${preview?'':`<button type="button" class="more" id="more-${kind}" data-act="more:${kind}" hidden>More ${explore?(scope.guides?'guides':'results'):api?'APIs':'datasets'} ${svg('down')}</button>`}</section>`;
}
function renderCard(kind,id) {
  const asCard=model=>{
    const key=kind==='s'?model.id:'d:'+id;
    if(kind==='s'&&id>=coreCounts.apis&&additionalServices[id-coreCounts.apis]?.protocol){
      model={...model,info:'Catalog metadata · '+model.info};
    }
    const g=pilotGuides[key];
    // Keep what comes back visible even if the matched task only explains why to use it.
    if(g){
      const description=kind==='s' && id<coreCounts.apis && model.summary ? model.summary : g.outcome;
      model={...model,summary:description,notice:g.notice};
    }
    const reason=active && !scope.literal ? searchReason(key,active,model) : '';
    if(reason && reason!==model.summary && reason!==model.title)model.reason=reason;
    return cardMarkup(model,routeURL(active,kind,id),true);
  };
  if(kind==='s')return asCard(modelForApi(head[id],id,Boolean(facets.s.live[id])));
  return drec(id).then(r=>asCard(modelForDataset(r,id)));
}
async function addPage(kind,limit,paint,append=false) {
  const group=el(kind==='p'?'exploreResults':kind==='s'?'apiResults':'datasetResults');
  if(!group) return;
  const more=el('more-'+kind);
  if(more) more.disabled=true;
  const from=append?shown[kind]:0;
  const list=kind==='p'?matches.p:matches[kind].ids;
  const slice=kind==='p'&&!scope.guides
    ?explorePage(matches,matches.featured,from,limit,Boolean(active))
    :Array.from(list.slice(from,from+limit));
  try {
    const batch=await Promise.allSettled(slice.map(async item=>kind==='p'
      ?renderCard(item.kind,item.id):renderCard(kind,item)));
    if(paint!==paintNumber || results.hidden) return;
    const html=batch.filter(r=>r.status==='fulfilled').map(r=>r.value);
    group.insertAdjacentHTML('beforeend',html.join(''));
    if(html.length!==slice.length && !group.querySelector('.partial')){
      group.insertAdjacentHTML('beforeend','<p class="partial" role="alert">Some records could not be loaded. '+action('reload','Reload results')+'</p>');
    }
    shown[kind]=from+slice.length;
    if(more) more.hidden=shown[kind]>=list.length;
    if(append && slice.length) {
      const first=slice[0];
      el('hit-'+(kind==='p'?first.kind+first.id:kind+first))?.focus();
      say(count(slice.length)+' more results');
    }
  } catch(e) {
    if(paint===paintNumber) group.insertAdjacentHTML('beforeend','<p>Could not open these results. Please reload this page.</p>');
    console.error(e);
  } finally { if(more) more.disabled=false; }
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
async function paintResults(v,options) {
  const paint=++paintNumber, pending=lookupCache.ids===null;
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
  matches={s:matching('s',current.ids),d:matching('d',lookupCache.ids||[])};
  if(!active&&(tab==='all'||tab==='apis'||tab==='explore')){
    matches.s.ids=discoverOrder(matches.s.ids,facets.s,facets.values.country);
  }
  const a=matches.s.ids.length, d=matches.d.ids.length;
  const preview=tab==='all' && a>0 && (pending||d>0);
  const datasetSummary=pending?'Checking datasets…':
    active && (!datasetsOK||packError)?amount(d,'d')+' · Partial results. Check the local dataset files.':amount(d,'d');
  const total=tab==='apis'?amount(a,'s'):tab==='datasets'?datasetSummary:
    amount(a,'s')+' · '+datasetSummary;
  let content='', groups=[];
  if(tab==='explore') {
    matches.featured=active||selected?[]:guideSelection('explore');
    matches.p=selected?selected.filter(item=>matches[item.kind].ids.includes(item.id)):{length:a+d};
    const title=selected?'Reviewed guides':active?'Explore matches':'Explore APIs and datasets';
    const intro=selected?'Pick a task for a worked example and next steps.':
      active?'APIs and datasets together, ordered by relevance within each type.':
      matches.featured.length?'This week’s examples come first, followed by APIs and datasets from across the catalog.':
        'Browse across sources or narrow the results by country and topic.';
    content=`<section class="exploreIntro"><div class="group-title"><h2>${title}</h2>
      ${action('toggleGuides',selected?'Show full catalog':'Reviewed guides →','mild')}</div><p>${intro}</p></section>`;
    if(a||d){
      content+=groupMarkup('p',false);
      groups=['p'];
    }else if(!pending){
      content+=`<div class="empty"><h3>${selected?'No reviewed guides here':'No matches in this view'}</h3>
        <div class="sub">${selected?action('tab:all','Show all matches'):''}
        ${hasFilters()?action('clearFilters','Reset filters'):''}</div></div>`;
      if(!hasFilters()&&!selected)content=noMatches();
    }
  } else if(tab==='countries' && (a||d)) {
    content=countryMarkup(matches);
  } else {
    if(a && tab!=='datasets') groups.push('s');
    if(d && tab!=='apis') groups.push('d');
    content=groups.map(k=>groupMarkup(k,preview)).join('');
    if(!groups.length && !pending) {
      const alternatives=(a||d)?action('tab:all','See all matches'):'';
      content=!hasFilters()&&!alternatives ? noMatches() :
        '<div class="empty"><h2>No matches in this view</h2><p>Try a different view or broaden your search.</p><div class="sub">'+
        (hasFilters()?action('clearFilters','Reset filters'):'')+alternatives+'</div></div>';
    }
  }
  const correction=current.correction?'<p class="break">Including <strong>'+esc(current.correction.replace(/\bindia\b/g,'India'))+'</strong> · '+action('strict','Search as typed')+'</p>':'';
  const sourceNote=scope.country && tab!=='countries' && tab!=='apis' && d?
    '<p class="scope-note">Country uses the dataset’s source catalog. Individual records can cover other places.</p>':'';
  const footer='<div class="foot"><span>Access and terms can change.</span>'+
    (active?out('https://github.com/search?type=repositories&q='+encodeURIComponent(active+' API'),'Search GitHub'):'')+'</div>';
  const keep=document.activeElement;
  const focused=results.contains(keep)?keep.id:'';
  const y=scrollY;
  const findPlace=options.restore?history.state?.place:el('findPlace')?.value;
  const filters=filterMarkup(matches);
  const heading=active?'Results for “<bdi>'+esc(active)+'</bdi>”':
    tab==='all'?'Browse the index':scope.guides?'Reviewed guides':modes[tab];
  const art=active && typeof topicVignette==='function'?topicVignette(active):'';
  const summary=total+(current.rules.length?' · No key':'')+
    (active&&['apis','datasets','all'].includes(tab)&&!scope.literal?' · Best match':'');
  results.innerHTML='<header class="rc-heading"><div><h1>'+heading+'</h1>'+
    '<div id="count"><span id="counts">'+summary+'</span>'+action('about','Sources','mild')+'</div>'+
    navigationMarkup()+'</div>'+art+'</header>'+filters+correction+
    sourceNote+content+(pending&&tab!=='apis'?'<p class="scope-note" role="status">Loading dataset matches…</p>':'')+footer;
  if(options.focus?.startsWith('tab-')) moveIndicator(was);
  if(findPlace && el('findPlace')) {
    el('findPlace').value=findPlace;
    filterPlaces(findPlace);
  }
  results.setAttribute('aria-busy',String(pending));
  await Promise.all(groups.map(k=>addPage(k,preview?3:Math.max(8,shown[k]||0),paint)));
  if(v!==routeVersion || paint!==paintNumber) return;
  if(!pending) say((scope.guides?'Reviewed guides':modes[tab])+'. '+total);
  // Don't steal the next keystroke if the visitor is already editing a new query.
  if(document.activeElement===q) return;
  const target=options.restore?history.state?.focused:(options.focus||focused);
  (el(target)||results).focus({preventScroll:true});
  window.scrollTo(0,options.restore?(history.state?.y||0):y);
}
function filterPlaces(term) {
  let found=0;
  for(const node of results.querySelectorAll('[data-places]')) {
    node.hidden=!node.dataset.places.includes(normalize(term));
    if(!node.hidden) found++;
  }
  el('placeEmpty').hidden=found>0;
}
// Results receive focus after a search. Keep native Enter, Tab and form navigation.
results.addEventListener('keydown',event=>{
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
  const quick=event.target.closest('[data-quick]');
  if(quick){
    const [key,value]=ledgerFilters[quick.dataset.quick];
    return refine({[key]:scope[key]===value?'':value},quick.id);
  }
  const btn=event.target.closest('#extraFilters');
  if(btn)btn.setAttribute('aria-expanded',String(btn.getAttribute('aria-expanded')!=='true'));
});
results.addEventListener('input',event=>{
  if(event.target.id==='findPlace') filterPlaces(event.target.value);
});
results.addEventListener('change',event=>{
  const control=event.target;
  if(control.dataset.facet) refine({[control.dataset.facet]:control.value},control.value||control.dataset.facet==='country'?control.id:'extraFilters');
});
function browseCatalog(tab) {
  search('',false,{browse:true,patch:{...freshScope(),tab}});
}
document.querySelector('#homeIntro').addEventListener('click',event=>{
  const link=event.target.closest('[data-catalog]');
  if(link) browseCatalog(link.dataset.catalog);
});
function browseAction(cmd,arg) {
  switch(cmd) {
    case 'reload': return location.reload();
    case 'home': return reset(true);
    case 'tab': return switchTab(arg);
    case 'more': return addPage(arg,8,paintNumber,true);
    case 'place': return refine({tab:'all',country:facets.values.country[+arg]},'tab-all');
    case 'removeFacet': if(facetKeys.includes(arg))return refine({[arg]:''},arg==='country'?'f-country':'extraFilters');break;
    case 'clearFilters': return clearFilters();
    case 'try': return refine({try:!scope.try},'filterTests');
    case 'browseIndia': return search('',false,{browse:true,patch:{...freshScope(),tab:'all',country:'India'}});
    case 'explore': return browseCatalog('explore');
    case 'toggleGuides': return refine({guides:!scope.guides},'tab-explore');
  }
}
