// Render one card with one tab stop. The action and title have the same destination.
const resultMarks = {
  link: '<path d="M9 15l6-6M11 7l2-2a4.25 4.25 0 0 1 6 6l-2 2M13 17l-2 2a4.25 4.25 0 0 1-6-6l2-2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  dataset: '<ellipse cx="12" cy="5.5" rx="8" ry="3.2"/><path d="M4 5.5v13a8 3.2 0 0 0 16 0v-13M4 12a8 3.2 0 0 0 16 0"/>',
  agency: '<path d="m2 8 10-5 10 5v1H2ZM5 12v6m4.6-6v6m4.8-6v6m4.6-6v6M2 21h20"/>',
  provider: '<rect x="4" y="3" width="12" height="18" rx="1.5"/><path d="M16 9h4v12H2m6-14h.1m4 0h.1M8 11h.1m3.9 0h.1M8 15h.1m3.9 0h.1M10 21v-3"/>',
  india: '<path fill="#ff902d" d="M1 4.5h22v5H1z"/><path fill="#fff" d="M1 9.5h22v5H1z"/><path fill="#169459" d="M1 14.5h22v5H1z"/><rect x="1" y="4.5" width="22" height="15" rx=".6" stroke="#1d37352b" stroke-width=".8" fill="none"/><circle cx="12" cy="12" r="1.94" stroke="#253E94" stroke-width=".8" fill="none"/><path stroke="#253E94" stroke-width=".52" d="M12 10v4m-2-2h4m-.6-1.4-2.8 2.8m2.8 0-2.8-2.8"/>',
  unlocked: '<rect x="4" y="10.5" width="16" height="11" rx="2.5"/><path d="M8 10V7a4.5 4.5 0 0 1 8.9-1M12 15v2"/>',
  key: '<path d="M9.5 13.5a6 6 0 1 1 4 3.9L11 20v1H3v-4l6-6"/><circle cx="16.5" cy="7.5" r="1"/>',
  data: '<path d="M9 3H8c-2 0-2.5 1.5-2.5 3.5v2c0 2.5-1 3.5-3.5 3.5 2.5 0 3.5 1 3.5 3.5v2C5.5 19.5 6 21 8 21h1M15 3h1c2 0 2.5 1.5 2.5 3.5v2c0 2.5 1 3.5 3.5 3.5-2.5 0-3.5 1-3.5 3.5v2c0 2-.5 3.5-2.5 3.5h-1"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.5"/>'
};
const resultIcon = k => '<svg class="rc-icon rc-'+k+'" viewBox="0 0 24 24" aria-hidden="true">'+resultMarks[k]+'</svg>';
const topicKeys = Object.keys(cardIndex.topics);
const datasetSkin = atob(cardIndex.datasetCodes);
const topicName = key => cardIndex.topics[key]?.[0] || 'Data catalogs';
const safeScene = (key,v) => topicKeys.includes(key) && Number.isInteger(v) && v>0 && v<5 ? key+'-'+v : 'data-1';
const recordName = (row) => cardIndex.api[row[0]]?.[2] || row[1];
const regionCodes = {
  Australia:'AU',France:'FR','United Kingdom':'GB',Spain:'ES',Italy:'IT',Belgium:'BE',
  Portugal:'PT',Switzerland:'CH',Sweden:'SE','United States':'US',Germany:'DE',Poland:'PL',
  Europe:'',EU:'EU',Ukraine:'UA',Denmark:'DK',Netherlands:'NL',Austria:'AT',Finland:'FI',Norway:'NO',
  Greece:'GR',Hungary:'HU',Luxembourg:'LU',Croatia:'HR',Latvia:'LV',Ireland:'IE',Lithuania:'LT',
  Serbia:'RS',Bulgaria:'BG',Estonia:'EE',Slovenia:'SI',Romania:'RO',Türkiye:'TR',Iceland:'IS',
  Slovakia:'SK',Czechia:'CZ',Cyprus:'CY',India:'IN',Malta:'MT',Georgia:'GE',Russia:'RU',
  Liechtenstein:'LI',Monaco:'MC',Montenegro:'ME',Albania:'AL',Kosovo:'XK',Andorra:'AD',Kazakhstan:'KZ',
  Moldova:'MD','North Macedonia':'MK',Azerbaijan:'AZ',Armenia:'AM','Vatican City':'VA',Belarus:'BY','Bosnia and Herzegovina':'BA'
};
function placeIcon(place){
  const key=place.split(' – ')[0], iso=regionCodes[key];
  if(key==='India')return resultIcon('india');
  if(typeof iso!=='string'||!iso)return resultIcon('globe');
  return '<span class="rc-flag" aria-hidden="true">'+String.fromCodePoint(...[...iso].map(c=>127397+c.charCodeAt(0)))+'</span>';
}
function modelForApi(row, index, available){
  const id=row[0];
  const [topic,variant,title,by,region,summary,access,info,icon,permitted]=Array.isArray(cardIndex.api[id]) ? cardIndex.api[id] :
    ['data',1,row[1]||'API reference',row[2]||'Provider unspecified',row[3],row[6],'Check access','Reference','provider',0];
  const live=!!available && !!permitted;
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
  return {id,index,type:'d',topic,variant,title:r.service,by:agency,region:r.area,icon:'dataset',
    summary:(r.key.startsWith('sat-') && r.data)||details.join(' · ')||r.route_role||'Dataset reference',access:cardIndex.datasetAccess[r.access]||'Check access',
    info:descriptors[r.route_role]||(r.key.startsWith('sat-')?r.route_role:'Dataset'),live:false};
}
function cardMarkup(m,link=''){
  const {id,index,type,topic,variant,title,by,region,summary,access,info,icon,live}=m;
  const asset=safeScene(topic,variant);
  const actionText=type==='d'?'View dataset':live?'Try API':'View details';
  const anchor=link?'a':'button', ref='hit-'+type+index;
  const attrs=link?'href="'+esc(link)+'"':'type="button" data-act="open:'+type+':'+index+'"';
  const label=topicName(topic);
  const line=['<span class="rc-publisher" title="'+esc(by)+'">'+resultIcon(icon)+'<span>'+esc(by)+'</span></span>',
    region?'<span class="rc-region">'+placeIcon(region)+esc(region)+'</span>':'',
    '<span class="rc-topic">'+esc(label)+'</span>'].filter(Boolean);
  const accessIcon=/^(No API key required|No key, |Keyless index)/i.test(access)?'unlocked':
       /key|oauth|credential/i.test(access)?'key':'info';
  const kindIcon=type==='d'?'dataset':/JSON|XML|^CSV|SDMX|operation|^Request details/.test(info)?'data':
       /link|catalog/.test(info)?'link':'info';
  const titleExtra=id==='water-004'?'<span class="sr"> in India</span>':'';
  const meta='<span>'+resultIcon(accessIcon)+esc(access)+'</span><span>'+resultIcon(kindIcon)+esc(info)+'</span>';
  return '<article class="rc-card rc-'+asset+(live?' rc-playable':'')+'" data-scene="'+asset+'" data-topic="'+esc(topic)+'" data-listing="'+esc(id)+'">'+
    '<div class="rc-copy">'+
      '<div id="'+ref+'-by" class="rc-by">'+line.join('')+'</div>'+
      '<h2 id="'+ref+'-title" title="'+esc(title)+'">'+esc(title)+titleExtra+'</h2>'+
      '<p class="rc-desc" id="'+ref+'-desc">'+esc(summary)+'</p>'+
    '</div>'+
    '<div class="rc-foot"><div class="rc-meta" id="'+ref+'-access">'+meta+'</div>'+
    '<'+anchor+' class="choose rc-next" id="'+ref+'" '+attrs+' aria-labelledby="'+ref+'-cta '+ref+'-title" aria-describedby="'+ref+'-by '+ref+'-desc '+ref+'-access">'+
       '<span id="'+ref+'-cta">'+actionText+'</span>'+resultIcon('arrow')+'</'+anchor+'></div></article>';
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
  const extras=add.filter(i=>!(flags&1)||cardIndex.api[head[i][0]][6]==='No API key required');
  return Uint32Array.from(new Set([...ids,...extras]));
}
