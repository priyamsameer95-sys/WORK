'use strict';
const physName = 'Groundwater temperature and turbidity in India';
const pageName = r => r.family==='dataset' ? (datasetTitle(r)||r.service) : r.service_id === 'water-004' ? physName : cardIndex.api[r.service_id]?.[2] || r.service;
let view, currentVariant=0;
function cancelTrial(){
  view?.cancelDirect?.();
  if(view?.controller){view.controller.abort();view.controller=null;}
}
const foldIcon = () => svg('down');
function mountView(r,sources){
  cancelTrial();
  const update=typeof publicEntry==='function'?publicEntry(r):null;
  if(update?.kind==='api')r={...r,service:update.title,publisher:update.provider,area:update.country,docs_url:update.url,
    url:plans[update.id]?.[0]?.url||'',method:update.operations[0].method,format:update.format,access:update.access,
    example:null,description:update.summary};
  const check=r.documentation?.check;
  const revised=typeof extension==='undefined'?null:extension.regional?.[r.service_id];
  if(revised?.access)r={...r,access:revised.access};
  if(check?.source==='parked')r={...r,docs_url:check.reference,source_url:check.reference,url:'',signup_url:''};
  else if(check?.source==='retired')r={...r,docs_url:check.reference||r.documentation.url,source_url:check.reference||r.documentation.url,url:'',signup_url:''};
  else if(check&&['fields','path'].includes(check.source)&&r.documentation.url)r={...r,docs_url:r.documentation.url};
  const guide=pilotGuides[guideKey(r)];
  if(r.service_id===readmeStatsGuide.id && r.family!=='dataset'){
    view={r,sources,provider:r.service_id,options:plans[r.service_id],i:0,controller:null};
    showReadmeStats(detail,view,readmeStatsGuide);
    return mountSpecimen();
  }
  if(r.extension){
    const options=cardLive&&r.family!=='dataset'?plans[r.id]||[]:[];
    view={r,sources,provider:r.id,options,i:0,response:null,lang:'JavaScript',controller:null};
    if(guide)chooseGuidePreset(guide,view);
    extensionDetails(r,Boolean(options.length));
    const header=detail.querySelector('.identity');
    if(options.length){
      const area=document.createElement('section');
      area.id='trial';area.className='trial';header.after(area);createTrial(area);
      if(r.protocol){
        const warning=document.createElement('div');
        warning.className='scopeWarning';
        warning.textContent='This request returns catalog metadata. Use the provider link to check access to the data itself.';
        area.before(warning);
      }
    }else if(cardLive&&r.family!=='dataset'&&testerGaps[r.id]==='manual')manualTrial(detail.querySelector('.accessPath')||header);
    if(guide)showTaskGuide(detail,view,guide);
    mountSpecimen();
    return;
  }
  const archived=id=>plans[id]?.length && plans[id].every(x=>Object.hasOwn(examples,x.url));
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
  if(options[3] && r.service_id==='sat-ornl' && /evapotranspiration|mod16|water loss/.test(term))i=3;
  if(options[1] && r.service_id==='api-0136' && /optical|sentinel ?2|cloud/.test(term))i=1;
  if(provider==='sat-ornl' && /january|cloudy/.test(term) && options[1])i=1;
  const point=history.state?.preset;
  if(Number.isInteger(point)&&options[point])i=point;
  currentVariant=undefined;
  view={r,sources,provider,options,i:Math.max(0,i),response:null,lang:'JavaScript',controller:null};
  if(guide)chooseGuidePreset(guide,view);
  drawView();
}
function endpoint(target,url,method){
  if(!url)return;
  target.innerHTML='<span class="verb" data-signal="'+methodSignal(method)+'">'+esc(method)+'</span>'+
    '<details class="endpointText"><summary>Request URL '+foldIcon()+'</summary>'+
    '<pre tabindex="0" aria-label="Complete request URL">'+esc(url)+'</pre></details>'+
    action('copy','Copy URL','endpointCopy');
}
function drawView(){
  const {r,sources,options}=view;
  detail.classList.add('guide-page');
  renderDetail(r,sources,currentVariant);
  const trial=options.length>0, dataset=r.family==='dataset', id=r.service_id;
  const item=cardIndex.api[id], info=dataset?modelForDataset(r,r.datasetID):modelForApi(head[byID.get(id)],byID.get(id),trial);
  const label=info.access, directory=info.info==='Directory link', docURL=href(r.docs_url)||href(r.source_url);
  const docs=!href(r.docs_url)?'Source record':docURL?.includes('github.com/public-apis/public-apis')?'Directory':dataset&&!r.url?'Source':'Provider docs';
  const parts=new Map([...detail.querySelectorAll(':scope > section')].map(s=>[s.id,s]));
  const notes=detail.querySelector('.advice');
  const publisher=info.by, title=pageName(r);
  let desc=id==='water-004'?'Annual readings by monitoring station and district. Turbidity measures how cloudy the water is.':r.data;
  if(id==='sat-ornl')desc='Look up a point on Earth. Try 16-day vegetation readings near Patna or eight-day water loss estimates for Bihar.';
  const bar=document.createElement('div');
  bar.className='above';
  bar.innerHTML=action('back',history.state?.nested?'← Back':'← Back to results','back')+out(docURL,docs);
  detail.replaceChildren(bar);
  const intro=document.createElement('header');
  intro.className='identity rc-'+safeScene(info.topic,info.variant);
  const indiaData=dataset&&r.key==='ogd';
  if(indiaData&&/^data\.gov\.in · Collection /i.test(desc||''))desc='Open Government Data India';
  if(dataset)desc=datasetDescription(r)||desc;
  else if(info.summary&&(!desc||desc.trim().split(/\s+/).length<3||id==='community-868'))desc=info.summary;
  const metaInfo=[label,info.region!==publisher&&id!=='water-004'?info.region:'',dataset?(r.asof&&r.asof!=='0'?'Catalog date '+r.asof:''):(/^(JSON|GeoJSON|CSV|XML|SDMX|SOAP XML|CKAN JSON)$/.test(info.info)?info.info:'')].filter(Boolean);
  intro.innerHTML='<div class="byline">'+resultIcon(dataset?'dataset':info.icon)+esc(publisher===title?topicName(info.topic)+' API':publisher)+
    (dataset?' · Dataset':'')+'</div><h1>'+clean(title)+'</h1>'+
    (desc&&desc!==title?'<p>'+clean(desc)+'</p>':'')+
    '<div class="identityLine">'+resultIcon(label.startsWith('No API key')?'unlocked':/key|required/i.test(label)?'key':'info')+
    metaInfo.map((v,i)=>'<span'+(i===0?' data-signal="'+accessSignal(v)+'"':'')+'>'+esc(v)+'</span>').join('')+'</div>';
  detail.append(intro);
  const proof=signalDetails(dataset?'d'+r.datasetID:'s'+byID.get(id));
  if(!pilotGuides[guideKey(r)]&&r.uses?.length&&r.uses[0]!==desc){
    const use=document.createElement('p');
    use.className='firstUse';use.textContent='Example · '+r.uses[0];
    intro.append(use);
  }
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
    if(gap==='post'){why='The public example sends a read-only query from your browser.';heading='Provider documentation'}
    else if(gap&&gap!=='manual'){why=gap;heading=label==='Check access'?'Check access':'Use the provider’s site';}
    if(mosdac){
      heading='Find INSAT files';
      why='Select a dataset below to see its file record. Use the MOSDAC guide to request download access.';
    }
    const mapImage=direct&&r.route_role==='WMS image template';
    if(mapImage){
      heading='Preview a map layer';
      why='This example asks the provider for a map image using the published bounds. The image request has not been verified.';
    }
    const fields=indiaData&&href(r.source_url);
    if(fields){
      heading='Check the fields first';
      why='You can inspect the field names without a key. To fetch records, get your own key from data.gov.in and use the request template below on your server.';
    }
    const target=fields||(secure&&r.signup_url?r.signup_url:direct?example:docURL);
    const cta=id==='community-868'?'Open staffSign documentation':mapImage?'Open map image':fields?'View fields and metadata':secure&&r.signup_url?'Get access':direct?(csv?'Download CSV':metadata?'View metadata':'Open request'):directory?'Open directory':dataset?'View dataset at source':'Open documentation';
    help.innerHTML='<h2>'+heading+'</h2>'+para(why)+'<div class="sub">'+out(target,cta)+
      (r.op_count?action('see-ops','View endpoints'):'')+'</div>';
    if(target===docURL)bar.querySelector('a')?.remove();
    detail.append(help);
    if(cardLive&&gap==='post')postTrial(help,r);
    if(cardLive&&gap==='manual'){
      if(id==='community-1433'||id==='community-1499'){
        const warning=document.createElement('p');
        warning.textContent=id==='community-1433'?'The provider hostname did not resolve at last check.':'The provider certificate could not be validated at last check.';
        help.append(warning);
      }
      const previewURL=valid&&r.method==='GET'&&!unavailable&&directURL(example)?example:'';
      manualTrial(help,previewURL);
    }
    if(valid&&!mosdac){
      const line=document.createElement('div');
      line.className='endpoint';endpoint(line,example,r.method);
      help.append(line);
    }
    if(r.variants?.length){
      const pick=parts.get('request')?.querySelector('.variant');
      if(pick)help.prepend(pick);
    }
    if(!valid&&!r.op_count&&!gap&&!unavailable&&!dataset&&!r.variants?.length&&!mosdac&&!directory){
      help.classList.add('noPreset');
      help.querySelector('h2').textContent='Before you start';
      help.querySelector('p').textContent=secure?'Use the provider’s documentation to set up access. Keep credentials on your own server.':'Check access and request options with the provider.';
    }
    if(secure&&(r.auth||r.credential||r.headers?.length)&&parts.has('access'))help.append(parts.get('access'));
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
  if(proof)detail.insertAdjacentHTML('beforeend',proof);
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
  if(!trial){
    const requested=Boolean(r.url||r.variants?.length||r.method&&r.parameters);
    const response=Boolean(r.fields?.length||has(r.example)||r.data_path);
    add(requested&&response?'Request and response':requested?'Request details':'Response fields',
      [...(requested?['request']:[]),...(r.parameters||r.fields?.length?['inputs']:[]),...(response?['outputs','sample']:[])]);
  }
  else{
    const inputs=document.createElement('div');inputs.id='liveParams';inputs.className='part';
    const fields=document.createElement('div');fields.id='liveFields';fields.className='part';
    add('Inputs and output fields',[inputs,fields]);
    syncReference();
  }
  add('More requests and routes',['replays','routes']);
  add('What you can build',['uses']);
  const attribution=document.createElement('div');attribution.className='sourceExtra';
  attribution.innerHTML=facts([['Published by',r.publisher],['Dataset identifier',dataset?r.code:''],['Catalog description',indiaData&&desc!==r.data?r.data:''],['Original listing',r.service!==title?r.service:''],['Access',label]]);
  if(id==='community-868'){
    attribution.innerHTML=facts([['Signing standards','The provider lists qualified electronic signatures (QES) under the European eIDAS framework.'],
      ['Browser access','The directory lists cross-origin requests (CORS) as enabled. The provider still controls which websites can connect.']]);
    add('Source details',[attribution]);
  }else{
    if(dataset&&r.key==='bris'&&datasetDescription(r)){
      const names=document.createElement('p');
      names.textContent=r.data;
      add('Field names',[names]);
    }
    add(r.limits?'Access, limits and sources':'Source details',[attribution,r.auth||r.credential?'access':null,notes,'sources']);
  }
  const guide=pilotGuides[guideKey(r)];
  if(guide)showTaskGuide(detail,view,guide);
  mountSpecimen();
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
  }else if(id==='in-reclaim-cpi'&&Array.isArray(payload?.centres)){
    const term=(view.centreFilter||'').trim().toLowerCase();
    rows=payload.centres.filter(c=>[c.title,c.name,c.id,c.state].some(v=>String(v??'').toLowerCase().includes(term)));
    cols=[['Centre','title'],['State','state'],['Centre ID','id']];
    hint='Use the centre ID with the price request. Rice has product ID 1.';
  }else if(id==='in-reclaim-cpi'&&new URL(chosen().url).pathname==='/api/map'){
    const {date,kind,centres}=payload||{};
    if(date!==new URL(chosen().url).searchParams.get('date')||kind!=='retail'||!centres){
      return {notice:'The provider did not return retail prices for the selected date. Check the original response.'};
    }
    const sample=pilotGuides[id].sample;
    rows=sample.centreIds.map((centre,i)=>({
      place:sample.rows[i][0],date,price:centres[centre]?.[sample.commodityId]??null
    }));
    cols=[['Reporting centre','place'],['Date','date'],['Rice (₹/kg)','price']];
    hint='Six selected centres. A dash means no rice price was returned. Open JSON for all products and centres.';
    if(payload.carry_forward)hint+=' The provider also includes carried-forward prices.';
  }else if(id==='community-0'&&Array.isArray(payload?.hourly?.time)){
    const key=new URL(chosen().url).searchParams.get('hourly')||'temperature_2m';
    const name=({temperature_2m:'Air temperature',relative_humidity_2m:'Relative humidity',precipitation:'Precipitation',wind_speed_10m:'Wind speed',cloud_cover:'Cloud cover'})[key]||key;
    const unit=payload.hourly_units?.[key],zone=payload.timezone_abbreviation||payload.timezone;
    rows=payload.hourly.time.map((t,i)=>({time:t,reading:payload.hourly[key]?.[i]}));
    cols=[['Forecast time'+(zone?' ('+zone+')':''),'time'],[name+(unit?' ('+unit+')':''),'reading']];
  }else if((id==='api-0408'||id==='community-1')&&Array.isArray(payload?.[1])){
    rows=payload[1].map(x=>({country:x.country?.value,year:x.date,value:x.value}));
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
    if(!rows)return {};
    rows=rows.map(row=>row?.properties||row);
  }
  if(rows.length===0)return {n:0,html:para('No records matched this request. Try another example or check the provider’s coverage.')};
  if(!cols){
    const keys=[...new Set(rows.slice(0,10).flatMap(v=>v&&typeof v==='object'?Object.keys(v):[]))];
    const display=keys.filter(k=>rows.slice(0,10).some(v=>v?.[k]!=null&&typeof v[k]!=='object'));
    const preferred=[...(view.r.fields||[]),'name','title','label','id','scientificName','country','brand','productCategory','postcode','latitude','longitude'].filter(k=>display.includes(k));
    const selection=[...new Set([...preferred,...display])].slice(0,5);
    if(!selection.length&&typeof rows[0]!=='object'){rows=rows.map(value=>({value}));selection.push('value')}
    if(!selection.length)return {};
    cols=selection.map(k=>[k.replaceAll('_',' '),k]);
    if(keys.length>cols.length)hint='Showing '+cols.length+' fields. Open JSON for the complete response.';
  }
  const rowLimit=rows.length>10?'<p class="readingNote">Showing the first 10 rows. Open JSON for all records.</p>':'';
  const body=rows.slice(0,10).map(row=>'<tr>'+cols.map(([label,k])=>{
    const v=mapValue(row,k),absent=missing(v);
    let value=absent?'<span class="absent" aria-label="Missing">—</span>':tableValue(text(v));
    if(id==='community-0'&&k==='time'&&!absent&&String(v).length<=320)value=value.replace('T',' ');
    if((id==='community-1'||id==='api-0408')&&k==='value'&&typeof v==='number')value=count(v);
    if(k==='Station'&&row?.District)value+='<small>'+esc(row.District)+'</small>';
    if(k==='Data Acquisition Time'&&!absent){
      const m=String(v).match(/^(\d\d)-(\d\d)-(\d{4})/);
      if(m&&m[2]>0&&m[2]<=12)value=Number(m[1])+' '+('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[Number(m[2])-1])+' '+m[3]+(id==='water-002'?'<small>'+esc(v.slice(11))+'</small>':'');
    }
    return '<td data-label="'+esc(label)+'">'+value+'</td>';
  }).join('')+'</tr>').join('');
  return {n:rows.length,rows,cols,html:'<div class="liveGrid"><table><thead><tr>'+cols.map(([l])=>'<th scope="col">'+tableValue(l,90)+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div>'+
    rowLimit+(hint?'<p class="readingNote">'+esc(hint)+'</p>':'')};
}
// Export the table's projected fields across all matching rows, including those
// past the preview cut-off. Never reparse HTML or request a second payload.
function tableCSV({rows,cols}){
  const cell=value=>{
    let s=value==null?'':typeof value==='object'?JSON.stringify(value):String(value);
    // Spreadsheet applications can evaluate quoted text and even header cells.
    // Keep genuine negative measurements numeric, neutralize formula prefixes.
    if(typeof value==='string'&&!/^-\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(s)&&
       /^[\s\p{Cf}\p{Cc}]*[=+\-@]/u.test(s.normalize('NFKC')))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const lines=[cols.map(([title])=>cell(title)).join(',')];
  for(const row of rows)lines.push(cols.map(([,key])=>
    cell(row!=null&&Object.hasOwn(row,key)?row[key]:null)).join(','));
  return '\uFEFF'+lines.join('\r\n')+'\r\n';
}
function bindSpreadsheet(table,status){
  const button=el('downloadTable');
  if(!button)return;
  button.disabled=!table.rows?.length;
  button.title=button.disabled?'No rows to download':
    'All '+count(table.n)+' matching rows, using the fields in Table. Empty cells indicate missing values.';
  const summary=el('exportSummary');
  if(summary){
    summary.textContent=button.disabled?'No matching rows. Clear the centre filter to download the table.':
      (status.saved?'Saved':'Live')+' table · '+count(table.n)+(table.n===1?' row':' rows')+' · '+table.cols.map(([label])=>label).join(', ')+
      '. Open JSON for the complete response.';
  }
  button.onclick=()=>{
    if(button.disabled)return;
    const file=document.createElement('a');
    const name=String(view.r.service||view.provider).replace(/[^\p{L}\p{N}_-]+/gu,'-').slice(0,64);
    file.download='common-indices-'+name+'-'+(status.saved?(status.excerpt?'excerpt':'saved'):'live')+'.csv';
    file.href=URL.createObjectURL(new Blob([tableCSV(table)],{type:'text/csv;charset=utf-8'}));
    document.body.append(file);
    file.click();
    file.remove();
    setTimeout(()=>URL.revokeObjectURL(file.href),10000);
  };
}
function snapshot(){
  if(view.invalid||chosen().format!=='json')return null;
  const url=chosen().url,r=view.r;
  if(Object.hasOwn(examples,url))return {data:examples[url],saved:true};
  const v=r.variants?.find(x=>x.url===url);
  const example=v?.sample??(r.url===url?r.example:null);
  if(example!=null)return {data:example,saved:true,excerpt:true};
  return null;
}
// A format choice applies only to the response currently on screen.
function clearResponse(){
  view.response=null;
  view.responseFormat=null;
  view.centreFilter='';
}
function providerRecovery(opt,record=view.r){
  const headers=Object.keys(opt.headers||{});
  const linkable=(opt.method||'GET')==='GET'&&headers.every(name=>name.toLowerCase()==='user-agent');
  if(linkable)return out(opt.url,'Open request at provider');
  const docs=record.docs_url||record.source_url;
  return (docs?out(docs,'Open provider documentation'):'')+code(requestCode(opt).cURL,'Copy full request');
}
function paintResponse(message=''){
  const btn=el('goLive'),host=el('responsePanel');
  if(!btn||!host)return;
  const status=view.response||snapshot();
  const updateStatus=(text,signal='')=>requestStatus(el('trialStatus'),message+(view.customized?'Custom inputs. ':'')+text,signal);
  btn.innerHTML=view.controller?'Cancel request':'<svg aria-hidden="true" viewBox="0 0 16 16"><path d="M3 2L14 8L3 14Z"/></svg>'+(view.response?.error?'Retry request':'Run request');
  host.setAttribute('aria-busy',String(Boolean(view.controller)));
  if(view.controller){
    updateStatus(view.provider==='sat-ornl'?'Waiting for NASA. This can take up to 45 seconds…':'Waiting for '+new URL(chosen().url).hostname+'…');
    host.replaceChildren();return;
  }
  if(!status){
    updateStatus(view.invalid?'Correct the inputs to run the request.':'Run the request to see what the provider returns.');
    host.replaceChildren();return;
  }
  if(status.cancelled){
    updateStatus('Request cancelled. Your inputs are unchanged.');
    host.replaceChildren();return;
  }
  if(status.error){
    updateStatus('Couldn’t show a live response. '+status.error,'del');
    host.innerHTML='<div class="tryError"><div class="sub">'+
      (snapshot()?'<button class="link" id="loadExample">Show saved example</button>':'')+
      providerRecovery(chosen())+'</div></div>';
    if(el('loadExample'))el('loadExample').onclick=()=>{clearResponse();paintResponse('Showing the saved example. ');btn.focus()};
    return;
  }
  const fmt=chosen().format.toUpperCase();
  const receipt=status.saved?(status.captured?'Captured '+status.captured:'Capture date unavailable'):
    ['HTTP '+status.http,Number.isFinite(status.elapsed)?status.elapsed+' ms':'',chosen().method||'GET',status.time].filter(Boolean).join(' · ');
  updateStatus(status.saved?(cardLive?'Run to fetch a new response.':'Saved response only.'):'Live response received. HTTP '+status.http,status.saved?'':'get');
  if(fmt==='IMAGE'){
    host.innerHTML='<div class="resultBar"><strong class="liveFlag">Live response · '+esc(receipt)+'</strong></div>';
    const image=document.createElement('img');
    image.alt='Image from '+new URL(chosen().url).hostname;image.style.maxWidth='100%';
    if(/^data:image\/(jpeg|png);base64,/.test(status.data)){image.src=status.data;host.append(image)}
    return;
  }
  let tableView={};
  try{
    if(fmt==='JSON')tableView=renderRows(status.data);
    if(fmt==='CSV')tableView=csvPreview(status.data);
  }catch{tableView={notice:'This response can only be shown in its original format.'}}
  const {n,html,notice}=tableView;

  const formats=fmt==='JSON'?[fmt,'Table']:['Table',fmt];
  const hasTable=html&&(fmt!=='JSON'||n>0||view.centreFilter);
  const selected=hasTable?(view.responseFormat??formats[0]):fmt;
  const raw=selected===fmt;
  const stamp=status.saved?'Saved '+(status.excerpt?'excerpt':'example'):'Live response';
  const info=[receipt,n!=null&&(!raw||fmt!=='JSON')?count(n)+(n===1?' row':' rows'):''].filter(Boolean).join(' · ');
  const extra=view.provider==='water-004'&&chosen().url.includes('&sort=')?'<p class="readingNote sortInfo">Sorted by temperature, then turbidity. These are historical observations.</p>':'';
  const printable=raw&&fmt==='JSON'?(status.rawJSON?prettyJSON(status.rawJSON):json(status.data)):status.data;
  host.innerHTML='<div class="resultBar"><div class="receipt"><strong class="'+(status.saved?'':'liveFlag')+'">'+stamp+'</strong><span>'+esc(info)+'</span></div>'+
    (!hasTable?'':'<div class="pair formats" role="group" aria-label="Response format">'+formats.map(label=>
      '<button type="button" aria-pressed="'+(selected===label)+'">'+label+'</button>').join('')+'</div>')+
    (fmt==='JSON'&&hasTable?'<button type="button" class="downloadCSV" id="downloadTable" aria-describedby="exportSummary">Download table CSV</button><small id="exportSummary"></small>':'')+'</div>'+
    (notice?para(notice):'')+(raw?'<div class="part jsonView">'+code(printable,'Copy '+fmt)+'</div>':html+extra);
  if(raw&&fmt==='JSON'&&status.rawJSON){
    const pre=host.querySelector?.('.jsonView pre');
    if(pre)pre.copySource=status.rawJSON;
  }
  if(fmt==='JSON'&&hasTable)bindSpreadsheet(tableView,status);
  if(!raw&&view.provider==='in-reclaim-cpi'&&Array.isArray(status.data?.centres)){
    const label=document.createElement('label');
    label.className='centreFinder';
    label.textContent='Find a reporting centre';
    const input=document.createElement('input');
    input.type='search';
    input.placeholder='City, state or centre ID';
    input.value=view.centreFilter||'';
    label.append(input);
    const table=document.createElement('div');
    table.setAttribute('aria-live','polite');
    const results=[...host.children].slice(1);
    table.append(...results);
    host.append(label,table);
    input.oninput=()=>{
      view.centreFilter=input.value;
      const filtered=renderRows(status.data);
      table.innerHTML=filtered.html;
      bindSpreadsheet(filtered,status);
      host.querySelector('.receipt span').textContent=[receipt,count(filtered.n)+(filtered.n===1?' matching centre':' matching centres')].filter(Boolean).join(' · ');
    };
  }
  host.querySelectorAll('.formats button').forEach((button,i)=>button.onclick=()=>{
    if(formats[i]===selected)return;
    view.responseFormat=formats[i];paintResponse();host.querySelectorAll('.formats button')[i].focus({preventScroll:true});
  });
}
async function runLive(){
  if(!cardLive||view.invalid)return;
  const ctx=view, controller=new AbortController(), opt=chosen();
  clearResponse();
  ctx.controller=controller;
  paintResponse();
  const timer=setTimeout(()=>controller.abort(),ctx.provider==='sat-ornl'?50000:16500);
  try{
    const started=performance.now(),sent=new Date().toLocaleString();
    const response=typeof hostedIndex!=='undefined'&&hostedIndex?await hostedRead(opt,controller.signal):await fetch('/api/try',{method:'POST',credentials:'omit',cache:'no-store',
      headers:{'Content-Type':'application/json','X-Preview-JSON':'raw'},signal:controller.signal,
      body:JSON.stringify({id:ctx.provider,choice:opt.preset??ctx.i,params:ctx.params||{}})});
    const body=await response.json();
    if(ctx!==view||ctx.controller!==controller)return;
    if(typeof body.rawJSON==='string')body.data=projectJSON(body.rawJSON);
    if(!response.ok||body.error)ctx.response={error:body.error||'The local tester could not complete the request.'};
    else if(body.url!==opt.url)ctx.response={error:'The selected request does not match the local server. Reload this page.'};
    else if(body.data?.success===false||body.data?.error===true||body.data?.error?.message)ctx.response={error:'The provider rejected this example. Check its documentation or try another selection.'};
    else ctx.response={data:body.data,rawJSON:body.rawJSON,http:body.http,elapsed:Math.round(performance.now()-started),time:sent};
  }catch(err){
    if(ctx!==view||ctx.controller!==controller)return;
    ctx.response={error:err.name==='AbortError'?'The provider took too long to respond.':typeof hostedIndex!=='undefined'&&hostedIndex?hostedError(err):'Could not reach the local tester. Check that the preview server is running.'};
  }finally{
    clearTimeout(timer);
    if(ctx===view&&ctx.controller===controller){
      ctx.controller=null;paintResponse();
      if(el('trial')?.closest('[hidden]'))say(ctx.response.error||'Live response received. Show inputs to inspect it.');
    }
  }
}

