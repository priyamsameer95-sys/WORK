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
  holder.querySelectorAll('.languages button').forEach((b,i)=>b.onclick=()=>{view.lang=tabs[i];syncCode();holder.querySelectorAll('.languages button')[i].focus({preventScroll:true})});
}
function parameterControl(f,i){
  const name='param-'+i, kind=f.type;
  const type=['integer','number','year'].includes(kind)?'number':['date','modis','compact'].includes(kind)?'date':kind==='month'?'month':'text';
  const value=displayInput(f);
  const attrs=' id="'+name+'" data-field="'+i+'"'+(f.optional?'':' required')+(f.hint?' aria-describedby="'+name+'-tip"':'');
  const displayName=v=>f.key==='hourly'?({temperature_2m:'Air temperature (2 m)',wind_speed_10m:'Wind speed (10 m)',relative_humidity_2m:'Relative humidity',precipitation:'Precipitation',cloud_cover:'Cloud cover'})[v]||v:v.replaceAll('_',' ');
  const input=kind==='enum'
    ?'<select'+attrs+'>'+(f.optional?'<option value="">Any</option>':'')+f.values.map(v=>'<option value="'+esc(v)+'"'+(v===value?' selected':'')+'>'+esc(displayName(v))+'</option>').join('')+'</select>'
    :'<input'+attrs+' type="'+type+'" value="'+esc(value)+'"'+
     (type==='number'?' step="'+(kind==='number'?'any':'1')+'"'+(f.min!=null?' min="'+f.min+'"':'')+(f.max!=null?' max="'+f.max+'"':''):' maxlength="180"')+(f.optional?' placeholder="Optional"':'')+'>';
  return '<div class="picker'+(['bbox','range','country'].includes(kind)?' wideField':'')+'"><label for="'+name+'" title="'+esc(f.key)+'">'+esc(f.label)+'</label>'+input+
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
function createTrial(area){
  const {options,r,provider}=view;
  const labels=[...new Set(options.map(v=>v.label).filter(Boolean))];
  const pick=labels.length>1&&provider!=='community-7';
  const caption=provider==='in-reclaim-cpi'?'Request':r.variants?'State':provider==='community-0'?'Starting city':provider==='community-1'?'Starting country':provider==='sat-firms'?'Feed':'Example';
  area.innerHTML='<div class="trialHead"><h2>'+(!cardLive?'Saved example':r.family==='dataset'?'Try this dataset':'Try this API')+'</h2><button id="viewCode" type="button" aria-expanded="false" aria-controls="develop">'+svg('source')+'<span>Get code</span></button></div>'+
    '<div id="sampleURL" class="endpoint"></div>'+
    '<form id="tryForm" autocomplete="off" novalidate><div id="trialFields" class="paramGrid">'+
    (pick?'<div class="picker"><label for="region">'+caption+'</label><select id="region">'+labels.map(v=>'<option '+(v===chosen().label?'selected ':'')+'value="'+esc(v)+'">'+esc(v)+'</option>').join('')+'</select></div>':'')+
    '</div><div id="advancedParams"></div><div id="inputError" role="status"></div>'+
    '<div class="tryActions"><button class="run" type="submit" id="goLive"></button><button class="link" id="resetParams" type="button" hidden>Reset inputs</button></div></form>'+
    '<div class="requestNote"></div><div id="develop" class="part" hidden></div><div id="responsePanel"></div>';
  const form=el('tryForm'),grid=el('trialFields'),button=el('goLive'),reset=el('resetParams');
  const codeButton=el('viewCode');
  codeButton.onclick=()=>{
    const code=el('develop');
    code.hidden=!code.hidden;
    codeButton.setAttribute('aria-expanded',String(!code.hidden));
    codeButton.querySelector('span').textContent=code.hidden?'Get code':'Hide code';
  };
  function update(){
    cancelTrial();
    clearTimeout(announcer);el('announce').textContent='';
    clearResponse();
    const opt=options[view.i],params=Object.create(null);
    let error='';
    for(const input of grid.parentNode.querySelectorAll('[data-field]')){
      const f=opt.fields[+input.dataset.field],v=providerInput(f,input.value);
      const msg=!input.validity.valid?f.label+' — '+input.validationMessage:checkParameter(f,v);
      input.setAttribute('aria-invalid',String(!!msg));
      if(!error&&msg){
        error=msg;
        const fold=input.closest('details');
        if(fold)fold.open=true;
      }
      if(v!==f.default)params[f.key]=v;
    }
    const url=requestURL(opt,params);
    if(url.length>4096&&!error)error='Shorten the request to fit the preview limit.';
    el('inputError').textContent=error;
    view.params=params;view.invalid=!!error;view.editedURL=error?null:url;
    button.disabled=!!error;
    reset.hidden=!error&&!Object.keys(params).length;
    syncCode();paintResponse();
    if(el('liveParams'))syncReference();
  }
  function setup(previous){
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
    update();
    if(cardLive){
      detail.querySelector('.directTrial')?.remove();
      if(!fields.length&&!pick&&!opt.headers&&directURL(opt.url)){
        note.textContent+=' This example has no documented variable inputs.';
        manualTrial(area,opt.url,true);
      }
    }
    if(provider==='community-1417')note.insertAdjacentHTML('beforeend',' '+out('https://searchpincode.in','SearchPincode.in'));
  }
  view.pickExample=(i,params={})=>{
    if(!options[i])return;
    view.i=i;
    if(pick)el('region').value=options[i].label;
    history.replaceState({...history.state,preset:i},'');
    setup(params);
  };
  if(pick)el('region').onchange=e=>{
    const old=r.variants?view.params:null;
    view.i=options.findIndex(v=>v.label===e.target.value);
    history.replaceState({...history.state,preset:view.i},'');
    setup(old);
  };
  form.oninput=e=>{if(e.target.hasAttribute('data-field'))update()};
  reset.onclick=()=>{setup();(form.querySelector('[data-field]')||button).focus({preventScroll:true})};
  form.onsubmit=e=>{
    e.preventDefault();
    if(!cardLive||view.invalid)return;
    if(view.controller){cancelTrial();view.response={cancelled:true};paintResponse();say('Request cancelled.');return;}
    runLive();
  };
  setup();
}
