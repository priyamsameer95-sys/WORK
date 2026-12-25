// Short aliases augment the Rust index without re-numbering its rows.
function publicQuery(raw){
  const t=normalize(raw);
  return t==='public sources'||/^(?:in|eu|no|fi|se|dk) \d{3}$/.test(t);
}
function publicHits(r,term){
  const text=normalize([r.title,r.provider,r.aliases,r.country,r.summary,r.topic,r.providerNote?.title,...r.operations.flatMap(op=>op.inputs.map(x=>x[0])),...r.concepts.map(v=>v[0])].join(' '));
  const words=term.split(' ').filter(t=>!['the','for','in','api','apis','of','and','data'].includes(t));
  if(publicQuery(term))return term==='public sources'||term===normalize(r.key);
  if(term===normalize(r.title))return true;
  return words.length>0&&words.every(w=>(' '+text+' ').includes(' '+w+' '));
}
function publicMatches(ids,term,flags){
  if(!term||!extension.publicItems)return ids;
  ids=ids.filter(i=>!hiddenAPIs.has(i)&&(!(flags&1)||!extension.publicItems[head[i][0]]||cardIndex.api[head[i][0]][6]==='No API key required'));
  const top=[],rest=[];
  for(const r of Object.values(extension.publicItems)){
    if((!r.existing&&r.kind!=='api')||(flags&1&&r.access!=='No API key required'))continue;
    const i=byID.get(r.id);
    if(i===undefined||hiddenAPIs.has(i)||!publicHits(r,term))continue;
    if(publicQuery(term)||term===normalize(r.title)||term===normalize(r.provider)||r.aliases.split('|').some(w=>normalize(w)===term))top.push(i);
    else rest.push(i);
  }
  if(publicQuery(term))return Uint32Array.from(top);
  if(!top.length&&!rest.length)return ids;
  return Uint32Array.from(new Set([...top,...ids,...rest]));
}
function publicData(raw,exact=false){
  const t=normalize(raw), ids=[];
  extension.groups.forEach(([end,key])=>{
    if(key!=='public')return;
    const r=Object.values(extension.publicItems).find(r=>r.datasetPosition===end-1);
    if(r&&(exact?[r.title,...r.aliases.split('|')].some(v=>v&&normalize(v)===t):publicHits(r,t)))ids.push(end-1);
  });
  return Uint32Array.from(ids);
}
function publicGuides(raw,s){
  if(!raw||s.tab!=='all'||s.try||s.type||s.access||s.guides||!extension.publicItems)return '';
  const query=prepare(raw);
  if(!query.term||query.flags&1)return '';
  const guides=Object.values(extension.publicItems).filter(r=>r.kind!=='api'&&r.kind!=='dataset'&&!r.existing&&
    (!s.country||s.country===r.country)&&(!s.topic||s.topic===topicName(r.topic))&&publicHits(r,query.term));
  if(!guides.length)return '';
  const rows=guides.map(r=>{
    const kind={portal:'Provider portal',restricted:'Restricted access',unresolved:'Endpoint unconfirmed'}[r.kind];
    return '<details class="psSource" data-source="'+esc(r.id)+'"><summary><span>'+esc(r.title)+'</span><small>'+esc(kind)+'</small></summary>'+
      '<p>'+esc(r.summary)+'</p><dl>'+r.concepts.map(([goal,how])=>'<div><dt>'+esc(goal)+'</dt><dd>'+esc(how)+'</dd></div>').join('')+'</dl>'+
      '<p>'+esc(r.note||r.access)+'</p>'+out(r.url,r.provider)+(r.extra&&r.extra!==r.url?' · '+out(r.extra,'Additional source'):'')+providerNotes(r)+'</details>';
  }).join('');
  return '<details class="psGuides"'+(guides.length<=2?' open':'')+'><summary>'+guides.length+
    (guides.length===1?' provider guide':' provider guides')+' · No public API demo</summary>'+rows+'</details>';
}


function providerNotes(r){
  const n=r.providerNote;
  if(!n)return '';
  const heading=n.contract==='unconfirmed'?'Catalog guidance · Request unverified':
    n.status==='protocol'?'Shared protocol guide':n.status==='documentation'?'Documentation notes':'Provider guidance';
  return '<div class="psNotes"><h3>'+esc(heading)+'</h3><ul>'+
    n.facts.map(s=>'<li>'+esc(s)+'</li>').join('')+'</ul>'+
    '<p>'+esc(n.limitation)+'</p><div>'+out(n.source,n.title)+
    (n.versionSource?' · '+out(n.versionSource,'Version changes'):'')+
    '</div><small>Reviewed '+esc(n.checked)+'</small></div>';
}
