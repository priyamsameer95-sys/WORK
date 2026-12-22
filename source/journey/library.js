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
    const m=modelForApi([id],i,localServer);
    return {m,asset:safeScene(m.topic,m.variant),words:normalize([id,m.title,m.by,m.region,m.summary,m.access,m.info,topicName(m.topic)].join(' '))};
  }).filter(r=>typeof hiddenAPIs==='undefined'||archive===hiddenAPIs.has(r.m.index));
  const artwork=new Map();
  for(const key of topicKeys)for(const v of [1,2,3,4])artwork.set(safeScene(key,v),{key,v,total:0});
  for(const {asset} of rows)artwork.get(asset).total++;
  const topics=[...topicKeys].sort((a,b)=>topicName(a).localeCompare(topicName(b)));
  const illustrations=[...artwork.entries()].sort(([,a],[,b])=>topicName(a.key).localeCompare(topicName(b.key))||a.v-b.v);
  const initial=new URLSearchParams(location.search);
  const startTopic=initial.get('topic');
  let mode=initial.get('library')==='art'?'art':'cards';
  let scene=artwork.has(initial.get('scene'))?initial.get('scene'):'',limit=12;
  const query=(s)=>root.querySelector(s);
  root.innerHTML='<header class="book-head"><div><h1>'+(archive?'Archived references':'Card library')+'</h1><p>'+c(rows.length)+(archive?' references · ':' APIs · ')+topics.length+' topics · '+artwork.size+' illustrations</p></div>'+
    '<a href="'+esc(home)+'">Back to search '+resultIcon('arrow')+'</a></header>'+
    '<div class="library-controls"><div class="pair" role="group" aria-label="View"><button id="catalogSwitch">Listings</button><button id="artSwitch">Artwork</button></div>'+
    '<input type="search" id="cardQuery" autocomplete="off" aria-label="Filter cards" placeholder="Find a title, provider or ID">'+
    '<select id="cardTopic" aria-label="Topic"><option value="">All topics</option>'+topics.map(k=>'<option value="'+esc(k)+'">'+esc(topicName(k))+'</option>').join('')+'</select>'+
    '<select id="cardState" aria-label="Access"><option value="">All access types</option><option value="live">Prepared requests</option>'+ 
    (localServer?'<option value="editable">Editable inputs</option><option value="fixed">Fixed requests</option><option value="manual">Bring a URL</option>':'')+
    '<option value="docs">'+(localServer?'Provider only':'No prepared request')+'</option><option value="anonymous">No API key</option><option value="key">Key required</option></select></div>'+
    '<div class="book-count"><span id="cardCount" role="status"></span><button id="resetBook" type="button">Clear filters</button></div>'+
    '<div id="bookGrid"></div><button id="showBook" type="button" class="more">Show more</button>';
  if(archive)root.querySelector('.book-head').insertAdjacentHTML('afterend','<p class="archiveNote">These records are kept for old links. They are excluded from current results. <a href="?library=cards">Return to current listings</a></p>');
  const search=query('#cardQuery'),topic=query('#cardTopic'),state=query('#cardState'),grid=query('#bookGrid'),more=query('#showBook');
  if(topicKeys.includes(startTopic))topic.value=startTopic;
  search.value=initial.get('find')||'';
  if(initial.get('access'))state.value=initial.get('access');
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
    const editable=group.some(p=>p.fields.length)||new Set(group.map(p=>p.label).filter(Boolean)).size>1;
    return access==='editable'?editable:access==='fixed'&&!editable;
  }
  function render(fresh=true){
    const art=mode==='art',k=topic.value,term=normalize(search.value),access=state.value;
    if(fresh)limit=art?24:12;
    query('#catalogSwitch').setAttribute('aria-pressed',String(!art));
    query('#artSwitch').setAttribute('aria-pressed',String(art));
    search.placeholder=art?'Filter illustrations':'Find a title, provider or ID';
    search.setAttribute('aria-label',art?'Filter illustrations':'Filter cards');
    state.hidden=art;
    grid.className=art?'gallery-grid':'listing-grid';
    const options=new URLSearchParams({library:mode});
    if(archive)options.set('archive','1');
    if(k)options.set('topic',k);
    if(search.value)options.set('find',search.value);
    if(scene)options.set('scene',scene);
    if(access&&!art)options.set('access',access);
    if(location.protocol!=='file:')history.replaceState(null,'','?'+options.toString());
    let total=0;
    if(art){
      const selected=illustrations.filter(([name,val])=>(!k||k===val.key)&&normalize(name+' '+topicName(val.key)).includes(term));
      total=selected.length;
      grid.innerHTML=selected.slice(0,limit).map(([name,val])=>
        '<button type="button" class="plate rc-'+name+'" data-scene="'+name+'"><span class="art-crop"></span><span class="plate-label">'+esc(topicName(val.key))+' '+val.v+'<small>'+c(val.total)+' '+(val.total===1?'API':'APIs')+'</small></span></button>').join('');
    } else {
      const selected=rows.filter(({m,asset,words})=>(!scene||scene===asset)&&(!k||m.topic===k)&&(!term||term.split(' ').every(w=>words.includes(w)))&&
       accessMatches(m,access));
      total=selected.length;
      grid.innerHTML=selected.slice(0,limit).map(({m,asset})=>'<section class="card-sample">'+
        '<div class="sample-id"><span>'+esc(m.id)+'</span><button type="button" data-art="'+asset+'" aria-label="See artwork for '+esc(m.id)+'">'+asset+'.svg</button></div>'+
        cardMarkup(m, home+'#'+new URLSearchParams({q:m.title,view:'s',id:m.index,libraryReturn:options.toString()}).toString())+'</section>').join('');
    }
    const showing=Math.min(limit,total);
    query('#cardCount').textContent=(!art&&scene?scene+'.svg · ':'')+c(showing)+' of '+c(total)+(art?' illustrations':total===1?' listing':' listings');
    query('#resetBook').hidden=!(k||term||scene||access);
    if(!total)grid.innerHTML='<p>No matches. Clear the filters or try another topic.</p>';
    more.hidden=showing>=total;
  }
  const filters={};
  function clear(){scene='';state.value='';search.value='';topic.value='';render();search.focus()}
  function switchTo(next){
    if(next===mode)return;
    filters[mode]={find:search.value,access:state.value,topic:topic.value,scene};
    mode=next;
    const saved=filters[next]||{};
    scene=saved.scene||'';search.value=saved.find||'';
    state.value=saved.access||'';topic.value=saved.topic??topic.value;
    render();
  }
  query('#resetBook').onclick=clear;
  query('#artSwitch').onclick=()=>switchTo('art');
  query('#catalogSwitch').onclick=()=>switchTo('cards');
  search.oninput=()=>render();
  topic.onchange=()=>{scene='';render()};
  state.onchange=()=>render();
  more.onclick=()=>{const old=limit;limit+=mode==='art'?24:12;render(false);const next=grid.children[old];(next?.matches('button')?next:next?.querySelector('a'))?.focus({preventScroll:true})};
  grid.onclick=e=>{
    const selected=e.target.closest('button[data-scene],button[data-art]');
    if(!selected)return;
    const name=selected.dataset.art||selected.dataset.scene;
    topic.value=artwork.get(name).key;
    scene=selected.dataset.scene||'';
    mode=scene?'cards':'art';search.value='';state.value='';
    render();window.scrollTo(0,0);
    if(mode==='art')query('button[data-scene="'+name+'"]')?.focus({preventScroll:true});
    else query('#catalogSwitch').focus({preventScroll:true});
  };
  render();
}
