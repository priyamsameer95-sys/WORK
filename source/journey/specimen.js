// Project only recorded properties into the facts rail. Keyless access and
// the date of an example are independent of a successful live request.
function specimenFacts(r,guide,model){
  const dataset=r.family==='dataset',terms=guide?.access||{};
  const textOf=value=>typeof value==='string'&&value.trim()&&value!=='0'?value.trim():'';
  const date=value=>/^\d{4}-\d{2}-\d{2}$/.test(value)&&Number.isFinite(Date.parse(value))?shortDay(value):textOf(value);
  const provider=guide?.provider||r.publisher||model.by;
  const title=guide?.title||r.service||model.title;
  const source=href(guide?.source)||href(r.docs_url)||href(r.source_url);
  const weather=r.service_id==='community-0'&&!dataset;
  const access=terms.label||model.access||'Check access';
  const format=(dataset&&r.extension&&reportedFormats(r.format).join(' · '))||r.format||(!dataset&&/^(?:json|geojson|xml|csv|svg|html|rss|jsonl|yaml|text|image|pdf)$/i.test(model.info)?model.info:'');
  const primary=[],extra=[];
  function add(rows,label,value,signal=''){
    if(textOf(value))rows.push({label,value:textOf(value),signal});
  }
  add(primary,'Access',access,accessSignal(access));
  if(guide?.maintenance==='unmaintained')add(primary,'Maintenance','Unmaintained','del');
  if(['Failed check','HTTP 401','HTTP 429'].includes(r.review))add(primary,'Previous check',r.review,'del');
  add(primary,'Provider',provider);
  if(!/^check the record format/i.test(format))add(primary,'Format',format);
  const cost=terms.cost||r.cost;
  add(primary,weather?'Cost':cost==='Noncommercial'?'Use':'Pricing',weather?'Free for noncommercial use':cost);
  add(extra,'Rate limit',weather?'10,000 calls/day · 5,000/hour · 600/min':terms.limits||r.limits);
  const licence=terms.licence||r.licence||r.license;
  const knownLicence=!/^(?:unknown|n\/a|unspecified|none|not (?:provided|specified|listed))$/i.test(licence||'')&&licence;
  add(extra,'License',weather?'CC BY 4.0 · Credit required':knownLicence);
  add(extra,dataset&&!guide?'Catalog region':'Coverage',guide?.coverage||model.region||r.area);
  if(dataset&&datasetTitle(r))add(extra,'Source title',r.service);
  if(dataset&&r.code)add(extra,'Source ID',String(r.code));
  if(!dataset&&r.service_id!=='community-868'&&typeof r.cors==='boolean')add(extra,'Listed CORS',r.cors?'Enabled':'Disabled');
  const checked=guide?.evidence?.exampleVerified||guide?.sample?.captured||r.verified;
  if(checked)add(extra,'Example checked',date(checked));
  if(dataset&&date(r.asof))add(extra,'Catalog date',date(r.asof));
  else if(!checked)add(extra,'Catalog snapshot',date(r.snapshot));
  // A directory or catalog can describe many items. Include the record ID
  // when a dataset is identified only by its parent catalog.
  const identifier=dataset&&r.code?' · '+r.code:'';
  const citation=source&&title&&provider&&!/^(?:unspecified|unknown|provider unspecified)$/i.test(provider)
    ?provider+'. '+title+identifier+' ['+(dataset?'Dataset':'API')+']. '+source:'';
  const missing=[!cost&&!weather&&!dataset&&'Pricing',!weather&&!terms.limits&&!r.limits&&!dataset&&'rate limits',
    !weather&&!knownLicence&&'license'].filter(Boolean);
  const note=missing.length?missing.join(', ').replace(/^./,v=>v.toUpperCase()).replace(/, ([^,]+)$/,' and $1')+' unconfirmed. Check provider terms.':'';
  return {primary,extra,source,citation,weather,note};
}

function specimenCitation(links,text){
  const button=document.createElement('button'),fallback=document.createElement('p');
  button.type='button';
  button.textContent='Copy citation';
  fallback.hidden=true;
  fallback.className='specCitation';
  links.append(button,fallback);
  let reset;
  button.onclick=async()=>{
    clearTimeout(reset);
    try{
      await navigator.clipboard.writeText(text);
      if(!button.isConnected)return;
      fallback.hidden=true;
      button.textContent='Copied';
      say('Citation copied');
      reset=setTimeout(()=>{button.textContent='Copy citation'},1600);
    }catch{
      if(!button.isConnected)return;
      fallback.textContent=text;
      fallback.hidden=false;
      const range=document.createRange();
      range.selectNodeContents(fallback);
      const selection=window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      say('Citation selected. Use your device’s Copy command.');
    }
  };
}

