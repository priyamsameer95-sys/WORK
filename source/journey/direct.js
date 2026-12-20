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
  if(!isJSON&&!/[/+]xml$/.test(mime)&&!['text/plain','text/csv','application/csv'].includes(mime))
    throw new Error('Choose a JSON, CSV, XML or plain text data endpoint.');
  const stream=response.body?.getReader();
  if(!stream)return 'Empty response.';
  const decoder=new TextDecoder('utf-8',{fatal:true});
  let data='',size=0;
  for(;;){
    const {done,value}=await stream.read();
    if(done)break;
    size+=value.length;
    if(size>1500000){await stream.cancel();throw new Error('Preview limit reached. Choose a smaller response.')}
    data+=decoder.decode(value,{stream:true});
  }
  data+=decoder.decode();
  if(isJSON){try{data=JSON.stringify(JSON.parse(data),null,2)}catch{throw new Error('Invalid JSON from the provider.')}}
  return data||'Empty response.';
}
function manualTrial(help){
  const ctx=view;
  const panel=document.createElement('section');
  panel.className='trial directTrial';
  panel.innerHTML='<h2>Try a public GET</h2><p>This listing has no prepared request. Paste a public endpoint from the provider’s docs to edit its parameters. Leave out keys and personal data.</p>'+
    '<form autocomplete="off" novalidate><div class="picker"><label for="publicURL">Public HTTPS URL</label><input id="publicURL" type="url" maxlength="4096" spellcheck="false" placeholder="https://…"></div>'+
    '<div class="paramGrid"></div><div role="status" class="directStatus"></div><div class="tryActions"><button class="run" type="submit" disabled>Run GET</button><button type="reset" class="link" hidden>Reset inputs</button></div></form>'+
    '<div class="requestNote">Your browser contacts the provider directly. The provider must allow cross-origin requests (CORS).</div><div class="part jsonView"></div>';
  help.after(panel);
  const field=el('publicURL'),form=panel.querySelector('form'),grid=panel.querySelector('.paramGrid');
  const output=panel.querySelector('.jsonView'),note=panel.querySelector('.directStatus');
  const button=form.querySelector('button'),reset=form.querySelector('[type=reset]');
  let initial='';
  function sync(typed){
    cancelTrial();output.replaceChildren();button.textContent='Run GET';
    const url=directURL(field.value);
    if(typed){
      initial=field.value;
      grid.replaceChildren();
      if(url)for(const [key,value] of url.searchParams){
        const item=document.createElement('label'),input=document.createElement('input');
        item.className='picker';item.textContent=key;
        input.value=value;input.maxLength=256;input.dataset.key=key;
        item.append(input);grid.append(item);
      }
    }
    reset.hidden=field.value===initial;
    note.textContent=field.value&&!url?'Use a public HTTPS data endpoint without credentials or private addresses.':'';
    button.disabled=!url;
    if(url)button.textContent='Run GET on '+url.hostname;
  }
  field.oninput=()=>sync(true);
  grid.oninput=()=>{
    const url=new URL(initial);
    url.search='';
    for(const input of grid.querySelectorAll('input'))url.searchParams.append(input.dataset.key,input.value);
    field.value=url.href;
    sync(false);
  };
  form.onreset=e=>{e.preventDefault();field.value=initial;sync(true)};
  form.onsubmit=async e=>{
    e.preventDefault();
    if(ctx.controller){cancelTrial();sync(false);note.textContent='Request cancelled.';return}
    const url=directURL(field.value);
    if(!url)return;
    const controller=new AbortController();
    ctx.controller=controller;
    const timer=setTimeout(()=>controller.abort(),15000);
    const current=()=>view===ctx&&ctx.controller===controller;
    output.replaceChildren();note.textContent='Waiting for '+url.hostname+'…';button.textContent='Cancel request';
    try{
      const res=await fetch(url.href,{method:'GET',mode:'cors',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal:controller.signal});
      if(!current())return;
      if(!res.ok)throw new Error('Provider returned HTTP '+res.status+'. Check the endpoint and inputs.');
      const body=await directData(res);
      if(!current())return;
      note.textContent='Live response · HTTP '+res.status;
      output.innerHTML=code(body,'Copy response');
    }catch(err){
      if(!current())return;
      note.textContent=err.name==='AbortError'?'Request timed out.':err instanceof TypeError?
        'The browser could not read the response. Check the URL, network and provider CORS policy. Redirects are blocked.':err.message;
    }finally{
      clearTimeout(timer);
      if(current()){ctx.controller=null;button.textContent='Run GET on '+url.hostname}
    }
  };
}
