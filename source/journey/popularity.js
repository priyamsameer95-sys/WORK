// Repository, package and portal counts are supporting evidence on a detail
// page. Explore and search never consult them or require coverage.
const measureNames={
  stars:'GitHub stars', sdk:'npm downloads in 7 days', downloads:'dataset downloads',
  reuses:'declared reuses', views:'catalog views'
};
function shortDay(iso) {
  return new Date(iso+'T00:00Z').toLocaleDateString('en-GB',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
}
function signalLabel(metric,n) {
  const name=measureNames[metric];
  return count(n)+' '+(n===1?name.replace(/s(?= in 7 days|$)/,''):name);
}
function signalLink(m,evidence) {
  const source=esc(evidence.source);
  const date=m==='sdk'?shortDay(evidence.start)+' – '+shortDay(evidence.end):shortDay(evidence.day);
  return `<a class="metric-value" href="${esc(evidence.url)}" target="_blank" rel="noopener noreferrer"
    title="${source} · ${date}"><strong>${signalLabel(m,evidence.n)}</strong>${svg('external')}</a>`;
}
function signalDetails(key) {
  const row=cardIndex.popularity[key];
  if(!row) return '';
  const lines=Object.entries(row).map(([m,data])=>{
    const source=m==='sdk'?`<a href="${esc(data.project)}" target="_blank" rel="noopener noreferrer">${esc(data.source)}</a>`:esc(data.source);
    const when=m==='sdk'?shortDay(data.start)+' – '+shortDay(data.end):'Checked '+shortDay(data.day);
    return `<li>${signalLink(m,data)}<span>${source} · ${when}</span></li>`;
  });
  return `<details class="proof"><summary>Public popularity signals${svg('down')}</summary>
    <ul>${lines.join('')}</ul><p>These figures measure interest in the project or catalog entry. API request volume and unique users are unknown.</p></details>`;
}
// A weekly editorial order, deterministic across visitors. Unmaintained
// projects remain discoverable by name and in the complete guide collection.
function guideSelection(metric,now=Date.now()) {
  const week=Math.floor((now+3*86400000)/604800000);
  const items=Object.entries(pilotGuides).map(([key,g])=>({
    key,id:g.position,kind:key.startsWith('d:')?'d':'s',provider:g.provider,
    local:!key.startsWith('d:') && facets.values.country[facets.s.country[g.position]]==='India'
  }));
  const archived=t=>pilotGuides[t.key].maintenance==='unmaintained';
  const approved=items.filter(t=>!archived(t));
  if(metric==='guides')return [...approved,...items.filter(archived)];
  function rotate(rows){
    if(!rows.length)return rows;
    const offset=week%rows.length;
    return rows.slice(offset).concat(rows.slice(0,offset));
  }
  const local=rotate(approved.filter(t=>t.local)),others=rotate(approved.filter(t=>!t.local));
  const output=[],seen=new Set();
  while(local.length||others.length) {
    const pool=local.length && (!others.length||output.length%2===0)?local:others;
    const fresh=pool.findIndex(t=>!seen.has(t.provider));
    const [item]=pool.splice(fresh<0?0:fresh,1);
    output.push(item);seen.add(item.provider);
  }
  return output;
}