function specimenRail(record,links){
  const aside=document.createElement('aside');
  aside.className='specFacts';
  aside.setAttribute('aria-labelledby','specFactsTitle');
  const row=({label,value,signal})=>'<div><dt>'+esc(label)+'</dt><dd><span'+
    (signal?' data-signal="'+esc(signal)+'"':'')+'>'+esc(value)+'</span></dd></div>';
  aside.innerHTML='<h2 id="specFactsTitle">Source facts</h2><dl>'+record.primary.map(row).join('')+'</dl>'+
    (record.extra.length?'<button type="button" class="specMore" aria-expanded="false" aria-controls="specExtra">More details '+svg('down')+'</button>'+
    '<dl id="specExtra">'+record.extra.map(row).join('')+'</dl>':'');
  const more=aside.querySelector('.specMore');
  if(more)more.onclick=()=>{
    const show=more.getAttribute('aria-expanded')!=='true';
    more.setAttribute('aria-expanded',String(show));
    more.firstChild.textContent=show?'Fewer details ':'More details ';
  };
  if(record.note){
    const note=document.createElement('p');
    note.className='specNote';
    note.textContent=record.note;
    aside.append(note);
  }
  const actions=document.createElement('div');
  actions.className='specLinks';
  if(record.citation)specimenCitation(actions,record.citation);
  if(record.weather)actions.insertAdjacentHTML('beforeend',out('https://open-meteo.com/en/pricing','Usage limits')+out('https://open-meteo.com/en/terms','Terms'));
  if(links.length)actions.append(...links);
  else if(record.source)actions.insertAdjacentHTML('beforeend',out(record.source,'Source record'));
  if(actions.childElementCount)aside.append(actions);
  return aside;
}

