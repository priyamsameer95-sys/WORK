// Display the latest recorded evidence only. Opening this panel does not probe a provider.
function decisionStrip(row,provider,access,format,doi){
  const unknown='Unverified · check publisher';
  const available=value=>value&&!/^(unknown|unverified|unspecified|not listed|check access|provider unspecified)$/i.test(value)?String(value):'';
  const dates=[row.obs_start,row.obs_end].filter(Boolean);
  const period=dates.length===2?dates.join(' → '):dates.length?(row.obs_start?'From ':'Until ')+dates[0]:'';
  const license=available(row.spdx);
  const tier=tierName(row.verification_tier);
  const provenance=row.decision?.provenance||{};
  const recordedDOI=[row.identifier,row.code].find(value=>/^10\.\d{4,9}\/\S+$/.test(value));
  const role=({publisher:'Primary publisher',copy:'Authorized mirror',mirror:'Mirror',original:'Primary publisher'})[row.sourceRole]||sourceRoleLabel(row.sourceRole);
  const fields=[
    ['Publisher · '+tier,available(provider)],['Observation dates',period],['License · SPDX',license],
    ['Access',authName(row.auth_type)||available(access)],['Health · last check',healthName(row.health_status)]
  ];
  const trail=[['Source',role],['Geographic unit',row.geographic_unit||provenance.geographic_unit],['Format',row.format||provenance.format||format],['DOI',row.doi||provenance.doi||doi||recordedDOI]];
  const known=trail.filter(([,v])=>available(v)).map(([k,v])=>k+' · '+v);
  const missing=trail.filter(([,v])=>!available(v)).map(([k])=>k);
  return '<dl class="ciDecision">'+fields.map(([label,value])=>'<div><dt>'+esc(label)+'</dt><dd dir="auto" title="'+
    esc(value||unknown)+'">'+esc(value||unknown)+'</dd></div>').join('')+'</dl>'+
    '<div class="ciTrail">'+known.map(esc).join(' &nbsp; / &nbsp; ')+
    (missing.length?'<span>'+esc(missing.join(', '))+' · '+unknown+'</span>':'')+'</div>';
}
function copyRecordMCP(kind,id){
  const button=flowNode('button','','Copy MCP call');
  const text=JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'get_record_details',arguments:{kind,id}}});
  button.type='button';
  button.dataset.ciAction='copy_mcp_call';
  button.setAttribute('aria-live','polite');
  const manual=flowNode('textarea','ciManual');
  manual.readOnly=true;
  manual.value=text;
  manual.setAttribute('aria-label','MCP call to copy');
  let timer;
  button.onclick=async()=>{
    clearTimeout(timer);
    try{
      await navigator.clipboard.writeText(text);
      manual.remove();
      button.textContent='Copied MCP call';
    }catch{
      button.after(manual);
      manual.focus();manual.select();
      button.textContent='Select and copy';
    }
    timer=setTimeout(()=>button.textContent='Copy MCP call',2200);
  };
  return button;
}

// Reuse the matching search evidence or the already loaded details. Direct
// visits and literal searches must work without an extra catalog request.
function flowDecision({model,r,record},primaryURL){
  const row=model.evidence, dataset=model.type==='d';
  const source=catalogSource(row.source_url)||catalogSource(record.source);
  const provider=row.originalPublisher||record.primary.find(x=>x.label==='Provider')?.value||model.by;
  const format=record.primary.find(x=>x.label==='Format')?.value;
  const license=record.extra.find(x=>x.label==='License')?.value;
  const access=row.accessNote||(model.access==='Keyless index'?'The index is public. Check file access separately.':
    model.access==='Check access'?'Check access with the provider.':model.access);
  const reuse=row.reuseNote||(license&&!/^(other|license not specified)$/i.test(license)?
    'Reported license · '+license:'Check reuse terms at the source.');
  const notes=[['Access',access],['Coverage',row.coverageNote||'Observation period unconfirmed.'],['Reuse',reuse]];
  const panel=flowNode('section','flDecision',decisionStrip({...r,...row},provider,model.access,format,r.doi)+
    '<details><summary>Access, coverage &amp; reuse</summary><dl>'+
    notes.filter(([,value])=>value).map(([key,value])=>'<dt>'+key+'</dt><dd dir="auto">'+esc(value)+'</dd>').join('')+
    '</dl></details>');
  const links=flowNode('div','flFoot');
  if(source&&source!==primaryURL){
    const label=catalogSource(row.actionUrl)===source&&row.actionLabel||'Open source';
    links.innerHTML='<a href="'+esc(source)+'" data-ci-action="open_original_source" target="_blank" rel="noopener noreferrer">'+esc(label)+resultIcon('link')+'</a>';
  }
  if(record.citation)specimenCitation(links,record.citation);
  links.insertAdjacentHTML('beforeend','<button type="button" data-home-panel="report" aria-haspopup="dialog">Report a broken link</button>');
  panel.querySelector('details').before(links);
  const kind=dataset?'dataset':'api';
  function recordLinks(id){
    if(!/^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,199}$/.test(id))return;
    const mcp=copyRecordMCP(kind,id);
    const original=links.querySelector('a');
    if(original)original.after(mcp);else links.prepend(mcp);
    links.insertAdjacentHTML('beforeend','<a href="/directory/guides#build='+kind+':'+id+'">Compare</a>'+
      '<a href="/record/'+kind+'/'+id+'">Full record</a>');
  }
  if(cardLive&&!(dataset?hiddenData:hiddenAPIs).has(model.index)){
    if(!dataset||row.id)recordLinks(row.id||model.id);
    else if(r.key&&r.code&&globalThis.crypto?.subtle){
      // Same stable ID as discovery_datasets._record for an unindexed deep link.
      const key=new TextEncoder().encode(r.key+'\0'+r.code);
      crypto.subtle.digest('SHA-256',key).then(hash=>{
        recordLinks(Array.from(new Uint8Array(hash,0,12),n=>n.toString(16).padStart(2,'0')).join(''));
      }).catch(()=>{}); // Source and citation still work without optional links.
    }
  }
  return panel;
}
