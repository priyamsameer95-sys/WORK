// This runs before the blocking stylesheet. For a clean homepage we make no
// catalog requests. A deep link overlaps data and script downloads with CSS.
const firstLoad = (() => {
  const assets = __START_FILES__;
  const pending = new Map();
  async function read(hash,format='json') {
    if (!/^[a-f0-9]{32}$/.test(hash)) throw Error('Invalid catalog file');
    if (pending.has(hash)) return pending.get(hash);
    if (pending.size>=32) pending.delete(pending.keys().next().value);
    const work = (async()=>{
      const response=await fetch('/records/start/'+hash+'.bin',{signal:AbortSignal.timeout(15000)});
      if (!response.ok) throw Error('Catalog file unavailable');
      const bytes=await response.arrayBuffer();
      if (globalThis.crypto?.subtle) {
        const digest=await crypto.subtle.digest('SHA-256',bytes);
        const actual=Array.from(new Uint8Array(digest,0,16),b=>b.toString(16).padStart(2,'0')).join('');
        if (hash!==actual) throw Error('Catalog version mismatch');
      }
      const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
      const decoded=new Response(stream);
      return format==='bytes' ? decoded.arrayBuffer() : decoded.json();
    })();
    pending.set(hash,work);
    work.catch(()=>{ if (pending.get(hash)===work) pending.delete(hash); });
    return work;
  }
  let started=false,early;
  function snapshot(raw) {
    if(!raw || !assets.manifest)return;
    const term=raw.trim().toLowerCase().replace(/\s+/g,' ');
    return Object.hasOwn(assets.manifest,term) ? assets.manifest[term] : undefined;
  }
  function start(input) {
    if (started) return;
    started=true;
    for (const url of assets.scripts) {
      const link=document.createElement('link');
      link.rel='preload';
      link.as='script';
      link.href=url;
      document.head.append(link);
    }
    read(assets.metadata).catch(()=>{});
    const selected=!route.has('view') && !route.has('literal') && !library && snapshot(route.get('q')||input);
    if(selected){
      early=Promise.all([read(selected,'bytes'),read(assets.outline)]);
      early.catch(()=>{});
    }else{
      for (const hash of assets.rows) read(hash).catch(()=>{});
      read(assets.labels,'bytes').catch(()=>{});
    }
  }
  const route=new URLSearchParams(location.hash.slice(1));
  const library=new URLSearchParams(location.search).has('library');
  if (route.get('q') || route.has('view') || route.has('tab') || library) {
    start();
    if (!early && !route.has('view') && !route.has('try') && route.get('tab')!=='apis' && !route.has('literal')) {
      hostedDatasets.warm(route.get('q'));
    }
  }
  return {start,read,snapshot,get early(){return early;}};
})();
