// Results receive focus after a search. Keep native Enter, Tab and form navigation.
results.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&event.target.closest?.('.browse-views')){
    const menu=event.target.closest('.browse-views');
    menu.open=false;
    menu.querySelector('summary').focus();
    event.preventDefault();
    return;
  }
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
document.addEventListener('click',event=>{
  const menu=results.querySelector('.edition-search-tools[open]');
  if(menu&&!menu.contains(event.target))menu.open=false;
});
results.addEventListener('keydown',event=>{
  if(event.key!=='Escape'||event.defaultPrevented)return;
  const menu=event.target.closest('.edition-search-tools[open]');
  if(!menu)return;
  event.preventDefault();
  menu.open=false;
  menu.querySelector('summary').focus();
});
results.addEventListener('click',event=>{
  const relax=event.target.closest('[data-relaxed]');
  if(relax)return search(relax.dataset.relaxed,false,{patch:freshScope()});
  const missing=event.target.closest('[data-request-dataset]');
  if(missing){
    missing.nextElementSibling.textContent=saveSourceRequest({source:active,reason:'Request dataset'});
    return;
  }
  const request=event.target.closest('.rc-source[data-ci-action="open_interactive"]');
  if(request && !event.defaultPrevented && event.button===0 &&
     !event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){
    // Keep the public URL useful for copying or opening a fresh tab. In this
    // tab preserve search history, scroll position, focus and active filters.
    const params=new URLSearchParams(request.hash.slice(1));
    event.preventDefault();
    remember();
    history.pushState({parent:true,guideTask:params.get('task')},'',request.hash);
    return openPage(params.get('view'),Number(params.get('id')),true,request);
  }
  const lens=event.target.closest('[data-lens-option]');
  if(lens)return applyLens(lens.dataset.lensOption);
  const copy=event.target.closest('.rc-transfer');
  if(copy)return copyLedgerRequest(copy);
  if(event.target.closest('.edition-filter-close'))return showFilterPanel(false);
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
    case 'relatedDatasets': {
      const related=active.replace(/\bapis?(?:\s+only)?\b/ig,' ').replace(/\s+/g,' ').trim();
      if(!related)return;
      remember();
      return search(related,false,{browse:true,patch:{tab:'datasets',try:false}});
    }
    case 'search-rank':
      return search(active,false,{browse:true,patch:{top:!scope.top},focus:'searchOptions'});
    case 'retrySearch':
      remember();
      lookupCache=null;
      return search(active,scope.literal,{browse:true,restore:true});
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
    case 'removeFacet': if(facetKeys.includes(arg)||decisionKeys.includes(arg))return refine({[arg]:''},arg==='country'&&scope.tab==='countries'?'findPlace':'extraFilters');break;
    case 'clearFilters': return clearFilters();
    case 'try': return refine({try:!scope.try},'filterTests');
    case 'browseIndia': return search('',false,{browse:true,patch:{...freshScope(),tab:'all',country:'India'}});
    case 'explore': return browseCatalog('explore');
    case 'toggleGuides': return scope.guides?switchTab('all'):refine({guides:true},'tab-explore');
  }
}
