// A provider link is not an endpoint. A URL entered here goes straight from
// the user's browser to that origin. There is no URL field on the local relay.
function directURL(raw){return inspectPublicURL(raw).url||null}
function inspectPublicURL(raw){
  if(raw.length>4096)return {error:'Shorten the URL to 4,096 characters or fewer.'};
  if(!/^https:\/\//i.test(raw))return {error:'Start the URL with https://.'};
  if(/[\x00-\x20\x7f\\{}#]/.test(raw))return {error:'Remove spaces, fragments, braces and backslashes from the URL.'};
  let url;
  try{url=new URL(raw);decodeURIComponent(url.pathname+url.search)}
  catch{return {error:'Check the URL syntax and percent encoding.'}}
  if(url.protocol!=='https:'||url.port||url.username||url.password||url.hash||
     !/^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/.test(url.hostname)||
     /\.(local|localhost|internal|test|invalid|lan|home|arpa|onion)$/.test(url.hostname))
    return {error:'Use a public domain without credentials or a custom port.'};
  const unsafe=/(?:api[-_]?key|token|passw|secret|credential|signature|authorization|session|callback|webhook|redirect|^key$|^auth$|^url$|^uri$|^sql$|^proxy$|^action$)/i;
  if(/(?:^|\/)(?:delete|remove|logout|write|update|create|register|subscribe|unsubscribe|send|reset|token|auth|login|key)(?:[./]|$)/i.test(decodeURIComponent(url.pathname)))
    return {error:'Choose a public, read-only data path.'};
  let n=0;
  for(const [k,v] of url.searchParams){
    const prefix='Parameter '+(++n)+' · ';
    if(!k)return {error:prefix+'Enter a name or remove the empty row.'};
    if(!/^[\w.$\[\]:-]{1,80}$/.test(k))return {error:prefix+'Use a simple name of at most 80 characters.'};
    if(unsafe.test(k))return {error:prefix+'Remove this restricted parameter. Never enter credentials.'};
    if(v.length>256)return {error:prefix+'Shorten the value to 256 characters.'};
    if(/[\x00-\x1f\x7f<>]|:\/\/|^\/\/|^Bearer /i.test(v))return {error:prefix+'Use a plain value without links or credentials.'};
  }
  if(n>30)return {error:'Remove extra parameters. The URL can contain at most 30.',repair:url};
  return {url};
}

// Validate once, then lay out the original tokens. Parsing and re-serializing
// the value would round long numbers and could change the order of keys.
const jsonLexeme=/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|[\[\]{}:,]/g;
function prettyJSON(source){
  JSON.parse(source);
  // Avoid amplifying the response limit through indentation.
  if(source.length>220000)return source;
  let depth=0,prev='',out='';
  for(const [token] of source.matchAll(jsonLexeme)){
    const close=token==='}'||token===']',opened=prev==='{'||prev==='[';
    if(close)depth--;
    if(prev===','||close!==opened)out+='\n'+'  '.repeat(depth);
    out+=token===':'?': ':token;
    if(token==='{'||token==='[')depth++;
    if(depth>48||out.length>1500000)return source;
    prev=token;
  }
  return out;
}
// The optional table is a projection. Preserve exact numeric spellings that
// would change via Number conversion, including decimals and exponents.
function projectJSON(source){
  JSON.parse(source);
  return JSON.parse(source.replace(jsonLexeme,token=>{
    if(!/^[\d-]/.test(token))return token;
    const n=Number(token);
    return String(n)!==token||(Number.isInteger(n)&&!Number.isSafeInteger(n))?JSON.stringify(token):token;
  }));
}
async function directData(response,wire={}){
  const mime=(response.headers.get('Content-Type')||'').split(';')[0].trim().toLowerCase();
  const isJSON=/[/+]json$/.test(mime);
  const image=['image/png','image/jpeg','image/gif','image/webp'].includes(mime);
  const binary=['application/x-protobuf','application/octet-stream','application/vnd.google.protobuf'].includes(mime);
  if(!image&&!binary&&!isJSON&&!/[/+]xml$/.test(mime)&&!['text/plain','text/csv','application/csv'].includes(mime))
    throw new Error('Choose a JSON, CSV, XML or plain text data endpoint.');
  const stream=response.body?.getReader();
  if(!stream)return 'Empty response.';
  const decoder=new TextDecoder('utf-8',{fatal:true});
  let data='',size=0;const chunks=[];
  for(;;){
    const {done,value}=await stream.read();
    if(done)break;
    size+=value.length;
    if(size>1500000){await stream.cancel();throw new Error('Preview limit reached. Choose a smaller response.')}
    if(image||binary)chunks.push(value);else data+=decoder.decode(value,{stream:true});
  }
  if(image)return new Blob(chunks,{type:mime});
  if(binary){
    const bytes=new Uint8Array(await new Blob(chunks).slice(0,128).arrayBuffer());
    return mime+' · '+size+' bytes. First '+bytes.length+' bytes in hex.\n'+Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join(' ');
  }
  data+=decoder.decode();
  if(isJSON){try{wire.rawJSON=data;data=prettyJSON(data)}catch{throw new Error('Invalid JSON from the provider.')}}
  return data||'Empty response.';
}
function requestStatus(node,message,signal){
  if(!node)return;
  if(signal)node.dataset.signal=signal;
  else node.removeAttribute('data-signal');
  if(node.textContent!==message)node.textContent=message;
}
function manualTrial(help,seed='',advanced=false){
  const ctx=view;
  const panel=document.createElement(advanced||!seed?'details':'section');
  panel.className='trial directTrial';
  const display=advanced?'<summary>Custom query parameters</summary>':
      seed?'<h2>Try a public GET</h2>':'<summary>Try your own public URL</summary>';
  const info=advanced?'This custom GET has its own URL, code and response. The prepared example stays unchanged.':
      seed?'Check the endpoint and edit its parameters before sending. This example is unverified.':
      'Paste a public data URL from the provider’s documentation. This listing has no prepared request.';
  panel.innerHTML=display+'<p>'+info+' Leave out keys and personal data.</p>'+
    '<form autocomplete="off" novalidate><div class="picker"><label for="publicURL">Public HTTPS URL</label><input id="publicURL" type="url" aria-describedby="directStatus" spellcheck="false" placeholder="https://…"></div>'+
    '<button type="button" class="link clearURL" hidden>Clear URL</button><div class="queryRows"></div>'+
    '<button type="button" class="link addParam" aria-describedby="paramBudget" disabled>+ Add parameter</button> <small id="paramBudget"></small>'+
    '<div role="status" aria-atomic="true" id="directStatus" class="directStatus"></div><div class="tryActions"><button class="run" type="submit" disabled>Run GET</button><button type="reset" class="link" hidden>Reset inputs</button></div></form>'+
    '<details class="customCode" hidden><summary>Custom GET URL and code</summary><div></div></details>'+
    '<div class="requestNote">Your browser contacts the provider directly. The provider must allow cross-origin requests (CORS).</div><div class="part jsonView"></div>';
  help.after(panel);
  const field=el('publicURL'),form=panel.querySelector('form'),grid=panel.querySelector('.queryRows');
  const output=panel.querySelector('.jsonView'),note=panel.querySelector('.directStatus');
  const button=form.querySelector('[type=submit]'),reset=form.querySelector('[type=reset]'),add=form.querySelector('.addParam');
  const clear=form.querySelector('.clearURL'),custom=panel.querySelector('.customCode');
  let initial=seed,base='',pending=null,serial=0;
  function labelRows(){
    Array.from(grid.children).forEach((item,i)=>{
      const [key,value]=item.querySelectorAll('input');
      const row='parameter '+(i+1)+(key.value?' · '+key.value:'');
      item.setAttribute('aria-label','Query '+row);
      key.setAttribute('aria-label','Parameter '+(i+1)+' name');
      value.setAttribute('aria-label','Value for '+row);
      item.querySelector('button').setAttribute('aria-label','Remove '+row);
    });
  }
  function row(k,v){
    const item=document.createElement('div');
    item.className='queryRow';item.id='query-'+(++serial);item.setAttribute('role','group');
    item.innerHTML='<label class="picker">Parameter<input type="text" maxlength="80" placeholder="Name"></label><label class="picker">Value<input type="text" maxlength="256"></label><button class="link" type="button">Remove</button>';
    const [key,value]=item.querySelectorAll('input');
    key.value=k;value.value=v;
    item.querySelector('button').onclick=()=>{
      const near=item.nextElementSibling||item.previousElementSibling;
      item.remove();edit('Parameter removed. ');
      (near?.querySelector('input')||add).focus();
    };
    grid.append(item);return key;
  }
  function sync(typed,issue='',message=''){
    if(pending){
      pending.abort();pending=null;
      message+='Request cancelled because the inputs changed. ';
    }
    output.replaceChildren();
    const {url,error,repair}=inspectPublicURL(field.value);
    if(typed){
      // A 31st safe parameter can be removed in the grid. Rejected credentials
      // and invalid paths are never projected into rows, code or a request.
      const editable=url||repair;
      base=editable?.href.split('?')[0]||'';
      grid.replaceChildren();
      if(editable)for(const [key,value] of editable.searchParams)row(key,value);
    }
    labelRows();
    reset.hidden=!initial||(field.value===initial&&!issue);
    clear.hidden=!field.value;
    add.disabled=!base||grid.children.length>=30;
    el('paramBudget').textContent=(base?grid.children.length+' of ':'Up to ')+'30 parameters';
    const reason=issue||(field.value&&!url?error:'');
    field.setAttribute('aria-invalid',String(!!reason));
    requestStatus(note,message+(reason||(url?'Ready to send a GET request.':'Enter a public HTTPS URL.')),reason?'del':'');
    button.disabled=!url||!!issue;
    button.textContent=url?'Run GET on '+url.hostname:'Run GET';
    custom.hidden=button.disabled;
    const snippets=custom.querySelector('div');
    if(custom.hidden){snippets.replaceChildren();return;}
    const source=requestCode({url:url.href,format:'text'});
    snippets.innerHTML=code(url.href,'Copy custom URL')+Object.entries(source).map(([lang,sample])=>
      '<h3>'+esc(lang)+'</h3>'+code(sample,'Copy '+lang)).join('');
  }
  function edit(message=''){
    if(!base)return;
    const url=new URL(base);
    let issue='';
    for(const item of grid.children){
      const [key,val]=item.querySelectorAll('input');
      if(!key.value){issue='Enter a parameter name or remove the empty row.';continue}
      url.searchParams.append(key.value,val.value);
    }
    field.value=url.href;
    sync(false,issue,message);
  }
  field.oninput=()=>sync(true);
  field.onchange=()=>{if(!seed&&directURL(field.value)){initial=field.value;reset.hidden=true}};
  grid.oninput=()=>edit();
  add.onclick=()=>{const name=row('','');edit();name.focus()};
  clear.onclick=()=>{field.value='';sync(true,'','URL cleared. ');field.focus()};
  form.onreset=e=>{e.preventDefault();field.value=initial;sync(true,'','Inputs restored. ');field.focus()};
  field.value=seed;sync(true);
  ctx.cancelDirect=()=>{if(pending){pending.abort();pending=null}};
  form.onsubmit=async e=>{
    e.preventDefault();
    if(pending){pending.abort();pending=null;sync(false,'','Request cancelled. ');return}
    const url=directURL(field.value);
    if(!url||button.disabled)return;
    const controller=pending=new AbortController();
    const timer=setTimeout(()=>controller.abort(),15000);
    const current=()=>view===ctx&&pending===controller;
    const sent=new Date().toLocaleString();
    output.replaceChildren();requestStatus(note,'Waiting for '+url.hostname+'…');button.textContent='Cancel request';
    try{
      const res=await fetch(url.href,{method:'GET',mode:'cors',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal:controller.signal});
      if(!current())return;
      if(!res.ok)throw new Error('Provider returned HTTP '+res.status+'. Check the endpoint and inputs.');
      const wire={},body=await directData(res,wire);
      if(!current())return;
      requestStatus(note,'Live response · HTTP '+res.status+' · GET · '+sent,'get');
      if(body instanceof Blob){
        const img=document.createElement('img'),href=URL.createObjectURL(body);
        img.alt='Provider image';img.onload=img.onerror=()=>URL.revokeObjectURL(href);
        img.src=href;output.append(img);
      }else{
        output.innerHTML=code(body,'Copy response');
        if(wire.rawJSON)output.querySelector('pre').copySource=wire.rawJSON;
      }
    }catch(err){
      if(!current())return;
      requestStatus(note,err.name==='AbortError'?'Request timed out.':err instanceof TypeError?
        'The browser could not read the response. Check the URL, network and provider CORS policy. Redirects are blocked.':err.message,'del');
    }finally{
      clearTimeout(timer);
      if(current()){pending=null;button.textContent='Run GET on '+url.hostname}
    }
  };
}

// The hosted edition is static. Only the loopback edition has a local relay.
const hostedIndex = typeof document!=='undefined' && document.documentElement?.hasAttribute?.('data-hosted')===true;
function browserRequest(opt,signal){
  let url=directURL(opt.url);
  // Permit only the two exact reviewed, read-only SELECTs, and Denmark's
  // encoded geography parameter. The pasted-URL checker stays unchanged.
  if(!url&&(!opt.method||opt.method==='GET')&&typeof extension!=='undefined'){
    const item=extension.publicItems;
    const fixed=['api-0158','api-0319'].some(id=>item?.[id]?.checkedURL===opt.url);
    const dk=item?.['api-0121']?.checkedURL;
    if(fixed||(dk&&['2024K1','2024K2','2024K3','2024K4'].some(t=>dk.replace('Tid=2024K1','Tid='+t)===opt.url))){
      url=new URL(opt.url);
    }
  }
  if(!url)throw Error('This URL cannot be previewed safely in the browser. Open the provider documentation.');
  const method=opt.method||'GET';
  const headers={};
  const nsw=method==='GET'&&['OnlineCDC','OnlineDA'].some(name=>
    opt.url==='https://api.apps1.nsw.gov.au/eplanning/data/v0/'+name);
  if(nsw&&(opt.headers?.PageNumber!=='1'||opt.headers.PageSize!=='1'||
    opt.headers.filters!=='{"filters":{"LodgementDateFrom":"2026-10-01","LodgementDateTo":"2026-10-20"}}'||
    Object.keys(opt.headers).length!==3))throw Error('Use the provider for this request.');
  for(const [k,v] of Object.entries(opt.headers||{})){
    // Our relay identifies itself. Browsers supply their own User-Agent.
    // Never discard a provider's required header to make a preset appear runnable.
    if(k==='User-Agent' && /^CommonIndices\/2\.0(?: \(public API directory, interactive preview\)| \(https:\/\/github\.com\/priyamsameer95-sys\/WORK\))?$/.test(v))continue;
    if(!nsw&&!/^(accept|content-type|x-v)$/i.test(k))throw Error('Use the provider for this request.');
    headers[k]=v;
  }
  const init={method,headers,signal,mode:'cors',credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer'};
  if(method==='POST' && typeof opt.body==='string')init.body=opt.body;
  else if(method!=='GET')throw Error('Use the provider for this request.');
  return {url,init};
}
// The client, facets, result actions and editor share exactly one eligible set.
// Keep local relay plans and the offline sample pack intact.
function configureHostedPlans(plans,cards,gaps){
  const localOnly=new Set(typeof extension!=='undefined'?extension.localOnly:[]);
  const unavailable=new Set(typeof extension!=='undefined'?extension.unavailableDefaults:[]);
  for(const [id,options] of Object.entries(plans)){
    if(localOnly.has(id)||unavailable.has(id)){
      plans[id]=[];
      if(cards[id])cards[id][9]=0;
      gaps[id]=localOnly.has(id)?'The provider responded through the local tester. Direct browser access failed.':'The last request failed. Check the provider guide before trying again.';
      continue;
    }
    const allowed=options.filter(opt=>{
      try{browserRequest(opt);return true;}catch{return false;}
    });
    if(allowed.length===options.length)continue;
    plans[id]=allowed;
    if(!allowed.length){
      if(cards[id])cards[id][9]=0;
      gaps[id]='This request needs a provider-specific URL or headers. Use the provider documentation to run it outside this browser.';
    }
  }
}
async function hostedRead(opt,signal){
  const {url,init}=browserRequest(opt,signal);
  const response=await fetch(url.href,init);
  if(!response.ok)throw Error('The provider returned HTTP '+response.status+'. Check the inputs or try again later.');
  const mime=(response.headers.get('Content-Type')||'').split(';')[0].trim();
  const svg=opt.format==='SVG'&&mime==='image/svg+xml';
  const wire={};
  let data;
  if(svg){
    const raw=await response.blob();
    if(raw.size>1500000)throw Error('Image exceeds the preview limit.');
    data=raw;
  }else data=await directData(response,wire);
  if(data instanceof Blob){
    if(!/^(image\/(jpeg|png)|image\/svg\+xml)$/.test(mime))throw Error('Unsupported image format.');
    const blob=data;
    data=await new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result);
      reader.onerror=()=>reject(reader.error);
      reader.readAsDataURL(blob);
    });
  }else if((opt.format||'').toUpperCase()==='JSON'){
    return {ok:true,json:async()=>({url:opt.url,rawJSON:wire.rawJSON??data,http:response.status})};
  }
  return {ok:true,json:async()=>({url:opt.url,data,http:response.status})};
}
function hostedError(err){
  return err instanceof TypeError?'The provider could not be reached from this browser. It may block cross-origin requests. Open the provider link to try directly.':
    err instanceof SyntaxError?'The response was not valid JSON. Check the provider documentation.':err.message;
}
