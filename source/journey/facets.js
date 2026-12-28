// Independent of the Rust relevance cache. Positions refer to one frozen snapshot.
const modes = {all:'All', apis:'APIs', datasets:'Datasets', countries:'Countries', explore:'Explore'};
const facetLabels = {country:'Country', topic:'Topic', type:'Format', access:'Access'};
const facetKeys = Object.keys(facetLabels);
const freshScope = () => ({tab:'all',guides:false,country:'',topic:'',type:'',access:'',try:false,literal:false});
let scope = freshScope(), facets;

function accessGroup(label) {
  switch (label) {
    case 'No API key required': case 'No key, header required': return 'No API key';
    case 'API key for records': case 'API key required': case 'Free API key': case 'Shared key': return 'API key';
    case 'Keyless index': return 'Keyless index only';
    case 'Open access': return label;
    case 'Provider account required': case 'Provider token required': case 'OAuth 2.0 client credentials required':
    case 'Account required': case 'Registration required': case 'OAuth required': return 'Account or OAuth';
    default: return 'Other or unconfirmed';
  }
}
function listingType(info) {
  if (info==='SVG') return info;
  if (/JSON/.test(info)) return 'JSON';
  if (/XML/.test(info)) return 'XML';
  if (/CSV/.test(info)) return 'CSV';
  if (info==='TEXT') return 'Text';
  if (/metadata/i.test(info)) return 'Metadata';
  if (/catalog/i.test(info)) return 'Catalog';
  if (/link|Reference/.test(info)) return 'Link or reference';
  if (/operations?|Request details/.test(info)) return 'API specification';
  if (/WMS|No usable bounds|Waterbody features/.test(info)) return 'Map layer';
  if (/template/i.test(info)) return 'Data template';
  if (info==='MCP endpoint'||info==='Download page'||info==='Point measurements') return info;
  return 'Other';
}
function makeFacets() {
  const geo=cardIndex.geo;
  const values={country:geo.names, topic:topicKeys.map(topicName), type:[],access:[]};
  function code(key,label) {
    const n=values[key].indexOf(label);
    return n>=0?n:values[key].push(label)-1;
  }
  function columns(n,country,extra) {
    return {country,extra:new Map(Object.entries(extra).map(([id,ids])=>[+id,ids])),
      topic:new Uint8Array(n),type:new Uint8Array(n),access:new Uint8Array(n),
      ids:Uint32Array.from({length:n},(_,i)=>i)};
  }
  const s=columns(head.length,bytes(geo.api),geo.secondary.api);
  const d=columns(stats.datasets,new Uint8Array(stats.datasets),geo.secondary.datasets);
  s.otherFormats=new Map();
  s.live=new Uint8Array(head.length);
  head.forEach(([id],i)=>{
    const row=cardIndex.api[id];
    s.topic[i]=topicKeys.indexOf(row[0]);
    s.access[i]=code('access',accessGroup(row[6]));
    s.type[i]=code('type',listingType(row[7]));
    if(typeof extension!=='undefined'&&extension.publicItems?.[id]&&row[7].includes(',')){
      const more=row[7].split(',').map(v=>listingType(v.trim())).filter(v=>['JSON','CSV','XML'].includes(v));
      s.otherFormats.set(i,[...new Set([s.type[i],...more.map(v=>code('type',v))])]);
    }
    s.live[i]=Number(cardLive && ((!!row[9] && !!plans[id]?.length)||(typeof testerGaps!=='undefined'&&testerGaps[id]==='post')));
  });
  for(let i=0;i<d.ids.length;i++) d.topic[i]=datasetSkin.charCodeAt(i)>>2;
  let start=0;
  for(const [end,country] of geo.datasets) { d.country.fill(country,start,end); start=end; }
  start=0;
  for(const [end,access,role] of cardIndex.delivery) {
    d.access.fill(code('access',accessGroup(access)),start,end);
    d.type.fill(code('type',listingType(role)),start,end);
    start=end;
  }
  // Store only the extra choices for multi-format records. One result still
  // occupies a single position, including when a format is listed twice.
  const formatTable=cardIndex.fileFormats;
  if(formatTable){
    const {offset,codes,labels}=formatTable;
    const groups=labels.map(value=>reportedFormats(value).map(name=>code('type',name)));
    d.formats={offset,codes,groups};
    for(let i=0;i<codes.length;i++){
      const formats=groups[codes[i]];
      if(formats.length)d.type[offset+i]=formats[0];
    }
  }
  for(const label of Object.values(typedFormats))code('type',label);
  return {values,s,d};
}

// Ignore a filter in its own column so every other available choice stays reachable.
// Secondary regions affect only the country counts, never duplicate a result.
function narrow(kind, ids, state) {
  const table=facets[kind], values=facets.values;
  const totals=Object.fromEntries(facetKeys.map(k=>[k,new Uint32Array(values[k].length)]));
  const [country,topic,type,access]=facetKeys.map(k=>values[k].indexOf(state[k]));
  const matches=new Uint32Array(ids.length);
  let n=0,live=0;
  for (let i=0;i<ids.length;i++) {
    const id=ids[i], region=table.country[id], extra=table.extra.get(id);
    const formats=table.formats;
    const types=formats&&id>=formats.offset?formats.groups[formats.codes[id-formats.offset]]:table.otherFormats?.get(id);
    let miss=0;
    if(country>=0 && country!==region && !extra?.includes(country)) miss|=1;
    if(topic>=0 && topic!==table.topic[id]) miss|=2;
    if(type>=0 && type!==table.type[id] && !types?.includes(type)) miss|=4;
    if(access>=0 && access!==table.access[id]) miss|=8;
    const canRun=kind==='s' && table.live[id];
    if(!miss && canRun) live++;
    if(state.try && !canRun) continue;
    if(!miss) matches[n++]=id;
    if(!(miss & ~1)) {
      totals.country[region]++;
      if(extra) for(const other of extra) totals.country[other]++;
    }
    if(!(miss & ~2)) totals.topic[table.topic[id]]++;
    if(!(miss & ~4)) {
      totals.type[table.type[id]]++;
      if(types)for(let j=1;j<types.length;j++)totals.type[types[j]]++;
    }
    if(!(miss & ~8)) totals.access[table.access[id]]++;
  }
  return {ids:matches.subarray(0,n), totals, live};
}

// An incompatible filter remains visible and removable when switching views.
// A provider may declare more than one file format on one dataset.
function supportsFilters(kind,state){
  if(kind==='d'&&state.try)return false;
  const table=facets[kind];
  for(const key of ['access','type']){
    if(!state[key])continue;
    const code=facets.values[key].indexOf(state[key]);
    if(table[key].includes(code))continue;
    if(key==='type'&&(table.formats?.groups.some(group=>group.includes(code)) ||
      [...(table.otherFormats?.values()||[])].some(group=>group.includes(code))))continue;
    return false;
  }
  return true;
}
