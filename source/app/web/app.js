const productTitle = document.title;
const detail = el('detail');
let routeVersion = 0, indexFailed = false;
const count = (n) => Number(n).toLocaleString('en-US'),
  json = (x) => JSON.stringify(x, null, 2);
const text = (x) =>
  x === undefined || x === null
    ? ''
    : typeof x === 'string'
      ? x
      : typeof x === 'object'
        ? json(x)
        : String(x);
const clean = (x) => esc(text(x));
function href(s) {
  try {
    let u = new URL(s);
    if (
      u.protocol === 'https:' &&
      !u.username &&
      !u.password &&
      u.hostname !== 'localhost' &&
      !/^(0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[)/.test(u.hostname)
    )
      return u.href;
  } catch {}
  return '';
}
function out(url, label) {
  let h = href(url);
  return h
    ? '<a class="smallLink" href="' +
        esc(h) +
        '" rel="noreferrer">' +
        esc(label) +
        svg('external') +
        '</a>'
    : '';
}
const action = (cmd, label, cls = 'link') =>
  '<button class="' +
  cls +
  '" type="button" data-act="' +
  esc(cmd) +
  '">' +
  esc(label) +
  '</button>';
const meta = (values) =>
  '<div class="meta">' +
  values
    .filter(Boolean)
    .map((x) => '<span>' + esc(x) + '</span>')
    .join('<i aria-hidden="true">·</i>') +
  '</div>';
const pill = (s) => '<span class="method" data-signal="' + methodSignal(s) + '">' + esc(s) + '</span>';
function reset(focus = false, record = true) {
  cancelTrial();
  clearTimeout(announcer);
  el('announce').textContent = '';
  if (record && (!results.hidden || !detail.hidden)) {
    remember();
    history.pushState({}, '', '#');
  }
  scope = freshScope();
  lookupCache = matches = null;
  active = '';
  routeVersion++;
  closeList();
  document.body.classList.add('start');
  placeholder();
  q.value = '';
  q.setAttribute('aria-describedby','homeIntro');
  clear.hidden = true;
  results.hidden = true;
  detail.hidden = true;
  results.innerHTML = '';
  detail.innerHTML = '';
  document.title = productTitle;
  window.scrollTo(0, 0);
  if (focus) q.focus({preventScroll:true});
}
function selectLink(kind, n, title) {
  return (
    '<h2><button type="button" class="choose" id="hit-' +
    kind +
    n +
    '" data-act="open:' +
    kind +
    ':' +
    n +
    '">' +
    esc(title) +
    '</button></h2>'
  );
}
function noMatches() {
  let message = 'Try the provider’s name, an acronym or fewer words.',
    alt = '';
  if (current.rules.length) {
    message = /\bondc\b/i.test(active)
      ? 'ONDC retail requires network participation. There is no anonymous price feed in this index.'
      : 'I found no results that report keyless access for this query.';
    // The active filter already provides the removal action.
  } else if (/india/i.test(active) && /\b(train|trains|railway|railways)\b/i.test(active)) {
    message =
      'You can also check the Ministry of Railways catalog for older timetables. Check dates and formats before using them.';
    alt = out(
      'https://data.gov.in/catalog/indian-railways-train-time-table',
      'See the timetable catalog',
    );
  } else if (current.tokens.length > 1) {
    const candidates = current.tokens
      .filter((x) => x.length > 2 && !['api', 'for', 'from', 'the', 'data'].includes(x))
      .map((s) => [s, lookup(s).ids.length])
      .filter((x) => x[1] > 0)
      .sort((a, b) => a[1] - b[1]);
    if (candidates.length)
      alt = action('retry:' + candidates[0][0], 'Search “' + candidates[0][0] + '”');
  }
  return (
    '<div class="empty"><h2>No match in this index</h2><p>' +
    message +
    '</p><div class="sub">' +
    action('edit', 'Edit search') +
    alt + out('https://github.com/priyamsameer95-sys/WORK/issues/new?title=Request%20a%20dataset', 'Request a dataset on GitHub') +
    '</div></div>'
  );
}
// Retain a small stack of detached local views for nested navigation. No
// request data is written to the URL, storage or the browser history object.
const parentDetails=new Map();
let detailSerial=0;
function rememberDetail(trigger){
  if(!view || !detail.querySelector('.specSheet') || view.controller)return;
  const key=++detailSerial;
  history.replaceState({...history.state,detailKey:key},'');
  parentDetails.set(key,{path:location.hash,view,currentVariant,trigger,y:scrollY,
    className:detail.className,title:document.title,nodes:Array.from(detail.childNodes),
    operations,opRendered,models,shownOps});
  if(parentDetails.size>5)parentDetails.delete(parentDetails.keys().next().value);
}
function sourcePath(){
  const path=new URLSearchParams(location.hash.slice(1)).get('from')||'';
  const match=/^\/(?:directory\/(?:apis|datasets)|items)\/[a-zA-Z0-9_:-]+$/.exec(path)||
    /^\/record\/(?:api|dataset)\/[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,199}$/.exec(path);
  return match?.[0]===path?path:'';
}
function returnFromDetail(){
  if(history.state?.nested)return history.back();
  const path=sourcePath();
  if(!path)return goBack();
  if(document.referrer===location.origin+path && history.length>1)return history.back();
  location.assign(path);
}
function labelBack(){
  const back=detail.querySelector('[data-act="back"]');
  if(!back)return;
  const path=sourcePath();
  const source=path.startsWith('/items/')?'guide':path.startsWith('/record/')?'record':'directory';
  back.textContent=history.state?.nested?'← Back':libraryReturn()?'← Back to library':
    path?'← Back to '+source:
    history.state?.parent?'← Back to results':active?'← View search results':'Browse all sources';
}
async function openPage(kind, id, restore = false, trigger = document.activeElement) {
  if(!restore&&!detail.hidden)rememberDetail(trigger);
  cancelTrial();
  const v = ++routeVersion;
  closeList();
  q.blur();
  q.removeAttribute('aria-describedby');
  if (!restore) {
    remember();
    history.pushState({ parent: true, nested: !detail.hidden }, '', routeURL(active, kind, id));
  }
  results.hidden = true;
  detail.hidden = false;
  clearTimeout(announcer);
  el("announce").textContent = "";
  document.body.classList.remove('start');
  placeholder();
  const saved=restore&&parentDetails.get(history.state?.detailKey);
  if(saved&&saved.path===location.hash){
    ({view,currentVariant,operations,opRendered,models,shownOps}=saved);
    detail.className=saved.className;
    detail.replaceChildren(...saved.nodes);
    document.title=saved.title;
    (saved.trigger?.isConnected?saved.trigger:detail.querySelector('h1')).focus({preventScroll:true});
    window.scrollTo(0,saved.y);
    parentDetails.delete(history.state.detailKey);
    return;
  }
  detail.innerHTML = '<p class="pending">Opening reference…</p>';
  window.scrollTo(0, 0);
  try {
    if (!Number.isInteger(id) || id < 0 || id >= (kind === 's' ? head.length : stats.datasets))
    {
      detail.innerHTML='<h1 tabindex="-1">Listing unavailable</h1><p>This link does not match an entry in this catalog.</p>'+action('back','Browse all sources','back');
      document.title='Listing unavailable · '+productTitle;
      labelBack();
      detail.querySelector('h1').focus({preventScroll:true});
      return;
    }
    if(kind==='s' && extension.suppressed.s[id]==='held'){
      detail.innerHTML='<h1 tabindex="-1">Source unavailable</h1><p>The provider link now leads to an unrelated page. We removed the listing from search.</p>'+action('back','Back to search','back');
      document.title='Source unavailable · '+productTitle;
      labelBack();
      detail.querySelector('h1').focus({preventScroll:true});
      return;
    }
    // Load only this listing's documentation shard. A missing file must
    // never hide the original record or grant a new live request.
    const [item, evidence] = kind === 's'
      ? await Promise.all([srec(id),unpack('ev'+Math.floor(id/64)).catch(()=>null)])
      : [await drec(id),null];
    const r=evidence && Object.hasOwn(evidence,item.service_id)
      ? {...item,documentation:evidence[item.service_id]} : item;
    if (v !== routeVersion) return;
    const files = await Promise.allSettled((r.spec_ids || []).map(async k => unpack(k)));
    const sources = files.filter(f => f.status==='fulfilled').map(f => f.value);
    if (v !== routeVersion) return;
    renderDetail(r, sources);
    if(kind==='s' && !hiddenAPIs.has(id) && !r.documentation)
      detail.insertAdjacentHTML('afterbegin','<aside class="scopeWarning" role="status">The documentation preview could not load. The original catalog entry is shown.</aside>');
    if(files.length!==sources.length)detail.insertAdjacentHTML('afterbegin','<p class="scopeWarning" role="status">Some specifications could not be loaded. Check the provider documentation for the full list of endpoints.</p>');
    const hidden=kind==='s'?hiddenAPIs:hiddenData;
    if(hidden.has(id)){
      const target=extension.suppressed[kind][id];
      const replacement=kind==='s'?byID.get(target):target;
      const alternative=kind==='s'&&r.service_id==='community-1846'?'<a href="#q=IN-002">Directory and partner access</a>':Number.isInteger(replacement) && !hidden.has(replacement)
        ?action('open:'+kind+':'+replacement,'Open current listing'):'Check availability with the provider.';
      detail.insertAdjacentHTML('afterbegin','<aside class="archiveNote">Archived reference · Excluded from current results. '+alternative+'</aside>');
    }
    labelBack();
    const heading=detail.querySelector('h1')||detail;
    const alerts=Array.from(detail.querySelectorAll('.scopeWarning,.archiveNote'));
    if(alerts.length)heading.setAttribute('aria-describedby',alerts.map((el,i)=>el.id||= 'detailNotice'+i).join(' '));
    heading.tabIndex=-1;
    heading.focus({ preventScroll: true });
    document.title = r.service + ' · ' + productTitle;
  } catch (e) {
    if(v!==routeVersion)return;
    detail.innerHTML =
      action('back', '← Back to results','back') +
      '<h1 tabindex="-1">Couldn’t load this listing</h1><p role="alert">Check your connection and try again.</p>'+action('retry-read','Retry');
    labelBack();
    detail.querySelector('h1').focus({preventScroll:true});
    console.error(e);
  }
}
function libraryReturn(){
  const query=new URLSearchParams(location.hash.slice(1)).get('libraryReturn');
  if(!query || !query.startsWith('library='))return '';
  const filters=new URLSearchParams(query);
  return ['cards','art'].includes(filters.get('library'))?'?'+filters.toString():'';
}
function goBack() {
  if(libraryReturn()){location.search=libraryReturn();return;}
  if (history.state?.parent) history.back();
  else search(active, scope.literal, { browse: true });
}
function navigate() {
  const state = new URLSearchParams(location.hash.slice(1)),
    query = (state.get('q') || '').slice(0, 200),
    kind = state.get('view');
  scope = readScope(state);
  if (['s', 'd'].includes(kind)) {
    scope = resolveSearchScope(query, scope, Boolean(scope.type));
    active = query;
    q.value = query;
    clear.hidden = !query;
    openPage(kind, /^\d+$/.test(state.get('id')||'') ? Number(state.get('id')) : NaN, true);
  } else if (query || state.has('tab') || hasFilters()) {
    search(query, scope.literal, { browse: true, restore: true });
  }
  else reset(false, false);
}
async function about() {
  el('infoContent').innerHTML =
    '<p>Common Indices helps you find public APIs and datasets. Each provider sets its own access rules.</p>'+
    coveragePanel()+
    '<details><summary>Sources and verification</summary><p>Keyword search runs in your browser. The Korean public register supplies field labels across operations. Verify exact parameters with each provider.</p>'+
    '<p>Expanded records come from public government registers, the European data portal, research archives and public Hugging Face repositories. The research archive uses a 2020 snapshot. Dataset availability, licensing and access can change. Similar names and mirrors can survive automated duplicate checks.</p>'+
    out('https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets','Google AI · Dataset Search metadata (adapted, CC BY 4.0)')+
    '<p>The original catalog includes 923 specifications, ' +
    count(stats.operations) +
    ' documented operations and ' +
    count(stats.models) +
    ' schema models. The index covers ' +
    count(stats.url_audit.success_or_bulk) +
    ' of ' +
    count(stats.url_audit.total) +
    ' reference URLs through direct retrieval or the official French register. This measures document coverage. Only samples labeled as checked were tested for this edition.</p>' +
    '</details><details><summary>How search and filters work</summary><p>Country groups APIs by their reported coverage and datasets by source catalog. Global and unspecified coverage stay separate. A listing can cover several places. Type describes the published format or reference. Keyless index means the catalog can be read without a key. Access to the underlying data can differ.</p>' +
    '<p>Explore includes APIs and datasets from every source. A rotating selection of worked examples leads the page before you search. Public repository and download counts appear only on individual guides. They do not affect search or browsing order.</p>' +
    '<p>Search by keyword or identifier. Add “no key” to limit results to sources labeled keyless. Try “water table India”, “जल स्तर” or “all APIs”.</p>' +
    '</details><details><summary>Library and archive</summary><p><a href="?library=cards">API listings</a> · <a href="?library=art">Topic artwork</a> · <a href="?library=cards&archive=1">Archived references</a></p></details>'+
    '<details><summary>Attribution and usage</summary><p>Original directory guides may not be resold. Each publisher controls use of its data and APIs. Community material keeps its license.</p>' +
    out(
      'https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr',
      'French registry · data.gouv.fr · December 2026',
    ) +
    '<pre id="license"></pre></details>';
  el('info').removeAttribute('data-navigate');
  el('info').showModal();
  el('info').scrollTop=0;
  el('license').textContent = new TextDecoder().decode(await inflate(packed.license));
}
document.addEventListener('click', (e) => {
  const button = e.target.closest('[data-act]');
  if (!button) return;
  if(button.matches('a[href]')){
    if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return;
    e.preventDefault();
  }
  const [action, a, b] = button.dataset.act.split(':');
  switch (action) {
    case 'about':
      about();
      break;
    case 'open':
      openPage(a, Number(b), false, button);
      break;
    case 'retry-read':
      navigate();
      break;
    case 'back':
      returnFromDetail();
      break;
    case 'edit':
      q.focus();
      q.select();
      break;
    case 'strict':
      search(active, true);
      break;
    case 'retry':
      search(a);
      break;
    case 'relax':
      search(current.base || '', false, {browse:true,patch:scope.inferredType?{type:scope.type}:undefined});
      break;
    case 'copy':
      copyBlock(button);
      break;
    case 'opmore':
      drawOps(false);
      break;
    default:
      browseAction(action, a, e);
  }
});
history.scrollRestoration = 'manual';
window.addEventListener('popstate', () => {
  if (ready) navigate();
});
if(hostedIndex)configureHostedPlans(plans,cardIndex.api,testerGaps);
const readyPromise = Promise.all([
  engine(packed.engine, packed.services, 0),
  unpack('head'),
  unpack('cats'),
])
  .then(async ([fn, t, c]) => {
    indexer = fn;
    head = t;
    await extendCatalog(fn);
    cat = c;
    byID = new Map(t.map((r, i) => [r[0], i]));
    facets = makeFacets();
    facets.s.ids=facets.s.ids.filter(i=>!hiddenAPIs.has(i));
    facets.d.ids=facets.d.ids.filter(i=>!hiddenData.has(i));
    ready = true;
    refreshCoverage();
    if (location.hash.length > 1) navigate();
    else if (q.value) showSuggestions();
    else if (!document.querySelector('dialog[open]')&&!matchMedia('(pointer:coarse)').matches) q.focus({ preventScroll: true });
  })
  .catch((e) => {
    indexFailed=true;
    refreshCoverage();
    console.error(e);
    results.hidden = false;
    results.innerHTML =
      '<div class="empty" role="alert"><h2>Search couldn’t start</h2><p>Reload to try again. Search requires a browser with WebAssembly.</p><div class="sub">'+action('reload','Reload')+(cardLive?'<a href="/items">Read the reviewed guides</a>':'')+'</div></div>';
  });
