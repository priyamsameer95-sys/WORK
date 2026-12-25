// This inspection view is separated from the public search page.
function showLibrary(home, localServer) {
  if(localServer||location.pathname.endsWith('/Library.html')){
    const link=document.createElement('link');
    link.rel='stylesheet';link.href='artwork.css';
    document.head.append(link);
  }
  const root=document.createElement('main');
  root.id='library';
  document.body.className='library-mode';
  document.body.replaceChildren(root);
  document.title='Card library · '+document.title;
  const c=n=>n.toLocaleString('en-US');
  const archive=new URLSearchParams(location.search).has('archive');
  if(archive)document.title='Archive · Common Indices';
  const rows=Object.entries(cardIndex.api).map(([id,record],i)=>{
    const m=modelForApi([id],i,localServer),asset=safeScene(m.topic,m.variant);
    return {m,asset,words:normalize([id,asset+".svg",m.title,m.by,m.region,m.summary,m.access,m.info,topicName(m.topic)].join(' '))};
  }).filter(r=>typeof hiddenAPIs==='undefined'||(archive===hiddenAPIs.has(r.m.index)&&extension.suppressed.s[r.m.index]!=='held'));
  const artwork=new Map();
  for(const key of topicKeys)for(const v of [1,2,3,4])artwork.set(safeScene(key,v),{key,v,total:0});
  for(const {asset} of rows)artwork.get(asset).total++;
  const topics=[...topicKeys].sort((a,b)=>topicName(a).localeCompare(topicName(b)));
  const illustrations=[...artwork.entries()].sort(([,a],[,b])=>topicName(a.key).localeCompare(topicName(b.key))||a.v-b.v);
  const initial=new URLSearchParams(location.search);
  const batch=view=>view==='art'?24:12;
  let mode,scene,limit;
  const views={};
  const query=(s)=>root.querySelector(s);
  root.innerHTML='<header class="book-head"><div><h1>'+(archive?'Archived references':'Card library')+'</h1><p>'+c(rows.length)+(archive?' references · ':' APIs · ')+topics.length+' topics · '+artwork.size+' illustrations</p></div>'+
    '<a href="'+esc(home)+'">Back to search '+resultIcon('arrow')+'</a></header>'+
    '<div class="library-controls"><div class="pair" role="group" aria-label="View"><button id="catalogSwitch">Listings</button><button id="artSwitch">Artwork</button></div>'+
    '<input type="search" id="cardQuery" maxlength="256" autocomplete="off" aria-label="Filter cards" placeholder="Find a title, provider or ID">'+
    '<select id="cardTopic" aria-label="Topic"><option value="">All topics</option>'+topics.map(k=>'<option value="'+esc(k)+'">'+esc(topicName(k))+'</option>').join('')+'</select>'+
    '<select id="cardState" aria-label="Access"><option value="">All access types</option><option value="live">Prepared requests</option>'+ 
    (localServer?'<option value="editable">Editable inputs</option><option value="fixed">Fixed requests</option><option value="manual">Bring a URL</option>':'')+
    '<option value="docs">'+(localServer?'Provider only':'No prepared request')+'</option><option value="anonymous">No API key</option><option value="key">Key required</option></select></div>'+
    '<div class="book-count"><button id="previousBook" type="button" hidden></button><span id="cardCount" role="status"></span><button id="resetBook" type="button">Clear filters</button></div>'+
    '<div id="bookGrid"></div><button id="showBook" type="button" class="more">Show more</button>';
  if(archive)root.querySelector('.book-head').insertAdjacentHTML('afterend','<p class="archiveNote">These records are kept for old links. They are excluded from current results. <a href="?library=cards">Return to current listings</a></p>');
  const search=query('#cardQuery'),topic=query('#cardTopic'),state=query('#cardState'),grid=query('#bookGrid'),more=query('#showBook');
  function accessMatches(m,access){
    if(!access)return true;
    const post=localServer&&testerGaps[m.id]==='post';
    const prepared=!!cardIndex.api[m.id][9]||post;
    if(access==='live')return prepared;
    if(access==='anonymous')return ['No API key required','No key, header required','Open access'].includes(m.access);
    if(access==='key')return ['API key required','Free API key','Shared key'].includes(m.access);
    const manual=localServer&&testerGaps[m.id]==='manual';
    if(access==='manual')return manual;
    if(access==='docs')return !prepared&&!manual;
    if(!localServer||!prepared)return false;
    if(post)return access==='editable';
    const group=plans[m.id];
    const editable=group && (group.some(p=>p.fields.length)||new Set(group.map(p=>p.label).filter(Boolean)).size>1);
    return access==='editable'?editable:access==='fixed'&&!editable;
  }
  const previous=query('#previousBook');
  const other=()=>mode==='cards'?'art':'cards';

  // The history entry owns both views. A normal deep link also carries enough
  // information to restore the originating card when opened in another tab.
  function snapshot(focus=''){
    return {library:mode,topic:topic.value,access:state.value,find:search.value,
            scene,shown:limit,focus,y:Math.round(window.scrollY)};
  }
  function params(view){
    const options=new URLSearchParams({library:view.library});
    if(archive)options.set('archive','1');
    if(view.topic)options.set('topic',view.topic);
    if(normalize(view.find||''))options.set('find',view.find);
    if(view.scene)options.set('scene',view.scene);
    if(view.access&&view.library==='cards')options.set('access',view.access);
    if(view.shown>batch(view.library))options.set('shown',view.shown);
    if(view.focus)options.set('focus',view.focus);
    if(view.focus&&view.y!=null)options.set('y',view.y);
    return options;
  }
  function save(view,method='replaceState'){
    views[mode]=view;
    const options=params({...view,focus:'',y:0});
    const entry={mode,views};
    if(location.protocol==='file:')history[method](entry,'');
    else history[method](entry,'','?'+options);
    return options;
  }
  function restore(view,push=false){
    mode=view.library==='art'?'art':'cards';
    const size=batch(mode);
    const max=mode==='art'?illustrations.length:rows.length;
    limit=Math.max(size,Math.min(Number.parseInt(view.shown,10)||size,max));
    scene=mode==='cards'&&artwork.has(view.scene)?view.scene:'';
    search.value=(view.find||'').slice(0,256);
    state.value=mode==='cards'?view.access||'':'';
    topic.value=topicKeys.includes(view.topic)?view.topic:'';
    render(false,push,view);
    const node=document.getElementById(view.focus);
    if(node&&root.contains(node))node.focus({preventScroll:true});
    if(view.y!=null)window.scrollTo(0,views[mode].y);
    else if(node&&grid.contains(node))node.scrollIntoView({block:'center'});
  }
  function render(fresh=true,push=false,restored={}){
    const art=mode==='art',k=topic.value,term=normalize(search.value),access=state.value;
    if(fresh)limit=batch(mode);
    query('#catalogSwitch').setAttribute('aria-pressed',String(!art));
    query('#artSwitch').setAttribute('aria-pressed',String(art));
    search.placeholder=art?'Find an illustration by name or filename':'Find a title, provider or ID';
    search.setAttribute('aria-label',art?'Filter illustrations by name or filename':'Filter cards');
    state.hidden=art;
    previous.hidden=!views[other()]?.focus;
    previous.textContent=art?'← Back to listings':'← Back to artwork';
    grid.className=art?'gallery-grid':'listing-grid';
    const current=snapshot(restored.focus);
    if(restored.y!=null)current.y=Math.max(0,Number(restored.y)||0);
    const options=save(current,push?'pushState':'replaceState');
    let total=0;
    if(art){
      const selected=illustrations.filter(([name,val])=>(!k||k===val.key)&&normalize(name+'.svg '+topicName(val.key)).includes(term));
      total=selected.length;
      grid.innerHTML=selected.slice(0,limit).map(([name,val])=>{
        const count=c(val.total)+' '+(archive?(val.total===1?'archived listing':'archived listings'):(val.total===1?'API':'APIs'));
        const label='<span class="art-crop"></span><span class="plate-label">'+esc(topicName(val.key))+' '+val.v+'<small>'+count+'</small></span>';
        const attrs='class="plate rc-'+name+'" id="scene-'+name+'"';
        return val.total?'<button type="button" '+attrs+' data-scene="'+name+'">'+label+'</button>':
          '<div '+attrs+' tabindex="-1">'+label+'</div>';
      }).join('');
    } else {
      const selected=rows.filter(({m,asset,words})=>(!scene||scene===asset)&&(!k||m.topic===k)&&(!term||term.split(' ').every(w=>words.includes(w)))&&
       accessMatches(m,access));
      total=selected.length;
      grid.innerHTML=selected.slice(0,limit).map(({m,asset})=>{
        options.set('focus','hit-s'+m.index);
        const link=home+'#'+new URLSearchParams({q:m.title,view:'s',id:m.index,libraryReturn:options.toString()});
        return '<section class="card-sample">'+
          '<div class="sample-id"><span>'+esc(m.id)+'</span><button id="art-'+m.index+'" type="button" data-art="'+asset+'" aria-label="'+asset+'.svg · See artwork for '+esc(m.id)+'">'+asset+'.svg</button></div>'+
          cardMarkup(m,link)+'</section>';
      }).join('');
    }
    const showing=Math.min(limit,total);
    const ignored=search.value&&!term?' · Enter letters or numbers to filter':'';
    query('#cardCount').textContent=(!art&&scene?scene+'.svg · ':'')+c(showing)+' of '+c(total)+(art?(total===1?' illustration':' illustrations'):total===1?' listing':' listings')+ignored;
    query('#resetBook').hidden=!(k||search.value||scene||access);
    if(!total)grid.innerHTML='<p>No matches. Clear the filters or try another topic.</p>';
    more.hidden=showing>=total;
  }
  function clear(){scene='';state.value='';search.value='';topic.value='';render();search.focus()}
  function switchTo(next,shortcut){
    if(next===mode)return;
    save(snapshot(shortcut?.id||''));
    let view=views[next]||{library:next,topic:topic.value};
    if(shortcut){
      const name=shortcut.dataset.art||shortcut.dataset.scene;
      view={library:next,topic:artwork.get(name).key,scene:shortcut.dataset.scene||'',
            focus:next==='art'?'scene-'+name:'catalogSwitch',y:0};
    }
    restore(view,true);
  }
  previous.onclick=()=>switchTo(other());
  query('#resetBook').onclick=clear;
  query('#artSwitch').onclick=()=>switchTo('art');
  query('#catalogSwitch').onclick=()=>switchTo('cards');
  search.oninput=()=>render();
  topic.onchange=()=>{scene='';render()};
  state.onchange=()=>render();
  more.onclick=()=>{
    const old=limit;limit+=batch(mode);render(false);
    const next=grid.children[old];
    (next?.matches('.plate')?next:next?.querySelector('a'))?.focus();
  };
  grid.onclick=e=>{
    const shortcut=e.target.closest('button[data-scene],button[data-art]');
    if(shortcut)return switchTo(shortcut.dataset.art?'art':'cards',shortcut);
    const link=e.target.closest('a.rc-next');
    if(!link)return;
    const view=snapshot(link.id);
    save(view);
    const options=params(view);
    if(views[other()])options.set('other',params(views[other()]));
    const route=new URLSearchParams(link.hash.slice(1));
    route.set('libraryReturn',options);
    link.hash=route;
  };
  function resume(entry){
    delete views.art;
    delete views.cards;
    if(entry?.views?.[entry.mode]){
      Object.assign(views,entry.views);
      restore(views[entry.mode]);
    } else {
      const otherView=Object.fromEntries(new URLSearchParams(initial.get('other')||''));
      if(['art','cards'].includes(otherView.library))views[otherView.library]=otherView;
      restore(Object.fromEntries(initial));
    }
  }
  window.addEventListener('popstate',event=>resume(event.state));
  resume(history.state);
}
