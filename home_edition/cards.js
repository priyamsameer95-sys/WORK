// The same rules apply to source links from the instant index and local records.
function catalogSource(value){
  if(typeof value!=='string'||/[\\\s<>"{}]|%7[bd]/i.test(value))return '';
  // A nested query string can hide credentials even if the outer URL is safe.
  let decoded=value;
  try{
    for(let i=0;i<2&&/%[0-9a-f]{2}/i.test(decoded);i++)decoded=decodeURIComponent(decoded.replace(/%(?![0-9a-f]{2})/gi,'%25'));
  }catch{return ''}
  if(/[\x00-\x1f\x7f<>"\\{}]|:\/\/.*:\/\/|\/(?:token|keys?|secret|session|password)(?:\/|=)/i.test(decoded)||
     /(?:^|[?&#;])(?:[\w.-]*(?:key|token|auth|secret|passw\w*|signature|session|credential|cookie)|sig|redirect|callback|url)=/i.test(decoded))return '';
  const target=href(value);
  if(!target)return '';
  const url=new URL(target);
  if(url.port||!/[.][a-z][a-z0-9-]+$/i.test(url.hostname)||/[.](?:local|localhost|internal|lan|home|onion|invalid|arpa)$/i.test(url.hostname))return '';
  if([...url.searchParams.keys()].some(k=>/key|token|auth|secret|signature|password|credential|session/i.test(k)))return '';
  return target;
}
function tierName(tier){
  return ({spec_backed:'Spec-backed',observed:'Observed',stub:'Unverified'})[tier]||'Unverified';
}
function healthName(status){
  if(!status||/^(unknown|unchecked|not_checked|unverified)$/i.test(status))return '';
  const known={verified:'Checked',stale:'Check expired',unreachable:'Unreachable',temporary_error:'Check failed',failed:'Check failed',restricted:'Restricted'};
  if(Object.hasOwn(known,status))return known[status];
  const label=String(status).replaceAll('_',' ');
  return label[0].toUpperCase()+label.slice(1);
}
function authName(auth){
  if(!auth||/^(unknown|unspecified|unverified)$/i.test(auth))return '';
  return ({none:'Keyless public',metadata_only:'Keyless metadata',bearer:'Bearer token',restricted:'Restricted',account:'Registration',
    keyless:'Keyless public',keyless_public:'Keyless public',free_api_key:'Free API key',api_key:'API key',
    oauth:'OAuth',paid:'Paid',registration:'Registration'})[auth]||String(auth).replaceAll('_',' ');
}
function sourceRoleLabel(role){
  return ({publisher:'Publisher',copy:'Authorized copy',repository:'Repository',listing:'Listing'})[role]||'';
}
// Literal searches and browsing stay local. Use only links already in the
// loaded shard. The directory's URL is separate from the actual record URL.
function localSource(r,guide){
  if(guide?.source)return catalogSource(guide.source);
  if(!r)return '';
  if(r.family==='dataset'&&!r.extension){
    const metadata=['Indicator metadata','Dataflow metadata'].includes(r.route_role)||['euro','gho','sdg'].includes(r.key);
    return catalogSource(metadata?r.url:r.source_url)||catalogSource(r.docs_url);
  }
  return catalogSource(r.docs_url)||catalogSource(r.source_url);
}
function localEvidence(model,guide,listing=model.listing){
  const source=localSource(listing,guide);
  const data=model.type==='d',hub=listing?.key==='hub';
  const result={source_url:source,sourceRole:hub?'repository':'listing'};
  if(model.live){
    result.actionUrl='/#view='+model.type+'&id='+model.index;
    result.actionLabel='Inspect request';
  }else if(source){
    result.actionUrl=source;
    result.actionLabel=hub?'Open on Hugging Face':listing?.key==='archive'?'Open DOI record':
      listing?.key==='ogd'?'Open government listing':data?'Open dataset listing':'Open source';
  }
  if(hub)result.accessNote='Public listing. Check the repository for file access.';
  if(listing?.key==='ogd')result.accessNote='An API key is required for records.';
  return result;
}
function sourceAction(m,row,ref,described){
  const path=typeof row.actionUrl==='string'?row.actionUrl:'';
  const prepared=path.match(/^\/#view=([sd])&id=(0|[1-9]\d*)(&task=[a-zA-Z0-9_-]+|&section=request)?$/);
  const local=prepared&&prepared[1]===m.type&&+prepared[2]===m.index;
  if(local&&row.actionLabel==='View details')return '';
  const reviewed=local||catalogSource(path);
  // A plain tester link opens the editor. The regular title still goes to
  // the overview. A named task can have its own selected view and inputs.
  const target=local?path+(prepared[3]?'':'&section=request'):
    reviewed||(!m.live&&catalogSource(row.source_url));
  if(!target)return '';
  const label=reviewed&&row.actionLabel||'Open source';
  return '<a href="'+esc(target)+'" class="rc-source" id="'+ref+'-action" data-ci-action="'+(local?'open_interactive':'open_original_source')+'" '+
    (local?'':'rel="noopener noreferrer" target="_blank" ')+
    'aria-labelledby="'+ref+'-source '+ref+'-title" aria-describedby="'+described+'"><span id="'+ref+'-source">'+
    esc(label)+'</span>'+resultIcon(local?'arrow':'link')+'</a>';
}
function resultEvidence(row,ref,access){
  const missing=Array.isArray(row.unconfirmed)?row.unconfirmed.filter(k=>typeof k==='string'):[];
  const partial=row.matchStatus==='partial'||missing.length>0;
  const specific=row.coverageNote&&missing.length===1&&/^observation coverage for (?:the )?(?:past|last) (?:5|five) years$/i.test(missing[0]);
  const qualifier=row.scopeNote||(missing.length&&!specific?'Unconfirmed '+missing.join(', ')+'.':'');
  const normalized=value=>String(value||'').replace(/[.]$/,'').trim().toLowerCase();
  const extra=normalized(row.accessNote)===normalized(access)?'':row.accessNote;
  const notes=[...new Set([qualifier,row.coverageNote,extra].filter(Boolean))];
  const caution=partial?'<strong>Possible match</strong> · ':'';
  if(!notes.length&&!partial&&!row.reuseNote)return '';
  return '<div id="'+ref+'-scope" class="rc-evidence'+(partial?' rc-partial':'')+'">'+caution+
    notes.map(esc).join(' ')+(row.reuseNote?' <span>'+esc(row.reuseNote)+'</span>':'')+'</div>';
}
function cardMarkup(m,link='',ledger=false){
  const {id,index,type,topic,variant,title,by,region,summary,access,info,icon,live}=m;
  const asset=safeScene(topic,variant);
  const row=ledger&&m.evidence||{};
  const anchor=link?'a':'button', ref='hit-'+type+index;
  const attrs=link?'href="'+esc(link)+'"'+(link.startsWith('#')?' data-act="open:'+type+':'+index+'"':''):'type="button" data-act="open:'+type+':'+index+'"';
  const evidence=resultEvidence(row,ref,access);
  const described=(evidence?ref+'-scope ':'')+ref+'-by '+ref+'-desc '+ref+'-access';
  const sourceLink=ledger&&m.evidence?sourceAction(m,row,ref,described):'';
  const actionText=sourceLink?'View details':type==='d'?'View dataset':live?(ledger?'Inspect API':'Try API'):'View details';
  const label=topicName(topic);
  // A short explanation is useful only when the matched task isn't obvious from the title.
  const why=/^(Featured guide|Matched task · |Exact dataset ID|Exact API ID)/.test(m.reason||'')?m.reason:'';
  const kind=type==='d'?'Dataset':m.reference?'Access reference':'API';
  const host=ledger && /^(?:[a-z0-9-]+\.)+[a-z]{2,}$/i.test(by);
  const provider=host ? ({
    'data.police.uk':'UK Police','docs.thecatapi.com':'The Cat API','thedogapi.com':'The Dog API',
    'data.gouv.fr':'Open Data France','geo.admin.ch':'Swiss Federal Geoportal',
    'datos.gob.es':'Open Data Spain','dados.gov.pt':'Open Data Portugal'
  })[by.toLowerCase()] : '';
  const source=row.originalPublisher||provider||by||'Source unspecified';
  const publicLink=catalogSource(row.source_url);
  const sourceDomain=row.sourceHost||(publicLink&&new URL(publicLink).hostname);
  const role=sourceRoleLabel(row.sourceRole);
  const attribution=[role,sourceDomain&&sourceDomain.toLowerCase()!==String(source).toLowerCase()?sourceDomain:''].filter(Boolean).join(' · ');
  const verification=ledger&&row.verification_tier?tierName(row.verification_tier):'';
  const health=ledger&&healthName(row.health_status);
  const line=['<span class="rc-publisher" title="'+esc(by)+'">'+resultIcon(icon)+'<span>'+esc(source)+'</span></span>',
    sourceDomain&&attribution?'<span class="rc-region">'+esc(attribution)+'</span>':'',
    verification?'<span class="rc-region">'+esc(verification)+'</span>':'',
    health?'<span class="rc-region">Last check · '+esc(health)+'</span>':'',
    row.edition?'<span class="rc-region">'+esc(row.edition)+'</span>':'',
    region?'<span class="rc-region">'+esc(region)+'</span>':'',
    '<span class="rc-topic">'+esc(label)+'</span>'].filter(Boolean);
  const accessIcon=/^(No API key required|No key, |Keyless index)/i.test(access)?'unlocked':
       /key|oauth|credential/i.test(access)?'key':'info';
  const kindIcon=type==='d'?'dataset':/JSON|XML|^CSV|SDMX|operation|^Request details/.test(info)?'data':
       /link|catalog/.test(info)?'link':'info';
  const titleExtra=id==='water-004'?'<span class="sr"> in India</span>':'';
  const copy=ledger && type==='s' && !!ledgerEndpoint(id);
  const transfer=copy?'<button type="button" class="rc-transfer" aria-describedby="'+ref+'-title">'+
    '<span class="rc-human">Copy endpoint</span><span class="rc-dev">Copy curl</span></button>':'';
  const raw=ledger && type==='d'?'<span class="rc-dev rc-machine">'+esc(m.rawTitle&&m.rawTitle!==title?m.rawTitle+' · '+id:id)+'</span>':'';
  const meta='<div class="rc-meta" id="'+ref+'-access">'+(ledger?ledgerMeta(m,copy)+raw:
    '<span data-signal="'+accessSignal(access)+'">'+resultIcon(accessIcon)+esc(access)+'</span><span>'+resultIcon(kindIcon)+esc(info)+'</span>')+'</div>';
  if(ledger){
    const label=[kind==='Access reference'?kind:'',String(source)===title?region:source,verification].filter(Boolean).join(' · ');
    const editorialTopic=typeof intake!=='undefined'?intake.row(type,index)?.topic:'';
    const terms=[access,m.notice].filter(Boolean).filter((value,index,values)=>values.indexOf(value)===index);
    return '<article class="rc-card edition-result" data-topic="'+esc(topic)+'" data-art-topic="'+esc(editorialTopic||'')+'" data-ci-kind="'+(type==='d'?'dataset':'api')+'" data-listing="'+esc(id)+'">'+
      '<'+anchor+' class="rc-next edition-result-link" id="'+ref+'" '+attrs+' aria-labelledby="'+ref+'-kind '+ref+'-title">'+
      '<div class="rc-copy"><h2 id="'+ref+'-title">'+esc(title)+titleExtra+'</h2>'+
      '<p class="rc-by" id="'+ref+'-by"><span class="ci-result-kind" id="'+ref+'-kind">'+(type==='d'?'Dataset':'API')+'</span>'+(label?' <span>'+esc(label)+'</span>':'')+'</p>'+
      '<p class="rc-desc" id="'+ref+'-desc">'+esc(summary)+'</p>'+
      '<p class="rc-condition" id="'+ref+'-access">'+terms.map(esc).join(' · ')+'</p>'+
      evidence+'</div><svg class="edition-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></'+anchor+'>'+
      '<div class="rc-foot rc-dev">'+sourceLink+transfer+'</div></article>';
  }
  return '<article class="rc-card rc-'+asset+(live?' rc-playable':'')+'" data-scene="'+asset+'" data-topic="'+esc(topic)+'" data-ci-kind="'+(type==='d'?'dataset':'api')+'" data-listing="'+esc(id)+'">'+
    '<div class="rc-copy">'+
      '<div class="rc-type">'+kind+'</div>'+
      '<h2 id="'+ref+'-title" title="'+esc(title)+'">'+esc(title)+titleExtra+'</h2>'+
      '<p class="rc-desc" id="'+ref+'-desc">'+esc(summary)+'</p>'+
      (why?'<span id="'+ref+'-why" class="whyHit">'+esc(why)+'</span>':'')+
      evidence+
      '<div class="rc-attributes">'+(ledger?meta:'')+'<div id="'+ref+'-by" class="rc-by">'+line.join('')+'</div></div>'+
    '</div>'+
    '<div class="rc-foot">'+(ledger?'':meta)+sourceLink+
    '<'+anchor+' class="choose rc-next" id="'+ref+'" '+attrs+' aria-labelledby="'+ref+'-cta '+ref+'-title" aria-describedby="'+(why?ref+'-why ':'')+described+'">'+
       '<span id="'+ref+'-cta">'+actionText+'</span>'+resultIcon('arrow')+'</'+anchor+'>'+transfer+'</div></article>';
}
