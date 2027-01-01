// Show real, navigable matches while the larger catalog controls initialize.
(() => {
  const field=document.getElementById('q'), form=document.getElementById('searchForm');
  const results=document.getElementById('results'), detail=document.getElementById('detail');
  const pane=document.getElementById('ci-early'), state=new URLSearchParams(location.hash.slice(1));
  let ticket=0, active=null;
  function clear(){
    ticket++;
    active=null;
    pane.hidden=true;
    pane.replaceChildren();
  }
  function read(params){
    return fetch('/api/v2/instant?'+params,{mode:'same-origin',credentials:'same-origin',
      redirect:'error',cache:'no-store',priority:'high',referrerPolicy:'no-referrer',
      signal:AbortSignal.timeout(5000)});
  }
  globalThis.ciInstant=params=>{
    const pending=active;
    if(pending?.key===params.toString()){
      active=null;
      return pending.work;
    }
    return read(params);
  };
  function show(rows,query,id){
    if(id!==ticket || !results.hidden || !detail.hidden || !rows.length ||
        field.value.trim()!==query || pane.contains(document.activeElement))return;
    const body=document.createDocumentFragment();
    const heading=document.createElement('h1');
    heading.textContent='Results for “'+query+'”';
    body.append(heading);
    let count=0;
    for(const row of rows.slice(0,4)){
      if(!row.title || !row.url?.startsWith('https://commonindices.com/'))continue;
      const link=document.createElement('a'), title=document.createElement('strong'),label=document.createElement('span');
      title.textContent=row.displayTitle||row.title;
      label.textContent=[row.originalPublisher||row.provider,row.kind==='api'?'API':'Dataset',
        row.matchStatus==='partial'?'Possible match':'',row.scopeNote||row.coverageNote].filter(Boolean).join(' · ');
      link.href=new URL(row.url).pathname;
      link.dataset.focus='hit-'+(row.kind==='api'?'s':'d')+row.position;
      link.append(title,label);body.append(link);count++;
    }
    if(!count)return;
    field.dataset.entryScope=document.querySelector('body.start [name=searchScope]:checked')?.value||'';
    document.body.classList.remove('start');
    document.getElementById('box')?.classList.remove('open');
    pane.replaceChildren(body);pane.hidden=false;
    performance.mark('ci-first-matches');
  }
  function start(raw){
    const requestedMode=typeof scope!=='undefined'?scope.top:state.get('rank')==='top';
    if(!requestedMode)return;
    const query=raw.trim();
    if((typeof scope!=='undefined' && (scope.literal || scope.tab!=='all' || scope.type || scope.country || scope.topic || scope.access || scope.guides))||!results.hidden||!detail.hidden||!query||query.length>200||
       /^(?:recovered|new) sources$/i.test(query)||state.has('literal')||
       [...state.keys()].some(key=>!['q','rank'].includes(key))||
       /\s+(?:csv|tsv|json|jsonl|ndjson|geojson|xml|xls|xlsx|pdf|zip|parquet|gml|kml|kmz|shapefile|geopackage)$/i.test(query)||
       new URLSearchParams(location.search).has('library'))return;
    const params=new URLSearchParams({q:query});
    const tab=document.querySelector('body.start [name=searchScope]:checked')?.value;
    if(tab==='apis'||tab==='datasets')params.set('kind',tab==='apis'?'api':'dataset');
    if(active?.key===params.toString())return;
    clear();
    const id=ticket, work=read(params);
    active={key:params.toString(),work};
    work.then(r=>{
      if(!r.ok||id!==ticket)return;
      return r.clone().json().then(data=>{
        if(data.ranking==='atlas')show(data.items,query,id);
      });
    }).catch(()=>{});
  }
  field.addEventListener('keydown',event=>{
    if(event.isTrusted && event.key==='Enter' && !event.isComposing &&
       !document.querySelector('[role=option][aria-selected=true]'))start(field.value);
  },true);
  form.addEventListener('submit',event=>{
    if(event.isTrusted && !document.querySelector('#suggest [aria-selected="true"]'))start(field.value);
  },true);
  document.addEventListener('click',event=>{
    const example=event.target.closest('.examples [data-query]');
    if(example&&event.isTrusted){
      field.value=example.dataset.query;
      start(field.value);
    }
  },true);
  field.addEventListener('input',clear);
  document.getElementById('clear').addEventListener('click',clear);
  window.addEventListener('popstate',clear);
  const rendered=new MutationObserver(()=>{
    if(!results.hidden&&pane.contains(document.activeElement)){
      results.dataset.earlyFocus=document.activeElement.dataset.focus;
    }
    if(!results.hidden||!detail.hidden)clear();
  });
  for(const target of [results,detail])rendered.observe(target,{attributes:true,attributeFilter:['hidden']});
  if(state.get('q')){
    field.value=state.get('q').slice(0,200);
    start(field.value);
  }
})();
