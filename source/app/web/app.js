const productTitle = document.title;
const detail = el('detail');
let routeVersion = 0,
  lastQuery = '',
  dataIds,
  svcCount = 0,
  datasetCount = 0,
  lastSnapshot = null;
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
const pill = (s) => '<span class="method">' + esc(s) + '</span>';
function reset(focus = false, record = true) {
  if (active && record) history.pushState({}, '', '#');
  active = '';
  routeVersion++;
  closeList();
  document.body.classList.add('start');
  q.value = '';
  clear.hidden = true;
  results.hidden = true;
  detail.hidden = true;
  lastQuery = '';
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
function headItem(i) {
  const [id, name, pub, place, access, kind, desc, num, review, method, family] = head[i];
  const status =
    family === 'measurement'
      ? 'Sample checked'
      : review === 'Sample passed'
        ? 'Archived sample'
        : review === 'Metadata only'
          ? 'Metadata only'
          : review === 'Failed check' || review === 'HTTP 401'
            ? review
            : num
              ? count(num) + ' operations'
              : family === 'community' && !method
                ? 'Reference'
                : method
                  ? 'Request details'
                  : 'Listing';
  return (
    '<article class="entry">' +
    meta([place, access, status]) +
    selectLink('s', i, name) +
    '<p class="publisher">' +
    esc(pub || 'Publisher unspecified') +
    '</p>' +
    (desc && desc !== name
      ? '<p class="description">' + esc(desc.replace(/\s{2,}/g, ' ')) + '</p>'
      : '') +
    '</article>'
  );
}
function moreSources(n = 8) {
  const old = svcCount,
    next = current.ids.slice(old, old + n);
  svcCount += next.length;
  el('apiResults').insertAdjacentHTML('beforeend', Array.from(next, headItem).join(''));
  el('moreS').hidden = svcCount === current.ids.length;
  if (old && next.length) el('hit-s' + next[0])?.focus();
}
async function moreData(n = 8) {
  const v = routeVersion,
    old = datasetCount,
    seq = Array.from(dataIds.slice(old, old + n));
  el('moreD').disabled = true;
  const parts = await Promise.all(
    seq.map(async (id) => {
      const r = await drec(id);
      return (
        '<article class="entry">' +
        meta([r.area, r.access, r.route_role]) +
        selectLink('d', id, r.service) +
        '<p class="publisher">' +
        esc(r.publisher) +
        (r.originName === r.publisher ? '' : ' · ' + esc(r.originName)) +
        '</p></article>'
      );
    }),
  );
  if (v !== routeVersion) return;
  el('datasetResults').insertAdjacentHTML('beforeend', parts.join(''));
  datasetCount += seq.length;
  el('moreD').disabled = false;
  el('moreD').hidden = datasetCount === dataIds.length;
  if (old && seq.length) el('hit-d' + seq[0])?.focus();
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
    alt +
    '</div></div>'
  );
}
function summaryStatus() {
  const a = current.ids.length,
    d = dataIds?.length;
  const n = el('counts');
  if (!n) return;
  n.innerHTML =
    '<span>' +
    count(a) +
    ' API ' +
    (a === 1 ? 'listing' : 'listings') +
    '</span> &nbsp;·&nbsp; ' +
    (d != null
      ? d
        ? action('datasets', count(d) + ' datasets', 'countlink')
        : '0 datasets'
      : 'Checking datasets…') +
    (current.rules.length ? ' &nbsp;·&nbsp; No key' : '');
  if (!datasetsOK)
    n.innerHTML =
      '<span>' + count(a) + ' API listings · Dataset search unavailable in this browser</span>';
}
async function loadDatasetResults(v) {
  const matched = await datasetLookup(current);
  if (v !== routeVersion || detail.hidden === false) return;
  dataIds = matched;
  summaryStatus();
  if (!matched.length && !current.ids.length) el('zero').innerHTML = noMatches();
  if (matched.length) {
    el('dgroup').hidden = false;
    await moreData();
  }
  if (v === routeVersion)
    say(count(current.ids.length) + ' listings and ' + count(matched.length) + ' datasets');
}
function remember() {
  if (!results.hidden && active && history.state?.search)
    history.replaceState(
      { ...history.state, y: scrollY, focused: document.activeElement?.id || '' },
      '',
    );
}
function routeURL(qry, kind = '', i = '', strict = false) {
  return (
    '#' +
    new URLSearchParams({
      q: qry,
      ...(kind ? { view: kind, id: i } : {}),
      ...(strict ? { literal: '1' } : {}),
    })
  );
}
function search(raw, strict = false, chosen = undefined, restore = false) {
  if (!ready) {
    readyPromise.then(() => search(raw, strict, chosen, restore));
    return;
  }
  const term = raw.trim().slice(0, 200);
  if (!term) {
    reset(true);
    return;
  }
  closeList();
  const v = ++routeVersion;
  if (!restore) {
    remember();
    history.pushState({ search: true }, '', routeURL(term, '', '', strict));
  }
  q.value = term;
  clear.hidden = false;
  q.blur();
  document.body.classList.remove('start');
  results.hidden = false;
  detail.hidden = true;
  active = term;
  document.title = term + ' · ' + productTitle;
  if (restore && lastQuery === term + '#' + strict && el('counts')) {
    if (!dataIds) loadDatasetResults(v);
    el(history.state?.focused)?.focus({ preventScroll: true });
    window.scrollTo(0, history.state?.y || 0);
    return;
  }
  lastQuery = term + '#' + strict;
  current = lookup(term, false, strict);
  svcCount = 0;
  datasetCount = 0;
  dataIds = null;
  results.innerHTML =
    '<div id="count"><div id="counts"></div>' +
    action('about', 'Sources', 'mild') +
    '</div>' +
    (current.correction
      ? '<p class="break">Including <strong>' +
        esc(current.correction) +
        '</strong> · ' +
        action('strict', 'Search as typed') +
        '</p>'
      : '') +
    '<div id="zero"></div><div id="apiResults"></div><button id="moreS" class="more" type="button" data-act="services" hidden>More API listings ' +
    svg('down') +
    '</button>' +
    '<section id="dgroup" hidden><h2 tabindex="-1" class="sectionTitle" id="related">Matching datasets</h2><p class="small">Multiple datasets can use the same API. Select a dataset to see its access route.</p><div id="datasetResults"></div><button type="button" class="more" id="moreD" data-act="records" hidden>More datasets ' +
    svg('down') +
    '</button></section>' +
    '<div class="foot"><span>Access and terms can change.</span>' +
    out(
      'https://github.com/search?type=repositories&q=' + encodeURIComponent(term + ' API'),
      'Search GitHub',
    ) +
    '</div>';
  summaryStatus();
  moreSources();
  window.scrollTo(0, 0);
  results.focus({ preventScroll: true });
  if (normalize(active)) loadDatasetResults(v);
  else {
    dataIds = [];
    summaryStatus();
    el('zero').innerHTML = noMatches();
  }
}
async function openPage(kind, id, restore = false) {
  const v = ++routeVersion;
  closeList();
  q.blur();
  if (!restore) {
    remember();
    history.pushState({ parent: true, nested: !detail.hidden }, '', routeURL(active, kind, id));
  }
  results.hidden = true;
  detail.hidden = false;
  clearTimeout(announcer);
  el("announce").textContent = "";
  document.body.classList.remove('start');
  detail.innerHTML = '<p class="pending">Opening reference…</p>';
  window.scrollTo(0, 0);
  try {
    if (!Number.isInteger(id) || id < 0 || id >= (kind === 's' ? head.length : stats.datasets))
      throw Error('No such entry');
    const r = kind === 's' ? await srec(id) : await drec(id);
    if (v !== routeVersion) return;
    const sources = await Promise.all((r.spec_ids || []).map((k) => unpack(k)));
    if (v !== routeVersion) return;
    renderDetail(r, sources);
    detail.focus({ preventScroll: true });
    document.title = r.service + ' · ' + productTitle;
  } catch (e) {
    detail.innerHTML =
      action('back', '← Back to results') +
      '<p class="empty">This entry could not be opened in the current snapshot.</p>';
    console.error(e);
  }
}
function goBack() {
  if (history.state?.parent) history.back();
  else if (active) search(active);
  else reset(true);
}
function navigate() {
  const state = new URLSearchParams(location.hash.slice(1)),
    query = (state.get('q') || '').slice(0, 200),
    kind = state.get('view');
  if (['s', 'd'].includes(kind)) {
    active = query;
    q.value = query;
    clear.hidden = false;
    openPage(kind, Number(state.get('id')), true);
  } else if (query) search(query, state.has('literal'), null, true);
  else reset(false, false);
}
async function about() {
  el('infoContent').innerHTML =
    '<p>Search runs locally in Rust and WebAssembly. Provider links leave this application. Access labels are specific to each source.</p>' +
    '<p>' +
    count(head.length) +
    ' listings include 414 directory entries, 1,444 additional registry records, seven checked groundwater examples and 2,787 earlier community listings. Listings can overlap.</p>' +
    '<p>' +
    count(stats.datasets) +
    ' dataset records are searchable separately. These include catalog metadata and templates. A record is not proof of an available data request.</p>' +
    '<p>The supplied catalog includes 923 specifications, ' +
    count(stats.operations) +
    ' documented operations and ' +
    count(stats.models) +
    ' schema models. The index covers ' +
    count(stats.url_audit.success_or_bulk) +
    ' of ' +
    count(stats.url_audit.total) +
    ' reference URLs through direct retrieval or the official French register. This measures document coverage. Only samples labeled as checked were tested for this edition.</p>' +
    '<p>Search by keyword or identifier. Add “no key” to limit results to sources labeled keyless. Try “water table India”, “जल स्तर” or “all APIs”.</p>' +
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
    case 'datasets':
      el('related').focus();
      el('related').scrollIntoView();
      break;
    case 'services':
      moreSources();
      break;
    case 'records':
      moreData();
      break;
    case 'copy':
      copyBlock(button);
      break;
    case 'opmore':
      drawOps(false);
      break;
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
  .then(([fn, t, c]) => {
    indexer = fn;
    head = t;
    cat = c;
    byID = new Map(t.map((r, i) => [r[0], i]));
    ready = true;
    if (location.hash.length > 1) navigate();
    else if (q.value) showSuggestions();
    else if (!matchMedia('(pointer:coarse)').matches) q.focus({ preventScroll: true });
  })
  .catch((e) => {
    console.error(e);
    results.hidden = false;
    results.innerHTML =
      '<p class="empty">Open this file in a current browser with WebAssembly and JavaScript enabled.</p>';
  });
