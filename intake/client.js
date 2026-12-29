// Released positions stay fixed. Intake rows have their own compact index and
// fetch full record evidence from the catalog only on demand.
const intake=(()=>{
  const lists={s:[],d:[]}, starts={s:0,d:0};
  const row=(kind,index)=>lists[kind]?.[index-starts[kind]];
  const collection=text=>['new sources','recovered sources'].includes(normalize(text));
  const get=async name=>{
    const response=await fetch('/intake/'+name+'.json');
    if(!response.ok)throw Error('Missing record evidence');
    return response.json();
  };
  function auth(r){
    if(/^No API key/i.test(r.access)||/^(Public sample returned|No token required|No registration or subscription)/i.test(r.access))return 'No API key required';
    if(/^Public (file|ZIP|download)/i.test(r.access))return 'Open access';
    if(/(API|Developer) key required/i.test(r.access))return 'API key required';
    if(/Keyless catalogue|Public GovInfo directory/.test(r.access))return 'Keyless index';
    if(/approval required/.test(r.access))return 'Account required';
    return r.access;
  }
  async function install(){
    starts.s=head.length;starts.d=stats.datasets;
    let additions;
    try {
      additions=await get('summary');
      const next={...starts};
      if(!Array.isArray(additions)||!additions.every(r=>r.index===next[r.kind==='api'?'s':'d']++))
        throw Error('Incompatible listing positions');
    }catch{
      // A temporary failure to load the new batch must not disable the base catalog.
      return;
    }
    for(const r of additions){
      const kind=r.kind==='api'?'s':'d';
      if(r.index!==starts[kind]+lists[kind].length)throw Error('Intake position mismatch');
      r.normal=normalize(r.title);
      r.words=normalize([r.title,r.provider,r.country,r.id,r.identifier,r.topic,r.protocol,r.summary,r.format,r.keywords].join(' '));
      lists[kind].push(r);
      if(kind==='s'){
        byID.set(r.id,r.index);
        head.push([r.id,r.title,r.provider,r.country,auth(r),r.format,r.summary]);
        additionalServices.push({});
        cardIndex.api[r.id]=[r.topicKey,1,r.title,r.provider,r.country,r.summary,auth(r),r.format,'provider',0];
      }
    }
    stats.services=head.length;stats.datasets+=lists.d.length;
    const labels=new Uint8Array(stats.datasets);
    labels.set(datasetSkin);
    for(const r of lists.d)labels[r.index]=topicKeys.indexOf(r.topicKey)*4;
    datasetSkin=labels;
  }
  function fill(f){
    const code=(k,v)=>f.values[k].includes(v)?f.values[k].indexOf(v):f.values[k].push(v)-1;
    for(const kind of ['s','d']){
      const table=f[kind],countries=new Uint16Array(table.topic.length);
      countries.set(table.country);table.country=countries;
      table.otherFormats ||= new Map();
      for(const r of lists[kind]){
        const i=r.index;
        table.country[i]=code('country',r.country);
        table.topic[i]=topicKeys.indexOf(r.topicKey);
        table.access[i]=code('access',accessGroup(auth(r)));
        const formats=[...new Set(reportedFormats(r.format).filter(s=>s!=='Other format').map(s=>code('type',s)))];
        table.type[i]=formats[0]??code('type',listingType(r.format));
        if(formats.length>1 && table.formats){
          const types=table.formats,offset=i-types.offset;
          if(offset>=types.codes.length){
            const expanded=new Uint16Array(stats.datasets-types.offset);
            expanded.set(types.codes);
            expanded.fill(types.groups.push([])-1,types.codes.length);
            types.codes=expanded;
          }
          types.codes[offset]=types.groups.push(formats)-1;
        }else if(formats.length>1)table.otherFormats.set(i,formats);
      }
    }
  }
  function merge(kind,ids,raw,flags){
    const text=normalize(raw);
    if(collection(text))return Uint32Array.from(lists[kind].filter(r=>text==='new sources'||r.recovery),r=>r.index);
    const query=text.split(' ').filter(w=>w&&!['a','the','of','for','in','and','api','apis','dataset','datasets','key','without','no'].includes(w));
    if(!query.length)return ids;
    const exact=[],matched=[];
    for(const r of lists[kind]){
      if((flags&1)&&!['Keyless index','No API key required','Open access'].includes(auth(r)))continue;
      if(text===normalize(r.id)||text===normalize(r.identifier)||text===r.normal){exact.push(r.index);continue;}
      if(query.every(word=>r.words.includes(word))){
        (query.every(w=>r.normal.includes(w))?exact:matched).push(r.index);
      }
    }
    if(!exact.length&&!matched.length)return ids;
    const newHits=new Set([...exact,...matched]);
    const release=ids.filter(i=>!newHits.has(i));
    const result=new Uint32Array(release.length+newHits.size);
    result.set(exact);result.set(release,exact.length);result.set(matched,exact.length+release.length);
    return result;
  }
  function model(kind,id){
    const r=row(kind,id);
    return {id:r.id,index:id,type:kind,topic:r.topicKey,variant:1,title:r.title,by:r.provider,
      region:r.country,summary:r.summary,access:auth(r),info:r.format,icon:kind==='s'?'provider':'dataset',live:false};
  }
  function dataset(id){
    const r=row('d',id);
    return {family:'dataset',service:r.title,area:r.country,originName:r.provider,publisher:r.provider,
      access:auth(r),format:r.format,extension:true,key:'intake',code:r.id,raw:[],route_role:r.format};
  }
  async function open(kind,id,v){
    const match=row(kind,id), record=await get(match.id);
    if(v!==routeVersion)return;
    if(record.id!==match.id||record.status!=='ready')throw Error('Record mismatch');
    showIntake(record);labelBack();
    document.title=record.title+' · '+productTitle;
    detail.querySelector('h1').focus({preventScroll:true});
  }
  return {install,fill,merge,model,row,open,collection,dataset};
})();

