// One catalog, two modes: editorial guides and ad hoc comparisons of public metadata.
(() => {
  const $ = selector => document.querySelector(selector);
  const element = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const link = (path, title) => {
    const node = element('a', title);
    node.href = path;
    return node;
  };
  function share(button, path) {
    const original = [...button.childNodes];
    let timer;
    button.hidden = false;
    button.setAttribute('aria-live', 'polite');
    button.onclick = async () => {
      const url = new URL(path, location.origin).href;
      try {
        await navigator.clipboard.writeText(url);
        button.textContent = 'Link copied';
        clearTimeout(timer);
        timer = setTimeout(() => button.replaceChildren(...original), 2000);
      } catch {
        window.prompt('Copy this link', url);
      }
    };
  }
  const copyButton = $('[data-share]');
  if (copyButton) share(copyButton, location.pathname);
  const form = $('#cmp-form');
  if (!form) return;

  const guides = [...document.querySelectorAll('.cmp-guides li[data-choices]')].map(node => ({
    node, choices: JSON.parse(node.dataset.choices),
    terms: [node.textContent, node.dataset.keywords].join(' ').toLowerCase(),
  }));
  const providers = new Map(guides.flatMap(g => g.choices.map(o => [o.key, o.provider])));
  $('#cmp-filter input').oninput = e => {
    const words = e.target.value.trim().toLowerCase().split(/\s+/);
    let count = 0;
    for (const {node, terms} of guides) {
      node.hidden = !words.every(term => terms.includes(term));
      if (!node.hidden) count++;
    }
    $('#cmp-total').textContent = count;
    $('#cmp-empty').hidden = count > 0;
  };
  $('#cmp-filter').hidden = false;

  const output = $('#cmp-output');
  const feedback = $('#cmp-feedback');
  const swap = $('#cmp-swap');
  const valid = /^(api|dataset):[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}$/;
  const type = key => key.startsWith('api:') ? 'API' : 'Dataset';
  const keyOf = row => row.kind + ':' + row.id;
  // Only expose annotations returned with this exact record. No extra
  // manifest fetch, provider lookup or guessing from similar titles.
  const annotated = row => Boolean(row.sourceRole && row.evidenceScope);
  const titleOf = row => (annotated(row) && row.displayTitle) || row.title;
  const choice = row => ({key:keyOf(row), title:titleOf(row), country:row.country, annotated:annotated(row)});
  const pairOf = choices => choices.map(x => x.key).sort().join(',');
  let generation = 0;
  async function getJSON(path, signal) {
    const response = await fetch(path, {signal, mode:'same-origin', redirect:'error'});
    if (!response.ok) throw new Error('Catalog unavailable');
    return response.json();
  }
  const records = new Map();
  function lookup(key) {
    if (records.has(key)) return records.get(key);
    if (records.size >= 12) records.delete(records.keys().next().value);
    const request = loadRecord(key).catch(error => {
      if (records.get(key) === request) records.delete(key);
      throw error;
    });
    records.set(key,request);
    return request;
  }
  async function loadRecord(key) {
    if (!valid.test(key)) throw new Error('Invalid ID');
    const row = await getJSON('/api/v2/records/' + key.replace(':','/'));
    const url = new URL(row.canonicalUrl);
    if (keyOf(row) !== key || url.origin !== 'https://commonindices.com' ||
        !/^\/(items|directory|record)\//.test(url.pathname)) throw new Error('Invalid record');
    return {...row, path:url.pathname};
  }
  function resetResult(clearHash = true) {
    generation++;
    output.replaceChildren();
    feedback.textContent = '';
    if (clearHash && location.hash.startsWith('#build=')) history.replaceState(null,'',location.pathname);
    swap.disabled = !slots.some(slot => slot.item);
  }
  function suggested(other) {
    const candidates = guides.flatMap(g => g.choices);
    const match = guides.find(g => g.choices.some(o => o.key === other));
    const first = match ? match.choices : [];
    const dataset = candidates.find(o => o.key.startsWith('dataset:'));
    const list = [...first, ...candidates.slice(0,2), dataset, ...candidates];
    return [...new Map(list.filter(o => o && o.key !== other).map(o => [o.key,o])).values()].slice(0,8);
  }
  function picker(n) {
    const input = $('#cmp-' + n);
    const list = $('#hits-' + n);
    const clear = input.parentNode.querySelector('button');
    const slot = {input, item:null, set, prefill};
    let initialKind = '';
    let results = [], active = -1, timer, controller;
    const other = () => slots[2 - n];
    function close() {
      clearTimeout(timer);
      controller?.abort();
      results = [];
      active = -1;
      list.hidden = true;
      input.setAttribute('aria-expanded','false');
      input.removeAttribute('aria-activedescendant');
    }
    function set(item) {
      close();
      initialKind = '';
      slot.item = item;
      input.value = item?.title || '';
      clear.hidden = !item;
    }
    function prefill(text, kind) {
      input.value = text;
      clear.hidden = !text;
      initialKind = text ? kind : '';
      if (document.activeElement === input) query();
      else input.focus({preventScroll:true});
      if (text) input.select();
    }
    function pick(item) {
      set(item);
      resetResult();
      if (!other().item) other().input.focus();
      else form.querySelector('[type=submit]').focus({preventScroll:true});
    }
    function show(items, message) {
      active = -1;
      input.removeAttribute('aria-activedescendant');
      results = items.filter(item => item.key !== other().item?.key && valid.test(item.key));
      list.replaceChildren();
      if (!results.length) list.append(element('p', message || 'No other matches. Try a different name or provider.'));
      results.forEach((item,i) => {
        const option = element('div');
        option.id = list.id + '-' + i;
        option.setAttribute('role','option');
        option.setAttribute('aria-selected','false');
        option.append(element('strong',item.title),
          element('small',[type(item.key),item.country].filter(Boolean).join(' · ')));
        option.onmousedown = e => e.preventDefault();
        option.onclick = () => pick(item);
        list.append(option);
      });
      list.hidden = false;
      list.scrollTop = 0;
      input.setAttribute('aria-expanded','true');
    }
    function query() {
      close();
      const text = input.value.trim();
      if (!text && other().item?.annotated) {
        return show([], 'Enter another source or topic to compare.');
      }
      if (!text || slot.item) return show(suggested(other().item?.key));
      if (text.length < 2) return show([], 'Type at least two characters.');
      show([], 'Searching the catalog…');
      controller = new AbortController();
      const signal = controller.signal;
      timer = setTimeout(async () => {
        try {
          const params = new URLSearchParams({q:text,limit:10});
          // Start with the selected source type. Typing a new query searches both.
          if (initialKind) params.set('kind', initialKind);
          const data = await getJSON('/api/v2/search?' + params, signal);
          if (!signal.aborted) show(data.items.map(choice));
        } catch {
          if (!signal.aborted) show([], 'Search is unavailable. Try again or choose a guide below.');
        }
      }, 160);
    }
    input.oninput = () => {
      initialKind = '';
      slot.item = null;
      clear.hidden = !input.value;
      resetResult();
      query();
    };
    clear.onclick = () => { set(null); resetResult(); input.focus(); };
    input.onfocus = () => { if (!slot.item) query(); };
    input.onclick = () => { if (list.hidden) { input.select(); query(); } };
    input.onblur = close;
    input.onkeydown = e => {
      if (e.isComposing || e.keyCode === 229) return;
      if (e.key === 'Escape') { close(); return; }
      if (e.key === 'Enter' && results.length) {
        e.preventDefault();
        pick(results[Math.max(0,active)]);
        return;
      }
      if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
      e.preventDefault();
      if (list.hidden) query();
      if (!results.length) return;
      if (active >= 0) list.children[active].setAttribute('aria-selected','false');
      active = e.key === 'ArrowDown' ? (active+1)%results.length :
        (active <= 0 ? results.length-1 : active-1);
      const node = list.children[active];
      node.setAttribute('aria-selected','true');
      input.setAttribute('aria-activedescendant',node.id);
      node.scrollIntoView({block:'nearest'});
    };
    return slot;
  }
  const slots = [picker(1), picker(2)];
  function render(rows) {
    const choices = rows.map(choice);
    const href = location.pathname + '#build=' + choices.map(o => o.key).join(',');
    history.replaceState(null, '', href);
    const toolbar = element('div',null,'cmp-toolbar');
    const copy = element('button','Copy link','ci-cite');
    copy.type = 'button';
    share(copy,href);
    toolbar.append(element('h2','Your comparison'),copy);
    output.replaceChildren(toolbar);
    const guide = guides.find(g => pairOf(g.choices) === pairOf(choices));
    if (guide) {
      const from = guide.node.querySelector('a');
      const actions = element('div',null,'ci-controls');
      const cite = link(from.pathname+'#cite','Cite the guide');
      cite.className = 'ci-cite ci-solid';
      actions.append(cite, copy);
      toolbar.append(actions);
      const prompt = element('p','Common Indices guide · ');
      prompt.append(link(from.pathname, from.querySelector('strong').textContent));
      output.append(prompt);
    } else {
      output.append(element('p','Based on catalog metadata. Check the provider’s terms and cite each source separately.','cmp-note'));
    }
    const sheet = element('div',null,'cmp-sheet');
    const table = element('table');
    table.setAttribute('aria-label','Selected catalog sources');
    const head = table.createTHead().insertRow();
    const heading = (tr, label, scope) => {
      const th = element('th',label);
      th.scope = scope;
      tr.append(th);
      return th;
    };
    heading(head, 'At a glance','col');
    for (const row of rows) {
      const th = heading(head,null,'col');
      th.append(element('span',type(keyOf(row))),link(row.path,titleOf(row)));
    }
    const body = table.createTBody();
    const firstOperation = row => row.documentedOperations?.operations?.[0];
    const endpoint = row => {
      if (row.endpoint) return [row.method,row.endpoint].filter(Boolean).join(' ');
      const op = firstOperation(row);
      return op && [op.method, op.path].filter(Boolean).join(' ');
    };
    const fields = (row, name) => firstOperation(row)?.[name]?.map(field => Array.isArray(field) ? field[0] : field).filter(Boolean);
    const showNotes = rows.some(annotated);
    const notes = r => annotated(r) ? r : {};
    const access = r => notes(r).accessNote || r.access?.label || r.access;
    const coverage = r => notes(r).coverageNote || r.coverage;
    const provider = r => notes(r).originalPublisher || providers.get(keyOf(r)) || r.provider;
    const check = r => {
      const scope = notes(r).evidenceScope;
      return scope && [scope.method, scope.date].filter(Boolean).join(' · ');
    };
    const overview = showNotes ? [
      ['Provider', provider],
      ['Source', r => [({publisher:'Publisher',copy:'Authorized copy',repository:'Repository',listing:'Listing'})[r.sourceRole],r.sourceHost].filter(Boolean).join(' · ')],
      ['Access', access], ['Coverage', coverage],
      ['Reuse', r => notes(r).reuseNote], ['Evidence', check],
      ['Description', r => r.description], ['Topic', r => r.topic], ['Catalog region', r => r.country],
    ] : [
      ['Description',r => r.description], ['Provider',provider], ['Topic',r => r.topic],
      ['Catalog region',r => r.country], ['Access',access],
    ];
    for (const [label, read] of [
      ...overview,
      ['Format',r => r.format], ['Example endpoint',endpoint],
      ['Parameters',r => r.parameters || fields(r,'inputs')],
      ['Example fields',r => r.outputs || fields(r,'outputs')], ['License',r => r.license], ['Identifier',r => r.identifier],
      ...(!showNotes ? [['Coverage',coverage]] : []),
      ['Limitations',r => r.caveat], ['Catalog snapshot',r => r.snapshot]
    ]) {
      const values = rows.map(read).map(v => Array.isArray(v) ? v.filter(x => typeof x === 'string').join(', ') : typeof v === 'string' ? v : '');
      if (!values.some(Boolean)) continue;
      const tr = body.insertRow();
      heading(tr,label,'row');
      values.forEach(value => tr.insertCell().textContent = value || '—');
    }
    const footer = table.createTFoot();
    if (rows.some(row => row.actionUrl)) {
      const next = footer.insertRow();
      heading(next,'Next step','row');
      for(const row of rows) {
        const target = row.actionUrl;
        const local = '/#view=' + (row.kind==='dataset'?'d':'s') + '&id=' + row.position;
        const known = target === row.source || target === row.specification || target === row.documentation;
        const safe = typeof target==='string' && ((known && /^https:\/\//.test(target)) ||
          (target.startsWith(local) && /^(?:&task=[a-zA-Z0-9_-]+|&section=request)?$/.test(target.slice(local.length))));
        const button = link(safe ? target : row.path, safe ? row.actionLabel : 'View details');
        if (safe && known) button.rel = 'noopener noreferrer';
        next.insertCell().append(button);
      }
    }
    const foot = footer.insertRow();
    heading(foot,'References','row');
    for (const row of rows) {
      const cite = link(row.path+'#cite','Citation options →');
      cite.setAttribute('aria-label','Citation options for ' + row.title);
      foot.insertCell().append(cite);
    }
    sheet.append(table);
    output.append(sheet, element('p','A dash means the field is unavailable or does not apply.','cmp-note'));
  }
  async function load(keys, fromLink=false, query='') {
    const ticket = ++generation;
    if (keys.length > 2 || keys.some(key => !valid.test(key)) || keys[0] === keys[1]) {
      feedback.textContent = 'Choose two different sources from the catalog.';
      return;
    }
    feedback.textContent = 'Loading catalog details…';
    try {
      const rows = await Promise.all(keys.map(lookup));
      if (ticket !== generation) return;
      feedback.textContent = '';
      rows.forEach((row,i) => slots[i].set(choice(row)));
      swap.disabled = false;
      if (rows.length === 1) {
        slots[1].prefill(query, rows[0].kind);
        return;
      }
      render(rows);
      if (!fromLink && output.getBoundingClientRect().top > innerHeight * .65)
        output.scrollIntoView({block:'start'});
    } catch {
      if (ticket === generation) feedback.textContent = 'Couldn’t load this selection. Try again or choose another source.';
    }
  }
  swap.onclick = () => {
    const [a,b] = slots.map(slot => slot.item);
    const visible = output.hasChildNodes();
    slots[0].set(b);
    slots[1].set(a);
    resetResult();
    if (visible) load([b.key,a.key]);
  };
  form.onsubmit = e => {
    e.preventDefault();
    const missing = slots.find(slot => !slot.item);
    if (missing) {
      feedback.textContent = 'Select a match for each source to compare them.';
      missing.input.focus();
    } else load(slots.map(slot => slot.item.key));
  };
  function restore() {
    const hash = location.hash;
    if (hash && hash !== '#compare' && !hash.startsWith('#build=')) return;
    slots.forEach(slot => slot.set(null));
    resetResult(false);
    if (hash === '#compare') slots[0].input.focus({preventScroll:true});
    if (hash.startsWith('#build=')) {
      const selected = new URLSearchParams(hash.slice(1));
      load(selected.get('build').split(','), true, (selected.get('q') || '').slice(0,120));
    }
  }
  $('#cmp-builder').hidden = false;
  window.addEventListener('hashchange',restore);
  restore();
})();
