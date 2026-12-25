function mountDetailFlow(x){
  const {sheet,above,group,context,intro,body,rail,actionArea,model,guide,r,profile:p}=x;
  const ctx=view,dataset=r.family==='dataset';
  const doc=!dataset&&r.documentation;
  const enriched=doc&&!p&&!guide;
  const trial=body.querySelector('#trial'),stats=body.querySelector('#statsEditor');
  const manual=body.querySelector(':scope > .directTrial'),path=body.querySelector(':scope > .accessPath');
  const direct=manual&&(!manual.matches('details')||manual.querySelector('#publicURL')?.value);
  const request=(dataset&&r.key==='public')||trial||stats||p?.request||direct||(enriched&&doc.operations?.length)||path?.querySelector('.endpoint,.variant,[data-act="see-ops"]')||
    (r.extension&&!dataset&&r.url&&r.method);
  const steps=flowSections({...x,request});
  const nav=flowNode('div','flNav'),menu=flowNode('div','flMenu');
  menu.setAttribute('role','tablist');
  menu.setAttribute('aria-label',dataset?'Dataset details':'API details');
  menu.setAttribute('aria-orientation','vertical');
  const panels={},tabs={};
  const mobile=flowNode('select','flSwitch',steps.map(([key,label],i)=>
    '<option value="'+key+'">'+String(i+1).padStart(2,'0')+' '+esc(label)+'</option>').join(''));
  mobile.setAttribute('aria-label','Detail section');
  mobile.onchange=()=>select(mobile.value);
  const canvas=stats?.querySelector('.sgCanvas');
  function select(key,jump=false){
    if(!Object.hasOwn(panels,key))key='overview';
    ctx.detailStep=key;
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
    const tab=flowNode('button','',`<span>${String(i+1).padStart(2,'0')}</span>${esc(label)}`);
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
      select(key);
      if(main.getBoundingClientRect().top<0)main.scrollIntoView({block:'start'});
    };
    tab.onkeydown=e=>{
      const next={Home:0,End:steps.length-1,ArrowLeft:i-1,ArrowUp:i-1,ArrowRight:i+1,ArrowDown:i+1};
      if(!Object.hasOwn(next,e.key))return;
      e.preventDefault();
      const id=steps[(next[e.key]+steps.length)%steps.length][0];
      select(id);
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
  nav.append(above,menu,mobile);
  const title=group.querySelector('h1');
  if(p?.title||guide)title.textContent=p?.title||guide.title;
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
    button.onclick=()=>select(key,true);
  }
  const actions=flowNode('div','flFoot');
  if(x.record.citation)specimenCitation(actions,x.record.citation);
  const save=evidence.querySelector('[aria-describedby="guideExportScope"]');
  if(save){
    const label=evidence.querySelector('#guideExportScope');
    actions.append(save);
    if(label)actions.append(label);
  }
  if(actions.childElementCount)first.append(actions);
  body.replaceChildren(...Object.values(panels));
  main.prepend(context,intro,...flowFacts(x));
  main.append(body);
  sheet.replaceChildren(nav,main);
  select(ctx.detailStep);
}

