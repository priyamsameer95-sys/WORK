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
  if(p?.forecast){
    top.querySelector('h2').textContent='Saved forecast';
    top.querySelector('span').remove();
    cols.append(box);
    const hourly=(!rain?p.forecast:excerpt?.data)?.hourly;
    if(hourly?.time){
      const key=rain?'precipitation':'temperature_2m';
      const unit=rain?'mm':'°C';
      const details=flowNode('details','ci-record-fields','<summary>All '+hourly.time.length+' hours</summary>');
      details.append(flowNode('div','tableScroll',table(['Time (IST)','Value ('+unit+')'],
        hourly.time.map((value,i)=>[value.replace('T',' '),hourly[key]?.[i]??'Missing']))));
      cols.append(details);
    }
    const json=flowNode('details','ci-record-fields','<summary>Saved JSON</summary>');
    json.append(raw);
    cols.append(json);
  }else cols.append(box,raw);
  const docs=record.source||href(r.docs_url);
  const docLink=docs===source?'':out(docs,r.family==='dataset'?'Source record':r.lane==='asia'?'Service manual':docs?.includes('github.com/public-apis/public-apis')?'Catalog':'Provider docs');
  const foot=flowNode('div','flRow flCaption','<span>'+esc((!rain&&p?.caption)||caption)+'</span>'+docLink);
  if(p?.forecast){
    if(!rain)foot.querySelector('span').textContent='Open-Meteo · '+p.stamp+' · IST (UTC+05:30)';
    container.replaceChildren(top,cols,foot,...cols.querySelectorAll(':scope > .ci-record-fields'));
  }else container.replaceChildren(top,cols,foot);
}

// Saved Open-Meteo hours are local wall times. Do not shift them to the
// visitor's time zone, including when a forecast crosses midnight.
function flowChart(box,data){
  const hourly=data.hourly,rain=Array.isArray(hourly.precipitation);
  const field=rain?'precipitation':'temperature_2m',values=hourly[field],times=hourly.time;
  const last=values.length-1,unit=rain?'mm':data.hourly_units[field];
  const day=i=>shortDay(times[i].slice(0,10)),clock=i=>times[i].slice(11,16);
  const place=rain?'Mumbai · Precipitation':'New Delhi · Air temperature at 2 m';
  const context=flowNode('p','ci-record-meta',place);
  const metric=flowNode('div','flMetric','<strong></strong><span></span>');
  const steps=rain?Math.max(1,Math.ceil(Math.max(...values)/3)):4;
  const high=rain?3*steps:Math.ceil(Math.max(...values)/2)*2;
  const low=rain?0:Math.min(high-3*steps,Math.floor(Math.min(...values)/2)*2);
  const grades=Array.from({length:4},(_,i)=>high-(high-low)*i/3);
  const x=i=>6+488*i/Math.max(1,last),y=value=>9+136*(high-value)/(high-low);
  const points=values.map((value,i)=>x(i)+','+y(value));
  const plot=flowNode('div','flPlot',`
    <svg viewBox="0 0 500 154" preserveAspectRatio="none" aria-hidden="true">
      ${grades.map(value=>`<path d="M6 ${y(value)}H494" stroke="#d8dde3" vector-effect="non-scaling-stroke"/>`).join('')}
      <polyline points="${points.join(' ')}" fill="none" stroke="#0b0d10" stroke-width="2.4" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      ${values.map((value,i)=>`<circle cx="${x(i)}" cy="${y(value)}" r="2.5" fill="#0b0d10"/>`).join('')}
      <line y1="9" y2="145" stroke="#48505b" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>
    </svg><i aria-hidden="true"></i>
    <input type="range" min="0" max="${last}" step="1" value="${last===23?14:Math.floor(last/2)}"
      aria-label="${rain?'Mumbai precipitation':'New Delhi temperature'} by hour">`);
  const gradesColumn=flowNode('div','ci-record-y');
  gradesColumn.setAttribute('aria-hidden','true');
  for(const value of grades){
    const node=flowNode('span','',String(Number(value.toFixed(1)))+(rain?'':'°'));
    node.style.top=y(value)/1.54+'%';
    gradesColumn.append(node);
  }
  plot.prepend(gradesColumn);
  const marker=plot.querySelector('line'),dot=plot.querySelector('i'),slider=plot.querySelector('input');
  const adjust=flowNode('div','ci-record-chart-actions');
  const previous=flowNode('button','','‹'),next=flowNode('button','','›');
  for(const [button,label,delta] of [[previous,'Previous hour',-1],[next,'Next hour',1]]){
    button.type='button';button.setAttribute('aria-label',label);
    button.onclick=()=>{slider.value=Number(slider.value)+delta;scrub();};
  }
  adjust.append(previous,next);
  metric.append(adjust);
  function scrub(){
    const i=Number(slider.value),value=values[i],when=day(i)+' · '+clock(i)+' IST';
    marker.setAttribute('x1',x(i));marker.setAttribute('x2',x(i));
    dot.style.left=x(i)/5+'%';dot.style.top=y(value)/1.54+'%';
    metric.querySelector('strong').textContent=value+' '+unit;
    metric.querySelector('span').textContent=when;
    previous.disabled=i===0;next.disabled=i===last;
    slider.setAttribute('aria-valuetext',when+', '+value+' '+unit);
  }
  slider.addEventListener('input',scrub);
  scrub();
  const axis=flowNode('div','flAxis');
  const ticks=last===23?[0,6,12,18,23]:times.map((_,i)=>i);
  for(const i of ticks){
    const tick=flowNode('span','',esc(clock(i)));
    tick.style.position='absolute';
    if(i===0)tick.style.left='0';
    else if(i===last)tick.style.right='0';
    else{tick.style.left=x(i)/5+'%';tick.style.transform='translateX(-50%)';}
    axis.append(tick);
  }
  box.append(context,metric,plot,axis);
}
