// Keep plain visits light. Both classic scripts share globals, so run them in order.
(() => {
  const assets = document.currentScript.dataset;
  const field = document.getElementById('q');
  const form = document.getElementById('searchForm');
  const clear = document.getElementById('clear');
  const message = document.getElementById('searchBoot');
  const controls = '.examples [data-query], .home-footer button';
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  let started = false, failed = false, pending = null;

  function fail() {
    failed = true;
    message.hidden = false;
    message.innerHTML = 'Search could not load. <a href="/">Reload</a> or <a href="/directory">browse the directory</a>.';
  }

  function start() {
    if (started) return;
    started = true;
    for (const name of ['preview', 'search']) {
      const script = document.createElement('script');
      script.async = false;
      script.src = assets[name];
      script.onerror = fail;
      if (name === 'search') script.onload = () => {
        if (failed || typeof readyPromise === 'undefined') return fail();
        listeners.abort();
        // The app already waits for its index when handling a submitted query.
        if (pending && pending !== field) pending.click();
        readyPromise.finally(() => {
          message.hidden = true;
          if (pending === field && document.activeElement === field && !field.value) field.click();
        });
      };
      document.head.append(script);
    }
  }

  function queue(button) {
    if (failed) return;
    pending = button;
    message.textContent = 'Loading the search index…';
    message.hidden = false;
    start();
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    queue(document.getElementById('go'));
  }, options);
  document.addEventListener('click', event => {
    const button = event.target.closest(controls);
    if (!button) return;
    if (button.dataset.query) {
      field.value = button.dataset.query;
      clear.hidden = false;
    }
    queue(button);
  }, options);
  function edit() {
    pending = null;
    clear.hidden = !field.value;
    if (!failed) message.hidden = true;
    start();
  }
  field.addEventListener('input', edit, options);
  field.addEventListener('pointerdown', start, options);
  field.addEventListener('click', () => {
    if (!pending) pending = field;
    start();
  }, options);
  clear.addEventListener('click', () => {
    field.value = '';
    edit();
    field.focus();
  }, options);
  document.addEventListener('keydown', event => {
    if (event.isComposing) return;
    const shortcut = event.key === '/' && !event.altKey && !event.ctrlKey && !event.metaKey &&
      (event.target !== field || !field.value);
    if (shortcut || ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k')) {
      event.preventDefault();
      field.focus();
      field.select();
      queue(field);
    } else if (event.target === field && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
      queue(field);
    }
  }, options);
  window.addEventListener('hashchange', start, options);
  if (location.hash.length > 1 || new URLSearchParams(location.search).has('library') || field.value) {
    queue(null);
  } else if (!matchMedia('(pointer:coarse)').matches) {
    field.focus({preventScroll:true});
  }
})();

// Bridge the existing interactive search to the public catalog without loading
// any extra shards. Dataset IDs mirror discovery_datasets._record exactly.
(() => {
  const results = document.getElementById('results');
  const detail = document.getElementById('detail');
  if (!results || !detail) return;
  async function identity(kind, raw) {
    if (kind === 's') return /^[a-zA-Z0-9][\w.:-]{0,199}$/.test(raw) ? 'api:' + raw : '';
    const split = raw.indexOf(':');
    if (split < 1 || !window.crypto?.subtle) return '';
    const pair = raw.slice(0,split) + '\0' + raw.slice(split+1);
    const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pair));
    return 'dataset:' + Array.from(new Uint8Array(bytes,0,12), b=>b.toString(16).padStart(2,'0')).join('');
  }
  async function attach(container, kind, raw, title) {
    if (!container || !raw || container.dataset.catalogActions === raw) return;
    container.dataset.catalogActions = raw;
    const key = await identity(kind, raw);
    if (!key || !container.isConnected || container.dataset.catalogActions !== raw) return;
    const nav = document.createElement('span');
    nav.className = 'source-actions';
    const add = (name, href) => {
      const link = document.createElement('a');
      link.textContent = name;
      link.setAttribute('aria-label', name + ' ' + title);
      link.href = href;
      nav.append(link);
    };
    const query = new URLSearchParams(location.hash.slice(1)).get('q')?.trim();
    const search = query && query.length <= 120 ? '&q=' + encodeURIComponent(query) : '';
    add('Compare', '/directory/guides#build=' + key + search);
    add('Cite', '/record/' + key.replace(':','/') + '#cite');
    container.append(nav);
  }
  function cards() {
    for (const foot of results.querySelectorAll('.rc-foot:not([data-catalog-actions])')) {
      const card = foot.closest('[data-listing]');
      const kind = card?.querySelector('.rc-next')?.id.match(/^hit-([sd])\d+$/)?.[1];
      if (kind) attach(foot, kind, card.dataset.listing, card.querySelector('h2').textContent);
    }
  }
  function opened() {
    const heading = detail.querySelector('h1');
    if (!heading || detail.hidden || detail.querySelector('.archiveNote') || typeof view === 'undefined') return;
    const row = view?.r;
    if (!row || !detail.querySelector('.above [data-act="back"]')) return;
    const dataset = row.family === 'dataset';
    attach(detail.querySelector('.above'), dataset ? 'd' : 's',
      dataset ? row.key+':'+row.code : row.service_id, heading.textContent);
  }
  new MutationObserver(cards).observe(results, {childList:true, subtree:true});
  new MutationObserver(opened).observe(detail, {childList:true, subtree:true});
})();
