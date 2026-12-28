(() => {
  const signal = document.querySelector('#signal');
  const title = document.title;
  const count = Number(signal?.dataset.count);
  document.title = (count ? '(' + count + ') ' : '') + title;

  // Only inboxes showing the same revision can share a poll. No session
  // information, case data or counts leave this page.
  const group = signal && 'ci.admin.inbox.' + signal.dataset.seq;
  let peers;
  if (group && navigator.locks?.request && window.BroadcastChannel) {
    try {
      peers = new BroadcastChannel(group);
      peers.onmessage = ({data}) => {
        if (data === 'expired' || data === 'changed' || data === 'current') {
          apply(data);
          schedule();
        }
      };
    } catch { /* Storage partitioning can disable tab coordination. */ }
  }

  let timer, busy = false, stopped = false, lastCheck = -Infinity;
  function stop() {
    stopped = true;
    clearTimeout(timer);
    peers?.close();
  }
  function clearView() {
    stop();
    document.body.hidden = true;
    location.replace('/admin');
  }
  function schedule() {
    clearTimeout(timer);
    if (!stopped) timer = setTimeout(check, signal ? (document.hidden ? 60000 : 4000) : 30000);
  }
  function apply(state) {
    if (stopped) return;
    if (state === 'expired') return clearView();
    if (state === 'changed') {
      if (!document.hidden) {
        stop();
        location.reload();
        return;
      }
      // Avoid a full inbox reload in every background tab. Recheck on return.
      document.title = '(Updated) ' + title;
    }
    if (signal) {
      signal.classList.remove('offline');
      signal.textContent = 'Watching for new requests · Updates every 4 seconds';
    }
  }
  async function poll() {
    if (stopped) return;
    const response = await fetch('/admin/pulse', {cache: 'no-store', signal: AbortSignal.timeout(7000)});
    let state = 'current';
    if (response.status === 403) state = 'expired';
    else if (!response.ok) throw Error();
    else if (signal && String((await response.json()).seq) !== signal.dataset.seq) state = 'changed';
    if (stopped) return;
    try { peers?.postMessage(state); } catch { peers = undefined; }
    apply(state);
  }
  async function check() {
    if (busy || stopped) return;
    busy = true;
    lastCheck = performance.now();
    try {
      if (!peers) return await poll();
      // A hidden tab never owns a permanent lease. If the browser denies
      // access to locks, keep checking this tab's session independently.
      let acquired = false;
      try {
        await navigator.locks.request(group, {ifAvailable: true}, lock => {
          if (!lock) return;
          acquired = true;
          return poll();
        });
      } catch (error) {
        if (acquired) throw error;
        peers.close();
        peers = undefined;
        await poll();
      }
    } catch {
      if (!signal || stopped) return;
      signal.classList.add('offline');
      signal.textContent = 'Updates interrupted. Retrying automatically…';
    } finally {
      busy = false;
      schedule();
    }
  }
  function wake() {
    // Focus, visibilitychange and pageshow can arrive together.
    if (document.hidden || performance.now() - lastCheck < 250) schedule();
    else check();
  }
  window.addEventListener('pagehide', e => {
    stop();
    if (e.persisted) document.body.hidden = true;
  });
  window.addEventListener('pageshow', e => {
    if (e.persisted) location.reload();
    else wake();
  });
  window.addEventListener('storage', e => {
    if (e.key === 'ci.admin.signout') clearView();
  });
  window.addEventListener('focus', wake);
  document.addEventListener('visibilitychange', wake);
  schedule();
})();
