(() => {
  function clearView() {
    document.body.hidden = true;
    location.replace('/admin');
  }
  window.addEventListener('pagehide', e => {
    if (e.persisted) document.body.hidden = true;
  });
  window.addEventListener('pageshow', e => {
    if (e.persisted) location.reload();
  });
  window.addEventListener('storage', e => {
    if (e.key === 'ci.admin.signout') clearView();
  });
  const signal = document.querySelector('#signal');
  const title = document.title;
  const count = Number(signal?.dataset.count);
  document.title = (count ? '(' + count + ') ' : '') + title;
  let busy = false;
  async function check() {
    if (busy) return;
    busy = true;
    try {
      const response = await fetch('/admin/pulse', {cache: 'no-store', signal: AbortSignal.timeout(7000)});
      if (response.status === 403) {
        clearView();
        return;
      }
      if (!response.ok) throw Error();
      if (!signal) return;
      const {seq} = await response.json();
      if (String(seq) !== signal.dataset.seq) {
        location.reload();
        return;
      }
      signal.classList.remove('offline');
      signal.textContent = 'Watching for new requests · Updates every 4 seconds';
    } catch {
      if (!signal) return;
      signal.classList.add('offline');
      signal.textContent = 'Updates interrupted. Retrying in 4 seconds…';
    } finally {
      busy = false;
    }
  }
  setInterval(check, signal ? 4000 : 30000);
  window.addEventListener('focus', check);
  window.addEventListener('pageshow', check);
})();