// Profiles enrich the UI only. Eligibility is still enforced by the tester.
function detailProfile(r){
  const key=r.family==='dataset'?r.key+':'+r.code:r.service_id;
  return Object.hasOwn(detailProfiles,key)?detailProfiles[key]:null;
}
function detailRecord(record,p,r,model){
  if(!p){
    for(const [label,value] of [['Access',r.documentation?.access],['Format',r.documentation?.format]]){
      if(!value)continue;
      record.primary=record.primary.filter(field=>field.label!==label);
      record.primary.push({label,value,signal:label==='Access'?accessSignal(value):''});
    }
    if(r.documentation?.provider){
      const provider=record.primary.find(v=>v.label==='Provider');
      if(provider)provider.value=r.documentation.provider;
      if(record.source)record.citation=[r.documentation.provider,model.title,record.source].join('. ');
    }
    // A repository host is evidence of where we found a listing, not authorship.
    const provider=record.primary.find(x=>x.label==='Provider');
    if(provider&&/^(?:www\.)?github(?:\.com)?$/i.test(provider.value)){
      provider.label='Documentation host';
      record.citation=record.source?[model.title,record.source].join('. '):'';
    }
    return record;
  }
  for(const [label,value] of Object.entries({Access:p.access,Provider:p.provider,Format:p.format,Pricing:p.cost,'Rate limit':p.limits,License:p.licence})){
    if(!value)continue;
    const list=['License','Rate limit'].includes(label)?'extra':'primary';
    record[list]=record[list].filter(v=>v.label!==label);
    record[list].push({label,value,signal:label==='Access'?accessSignal(value):''});
  }
  if(p.sources?.length){
    record.source=href(p.sources[0][1]);
    record.citation=p.citation||[p.provider||r.publisher||model.by,p.title||r.service,record.source].filter(Boolean).join('. ');
    record.note=p.note||'';
  }
  return record;
}
function flowSections({r,guide,model,profile,request}){
  const terms=guide?.access;
  const auth=String(terms?.label||r.documentation?.access||model.access||r.access||'').trim();
  const gated=profile?.steps?.length||terms?.keyRequired||terms?.download||
    (!/^(?:no (?:api )?key|keyless|none|check access|unknown|public|open access)/i.test(auth)&&
      /key|oauth|ticket|restricted|paid access|register|registration|participat|approval|sign[- ]?in|login|account|credential|authori[sz]|token|partner|subscription/i.test(auth));
  const tabs=[['overview','First impression']];
  if(request)tabs.push(['request',r.family==='dataset'?'File details':'First request']);
  if(gated)tabs.push(['access',profile?.accessTitle||(r.family==='dataset'?'File access':'Access & keys')]);
  tabs.push(['sources','Source evidence']);
  return tabs;
}
function flowNode(tag,cls,html=''){
  const node=document.createElement(tag);
  node.className=cls;
  node.innerHTML=html;
  return node;
}
function flowJSON(box,data,label='JSON'){
  const source=JSON.stringify(data,null,2);
  const html=source.split(/("(?:[^"\\]|\\.)*"(?:\s*:)?|\b(?:null|true|false|-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\b)/gi)
    .map((v,i)=>i%2?'<span class="'+(v.endsWith(':')?'flKey':v.startsWith('"')?'flString':'flValue')+'">'+esc(v)+'</span>':esc(v)).join('');
  box.innerHTML='<div class="flBar"><b>'+esc(label)+'</b><button type="button"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 9h11v12H9zM15 6V3H4v12h2"/></svg><span>Copy JSON</span></button></div>'+
    '<pre tabindex="0" role="region" aria-label="'+esc(label)+'">'+html+'</pre>';
  const button=box.querySelector('button');
  button.onclick=()=>copyText(button,box.querySelector('pre'),button.querySelector('span'));
}
function flowChoices(box,labels,change,initial=0,css=''){
  const group=flowNode('div','flChoices '+css);
  const controls=labels.map((label,i)=>{
    const b=flowNode('button','',esc(label));
    b.type='button';
    b.onclick=()=>select(i);
    group.append(b);
    return b;
  });
  function select(i){
    controls.forEach((b,k)=>b.setAttribute('aria-pressed',String(k===i)));
    change(i);
  }
  box.append(group);
  select(initial);
  return controls;
}
function flowFacts(x){
  const {record,profile:p,r,guide,model}=x;
  const dataset=r.family==='dataset',find=name=>[...record.primary,...record.extra].find(v=>v.label===name)?.value;
  const access=p?.access||find('Access')||model.access;
  const cost=p?.cost||find('Cost')||find('Pricing')||find('Use');
  const limit=find('Rate limit');
  const price=cost||limit;
  const method=p?.method||r.method||guide?.operations?.[0]?.method||(view.options[0]&&(view.options[0].method||'GET'))||
    (r.documentation?.operations?.length===1?r.documentation.operations[0].method:'');
  const format=p?.format||find('Format')||view.options[0]?.format?.toUpperCase();
  const observed=find('Example checked');
  const date=find('Catalog date')||find('Catalog snapshot');
  const row=flowNode('div','flFacts');
  const fields=[
    ['Access',access==='No API key required'?'No key needed':access,p?.steps?.join(' ')||'Access applies to the listed operation. Check provider terms before using the data.'],
    dataset?['License',find('License'),'Check reuse and attribution terms with the publisher.']:
      ['Price & limits',price?.length>54?'See provider limits':price,'Common Indices is free and non-monetized. Providers set their own fees and quotas. '+(limit||'No quota confirmed.')],
    [dataset?'Format':method&&!format?'Method':'Response',dataset?format:[method,format].filter(Boolean).join(' · '),r.protocol?'This operation returns catalog metadata. File access is separate.':'The format describes the listed example or record. Other operations can differ.'],
    [p?.visual==='files'?'Dataset date':p?.checked||find('Previous check')?'Last check':observed?'Saved example':date?'Catalog date':'Evidence',
      p?.checked||find('Previous check')||observed||date||(p?.sources?'Provider sources':guide?'Reviewed guide':r.documentation?evidenceName(r.documentation):'Catalog record'),
      'Dates describe a past check or record. Open Source evidence to inspect the references.']
  ];
  const info=flowNode('div','flInfo');
  info.hidden=true;
  info.id='flInfo';
  const factButtons=[];
  fields.forEach(([label,value,why],i)=>{
    const b=flowNode('button','',`<span class="flLabel">${esc(label)} <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M10 9v5M10 5v2"/></svg></span><strong>${i===0&&access==='No API key required'?resultIcon('unlocked'):''}${esc(value||'Unconfirmed')}</strong>`);
    b.type='button';
    if(i===0&&access==='No API key required')b.classList.add('flOpen');
    b.setAttribute('aria-expanded','false');
    b.setAttribute('aria-controls',info.id);
    b.onclick=()=>{
      const open=b.getAttribute('aria-expanded')==='false';
      for(const other of factButtons)other.setAttribute('aria-expanded',String(open&&other===b));
      info.textContent=why;
      info.hidden=!open;
    };
    factButtons.push(b);
    row.append(b);
  });
  if(r.service_id==='community-0'){
    const extra=factButtons.slice(1);
    extra.forEach((button,index)=>{
      button.classList.add('flFactSecondary');
      button.id='flFact-'+index;
    });
    const more=flowNode('button','flFactsToggle','More facts');
    more.type='button';
    more.setAttribute('aria-expanded','false');
    more.setAttribute('aria-controls',extra.map(button=>button.id).join(' '));
    row.dataset.collapsed='true';
    more.onclick=()=>{
      const expanded=more.getAttribute('aria-expanded')==='false';
      more.setAttribute('aria-expanded',String(expanded));
      more.textContent=expanded?'Fewer facts':'More facts';
      row.dataset.collapsed=String(!expanded);
      if(!expanded){
        for(const button of factButtons)button.setAttribute('aria-expanded','false');
        info.hidden=true;
      }
    };
    row.insertBefore(more,extra[0]);
  }
  return [row,info];
}
function flowRequest(p,target){
  if(!p?.request&&!p?.requestHint)return;
  const note=flowNode('section','flTemplate');
  if(p.request)note.innerHTML='<h2>'+(p.visual==='files'?'Read the file list':'Request template')+'</h2>'+code(p.request,'Copy template');
  if(p.fileLink)note.insertAdjacentHTML('beforeend',out(p.fileLink[1],p.fileLink[0]));
  if(p.requestHint)note.append(flowNode('p','',esc(p.requestHint)));
  if(p.visual==='network'){
    note.append(flowNode('h3','','Search message · excerpt'),flowNode('div','',code(p.flow[0].excerpt,'Copy JSON')));
    note.append(flowNode('p','','In the callback, look under <code>'+esc(p.flow[2].itemPath)+'</code> for products.'));
  }
  if(p.visual==='palette'){
    const snippet=flowNode('div','');
    flowChoices(note,['From scratch','Two starting colors'],i=>snippet.innerHTML=code(p.seeds[i],'Copy JSON'));
    note.append(snippet);
  }
  target.append(note);
}

