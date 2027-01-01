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
  if (!n) {
    const opts = [];
    for (const button of document.querySelectorAll('.examples [data-query]')) addSuggestion(button.dataset.query, null, opts);
    return renderSuggestions(opts, '', '', [], apiReady);
  }
  const {state, term} = suggestionQuery(typed);
  const parsed = prepare(term);
  const hits = apiReady ? lookup(term, true) : {...parsed, query: parsed.corrected, ids: []};
  if (!apiReady && state.tab !== 'datasets' && n.length >= 2) {
    // Reuse the rows already in memory. Never fetch the full engine while typing.
    for (const i of facets.s.ids) {
      const id = head[i][0];
      if (parsed.flags & 1 && cardIndex.api[id]?.[6] !== 'No API key required') continue;
      if (normalize(id).startsWith(n) || normalize(recordName(head[i])).startsWith(n))
        hits.ids.push(i);
      if (hits.ids.length >= 12) break;
    }
  }
  const recommended = [];
  for(const row of (globalThis.ciSuggest?.(typed)||[]).slice(0,2)){
    const before=recommended.length;
    addSuggestion(row.name,null,recommended);
    if(recommended.length>before)recommended[before].category=row.kind;
  }
  if (hits.correction && completionAvailable(hits.correction, apiReady)) addSuggestion(hits.correction, null, recommended);
  if (!hits.rules.length) {
    const choices = n === 'exchange rates by country' ? [['exchange rates', 'exchange rates']] : prompts;
    for (const [label, text] of choices) {
      if ((text.startsWith(n) || n === 'exchange rates by country') && (!apiReady || completionAvailable(label, apiReady)))
        addSuggestion(label, null, recommended);
      if (recommended.length >= 2) break;
    }
  }
  const apiGroup = state.tab !== 'datasets' ? scopedHits(hits, state) : null;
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
  if (typeof firstSearch !== 'undefined' || !apiReady || !hits.query || n.length < 3 || !maySuggestDatasets(state) || datasets.length) return;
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
      ...opts.filter(item => !recent.includes(item.label))].slice(0, 5);
    quick = [{label: 'Clear recent', clear: true, tone: ''}];
  }
  opts = opts.slice(0, 5);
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
    group.rows.map(({label, d, submit, category}) => {
      const i = index++;
      const attrs = 'role="option" aria-selected="false" id="sug' + i + '" data-choice="' + i + '"';
      if (!d) {
        const text = submit ? 'Search for “' + esc(label) + '”' :
          n && normalize(label).startsWith(n)
            ? esc(label.slice(0, typed.length)) + '<b>' + esc(label.slice(typed.length)) + '</b>'
            : esc(label);
        return '<div class="query" ' + attrs + '><span class="phrase">' + text +
          '</span><kbd aria-hidden="true">' + (category||'Enter') + '</kbd></div>';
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
