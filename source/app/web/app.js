const productTitle = document.title;
const detail = el('detail');
let routeVersion = 0;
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
  if (focus) q.focus();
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
    alt = action('relax', 'See results without the key restriction');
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
    alt + out('https://github.com/priyamsameer95-sys/WORK/issues/new?title=Request%20a%20dataset', 'Request a dataset') +
    '</div></div>'
  );
}
async function openPage(kind, id, restore = false) {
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
  detail.innerHTML = '<p class="pending">Opening reference…</p>';
  window.scrollTo(0, 0);
  try {
    if (!Number.isInteger(id) || id < 0 || id >= (kind === 's' ? head.length : stats.datasets))
      throw Error('No such entry');
    const r = kind === 's' ? await srec(id) : await drec(id);
    if (v !== routeVersion) return;
    const files = await Promise.allSettled((r.spec_ids || []).map(async k => unpack(k)));
    const sources = files.filter(f => f.status==='fulfilled').map(f => f.value);
    if (v !== routeVersion) return;
    renderDetail(r, sources);
    if(files.length!==sources.length)detail.insertAdjacentHTML('afterbegin','<p class="scopeWarning" role="status">Some specifications could not be loaded. Check the provider documentation for the full list of endpoints.</p>');
    const hidden=kind==='s'?hiddenAPIs:hiddenData;
    if(hidden.has(id)){
      const target=extension.suppressed[kind][id];
      const replacement=kind==='s'?byID.get(target):target;
      const alternative=Number.isInteger(replacement) && !hidden.has(replacement)
        ?action('open:'+kind+':'+replacement,'Open current listing'):'Check availability with the provider.';
      detail.insertAdjacentHTML('afterbegin','<aside class="archiveNote">Archived reference · Excluded from current results. '+alternative+'</aside>');
    }
    const back=detail.querySelector('[data-act="back"]');
    if(back&&libraryReturn())back.textContent='← Back to library';
    const heading=detail.querySelector('h1')||detail;
    heading.tabIndex=-1;
    heading.focus({ preventScroll: true });
    document.title = r.service + ' · ' + productTitle;
  } catch (e) {
    if(v!==routeVersion)return;
    detail.innerHTML =
      action('back', '← Back to results') +
      '<p class="empty" role="alert">This entry could not be opened in the current snapshot. '+action('reload','Retry')+'</p>';
    detail.focus({preventScroll:true});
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
    '<p class="coverage"><b>'+count(facets.s.ids.length)+' APIs</b> and <b>'+count(facets.d.ids.length)+' datasets</b> from public agencies, research archives and community projects.</p>'+
    '<p>Listings describe what providers offer. Some requests return only field names or catalog records. Each provider sets its own access rules.</p>'+
    (cardLive?'<p><a href="?library=cards&access=live">'+count(facets.s.ids.filter(i=>facets.s.live[i]).length)+' listings have prepared requests</a>. Select Testable APIs to narrow a search. A provider can still decline a request.</p><p><a href="/items">Reviewed guides in plain HTML</a> · <a href="/api/v1/items">JSON catalog of guides</a></p>':'')+
    '<details><summary>Sources and verification</summary><p>Search runs locally. The Korean public register supplies field labels across operations. Verify exact parameters with each provider.</p>'+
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
  el('info').showModal();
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
      openPage(a, Number(b));
      break;
    case 'back':
      goBack();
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
      search(current.base || 'all APIs');
      break;
    case 'copy':
      copyBlock(button);
      break;
    case 'opmore':
      drawOps(false);
      break;
    default:
      browseAction(action, a);
  }
});
history.scrollRestoration = 'manual';
window.addEventListener('popstate', () => {
  if (ready) navigate();
});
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
    if (location.hash.length > 1) navigate();
    else if (q.value) showSuggestions();
    else if (!matchMedia('(pointer:coarse)').matches) q.focus({ preventScroll: true });
  })
  .catch((e) => {
    console.error(e);
    results.hidden = false;
    results.innerHTML =
      '<div class="empty" role="alert"><h2>Search couldn’t start</h2><p>Reload to try again. Search requires a browser with WebAssembly.</p><div class="sub">'+action('reload','Reload')+(cardLive?'<a href="/items">Read the reviewed guides</a>':'')+'</div></div>';
  });
