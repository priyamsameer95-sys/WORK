const decisionLabels={tier:'Evidence',period:'Coverage',license:'License',auth:'Access',health:'Health'};
const decisionKeys=Object.keys(decisionLabels);
function readScope(params) {
  const state=freshScope();
  if(Object.hasOwn(modes,params.get('tab'))) state.tab=params.get('tab');
  for(const key of facetKeys) {
    const value=params.get(key);
    if(facets.values[key].includes(value)) state[key]=value;
  }
  for(const key of decisionKeys){
    const value=params.get(key);
    if(value&&value.length<=80)state[key]=value;
  }
  // Saved source-ranking URLs now open all eligible results, keeping user filters.
  if(params.get('tab')==='popular')state.tab='explore';
  state.guides=state.tab==='explore' && (params.get('guides')==='1'||params.get('metric')==='guides');
  state.literal=params.has('literal');
  state.top=params.get('rank')==='top' && !state.literal;
  state.try=cardLive && state.tab!=='datasets' && params.has('try');
  return state;
}
function routeURL(term,kind='',id='',state=scope) {
  const params=new URLSearchParams();
  if(term) params.set('q',term);
  if(state.tab!=='all'||!term) params.set('tab',state.tab);
  for(const key of facetKeys) if(state[key] && !(key==='type'&&state.inferredType)) params.set(key,state[key]);
  for(const key of decisionKeys)if(state[key])params.set(key,state[key]);
  if(state.tab==='explore'&&state.guides)params.set('guides','1');
  if(state.try&&state.tab!=='datasets') params.set('try','1');
  if(state.literal) params.set('literal','1');
  else if(state.top) params.set('rank','top');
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
  if(active && active!==raw.trim() && !options.restore && !options.browse && !options.directMatch && !options.patch){
    options.patch={...freshScope(),top:Boolean(scope.top)};
  }
  if(!ready){
    const ticket=++routeVersion,submitted=q.value;
    return readyPromise.then(()=>{
      if(ticket!==routeVersion||q.value!==submitted)return;
      if(ready)return search(raw,strict,options);
      results.focus({preventScroll:true});
    });
  }
  const homeScope=q.dataset?.entryScope||document.querySelector?.('body.start [name=searchScope]:checked')?.value;
  if(q.dataset)delete q.dataset.entryScope;
  if(!options.restore&&!options.patch?.tab&&['apis','datasets','all'].includes(homeScope))
    options.patch={...options.patch,tab:homeScope};
  const term=raw.trim().slice(0,200);
  const topic=strict?term:formatIntent(term)?.term??term;

  if(!term && !options.browse) return reset(true);
  const useTop=options.patch?.top ?? scope.top;
  const wait=(useTop && atlasSearch.begin(topic,strict,options)) ||
    (!options.atlas && topic && !options.directMatch && firstSearch.ensure(topic,strict));
  if(wait){
    const ticket=++routeVersion;
    closeList();
    const status=el('searchBoot');
    status.textContent='Searching the catalog…';
    // The initial bootstrap also hides its loader when readyPromise settles.
    readyPromise.then(()=>{if(ticket===routeVersion)status.hidden=false;});
    status.hidden=false;
    return wait.then(()=>{
      if(ticket!==routeVersion)return;
      status.hidden=true;
      return search(raw,strict,options);
    },()=>{
      if(ticket===routeVersion)status.textContent='Search could not load. Please try again.';
    });
  }
  el('searchBoot').hidden=true;
  cancelTrial();
  closeList();
  const v=++routeVersion;
  if(!options.restore) remember();
  const patchType=Object.hasOwn(options.patch||{},'type');
  const explicitType=patchType || !!scope.type && !scope.inferredType &&
    (options.restore || options.browse && !options.directMatch);
  const state={...scope,...options.patch,literal:strict,top:!strict&&Boolean(options.patch?.top??scope.top)};
  if(!options.atlas&&!options.restore)for(const key of decisionKeys)delete state[key];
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
  if(options.atlas){
    const atlas=options.atlas;
    current={...prepare(topic),query:normalize(topic),ids:atlas.s};
    lookupCache={atlas,ids:atlas.d};
  }else if(lookupCache?.key!==key) {
    current=topic?lookup(topic,false,strict):{ids:facets.s.ids,tokens:[],rules:[]};
    lookupCache={key,ids:topic?(normalize(topic)?null:[]):facets.d.ids};
    if(intake.collection(topic))lookupCache.ids=intake.merge('d',[],topic,0);
    else if(typeof publicQuery==='function'&&publicQuery(topic))lookupCache.ids=publicData(topic);
  }
  const cache=lookupCache;
  cache.interrupted=options.atlas===null;
  const needsDatasets=scope.tab!=='apis' && !scope.try;
  if(needsDatasets && !cache.ids && !cache.loading){
    const pair=current;
    cache.loading=datasetLookup(pair)
      .then(({ids,unavailable,exact})=>{
        const extra=typeof publicData==='function'&&extension.publicItems?
          publicData(pair.base||topic,true).filter(id=>datasetAccessMatches(id,pair.flags)):[];
        cache.ids=intake.merge('d',extra.length?Uint32Array.from(new Set([...extra,...ids])):ids,topic,pair.flags);
        if(weatherForecast(pair))cache.ids=cache.ids.filter(id=>!intake.row('d',id)||weatherDataset(id));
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
