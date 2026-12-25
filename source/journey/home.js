// One quiet entry point shared by the online and offline catalog.
function topicVignette(term) {
  const text=normalize(term);
  if(!text)return '';
  const match=[
    [/\b(air quality|air pollution|aqi|pm25)\b|प्रदूषण/,'air'],
    [/\b(weather|forecast|temperature|rainfall|precipitation|rain|monsoon|meteo|snow|noaa|wind)\b|मौसम|बारिश/,'weather'],
    [/\b(groundwater|ground water|water|hydrology|river|reservoir|wells?)\b|जल|पानी/,'water'],
    [/\b(currency|exchange|forex|bank|finance|stocks?|financial)\b/,'finance'],
    [/\b(satellite|landsat|remote sensing|sentinel|ndvi|isro)\b/,'satellite'],
    [/\b(agriculture|farming|farms?|crops?|mandi)\b/,'farming'],
    [/\b(climate|global warming|carbon)\b/,'climate'],
    [/\b(population|demographics|census)\b/,'population'],
    [/\b(health|medical|hospitals?|diseases?)\b/,'health'],
    [/\b(transport|transit|bus|trains?|traffic|railways?)\b/,'transport'],
    [/\b(maps?|countries|geography|geocoding|pincode)\b/,'geography'],
    [/\b(movies?|film|cinema)\b/,'film'],
    [/\b(earthquakes?|hazards?|disaster)\b/,'hazards'],
    [/\b(education|schools?|universities)\b/,'education'],
    [/\b(nasa|space|astronomy)\b/,'space'],
    [/\b(books?|isbn)\b/,'books'],
    [/\b(github|developer|coding|software)\b/,'code']
  ].find(([pattern])=>pattern.test(text));
  if(!match)return '';
  return '<span class="ci-vignette" aria-hidden="true" style="background-image:url(&quot;'+topicArt[match[1]]+'&quot;)"></span>';
}
function indexCoverage(){
  if(!ready)return '<p>'+(indexFailed?'The search index could not load. Use the catalog links below.':'Loading the search index…')+'</p>';
  const total=(k,label)=>'<a href="#tab='+label.toLowerCase()+'">'+count(facets[k].ids.length)+' '+label+'</a>';
  return '<p>'+total('s','APIs')+' and '+total('d','datasets')+' in this index. API counts include documentation and access references.</p>'+
    (cardLive?'<p><a href="#tab=apis&amp;try=1">'+count(facets.s.ids.filter(i=>facets.s.live[i]).length)+' listings with a tester</a> have prepared requests. A provider may still decline a request.</p>':'');
}
function refreshCoverage(){
  document.querySelectorAll('[data-coverage]').forEach(node=>{node.innerHTML=indexCoverage()});
}
function coveragePanel(){
  return '<div role="status" data-coverage>'+indexCoverage()+'</div>'+
    (cardLive?'<p><a href="/items">Reviewed guides</a> · <a href="/api/v1/items">Guide list (JSON)</a>'+
      (hostedIndex?' · <a href="/directory">Full directory</a>':'')+'</p>':'');
}
(function(){
  const dialog=el('homePanel'),title=el('panelTitle'),body=el('panelBody');
  const visit=(link,label,summary='')=>'<a href="'+esc(link)+'"><span>'+esc(label)+(summary?'<small>'+esc(summary)+'</small>':'')+'</span><span aria-hidden="true">→</span></a>';
  function openPanel(key){
    closeList();
    let html='';
    if(key==='packs'){
      title.textContent='Browse packs';
      html='<div class="packList">'+visit('#tab=explore','Explore the catalog','APIs and datasets from around the world')+
        visit('#tab=explore&guides=1','Reviewed guides','Worked examples with inputs and output')+
        visit('#tab=all&country=India','India','Public data and APIs covering India')+
        visit('#q=public+sources','India and the Nordics','APIs, datasets and provider access guides')+
        visit('#q=weather+no+key','Weather without a key')+
        visit('#q=exchange+rates','Exchange rates')+
        visit('#q=public+transport','Public transport')+
        visit('#q=satellite+imagery','Satellite imagery')+'</div>';
    }else if(key==='schema'){
      title.textContent='Open schema';
      html=(hostedIndex?'<h3>Full catalog</h3><div class="packList">'+
        visit('/catalog/index.json','Catalog manifest · JSON','Counts and links to the API and dataset files')+
        visit('/catalog/schema.json','Record schema · JSON','Field definitions for bulk records')+
        visit('/openapi.json','Interface description · OpenAPI JSON','Paths and response formats')+'</div>':'')+
        '<h3>Reviewed guides</h3><p>Use each stable ID to connect a provider to tasks, inputs and examples.</p>'+
        (cardLive?'<div class="packList">'+visit('/api/v1/items','Reviewed guide list · JSON')+visit('/api/v1/items/community-0','Open-Meteo · Example guide in JSON')+'</div>':'<p>See the website for the full schema and guide records.</p>');
    }else if(key==='status'){
      title.textContent='Index coverage';
      html=coveragePanel()+'<p>These counts describe the catalog. Only a new request can confirm whether a provider is responding now.</p>';
    }else if(key==='privacy'){
      title.textContent='Privacy';
      html='<p>Keyword search runs in your browser. Exact Common Indices dataset IDs are checked against our catalog. Your query appears in the page address and may be visible in browser history and links you share.</p>'+
        '<p>Recent suggestions use a short list of recognized topics stored on this device. You can clear them from the search menu.</p>'+
        '<p>Running a request shares its inputs with the provider. Avoid entering personal data, passwords or secret keys. External links open services with their own privacy policies.</p>';
    }else if(key==='menu'){
      title.textContent='Common Indices';
      const submit=document.querySelector('.home-nav a');
      html='<div class="packList">'+visit('#','Home','Start over with an empty search')+
        visit(tabURL('apis'),'APIs')+visit(tabURL('datasets'),'Datasets')+visit(tabURL('countries'),'Countries')+
        visit(tabURL('explore'),'Explore')+visit(tabURL('explore',true),'Reviewed guides')+
        (submit?visit(submit.href,'Submit an index on GitHub'):'')+'</div>';
    }else return;
    body.innerHTML=html;
    dialog.removeAttribute('data-navigate');
    dialog.showModal();
    dialog.scrollTop=0;
  }
  document.addEventListener('click',event=>{
    const btn=event.target.closest('[data-home-panel]');
    if(btn)openPanel(btn.dataset.homePanel);
  });
  document.addEventListener('click',event=>{
    const link=event.target.closest('dialog a[href]');
    if(!link||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const panel=link.closest('dialog');
    panel.setAttribute('data-navigate','');
    panel.close();
    if(link.hash&&link.pathname===location.pathname&&link.origin===location.origin){
      if(!detail.hidden)rememberDetail(el('pageMenu'));
      else remember();
    }
    if(link.getAttribute('href')==='#'){
      event.preventDefault();
      reset(!event.detail||!matchMedia('(pointer:coarse)').matches);
    }else if(link.hash && link.href===location.href){
      event.preventDefault();
      navigate();
    }
  });
  window.addEventListener('popstate',()=>document.querySelectorAll('dialog[open]').forEach(panel=>panel.close()));
})();
