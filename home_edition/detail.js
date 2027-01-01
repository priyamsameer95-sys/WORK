function recordValue(record,label){
  return [...record.primary,...record.extra].find(field=>field.label===label)?.value;
}
function mountDetailFlow(x){
  const {sheet,above,group,context,intro,body,rail,actionArea,model,guide,r,record,profile:p}=x;
  const ctx=view,dataset=r.family==='dataset';
  const doc=!dataset&&r.documentation;
  const enriched=doc&&!p&&!guide;
  const trial=body.querySelector('#trial'),stats=body.querySelector('#statsEditor');
  const manual=body.querySelector(':scope > .directTrial'),path=body.querySelector(':scope > .accessPath');
  const direct=manual&&(!manual.matches('details')||manual.querySelector('#publicURL')?.value);
  const request=(dataset&&r.key==='public')||trial||stats||p?.request||direct||(enriched&&doc.operations?.length)||path?.querySelector('.endpoint,.variant,[data-act="see-ops"]')||
    (r.extension&&!dataset&&r.url&&r.method);
  const steps=flowSections({...x,request});
  const menu=flowNode('div','flMenu');
  menu.setAttribute('role','tablist');
  menu.setAttribute('aria-label',dataset?'Dataset details':'API details');

  const panels={},tabs={};
  const mobile=flowNode('select','flSwitch',steps.map(([key,label],i)=>
    '<option value="'+key+'">'+String(i+1).padStart(2,'0')+' '+esc(label)+'</option>').join(''));
  mobile.setAttribute('aria-label','Detail section');
  mobile.onchange=()=>select(mobile.value,false,mobile);
  const canvas=stats?.querySelector('.sgCanvas');
  let requestOpener;
  function select(key,jump=false,opener=null){
    if(key==='request'&&opener)requestOpener=opener;
    if(!Object.hasOwn(panels,key))key='overview';
    ctx.detailStep=key;
    updateRecordHeading(key);
    mobile.value=key;
    if(canvas){
      if(key==='request')panels.request.querySelector('.flEmbed h2').after(canvas);
      else stats.prepend(canvas);
    }
    for(const [id] of steps){
      const active=id===key;
      panels[id].hidden=!active;
      tabs[id].tabIndex=active?0:-1;
      tabs[id].setAttribute('aria-selected',String(active));
    }
    if(jump){
      const compactRequest=r.service_id==='community-0'&&key==='request'&&matchMedia('(max-width:600px)').matches;
      const invalid=compactRequest&&panels[key].querySelector('[aria-invalid=true]');
      const collapsedInputs=invalid&&panels[key].querySelector('#trialInputToggle[aria-expanded="false"]');
      if(collapsedInputs)collapsedInputs.click();
      const target=invalid||(compactRequest&&panels[key].querySelector('#goLive:not([hidden]):not(:disabled)'))||
        panels[key].querySelector('input:not([type=hidden]):not(:disabled),select:not(:disabled),#goLive:not([hidden])')||panels[key];
      target.focus({preventScroll:true});
      if(invalid)invalid.scrollIntoView({block:'center'});
      else panels[key].scrollIntoView({block:compactRequest?'start':'nearest'});
    }
  }
  steps.forEach(([key,label],i)=>{
    const tab=flowNode('button','',`<span aria-hidden="true">${String(i+1).padStart(2,'0')}</span>${esc(label)}`);
    tab.type='button';
    tab.id='flTab-'+key;
    tab.setAttribute('role','tab');
    const panel=flowNode('section','flPanel');
    panel.id='flPanel-'+key;
    panel.setAttribute('role','tabpanel');
    panel.setAttribute('aria-labelledby',tab.id);
    panel.tabIndex=0;
    tab.setAttribute('aria-controls',panel.id);
    tab.onclick=()=>{
      select(key,false,tab);
      if(main.getBoundingClientRect().top<0)main.scrollIntoView({block:'start'});
    };
    tab.onkeydown=e=>{
      const next={Home:0,End:steps.length-1,ArrowLeft:i-1,ArrowUp:i-1,ArrowRight:i+1,ArrowDown:i+1};
      if(!Object.hasOwn(next,e.key))return;
      e.preventDefault();
      const id=steps[(next[e.key]+steps.length)%steps.length][0];
      select(id,false,tabs[id]);
      tabs[id].focus();
    };
    menu.append(tab);
    tabs[key]=tab;
    panels[key]=panel;
  });
  sheet.classList.add('flSheet');
  if(r.service_id==='community-0')sheet.classList.add('flWeather');
  const main=flowNode('div','flMain');
  context.className='flContext';
  context.innerHTML=(dataset?resultIcon('dataset'):svg('source'))+(dataset?'Dataset':typeof publicEntry==='function'&&publicEntry(r)?.kind==='restricted'?'Access reference':'API')+' <span>/</span> '+esc(topicName(model.topic))+
    ' <span>·</span> '+(guide?'Reviewed guide':p?.sources?'Provider sources':doc?esc(evidenceName(doc)):'Catalog record');

  const title=group.querySelector('h1');
  if(p?.title||guide||model.evidence.displayTitle)title.textContent=p?.title||guide?.title||model.title;
  if(enriched&&doc.purpose){
    const desc=group.querySelector('p')||group.appendChild(document.createElement('p'));
    desc.textContent=doc.purpose;
  }
  if(p?.summary||guide){
    const desc=group.querySelector('p')||group.appendChild(document.createElement('p'));
    desc.textContent=p?.rainSummary&&body.querySelector('[data-task="1"][aria-pressed=true]')?p.rainSummary:p?.summary||guide.outcome;
  }
  const button=flowNode('button','run');
  button.type='button';
  const primary=flowNode('div','guideAction flPrimary');
  primary.append(button);
  intro.append(primary);
  if(cardLive&&trial&&p?.visual==='art')ctx.pickExample?.(0,{q:'monet'});
  const first=panels.overview,evidence=panels.sources,editor=panels.request,gate=panels.access;
  const sample=flowNode('section','flSample');
  const workspace=body.querySelector(':scope > .sgWorkspace');
  const taskPreview=workspace?.querySelector('.taskPreview');
  if(!stats){
    first.append(sample);
    flowPreview(sample,x);
  }
  if(p?.uses?.length){
    first.append(flowNode('div','flUses','<h3>What you can build</h3>'+asList(p.uses)));
  }
  if(stats){
    workspace.querySelector('.sgCases').addEventListener('click',()=>{title.textContent=guide.title});
  }
  if(taskPreview){
    // Keep the previous guide table, original excerpt, and CSV export accessible.
    const original=flowNode('details','flOriginal','<summary>'+(p?.forecast?'Original guide example and CSV':'Guide example and downloads')+'</summary>');
    taskPreview.before(original);
    original.append(taskPreview);
    const cases=workspace.querySelector('.sgCases');
    cases.querySelector('h2').textContent='What you can do';
    workspace.querySelector('.nextStep').after(original);
    cases.addEventListener('click',event=>{
      if(!event.target.closest('[data-task]'))return;
      flowPreview(sample,x);
      if(p?.forecast){
        group.querySelector('p').textContent=cases.querySelector('[data-task="1"]')?.getAttribute('aria-pressed')==='true'?
          p.rainSummary:p.summary;
      }
    });
  }

  if(editor)flowRequest(p,editor);
  const workbook=typeof publicEntry==='function'&&publicEntry(r);
  if(workbook)publicEvidence(workbook,evidence,editor,gate,Boolean(trial),Boolean(p||guide));
  if(enriched&&!(typeof publicEntry==='function'&&publicEntry(r))){
    evidenceLinks(evidence,doc);
    if(!trial&&editor&&doc.operations?.length)evRequest(editor,doc);
  }
  if(gate){
    const title=p?.accessTitle||(dataset?'Access the files':'Get access');
    gate.innerHTML='<h2>'+esc(title)+'</h2>';
    if(p?.steps){
      gate.insertAdjacentHTML('beforeend','<ol>'+p.steps.map(v=>'<li>'+esc(v)+'</li>').join('')+'</ol>'+out(p.accessLink[1],p.accessLink[0]));
    }else{
      const method=doc?.access||(r.extension&&r.auth?r.auth:guide?.access?.label||model.access);
      gate.insertAdjacentHTML('beforeend',para(method+'. '+(dataset?'Check the publisher’s download instructions.':'Set up access with the provider. Keep credentials on your server.'))+
        out(r.signup_url||r.docs_url,'Provider instructions'));
    }
    gate.append(flowNode('p','flNotice','Common Indices is free and non-monetized. Provider fees, limits and terms apply separately.'));
  }
  if(p?.sources){
    evidence.append(flowNode('div','flReferences','<h2>Source evidence</h2>'+
      p.sources.map(([label,url,note])=>'<div>'+out(url,label)+para(note)+'</div>').join('')));
  }
  if(doc?.check)evCheckNotice(doc.check,evidence,trial&&editor);
  evidence.append(rail);
  const controls=body.querySelector(':scope > .taskControls');
  if(controls&&trial)controls.hidden=false;
  if(stats){
    // Keep the saved SVG and case selector visible before editing.
    const edit=flowNode('section','flEmbed','<h2>Edit your card</h2>');
    edit.append(stats.querySelector('form'),stats.querySelector('.sgEmbed'));
    editor.append(edit);
    stats.id='statsPreview';
    edit.id='statsEditor';
  }
  for(const child of [...body.children]){
    // The reviewed request reference replaces legacy request fragments. Otherwise
    // obsolete field names can appear alongside the current provider contract.
    if(workbook&&!guide&&!p&&child.matches('.accessPath,.reference,.part'))continue;
    if(child.matches('.scopeWarning,.whyGuide'))main.append(child);
    else if(child.matches('.sgWorkspace,.specSummary,.linkedProducts'))first.append(child);
    else if(editor&&child.matches('.taskControls,#trial,.specCode,.directTrial'))editor.append(child);
    else if(child===path){
      if(p?.visual)continue;
      if(gate&&child.querySelector('#access'))gate.append(child.querySelector('#access'));
      if(gate&&child.classList.contains('noPreset'))continue;
      if(editor&&!trial)editor.append(child);
      else if(gate){
        if(r.extension||child.querySelector('.readerTip,.sub:not(:empty)')||r.review==='Failed check')gate.append(child);
      }
      else evidence.append(child);
    }else if(child.matches('.reference')&&editor){
      for(const fold of [...child.children]){
        if(fold.querySelector('#inputs,#request,#outputs,#sample,#liveParams,#liveFields,#endpoints,#replays,#routes'))editor.append(fold);
      }
      if(child.childElementCount)evidence.append(child);
    }else if(child.matches('.part')&&r.extension&&editor&&!dataset&&/^(Access|Inputs|Outputs)$/.test(child.querySelector('h2')?.textContent))editor.append(child);
    else evidence.append(child);
  }
  if(workbook&&editor&&trial&&editor.querySelector('.psRequest')){
    editor.append(editor.querySelector('.psRequest'));
  }
  // A manually pasted GET has no relation to a documented POST or signed
  // operation. Keep those examples as local templates.
  if(p?.visual==='palette')manual?.remove();
  if(gate&&!p&&actionArea.querySelector('a')?.href===gate.querySelector('a')?.href)actionArea.replaceChildren();
  if(!request&&!gate&&actionArea.querySelector('a')){
    primary.replaceChildren(actionArea.querySelector('a'));
  }else if(!p?.visual&&!guide&&actionArea.querySelector('a'))evidence.append(actionArea);
  else actionArea.remove();
  if(button.isConnected){
    const key=request?'request':gate?'access':'sources';
    const live=cardLive&&(trial||direct);
    button.textContent=stats?'Edit card':request?(dataset?'File details':live?'Try API':'View request'):gate?'Get access':'View source';
    if(live&&!dataset)button.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M6 4v16l13-8Z"/></svg>');
    button.setAttribute('aria-controls',panels[key].id);
    button.onclick=()=>select(key,true,button);
  }
  const actions=flowNode('div','flFoot');
  const decision=flowDecision(x,primary.querySelector('a')?.href);
  evidence.prepend(...flowFacts(x));
  const save=evidence.querySelector('[aria-describedby="guideExportScope"]');
  if(save){
    const label=evidence.querySelector('#guideExportScope');
    actions.append(save);
    if(label)actions.append(label);
  }
  if(actions.childElementCount)first.append(actions);
  body.replaceChildren(...Object.values(panels));
  const tools=decision.querySelector('.flFoot');
  const documented=decision.querySelector('details');
  const facts=flowNode('section','ci-record-source');
  const heading=flowNode('h2','','Source details');
  const list=flowNode('dl','ci-record-facts');
  const publisher=recordValue(record,'Provider')||model.evidence.originalPublisher||model.by;
  const recordId=r.code||r.service_id||model.evidence.id;
  const isForecast=Boolean(p?.forecast);
  if(isForecast&&!first.querySelector('[data-task="1"][aria-pressed="true"]')){
    group.querySelector('p').textContent='Hourly forecasts for temperature, rainfall and wind worldwide.';
  }
  const hasSample=Boolean(guide||p?.visual||p?.forecast||p?.files||r.documentation?.sample||r.example||
    (view.options?.[view.i]?.url && Object.hasOwn(examples,view.options[view.i].url)));
  const brief=[dataset?'Dataset':'API',publisher===title.textContent?recordValue(record,'Coverage')||model.country:publisher,
    dataset?recordId:''].filter(Boolean).join(' · ');
  const source=primary.querySelector('a')?.href||catalogSource(model.evidence.source_url)||catalogSource(record.source);
  const canOpen=dataset||!request;
  if(source&&canOpen){
    const label=publisher&&publisher.length<=28?'Open at '+publisher:'Open provider page';
    const provider=flowNode('a','run ci-record-primary');
    provider.href=source;
    provider.target='_blank';
    provider.rel='noopener noreferrer';
    provider.dataset.ciAction='open_original_source';
    provider.textContent=label+' ↗';
    primary.replaceChildren(provider);
  }else if(button.isConnected&&!dataset&&request&&!stats){
    button.textContent='Inspect request';
  }
  const useAI=flowNode('a','ci-record-ai');
  useAI.href='/agents?source='+encodeURIComponent(title.textContent);
  useAI.dataset.useAi='';
  useAI.dataset.aiTitle=title.textContent;
  useAI.dataset.aiProvider=publisher||'';
  useAI.dataset.aiId=recordId||'';
  useAI.innerHTML='<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v5m8-5v5M6 8h12v4a6 6 0 0 1-12 0V8m6 10v1a3 3 0 0 1-3 3H7"/></svg>Use with AI';
  primary.append(useAI);
  primary.classList.add('ci-record-actions');
  context.classList.add('ci-record-meta');
  context.textContent=brief;
  const back=above.querySelector('.back');
  const pathActions=[...above.querySelectorAll('a,button')].filter(node=>node!==back);
  above.replaceChildren(back);
  const condition=isForecast?'No key for non-commercial use. Provider limits apply.':
    model.evidence.accessNote||recordValue(record,'Access')||model.access;
  if(condition){
    const restriction=flowNode('p','ci-record-restriction');
    restriction.textContent=condition;
    group.append(restriction);
  }
  const coverage=recordValue(record,'Coverage')||(!dataset?model.country:'');
  const health=healthName(model.evidence.health_status);
  for(const [label,value] of [['Provider',publisher],['Coverage',coverage],['Identifier',recordId],
    ['Evidence',isForecast?'Saved forecast':hasSample?'Saved example':dataset?'Metadata only':'Catalogue entry'],
    ['Health',health],['Reuse',model.evidence.spdx||(isForecast?'Check provider terms':'')]]){
    if(!value)continue;
    const field=flowNode('div','','<dt>'+esc(label)+'</dt><dd dir="auto">'+esc(value)+'</dd>');
    list.append(field);
  }
  facts.append(heading,list);
  if(tools){
    const sourceLink=tools.querySelector('a[data-ci-action="open_original_source"]');
    if(canOpen)sourceLink?.remove();
    else if(sourceLink)sourceLink.textContent='Provider page ↗';
    const more=flowNode('details','ci-record-fields','<summary>More source actions</summary>');
    const secondary=flowNode('div','flFoot');
    for(const child of [...tools.children]){
      if(!child.matches('button[data-ci-action],button[data-home-panel],a[href^="/record/"],a[href^="/directory/guides"]'))continue;
      secondary.append(child);
    }
    for(const action of pathActions){
      const target=action.getAttribute('href');
      if(!target||!Array.from(secondary.querySelectorAll('a')).some(link=>link.getAttribute('href')===target))secondary.append(action);
    }
    more.append(secondary);
    facts.append(tools,more);
  }
  if(documented)facts.append(documented);
  for(const child of [...decision.children])evidence.prepend(child);
  const activity=flowNode('section','ci-record-main');
  const overview=flowNode('div','ci-record-evidence');
  const metadata=dataset&&!hasSample;
  if(metadata)overview.classList.add('ci-record-metadata');
  if(!hasSample){
    const fields=flowNode('details','ci-record-fields','<summary>Record fields</summary>');
    fields.append(...first.children);
    if(metadata){
      overview.append(facts,fields);
    }else{
      activity.append(flowNode('h2','','Catalogue entry'),fields);
      overview.append(activity,facts);
    }
  }else{
    activity.append(...first.children);
    overview.append(activity,facts);
  }
  first.append(overview);
  const sectionNav=flowNode('div','ci-record-sections');
  sectionNav.append(menu,mobile);
  const hero=flowNode('div','ci-record-hero');
  hero.dataset.artTopic=model.topic||'';
  hero.append(context,intro);
  const overviewTitle=title.textContent;
  const requestBack=flowNode('button','back ci-record-return');
  requestBack.hidden=true;
  requestBack.type='button';
  requestBack.textContent='← '+overviewTitle;
  requestBack.onclick=()=>{
    select('overview');
    const target=requestOpener?.isConnected?requestOpener:title;
    target.focus();
    if(primary.contains(target)||target===title)window.scrollTo(0,0);
  };
  function updateRecordHeading(key){
    const editing=key==='request';
    const forecastEditing=editing&&isForecast;
    above.hidden=editing;
    requestBack.hidden=!editing;
    sheet.dataset.recordSection=key;
    title.textContent=forecastEditing?'Hourly forecast':overviewTitle;
    context.textContent=forecastEditing?'GET · api.open-meteo.com':brief;
    primary.hidden=editing;
  }
  main.prepend(above,requestBack,hero);
  main.append(body,sectionNav);
  sheet.classList.add('ci-record-edition');
  sheet.replaceChildren(main);
  const well=guide?.stableId==='water-001'&&editor&&new URLSearchParams(location.hash.slice(1)).get('task')==='well';
  if(well){
    const scope=flowNode('section','flNotice wellScope',
      '<strong>Quarterly levels · Rajasthan example</strong><p>Five years of observations are unverified. Check one well across comparable quarters. Station 6 PB in Bikaner recorded 17.55 m on 10 January 2021. The catalog saved this single reading on 20 December 2026.</p>'+
      '<label>Period to check <select><option value="">Choose a period</option><option value="rolling">Past five years</option><option value="calendar">Five complete calendar years</option></select></label>'+
      '<div role="status">The request searches records by place. It does not verify a time series.</div>');
    const period=scope.querySelector('select'),note=scope.querySelector('[role=status]');
    const describePeriod=()=>{
      const now=new Date(),year=now.getUTCFullYear();
      const start=new Date(now);
      start.setUTCFullYear(year-5);
      if(start.getUTCMonth()!==now.getUTCMonth())start.setUTCDate(0);
      const range=period.value==='calendar'?(year-5)+'–'+(year-1):
        period.value==='rolling'?start.toISOString().slice(0,10)+' to '+now.toISOString().slice(0,10):'';
      note.textContent=range?range+' · Check dates and missing quarters in the returned rows. This choice is a reminder and does not filter the request.':'The request searches records by place. It does not verify a time series.';
    };
    period.value=history.state?.checkPeriod||'';
    describePeriod();
    period.onchange=()=>{history.replaceState({...history.state,checkPeriod:period.value},'');describePeriod()};
    intro.after(scope);
    button.textContent='Review request';
  }
  const requestLink=new URLSearchParams(location.hash.slice(1)).get('section')==='request';
  select(ctx.detailStep||(well||requestLink&&editor?'request':'overview'));
}
