// The primary link covers the row. A secondary action can copy a public GET preset.
const resultMarks = {
  link: '<path d="M9 15l6-6M11 7l2-2a4.25 4.25 0 0 1 6 6l-2 2M13 17l-2 2a4.25 4.25 0 0 1-6-6l2-2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  dataset: '<ellipse cx="12" cy="5.5" rx="8" ry="3.2"/><path d="M4 5.5v13a8 3.2 0 0 0 16 0v-13M4 12a8 3.2 0 0 0 16 0"/>',
  agency: '<path d="m2 8 10-5 10 5v1H2ZM5 12v6m4.6-6v6m4.8-6v6m4.6-6v6M2 21h20"/>',
  provider: '<rect x="4" y="3" width="12" height="18" rx="1.5"/><path d="M16 9h4v12H2m6-14h.1m4 0h.1M8 11h.1m3.9 0h.1M8 15h.1m3.9 0h.1M10 21v-3"/>',
  unlocked: '<rect x="4" y="10.5" width="16" height="11" rx="2.5"/><path d="M8 10V7a4.5 4.5 0 0 1 8.9-1M12 15v2"/>',
  key: '<path d="M9.5 13.5a6 6 0 1 1 4 3.9L11 20v1H3v-4l6-6"/><circle cx="16.5" cy="7.5" r="1"/>',
  data: '<path d="M9 3H8c-2 0-2.5 1.5-2.5 3.5v2c0 2.5-1 3.5-3.5 3.5 2.5 0 3.5 1 3.5 3.5v2C5.5 19.5 6 21 8 21h1M15 3h1c2 0 2.5 1.5 2.5 3.5v2c0 2.5 1 3.5 3.5 3.5-2.5 0-3.5 1-3.5 3.5v2c0 2-.5 3.5-2.5 3.5h-1"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.5"/>'
};
const resultIcon = k => '<svg class="rc-icon rc-'+k+'" viewBox="0 0 24 24" aria-hidden="true">'+resultMarks[k]+'</svg>';
const topicKeys = Object.keys(cardIndex.topics);
let datasetSkin = atob(cardIndex.datasetCodes);
const topicName = key => cardIndex.topics[key]?.[0] || 'Data catalogs';
// Treat publisher-declared formats separately from the catalog delivery route.
// Keep the selector usable even when a source invents a free-form file label.
function reportedFormats(raw){
  const known={
    wms:'WMS',wfs:'WFS','ogc:wms':'WMS','ogc:wfs':'WFS','ogc:wcs':'WCS',wcs:'WCS',
    'www:link-1.0-http--link':'Link','web page':'Web page','arcgis geoservices rest api':'ArcGIS REST',
    'tsfile':'TSFile', 'agent-traces':'Agent traces',document:'Document',gml:'GML',gpkg:'GeoPackage',
    'delimited text':'Delimited text',tar:'TAR',gtfs:'GTFS',
    csv:'CSV',tsv:'TSV',json:'JSON',jsonl:'JSONL',ndjson:'JSONL',geojson:'GeoJSON',
    xml:'XML',xls:'XLS',xlsx:'XLSX',pdf:'PDF',zip:'ZIP',txt:'Text',text:'Text',html:'HTML',
    parquet:'Parquet','optimized-parquet':'Parquet','vnd.apache.parquet':'Parquet',
    arrow:'Arrow',shp:'Shapefile','esri shapefile':'Shapefile','esri shapefile (shp)':'Shapefile',
    'mapinfo tab':'MapInfo TAB',kml:'KML',kmz:'KMZ',rdf:'RDF','rdf+xml':'RDF',
    'ld+json':'JSON-LD',imagefolder:'Image folder',audiofolder:'Audio folder',webdataset:'WebDataset'
  };
  const names=[];
  for(const token of (raw||'').split(/[,;]/)){
    const key=token.trim().toLowerCase().replace(/^(application|text)\//,'');
    if(!key || /^(inconnu|unknown|null|none|n\/a)$/.test(key))continue;
    const label=Object.hasOwn(known,key)?known[key]:'Other format';
    if(!names.includes(label))names.push(label);
  }
  return names;
}
const safeScene = (key,v) => topicKeys.includes(key) && Number.isInteger(v) && v>0 && v<5 ? key+'-'+v : 'data-1';
const recordName = (row) => cardIndex.api[row[0]]?.[2] || row[1];
// A credential label describes access only. It never establishes live availability.
function accessSignal(label){
  if(/^(No API key required|Open access)$/i.test(label))return 'get';
  if(/^(Free API key|API key required|API key for records|Registration required|Account required|OAuth required|Shared key|Keyless index|No key, header required)$/i.test(label))return 'patch';
  return '';
}
function methodSignal(method){
  return ({GET:'get',POST:'post',PUT:'patch',PATCH:'patch',DELETE:'del'})[String(method).toUpperCase()]||'';
}
function modelForApi(row, index, available){
  const id=row[0];
  const [topic,variant,title,by,region,summary,access,info,icon,permitted]=Array.isArray(cardIndex.api[id]) ? cardIndex.api[id] :
    ['data',1,row[1]||'API reference',row[2]||'Provider unspecified',row[3],row[6],'Check access','Reference','provider',0];
  const live=!!available && (!!permitted || (typeof testerGaps!=='undefined'&&testerGaps[id]==='post'));
  return {id,index,type:'s',topic,variant,title,by,region,summary,access,info,icon,live};
}
function modelForDataset(r,index){
  const id=r.key+':'+r.code;
  const code=datasetSkin.charCodeAt(index);
  const topic=Number.isFinite(code)?(topicKeys[code>>2]||'data'):'data';
  const variant=(code&3)+1;
  const descriptors={'Dataflow metadata':'Series metadata','WMS image template':'Map layer','No usable bounds':'Map reference',
    'Latest-period data template':'Data template','Keyed records template':'Record template','Data sample template':'Sample template',
    'Indicator metadata':'Indicator metadata','MCP endpoint':'MCP endpoint'};
  const agency=r.publisher||r.originName;
  const details=[agency!==r.originName?r.originName:'',r.asof&&r.asof!=='0'?'Catalog date '+r.asof:''].filter(Boolean);
  const title=(typeof datasetTitle==='function'&&datasetTitle(r))||r.service;
  const summary=typeof datasetDescription==='function'&&datasetDescription(r);
  if(r.extension){
    const formats=reportedFormats(r.format);
    const info=formats.length?formats.join(' · '):r.route_role;
    return {id,index,type:'d',topic,variant,title,rawTitle:r.service,by:agency,region:r.area,icon:'dataset',
      summary:(r.key==='public'&&r.raw[7])||summary||[r.originName,r.key==='hub'?r.raw[7]?.replaceAll('_',' '):'',r.asof?'Updated '+r.asof:''].filter(Boolean).join(' · '),
      access:r.key==='public'?r.access:'Check access',info,live:false};
  }
  return {id,index,type:'d',topic,variant,title,rawTitle:r.service,by:agency,region:r.area,icon:'dataset',
    summary:summary||(r.key.startsWith('sat-') && r.data)||details.join(' · ')||r.route_role||'Dataset reference',access:cardIndex.datasetAccess[r.access]||'Check access',
    info:descriptors[r.route_role]||(r.key.startsWith('sat-')?r.route_role:'Dataset'),live:false};
}
// Only use public GET presets from the tester. Neither a docs URL nor a
// catalog's "no key" label is sufficient to construct a working command.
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
  return endpoint;
}
function ledgerAccess(access){
  return ({
    'No API key required':'Key: none','API key required':'Key: required','Free API key':'Key: free',
    'Check access':'Auth: unconfirmed','OAuth required':'Auth: OAuth',
    'No key, header required':'Key: none · Header required','Account required':'Auth: account'
  })[access]||access;
}
function ledgerMeta(m,copy){
  const signal=accessSignal(m.access);
  const failure=/^(?:Last check failed|HTTP [45]\d\d)\b/.test(m.info);
  const format=/^(?:CSV|JSON|XML|TEXT|SVG|GeoJSON)$/i.test(m.info)?m.info.toUpperCase():m.info;
  const dev=copy?'GET':'ID '+m.id;
  const notice=m.notice?'<span data-signal="'+(m.notice==='Unmaintained'?'del':'patch')+'">'+esc(m.notice)+'</span>':'';
  return notice+'<span class="rc-human" data-signal="'+signal+'">'+esc(m.access)+'</span>'+
    '<span class="rc-dev" data-signal="'+signal+'">'+esc(ledgerAccess(m.access))+'</span>'+
    '<span class="rc-format"'+(failure?' data-signal="del"':'')+'>'+esc(format)+'</span>'+
    (m.type==='d'?'':'<span class="rc-dev rc-machine">'+esc(dev)+'</span>');
}
function cardMarkup(m,link='',ledger=false){
  const {id,index,type,topic,variant,title,by,region,summary,access,info,icon,live}=m;
  const asset=safeScene(topic,variant);
  const actionText=type==='d'?'View dataset':live?'Try API':'View details';
  const anchor=link?'a':'button', ref='hit-'+type+index;
  const attrs=link?'href="'+esc(link)+'"'+(link.startsWith('#')?' data-act="open:'+type+':'+index+'"':''):'type="button" data-act="open:'+type+':'+index+'"';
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
  const source=provider||(host?'Source · '+by:by)||'Source unspecified';
  const line=['<span class="rc-publisher" title="'+esc(by)+'">'+resultIcon(icon)+'<span>'+esc(source)+'</span></span>',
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
  return '<article class="rc-card rc-'+asset+(live?' rc-playable':'')+'" data-scene="'+asset+'" data-topic="'+esc(topic)+'" data-listing="'+esc(id)+'">'+
    '<div class="rc-copy">'+
      '<div class="rc-type">'+kind+'</div>'+
      '<h2 id="'+ref+'-title" title="'+esc(title)+'">'+esc(title)+titleExtra+'</h2>'+
      '<p class="rc-desc" id="'+ref+'-desc">'+esc(summary)+'</p>'+
      (why?'<span id="'+ref+'-why" class="whyHit">'+esc(why)+'</span>':'')+
      '<div class="rc-attributes">'+(ledger?meta:'')+'<div id="'+ref+'-by" class="rc-by">'+line.join('')+'</div></div>'+
    '</div>'+
    '<div class="rc-foot">'+(ledger?'':meta)+
    '<'+anchor+' class="choose rc-next" id="'+ref+'" '+attrs+' aria-labelledby="'+ref+'-cta '+ref+'-title" aria-describedby="'+ref+'-by '+ref+'-desc '+(why?ref+'-why ':'')+ref+'-access">'+
       '<span id="'+ref+'-cta">'+actionText+'</span>'+resultIcon('arrow')+'</'+anchor+'>'+transfer+'</div></article>';
}
function resultCard(row,index,live,link=''){return cardMarkup(modelForApi(row,index,live),link)}
// An exact subject search can add catalog matches after the Rust-ranked results.
// Preserve literal terms, key restrictions and every existing result position.
let topicBuckets;
function withTopicMatches(ids,term,flags){
  if(!term || (flags&4))return ids;
  if(!topicBuckets){
    topicBuckets=new Map();
    for(const [key,[label]] of Object.entries(cardIndex.topics)){
      const group=[];
      for(const value of [label,key,...({'water':['पानी','जल'],'weather':['मौसम'],'farming':['कृषि'],'commerce':['shopping'],'transport':['transportation'],'code':['developer tools'],'games':['gaming'],'geography':['maps'],'data':['data catalogs'],'communications':['communications'],'ai':['machine learning','artificial intelligence'],'crypto':['cryptocurrency'],'animals':['pets'],'books':['books'],'economy':['economics']}[key]||[])]){
        const word=normalize(value);
        if(word && word!=='data')topicBuckets.set(word,group);
      }
      head.forEach(([id],i)=>{if(cardIndex.api[id]?.[0]===key)group.push(i)});
    }
  }
  const add=topicBuckets.get(term);
  if(!add)return ids;
  const extras=add.filter(i=>(typeof hiddenAPIs==='undefined'||!hiddenAPIs.has(i))&&(!(flags&1)||cardIndex.api[head[i][0]][6]==='No API key required'));
  return Uint32Array.from(new Set([...ids,...extras]));
}
