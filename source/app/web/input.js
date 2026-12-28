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
  'exchange rates CSV',
  'exchange rates Malaysia',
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
function shortSuggestions() {
  return innerWidth <= 720 && (window.visualViewport?.height || innerHeight) <= 500;
}
function adjustHeight() {
  if (panel.hidden) return;
  const compact = shortSuggestions();
  document.body?.classList.toggle('short-suggestions', compact);
  if (suggestionRender && suggestionRender.compact !== compact && selected < 0 && !locked &&
      document.activeElement === q && !dismissal) return renderSuggestions(...suggestionRender.args);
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
let suggestionRevision = 0, dismissal, suggestionRender;
function endSuggestionSession() {
  clearTimeout(dismissal);
  dismissal = undefined;
  suggestionRender = undefined;
  for (const node of [panel, quickDock, searchHelp]) {
    node.hidden = true;
    node.innerHTML = '';
    node.inert = false;
  }
  box.classList.remove('open');
  box.classList.remove('leaving');
  document.body?.classList.toggle('short-suggestions', false);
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
  if (!s || (!d && s === normalize(q.value))) return;
  if (opts.some(v => d ? v.d?.kind === d.kind && v.d?.i === d.i : !v.d && normalize(v.label) === s)) return;
  opts.push({ label, d });
}
// Only offer shortcuts that have matches in the current scope. A file format
// or a missing key does not establish whether a provider charges for access.
function filterShortcuts(group, rules, kind, state = scope) {
  if (!group) return [];
  const actions = [];
  function offer(key, value, label, tone = '') {
    const index = facets.values[key].indexOf(value);
    if (!state[key] && group.totals[key][index])
      actions.push({ label, tone, patch: { [key]: value } });
  }
  if (kind === 's' && !rules.length) offer('access', 'No API key', 'No key', 'get');
  if (kind === 'd') offer('access', 'Open access', 'Open access', 'get');
  if (kind === 's' && !state.try && group.live)
    actions.push({ label: 'Can test here', tone: '', patch: { try: true } });
  offer('type', 'CSV', 'CSV');
  offer('type', 'JSON', 'JSON');
  return actions;
}
function addDatasetFilters(actions, group, rules, state) {
  for (const action of filterShortcuts(group, rules, 'd', state))
    if (!actions.some(item => item.label === action.label)) actions.push(action);
}
function scopedHits(result, state = scope) {
  const allowed = state.guides ? new Set(guideSelection('guides').filter(x => x.kind === 's').map(x => x.id)) : null;
  return narrow('s', allowed ? result.ids.filter(id => allowed.has(id)) : result.ids, state);
}
function suggestionQuery(raw) {
  const state = resolveSearchScope(raw, {...scope, literal: false});
  const term = formatIntent(raw)?.term ?? raw;
  return {state, term};
}
function maySuggestDatasets(state) {
  return !['apis', 'countries'].includes(state.tab) && supportsFilters('d', state);
}
// Reuse the compact reviewed metadata already in memory. The general dataset
// lookup runs only after typing settles and only if more evidence is needed.
function quickDatasetMatches(hits, state) {
  if (!maySuggestDatasets(state)) return [];
  const matches = [];
  if (typeof intake !== 'undefined') {
    const ids = intake.merge('d', [], hits.base, hits.flags);
    for (const id of narrow('d', ids, state).ids.slice(0, 12)) {
      const r = intake.row('d', id);
      matches.push({...intake.model('d', id), code: r.identifier, i: id, kind: 'd'});
    }
  }
  for (const guide of Object.values(pilotGuides)) {
    if (guide.kind !== 'dataset' || !datasetAccessMatches(guide.position, hits.flags) ||
        !narrow('d', [guide.position], state).ids.length) continue;
    const access = facets.values.access[facets.d.access[guide.position]];
    const info = facets.values.type[facets.d.type[guide.position]];
    matches.push({title: guide.title, by: guide.provider, id: guide.stableId, info, access,
      i: guide.position, kind: 'd'});
  }
  return matches.filter(row => isDatasetMatch(row, hits));
}
function isDatasetMatch(row, hits) {
  if (!hits.query) return false;
  if ([row.id, row.code, row.title].some(value => value && normalize(value) === hits.query) ||
      matchedTask('d:' + row.i, hits.query)) return true;
  const words = rankTerms(hits.query);
  const title = rankField(row.title), context = rankField([row.by, row.region, row.summary].join(' '));
  const inTitle = word => title.includes(' ' + word + ' ');
  return words.some(inTitle) && words.every(word => inTitle(word) || context.includes(' ' + word + ' '));
}
function completionAvailable(raw, apiReady = true) {
  const {state, term} = suggestionQuery(raw);
  if (apiReady && state.tab !== 'datasets' && scopedHits(lookup(term), state).ids.length) return true;
  const parsed = prepare(term);
  return quickDatasetMatches({...parsed, query: parsed.corrected}, state).length > 0;
}
function apiSuggestions(hits, group, limit) {
  if (!group || !hits.query) return [];
  const intent = rankingIntent(hits.query, hits.base, hits.flags);
  const possible = [];
  for (const i of group.ids.slice(0, 12)) {
    const row = modelForApi(head[i], i, false);
    const [confidence] = evidenceRank(apiEvidence(i), intent, matchedTask(row.id, hits.query));
    if (confidence >= 4) possible.push({...row, i, kind: 's', confidence});
  }
  return possible.sort((a, b) => b.confidence - a.confidence).slice(0, limit);
}
function combineSuggestions(recommended, api, datasets, typed) {
  const opts = [...recommended];
  // In All, leave room for one useful record of each kind.
  const top = [api[0], datasets[0], ...(!api.length ? datasets.slice(1, 2) : !datasets.length ? api.slice(1, 2) : [])];
  for (const row of top.filter(Boolean)) addSuggestion(row.title, row, opts);
  if (!opts.length && typed) opts.push({label: typed, d: null, submit: true});
  return opts;
}
function showSuggestions(offerExamples = false) {
  if (!ready) return;
  const typed = q.value.trim(), n = normalize(typed);
  if (dismissal) endSuggestionSession();
  resetChoices();
  if ((!n && !offerExamples) || ime || document.activeElement !== q) return closeList();
  const revision = suggestionRevision;
  const stale = () => revision !== suggestionRevision || selected >= 0 || locked || ime ||
    document.activeElement !== q || q.value.trim() !== typed;
  const apiReady = typeof firstSearch === 'undefined' || firstSearch.hasEngine();
  if (!apiReady && (typed || recentTopics().length)) firstSearch.complete().then(() => {
    if (!stale()) showSuggestions(offerExamples);
  }).catch(() => { /* Submitted queries can still use the compact index. */ });
  if (!n) {
    const opts = [];
    for (const button of document.querySelectorAll('.examples [data-query]')) addSuggestion(button.dataset.query, null, opts);
    return renderSuggestions(opts, '', '', [], apiReady);
  }
  const {state, term} = suggestionQuery(typed);
  const parsed = prepare(term);
  const hits = apiReady ? lookup(term, true) : {...parsed, query: parsed.corrected};
  const recommended = [];
  if (hits.correction && completionAvailable(hits.correction, apiReady)) addSuggestion(hits.correction, null, recommended);
  if (!hits.rules.length) {
    const choices = n === 'exchange rates by country' ? [['exchange rates', 'exchange rates']] : prompts;
    for (const [label, text] of choices) {
      if ((text.startsWith(n) || n === 'exchange rates by country') && completionAvailable(label, apiReady))
        addSuggestion(label, null, recommended);
      if (recommended.length >= 2) break;
    }
  }
  const apiGroup = apiReady && state.tab !== 'datasets' ? scopedHits(hits, state) : null;
  const api = apiSuggestions(hits, apiGroup, 2);
  const datasets = n.length >= 3 ? quickDatasetMatches(hits, state) : [];
  const quick = [];
  if (state.inferredType) quick.push({label: 'Format · ' + state.type, removeFormat: true, term, tone: 'active'});
  quick.push(...filterShortcuts(apiGroup, hits.rules, 's', state));
  if (datasets.length)
    addDatasetFilters(quick, narrow('d', datasets.map(row => row.i), state), hits.rules, state);
  if (state.inferredType) quick.push({label: 'Search wording as typed', literal: true, tone: ''});
  if (n.length >= 2 && state.tab === 'all' && maySuggestDatasets(state))
    quick.push({label: 'Search datasets', tone: '', patch: {tab: 'datasets'}});
  renderSuggestions(combineSuggestions(recommended, api, datasets, typed), typed, n, quick);
  if (!apiReady || !hits.query || n.length < 3 || !maySuggestDatasets(state) || datasets.length) return;
  timer = setTimeout(async () => {
    if (stale()) return;
    try {
      const {ids} = await datasetLookup(lookup(term));
      if (stale()) return;
      const group = narrow('d', ids, state);
      const candidates = Array.from(group.ids.slice(0, 8));
      const records = await Promise.allSettled(candidates.map(i => drec(i)));
      if (stale()) return;
      records.forEach((result, index) => {
        if (result.status !== 'fulfilled' || datasets.length >= 2) return;
        const row = result.value, i = candidates[index];
        const model = modelForDataset(row, i);
        const formats = reportedFormats(row.format).filter(value => value !== 'Other format');
        const choice = {...model, code: row.code, kind: 'd', i, info: formats.join(', ') || model.info};
        if (isDatasetMatch(choice, hits)) datasets.push(choice);
      });
      const actions = [...quick];
      addDatasetFilters(actions, group, hits.rules, state);
      if (datasets.length || actions.length !== quick.length)
        renderSuggestions(combineSuggestions(recommended, api, datasets, typed), typed, n, actions);
    } catch { /* A suggestion failure must leave ordinary search available. */ }
  }, 260);
}
function renderSuggestions(opts, typed, n, quick, apiReady = true) {
  const compact = shortSuggestions();
  const oldScroll = panel.hidden || suggestionRender?.compact !== compact ? 0 : panel.scrollTop;
  const expanded = suggestionRender?.args[1] === typed &&
    !!quickDock.querySelector?.('[data-more-filters][aria-expanded=true]');
  suggestionRender = {compact, args: [opts, typed, n, quick, apiReady]};
  const recent = n ? [] : recentTopics().filter(label => completionAvailable(label, apiReady));
  if (recent.length) {
    opts = [...recent.map(label => ({label, recent: true})),
      ...opts.filter(item => !recent.includes(item.label))].slice(0, 6);
    quick = [{label: 'Clear recent', clear: true, tone: ''}];
  }
  if (!opts.length) return closeList();
  quickOptions = [...quick].sort((a, b) => quickPriority(a) - quickPriority(b));
  quickDock.hidden = !quick.length;
  quickDock.setAttribute('aria-label', recent.length ? 'Recent topics' : 'Quick filters');
  const buttons = quickOptions.map((item, i) => '<button type="button" data-quick="' + i + '"' +
    (item.removeFormat ? ' aria-pressed="true" aria-label="Remove ' + esc(item.label) + '"' : '') +
    '><span data-tone="' + item.tone + '">' + esc(item.label) + (item.removeFormat ? ' <span aria-hidden="true">×</span>' : '') + '</span></button>');
  const more = buttons.length > 2;
  quickDock.innerHTML = '<span aria-hidden="true">' + (recent.length ? 'Recent topics' : 'Filters') + '</span>' +
    '<div class="quick-primary">' + buttons.slice(0, 2).join('') + '</div>' + (more ?
    '<button type="button" data-more-filters aria-controls="quickExtra" aria-expanded="' + expanded + '"><span data-tone="">More filters</span></button>' +
    '<div id="quickExtra" class="quick-extra"' + (expanded ? ' data-expanded' : '') + '>' + buttons.slice(2).join('') + '</div>' : '');
  const groups = [
    {name: 'Recent topics', rows: opts.filter(item => item.recent)},
    {name: 'Search suggestions', heading: n ? 'Suggested searches' : recent.length ? 'Try asking' : '',
      rows: opts.filter(item => !item.d && !item.recent)},
    {name: 'Direct matches', heading: 'Direct matches', rows: opts.filter(item => item.d)},
  ];
  if (compact) groups.splice(1, 2, groups[2], groups[1]);
  suggestions = groups.flatMap(g => g.rows);
  let index = 0;
  panel.innerHTML = groups.filter(g => g.rows.length).map(group =>
    '<div role="group" aria-label="' + group.name + '">' + (group.heading ?
    '<div aria-hidden="true" class="matchHeading">' + group.heading + '</div>' : '') +
    group.rows.map(({label, d, submit}) => {
      const i = index++;
      const attrs = 'role="option" aria-selected="false" id="sug' + i + '" data-choice="' + i + '"';
      if (!d) {
        const text = submit ? 'Search for “' + esc(label) + '”' :
          n && normalize(label).startsWith(n)
            ? esc(label.slice(0, typed.length)) + '<b>' + esc(label.slice(typed.length)) + '</b>'
            : esc(label);
        return '<div class="query" ' + attrs + '><span class="phrase">' + text +
          '</span><kbd aria-hidden="true">Enter</kbd></div>';
      }
      const kind = d.kind === 'd' ? 'Dataset' : 'API';
      const meta = [d.info, d.kind === 'd' ? d.by : d.summary || d.by].filter(Boolean).join(' · ');
      const access = d.access || 'Check access';
      return '<div class="service" ' + attrs + '><span class="matchCopy">' +
        '<strong dir="auto">' + esc(label) + ' <small class="matchKind">' + kind + '</small></strong>' +
        '<span dir="auto">' + esc(meta) + '</span></span>' +
        '<span class="matchAccess" data-signal="' + accessSignal(access) + '">' + esc(access) + '</span></div>';
    }).join('') + '</div>').join('');
  searchHelp.innerHTML = '<span><kbd>Enter</kbd> Search all or open selection</span><span><kbd>↑↓</kbd> Select</span>' +
    (quick.length && !recent.length ? '<span><kbd>Tab</kbd> Filters</span>' : '') + '<span><kbd>Esc</kbd> Close</span>';
  searchHelp.hidden = panel.hidden = false;
  box.classList.add('open');
  panel.scrollTop = oldScroll;
  q.setAttribute('aria-expanded', 'true');
  adjustHeight();
  say(opts.length + (opts.length === 1 ? ' suggestion.' : ' suggestions.') +
    ' Use the arrow keys to choose or press Enter to search.' + (quick.length && !recent.length ? ' Tab for filters.' : ''), 'suggestions');
}
function quickPriority(item) {
  if (item.removeFormat) return 0;
  if (item.patch?.access === 'No API key') return 1;
  if (item.patch?.type === 'CSV') return 2;
  return 3;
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
  } else {
    q.removeAttribute('aria-activedescendant');
    adjustHeight();
  }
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
    closeList(true);
    return;
  }
  if (e.key === 'Tab') setOption(-1);
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    if (panel.hidden) showSuggestions(true);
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
  const more = e.target.closest('[data-more-filters]');
  if (more) {
    const expanded = more.getAttribute('aria-expanded') === 'false';
    more.setAttribute('aria-expanded', String(expanded));
    el('quickExtra').toggleAttribute('data-expanded', expanded);
    adjustHeight();
    return;
  }
  const button = e.target.closest('[data-quick]');
  const selectedFilter = button && quickOptions[button.dataset.quick];
  if (selectedFilter?.clear) {
    try { localStorage.removeItem(recentTopicKey); } catch {}
    q.focus();
    showSuggestions(true);
  } else if (selectedFilter?.removeFormat) {
    search(selectedFilter.term, false, {patch: {type: ''}});
  } else if (selectedFilter?.literal) {
    search(q.value, true);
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
