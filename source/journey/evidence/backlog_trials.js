// Private QA fixture. Only preflighted, already shipped, single GETs can run.
document.addEventListener('DOMContentLoaded',async()=>{
  const approved=@@ALLOWED@@;
  const root=document.createElement('section');
  root.style.cssText='padding:24px;font-family:system-ui';
  root.innerHTML='<h1>Check public demo defaults</h1><button>Run approved reads</button><pre id="trial-progress">Ready</pre>';
  document.body.prepend(root);
  const output=root.querySelector('pre'),trigger=root.querySelector('button');
  const results={},jobs=new Map(),cache=new Map();
  for(const [id,spec] of Object.entries(approved)){
    const host=new URL(spec.url).hostname;
    if(!jobs.has(host))jobs.set(host,[]);
    jobs.get(host).push([id,spec]);
  }
  const wait=ms=>new Promise(res=>setTimeout(res,ms));
  const show=state=>{
    const totals={};
    for(const r of Object.values(results))totals[r.result]=(totals[r.result]||0)+1;
    output.textContent=JSON.stringify({state,total:Object.keys(approved).length,completed:Object.keys(results).length,totals},null,2);
  };
  function inspect(data){
    if(data==null||data===false||data===''||!Object.keys(Object(data)).length)return {result:'Empty response'};
    if(data.error||data.errors?.length||data.success===false||data.ok===false||Number(data.status)>=400||Number(data.code)>=400||data.status==='error')return {result:'Application error'};
    if(['data','results','items','records','features','rows'].some(k=>Array.isArray(data[k])&&!data[k].length))return {result:'No sample rows'};
    const fields=Object.keys((Array.isArray(data)?data[0]:data)||{}).filter(k=>/^[A-Za-z][A-Za-z0-9_.-]{0,57}$/.test(k)&&!/(key$|token|secret|passwor|auth|email|phone|contact|identity|session|address|cookie|private|credential)/i.test(k)).slice(0,22);
    return {result:'Passed',fields,kind:Array.isArray(data)?'array':typeof data};
  }
  async function run(id,spec){
    const opt=plans[id]?.[0];
    if(!opt||opt.url!==spec.url||opt.format!==spec.format||opt.method&&opt.method!=='GET'||opt.body)return {result:'Unavailable on hosted site'};
    try{
      const result=await (await hostedRead(opt,AbortSignal.timeout(16000))).json();
      const value=result.rawJSON??result.data;
      if(!value||value==='Empty response.')return {result:'Empty response'};
      if(spec.format==='json'){
        const data=typeof value==='string'?JSON.parse(value):value;
        if(typeof data==='string'&&/<(?:html|body|!doctype)/i.test(data))return {result:'Wrong response type'};
        return {...inspect(data),http:result.http};
      }
      if(typeof value!=='string'||/<(?:html|body|!doctype)/i.test(value))return {result:'Wrong response type'};
      if(spec.format==='xml'){
        const doc=new DOMParser().parseFromString(value,'application/xml');
        if(doc.querySelector('parsererror,error,Error,ExceptionReport'))return {result:'XML error'};
        if(id.startsWith('world-')&&(!doc.getElementsByTagNameNS('*','metadataPrefix').length||doc.documentElement.localName!=='OAI-PMH'))return {result:'Unrecognized metadata'};
      }
      if(spec.format==='csv'&&!value.trim().includes('\n'))return {result:'No sample rows'};
      if(spec.format==='image'&&!value.startsWith('data:image/'))return {result:'Invalid image'};
      return {result:'Passed',kind:spec.format,http:result.http};
    }catch(e){
      const http=Number(e.message?.match(/HTTP (\d{3})/)?.[1]);
      if(http)return {result:'Provider HTTP '+http,http};
      return {result:e.name==='TimeoutError'?'Timeout':e instanceof TypeError?'Network or CORS':e instanceof SyntaxError?'Invalid JSON':e.message.includes('limit')?'Preview size limit':'Unsupported content or request'};
    }
  }
  trigger.onclick=async()=>{
    trigger.disabled=true;
    await readyPromise;
    const queue=Array.from(jobs.values());
    async function worker(){
      while(queue.length){
        const group=queue.shift();
        let prior;
        for(const [id,spec] of group){
          if(prior&&!cache.has(spec.url))await wait(spec.delay*1000);
          const row=cache.get(spec.url)||(prior?.http===429?{result:'Rate limited'}:await run(id,spec));
          results[id]=row;cache.set(spec.url,row);prior=row;show('Checking');
        }
      }
    }
    await Promise.all(Array.from({length:5},worker));
    const reply=await fetch('/record',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(results)});
    show(reply.ok?'Complete':'Could not save receipts');
  };
  show('Ready');
});
