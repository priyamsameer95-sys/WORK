const el = (id) => document.getElementById(id);
const q = el('q'),
  form = el('searchForm'),
  panel = el('suggest'),
  quickDock = el('quickFilters'),
  searchHelp = el('searchHelp'),
  box = el('box'),
  results = el('results'),
  clear = el('clear');
const esc = (s) =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const paths = {
  search: 'M20.5 20.5 16 16M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  source: 'M7 6 1 12l6 6m10-12 6 6-6 6M14 3l-4 18',
  external: 'M5 19 19 5M5 5h14v14',
  down: 'm6 9 6 6 6-6',
  up: 'M18 18 6 6M6 17V6h11',
};
const svg = (k) => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' + paths[k] + '"/></svg>';
const searchIdeas = [
  'water table',
  'water quality',
  'water',
  'water level',
  'water quality India',
  'water table Rajasthan',
  'water pollution',
  'water supply',
  'groundwater',
  'groundwater India',
  'groundwater quality',
  'groundwater level',
  'ground water level',
  'drinking water',
  'पानी',
  'पानी की गुणवत्ता',
  'भूजल स्तर',
  'जल स्तर',
  'भारत',
  'बारिश',
  'rainfall India',
  'rainfall by district',
  'rainfall',
  'Delhi air quality',
  'CGWB',
  'national water data portal',
  'water no key',
  'weather no key',
  'weather',
  'weather forecast',
  'weather India',
  'IMD',
  'air quality',
  'air quality Delhi',
  'AQI India',
  'Indian government data',
  'district rainfall India',
  'population India',
  'India PIN code',
  'India public holidays',
  'mandi prices',
  'books by ISBN',
  'books no key',
  'currency exchange',
  'stock prices',
  'countries',
  'free weather',
  'news',
  'maps',
  'images',
  'cat facts',
  'mock data',
  'JSONPlaceholder',
  'public transport',
  'bus arrivals London',
  'food recipes',
  'earthquakes',
  'satellite',
  'solar energy',
  'music',
  'machine learning',
  'government',
  'government India',
  'public APIs',
  'social welfare',
  'no key',
  'GitHub',
  'air pollution',
  'elections',
  'airports',
  'population',
  'education',
  'bitcoin',
  'eurostat',
  'CPI',
  'NSS',
  'inflation',
  'agriculture India',
  'ONDC',
  'SP.POP.TOTL',
  'all APIs',
];
const prompts = Array.from(new Set(searchIdeas)).map((s) => [s, normalize(s)]);
// Store the canonical label of a public topic only. Never persist arbitrary
// input, including URLs, parameters, credentials or long natural-language text.
const recentTopicKey = 'ci.recent-topics.v1';
const catalogPrompts = new Map([...searchIdeas,
  ...Array.from(document.querySelectorAll('.examples [data-query]'), b => b.dataset.query),
].map(label => [label.toLowerCase(), label]));
function recentTopics() {
  try {
    const saved = JSON.parse(localStorage.getItem(recentTopicKey));
    return Array.isArray(saved) ? saved.filter(x => typeof x === 'string' &&
      catalogPrompts.get(x.toLowerCase()) === x).slice(0,3) : [];
  } catch { return []; }
}
function rememberTopic(text) {
  const label = catalogPrompts.get(text.trim().toLowerCase());
  if (!label) return;
  const topics = [label, ...recentTopics().filter(x => x !== label)].slice(0,3);
  try { localStorage.setItem(recentTopicKey, JSON.stringify(topics)); } catch {}
}
let selected = -1,
  suggestions = [],
  quickOptions = [],
  timer,
  announcer,
  ime = false,
  active = '',
  current,
  consented = false,
  locked = false;
