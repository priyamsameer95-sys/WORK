function showIntake(r){
  const e=t=>esc(String(t??''));
  const num=n=>n.toLocaleString('en-US',{maximumFractionDigits:8});
  const link=(url,label,action=url===r.source?'open_original_source':url===r.docs?'open_docs':'open_evidence')=>
    '<a data-ci-action="'+action+'" href="'+e(url)+'" target="_blank" rel="noopener noreferrer">'+e(label)+' <span aria-hidden="true">↗</span></a>';
  const list=(a,tag='ul')=>'<'+tag+'>'+a.map(x=>'<li dir="auto">'+e(x)+'</li>').join('')+'</'+tag+'>';
  const facts=(rows,cls='ciFields')=>'<dl class="'+cls+'">'+rows.filter(x=>x[1]!==undefined&&x[1]!==null&&x[1]!=='').map(([k,v])=>
      '<div><dt dir="auto">'+e(k)+'</dt><dd dir="auto">'+e(v)+'</dd></div>').join('')+'</dl>';
  const isAPI=r.kind==='api', chart=r.visual, isChart=chart.type!=='structure';
  const tabs=[['overview','First impression'],['request',isAPI?'First request':'File details'],['terms','Access & reuse'],['sources','Source evidence']];
  const hit=lookupCache?.atlas?.rows?.get((isAPI?'s':'d')+r.position)?.row;
  const evidence=hit?.id===r.id?hit:{};
  const origin=chart.source, points=chart.points||[];
  const citation=r.provider+'. '+r.title+'. '+r.source+' (checked '+r.checked+').';
  const chartHeader='<div class="ciRow"><h2 dir="auto">'+e(chart.title)+'</h2>'+
    (isChart?'<div class="ciToggle" role="group" aria-label="Example display"><button type="button" data-ci-action="view_chart" aria-pressed="true">Chart</button><button type="button" data-ci-action="view_chart_table" aria-pressed="false">Table</button></div>':'')+'</div>';
  const links=new Map();
  for(const a of [{label:'Source',url:r.source},{label:r.registryId && !r.docs.includes('openapi')?'Protocol documentation':'Documentation',url:r.docs},...r.evidence]){
    if(!links.has(a.url))links.set(a.url,a.label);
  }
  const table=isChart?'<table class="ciTable"><thead><tr><th scope="col">'+(chart.type==='line'?'Period':'Category')+'</th><th scope="col">'+e(chart.unit)+'</th></tr></thead><tbody>'+
    points.map(([a,b])=>'<tr><th scope="row" dir="auto">'+e(a)+'</th><td>'+num(b)+'</td></tr>').join('')+'</tbody></table>':'';
  const provider=evidence.originalPublisher||r.provider;
  const access=evidence.accessNote||r.access;
  const reuse=evidence.reuseNote||r.license||'Check provider terms';
  const metadata=[isAPI?'API':'Dataset',provider===r.title?r.country:provider,!isAPI?r.identifier:''].filter(Boolean).join(' · ');
  const sourceActions='<div class="flFoot">'+(isAPI?link(r.source,'Provider page'):'')+
    '<button type="button" data-copy="citation" data-ci-action="copy_citation">Copy citation</button></div>';
  const sourceDetails='<aside class="ci-record-source" aria-labelledby="intake-source-heading"><h2 id="intake-source-heading">Source details</h2>'+
    facts([['Provider',provider],['Coverage',r.country],['Identifier',r.identifier||r.id],
      ['Evidence',isChart?'Saved example':'Catalogue entry'],['Reuse',reuse]],'ci-record-facts')+sourceActions+
    '<details class="ci-record-fields"><summary>Access, coverage &amp; reuse</summary>'+
      facts([['Access',evidence.accessNote||r.access],['Coverage',evidence.coverageNote||'Observation period unconfirmed.'],
        ['Reuse',reuse]])+'</details>'+
    '<details class="ci-record-fields"><summary>More source actions</summary><div class="flFoot ciIntakeActions">'+
    '<button type="button" data-home-panel="report" aria-haspopup="dialog">Report a broken link</button></div></details></aside>';
  const sections={
    overview:'<div class="ci-record-evidence"><div class="ci-record-main"><div class="ciFigure">'+chartHeader+'<div id="intakePlot"></div>'+
      (isChart?'<div id="intakeTable" hidden>'+table+'</div>':'')+
      '<p class="ciNote">'+e(chart.note)+' '+link(origin,'View source')+'</p></div>'+
      '<details class="ci-record-fields ciUses"><summary>Use cases</summary>'+list(r.uses,'ol')+'</details>'+
      '<p class="ciCaution">'+e(r.caution)+'</p>'+
      (r.sample?.length?'<details class="ciExamples"><summary>Explore sample entries</summary>'+facts(r.sample)+'</details>':'')+
      '<div class="ciRow ciNext"><button type="button" data-next="request">'+(isAPI?'See the request':'Explore the fields')+' →</button>'+
      '<div class="ciShare"><a href="/directory/guides#build='+r.kind+':'+e(r.id)+'">Compare</a><button type="button" data-copy="listing" data-ci-action="share_listing" title="Copy this listing’s link">Share link</button></div></div>'+
      '<div class="ciShareStatus" role="status" aria-atomic="true"></div><input class="ciShareURL" type="url" readonly hidden aria-label="Listing link to copy"></div>'+sourceDetails+'</div>',
    request:'<div class="ciRow"><h2>'+(isAPI?'Example request':'Access the data')+'</h2><button type="button" data-copy="endpoint" data-ci-action="copy_request">Copy URL</button></div>'+
      '<div class="ciRequest"><b>'+e(r.method)+'</b><code>'+e(r.endpoint)+'</code></div>'+
      '<div class="ciRow ciDocs">'+link(r.docs,'Documentation','open_docs')+
      (r.layer?link(r.layer,'Open example layer','open_provider'):link(r.source,'Provider source'))+'</div>'+
      '<p class="ciNote">'+e(r.verification)+'</p>'+list(r.steps,'ol')+
      '<div class="ciColumns"><div><h2>Inputs</h2>'+list(r.inputs)+'</div><div><h2>Returned fields</h2>'+list(r.outputs)+'</div></div>'+
      '<div class="ciRow ciNext">'+link(r.docs,'Read documentation','open_docs')+'<button type="button" data-next="terms">Access & reuse →</button></div>',
    terms:'<h2>Access & reuse</h2>'+facts([['Access',r.access],['Price & limits',r.price],['License',r.license],['Check scope',r.verification],['Limitations',r.caution]])+
      '<div class="ciRow ciNext">'+link(r.source,'Open provider')+'<button type="button" data-next="sources">Source evidence →</button></div>',
    sources:'<h2>Source evidence</h2><div class="ciRefs">'+[...links].map(([url,label])=>'<div>'+link(url,label)+'<small>'+e(new URL(url).hostname)+'</small></div>').join('')+'</div>'+
      '<h2>Catalog metadata</h2>'+facts([['Identifier',r.identifier],['Common Indices ID',r.id],['Publisher',r.provider],['Topic',r.topic],['Geography',r.country],['Publisher type',r.ownerType],['Language',r.languages?.join(', ')],['Format',r.format],['Protocol',r.protocol],['Frequency',r.frequency],[r.registryId?'Catalog snapshot':'As of',r.asOf],['Checked',r.checked],['Evidence',r.verification],['Recheck',r.recovery],['Discovery credit',r.discovery]])+
      '<div class="ciRow ciNext"><a href="/intake/'+e(r.id)+'.json" data-ci-action="download_metadata" download>Download JSON ↓</a></div><p class="ciNote">'+e(citation)+'</p>'
  };
  detail.className='ciIntake';
  const plug='<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v5m8-5v5M6 8h12v4a6 6 0 0 1-12 0V8m6 10v1a3 3 0 0 1-3 3H7"/></svg>';
  const useAI='<a class="ci-record-ai" href="/agents?source='+encodeURIComponent(r.title)+'" data-use-ai data-ai-title="'+e(r.title)+
    '" data-ai-provider="'+e(provider)+'" data-ai-id="'+e(r.id)+'">'+plug+'Use with AI</a>';
  const action=isAPI?'<button type="button" class="run" data-next="request">Inspect request</button>':
    link(r.source,provider&&provider.length<=28?'Open at '+provider:'Open provider page').replace('<a ','<a class="run" ');
  detail.innerHTML='<div class="specSheet flSheet ci-record-edition"><div class="flMain">'+
    '<div class="specPath"><button class="back" type="button" data-act="back">← Back to results</button></div>'+
    '<button class="back ci-record-return" type="button" data-next="overview" hidden>← '+e(r.title)+'</button>'+
    '<header class="ci-record-hero" data-art-topic="'+e(r.topicKey||r.topic||'')+'"><p class="ci-record-meta">'+e(metadata)+'</p>'+
    '<h1 tabindex="-1" dir="auto">'+e(r.title)+'</h1><p dir="auto">'+e(r.summary)+'</p><p class="ci-record-restriction" dir="auto">'+e(access)+'</p>'+
    '<div class="guideAction flPrimary ci-record-actions">'+action+useAI+'</div></header>'+
    tabs.map(([k])=>'<section role="tabpanel" tabindex="0" id="ci-'+k+'" class="flPanel" aria-labelledby="ciTab-'+k+'">'+sections[k]+'</section>').join('')+
    '<div class="ci-record-sections"><div class="flMenu" role="tablist" aria-label="Listing sections">'+
    tabs.map(([k,label],i)=>'<button type="button" role="tab" id="ciTab-'+k+'" aria-controls="ci-'+k+'"><span aria-hidden="true">'+String(i+1).padStart(2,'0')+'</span>'+label+'</button>').join('')+
    '</div><select aria-label="Listing section" class="flSwitch">'+tabs.map(([k,label],i)=>'<option value="'+k+'">'+String(i+1).padStart(2,'0')+' '+label+'</option>').join('')+'</select></div></div></div>';
  detail.querySelector('.ciIntakeActions').prepend(copyRecordMCP(r.kind,r.id));
  const sheet=detail.querySelector('.ci-record-edition');
  const primary=detail.querySelector('.ci-record-actions');
  const sourceTools=detail.querySelector('.ci-record-source .flFoot');
  const cite=sourceTools.querySelector('[data-copy="citation"]');
  const back=detail.querySelector('.specPath');
  const backToRecord=detail.querySelector('.ci-record-return');
  const pick=detail.querySelector('.flSwitch');
  let requestOpener;
  function select(key,focus=false,opener=null){
    if(key==='request'&&opener)requestOpener=opener;
    for(const [s] of tabs){
      el('ciTab-'+s).setAttribute('aria-selected',String(s===key));
      el('ciTab-'+s).tabIndex=s===key?0:-1;
      el('ci-'+s).hidden=s!==key;
    }
    pick.value=key;
    const editing=key==='request';
    sheet.dataset.recordSection=key;
    primary.hidden=editing;
    back.hidden=editing;
    backToRecord.hidden=!editing;
    if(key==='sources')el('ci-sources').querySelector('.ciNext').prepend(cite);
    else sourceTools.append(cite);
    if(focus){
      if(key==='overview'&&opener===backToRecord&&requestOpener?.isConnected){
        requestOpener.focus();
        if(primary.contains(requestOpener))window.scrollTo(0,0);
        return;
      }
      const target=editing?backToRecord:key==='overview'?sheet.querySelector('h1'):el('ci-'+key);
      target.focus({preventScroll:true});
      if(editing||key==='overview')window.scrollTo(0,0);
      else target.scrollIntoView({block:'nearest'});
    }
  }
  pick.onchange=()=>select(pick.value,false,pick);
  tabs.forEach(([key],i)=>{
    const b=el('ciTab-'+key);
    b.onclick=()=>select(key,false,b);
    b.onkeydown=evt=>{
      const j={ArrowDown:i+1,ArrowRight:i+1,ArrowUp:i-1,ArrowLeft:i-1,Home:0,End:tabs.length-1}[evt.key];
      if(j===undefined)return;
      evt.preventDefault();
      const next=tabs[(j+tabs.length)%tabs.length][0],trigger=el('ciTab-'+next);
      select(next,false,trigger);trigger.focus();
    };
  });
  for(const b of detail.querySelectorAll('[data-next]'))b.onclick=()=>select(b.dataset.next,true,b);
  const shareStatus=detail.querySelector('.ciShareStatus'),shareURL=detail.querySelector('.ciShareURL');
  for(const b of detail.querySelectorAll('[data-copy]')){
    const old=b.textContent;
    let timer;
    b.onclick=async()=>{
      const share=b.dataset.copy==='listing';
      const slug=encodeURIComponent(r.id);
      const path='/record/'+r.kind+'/'+slug;
      const value=share?new URL(path,location.origin).href:
        b.dataset.copy==='endpoint'?r.endpoint:citation;
      clearTimeout(timer);
      if(share){shareStatus.textContent='';shareURL.hidden=true;}
      try{
        await navigator.clipboard.writeText(value);
        if(share)shareStatus.textContent='Listing link copied.';
        else b.textContent='Copied';
        if(b.dataset.copy==='citation') b.dispatchEvent(new CustomEvent('ci:citation-copied',{bubbles:true}));
      }catch{
        if(share){
          shareStatus.textContent='Clipboard unavailable. Copy the link below.';
          shareURL.value=value;shareURL.hidden=false;
          shareURL.focus();shareURL.select();
          return;
        }
        b.textContent='Copy unavailable';
      }
      timer=setTimeout(()=>{if(share)shareStatus.textContent='';else b.textContent=old;},2400);
    };
  }
  select(new URLSearchParams(location.hash.slice(1)).get('section')==='request'?'request':'overview');
  const plot=el('intakePlot');
  if(!isChart){
    plot.className='ciMap';
    plot.innerHTML='<div class="ciRoot">'+resultIcon('data')+e(r.protocol)+'</div>'+facts(chart.items);
    return;
  }
  const buttons=[...detail.querySelectorAll('.ciToggle button')];
  buttons.forEach((b,i)=>b.onclick=()=>{
    plot.hidden=!!i;el('intakeTable').hidden=!i;
    buttons.forEach((n,j)=>n.setAttribute('aria-pressed',String(j===i)));
  });
  const ys=points.map(p=>p[1]), high=Math.max(...ys),low=Math.min(...ys);
  if(chart.type==='bar'){
    plot.style.setProperty("--valueSize",Math.max(4,...ys.map(v=>num(v).length+1))+"ch");
    const max=Math.max(0,high),min=Math.min(0,low),scale=100/(max-min||1);
    plot.innerHTML='<div class="ciUnit">'+e(chart.unit)+'</div>'+points.map(([label,v])=>
      '<div class="ciBar"><span dir="auto" title="'+e(label)+'">'+e(label)+'</span><div><i style="left:'+((Math.min(0,v)-min)*scale)+'%;width:'+Math.abs(v*scale)+'%"></i></div><b>'+num(v)+'</b></div>').join('');
    return;
  }
  const min=low===high?low-1:low,max=low===high?high+1:high;
  const x=i=>i*100/(points.length-1),y=v=>100-((v-min)/(max-min))*100;
  const coords=points.map((p,i)=>x(i)+','+y(p[1])).join(' ');
  plot.innerHTML='<div class="ciRead" aria-live="polite"></div><div class="ciLine">'+
    '<div class="ciScale">'+[max,(max+min)/2,min].map(v=>'<small>'+num(v)+'</small>').join('')+'</div>'+
    '<div class="ciGraph"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'+
    '<polygon fill="#edf3fe" points="0,100 '+coords+' 100,100"/><polyline fill="none" vector-effect="non-scaling-stroke" stroke="#1035a6" stroke-width="2.4" points="'+coords+'"/></svg>'+
    points.map(([label,v],i)=>'<button type="button" class="ciPoint" aria-label="'+e(label+' · '+num(v)+' '+chart.unit)+'" style="left:'+x(i)+'%;top:'+y(v)+'%"></button>').join('')+
    '<div class="ciScaleX"><span>'+e(points[0][0])+'</span><span>'+e(points.at(-1)[0])+'</span></div></div></div>';
  const dots=[...plot.querySelectorAll('.ciPoint')];
  function highlight(i){
    dots.forEach((dot,j)=>dot.setAttribute('aria-pressed',String(i===j)));
    plot.querySelector('.ciRead').innerHTML='<strong>'+num(points[i][1])+'</strong> '+e(chart.unit)+' <span>·</span> '+e(points[i][0]);
  }
  dots.forEach((dot,i)=>dot.onclick=dot.onfocus=dot.onpointerenter=()=>highlight(i));
  highlight(points.length-1);
}
