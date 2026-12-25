// These interactive views work offline. Only the separately approved tester
// calls a provider. Toggling a task never fabricates a sample response.
function publicEntry(r){
  const key=r.family==='dataset'?(r.key==='public'?r.code:null):r.service_id;
  return key&&typeof extension!=='undefined'&&Object.hasOwn(extension.publicItems||{},key)?extension.publicItems[key]:null;
}
function publicRows(data,stem='',out=[]){
  if(data!==null&&typeof data==='object'){
    for(const [k,v] of Object.entries(data))publicRows(v,stem+(Array.isArray(data)?'['+k+']':(stem?'.':'')+k),out);
  }else if(data!==null&&data!=='')out.push([stem,String(data),data]);
  return out;
}
function publicTile(box,label,headline,note){
  box.append(flowNode('div','psTile','<small>'+esc(label)+'</small><strong>'+esc(String(headline))+'</strong><p>'+esc(note||'')+'</p>'));
}
function publicForecast(box,raw,r){
  const rows=r.sample.timeSeries||r.sample.BsWfsElement;
  const times=rows.map(v=>(v.time||v.Time).slice(11,16));
  function draw(i){
    const wind=r.sample.timeSeries&&i===1;
    const ys=rows.map(v=>Number(v.data?v.data[wind?'wind_speed':'air_temperature']:v.ParameterValue));
    const unit=wind?'m/s':'°C', min=Math.min(...ys), span=Math.max(...ys)-min||1;
    const points=ys.map((y,j)=>[36+248*j/(ys.length-1),96-62*(y-min)/span]);
    const path=points.map(a=>a.join(',')).join(' ');
    const label=ys.map((y,j)=>times[j]+' '+y+' '+unit).join(', ');
    plot.innerHTML='<svg viewBox="0 0 320 140" role="img" aria-label="'+esc(label)+'"><polyline fill="none" stroke="currentColor" stroke-width="2" points="'+path+'"/>'+
      points.map(([x,y],j)=>'<circle fill="currentColor" cx="'+x+'" cy="'+y+'" r="4"/><text x="'+x+'" y="'+(y-13)+'">'+ys[j]+' '+unit+'</text><text x="'+x+'" y="128">'+esc(times[j])+'</text>').join('')+'</svg>';
    plot.append(flowNode('p','',esc((rows[0].time||rows[0].Time).slice(0,10))+' · UTC'));
    flowJSON(raw,r.sample,'Saved fields · JSON');
  }
  const plot=flowNode('div','psPlot');
  if(r.sample.timeSeries)flowChoices(box,['Temperature','Wind speed'],draw);
  else draw(0);
  box.append(plot);
}
function publicSample(box,raw,r){
  const s=r.sample;
  flowJSON(raw,s,'Saved fields · JSON');
  if(s.timeSeries||s.BsWfsElement)return publicForecast(box,raw,r);
  const tile=(...args)=>publicTile(box,...args);
  if(r.key==='IN-034')return tile('Union Budget · '+s.year,'₹'+Number(s.totalExpenditure).toLocaleString('en-IN')+' crore','Budgeted expenditure · Fiscal deficit '+s.fiscalDeficitPercentGDP+'% of GDP');
  if(s.IFSC)return tile(s.IFSC,s.BRANCH,[s.BANK,s.CITY,s.STATE].join(' · '));
  if(s[0]?.PostOffice){
    const p=s[0].PostOffice[0];
    return tile('Post office',p.Name,[p.District,p.State,p.Pincode].filter(Boolean).join(' · '));
  }
  if(s.dataset?.dimension?.OMRÅDE)return tile('Denmark · 2024 Q1',Number(s.dataset.value[0]).toLocaleString('en'),'Residents · Statistics Denmark');
  if(s.features?.[0]?.properties?.parameterId==='temp_dry'){
    const p=s.features[0].properties;
    return tile('Station '+p.stationId,p.value+' °C',p.observed+' · Air temperature');
  }
  if(s.data?.[0]?.indicator){
    const row=s.data[0];
    return tile(row.indicator,Number(row.value).toLocaleString('en-IN'),[row.state,row.year,row.gender,row.social_category].filter(Boolean).join(' · '));
  }
  if(s['Scheme Code'])return tile(s['Scheme Name'],'NAV '+s['Net Asset Value'],[s.Plan,s.Option,s.Date].join(' · '));
  if(s.total?.value!==undefined)return tile('Matching ads · systemutvecklare',Number(s.total.value).toLocaleString('en'),s.positions?s.positions+' positions in these ads':'Saved count for the example search');
  if(r.key==='FI-004'&&s[3]==='perusopetus_oppilaat_lukuvuosi_oppilaitos')return tile('Vipunen resource','Basic education pupils by school and year',s[3]);
  if(r.key==='NO-003')return tile(s[0].Institusjonsnavn,'Student registrations',s.map(row=>row['Årstall']+' · '+Number(row['Antall totalt']).toLocaleString('en')).join(' / '));
  if(s.kode&&s.tittel?.tekst)return tile(s.kode,s.tittel.tekst[0].verdi,'Curriculum · Norway');
  if(r.key==='DK-008')return tile(s.value[0].nummer,s.value[0].titel,'Case '+s.value[0].id);
  if(r.key==='SE-009'){
    const t=s.tables[0];
    return tile(t.id,t.firstPeriod+' – '+t.lastPeriod,t.variableNames.join(' · '));
  }
  if(s.metadataPrefix)return tile('Metadata formats',s.metadataPrefix.join(' · '),'Choose a prefix the repository supports before requesting records.');
  if(r.id==='public-fi-008-2'&&s.result?.[0]?.nimi){
    const theme=s.result[0], stage=flowNode('div','psInspect');
    const pick=evSelect(box,'Theme language',['English','Suomi','Svenska'],i=>{
      stage.replaceChildren();
      tileTheme(['en','fi','sv'][i]);
    });
    function tileTheme(code){
      publicTile(stage,'Project theme',theme.nimi[code],'Use this theme ID in the project search. It stays the same across languages.');
      flowJSON(raw,{teemaUuid:[theme.uuid],size:10},'Project search body · JSON · Example only');
    }
    pick.value='0';tileTheme('en');box.append(stage);return;
  }
  const fields=publicRows(s);
  const labels=fields.map(([name])=>name);
  const hints=Object.fromEntries((r.operations||[]).flatMap(op=>evPairs(op.outputs)));
  const stage=flowNode('div','psInspect');
  function draw(i){
    const [name,value]=fields[i];
    stage.replaceChildren();
    publicTile(stage,name,value,hints[name]||hints[name.replace(/\[\d+\]/g,'[]')]||hints[name.split('.').pop()]||r.provider);
    if(fields.length>1)flowJSON(raw,{field:name,value:fields[i][2]},'Selected field · JSON');
  }
  if(fields.length>1){
    const pick=evSelect(box,'Inspect the example',['All fields',...labels],i=>{
      if(!i){main();flowJSON(raw,s,'Saved fields · JSON')}
      else draw(i-1);
    });
    pick.value='0';
  }
  function main(){
    const priority=n=>/(title|titel|label|prefLabel|tittel|tekst|displayName|Tabellbeskrivelse)/i.test(n)?0:/(name|navn|nimi|value)/i.test(n)?1:2;
    const sorted=fields.slice().sort((a,b)=>priority(a[0])-priority(b[0]));
    if(!sorted.length)return;
    stage.replaceChildren();
    if(r.key==='SE-002'&&s.educationEvents?.length){
      const offer=s.educationEvents[0];
      return publicTile(stage,'Study location',offer.content.locations[0].town,offer.status==='ACTIVE'?'Active listing · Confirm available places with the school.':offer.status);
    }
    if(r.key==='DK-001')return publicTile(stage,'Danish catalog distribution',s[0]['http://purl.org/dc/terms/format'][0]['@value'],'This record describes a spreadsheet. Check the publisher for permission to download it.');
    if(r.id==='public-dk-006-2')return publicTile(stage,'Newspaper archive · '+s[0].timestamp.slice(0,10),s[0].lplace,'OCR quality score · '+s[0].pwa+' · Check the scan before quoting the text.');
    if(s.results?.bindings?.[0]&&['public-no-001','api-0158','api-0319'].includes(r.id)){
      const row=s.results.bindings[0], service=!!row.service, id=(row.dataset||row.service).value;
      return publicTile(stage,service?'Service description':'Dataset identifier',new URL(id).hostname,service?'The identifier points to service metadata. Check the record for a callable endpoint.':'This is a catalog identifier. Open the record to find a download or service.');
    }
    publicTile(stage,sorted[0][0],sorted[0][1],sorted.slice(1,3).map(([n,v])=>n.split('.').pop()+' · '+v).join(' / '));
  }
  main();box.append(stage);
}
function publicPreview(r,box,raw){
  const has=!!r.sample, file=r.kind==='dataset';
  box.dataset.evidenceMode=has?'response':'application';
  const stage=flowNode('div','psPanel');
  const labels=has?['Example','Use cases']:r.concepts.map(c=>c[0]);
  function task(i){
    const [goal,how]=r.concepts[i];

    stage.querySelector('.psTile')?.remove();
    publicTile(stage,file?'Working with this dataset':r.provider,goal,how);
    const guide={goal,how,access:r.access,source:r.url};

    flowJSON(raw,guide,'Use case · JSON');
  }
  flowChoices(box,labels,i=>{
    stage.replaceChildren();
    if(has&&!i)return publicSample(stage,raw,r);
    if(has)evSelect(stage,'Choose a use',r.concepts.map(c=>c[0]),task);
    task(has?0:i);
  });
  box.append(stage);
  return [has?(file?'Inside the file':'Explore an example'):'What you can do',
    has?(r.key==='IN-023'?'Documentation example':'Saved excerpt'):'Guide',r.note||r.summary,r.key==='NO-003'?r.url:(r.sampleSource||r.url)];
}
function publicEvidence(r,panel,editor,gate,live,tailored){
  const file=r.kind==='dataset';
  const proof=flowNode('section','flReferences psProof');
  const label=r.browserCheck?'Default request worked in a local browser':r.check?.valid?'Public read checked':r.check?.http?'Read returned HTTP '+r.check.http:r.key==='IN-023'?'Documentation example':r.sample?'Saved excerpt':'Source reference';
  proof.append(flowNode('h2','','Source and access'),flowNode('p','',esc(r.provider)+' · '+esc(r.country)),
    flowNode('p','',esc(label)+(r.browserCheck?' · '+esc(r.browserCheck):r.check?.at?' · '+esc(r.check.at.slice(0,10)):'')+(r.format?' · '+esc(r.format):'')),
    flowNode('div','',out(r.url,file?'Dataset record':'Provider reference')+(r.extra&&r.extra!==r.url?' · '+out(r.extra,'More information'):'')+
      (r.key!=='NO-003'&&r.sampleSource&&r.sampleSource!==r.url?' · '+out(r.sampleSource,'Example source'):'')));
  if(r.note)proof.append(flowNode('p','',esc(r.note)));
  proof.insertAdjacentHTML('beforeend',providerNotes(r));
  panel.append(proof);
  if(tailored||!editor)return;
  if(file){
    editor.append(flowNode('section','flReferences','<h2>'+esc(r.format||'Dataset')+'</h2>'+para(r.summary)+para(r.note)+out(r.url,'Open at the publisher')));
    return;
  }
  if(!r.operations?.length)return;
  const block=flowNode('section','evRequest psRequest','<h2>Request reference</h2>');
  if(r.providerNote?.contract==='unconfirmed')block.append(flowNode('p','flNotice','Unverified template · Confirm the current resource and fields with the publisher before use.'));
  const body=flowNode('div','evRoute');
  const draw=op=>{
    const address=op===r.operations[0]?r.endpoint:(op.url||new URL(r.endpoint).origin+op.path);
    const group=(title,fields)=>fields?.length?'<h3>'+esc(title)+'</h3><dl>'+evPairs(fields).map(([key,note])=>'<div><dt><code>'+esc(key)+'</code></dt><dd>'+esc(note)+'</dd></div>').join('')+'</dl>':'';
    body.innerHTML='<h3>'+esc(op.title||'Operation')+'</h3><div class="flRoute"><code>'+esc(op.method+' '+address)+'</code></div>'+
      group('Inputs',op.inputs)+group('What comes back',op.outputs)+(op.source&&op.source!==r.url?out(op.source,'Operation documentation'):'');
    const spec=r.specFields?.find(s=>s.method===op.method&&s.route===op.path);
    if(spec){
      const fields=spec.inputs.map(f=>[f.name,[f.location,f.type,f.required?'required':''].filter(Boolean).join(' · ')]);
      const box=flowNode('details','psSchema','<summary>Provider specification · '+fields.length+' input'+(fields.length===1?'':'s')+'</summary>'+
        group('Parameters and body fields',fields)+
        (spec.outputs.length?'<h3>Top-level response fields</h3><p>'+esc(spec.outputs.join(', '))+'</p>':'')+
        '<p>Listed status codes · '+esc(spec.codes.join(', '))+'</p>'+
        '<p>These fields come from the specification. The example uses a selection of them.</p>'+out(spec.url,'Open specification'));
      body.append(box);
    }
    if(r.key==='IN-034'){
      const tested=op===r.operations[0]||op.path==='/data/budget/2025-26/receipts.json';
      body.append(flowNode('p','flNotice',tested?'Returned JSON during review.':'Listed by the publisher. This file was not requested during review.'));
    }
    if(!live&&op===r.operations[0]&&r.checkedURL){
      const example=flowNode('div','psExample','<p>Checked example · Opens at the provider</p>'+out(r.checkedURL,'Open public request'));
      body.append(example);
    }
  };
  if(r.operations.length>1)evSelect(block,'Choose an operation',r.operations.map(o=>o.title+' · '+o.path),i=>draw(r.operations[i]));
  draw(r.operations[0]);
  block.append(body,flowNode('p','flNotice',esc(live?'The tester above runs the prepared example. Selecting a reference here only changes the documentation.':r.check?.valid?'The provider answered a public read. This page uses a saved example.':'Reference only. Check current access and limits before sending a request.')+' '+out(r.url,'Provider guide')));
  editor.append(block);
}
