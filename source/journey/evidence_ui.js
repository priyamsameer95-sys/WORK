/* The examples are descriptive and local. Only the existing tester can send a request. */
function evidenceName(e){
  if(e.status==='docs'&&e.topics&&!e.operations&&!e.concepts&&!e.sample&&!e.outputs&&(!e.inputs||e.catalogInputs))return 'Guide sections';
  return ({docs:'Provider guide',spec:'API specification',registry:'Public register',protocol:'Protocol guide',
    snapshot:'Saved reference',catalog:'Catalog only',blocked:'Catalog only',unavailable:'Catalog only'})[e.status];
}
function evidenceRestricted(e){
  return ['blocked','catalog','unavailable'].includes(e.status);
}
function evidenceType(e){
  if(e.protocol==='oai-pmh')return e.observed?'formats':'verbs';
  if(e.request&&['ckan','dataverse','opendatasoft','geonode','nada'].includes(e.protocol))return 'pages';
  if(e.sample)return 'response';
  if(e.operations?.length)return 'operations';
  if(e.inputs?.length||e.outputs?.length)return 'fields';
  if(e.concepts?.length||e.topics?.length)return 'guide';
  return 'compare';
}
function evCheck(check){
  const source={
    path:'The guide lists a path. Its request and response fields still need confirmation.',
    protocol:'This example uses the shared protocol. The provider response could not be confirmed.',
    limited:'The available reference did not confirm the request and response fields.',
    viewer:'The documentation viewer did not expose a readable reference.',
    blocked:'We could not confirm automated access to this guide.',
    unavailable:'We could not verify a working provider guide.',
    retired:'The maintainer has retired this project.',
    parked:'The previous documentation address no longer matches this service.',
    template:'The resource ID or field names need confirmation on the provider portal.'
  };
  return source[check?.source]||'';
}
function evCheckNotice(check,section,editor){
  const message={
    passed:'The default request returned data in a browser.',
    server:'This request worked through the local tester. The provider did not return a usable response directly in the browser.',
    failed:'The last direct browser test failed. Check the source before using this request.',
    withdrawn:check.source==='retired'?'The provider retired this operation.':'The old request was removed.',
    unchecked:'The live request could not be checked automatically.',
    reference:'This review did not run a live request.'
  }[check.demo];
  const box=flowNode('section','flReferences evCheck');
  box.append(flowNode('h2','','Demo check · '+esc(shortDay(check.date))),flowNode('p','',esc(message)));
  if(check.note)box.append(flowNode('p','',esc(check.note)));
  if(check.reference)box.insertAdjacentHTML('beforeend',out(check.reference,check.source==='parked'?'Catalog reference':'Provider record'));
  if(check.fields?.length)box.append(flowNode('p','',esc('Observed fields · '+check.fields.join(', '))));
  section.append(box);
  if(editor&&['failed','unchecked'].includes(check.demo))editor.prepend(flowNode('p','flNotice',esc(message)));
}
function evMessage(e){
  if(evCheck(e.check))return evCheck(e.check);
  if(e.failure)return 'A fresh provider sample was unavailable. The example uses the published protocol and a previously checked address.';
  if(e.status==='blocked')return 'Automated access to this guide was restricted. Check the original source before integrating.';
  if(e.status==='unavailable')return 'We could not retrieve a usable guide. The provider link may have changed.';
  if(e.status==='catalog')return 'The source did not provide enough detail to verify a request or response.';
  return e.reason||'';
}
function evidenceLinks(container,e){
  const block=flowNode('section','flReferences evReference');
  block.append(flowNode('h2','','Preview sources'));
  const primary=flowNode('div','');
  const label=evidenceRestricted(e)?'Listed reference':evidenceName(e);
  primary.innerHTML=out(e.url,label)||esc(label);
  const text=[e.date?shortDay(e.date):'',evMessage(e)].filter(Boolean).join(' · ');
  if(text)primary.append(flowNode('p','',esc(text)));
  block.append(primary);
  if(e.extra&&e.extra!==e.url&&href(e.extra))block.append(flowNode('div','',out(e.extra,e.functions?'Service field tables':e.protocol?'Provider catalog':'Additional reference')));
  if(e.functions)block.append(flowNode('p','',esc('The field tables describe '+e.functions.length+' named functions. Confirm routes and HTTP methods in the service guide.'+(e.functionDate?' Updated '+shortDay(e.functionDate)+'.':''))));
  if(e.observed)block.append(flowNode('div','',out(e.request,'Provider metadata request')+para('The saved selection contains public catalog metadata only.')));
  if(e.note)block.append(flowNode('p','',esc(e.note)));
  container.append(block);
}
function evLabel(parent,text,cls='flLabel'){
  const el=flowNode('div',cls);
  el.textContent=text;
  parent.append(el);
  return el;
}
function evSelect(box,label,options,onvalue){
  const area=flowNode('label','evPicker',esc(label));
  const select=document.createElement('select');
  options.forEach((v,i)=>{
    const option=document.createElement('option');
    option.value=String(i);option.textContent=v;
    select.append(option);
  });
  select.onchange=()=>onvalue(Number(select.value));
  area.append(select);box.append(area);
  return select;
}
function evPairs(values){
  return (values||[]).map(v=>Array.isArray(v)?v:[v,'']);
}
function evKeys(values){return evPairs(values).map(([key])=>key)}
function evOperation(op){
  const info={method:op.method,path:op.path};
  if(op.inputs?.length)info.inputs=evKeys(op.inputs);
  if(op.outputs?.length)info.outputs=evKeys(op.outputs);
  return info;
}
function evOpName(op){
  return op.method+' '+op.path+(op.title?' · '+op.title:'');
}
function evMime(op){
  return op.outputs?.length>0&&evKeys(op.outputs).every(x=>/^(?:application|text|image|video|audio)\/[a-z0-9.+-]+$/i.test(x));
}
// A shortcut only selects labels that actually occur in this service's own field list.
function evRank([key,description]){
  // Prefer actual domain fields over wrappers, paging or opaque identifiers.
  const mechanical=/^(?:numofrows|pageno|page_no|page|pagesize|page_size|offset|limit|totalcnt|totalcount|total|per_page|next|previous|rnum|resultcode|resultmsg|servic[e_]key|apikey|api_key|txnId|consentArtifact|format|row|list|header|body|meta|requestId|response|objectid|obj_id|statusCode|kind|version|callback|transactionid)$/i;
  const meta=/^(?:result message|result code|service key|response header|response body|total results|page number|results per page|number of rows|page size|response format|rows per page|order|serial number)(?:$| ·)/i;
  if(mechanical.test(key)||meta.test(description))return 4;
  if(/^(?:id|uid|uuid|code|index|type|items|count|data|attributes|metadata|sequence|date_created|_links|links|url)$/i.test(key))return 3;
  if(/^(?:name|title|address|description|stop name|arrival time|remaining stops|value|price|search term|reference year and month)(?:$| ·)/i.test(description||key))return 0;
  return description||!/[가-힣]/.test(key)?1:2;
}
function evStrategies(items){
  const subjects=[
    ['Map locations',/latitude|longitude|address|district|city|province|postal code|location|위도|경도|주소|시군구/i],
    ['Compare dates',/\b(date|year|month|week|time|day|period|season)\b|일자|년월|기준일|년도|기간/i],
    ['Track changes',/status|closed|opening|closure|operating|updated|approval|상태|개업|폐업|휴업/i],
    ['Compare values',/\b(total|value|amount|rate|price|percent|quantity|count|size|volume|number of)\b|금액|비율|수량|인원|단가/i],
    ['Identify records',/\b(name|title|code|identifier|id|number)\b|명칭|이름|코드|번호|제목/i]
  ];
  const plans=[],seen=new Set();
  const identity=items.find(([k,v])=>/\b(name|title|identifier)\b|이름|명칭|제목/i.test(v||k));
  for(const [label,pattern] of subjects){
    const selected=items.filter(pair=>pattern.test(pair.join(' '))&&!/result code|result message|total results|page number|results per page|service key/i.test(pair[1]));
    if(!selected.length)continue;
    if(identity&&!selected.includes(identity))selected.unshift(identity);
    const keys=selected.map(pair=>pair[0]);
    const signature=JSON.stringify(keys);
    if(keys.length<2||keys.length===items.length||seen.has(signature))continue;
    seen.add(signature);plans.push([label,keys]);
  }
  return plans.slice(0,3);
}
function evRainfall(box,raw,e){
  const sample=e.sample;
  const place=sample.District.slice(0,1)+sample.District.slice(1).toLowerCase();
  const values=['Daily Actual','Daily Normal'].map(k=>Number(sample[k]));
  const stage=flowNode('div','evRain');
  evLabel(box,place+' · '+shortDay(sample.Date),'flLabel');
  const plot=flowNode('div','evPlot');
  ['Recorded','Normal'].forEach((label,i)=>{
    const row=flowNode('div','evBar');
    evLabel(row,label,'evText');
    const track=flowNode('div','evTrack'),level=flowNode('div','evLevel');
    level.style.width=100*values[i]/Math.max(1,...values)+'%';
    track.append(level);
    row.append(track);
    evLabel(row,values[i].toFixed(2),'evAmount');
    plot.append(row);
  });
  const summary=flowNode('div','evAnswer');
  summary.setAttribute('aria-live','polite');
  flowChoices(stage,['Daily rainfall','Difference from normal'],i=>{
    summary.replaceChildren();
    evLabel(summary,i?sample['Daily Departure Per']:sample['Daily Category']==='NR'?'No rain recorded':sample['Daily Actual'],'evHeadline');
    evLabel(summary,i?'The recorded amount was zero. The normal amount was '+sample['Daily Normal']+'.':'Compare this day with the district’s normal rainfall for the same period.','evText');
    const keys=['District','Date','Daily Actual','Daily Normal',i?'Daily Departure Per':'Daily Category'];
    flowJSON(raw,Object.fromEntries(keys.map(key=>[key,sample[key]])),'District excerpt · JSON');
  });
  stage.append(plot,summary);
  box.append(stage);
}
function evBranch(box,raw,e){
  const s=e.sample;
  const display=flowNode('div','evAnswer');
  display.setAttribute('aria-live','polite');
  flowChoices(box,['Read a branch code','Locate the branch'],i=>{
    display.replaceChildren();
    if(i){
      evLabel(display,s.CITY,'evHeadline');
      evLabel(display,s.DISTRICT+' · '+s.STATE,'evText');
    }else{
      evLabel(display,s.IFSC,'evHeadline');
      evLabel(display,s.BANK,'evText');
    }
    const keys=i?['IFSC','CITY','DISTRICT','STATE']:['IFSC','BANK'];
    flowJSON(raw,Object.fromEntries(keys.map(k=>[k,s[k]])),'Branch excerpt · JSON');
  });
  box.append(display);
}
function evOps(box,ops,onChange){
  if(ops.length>1)evSelect(box,'Choose an operation',ops.map(evOpName),i=>onChange(ops[i]));
  onChange(ops[0]);
}
function evRequest(box,e){
  const section=flowNode('section','evRequest','<h2>Request reference</h2>');
  const info=flowNode('div','evRoute');
  evOps(section,e.operations,op=>{
    const labels=([label,items])=>!items?.length?'':'<h3>'+esc(label)+'</h3><dl>'+evPairs(items).map(([name,hint])=>
      '<div><dt><code>'+esc(name)+'</code></dt>'+(hint?'<dd>'+esc(hint)+'</dd>':'')+'</div>').join('')+'</dl>';
    info.innerHTML='<div class="flRoute"><code>'+esc(evOpName(op))+'</code></div>'+
      [['Inputs',op.inputs],[evMime(op)?'Format':'Output fields',op.outputs]].map(labels).join('');
  });
  section.append(info,flowNode('p','flNotice',esc('Reference only. Confirm the base URL, required parameters and access in the source before using this path.')+' '+out(e.url,'Open reference')));
  box.append(section);
}
// Field selection creates a local data dictionary. It never suggests that a
// publisher supports partial responses, or that labels are literal wire keys.
function evFields(box,raw,e,model){
  const stage=flowNode('div','evFieldStage');
  const draw=(op,fn=null)=>{
    stage.replaceChildren();
    if(fn)evLabel(stage,fn.title,'evText');
    if(op)evLabel(stage,evOpName(op),'flRoute');
    const groups=[],source=fn||op||e;
    if(source.outputs?.length)groups.push([evMime(source)?'Format':'Outputs',source.outputs]);
    if(source.inputs?.length)groups.push(['Inputs',source.inputs]);
    if(source.inputs?.length&&source.outputs?.length&&(evMime(source)||evPairs(source.outputs).every(pair=>evRank(pair)===4)))groups.reverse();
    if((!op||e.operations.length===1)&&e.concepts?.length&&groups.length)groups.push(['Uses',e.concepts]);
    if(!groups.length){
      if(e.operations.length<2)evGuide(stage,raw,e,model,op);
      else flowJSON(raw,evOperation(op),'Operation · JSON');
      return;
    }
    const part=flowNode('div','evPart');
    const selections=new Map();
    function groupAt(i){
      const [group,entries]=groups[i],items=evPairs(entries);
      if(group==='Inputs'||group==='Outputs')items.sort((a,b)=>evRank(a)-evRank(b));
      const strategies=group==='Outputs'&&items.length>3?evStrategies(items):[];
      const preferred=items.filter(pair=>evRank(pair)<4);
      const selected=selections.get(group)||new Set((preferred.length?preferred:items).slice(0,Math.min(3,Math.max(1,items.length-1))).map(pair=>pair[0]));
      selections.set(group,selected);
      const info=op?{method:op.method,path:op.path}:fn?{operation:fn.title}:{};
      const reference=fn?e.extra:e.url;
      const summary=flowNode('div','evStatus'),list=flowNode('div','evFields');
      const status=flowNode('span',''),all=flowNode('button','');
      status.setAttribute('aria-live','polite');
      all.type='button';
      summary.append(status,all);
      list.setAttribute('role','group');
      list.setAttribute('aria-label',group);
      const controls=[];
      const meter=flowNode('div','evTrack'),level=flowNode('div','evLevel');
      meter.append(level);
      const visible=()=>controls.filter(([, ,line])=>!line.hidden).map(([k])=>k);
      const tasks=flowNode('div','evTasks');
      for(const [label,keys] of strategies){
        const b=flowNode('button','',esc(label));
        b.type='button';
        b.onclick=()=>{
          input.value='';
          selected.clear();
          keys.forEach(k=>selected.add(k));
          filter();
        };
        tasks.append(b);
      }
      function update(){
        const shown=visible(),some=shown.length<items.length;
        level.style.width=selected.size*100/items.length+'%';
        strategies.forEach(([,keys],i)=>tasks.children[i].setAttribute('aria-pressed',String(keys.length===selected.size&&keys.every(k=>selected.has(k)))));
        status.textContent=count(selected.size)+' of '+count(items.length)+' selected';
        all.disabled=!shown.length;
        all.textContent=shown.length&&shown.every(k=>selected.has(k))?(some?'Clear matches':'Clear selection'):(some?'Select matches':'Select all');
        for(const [name,input] of controls)input.checked=selected.has(name);
        const preview={...info};
        for(const [label,fields] of [groups[i],...groups.filter(([,v])=>v!==entries)]){
          const saved=selections.get(label);
          if(!saved)continue;
          preview[label.toLowerCase()]=evPairs(fields).filter(([name])=>saved.has(name))
            .map(([name,hint])=>hint?{label:name,meaning:hint}:name);
        }
        flowJSON(raw,{...preview,source:reference},'Your field list · JSON');
      }
      all.onclick=()=>{
        const shown=visible(),clear=shown.every(k=>selected.has(k));
        for(const k of shown)clear?selected.delete(k):selected.add(k);
        update();
      };
      const input=flowNode('input','');
      input.type='search';input.placeholder='Search '+items.length+' fields';
      input.setAttribute('aria-label','Find a field');
      const none=evLabel(list,'No matching fields. Try another term.','evEmpty');
      function filter(){
        const term=input.value.toLowerCase().trim();
        let shown=0;
        for(const [, ,line,terms] of controls){
          line.hidden=!terms.includes(term);
          if(!line.hidden)shown++;
        }
        none.hidden=shown!==0;
        update();
      }
      for(const [name,hint] of items){
        const line=flowNode('label','evField'),cb=document.createElement('input');
        cb.type='checkbox';
        cb.onchange=()=>{if(cb.checked)selected.add(name);else selected.delete(name);update()};
        line.append(cb);
        const bilingual=/[가-힣]/.test(name)&&hint;
        const label=evLabel(line,bilingual?hint:name,'evFieldName');
        if(hint)evLabel(label,bilingual?name:hint,'evMeaning');
        list.append(line);
        controls.push([name,cb,line,(name+' '+hint).toLowerCase()]);
      }
      input.oninput=filter;
      part.replaceChildren();
      if(strategies.length){
        evLabel(part,'Suggested field sets');
        part.append(tasks);
      }
      if(items.length>6)part.append(input);
      part.append(summary,meter,list);filter();
    }
    if(groups.length>1)flowChoices(stage,groups.map(([name,items])=>name+' · '+count(items.length)),groupAt);
    else{evLabel(stage,groups[0][0]);groupAt(0)}
    stage.append(part);
  };
  if(e.functions?.length){
    evSelect(box,'Service or function',['Service overview',...e.functions.map(f=>f.title)],i=>draw(null,e.functions[i-1]));
  }
  if(e.operations?.length&&e.check&&(e.inputs?.length||e.outputs?.length)){
    evSelect(box,'Reference',['Guide fields',...e.operations.map(evOpName)],i=>draw(e.operations[i-1]||null));
    draw(null);
  }else if(e.operations?.length)evOps(box,e.operations,draw);else draw(null);
  box.append(stage);
}
function evGuide(box,raw,e,model,op){
  const options=evPairs(e.concepts||e.topics||[]);
  if(e.concepts)options.sort((a,b)=>Number(/^(Provider|Portal|Source)$/i.test(a[0]))-Number(/^(Provider|Portal|Source)$/i.test(b[0])));
  if(options.length){
    const answer=flowNode('div','evAnswer');
    answer.setAttribute('aria-live','polite');
    const render=i=>{
      const [label,hint]=options[i];
      answer.replaceChildren();
      evLabel(answer,label,'evHeadline');
      if(hint)evLabel(answer,hint,'evText');
      if(!hint&&e.status==='docs'&&e.topics&&e.url){
        // A text fragment can scroll supporting browsers to a matching heading.
        const section=e.url.includes('#')?e.url:e.url+'#:~:text='+encodeURIComponent(label).replaceAll('-','%2D');
        answer.insertAdjacentHTML('beforeend',out(section,'Find in provider guide'));
      }
      flowJSON(raw,{name:model.title,section:label,...(hint?{meaning:hint}:{}),reference:e.url},'Guide selection · JSON');
    };
    if(options.length>1&&options.length<=4&&options.every(([name])=>name.length<=26)){
      flowChoices(box,options.map(pair=>pair[0]),render);
    }else{
      if(options.length>1)evSelect(box,'Explore the guide',options.map(entry=>entry[0]),render);
      render(0);
    }
    box.append(answer);
    if(options.length>1)return;
  }
  // When a single heading is all that survived, do not present the
  // title as an example payload. Let the reader evaluate access instead.
  evCompare(box,raw,e,model,op);
}
function evPaging(e,page,size){
  const url=new URL(e.request);
  const names={geonode:['page','page_size'],nada:['page','ps'],ckan:['start','rows'],opendatasoft:['offset','limit'],dataverse:['start','per_page']};
  const [start,limit]=names[e.protocol];
  const first=(page-1)*size;
  url.searchParams.set(start,start==='page'?page:first);
  url.searchParams.set(limit,size);
  return {first:first+1,last:first+size,url:url.href};
}
function evPages(box,raw,e){
  const observed=e.observed;
  const main=flowNode('div','evPages');
  const thing={geonode:'map layers',nada:'studies',dataverse:'datasets',opendatasoft:'datasets',ckan:'datasets'}[e.protocol];
  const draw=i=>{
    main.replaceChildren();
    if(observed&&i===0){
      const {record,count:total,fields}=observed;
      evLabel(main,total?count(total)+' '+thing:'One study','evHeadline');
      evLabel(main,record.title||record.name||record.idno||record.id||'Catalog entry','evText');
      evLabel(main,'Saved field names · '+fields.length,'flLabel');
      const list=flowNode('div','flFields');
      fields.forEach(k=>list.append(flowNode('code','',esc(k))));
      main.append(list);
      flowJSON(raw,record,'Record excerpt · JSON');
      return;
    }
    const title=evLabel(main,'','evHeadline');
    const value=flowNode('label','evSlider','Page <output></output><input type="range" min="1" max="10" value="1" aria-label="Catalog page">');
    const slider=value.querySelector('input');
    const scale=flowNode('div','evPeriod');
    scale.setAttribute('aria-hidden','true');
    const cells=Array.from({length:10},()=>flowNode('div',''));
    scale.append(...cells);
    let size=1;
    function update(){
      const max=observed?.count?Math.min(10,Math.ceil(observed.count/size)):10;
      slider.max=max;
      const page=Number(slider.value);
      const region=evPaging(e,page,size);
      cells.forEach((c,k)=>{c.hidden=k>=max;c.classList.toggle('on',k===page-1)});
      title.textContent=region.first+'–'+Math.min(observed?.count||Infinity,region.last)+' · '+thing;
      value.querySelector('output').textContent=page;
      flowJSON(raw,{method:'GET',url:region.url},'Request plan · JSON');
    }
    slider.oninput=update;
    main.append(scale,value);
    evLabel(main,'Results per page');
    flowChoices(main,['1','5','10'],i=>{size=[1,5,10][i];update()});
    evLabel(main,'Move the slider to see which records a page would request.','evText');
  };
  if(observed)flowChoices(box,['Saved record','Plan a page'],draw);else draw(1);
  box.append(main);
}
function evFormats(box,raw,e){
  const formats=e.observed?.formats;
  const stage=flowNode('div','evAnswer');
  function render(i){
    stage.replaceChildren();
    if(i===0&&formats){
      const detail=flowNode('div','evText');
      const pick=j=>{
        const f=formats[j];
        detail.textContent=f.schema||'Schema not listed in this excerpt.';
        flowJSON(raw,f,'Format metadata · JSON');
      };
      evLabel(stage,formats.length+' metadata '+(formats.length===1?'format':'formats'),'evHeadline');
      evSelect(stage,'Metadata prefix',formats.map(f=>f.metadataPrefix),pick);
      pick(0);stage.append(detail);
    }else{
      const verb=i===0?'ListMetadataFormats':'Identify';
      const u=new URL(e.request);
      u.searchParams.set('verb',verb);
      evLabel(stage,verb,'evHeadline');
      evLabel(stage,i===0?'Find the metadata schemas a library importer can read. Each format has a prefix and a schema.':'Check which repository is responding and which protocol version it uses.','evText');
      flowJSON(raw,{method:'GET',url:u.href,response:'XML'},'Request plan · JSON');
    }
  }
  flowChoices(box,['Formats','Repository'],render);
  box.append(stage);
}


