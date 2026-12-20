'use strict';
const physName = 'Groundwater temperature and turbidity in India';
const pageName = r => r.service_id === 'water-004' ? physName : cardIndex.api[r.service_id]?.[2] || r.service;
let view, currentVariant=0;
function cancelTrial(){
  if(view?.controller){view.controller.abort();view.controller=null;}
}
const foldIcon = () => svg('down');
function mountView(r,sources){
  cancelTrial();
  const archived=id=>plans[id]?.length && plans[id].every(x=>examples[x.url]);
  let options=(cardLive||archived(r.service_id)) && cardIndex.api[r.service_id]?.[9] ? (plans[r.service_id] || []) : [];
  // A linked dataset may reuse only a byte-for-byte reviewed URL and preset index.
  let provider=r.service_id;
  if(r.family==='dataset' && r.access==='No key' && r.key?.startsWith('sat-')){
    for(const api of r.linked||[]){
      const id=head[api][0];
      const ix=plans[id]?.findIndex(v=>v.url===r.url);
      if((cardLive||archived(id)) && cardIndex.api[id]?.[9] && ix>=0){
        provider=id;
        const allowed=new Set([r.url,...r.resources.map(ref=>ref.url)]);
        options=plans[id].map((opt,preset)=>({...opt,preset})).filter(opt=>allowed.has(opt.url));
        if(options.length===1)options[0].label='';
        break;
      }
    }
  }
  const term=prepare(active).term;
  let i=options.findIndex(opt=>opt.label && term.includes(normalize(opt.label.split(' · ')[0])));
  if(r.service_id==='sat-ornl' && /evapotranspiration|mod16|water loss/.test(term))i=3;
  if(r.service_id==='api-0136' && /optical|sentinel ?2|cloud/.test(term))i=1;
  if(provider==='sat-ornl' && /january|cloudy/.test(term) && options[1])i=1;
  const point=history.state?.preset;
  if(Number.isInteger(point)&&options[point])i=point;
  currentVariant=undefined;
  view={r,sources,provider,options,i:Math.max(0,i),response:null,raw:false,lang:'JavaScript',controller:null};
  drawView();
}
function endpoint(target,url,method){
  if(!url)return;
  target.innerHTML='<span class="verb">'+esc(method)+'</span><details class="endpointText"><summary><code>'+esc(url)+'</code>'+foldIcon()+'</summary><pre>'+esc(url)+'</pre></details>'+
    action('copy','Copy URL','endpointCopy');
  target.querySelector('summary').setAttribute('aria-label','Show full request URL');
}
function drawView(){
  const {r,sources,options}=view;
  detail.classList.add('guide-page');
  renderDetail(r,sources,currentVariant);
  const trial=options.length>0, dataset=r.family==='dataset', id=r.service_id;
  const item=cardIndex.api[id], info=dataset?modelForDataset(r,r.datasetID):modelForApi(head[byID.get(id)],byID.get(id),trial);
  const label=info.access, directory=info.info==='Directory link', docURL=r.docs_url||r.source_url;
  const docs=docURL?.includes('github.com/public-apis/public-apis')?'Directory':dataset&&!r.url?'Source':'Provider docs';
  const parts=new Map([...detail.querySelectorAll(':scope > section')].map(s=>[s.id,s]));
  const notes=detail.querySelector('.advice');
  const publisher=info.by, title=pageName(r);
  let desc=id==='water-004'?'Annual readings by monitoring station and district. Turbidity measures how cloudy the water is.':r.data;
  if(id==='sat-ornl')desc='Look up a point on Earth. Try 16-day vegetation readings near Patna or eight-day water loss estimates for Bihar.';
  const bar=document.createElement('div');
  bar.className='above';
  bar.innerHTML=action('back',history.state?.nested?'← Back':active?'← Back to results':'← Search','back')+out(docURL,docs);
  detail.replaceChildren(bar);
  const intro=document.createElement('header');
  intro.className='identity rc-'+safeScene(info.topic,info.variant);
  const metaInfo=[label,info.region!==publisher&&id!=='water-004'?info.region:'',dataset?r.code:(/^(JSON|GeoJSON|CSV|XML|SDMX|SOAP XML|CKAN JSON)$/.test(info.info)?info.info:'')].filter(Boolean);
  intro.innerHTML='<div class="byline">'+resultIcon(dataset?'dataset':info.icon)+esc(publisher===title?topicName(info.topic)+' API':publisher)+
    (dataset?' · Dataset':'')+'</div><h1>'+clean(title)+'</h1>'+
    (desc&&desc!==title?'<p>'+clean(desc)+'</p>':'')+
    '<div class="identityLine">'+resultIcon(label.startsWith('No API key')?'unlocked':/key|required/i.test(label)?'key':'info')+
    metaInfo.map(v=>'<span>'+esc(v)+'</span>').join('')+'</div>';
  detail.append(intro);
  if(trial){
    const area=document.createElement('section');
    area.className='trial';area.id='trial';
    detail.append(area);createTrial(area);
  }else{
    const help=document.createElement('section');
    help.className='accessPath';
    const unavailable=['Failed check','HTTP 401','HTTP 429','Side effect','Auth conflict','Protected','Restricted or paid'].includes(r.review);
    const secure=/key|oauth|token|participat|register|partner|registration|login|authori|header|account/i.test(r.access||'')&&!/^No key( for index)?$/i.test(r.access);
    const example=r.variants?.[currentVariant??el('variant')?.selectedIndex??0]?.url||simpleUrl(r);
    const valid=example&&r.method&&!['No confirmed call','Listing only'].includes(r.review)&&!['Provider link','Listing only','Discovery only'].includes(r.route_role);
    const csv=r.format==='CSV', metadata=r.access==='No key for index'||/metadata|scene catalog/i.test(r.route_role||'');
    const mosdac=id==='api-0071';
    const direct=!(testerGaps[id]&&testerGaps[id]!=='manual')&&!unavailable&&valid&&r.method==='GET'&&href(example)&&!/[{}]/.test(example)&&
      (r.access==='No key'||r.access==='No key for index')&&!r.headers?.length&&!Object.keys(r.headers||{}).length;
    let heading=unavailable?'Check availability':directory?'Find the original source':secure?'Get access':csv?'Download the data':
      metadata?'Find a file':dataset?'Get the dataset':r.op_count?'Explore the API':valid?'Use this request':'Start with the provider';
    let why=unavailable?'The last check flagged this route. Confirm availability with the provider before using it.':
      directory?'The community directory links to the original provider. Check access and documentation there.':
      id==='community-6'?'ONDC requires network participation. Start with the onboarding guide.':
      secure?'Follow the provider’s sign-up process. Keep credentials on your own server.':
      r.access==='No key for index'?'You can search file metadata anonymously. Downloads require approved credentials.':
      csv?'The provider publishes this file in CSV format. Open it in a spreadsheet or use the URL in your project.':
      metadata?'The response describes available files. The provider sets access rules for the files themselves.':
      !cardLive&&item?.[9]?'Open the example at the provider or start the local preview to test it here.':
      r.key==='sat-worldcover'?'Choose a 2021 map tile from ESA. The layer describes land cover at that time.':
      !valid&&!r.op_count?'Follow the source link for the latest access instructions. This listing has no confirmed request.':
      direct?'Open this read-only example at the provider or copy its URL for your project.':'Check the request format and access requirements before calling the provider.';
    const gap=dataset?null:testerGaps[id];
    if(gap&&gap!=='manual'){why=gap;heading=label==='Check access'?'Check access':'Use the provider’s site';}
    if(mosdac){
      heading='Find INSAT files';
      why='Select a dataset below to see its file record. Use the MOSDAC guide to request download access.';
    }
    const target=secure&&r.signup_url?r.signup_url:direct?example:docURL;
    const cta=secure&&r.signup_url?'Get access':direct?(csv?'Download CSV':metadata?'View metadata':'Open request'):directory?'Open directory':dataset?'View dataset at source':secure?'Access instructions':'Open documentation';
    help.innerHTML='<h2>'+heading+'</h2>'+para(why)+'<div class="sub">'+out(target,cta)+
      (r.op_count?action('see-ops','View endpoints'):'')+'</div>';
    detail.append(help);
    if(cardLive&&gap==='manual')manualTrial(help);
    if(valid&&!mosdac){
      const line=document.createElement('div');
      line.className='endpoint';endpoint(line,example,r.method);
      help.append(line);
    }
    if(r.variants?.length){
      const pick=parts.get('request')?.querySelector('.variant');
      if(pick)help.prepend(pick);
    }
    if(secure&&parts.has('access'))help.append(parts.get('access'));
    if(r.key?.startsWith('sat-')&&r.notes)help.insertAdjacentHTML('beforeend','<p class="readerTip">'+esc(r.notes)+'</p>');
  }
  if(id==='sat-firms'){
    const downloads=document.createElement('section');
    downloads.className='linkedProducts';
    downloads.innerHTML='<h2>Regional downloads</h2><div class="sub">'+r.resources.map(t=>out(t.url,t.label)).join('')+'</div>';
    detail.append(downloads);
  }
  if(r.products?.length||r.linked?.length){
    const related=document.createElement('section');
    related.className='linkedProducts';
    const links=r.products?.map(k=>cat[k]).filter(Boolean).map(c=>action('open:d:'+c.position,c.title||c.code))
      ||r.linked.map(i=>action('open:s:'+i,recordName(head[i])));
    if(links.length){
      related.innerHTML='<h2>'+(dataset?'Related APIs':'Available datasets')+'</h2>'+links.join('');
      detail.append(related);
    }
  }
  const reference=document.createElement('section');
  reference.className='reference';
  detail.append(reference);
  const add=(name,arr,open=false)=>{
    const existing=arr.map(v=>typeof v==='string'?parts.get(v):v).filter(x=>x&&!detail.contains(x));
    if(!existing.length)return;
    const box=document.createElement('details');box.className='guideFold';box.open=open;
    box.innerHTML='<summary>'+esc(name)+foldIcon()+'</summary>';
    for(const part of existing)box.append(part);
    reference.append(box);
    return box;
  };
  const ops=add('Endpoints and schemas'+(r.op_count?' ('+count(r.op_count)+')':''),['endpoints']);
  const see=detail.querySelector('[data-act="see-ops"]');
  if(see&&ops)see.onclick=()=>{ops.open=true;ops.querySelector('summary').focus();ops.scrollIntoView()};
  if(see&&!ops)see.remove();
  if(!trial)add('Request and response',['request','inputs','outputs','sample']);
  else{
    const inputs=document.createElement('div');inputs.id='liveParams';inputs.className='part';
    const fields=document.createElement('div');fields.id='liveFields';fields.className='part';
    add('Inputs and output fields',[inputs,fields]);
    syncReference();
  }
  add('More requests and routes',['replays','routes']);
  add('What you can build',['uses']);
  const attribution=document.createElement('div');attribution.className='sourceExtra';
  attribution.innerHTML=facts([['Published by',r.publisher],['Original listing',r.service!==title?r.service:''],['Access',label]]);
  add('Access, limits and sources',[attribution,'access',notes,'sources']);
}

