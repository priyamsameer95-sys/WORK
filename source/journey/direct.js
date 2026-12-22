// A provider link is not an endpoint. A URL entered here goes straight from
// the user's browser to that origin. There is no URL field on the local relay.
function directURL(raw){
  if(!/^https:\/\//i.test(raw)||raw.length>4096||/[\x00-\x20\x7f\\{}#]/.test(raw))return null;
  let url;
  try{url=new URL(raw)}catch{return null}
  if(url.protocol!=='https:'||url.port||url.username||url.password||url.hash||
     !/^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/.test(url.hostname)||
     /\.(local|localhost|internal|test|invalid|lan|home|arpa|onion)$/.test(url.hostname))return null;
  const unsafe=/(?:api[-_]?key|token|passw|secret|credential|signature|authorization|session|callback|webhook|redirect|^key$|^auth$|^url$|^uri$|^sql$|^proxy$|^action$)/i;
  try{
    if(/(?:^|\/)(?:delete|remove|logout|write|update|create|register|subscribe|unsubscribe|send|reset|token|auth|login|key)(?:[./]|$)/i.test(decodeURIComponent(url.pathname)))return null;
  }catch{return null}
  if([...url.searchParams].length>30)return null;
  for(const [k,v] of url.searchParams){
    if(!/^[\w.$\[\]:-]{1,80}$/.test(k)||unsafe.test(k)||v.length>256||/[\x00-\x1f\x7f<>]|:\/\/|^\/\/|^Bearer /i.test(v))return null;
  }
  return url;
}
async function directData(response){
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
  if(isJSON){try{data=JSON.stringify(JSON.parse(data),null,2)}catch{throw new Error('Invalid JSON from the provider.')}}
  return data||'Empty response.';
}
function manualTrial(help,seed='',advanced=false){
  const ctx=view;
  const panel=document.createElement(advanced||!seed?'details':'section');
  panel.className='trial directTrial';
  const display=advanced?'<summary>Custom query parameters</summary>':
      seed?'<h2>Try a public GET</h2>':'<summary>Try your own public URL</summary>';
  const info=advanced?'These requests run in your browser. Only add parameters supported by the provider.':
      seed?'Check the endpoint and edit its parameters before sending. This example is unverified.':
      'Paste a public data URL from the provider’s documentation. This listing has no prepared request.';
  panel.innerHTML=display+'<p>'+info+' Leave out keys and personal data.</p>'+
    '<form autocomplete="off" novalidate><div class="picker"><label for="publicURL">Public HTTPS URL</label><input id="publicURL" type="url" maxlength="4096" spellcheck="false" placeholder="https://…"></div>'+
    '<div class="queryRows"></div><button type="button" class="link addParam" disabled>+ Add parameter</button>'+
    '<div role="status" class="directStatus"></div><div class="tryActions"><button class="run" type="submit" disabled>Run GET</button><button type="reset" class="link" hidden>Reset inputs</button></div></form>'+
    '<div class="requestNote">Your browser contacts the provider directly. The provider must allow cross-origin requests (CORS).</div><div class="part jsonView"></div>';
  help.after(panel);
  const field=el('publicURL'),form=panel.querySelector('form'),grid=panel.querySelector('.queryRows');
  const output=panel.querySelector('.jsonView'),note=panel.querySelector('.directStatus');
  const button=form.querySelector('[type=submit]'),reset=form.querySelector('[type=reset]'),add=form.querySelector('.addParam');
  let initial=seed,base='',pending=null;
  function row(k,v){
    const item=document.createElement('div');
    item.className='queryRow';
    item.innerHTML='<label class="picker">Parameter<input type="text" maxlength="80" placeholder="Name"></label><label class="picker">Value<input type="text" maxlength="256"></label><button class="link" type="button" aria-label="Remove parameter">Remove</button>';
    const [key,value]=item.querySelectorAll('input');
    key.value=k;value.value=v;
    item.querySelector('button').onclick=()=>{item.remove();edit();add.focus()};
    grid.append(item);return key;
  }
  function sync(typed,issue=''){
    if(pending){pending.abort();pending=null}
    output.replaceChildren();
    const url=directURL(field.value);
    if(typed){
      if(!seed)initial=field.value;
      base=url?.href.split('?')[0]||'';
      grid.replaceChildren();
      if(url)for(const [key,value] of url.searchParams)row(key,value);
    }
    reset.hidden=field.value===initial&&!issue;
    add.disabled=!base||grid.children.length>=30;
    note.textContent=issue||(field.value&&!url?'Use a public HTTPS endpoint with no keys or private addresses.':'');
    button.disabled=!url||!!issue;
    button.textContent=url?'Run GET on '+url.hostname:'Run GET';
  }
  function edit(){
    if(!base)return;
    const url=new URL(base);
    let issue='';
    for(const item of grid.children){
      const [key,val]=item.querySelectorAll('input');
      if(!key.value){issue='Enter a parameter name or remove the empty row.';continue}
      url.searchParams.append(key.value,val.value);
    }
    field.value=url.href;
    sync(false,issue);
  }
  field.oninput=()=>sync(true);
  grid.oninput=edit;
  add.onclick=()=>{const name=row('','');edit();name.focus()};
  form.onreset=e=>{e.preventDefault();field.value=initial;sync(true)};
  field.value=seed;sync(true);
  ctx.cancelDirect=()=>{if(pending){pending.abort();pending=null}};
  form.onsubmit=async e=>{
    e.preventDefault();
    if(pending){sync(false);note.textContent='Request cancelled.';return}
    const url=directURL(field.value);
    if(!url||button.disabled)return;
    const controller=pending=new AbortController();
    const timer=setTimeout(()=>controller.abort(),15000);
    const current=()=>view===ctx&&pending===controller;
    output.replaceChildren();note.textContent='Waiting for '+url.hostname+'…';button.textContent='Cancel request';
    try{
      const res=await fetch(url.href,{method:'GET',mode:'cors',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal:controller.signal});
      if(!current())return;
      if(!res.ok)throw new Error('Provider returned HTTP '+res.status+'. Check the endpoint and inputs.');
      const body=await directData(res);
      if(!current())return;
      note.textContent='Live response · HTTP '+res.status;
      if(body instanceof Blob){
        const img=document.createElement('img'),href=URL.createObjectURL(body);
        img.alt='Provider image';img.onload=img.onerror=()=>URL.revokeObjectURL(href);
        img.src=href;output.append(img);
      }else output.innerHTML=code(body,'Copy response');
    }catch(err){
      if(!current())return;
      note.textContent=err.name==='AbortError'?'Request timed out.':err instanceof TypeError?
        'The browser could not read the response. Check the URL, network and provider CORS policy. Redirects are blocked.':err.message;
    }finally{
      clearTimeout(timer);
      if(current()){pending=null;button.textContent='Run GET on '+url.hostname}
    }
  };
}

// The hosted edition is static. Only the loopback edition has a local relay.
const hostedIndex = typeof document!=='undefined' && document.documentElement?.hasAttribute?.('data-hosted')===true;
async function hostedRead(opt,signal){
  const url=directURL(opt.url);
  if(!url)throw Error('This URL cannot be previewed safely in the browser. Open the provider documentation.');
  const method=opt.method||'GET';
  const headers={};
  for(const [k,v] of Object.entries(opt.headers||{})){
    if(!/^(accept|content-type|x-v)$/i.test(k))throw Error('Use the provider for this request.');
    headers[k]=v;
  }
  const init={method,headers,signal,mode:'cors',credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer'};
  if(method==='POST' && typeof opt.body==='string')init.body=opt.body;
  else if(method!=='GET')throw Error('Use the provider for this request.');
  const response=await fetch(url.href,init);
  if(!response.ok)throw Error('The provider returned HTTP '+response.status+'. Check the inputs or try again later.');
  const mime=(response.headers.get('Content-Type')||'').split(';')[0].trim();
  const svg=opt.format==='SVG'&&mime==='image/svg+xml';
  let data;
  if(svg){
    const raw=await response.blob();
    if(raw.size>1500000)throw Error('Image exceeds the preview limit.');
    data=raw;
  }else data=await directData(response);
  if(data instanceof Blob){
    if(!/^(image\/(jpeg|png)|image\/svg\+xml)$/.test(mime))throw Error('Unsupported image format.');
    const blob=data;
    data=await new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result);
      reader.onerror=()=>reject(reader.error);
      reader.readAsDataURL(blob);
    });
  }else if((opt.format||'').toUpperCase()==='JSON')data=JSON.parse(data);
  return {ok:true,json:async()=>({url:opt.url,data,http:response.status})};
}
function hostedError(err){
  return err instanceof TypeError?'The provider could not be reached from this browser. It may block cross-origin requests. Open the provider link to try directly.':
    err instanceof SyntaxError?'The response was not valid JSON. Check the provider documentation.':err.message;
}