// Reuse the existing editor, task and export nodes so they keep their state,
// handlers and accessible relationships, including on a variant re-render.
function mountSpecimen(){
  const host=detail.querySelector(':scope > .statsGuide')||detail;
  const intro=host.querySelector(':scope > header');
  if(!intro||host.querySelector(':scope > .specSheet'))return;
  const {r}=view,guide=pilotGuides[guideKey(r)],dataset=r.family==='dataset';
  const index=dataset?r.datasetID:byID.get(r.service_id);
  const model=dataset?modelForDataset(r,index):modelForApi(head[index],index,false);
  const profile=detailProfile(r);
  const record=detailRecord(specimenFacts(r,guide,model),profile,r,model);
  const above=host.querySelector(':scope > .above');
  if(!above?.querySelector('.back'))return;
  const links=[...above.querySelectorAll('a')];
  const context=document.createElement('span');
  context.textContent=[dataset?'Dataset':'API',topicName(model.topic),guide?.title].filter(Boolean).join(' · ');
  above.querySelector('.back').after(context);
  above.classList.add('specPath');
  labelBack();

  const sheet=document.createElement('div'),body=document.createElement('div');
  sheet.className='specSheet';
  body.className='specBody';
  const summary=document.createElement('header');
  summary.className='specSummary';
  // The GitHub card editor updates "header p" as the example changes.
  summary.innerHTML='<h2>What this gives you</h2>';
  summary.append(...intro.querySelectorAll(':scope > p, :scope > .sgStatus'));
  if(summary.childElementCount>1)body.append(summary);
  intro.querySelectorAll(':scope > .sgMeta,:scope > .identityLine,:scope > .byline').forEach(region=>region.remove());
  intro.classList.add('specTitle');
  let actionArea=host.querySelector('.guideAction');
  if(!actionArea){
    const path=host.querySelector('.accessPath');
    const primary=path?.querySelector('a[href]');
    const editor=host.querySelector('#trial,#statsEditor');
    actionArea=document.createElement('div');
    actionArea.className='guideAction';
    if(editor){
      const jump=document.createElement('button');
      jump.type='button';jump.className='run';
      const editable=editor.querySelector('input:not([type=hidden]),select,textarea');
      jump.textContent=editor.id==='statsEditor'?'Edit card':editable?'Edit request':'View request';
      jump.setAttribute('aria-controls',editor.id);
      jump.onclick=()=>{
        const url=editor.querySelector('.endpointText');
        if(!editable&&url)url.open=true;
        const control=!editable&&url?url.querySelector('summary'):
          [...editor.querySelectorAll('input,select,textarea,button.run')].find(el=>!el.disabled&&el.getClientRects().length);
        if(!control)editor.tabIndex=-1;
        (control||editor).focus({preventScroll:true});
        (control||editor).scrollIntoView({block:'center'});
      };
      actionArea.append(jump);
    }else if(primary){
      primary.classList.add('run');
      actionArea.append(primary);
      path.querySelectorAll('.sub:empty').forEach(el=>el.remove());
      if(!profile&&path.classList.contains('noPreset')){
        const access=record.primary.find(row=>row.label==='Access');
        if(access){
          const notice=document.createElement('span');
          notice.textContent=access.value;
          notice.dataset.signal=access.signal;
          actionArea.prepend(notice);
          record.primary=record.primary.filter(row=>row!==access);
        }
        const unavailable=document.createElement('small');
        unavailable.textContent='No sample request listed.';
        actionArea.append(unavailable);
      }
    }
  }
  const group=document.createElement('div');
  group.className='specLead';
  group.append(intro.querySelector('h1'));
  const purpose=summary.querySelector('p:not(.firstUse)');
  if(purpose)group.append(purpose);
  if(summary.childElementCount===1)summary.remove();
  intro.prepend(group);
  if(actionArea.childElementCount)intro.append(actionArea);
  while(intro.nextElementSibling)body.append(intro.nextElementSibling);

  const primaryURL=actionArea.querySelector('a')?.href;
  if(!profile&&primaryURL&&record.source===primaryURL)record.source='';
  const rail=specimenRail(record,links.filter(a=>{
    if(a.href!==primaryURL)return true;
    a.remove();
    return false;
  }));
  sheet.append(rail,body);
  host.append(sheet);
  const preview=body.querySelector('.taskPreview');
  if(preview&&guide){
    body.querySelector('.sgCases h2').textContent='Sample data preview';
    const attachExport=()=>{
      const task=guide.tasks[Number(body.querySelector('[data-task][aria-pressed=true]')?.dataset.task)];
      const sample=task?.sample||guide.sample;
      const bar=preview.querySelector('.sgBar');
      if(!bar||bar.querySelector('.specCSV')||!sample?.columns?.length||!sample.rows?.length)return;
      const save=document.createElement('button');
      save.type='button';
      save.className='specCSV';
      const definitions=sample.kind==='fields';
      save.textContent=definitions?'Download field definitions (CSV)':'Download sample CSV';
      const scope=document.createElement('small');
      scope.textContent=(definitions?'Field descriptions only. Access to records is separate.':'Saved table only. Live results and edits are excluded.')+
        ' '+sample.rows.length+(sample.rows.length===1?' row':' rows')+' · '+sample.columns.join(', ');
      save.onclick=()=>{
        const table={cols:sample.columns.map((name,i)=>[name,i]),rows:sample.rows};
        const file=document.createElement('a');
        file.href=URL.createObjectURL(new Blob([tableCSV(table)],{type:'text/csv;charset=utf-8'}));
        file.download='common-indices-'+guide.stableId+(definitions?'-fields.csv':'-sample.csv');
        document.body.append(file);
        file.click();
        file.remove();
        setTimeout(()=>URL.revokeObjectURL(file.href),10000);
      };
      bar.append(save,scope);
    };
    attachExport();
    new MutationObserver(attachExport).observe(preview,{childList:true});
  }
  // The original editor refreshes #develop on every input change. Keep the
  // same node so source code and the active request never diverge.
  const snippets=body.querySelector('#develop');
  const codeButton=body.querySelector('#viewCode');
  if(snippets&&codeButton){
    const target=document.createElement('section');
    target.className='specCode';
    target.innerHTML='<h2 tabindex="-1">Use it immediately</h2>';
    if(body.querySelector('.directTrial'))target.querySelector('h2').textContent='Code for the preset request';
    snippets.hidden=false;
    target.append(snippets);
    (body.querySelector('.taskControls')||body.querySelector('#trial')).after(target);
    view.lang='cURL';
    syncCode();
    codeButton.removeAttribute('aria-expanded');
    codeButton.querySelector('span').textContent='Go to code';
    codeButton.onclick=()=>{
      target.querySelector('h2').focus({preventScroll:true});
      target.scrollIntoView({block:'start'});
    };
  }
  const panel=body.querySelector('#responsePanel');
  if(panel){
    const receipt=document.createElement('div');
    receipt.innerHTML='<dt>Last request</dt><dd><span data-signal="get"></span></dd>';
    if(body.querySelector('.directTrial'))receipt.querySelector('dt').textContent='Last preset request';
    const ctx=view;
    const reflect=()=>{
      const response=ctx.response;
      if(panel.querySelector('.liveFlag')&&response&&!response.saved&&response.http){
        receipt.querySelector('span').dataset.signal='get';
        receipt.querySelector('span').textContent='HTTP '+response.http+
          (Number.isFinite(response.elapsed)?' · '+response.elapsed+' ms':'');
        rail.querySelector('dl').prepend(receipt);
      }else if(response?.error&&panel.querySelector('.tryError')){
        const state=receipt.querySelector('span');
        state.textContent='Preview unavailable';
        state.dataset.signal='del';
        rail.querySelector('dl').prepend(receipt);
      }else receipt.remove();
    };
    reflect();
    new MutationObserver(reflect).observe(panel,{childList:true});
  }
  mountDetailFlow({host,intro,above,context,group,actionArea,rail,sheet,body,record,guide,model,r,profile});
}