function flowGuideVisual(box,raw,s,excerpt,id){
  const data=excerpt?.data;
  if(data)flowJSON(raw,data,'Saved JSON excerpt');
  if(id==='community-470'&&data?.rates?.INR)return flowRate(box,data);
  if(id==='community-0'&&data?.hourly)return flowChart(box,data);
  const reading=flowNode('div','flReading');
  reading.setAttribute('aria-live','polite');
  if(id==='sat-3simg_l2b_cmk:3SIMG_L2B_CMK'&&s.rows?.length){
    const [file,start,end]=s.rows[0];
    flowChoices(box,['UTC','India time'],i=>{
      const local=t=>new Date('2000-01-01T'+t+':00Z').getTime()+i*19800000;
      const hhmm=t=>new Date(local(t)).toISOString().slice(11,16);
      reading.innerHTML='<div class="flLabel">File '+esc(file)+' · 20 Dec 2026</div><div class="flMetric"><strong>'+hhmm(start)+' – '+hhmm(end)+'</strong></div><p>30-minute observation window · '+(i?'IST':'UTC')+'</p>';
    });
  }else if(s.kind==='number'){
    box.innerHTML='<div class="flLabel">'+esc(s.caption.split(' · ')[0])+'</div><div class="flMetric"><strong>'+esc(s.value)+' '+esc(s.unit)+'</strong></div>';
    flowChoices(box,['Observation','Recorded at'],i=>reading.textContent=i?s.observed:s.caption);
  }else{
    flowChoices(box,s.rows.map(row=>String(row[0])),i=>{
      reading.innerHTML=s.columns.slice(1).map((name,j)=>'<div class="flLabel">'+esc(name)+'</div><strong>'+esc(s.rows[i][j+1]??'Missing')+'</strong>').join('');
    },0,'flList');
  }
  box.append(reading);
  if(!data)flowJSON(raw,s.kind==='number'?{value:s.value,unit:s.unit}:{columns:s.columns,rows:s.rows},'Guide example · JSON');
}
// If there is no payload, lead with a real use or the next access step.
// Internal identifiers belong in metadata, never in the first impression.
function flowStartSteps(r,model,source){
  const dataset=r.family==='dataset',access=model.access||r.auth||'Check access';
  const steps=[];
  if(Array.isArray(r.uses)&&r.uses.length)steps.push(['Uses','What you can build',r.uses.join(' · ')]);
  const advice=/^(?:free )?api key|required key/i.test(access)?
    'Request a key from the provider and keep it on your server.':
    /^no (?:api )?key/i.test(access)?'Check the provider’s limits before sending requests.':
    dataset?'Check which files you can download and how you can reuse them.':
    'Check the provider’s sign-up and usage requirements before connecting.';
  steps.push(['Access','Before you start',/^(?:check access|unknown)$/i.test(access)?advice:access+'. '+advice]);
  if(dataset&&r.code)steps.push(['Record','Source identifier',r.code]);
  if(source)steps.push(['Source',dataset?'Find files and reuse terms':'Find an example request',new URL(source).hostname]);
  return steps;
}
function flowGeneric(box,raw,r,model,record){
  const first=view.options[view.i]||view.options[0];
  const sample=r.example||(first&&Object.hasOwn(examples,first.url)?examples[first.url]:null);
  const source=record.source||href(r.docs_url);
  // Registry exports may include examples in parentheses. Expose only short
  // labels here, and leave detailed guidance in the original reference.
  const registry=r.lane==='asia'&&typeof r.outputs==='string'?r.outputs.split(',').map(v=>v.split('(')[0].trim())
    .filter(v=>/^[\p{L} ._-]{2,48}$/u.test(v)&&/\p{L}/u.test(v)):[];
  const fields=registry.length>1?[...new Set(registry)]:Array.isArray(r.fields)&&r.fields.length?r.fields.map(String):
    r.key==='act'&&r.data?String(r.data).split(',').map(v=>v.trim()).filter(Boolean):[];
  const value=flowNode('div','flReading');
  value.setAttribute('aria-live','polite');
  if(sample&&typeof sample==='object'&&Object.keys(sample).length){
    const keys=Object.keys(sample).slice(0,60);
    box.append(flowNode('div','flLabel','Explore the response'));
    flowChoices(box,keys,i=>{
      const item=sample[keys[i]];
      value.textContent=Array.isArray(item)?count(item.length)+' entries in this sample':
        item&&typeof item==='object'?Object.keys(item).slice(0,8).join(' · '):String(item??'Missing');
      flowJSON(raw,keys.length>1?{[keys[i]]:item}:sample,'Saved excerpt · JSON');
    });
    box.append(value);
    return ['Sample response','Saved excerpt','Choose a field to inspect its saved value.'];
  }
  if(fields.length){
    box.innerHTML='<label>Find a field<input type="search" placeholder="Filter '+fields.length+' fields"></label><div class="flFields"></div>';
    const search=box.querySelector('input'),items=box.querySelector('.flFields');
    search.oninput=()=>{
      const term=search.value.toLowerCase().trim();
      const found=fields.filter(k=>k.toLowerCase().includes(term)).slice(0,80);
      items.textContent=found.length?'':'No fields match. Try a shorter name.';
      for(const key of found)items.append(flowNode('code','',esc(key)));
      flowJSON(raw,{fields:found},'Field names · JSON');
    };
    search.oninput();
    return ['Explore the fields','Field list',(registry.length?'Provider labels across operations. Verify exact names in the documentation.':'Field names from the catalog.')+(fields.length>80?' Search all fields. Up to 80 matches are shown.':'')];
  }
  const inputs=first?.fields?.map(f=>f.label||f.key).join(', ')||r.inputs;
  const outputs=r.outputs||r.data_path;
  const format=record.primary.find(x=>x.label==='Format')?.value;
  const provider=record.primary.find(x=>x.label==='Provider')?.value;
  const details={name:model.title,provider,access:model.access,format,source:source||undefined};
  const steps=[];
  if(inputs||outputs||first){
    const fields=first?.fields||[];
    if(inputs){
      const keys=fields.length?fields.map(f=>f.key):inputs;
      details.inputs=keys;
      steps.push(['Inputs','What you supply',String(inputs)]);
    }
    if(first){
      details.method=first.method||'GET';
      details.request=first.url;
      steps.push(['Request',details.method,first.url]);
    }
    if(outputs||format){
      details.outputs=outputs||undefined;
      steps.push(['Output','What you receive',String(outputs||format)]);
    }
  }else{
    details.identifier=r.family==='dataset'?r.code:r.service_id;
    details.licence=r.licence||undefined;
    steps.push(...flowStartSteps(r,model,source));
  }
  const controls=flowChoices(box,steps.map(t=>t[0]),i=>{
    const [label,title,content]=steps[i];
    value.innerHTML='<div class="flLabel">'+esc(title)+'</div><p>'+esc(content)+'</p>';
    if(label==='Source')value.insertAdjacentHTML('beforeend',out(source,'Open source'));
  },0,'flProcess');
  controls.forEach((button,i)=>{
    button.prepend(flowNode('span','',String(i+1).padStart(2,'0')));
  });
  box.append(value);
  flowJSON(raw,details,'Catalog metadata · JSON');
  return [first?'Request preview':inputs||outputs?'How it works':'Getting started',first?'Prepared example':'Catalog entry',
    first?'Open First request to inspect the parameters and response.':
    r.family==='dataset'?'This preview describes the dataset. Open the source to check the files.':
    'No response has been saved for this API. The JSON describes the listing.'];
}
function flowPreview(container,x){
  const {r,guide,record,model,profile:p}=x;
  const activeTask=Number(x.body.querySelector('[data-task][aria-pressed="true"]')?.dataset.task||0);
  const task=guide?.tasks?.[activeTask],s=task?.sample||guide?.sample;
  const excerpt=guide?.responseExcerpts?.[s?.request];
  const box=flowNode('div','flVisual'),raw=flowNode('div','flJSON');
  let title='Sample response',stamp='',caption='',source=record.source||href(r.docs_url);
  const listing=typeof publicEntry==='function'?publicEntry(r):null;
  if(listing&&!p&&!guide){
    [title,stamp,caption,source]=publicPreview(listing,box,raw);
  }else if(p?.visual){
    flowIllustration(p,box,raw);
    if(p.visual==='mandi')source=p.sources.find(a=>a[1].includes('SOP_'))[1];
    if(p.visual==='files')source=p.sources[2][1];
    if(p.visual==='network')source=p.sources[1][1];
  }else if(p?.forecast&&task?.key==='temperature'){
    flowChart(box,p.forecast);
    flowJSON(raw,p.forecast);
    source=p.sampleUrl;
  }else if(s){
    flowGuideVisual(box,raw,s,excerpt,guide.stableId);
    stamp=excerpt?.captured?'Saved '+shortDay(excerpt.captured):'Guide example';
    caption=s.caption;
    source=href(s.source)||source;
  }else if(r.family!=='dataset'&&r.documentation&&!guide&&!p&&(r.documentation.sample||(!r.example&&!Object.hasOwn(examples,view.options[view.i]?.url)))){
    [title,stamp,caption]=evidenceVisual(box,raw,r.documentation,model);
    source=r.documentation.url||source;
  }else{
    [title,stamp,caption]=flowGeneric(box,raw,r,model,record);
  }
  const rain=p?.forecast&&task?.key==='rain';
  const top=flowNode('div','flRow flTop','<h2>'+esc(p?.heading||title)+'</h2><span>'+esc((!rain&&p?.stamp)||stamp)+' '+out(source,'Source')+'</span>');
  const cols=flowNode('div','flColumns');
  cols.append(box,raw);
  const docs=record.source||href(r.docs_url);
  const docLink=docs===source?'':out(docs,r.family==='dataset'?'Source record':r.lane==='asia'?'Service manual':docs?.includes('github.com/public-apis/public-apis')?'Catalog':'Provider docs');
  const foot=flowNode('div','flRow flCaption','<span>'+esc((!rain&&p?.caption)||caption)+'</span>'+docLink);
  container.replaceChildren(top,cols,foot);
}
