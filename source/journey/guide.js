// One reviewed record powers the short human guide and its public metadata.
function guideKey(r){
  return r.family==='dataset'?'d:'+r.datasetID:r.service_id;
}
function initialTask(g){
  const requested=new URLSearchParams(location.hash.slice(1)).get('task') || history.state?.guideTask;
  return g.tasks.find(t=>t.key===requested) ||
    (active&&!scope.literal&&matchedTask(guideKey(view.r),active)) || g.tasks[0];
}
function rememberTask(task){
  const query=new URLSearchParams(location.hash.slice(1));
  query.set('task',task.key);
  history.replaceState({...history.state,guideTask:task.key},'','#'+query);
}
function chooseGuidePreset(g,ctx){
  const task=initialTask(g);
  // An explicit choice of location, a restored preset or a curated task
  // takes precedence over the default example.
  if(history.state?.preset!=null||ctx.i>0)return;
  if(Number.isInteger(task.preset)&&ctx.options[task.preset])ctx.i=task.preset;
}
function guideReason(g){
  const key=guideKey(view.r);
  let reason='';
  if(scope.guides)reason='Reviewed guide · '+g.tasks.length+' uses';
  else if(active&&!scope.literal&&!matchedTask(key,active))reason=searchReason(key,active,{id:g.stableId,title:view.r.service||g.title});
  return reason&&/^(Matched task · |Exact dataset ID|Reviewed guide)/.test(reason)?`<div class="whyGuide">${svg('search')}${esc(reason)}</div>`:'';
}
function guideLinks(g){
  return cardLive?`<div class="guideLinks"><a href="${esc(g.metadataUrl)}" target="_blank" rel="noopener">${svg('source')}JSON metadata ${svg('external')}</a><a href="${esc(g.canonicalUrl)}" target="_blank" rel="noopener">Plain HTML ${svg('external')}</a></div>`:'';
}
function guideSample(g,task){
  const s=task.sample||g.sample;
  const recorded=String(s.observed).replace(/^(\d{2})-(\d{2})-(\d{4}) 00:00$/, '$3-$2-$1');
  const date=/^\d{4}-\d{2}-\d{2}$/.test(recorded)?shortDay(recorded):recorded;
  const raw=g.responseExcerpts?.[s.request];
  const stamp=raw?'Saved JSON excerpt':s.kind==='fields'?'Documented fields':'Saved example';
  const content=s.kind==='number'?`<div class="sampleValue">${esc(s.value)} <span>${esc(s.unit||'')}</span></div>`:
    `<div class="sampleTable"><table aria-label="${esc(s.caption)}"><thead><tr>${s.columns.map(v=>`<th scope="col">${esc(v)}</th>`).join('')}</tr></thead>
      <tbody>${s.rows.map(row=>`<tr>${row.map(val=>`<td>${esc(String(val??'Missing'))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const alt=s.kind==='number'?'Reading':'Table';
  const formats=raw?`<div class="pair formats" role="group" aria-label="Example format">
    <button type="button" data-example="json" aria-pressed="true">JSON</button>
    <button type="button" data-example="summary" aria-pressed="false">${alt}</button></div>`:'';
  const excerpt=raw?`<div class="exampleJson" data-output="json">${code(JSON.stringify(raw.data,null,2),'Copy JSON')}</div>`:'';
  const when=[raw?.captured?'Captured '+shortDay(raw.captured):s.kind==='fields'?'':'Capture date unavailable',
    date?(s.kind==='fields'?'':'Observed ')+date:''].filter(Boolean).join(' · ');
  return `<figure class="pilotSample">
    <div class="sgBar"><span data-example-date>${stamp}${when?' · '+esc(when):''}</span>${out(s.source||g.source,'Source')}</div>
    ${formats}${excerpt}<div data-output="summary" ${raw?'hidden':''}>${content}</div>
    <figcaption>${esc(s.caption)}</figcaption>
  </figure>`;
}
function attachGuideExport(utilities,r,g,currentTask){
  const save=document.createElement('button'),scope=document.createElement('small');
  save.type='button';save.textContent='Save guide';
  scope.id='guideExportScope';
  scope.textContent='Includes the selected task’s original example. Your edits stay out of the file.';
  save.setAttribute('aria-describedby',scope.id);
  save.onclick=()=>{
    const selected=currentTask()||g.tasks[0],sample=selected.sample||g.sample||{
      kind:'preset',request:g.operations?.find(op=>op.operationId===selected.operationId)?.endpoint,
      caption:'Public preset',url:plans[g.stableId]?.[selected.preset]?.url
    };
    const example=sample.kind==='fields'?'Field definitions':sample.kind==='number'?'Saved reading':'Saved example';
    // Only include published fields. The active editor may have a different preset or private edits.
    downloadGuide({service:g.title,service_id:g.stableId,publisher:g.provider,
      access:g.access?.label,licence:g.access?.licence,limits:g.access?.limits,
      data:g.outcome,notes:[g.caveat,selected.name,selected.benefit,selected.next,
        'Original task example · excludes your edits',sample.request,sample.caption,example,
        sample.kind==='preset'?sample.url:sample.kind==='number'?[sample.value,sample.unit].join(' '):JSON.stringify({columns:sample.columns,rows:sample.rows},null,2),
        sample.observed].filter(Boolean).join('\n'),
      uses:g.tasks.map(t=>t.name+' — '+t.benefit),docs_url:g.source});
  };
  utilities.prepend(save,scope);
}
function showTaskGuide(root,ctx,g){
  const {r}=ctx,dataset=g.kind==='dataset';
  const model=dataset?modelForDataset(r,r.datasetID):modelForApi(head[g.position],g.position,Boolean(ctx.options.length));
  const trial=root.querySelector('#trial'), oldIntro=root.querySelector('.identity');
  const previous=Array.from(root.children).filter(el=>el!==oldIntro&&el!==trial&&!el.matches('.above'));
  const host=document.createElement('div');
  host.className='statsGuide taskGuide';
  const labels=[...new Set([g.title,g.provider,model.access].filter(Boolean))];
  host.innerHTML=`<div class="above">${action('back',history.state?.nested?'← Back':'← Back to results','back')}${out(g.source,dataset?'Dataset guide':'Provider docs')}</div>
    <header><div class="sgMeta">${labels.map(v=>`<span${v===model.access?' data-signal="'+accessSignal(v)+'"':''}>${esc(v)}</span>`).join('')}</div>
      <h1>${esc(g.outcome)}</h1><p>${esc(g.audience)}</p></header>
    ${guideReason(g)}
    <div class="sgWorkspace">
      <section class="sgCases" aria-label="Choose a task">
        <h2>What you can do</h2>
        <div>${g.tasks.map((t,i)=>`<button type="button" aria-controls="taskNext" data-task="${i}">
          <span class="taskDot" aria-hidden="true"></span><span><b>${esc(t.name)}</b><small>${esc(t.benefit)}</small></span></button>`).join('')}</div>
        <p class="taskBenefit"></p><div class="guideAction"></div>
      </section>
      <section class="taskCard">
        <div class="taskPreview"></div>
        <div class="nextStep"><h3>How to use it</h3><p id="taskNext" aria-live="polite"></p>
        <div class="sgStatus">${resultIcon('info')}<span>${esc(g.caveat)}</span></div>
        </div>
      </section>
    </div>
    <div class="taskControls"></div>
    <div class="guideRef"><div class="refTop"><h2>${dataset?'Dataset details':'Technical details'}</h2>${guideLinks(g)}</div></div>`;
  root.replaceChildren(host);
  const slot=host.querySelector('.taskControls'),ref=host.querySelector('.guideRef');
  if(trial){
    slot.hidden=true;
    slot.append(trial);
  }
  // Reuse the product's provider references, per-parameter help and
  // permission flows. Moving the nodes retains event handlers and focus.
  for(const el of previous){
    if(el.matches('.reference,.proof,.linkedProducts,details')){
      el.querySelectorAll('.guideFold').forEach(box=>{
        if(box.querySelector('#uses'))box.remove();
      });
      ref.append(el);
    }else{
      const fold=document.createElement('details');
      fold.className='guideFold';
      const label=el.querySelector('h2')?.textContent||'Provider details';
      fold.innerHTML=`<summary>${esc(label)}${svg('down')}</summary>`;
      fold.append(el);ref.append(fold);
    }
  }
  const tasks=[...host.querySelectorAll('[data-task]')];
  const actionArea=host.querySelector('.guideAction');
  const utilities=host.querySelector('.guideLinks')||host.querySelector('.refTop');
  attachGuideExport(utilities,r,g,()=>g.tasks[tasks.findIndex(b=>b.getAttribute('aria-pressed')==='true')]);
  // Keep private edits in this visit only. A result belongs to the exact
  // inputs and task which produced it, never to a different task's preset.
  const drafts=new Map();
  let current=null;
  function select(task,first){
    if(task===current)return;
    if(trial&&current){
      const {i,displayValues,response,responseFormat,centreFilter}=ctx;
      drafts.set(current,{i,displayValues,response,responseFormat,centreFilter});
    }
    current=task;
    const index=g.tasks.indexOf(task);
    host.querySelector('.taskBenefit').textContent=task.benefit;
    tasks.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
    rememberTask(task);
    const example=host.querySelector('.taskPreview');
    example.innerHTML=guideSample(g,task);
    example.querySelectorAll('pre,.sampleTable').forEach(box=>{
      box.tabIndex=0;box.setAttribute('role','region');
      box.setAttribute('aria-label',box.matches('pre')?'Saved JSON excerpt':'Example values');
    });
    for(const button of example.querySelectorAll('[data-example]'))button.onclick=()=>{
      const format=button.dataset.example;
      for(const b of example.querySelectorAll('[data-example]'))b.setAttribute('aria-pressed',String(b===button));
      for(const box of example.querySelectorAll('[data-output]'))box.hidden=box.dataset.output!==format;
    };
    host.querySelector('#taskNext').textContent=task.next;
    if(trial){
      const label=task.action||g.action;
      const saved=drafts.get(task),cancelled=!!ctx.controller;
      const preset=saved?.i??(first?ctx.i:(task.preset??ctx.i));
      const params=cardLive&&g.stableId==='community-0'&&task.key==='temperature'?
        {...task.params,forecast_hours:'24'}:task.params||{};
      ctx.pickExample?.(preset,params,saved?.displayValues);
      if(saved){
        ctx.response=saved.response;
        ctx.responseFormat=saved.responseFormat;
        ctx.centreFilter=saved.centreFilter;
        paintResponse(cancelled?'Previous request cancelled when switching tasks. ':'');
      }
      if(cancelled&&slot.hidden)say('Previous request cancelled when switching tasks.');
      actionArea.innerHTML=`<button type="button" class="run" aria-expanded="${!slot.hidden}" aria-controls="trial">${slot.hidden?esc(label):'Hide inputs'} ${svg('down')}</button>`;
      const toggle=actionArea.querySelector('button');
      toggle.onclick=()=>{
        slot.hidden=!slot.hidden;
        if(slot.hidden&&ctx.controller)say('Request still running. Show the inputs to see the result or cancel.');
        toggle.setAttribute('aria-expanded',String(!slot.hidden));
        toggle.innerHTML=(slot.hidden?esc(label):'Hide inputs')+svg('down');
        if(!slot.hidden){
          const field=trial.querySelector('#tryForm select,#tryForm input,#goLive:not([hidden])')||trial.querySelector('#viewCode');
          field?.focus({preventScroll:true});
          trial.scrollIntoView({block:'start'});
        }
      };
    }else{
      const file=dataset&&task.key==='find'&&g.sample.request;
      const url=file||r.signup_url||g.source;
      const access=dataset&&task.key==='access';
      const label=file?'Open file metadata':access?'Open MOSDAC access instructions':dataset?'Dataset guide':g.action;
      actionArea.innerHTML=`<a class="run" target="_blank" rel="noopener noreferrer" href="${esc(href(url)||g.source)}">${esc(label)} ${svg('external')}</a>`;
      if(access)actionArea.insertAdjacentHTML('beforeend','<p class="small">MOSDAC approval is required to download files.</p>');
    }
  }
  tasks.forEach((b,i)=>b.onclick=()=>select(g.tasks[i],false));
  select(initialTask(g),true);
}