let queuedAnnouncement, currentAnnouncement;
function say(str, owner = '') {
  clearTimeout(announcer);
  queuedAnnouncement = owner;
  announcer = setTimeout(() => {
    queuedAnnouncement = '';
    currentAnnouncement = owner;
    el('announce').textContent = str;
  }, 150);
}
function clearSuggestionMessage() {
  if (queuedAnnouncement === 'suggestions') {
    clearTimeout(announcer);
    queuedAnnouncement = '';
  }
  if (currentAnnouncement === 'suggestions') {
    currentAnnouncement = '';
    el('announce').textContent = '';
  }
}
function placeholder() {
  q.placeholder = innerWidth < 380
    ? document.body.classList.contains('start') ? 'What data do you need?' : 'Search the index'
    : 'Search by name, topic, or what you want to build';
}
placeholder();
function adjustHeight() {
  if (panel.hidden) return;
  const h = window.visualViewport?.height || innerHeight,
    top = window.visualViewport?.offsetTop || 0;
  const space = h + top - panel.getBoundingClientRect().top - (searchHelp.offsetHeight || 0) - 12;
  panel.style.maxHeight = Math.max(46, Math.min(space, 360)) + 'px';
}
window.addEventListener('resize', () => {
  placeholder();
  adjustHeight();
});
window.visualViewport?.addEventListener('resize', adjustHeight);
window.visualViewport?.addEventListener('scroll', adjustHeight);
let suggestionRevision = 0, dismissal;
function endSuggestionSession() {
  clearTimeout(dismissal);
  dismissal = undefined;
  for (const node of [panel, quickDock, searchHelp]) {
    node.hidden = true;
    node.innerHTML = '';
    node.inert = false;
  }
  box.classList.remove('open');
  box.classList.remove('leaving');
}
function resetChoices() {
  suggestionRevision++;
  clearTimeout(timer);
  clearSuggestionMessage();
  suggestions = quickOptions = [];
  selected = -1;
  q.removeAttribute('aria-activedescendant');
}
function closeList(animate = false) {
  resetChoices();
  q.setAttribute('aria-expanded', 'false');
  if (animate && !panel.hidden && !dismissal && typeof matchMedia !== 'undefined' &&
      matchMedia('(prefers-reduced-motion:no-preference)').matches) {
    for (const node of [panel, quickDock, searchHelp]) node.inert = true;
    box.classList.add('leaving');
    dismissal = setTimeout(endSuggestionSession, 150);
  } else endSuggestionSession();
}
function addSuggestion(label, d, opts) {
  const s = normalize(label);
  if (!s || (!d && s === normalize(q.value)) || opts.some((v) => normalize(v.label) === s)) return;
  opts.push({ label, d });
}
// Only offer shortcuts that have matches in the current scope. A file format
// or a missing key does not establish whether a provider charges for access.
function filterShortcuts(group, rules, kind) {
  if (!group) return [];
  const actions = [];
  function offer(key, value, label, tone = '') {
    const index = facets.values[key].indexOf(value);
    if (!scope[key] && group.totals[key][index])
      actions.push({ label, tone, patch: { [key]: value } });
  }
  if (kind === 's' && !rules.length) offer('access', 'No API key', 'No key', 'get');
  if (kind === 'd') offer('access', 'Open access', 'Open access', 'get');
  if (kind === 's' && !scope.try && group.live)
    actions.push({ label: 'Can test here', tone: '', patch: { try: true } });
  offer('type', 'CSV', 'CSV');
  offer('type', 'JSON', 'JSON');
  return actions;
}
function scopedHits(result) {
  if (typeof scope === 'undefined') return result;
  const allowed = scope.guides ? new Set(guideSelection('guides').filter(x => x.kind === 's').map(x => x.id)) : null;
  return narrow('s', allowed ? result.ids.filter(id => allowed.has(id)) : result.ids, scope);
}
// Completions must lead to matches in the current scope. Dataset matches
// arrive separately, after typing settles, without blocking the field.
function completionAvailable(term) {
  if (typeof scope !== 'undefined' && scope.tab === 'datasets') return false;
  return scopedHits(lookup(term)).ids.length > 0;
}
function showSuggestions() {
  if (!ready) return;
  const typed = q.value.trim(),
    n = normalize(typed);
  if (dismissal) endSuggestionSession();
  resetChoices();
  if (!n || ime || document.activeElement !== q) return closeList();
  const hits = lookup(typed, true),
    opts = [],
    recommended = [];
  if (hits.correction && completionAvailable(hits.correction)) addSuggestion(hits.correction, null, recommended);
  if (!hits.rules.length) {
    for (const [str, text] of prompts) {
      if (text !== n && text.startsWith(n) && completionAvailable(str))
        addSuggestion(str, null, recommended);
      if (recommended.length >= 2) break;
    }
  } else if (hits.items.length && !hits.correction && n.length > 4) {
    for (const [str, text] of prompts) {
      if (text.startsWith(n) && completionAvailable(str)) addSuggestion(str, null, recommended);
      if (recommended.length === 1) break;
    }
  }
  if (!n && typeof scope !== 'undefined') {
    for (let i=opts.length-1;i>=0;i--) if (!completionAvailable(opts[i].label)) opts.splice(i,1);
  }
  for (const s of recommended) addSuggestion(s.label, null, opts);
  // Even a term without completions can still be searched across the catalog.
  if (n && !opts.length) opts.push({label: typed, d: null, submit: true});
  // Avoid offering API shortcuts outside the selected result set.
  const showAPIs = typeof scope === 'undefined' || scope.tab !== 'datasets';
  if (!hits.rules.length && n.length >= 2 && typeof scope !== 'undefined' && typeof pilotGuides !== 'undefined' && !['apis','countries'].includes(scope.tab) && !scope.try) {
    for (const g of Object.values(pilotGuides)) {
      if (g.kind !== 'dataset' || opts.length >= 3 || !narrow('d', [g.position], scope).ids.length) continue;
      const task = matchedTask('d:'+g.position, typed);
      if (normalize(g.title).includes(n) || task)
        addSuggestion(g.title, {i:g.position, kind:'d', host:g.provider}, opts);
    }
  }
  // Filter before truncation so a valid result beyond the first group can surface.
  const apiGroup = showAPIs && typeof scope !== 'undefined' && hits.ids
    ? scopedHits(lookup(typed)) : null;
  const quick = filterShortcuts(apiGroup, hits.rules, 's');
  if (n.length >= 2 && typeof scope !== 'undefined' && scope.tab === 'all' && supportsFilters('d',scope))
    quick.push({label:'Search datasets',tone:'',patch:{tab:'datasets'}});
  const possible = !showAPIs ? [] : apiGroup
    ? Array.from(apiGroup.ids.slice(0,8), i => ({
        i, n:recordName(head[i]), host:head[i][3]||head[i][2]
      }))
    : hits.items;
  for (const d of possible) {
    if (opts.length >= 4) break;
    if (
      (n.length < 2 || (!hits.tokens.length && !hits.rules.length)) &&
      !normalize(d.n).startsWith(n)
    )
      continue;
    addSuggestion(d.n, d, opts);
  }
  if (n.length>=3 && typeof scope !== 'undefined' && scope.tab==='datasets' && supportsFilters('d',scope)) {
    const revision = suggestionRevision;
    // Only search the full dataset index for an intentional, settled dataset query.
    timer=setTimeout(async()=>{
      const stale=()=>revision!==suggestionRevision || selected>=0 || locked || ime ||
        document.activeElement!==q || q.value.trim()!==typed || scope.tab!=='datasets';
      if(stale())return;
      try{
        const ids=await datasetLookup(lookup(typed));
        if(stale())return;
        const group=narrow('d',ids,scope);
        const candidates=Array.from(group.ids.slice(0,4));
        const records=await Promise.allSettled(candidates.map(i=>drec(i)));
        if(stale())return;
        const next=opts.slice();
        records.forEach((result,index)=>{
          if(result.status==='fulfilled' && next.length<4){
            const row=result.value;
            addSuggestion((typeof datasetTitle==='function' && datasetTitle(row)) || row.service,{i:candidates[index],kind:'d',host:row.publisher||row.originName},next);
          }
        });
        const datasetFilters=filterShortcuts(group,hits.rules,'d');
        if(next.length>opts.length || datasetFilters.length)renderSuggestions(next,typed,n,datasetFilters);
      }catch{ /* A suggestion failure must leave ordinary search available. */ }
    },260);
  }
  renderSuggestions(opts,typed,n,quick);
}
function renderSuggestions(opts, typed, n, quick) {
  const recent = n ? [] : recentTopics().filter(completionAvailable);
  if (recent.length) {
    opts = [...recent.map(label => ({label, recent:true})),
      ...opts.filter(item => !recent.includes(item.label))].slice(0, 6);
    quick = [{label: 'Clear recent', clear: true, tone: ''}];
  }
  if (!opts.length) return closeList();
  suggestions = opts;
  quickOptions = quick;
  quickDock.hidden = !quick.length;
  quickDock.setAttribute('aria-label',recent.length ? 'Recent topics' : 'Quick filters');
  quickDock.innerHTML = '<span aria-hidden="true">' + (recent.length ? 'Recent topics' : 'Filter') + '</span>' + quick.map((item, i) =>
    '<button type="button" data-quick="' + i + '"><span data-tone="' + item.tone + '">' +
    item.label + '</span></button>').join('');
  const grouped = [[], [], []];
  opts.forEach(({label, d, submit, recent}, i) => {
    const attrs = 'role="option" aria-selected="false" id="sug'+i+'" data-choice="'+i+'"';
    if (!d) {
      const text = submit ? 'Search for “' + esc(label) + '”' :
        n && normalize(label).startsWith(n)
          ? esc(label.slice(0, typed.length)) + '<b>' + esc(label.slice(typed.length)) + '</b>'
          : esc(label);
      grouped[recent ? 2 : 0].push('<div class="query" '+attrs+'>'+
        '<span class="phrase">'+text+'</span><kbd aria-hidden="true">Enter</kbd></div>');
      return;
    }
    const dataset = d.kind === 'd';
    const model = dataset ? null : modelForApi(head[d.i], d.i, false);
    const detail = dataset ? d.host : model.summary;
    const tag = dataset ? 'Dataset' : model.access;
    const signal = dataset ? '' : accessSignal(tag);
    grouped[1].push('<div class="service" '+attrs+'><span class="matchCopy">'+
      '<strong>'+esc(label)+'</strong><span>'+esc(detail || (dataset ? 'Dataset' : d.host))+'</span></span>'+
      '<span class="matchAccess" data-signal="'+signal+'">'+esc(tag)+'</span></div>');
  });
  panel.innerHTML = (recent.length ? '<div role="group" aria-label="Recent topics">'+grouped[2].join('')+'</div>' : '') +
    (grouped[0].length ? '<div role="group" aria-label="Search suggestions">'+
    (recent.length ? '<div aria-hidden="true" class="matchHeading">Try asking</div>' : '') +
    grouped[0].join('')+'</div>' : '') + (grouped[1].length ?
      '<div role="group" aria-label="Direct matches"><div aria-hidden="true" class="matchHeading">'+
      (grouped[1].length === 1 ? 'Direct match' : 'Direct matches')+'</div>'+grouped[1].join('')+'</div>' : '');
  searchHelp.innerHTML = '<span><kbd>↑↓</kbd> Navigate</span>' + (quick.length && !recent.length ? '<span><kbd>Tab</kbd> Filters</span>' : '') +
    '<span><kbd>Enter</kbd> Open</span><span><kbd>Esc</kbd> Close</span>';
  searchHelp.hidden = panel.hidden = false;
  box.classList.add('open');
  panel.scrollTop = 0;
  q.setAttribute('aria-expanded', 'true');
  adjustHeight();
  say(opts.length + (opts.length === 1 ? ' suggestion.' : ' suggestions.') +
    ' Use the arrow keys to choose or press Enter to search.' + (quick.length && !recent.length ? ' Tab for filters.' : ''), 'suggestions');
}
function choose(i) {
  const s = suggestions[i];
  if (!s) return;
  if (s.d) {
    // Preserve the search in history, but open only the chosen record for now.
    search(q.value, false, {directMatch: s.d, browse: true});
  } else {
    rememberTopic(s.label);
    search(s.label);
  }
}
function setOption(i) {
  selected = i;
  suggestions.forEach((_, index) => el('sug'+index).setAttribute('aria-selected', index === i));
  if (i >= 0) {
    q.setAttribute('aria-activedescendant', 'sug' + i);
    const opt = el('sug' + i);
    const r = opt.getBoundingClientRect(),
      b = panel.getBoundingClientRect();
    if (r.bottom > b.bottom) panel.scrollTop += r.bottom - b.bottom + 6;
    else if (r.top < b.top) panel.scrollTop -= b.top - r.top + 6;
  } else q.removeAttribute('aria-activedescendant');
}
function changed() {
  clear.hidden = !q.value;
  if (!q.value.trim() || ime) return closeList();
  if (!panel.hidden) return showSuggestions();
  resetChoices();
  timer = setTimeout(showSuggestions, 65);
}
q.addEventListener('compositionstart', () => {
  ime = true;
  closeList();
});
q.addEventListener('compositionend', () => {
  ime = false;
  changed();
});
q.addEventListener('input', changed);
q.addEventListener('click', () => {
  if ((panel.hidden || dismissal) && !ime) showSuggestions(true);
});
q.addEventListener('keydown', (e) => {
  if (e.isComposing || ime) return;
  if (e.key === '/' && !q.value && !e.metaKey && !e.ctrlKey && !e.altKey) {
    e.preventDefault();
    showSuggestions(true);
    return;
  }
  if (e.key === 'Escape') {
    e.preventDefault();
    if (panel.hidden && active && active !== q.value) {
      q.value = active;
      clear.hidden = false;
    } else closeList(true);
    return;
  }
  if (e.key === 'Tab') setOption(-1);
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    if (panel.hidden) showSuggestions();
    if (!suggestions.length) return;
    if (e.key === 'ArrowDown') setOption(selected === suggestions.length - 1 ? -1 : selected + 1);
    else setOption(selected === -1 ? suggestions.length - 1 : selected - 1);
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (selected < 0) rememberTopic(q.value);
    if (selected >= 0) choose(selected);
    else search(q.value);
  } else if (['ArrowLeft', 'ArrowRight', 'End', 'Home'].includes(e.key)) closeList();
});
form.addEventListener('submit', (e) => {
  e.preventDefault();
  if (!ime) rememberTopic(q.value);
  if (!ime) search(q.value);
});
// Moving between Search, Clear and shortcuts must keep the field anchored.
form.addEventListener('focusout', e => {
  if (!locked && !form.contains(e.relatedTarget)) closeList();
});
form.addEventListener('pointerdown', e => {
  if (e.target.closest('button')) locked = true;
});
form.addEventListener('mousedown', e => {
  if (e.target.closest('button')) e.preventDefault();
});
quickDock.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    e.preventDefault();
    q.focus();
    closeList(true);
  }
});
quickDock.addEventListener('click', (e) => {
  const button = e.target.closest('[data-quick]');
  const selectedFilter = button && quickOptions[button.dataset.quick];
  if (selectedFilter?.clear) {
    try { localStorage.removeItem(recentTopicKey); } catch {}
    q.focus();
    showSuggestions(true);
  } else if (selectedFilter) {
    rememberTopic(q.value);
    search(q.value, false, {patch: selectedFilter.patch});
  }
});
panel.addEventListener('mousedown', (e) => e.preventDefault());
panel.addEventListener('pointerdown', () => {
  locked = true;
});
document.addEventListener('pointerup', () => {
  locked = false;
});
document.addEventListener('pointercancel', () => {
  locked = false;
});
document.addEventListener('pointerdown', (e) => {
  if (!form.contains(e.target)) closeList();
});
panel.addEventListener('click', (e) => {
  const opt = e.target.closest('[data-choice]');
  if (opt) choose(+opt.dataset.choice);
});
document.addEventListener('keydown', (e) => {
  if (document.querySelector('dialog[open]') || ime) return;
  if (
    ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') ||
    (e.key === '/' &&
      !e.target.matches('input,textarea,select') &&
      !e.metaKey &&
      !e.ctrlKey &&
      !e.altKey)
  ) {
    e.preventDefault();
    const field = el('cardQuery') || q;
    field.focus();
    field.select();
    if (field === q) showSuggestions(true);
  }
});
clear.addEventListener('click', () => {
  q.value = '';
  changed();
  q.focus();
});
