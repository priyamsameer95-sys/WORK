function ledgerEndpoint(id){
  const listing=cardIndex.api[id];
  if(!listing?.[9] || listing[6]!=='No API key required')return '';
  const plan=plans[id]?.[0];
  if(!plan?.url || (plan.method||'GET')!=='GET' || plan.headers || plan.body || !plan.evidence)return '';
  if(/[\s'\\{}]|%7[bd]/i.test(plan.url))return '';
  const endpoint=href(plan.url);
  if(!endpoint)return '';
  const url=new URL(endpoint);
  if(url.hash || [...url.searchParams.keys()].some(k=>/key|token|auth|secret|signature|password|credential/i.test(k)))return '';
  if(id==='water-001'&&plans[id]?.[1]?.url&&plans[id][1].evidence){
    const chosen=new URL(plans[id][1].url);
    if(chosen.origin===url.origin&&chosen.pathname===url.pathname&&
       chosen.searchParams.get('resource_id')===url.searchParams.get('resource_id')){
      url.searchParams.set('limit','1');
      url.searchParams.set('q','Rajasthan');
      return url.href;
    }
  }
  return endpoint;
}