function evCompare(box,raw,e,model,op){
  const entries=[model,...(e.related||[]).flatMap(key=>{
    const index=byID.get(key);
    return Number.isInteger(index)&&!hiddenAPIs.has(index)?[modelForApi(head[index],index,true)]:[];
  })];
  const output=flowNode('div','evAnswer');
  output.setAttribute('aria-live','polite');
  const controls=flowNode('div','evOptions');
  const options=[['noKey','I need keyless access'],['tryNow','I need an in-browser test'],['json','I need JSON']];
  const boxes=options.map(([,label])=>{
    const row=flowNode('label','evField');
    const input=document.createElement('input');
    input.type='checkbox';input.onchange=render;
    row.append(input,document.createTextNode(label));controls.append(row);
    return input;
  });
  function check(m){
    const key=m.id;
    const format=plans[key]?.[0]?.format?.toUpperCase()||m.info;
    return {name:m.title,access:m.access,format,
      noKey:/^no (?:api )?key/i.test(m.access),tryNow:Boolean(cardLive&&(plans[key]?.length||testerGaps[key]==='post')),json:/\bJSON\b/i.test(format||'')};
  }
  function render(){
    const wants=options.map(([k],i)=>boxes[i].checked?k:null).filter(Boolean);
    const matches=m=>wants.every(key=>check(m)[key]);
    const others=entries.slice(1).filter(matches);
    const current=check(model);
    output.replaceChildren();
    const missing=options.filter(([key])=>wants.includes(key)&&!current[key]).map(([k])=>({noKey:'keyless access',tryNow:'browser testing',json:'JSON output'})[k]);
    evLabel(output,!wants.length?'Choose what your project needs':missing.length?'Not confirmed for this listing':'Matches the selected requirements','evHeadline');
    if(!wants.length)evLabel(output,[current.access,current.tryNow?'Browser test available':'Check the provider for testing'].filter(Boolean).join(' · '),'evText');
    if(missing.length)evLabel(output,'Check '+missing.join(' and ')+' before choosing '+model.title+'.','evText');
    if(wants.length){
      const detail=flowNode('div','evChecks');
      for(const [key,label] of options){
        if(!wants.includes(key))continue;
        const state=key==='noKey'?current.access:key==='tryNow'?(current.tryNow?'Available':'Unavailable here'):current.json?'JSON listed':'Check output format';
        evLabel(detail,label.replace('I need ',''),'evText');
        evLabel(detail,state,'evValue');
      }
      output.append(detail);
    }
    if(others.length){
      evLabel(output,'Related listings to compare');
      for(const m of others)output.insertAdjacentHTML('beforeend',action('open:s:'+m.index,m.title+' →','evOther'));
    }
    const format=/^(?:JSON|XML|RSS|SVG|HTML|text|GeoJSON|CSV|YAML|image)$/i.test(current.format)?current.format:undefined;
    flowJSON(raw,{name:current.name,summary:model.summary,...(op?evOperation(op):{}),access:current.access,format,browserTest:current.tryNow,requirements:wants,
      unconfirmed:missing,reference:e.url||undefined},'Project check · JSON');
  }
  box.append(controls,output);render();
}
function evSample(box,raw,e){
  const rows=[];
  function visit(value,parts){
    if(value&&typeof value==='object'){
      for(const [key,child] of Object.entries(value))visit(child,parts.concat(key));
    }else rows.push([parts,value]);
  }
  visit(e.sample,[]);
  const display=([parts])=>parts.filter(k=>!/^\d+$/.test(k)).join(' › ')||'Value '+(Number(parts.at(-1))+1);
  const labels=rows.map(display);
  const stage=flowNode('div','evAnswer');
  const draw=i=>{
    const [path,v]=rows[i];
    stage.replaceChildren();
    evLabel(stage,labels[i],'flLabel');
    evLabel(stage,String(v??'Missing'),'evHeadline');
    flowJSON(raw,e.sample,'Saved excerpt · JSON');
  };
  if(labels.length<=5)flowChoices(box,labels,draw);
  else{evSelect(box,'Inspect a sample field',labels,draw);draw(0)}
  box.append(stage);
}
function evidenceVisual(box,raw,e,model){
  const kind=evidenceType(e);
  box.dataset.evidenceMode=kind;
  let heading,caption;
  if(kind==='pages'){
    evPages(box,raw,e);
    heading=e.observed?'Inside the catalog':'Plan a catalog request';
    caption=e.observed?'One catalog record, shown in part. File access depends on the publisher.':'Adjust page size and position locally. No request is sent.';
  }else if(kind==='formats'||kind==='verbs'){
    evFormats(box,raw,e);
    heading='Explore the repository';
    caption=e.observed?'The saved XML format list is shown as JSON. The second view describes the Identify request.':'These two requests read repository metadata in XML. The JSON describes each request.';
  }else if(kind==='response'&&model.id==='community-2'){
    evRainfall(box,raw,e);
    heading='How much rain fell?';
    caption='Historical district example from India’s weather service. Values are shown as published.';
  }else if(kind==='response'&&model.id==='community-1096'){
    evBranch(box,raw,e);
    heading='From code to bank branch';
    caption='Example from Razorpay. Check current branch details with the bank.';
  }else if(kind==='response'){
    evSample(box,raw,e);
    heading='Inside the example';
    caption='Select a field to inspect its saved value.';
  }else if(kind==='operations'||kind==='fields'){
    evFields(box,raw,e,model);
    const hasFields=Boolean(e.inputs?.length||e.outputs?.length||e.operations?.some(o=>o.inputs?.length||o.outputs?.length));
    heading=e.functions?'Explore service fields':e.operations?.length>1?'Explore the endpoints':hasFields?'Choose the fields you need':'Explore the request';
    caption=e.functions?'Choose a named function for its published parameters, or use the service overview to compare labels across functions.':e.catalogInputs?'These inputs come from the saved request. Verify them against the current provider guide.':e.status==='registry'&&model.id.startsWith('kr-')?'Registry labels may span several operations. Select fields to make a local checklist.':
      hasFields?'Choose fields to build a local JSON reference. No request is sent.':
      'Explore the listed paths locally. Verify availability with the provider.';
  }else if(e.check?.fields?.length){
    evFields(box,raw,{outputs:e.check.fields,url:e.url},model);
    heading='Explore the returned fields';
    caption='Field names from the last successful '+(e.check.demo==='server'?'server':'browser')+' check. The JSON is a local selection, not a live response.';
  }else if(kind==='guide'){
    evGuide(box,raw,e,model);
    heading=e.concepts?'What you can do':'Inside the documentation';
    caption=e.concepts?'Explore the available uses. Check the source for conditions.':'Explore sections identified in the linked documentation. No sample response is available here.';
  }else{
    evCompare(box,raw,e,model);
    heading='Will this fit your project?';
    caption=evMessage(e)||'Check the linked source for details before integrating.';
  }
  if(e.status==='snapshot'&&kind!=='compare')caption='Saved reference. Check the current version before integrating. '+caption;
  if(evidenceRestricted(e)&&kind!=='compare')caption=evMessage(e)+' '+caption;
  const stamp=e.catalogInputs?'Saved request':e.observed?'Saved metadata':evidenceName(e);
  return [heading,stamp+(e.date?' · '+shortDay(e.date):''),caption];
}
