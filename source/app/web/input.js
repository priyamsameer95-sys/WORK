const el = (id) => document.getElementById(id);
const q = el('q'),
  form = el('searchForm'),
  panel = el('suggest'),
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
let selected = -1,
  suggestions = [],
  timer,
  announcer,
  ime = false,
  active = '',
  current,
  consented = false,
  locked = false;
function say(str) {
  clearTimeout(announcer);
  announcer = setTimeout(() => (el('announce').textContent = str), 150);
}
function placeholder() {
  q.placeholder =
    innerWidth < 380
      ? 'Search APIs'
      : innerWidth < 640
        ? 'Search by topic or API'
        : 'Search by name, topic, or what you want to build';
}
placeholder();
function adjustHeight() {
  if (panel.hidden) return;
  const h = window.visualViewport?.height || innerHeight,
    top = window.visualViewport?.offsetTop || 0;
  const space = h + top - panel.getBoundingClientRect().top - 12;
  panel.style.maxHeight = Math.max(92, Math.min(space, 360)) + 'px';
}
window.addEventListener('resize', () => {
  placeholder();
  adjustHeight();
});
window.visualViewport?.addEventListener('resize', adjustHeight);
function closeList() {
  clearTimeout(timer);
  suggestions = [];
  selected = -1;
  panel.hidden = true;
  panel.innerHTML = '';
  box.classList.remove('open');
  q.setAttribute('aria-expanded', 'false');
  q.removeAttribute('aria-activedescendant');
}
function addSuggestion(label, d, opts) {
  const s = normalize(label);
  if (!s || s === normalize(q.value) || opts.some((v) => normalize(v.label) === s)) return;
  opts.push({ label, d });
}
function showSuggestions() {
  if (!ready) return;
  const typed = q.value.trim(),
    n = normalize(typed);
  closeList();
  if (!n || ime || document.activeElement !== q) return;
  const hits = lookup(typed, true),
    opts = [],
    recommended = [];
  if (hits.correction) addSuggestion(hits.correction, null, recommended);
  if (!hits.rules.length) {
    for (const [str, text] of prompts) {
      if (text !== n && text.startsWith(n) && lookup(str).items.length)
        addSuggestion(str, null, recommended);
      if (recommended.length >= 2) break;
    }
  } else if (hits.items.length && !hits.correction && n.length > 4) {
    for (const [str, text] of prompts) {
      if (text.startsWith(n) && lookup(str).items.length) addSuggestion(str, null, recommended);
      if (recommended.length === 1) break;
    }
  }
  for (const s of recommended) addSuggestion(s.label, null, opts);
  for (const d of hits.items) {
    if (opts.length >= 5) break;
    if (
      (n.length < 2 || (!hits.tokens.length && !hits.rules.length)) &&
      !normalize(d.n).startsWith(n)
    )
      continue;
    addSuggestion(d.n, d, opts);
  }
  if (!opts.length) return;
  suggestions = opts;
  const leading = (label) =>
    normalize(label).startsWith(n)
      ? esc(label.slice(0, typed.length)) + '<b>' + esc(label.slice(typed.length)) + '</b>'
      : esc(label);
  panel.innerHTML = opts
    .map(
      ({ label, d }, i) =>
        '<div role="option" aria-selected="false" class="' +
        (d ? 'service' : 'query') +
        '" id="sug' +
        i +
        '" data-choice="' +
        i +
        '">' +
        svg(d ? 'source' : 'search') +
        '<span class="phrase">' +
        leading(label) +
        '</span>' +
        (d ? '<span class="sourceHint">' + esc(d.host) + '</span>' : svg('up')) +
        '</div>',
    )
    .join('');
  panel.hidden = false;
  box.classList.add('open');
  panel.scrollTop = 0;
  q.setAttribute('aria-expanded', 'true');
  adjustHeight();
  say(opts.length + ' suggestions. Use the arrow keys to choose or press Enter to search.');
}
function choose(i) {
  const s = suggestions[i];
  if (!s) return;
  if (s.d) {
    const term = q.value.trim();
    search(term, false);
    openPage('s', s.d.i);
  } else search(s.label);
}
function setOption(i) {
  selected = i;
  [...panel.children].forEach((node, index) => node.setAttribute('aria-selected', index === i));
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
  closeList();
  clear.hidden = !q.value;
  if (!q.value.trim()) {
    if (active || !detail.hidden) {
      reset(true);
    }
    return;
  }
  if (!ime) timer = setTimeout(showSuggestions, 65);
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
q.addEventListener('keydown', (e) => {
  if (e.isComposing || ime) return;
  if (e.key === 'Escape') {
    e.preventDefault();
    if (panel.hidden && active && active !== q.value) {
      q.value = active;
      clear.hidden = false;
    } else closeList();
    return;
  }
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    if (panel.hidden) showSuggestions();
    if (!suggestions.length) return;
    if (e.key === 'ArrowDown') setOption(selected === suggestions.length - 1 ? -1 : selected + 1);
    else setOption(selected === -1 ? suggestions.length - 1 : selected - 1);
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (selected >= 0) choose(selected);
    else search(q.value);
  } else if (['Tab', 'ArrowLeft', 'ArrowRight', 'End', 'Home'].includes(e.key)) closeList();
});
form.addEventListener('submit', (e) => {
  e.preventDefault();
  if (!ime) search(q.value);
});
q.addEventListener('blur', () => {
  if (!locked) closeList();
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
    q.focus();
    q.select();
  }
});
clear.addEventListener('click', () => reset(true));