function chosen(){
  const opt=view.options[view.i];
  return view.editedURL?{...opt,url:view.editedURL}:opt;
}
function syncReference(){
  const r=view.r, u=chosen().url;
  if(view.invalid){
    el('liveParams').textContent='Correct the inputs above to see the request parameters.';
    el('liveFields').replaceChildren();
    return;
  }
  const ck=r.service_id?.startsWith('water-00')&&r.variants;
  let info=ck?'Each state and reporting period has its own resource_id. Search records matches words across the provider’s columns. Rows sets a maximum. Skip rows moves past earlier matches.':r.parameters;
  if(view.provider==='sat-ornl'&&u.includes('MOD13Q1'))info='Latitude and longitude select a point. Each date starts with A, followed by a four-digit year and day of year. The two distance inputs are zero for a single pixel.';
  if(r.service_id==='community-0')info='Coordinates select a location. Choose the time zone, forecast length and hourly measurement above.';
  if(r.service_id==='community-1')info='The three-letter country code is in the URL. The date selects a reporting year.';
  if(r.service_id==='community-7')info='The final number in the URL selects one example post.';
  if(view.provider==='sat-ornl'&&u.includes('MOD16A2GF'))info='An eight-day estimate for one 500 m pixel. The ET_500m band uses a scale of 0.1 mm per unit.';
  const opt=chosen();
  if(!info&&opt.fields.length)info='Edit the values above to build your own request.';
  const qvals=[...opt.fields.filter(f=>f.path!=null).map(f=>[f.key+' (path)',view.params?.[f.key]??f.default]),...queryOf(u)];
  const headers=Object.entries(opt.headers||{});
  
  el('liveParams').innerHTML='<h3>Request inputs</h3>'+para(info)+(qvals.length?table(['Name','Value'],qvals):'')+(headers.length?table(['Fixed header','Value'],headers):'');
  let rows=r.fields||[];
  const v=r.variants?.find(v=>v.label===chosen().label);
  if(v)rows=v.fields;
  const physical=r.service_id==='water-004';
  const important=physical?table(['Field','Meaning'],[
    ['Station','Monitoring location.'],['District','District containing the station.'],
    ['Data Acquisition Time','When the observation was recorded, in day-month-year order.'],
    ['Temperature (AoC)','Raw temperature field. The provider uses the label AoC. Confirm its unit before conversion.'],
    ['Turbidity (NTU)','Cloudiness in nephelometric turbidity units. Zero is a reported value. A null field is missing.']
  ]):'';
  const mapping=ck?'result.records':r.data_path||r.requests?.[0]?.data_path;
  el('liveFields').innerHTML='<h3>Response</h3>'+facts([['Format',opt.format.toUpperCase()],['Record path',mapping]])+important+
    (rows.length?toggle('All '+rows.length+' field names','<div class="fields">'+rows.map(f=>'<code>'+clean(f)+'</code>').join('')+'</div>'):'')+
    para(r.response_text);
}
function renderRows(payload){
  const id=view.provider;
  const physical=id==='water-004';
  let rows, cols, hint='';
  const missing=v=>v==null||v===''||v==='NA'||v==='N/A';
  const mapValue=(obj,k)=>obj==null?null:obj[k];
  const satellite=satelliteTable(id,payload);
  if(satellite?.notice)return satellite;
  if(satellite){
    ({rows,cols,hint}=satellite);
  }else if(view.r.variants){
    rows=payload?.result?.records;
    if(!Array.isArray(rows))return {notice:'The provider changed the response. Check the JSON before using these fields.'};
    const colsByType={
      'water-001':[['Level (m)','Groundwater Level Quarterly Manual (meter)']],
      'water-002':[['Level (m)','Groundwater Level Telemetry 6 Hourly (meter)']],
      'water-003':[['pH','Potential of Hydrogen (pH)'],['Chloride (mg/L)','Chloride (mg/L)'],['Fluoride (mg/L)','Fluoride (mg/L)']],
      'water-004':[['Temperature','Temperature (AoC)'],['Turbidity (NTU)','Turbidity (NTU)']]
    };
    const metrics=colsByType[id];
    cols=[['Station','Station'],['Recorded','Data Acquisition Time'],...metrics];
    if(rows.length){
      const supplied=rows.reduce((s,row)=>s+metrics.filter(([,k])=>!missing(mapValue(row,k))).length,0);
      if(!supplied)hint='These rows have no '+(physical?'temperature or turbidity':'displayed')+' readings. Try another state or request more rows.';
      else if(supplied<rows.length*metrics.length)hint='A dash means the reading is missing. Zero is a reported value.';
      else hint='The dates show when each observation was recorded.';
    }
  }else if(id==='community-0'&&Array.isArray(payload?.hourly?.time)){
    const key=new URL(chosen().url).searchParams.get('hourly')||'temperature_2m';
    const name=({temperature_2m:'Air temperature',relative_humidity_2m:'Relative humidity',precipitation:'Precipitation',wind_speed_10m:'Wind speed',cloud_cover:'Cloud cover'})[key]||key;
    const unit=payload.hourly_units?.[key],zone=payload.timezone_abbreviation||payload.timezone;
    rows=payload.hourly.time.map((t,i)=>({time:String(t).replace('T',' '),reading:payload.hourly[key]?.[i]}));
    cols=[['Forecast time'+(zone?' ('+zone+')':''),'time'],[name+(unit?' ('+unit+')':''),'reading']];
  }else if((id==='api-0408'||id==='community-1')&&Array.isArray(payload?.[1])){
    rows=payload[1].map(x=>({country:x.country?.value,year:x.date,value:typeof x.value==='number'?count(x.value):x.value}));
    cols=[['Country','country'],['Year','year'],['Population','value']];
  }else if(id==='community-7'){
    rows=[{post:payload.id,title:payload.title,body:payload.body}];cols=[['Post','post'],['Title','title'],['Body','body']];
  }else if(id==='api-0409'&&payload?.properties?.parameter){
    const values=payload.properties.parameter;
    rows=Object.keys(Object.values(values)[0]||{}).map(date=>({date,...Object.fromEntries(Object.entries(values).map(([k,v])=>[k,v[date]]))}));
  }else{
    const paths=[payload?.data?.products,payload?.data?.records,payload?.data?.data,payload?.data?.results,payload?.result?.records,payload?.result?.data,payload?.records,payload?.features,payload?.results,payload?.items,payload?.events,payload?.entries,payload?.value,payload?.data,payload?.result,payload];
    rows=paths.find(Array.isArray);
    if(!rows&&payload&&typeof payload==='object'){
      const entry=payload.result&&typeof payload.result==='object'?payload.result:payload;
      rows=[entry];
    }
    if(!rows)return {notice:'Open JSON to see the returned value.'};
    rows=rows.map(row=>row?.properties||row);
  }
  if(rows.length===0)return {n:0,html:para('No records matched this request. Try another example or check the provider’s coverage.')};
  if(!cols){
    const keys=[...new Set(rows.slice(0,10).flatMap(v=>v&&typeof v==='object'?Object.keys(v):[]))];
    const display=keys.filter(k=>rows.slice(0,10).some(v=>v?.[k]!=null&&typeof v[k]!=='object'));
    const preferred=[...(view.r.fields||[]),'name','title','label','id','scientificName','country','brand','productCategory','postcode','latitude','longitude'].filter(k=>display.includes(k));
    const selection=[...new Set([...preferred,...display])].slice(0,5);
    if(!selection.length&&typeof rows[0]!=='object'){rows=rows.map(value=>({value}));selection.push('value')}
    if(!selection.length)return {notice:'This response contains nested data. Open JSON to inspect its structure.'};
    cols=selection.map(k=>[k.replaceAll('_',' '),k]);
    if(keys.length>cols.length)hint='Showing '+cols.length+' fields. Open JSON for the complete response.';
  }
  if(rows.length>10)hint='Showing the first 10 rows. Open JSON for all records.';
  const body=rows.slice(0,10).map(row=>'<tr>'+cols.map(([label,k])=>{
    const v=mapValue(row,k),absent=missing(v);
    let value=absent?'<span class="absent" aria-label="Missing">—</span>':esc(text(v).slice(0,320));
    if(k==='Station'&&row?.District)value+='<small>'+esc(row.District)+'</small>';
    if(k==='Data Acquisition Time'&&!absent){
      const m=String(v).match(/^(\d\d)-(\d\d)-(\d{4})/);
      if(m&&m[2]>0&&m[2]<=12)value=Number(m[1])+' '+('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[Number(m[2])-1])+' '+m[3]+(id==='water-002'?'<small>'+esc(v.slice(11))+'</small>':'');
    }
    return '<td data-label="'+esc(label)+'">'+value+'</td>';
  }).join('')+'</tr>').join('');
  return {n:rows.length,html:'<div class="liveGrid"><table><thead><tr>'+cols.map(([l])=>'<th scope="col">'+esc(l)+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div>'+
    (hint?'<p class="readingNote">'+esc(hint)+'</p>':'')};
}
function snapshot(){
  if(view.invalid||chosen().format!=='json')return null;
  const url=chosen().url,r=view.r;
  if(examples[url])return {data:examples[url],saved:true};
  const v=r.variants?.find(x=>x.url===url);
  const example=v?.sample||(r.url===url&&r.example);
  if(example)return {data:example,saved:true,excerpt:true};
  return null;
}
function paintResponse(){
  const btn=el('goLive'),host=el('responsePanel');
  if(!btn||!host)return;
  const status=view.response||snapshot();
  btn.innerHTML=view.controller?'Cancel request':'<svg aria-hidden="true" viewBox="0 0 16 16"><path d="M3 2L14 8L3 14Z"/></svg>'+(view.response?.error?'Retry request':'Run request');
  host.setAttribute('aria-busy',String(Boolean(view.controller)));
  if(view.controller){
    host.innerHTML='<div class="waiting" role="status">'+(view.provider==='sat-ornl'?'Waiting for NASA. This can take up to 45 seconds…':'Waiting for the provider…')+'</div>';return;
  }
  if(!status){
    if(view.invalid){host.replaceChildren();return;}
    host.innerHTML='<div class="waiting">Run the request to see what the provider returns.</div>';return;
  }
  if(status.cancelled){
    host.innerHTML='<div class="waiting">Request cancelled. Your inputs are unchanged.</div>';
    return;
  }
  if(status.error){
    host.innerHTML='<div class="tryError" role="alert"><strong>Couldn’t show a live response</strong>'+para(status.error)+
      '<div class="sub">'+(snapshot()?'<button class="link" id="loadExample">Show saved example</button>':'')+
      out(chosen().url,'Open request at provider')+'</div></div>';
    if(el('loadExample'))el('loadExample').onclick=()=>{view.response=null;view.raw=false;paintResponse()};
    return;
  }
  const fmt=chosen().format.toUpperCase();
  let tableView={};
  try{
    if(fmt==='JSON')tableView=renderRows(status.data);
    if(fmt==='CSV')tableView=csvPreview(status.data);
  }catch{tableView={notice:'This response can only be shown in its original format.'}}
  const {n,html,notice}=tableView;

  const stamp=status.saved?'Saved '+(status.excerpt?'excerpt':'example'):'Live response';
  const info=[!status.saved?'HTTP '+status.http:'',n!=null?count(n)+(n===1?' row':' rows'):'',status.saved?'':status.time].filter(Boolean).join(' · ');
  const extra=view.provider==='water-004'&&chosen().url.includes('&sort=')?'<p class="readingNote sortInfo">Sorted by temperature, then turbidity. These are historical observations.</p>':'';
  const raw=view.raw||!html;
  const printable=raw&&fmt==='JSON'?json(status.data):status.data;
  host.innerHTML='<div class="resultBar"><div class="receipt"><strong class="'+(status.saved?'':'liveFlag')+'">'+stamp+'</strong><span>'+esc(info)+'</span></div>'+
    (!html?'':'<div class="pair formats" role="group" aria-label="Response format"><button aria-pressed="'+(!raw)+'">Table</button><button aria-pressed="'+raw+'">'+fmt+'</button></div>')+'</div>'+
    (notice?para(notice):'')+(raw?'<div class="part jsonView">'+code(printable,'Copy '+fmt)+'</div>':html+extra);
  host.querySelectorAll('.formats button').forEach((button,i)=>button.onclick=()=>{
    view.raw=Boolean(i);paintResponse();host.querySelectorAll('.formats button')[i].focus({preventScroll:true});
  });
}
async function runLive(){
  if(!cardLive||view.invalid)return;
  const ctx=view, controller=new AbortController(), opt=chosen();
  ctx.controller=controller;ctx.response=null;ctx.raw=false;
  paintResponse();say('Request sent to '+new URL(opt.url).hostname);
  const timer=setTimeout(()=>controller.abort(),ctx.provider==='sat-ornl'?50000:16500);
  try{
    const response=await fetch('/api/try',{method:'POST',credentials:'omit',cache:'no-store',
      headers:{'Content-Type':'application/json'},signal:controller.signal,
      body:JSON.stringify({id:ctx.provider,choice:opt.preset??ctx.i,params:ctx.params||{}})});
    const body=await response.json();
    if(ctx!==view||ctx.controller!==controller)return;
    if(!response.ok||body.error)ctx.response={error:body.error||'The local tester could not complete the request.'};
    else if(body.url!==opt.url)ctx.response={error:'The selected request does not match the local server. Reload this page.'};
    else if(body.data?.success===false||body.data?.error===true||body.data?.error?.message)ctx.response={error:'The provider rejected this example. Check its documentation or try another selection.'};
    else ctx.response={data:body.data,http:body.http,time:new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'})};
  }catch(err){
    if(ctx!==view||ctx.controller!==controller)return;
    ctx.response={error:err.name==='AbortError'?'The provider took too long to respond.':'Could not reach the local tester. Check that the preview server is running.'};
  }finally{
    clearTimeout(timer);
    if(ctx===view&&ctx.controller===controller){
      ctx.controller=null;paintResponse();
      say(ctx.response.error||'Live response received. HTTP '+ctx.response.http);
    }
  }
}