function showIntake(r){
  const e=t=>esc(String(t??''));
  const num=n=>n.toLocaleString('en-US',{maximumFractionDigits:8});
  const link=(url,label,action=url===r.source?'open_original_source':url===r.docs?'open_docs':'open_evidence')=>
    '<a data-ci-action="'+action+'" href="'+e(url)+'" target="_blank" rel="noopener noreferrer">'+e(label)+' <span aria-hidden="true">↗</span></a>';
  const list=(a,tag='ul')=>'<'+tag+'>'+a.map(x=>'<li dir="auto">'+e(x)+'</li>').join('')+'</'+tag+'>';
  const facts=rows=>'<dl class="ciFields">'+rows.filter(x=>x[1]!==undefined&&x[1]!==null&&x[1]!=='').map(([k,v])=>
      '<div><dt dir="auto">'+e(k)+'</dt><dd dir="auto">'+e(v)+'</dd></div>').join('')+'</dl>';
  const isAPI=r.kind==='api', chart=r.visual, isChart=chart.type!=='structure';
  const tabs=[['overview','First impression'],['request',isAPI?'First request':'File details'],['terms','Access & reuse'],['sources','Source evidence']];
  const info=[['Provider',r.provider],['Coverage',r.country],['Format',r.format],[r.frequency?'Frequency':'Last check',r.frequency||r.checked]];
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
  const sections={
    overview:'<div class="ciColumns"><div class="ciFigure">'+chartHeader+'<div id="intakePlot"></div>'+
      (isChart?'<div id="intakeTable" hidden>'+table+'</div>':'')+
      '<p class="ciNote">'+e(chart.note)+' '+link(origin,'View source')+'</p></div>'+
      '<section class="ciUses"><h2>Use cases</h2>'+list(r.uses,'ol')+'</section></div>'+
      '<p class="ciCaution">'+e(r.caution)+'</p>'+
      (r.sample?.length?'<details class="ciExamples"><summary>Explore sample entries</summary>'+facts(r.sample)+'</details>':'')+
      '<div class="ciRow ciNext"><button type="button" data-next="request">'+(isAPI?'See the request':'Explore the fields')+' →</button>'+
      '<div class="ciShare">'+link(r.source,'Open source')+'<button type="button" data-copy="listing" data-ci-action="share_listing" title="Copy this listing’s link">Share link</button></div></div>'+
      '<div class="ciShareStatus" role="status" aria-atomic="true"></div><input class="ciShareURL" type="url" readonly hidden aria-label="Listing link to copy">',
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
      '<div class="ciRow ciNext"><button type="button" data-copy="citation" data-ci-action="copy_citation">Copy citation</button><a href="/intake/'+e(r.id)+'.json" data-ci-action="download_metadata" download>Download JSON ↓</a></div><p class="ciNote">'+e(citation)+'</p>'
  };
  detail.className='ciIntake';
  detail.innerHTML='<div class="specSheet flSheet"><aside class="flNav"><div class="specPath"><button class="back" type="button" data-act="back">← Back to results</button></div>'+
    '<div class="flMenu" role="tablist" aria-label="Listing sections">'+tabs.map(([k,label],i)=>'<button type="button" role="tab" id="ciTab-'+k+'" aria-controls="ci-'+k+'"><span>0'+(i+1)+'</span>'+label+'</button>').join('')+
    '</div><select aria-label="Listing section" class="flSwitch">'+tabs.map(([k,label])=>'<option value="'+k+'">'+label+'</option>').join('')+'</select></aside>'+
    '<div class="flMain"><div class="flContext">'+resultIcon(isAPI?'data':'dataset')+(isAPI?'API':'Dataset')+' <span>/</span> '+e(r.topic)+' <span>·</span> '+e(r.protocol)+'</div>'+
    '<header class="specTitle"><div><h1 tabindex="-1" dir="auto">'+e(r.title)+'</h1><p dir="auto">'+e(r.summary)+'</p></div>'+
    '<div class="guideAction flPrimary"><button type="button" class="run" data-next="request">'+(isAPI?'View request':'View fields')+' '+resultIcon('arrow')+'</button></div></header>'+
    '<div class="ciInfo">'+info.map(([a,b])=>'<div><span>'+a+'</span><strong dir="auto">'+e(b)+'</strong></div>').join('')+'</div>'+
    tabs.map(([k])=>'<section role="tabpanel" tabindex="0" id="ci-'+k+'" class="flPanel" aria-labelledby="ciTab-'+k+'">'+sections[k]+'</section>').join('')+'</div></div>';
  const pick=detail.querySelector('.flSwitch');
  function select(key,focus=false){
    for(const [s] of tabs){
      el('ciTab-'+s).setAttribute('aria-selected',String(s===key));
      el('ciTab-'+s).tabIndex=s===key?0:-1;
      el('ci-'+s).hidden=s!==key;
    }
    pick.value=key;
    const primary=detail.querySelector('.flPrimary .run');
    primary.dataset.next=key==='request'?'overview':'request';
    primary.innerHTML=(key==='request'?'View example':isAPI?'View request':'View fields')+' '+resultIcon('arrow');
    if(focus){
      el('ci-'+key).focus({preventScroll:true});
      el('ci-'+key).scrollIntoView({block:'nearest'});
    }
  }
  pick.onchange=()=>select(pick.value);
  tabs.forEach(([key],i)=>{
    const b=el('ciTab-'+key);
    b.onclick=()=>select(key);
    b.onkeydown=evt=>{
      const j={ArrowDown:i+1,ArrowRight:i+1,ArrowUp:i-1,ArrowLeft:i-1,Home:0,End:tabs.length-1}[evt.key];
      if(j===undefined)return;
      evt.preventDefault();
      const next=tabs[(j+tabs.length)%tabs.length][0];select(next);el('ciTab-'+next).focus();
    };
  });
  for(const b of detail.querySelectorAll('[data-next]'))b.onclick=()=>select(b.dataset.next,true);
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
  select('overview');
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
