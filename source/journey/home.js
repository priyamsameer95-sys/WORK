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
(function(){
  const dialog=el('homePanel'),title=el('panelTitle'),body=el('panelBody');
  const visit=(link,label,summary='')=>'<a href="'+esc(link)+'"><span>'+esc(label)+(summary?'<small>'+esc(summary)+'</small>':'')+'</span><span aria-hidden="true">→</span></a>';
  function openPanel(key){
    closeList();
    let html='';
    if(key==='packs'){
      title.textContent='Browse packs';
      html='<div class="packList">'+visit('#tab=explore','Explore all topics','APIs and datasets from around the world')+
        visit('#tab=explore&guides=1','Reviewed guides','Worked examples with inputs and output')+
        visit('#tab=all&country=India','India','Public data and APIs covering India')+
        visit('#q=weather+no+key','Weather without a key')+
        visit('#q=exchange+rates','Exchange rates')+
        visit('#q=public+transport','Public transport')+
        visit('#q=satellite+imagery','Satellite imagery')+'</div>';
    }else if(key==='schema'){
      title.textContent='Open schema';
      html='<p>Each reviewed guide has a stable ID. Use it to connect a source to the tasks, inputs and examples in its guide.</p>'+
        '<dl class="schemaList"><dt>stableId, kind</dt><dd>Record ID and type</dd><dt>provider, source</dt><dd>Who publishes the data and where to verify it</dd><dt>access, coverage</dt><dd>Conditions and reach</dd><dt>tasks, operations</dt><dd>Examples, request parameters and outputs</dd></dl>'+
        (cardLive?'<div class="packList">'+visit('/api/v1/items','Browse the JSON catalog')+visit('/api/v1/items/community-0','Open the Open-Meteo record')+'</div>':'<p>The standalone file includes examples. Full metadata is available on the website.</p>');
    }else if(key==='status'){
      title.textContent='Index status';
      html='<p>'+(!ready?'Search is starting.':count(facets.s.ids.length)+' APIs and '+count(facets.d.ids.length)+' datasets are indexed.')+'</p>'+
        (ready&&cardLive?'<p>'+count(facets.s.ids.filter(i=>facets.s.live[i]).length)+' API listings have prepared requests. A provider may still limit requests or block browser access.</p>':'')+
        '<p>Saved samples show earlier results. Only a new request can confirm how a provider responds right now.</p>';
    }else if(key==='privacy'){
      title.textContent='Privacy';
      html='<p>Search runs in your browser. Your query appears in the page address, so it may be visible in browser history and links you share.</p>'+
        '<p>Recent suggestions use a short list of recognized topics stored on this device. You can clear them from the search menu.</p>'+
        '<p>Running a request shares its inputs with the provider. Avoid entering personal data, passwords or secret keys. External links open services with their own privacy policies.</p>';
    }else if(key==='menu'){
      title.textContent='Common Indices';
      html='<div class="packList">'+visit('#','Home')+visit('#tab=apis','APIs')+visit('#tab=datasets','Datasets')+visit('#tab=countries','Countries')+visit('#tab=explore','Explore')+visit('#tab=explore&guides=1','Reviewed guides')+'</div>';
    }else return;
    body.innerHTML=html;
    dialog.showModal();
  }
  document.addEventListener('click',event=>{
    const btn=event.target.closest('[data-home-panel]');
    if(btn)openPanel(btn.dataset.homePanel);
  });
  dialog.addEventListener('click',event=>{
    if(event.target.closest('a'))dialog.close();
  });
  window.addEventListener('popstate',()=>{if(dialog.open)dialog.close()});
})();
