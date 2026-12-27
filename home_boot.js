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
