function emptyResults(a,d) {
  // A shortlist miss cannot establish that the full index is empty.
  const limited=lookupCache?.atlas, reduced=lookupCache?.interrupted;
  if(limited || reduced){
    const kind=scope.tab==='apis'?'API':scope.tab==='datasets'?'dataset':'';
    const clipped=hasFilters()&&limited?.rows?.size>0;
    const selected=facetKeys.filter(k=>scope[k]);
    const shortcuts=selected.map(k=>action('removeFacet:'+k,'Remove '+facetLabels[k].toLowerCase()+' · '+scope[k]));
    if(scope.try)shortcuts.push(action('try','Remove “Can test here”'));
    if(scope.guides)shortcuts.push(action('tab:all','Search all sources'));
    if(current.rules.length)shortcuts.push(action('relax','Remove no-key condition'));
    if(!scope.try&&kind!=='API')shortcuts.push(action('tab:apis','Search APIs'));
    if(!scope.try&&kind!=='dataset'){
      const related=active.replace(/\bapis?(?:\s+only)?\b/ig,' ').replace(/\s+/g,' ').trim();
      if(related&&related!==active&&!/\bofficial\b/i.test(active))
        shortcuts.push(action('relatedDatasets','Search datasets for “'+esc(related)+'”'));
      else shortcuts.push(action('tab:datasets','Search datasets'));
    }
    const title=reduced?'No matches in the local index':clipped?'No top matches with these filters':
      scope.guides?'No matching guides':'No confirmed '+(kind?kind+' ':'')+'matches';
    const tip=clipped?'Remove one filter or search a specific source type.':
      'Keep your wording and try another type of source, or edit the search.';
    return '<div class="empty"><h2>'+title+'</h2><p>'+tip+'</p><div class="sub">'+
      shortcuts.join('')+action('edit','Edit search')+'</div></div>';
  }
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
  const request='';
  return '<div class="empty"><h2>No matching '+(scope.guides?'guides':dataset?'datasets':api?'APIs':'results')+'</h2><p>'+
    message+'</p><div class="sub">'+action('edit','Edit search')+alternative+request+'</div></div>';
}
function publisherReference(raw){
  if(!/^(?:official\s+)?uniprot(?:\s+api)?$/i.test(raw.trim()))return '';
  return '<aside class="ci-publisher-docs" aria-label="Publisher documentation outside the catalog">'+
    '<span>Publisher documentation · Outside the catalog</span>'+
    '<a href="https://www.uniprot.org/api-documentation/" target="_blank" rel="noopener noreferrer" data-ci-action="open_docs">UniProt API documentation ↗</a>'+
    '<small>uniprot.org</small></aside>';
}
function relaxedSearch(raw){
  const words=raw.toLowerCase().match(/[\p{L}\p{M}\p{N}-]+/gu)||[];
  const meaningful=words.filter(word=>!['the','for','of','from','and','api','apis','dataset','datasets','in','a'].includes(word));
  const options=[];
  const offer=label=>{
    if(label&&label.toLowerCase()!==raw.trim().toLowerCase()&&!options.includes(label))options.push(label);
  };
  if(words.includes('hindi')&&words.includes('sentiment')){
    offer('Sentiment analysis');offer('Hindi NLP');
  }else if(words.includes('fx'))offer('Exchange rates');
  else if(words.includes('uniprot'))offer('Protein sequences');
  else if(meaningful.length>1){
    offer(meaningful.slice(0,2).join(' '));
    offer(meaningful.slice(-2).join(' '));
    offer(meaningful[0]);
  }
  if(meaningful.length)for(const item of globalThis.ciSuggest?.(meaningful[0])||[])offer(item.name);
  return options.slice(0,2);
}
function recoveryMarkup(){
  const choices=relaxedSearch(active).map(label=>
    '<button type="button" data-relaxed="'+esc(label)+'">'+esc(label)+'</button>').join('');
  return '<aside class="ci-recover">'+(choices?'<strong>Try a broader search</strong>'+choices:
    '<span>Try another search</span>')+
    '<button type="button" data-request-dataset>Request this dataset</button><span role="status"></span></aside>';
}
