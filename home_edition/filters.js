function decisionFields(row){
  return {tier:tierName(row.verification_tier),period:row.obs_start&&row.obs_end?'Dates reported':'Unverified',
    license:row.spdx||'Unverified',auth:authName(row.auth_type)||row.access||'Unverified',
    health:healthName(row.health_status)||'Unverified'};
}
const editionFilterHeading='<div class="edition-filter-head"><h2 id="editionFilterLabel">Filters</h2><button type="button" class="edition-filter-close" aria-label="Close filters"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6"/></svg></button></div>';
function editionOptions(){
  return '<div class="edition-search-options">'+
    '<button type="button" id="browse-views" data-act="tab:countries">Countries</button>'+
    '<button type="button" data-act="tab:explore">Explore</button>'+
    '<a href="/directory/guides#compare">Compare sources</a>'+lensMarkup()+'</div>';
}
function decisionFilters(atlas,expanded){
  const options=Object.fromEntries(decisionKeys.map(k=>[k,new Set()]));
  for(const item of atlas.rows.values()){
    const fields=decisionFields(item.row);
    for(const key of decisionKeys)options[key].add(fields[key]);
  }
  const selected=decisionKeys.filter(k=>scope[k]);
  const filters=decisionKeys.map(k=>{
    const label=decisionLabels[k], current=scope[k];
    if(current)options[k].add(current);
    return '<label class="facet'+(current?' picked':'')+'"><span aria-hidden="true">'+
      esc(current?label+' · '+current:label)+'</span>'+svg('down')+
      '<select id="f-'+k+'" data-facet="'+k+'" aria-label="'+label+'"><option value="">Any '+label.toLowerCase()+'</option>'+
      [...options[k]].sort().map(value=>'<option '+(value===current?'selected ':'')+'value="'+esc(value)+'">'+esc(value)+'</option>').join('')+
      '</select></label>';
  }).join('');
  const clear=hasFilters()?action('clearFilters','Clear filters','reset-filters'):'';
  return '<div class="rc-tools">'+navigationMarkup()+'<button type="button" id="extraFilters" aria-expanded="'+expanded+'" aria-controls="facetPanel"><svg class="ci-filter-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h4m5 0h9M3 17h9m5 0h4"/><circle cx="9.5" cy="7" r="2.5"/><circle cx="14.5" cy="17" r="2.5"/></svg>Filters'+
    (selected.length?' ('+selected.length+')':'')+'</button></div>'+
    '<dialog class="refine edition-filters" id="facetPanel" aria-labelledby="editionFilterLabel" '+(expanded?'':'hidden')+'>'+editionFilterHeading+filters+clear+editionOptions()+'</dialog>'+
    '<div class="refine" id="activeFilters" '+(expanded||!selected.length?'hidden':'')+'>'+
    selected.map(k=>'<button type="button" data-act="removeFacet:'+k+'">'+decisionLabels[k]+' · '+esc(scope[k])+' ×</button>').join('')+'</div>';
}
function filterMarkup(groups,expanded=false) {
  if(lookupCache?.atlas?.rows?.size&&scope.tab!=='countries')return decisionFilters(lookupCache.atlas,expanded);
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
  const opener=`<button type="button" id="extraFilters" aria-controls="facetPanel" aria-expanded="${expanded}"><svg class="ci-filter-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h4m5 0h9M3 17h9m5 0h4"/><circle cx="9.5" cy="7" r="2.5"/><circle cx="14.5" cy="17" r="2.5"/></svg>Filters${n?' ('+n+')':''}</button>`;
  const toggle=scope.tab==='explore'?'<button class="guide-toggle" type="button" data-act="toggleGuides">'+
    (scope.guides?'Search all':'<span class="long-label">Reviewed </span>Guides')+'</button>':'';
  return '<div class="rc-tools">'+navigationMarkup()+opener+'</div>'+
    (n?'<div class="refine" id="activeFilters" role="group" aria-label="Applied filters" '+(expanded?'hidden':'')+'>'+selected.join('')+clear+'</div>':'')+
    '<dialog class="refine edition-filters" id="facetPanel" aria-labelledby="editionFilterLabel" '+(expanded?'':'hidden')+'>'+editionFilterHeading+fields.join('')+clear+toggle+editionOptions()+'</dialog>'+
    (current.rules.length?'<div class="query-rule">No API key required · '+action('relax','Remove no-key condition')+'</div>':'');
}
function showFilterPanel(show) {
  const opener=el('extraFilters'), panel=el('facetPanel');
  if(!opener||!panel)return;
  opener.setAttribute('aria-expanded',String(show));
  if(show){
    panel.hidden=false;
    if(!panel.open)panel.showModal();
    panel.oncancel=event=>{event.preventDefault();showFilterPanel(false);};
  }else{
    if(panel.open)panel.close();
    panel.hidden=true;
    opener.focus();
  }
  if(el('activeFilters'))el('activeFilters').hidden=show;
}
