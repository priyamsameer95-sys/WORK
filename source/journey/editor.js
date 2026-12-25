// Encode only edited fields. Untouched provider URLs, including their escaping,
// must agree byte for byte with the local server in request_rules.py.
function requestURL(plan,params){
  const changed=new Map();
  const idx=plan.url.indexOf('?');
  const base=idx<0?plan.url:plan.url.slice(0,idx);
  const [root,...path]=base.slice(8).split('/');
  for(const f of plan.fields){
    const value=params[f.key];
    if(value==null||value===f.default)continue;
    if(f.path!=null)path[f.path]=encodeURIComponent(value);
    else changed.set(f.key,value);
  }
  if(!changed.size&&'https://'+[root,...path].join('/')===base)return plan.url;
  const pairs=[];
  const put=(key,v)=>{if(v)pairs.push(encodeURIComponent(key)+'='+encodeURIComponent(v))};
  for(const entry of idx<0?[]:plan.url.slice(idx+1).split('&')){
    const key=decodeURIComponent(entry.split('=')[0].replaceAll('+',' '));
    if(!changed.has(key))pairs.push(entry);
    else {put(key,changed.get(key));changed.delete(key)}
  }
  changed.forEach((value,key)=>put(key,value));
  return 'https://'+root+'/'+path.join('/')+(pairs.length?'?'+pairs.join('&'):'');
}
function displayInput(f){
  const v=f.default;
  if(!v)return '';
  if(f.type==='modis')return new Date(Date.UTC(+v.slice(1,5),0,+v.slice(5))).toISOString().slice(0,10);
  if(f.type==='compact')return v.slice(0,4)+'-'+v.slice(4,6)+'-'+v.slice(6);
  return v;
}
function providerInput(f,v){
  if(!v)return '';
  if(f.type==='modis'){
    const day=(Date.parse(v)-Date.parse(v.slice(0,4)+'-01-01'))/86400000+1;
    return 'A'+v.slice(0,4)+String(day).padStart(3,'0');
  }
  if(f.type==='compact')return v.replaceAll('-','');
  return v;
}
function requestCode(opt){
  const headers=opt.headers||{}, names=Object.keys(headers);
  const isJson=opt.format==='json', image=opt.format==='image';
  const js=JSON.stringify, shell=v=>"'"+v.replaceAll("'","'\\''")+"'";
  if(opt.method==='POST'){
    const args=js({method:'POST',headers,body:opt.body});
    return {
      JavaScript:'const response = await fetch('+js(opt.url)+', '+args+');\nif (!response.ok) throw new Error("HTTP " + response.status);\nconsole.log(await response.'+(isJson?'json':'text')+'());',
      Python:'from urllib.request import Request, urlopen\nrequest = Request('+js(opt.url)+', data='+js(opt.body)+'.encode(), headers='+js(headers)+')\nwith urlopen(request, timeout=30) as response:\n    print(response.read().decode("utf-8-sig"))',
      cURL:'curl --fail '+names.map(k=>'--header '+shell(k+': '+headers[k])).join(' ')+' --data-raw '+shell(opt.body)+' '+shell(opt.url)
    };
  }
  const extra=names.length?', { headers: '+js(headers)+' }':'';
  return {
    JavaScript:'// Node.js 18+\nconst response = await fetch('+js(opt.url)+extra+');\nif (!response.ok) throw new Error("HTTP " + response.status);\nconst data = await response.'+(isJson?'json':image?'arrayBuffer':'text')+'();\nconsole.log(data);',
    Python:(isJson?'import json\n':'')+'from urllib.request import Request, urlopen\n\nrequest = Request('+js(opt.url)+(names.length?', headers='+js(headers):'')+')\nwith urlopen(request, timeout=50) as response:\n    data = '+(isJson?'json.load(response)':image?'response.read()':'response.read().decode("utf-8-sig")')+'\nprint(data)',
    cURL:'curl '+(image?'--output preview.img ':'')+'--fail --silent --show-error --globoff '+names.map(k=>'--header '+shell(k+': '+headers[k])+' ').join('')+shell(opt.url)
  };
}
function syncCode(){
  const opt=chosen(),holder=el('develop'),line=el('sampleURL');
  const expanded=!!line.querySelector('details[open]');
  if(view.invalid){
    line.textContent='Correct the inputs to see the request URL.';
    holder.textContent='Code will update when the inputs are valid.';
    return;
  }
  endpoint(line,opt.url,opt.method||'GET');
  line.querySelector('details').open=expanded;
  const source=requestCode(opt),tabs=Object.keys(source);
  holder.innerHTML='<div class="languages" role="group" aria-label="Request example">'+tabs.map(t=>'<button type="button" aria-pressed="'+(t===view.lang)+'">'+esc(t)+'</button>').join('')+'</div>'+
    code(source[view.lang],'Copy code')+
    '<p class="small">This code calls the provider directly. Some providers only accept requests from a server.</p>';
  holder.querySelectorAll('.languages button').forEach((b,i)=>b.onclick=()=>{if(view.lang===tabs[i])return;view.lang=tabs[i];syncCode();holder.querySelectorAll('.languages button')[i].focus({preventScroll:true})});
}
function parameterControl(f,i){
  const name='param-'+i, kind=f.type;
  const type=['integer','number','year'].includes(kind)?'number':['date','modis','compact'].includes(kind)?'date':kind==='month'?'month':'text';
  const value=displayInput(f);
  const attrs=' id="'+name+'" data-field="'+i+'"'+(f.optional?'':' required')+' aria-describedby="'+(f.hint?name+'-tip ':'')+name+'-error"';
  const displayName=v=>f.key==='hourly'?({temperature_2m:'Air temperature (2 m)',wind_speed_10m:'Wind speed (10 m)',relative_humidity_2m:'Relative humidity',precipitation:'Precipitation',cloud_cover:'Cloud cover'})[v]||v:v.replaceAll('_',' ');
  const input=kind==='enum'
    ?'<select'+attrs+'>'+(f.optional?'<option value="">Any</option>':'')+f.values.map(v=>'<option value="'+esc(v)+'"'+(v===value?' selected':'')+'>'+esc(displayName(v))+'</option>').join('')+'</select>'
    :'<input'+attrs+' type="'+type+'" value="'+esc(value)+'"'+
     (type==='number'?' step="'+(kind==='number'?'any':'1')+'"'+(f.min!=null?' min="'+f.min+'"':'')+(f.max!=null?' max="'+f.max+'"':''):' maxlength="180"')+'>';
  return '<div class="picker'+(['bbox','range','country'].includes(kind)?' wideField':'')+'"><label for="'+name+'" title="'+esc(f.key)+'">'+esc(f.label)+' <small>'+(f.optional?'Optional':'Required')+'</small></label>'+input+
    '<small class="fieldIssue" id="'+name+'-error" hidden></small>'+
    (f.hint?'<small id="'+name+'-tip">'+esc(f.hint)+'</small>':'')+'</div>';
}
function checkParameter(f,v){
  if(v===''&&f.optional)return '';
  if(!v||!v.trim())return 'Enter a value for '+f.label+'.';
  if(f.type==='enum')return '';
  if(f.path!=null&&(!/^[A-Za-z0-9_.;-]+$/.test(v)||v==='.'||v.includes('..')))return 'Check the identifier for '+f.label+'.';
  if(f.type==='country'&&!/^[A-Za-z]{3}(;[A-Za-z]{3}){0,4}$/.test(v))return 'Use three-letter codes like IND or IND;BRA.';
  if(f.type==='iso'&&!/^[A-Za-z]{2,3}$/.test(v))return 'Use a two or three letter code.';
  if(f.type==='slug'&&!/^[A-Za-z0-9_-]{1,100}$/.test(v))return 'Use letters, digits, underscores or dashes for '+f.label+'.';
  if(f.type==='identifier'&&!/^[A-Za-z0-9_.-]{1,75}$/.test(v))return 'Check the identifier for '+f.label+'.';
  if(f.type==='number'&&!/^-?\d{1,14}(\.\d{1,12})?$/.test(v))return 'Use a decimal number for '+f.label+'.';
  if(['integer','year'].includes(f.type)&&!/^-?\d{1,14}$/.test(v))return 'Use a whole number for '+f.label+'.';
  if(v!==v.trim()||/[<>{}\\&=?#%|\x60]|:\/\/|(?:^|\s)\/\/|\.\./.test(v))return 'Use plain text for '+f.label+'.';
  return '';
}
// Compare the same dates the reader sees, before converting to an ordinal
// day (MODIS) or compact YYYYMMDD for the provider.
function dateErrors(ranges,values){
  const errors=new Map();
  for(const {start,end,maxDays} of ranges||[]){
    if(!values[start]||!values[end])continue;
    const span=(Date.parse(values[end])-Date.parse(values[start]))/86400000;
    if(span<0)errors.set(end,'Choose an end date on or after the start date.');
    else if(maxDays&&span>maxDays)errors.set(end,'Choose an end date within '+maxDays+' days of the start date.');
  }
  return errors;
}
function createTrial(area){
  const {options,r,provider}=view;
  const labels=[...new Set(options.map(v=>v.label).filter(Boolean))];
  const pick=labels.length>1&&provider!=='community-7';
  const caption=provider==='in-reclaim-cpi'?'Request':r.variants?'State':provider==='community-0'?'Starting city':provider==='community-1'?'Starting country':provider==='sat-firms'?'Feed':'Example';
  area.innerHTML='<div class="trialHead"><h2>'+(!cardLive?'Saved example':r.family==='dataset'?'Try this dataset':'Try this API')+'</h2><button id="viewCode" type="button" aria-expanded="false" aria-controls="develop">'+svg('source')+'<span>Get code</span></button></div>'+
    '<div id="sampleURL" class="endpoint"></div>'+
    '<form id="tryForm" autocomplete="off" novalidate>'+
    (cardLive&&provider==='community-0'?'<div class="trialMobileInputs"><p id="trialInputSummary"></p><button type="button" id="trialInputToggle" aria-expanded="false" aria-controls="trialFields advancedParams">Edit inputs</button></div>':'')+
    '<div id="trialFields" class="paramGrid">'+
    (pick?'<div class="picker"><label for="region">'+caption+'</label><select id="region">'+labels.map(v=>'<option '+(v===chosen().label?'selected ':'')+'value="'+esc(v)+'">'+esc(v)+'</option>').join('')+'</select></div>':'')+
    '</div><div id="advancedParams"></div><div id="inputError" role="status"></div>'+
    '<div class="tryActions"><button class="run" type="submit" id="goLive"></button><button class="link" id="resetParams" type="button" hidden>Reset inputs</button></div></form>'+
    '<div class="requestNote"></div><div id="trialStatus" role="status" aria-atomic="true"></div><div id="develop" class="part" hidden></div><div id="responsePanel"></div>';
  const form=el('tryForm'),grid=el('trialFields'),button=el('goLive'),reset=el('resetParams');
  const codeButton=el('viewCode');
  const inputToggle=cardLive&&provider==='community-0'?el('trialInputToggle'):null;
  function showMobileInputs(show){
    form.dataset.mobileInputsCollapsed=String(!show);
    inputToggle.setAttribute('aria-expanded',String(show));
    inputToggle.textContent=show?'Hide inputs':'Edit inputs';
  }
  if(inputToggle){
    showMobileInputs(false);
    inputToggle.onclick=()=>showMobileInputs(inputToggle.getAttribute('aria-expanded')==='false');
  }
  codeButton.onclick=()=>{
    const code=el('develop');
    code.hidden=!code.hidden;
    codeButton.setAttribute('aria-expanded',String(!code.hidden));
    codeButton.querySelector('span').textContent=code.hidden?'Get code':'Hide code';
  };
  function update(message=''){
    const cancelled=!!view.controller;
    cancelTrial();
    clearTimeout(announcer);el('announce').textContent='';
    clearResponse();
    const opt=options[view.i],params=Object.create(null),values=Object.create(null);
    const inputs=Array.from(form.querySelectorAll('[data-field]'));
    for(const input of inputs)values[opt.fields[+input.dataset.field].key]=input.value;
    const rangeErrors=dateErrors(opt.dateRanges,values);
    const errors=[];
    let edited=false,custom=false;
    for(const input of inputs){
      const f=opt.fields[+input.dataset.field],v=providerInput(f,input.value);
      const msg=!input.validity.valid?f.label+' — '+input.validationMessage:checkParameter(f,v)||rangeErrors.get(f.key)||'';
      input.setAttribute('aria-invalid',String(!!msg));
      const issue=el(input.id+'-error');
      if(issue){issue.textContent=msg;issue.hidden=!msg}
      if(msg){
        errors.push({input,msg,label:f.label});
        const fold=input.closest('details');
        if(fold)fold.open=true;
      }
      if(v!==f.default)params[f.key]=v;
      if(input.value!==(view.taskDefaults?.[f.key]??displayInput(f))){
        edited=true;
        if(f.key==='hourly'||Object.hasOwn(view.taskDefaults||{},f.key))custom=true;
      }
    }
    const url=requestURL(opt,params);
    const summary=el('inputError');
    summary.textContent='';
    if(errors.length){
      summary.textContent=errors.length===1?'Check this field. ':'Check '+errors.length+' fields. ';
      for(const {input,msg,label} of errors){
        const link=document.createElement('button');
        link.type='button';link.className='link';link.textContent=label;
        link.setAttribute('aria-label',label+' · '+msg);
        link.onclick=()=>{
          if(inputToggle&&form.dataset.mobileInputsCollapsed==='true')showMobileInputs(true);
          const fold=input.closest('details');
          if(fold)fold.open=true;
          input.focus();
        };
        summary.append(link);
      }
    }else if(url.length>4096)summary.textContent='Shorten the request to fit the preview limit.';
    if(!summary.textContent&&typeof hostedIndex!=='undefined'&&hostedIndex){
      try{browserRequest({...opt,url})}
      catch{summary.textContent='This request cannot run in the browser. Change the inputs or reset to the prepared values.'}
    }
    view.params=params;view.displayValues=values;view.invalid=!!summary.textContent;view.editedURL=view.invalid?null:url;
    view.customized=custom;
    button.disabled=view.invalid;
    reset.hidden=!view.invalid&&!edited;
    if(inputToggle){
      const field=key=>opt.fields.find(f=>f.key===key);
      const city=values.latitude===field('latitude')?.default&&values.longitude===field('longitude')?.default?opt.label:'';
      const location=city||[values.latitude,values.longitude].filter(Boolean).join(', ');
      const weather=inputs.find(input=>opt.fields[+input.dataset.field].key==='hourly');
      const variable=weather?.selectedOptions?.[0]?.textContent||values.hourly;
      const duration=values.forecast_hours?values.forecast_hours+' '+(values.forecast_hours==='1'?'hour':'hours'):'';
      el('trialInputSummary').textContent=[location,variable,duration,values.timezone].filter(Boolean).join(' · ');
      if(view.invalid)showMobileInputs(true);
    }
    syncCode();paintResponse((cancelled?'Request cancelled because the inputs changed. ':'')+message);
    if(el('liveParams'))syncReference();
  }
  function setup(previous,message=''){
    grid.querySelectorAll('.picker:not(:has(#region))').forEach(n=>n.remove());
    const opt=options[view.i],fields=cardLive?opt.fields:[];
    const first=[],rest=[];
    fields.forEach((f,i)=>(fields.length>6&&f.optional&&f.default===''?rest:first).push(parameterControl(f,i)));
    grid.insertAdjacentHTML('beforeend',first.join(''));
    el('advancedParams').innerHTML=rest.length?'<details><summary>More filters ('+rest.length+')</summary><div class="paramGrid">'+rest.join('')+'</div></details>':'';
    if(previous)for(const input of form.querySelectorAll('[data-field]')){
      const f=fields[+input.dataset.field];
      if(Object.hasOwn(previous,f.key))input.value=previous[f.key];
    }
    button.hidden=!cardLive;
    const host=new URL(opt.url).hostname;
    const note=area.querySelector('.requestNote');
    const kind=/[Cc]atalog/.test(opt.evidence)?'Searches the provider’s dataset catalog. ':/[Cc]apabilit|metadata/.test(opt.evidence)?'Returns service metadata. ':'';
    note.textContent=!cardLive?'Open the local site to edit inputs or make a new request.':
      kind+'Read-only '+(opt.method||'GET')+' to '+host+(typeof hostedIndex!=='undefined'&&hostedIndex?' directly from your browser.':' via localhost.')+(opt.headers?.['x-v']?' Includes the required version header.':'');
    if(opt.method==='POST')note.insertAdjacentHTML('beforeend','<details><summary>Request body</summary>'+code(opt.body,'Copy body')+'</details>');
    if(opt.evidence?.startsWith('http')&&opt.evidence!==r.docs_url)note.insertAdjacentHTML('beforeend',' '+out(opt.evidence,'Endpoint docs'));
    view.customSandbox=!!(cardLive&&!fields.length&&!pick&&!opt.headers&&directURL(opt.url));
    update(message);
    if(cardLive){
      detail.querySelector('.directTrial')?.remove();
      if(view.customSandbox){
        note.textContent+=' This example has no documented variable inputs.';
        manualTrial(area,opt.url,true);
      }
    }
    if(provider==='community-1417')note.insertAdjacentHTML('beforeend',' '+out('https://searchpincode.in','SearchPincode.in'));
  }
  view.pickExample=(i,params={},restored)=>{
    if(!options[i])return;
    view.i=i;
    if(pick)el('region').value=options[i].label;
    history.replaceState({...history.state,preset:i},'');
    view.taskDefaults={...params};
    setup({...params,...restored});
  };
  if(pick)el('region').onchange=e=>{
    const old={...view.taskDefaults};
    if(r.variants)Object.assign(old,view.displayValues);
    if(provider==='community-0'){
      for(const key of ['hourly','forecast_hours','timezone']){
        if(Object.hasOwn(view.displayValues,key))old[key]=view.displayValues[key];
      }
    }
    view.i=options.findIndex(v=>v.label===e.target.value);
    history.replaceState({...history.state,preset:view.i},'');
    setup(old);
  };
  form.oninput=e=>{if(e.target.hasAttribute('data-field'))update()};
  reset.onclick=()=>{setup(view.taskDefaults,'Inputs restored. ');(form.querySelector('[data-field]')||button).focus()};
  form.onsubmit=e=>{
    e.preventDefault();
    if(!cardLive||view.invalid)return;
    if(view.controller){cancelTrial();view.response={cancelled:true};paintResponse();return;}
    runLive();
  };
  setup();
}
