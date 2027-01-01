/* Animate only the empty home search hint; never change the query itself. */
(() => {
  'use strict';
  const input = document.getElementById('q');
  if (!input) return;
  const initial = 'Search APIs and datasets';
  const examples = ['Search global population', 'Search academic APIs', 'Search climate data'];
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let timer = 0, example = 0, length = 0, erasing = false, interacting = false;
  function stop() {
    clearTimeout(timer);
    timer = 0;
    input.placeholder = initial;
  }
  function eligible() {
    return document.body.classList.contains('start') && !document.hidden && !motion.matches && !input.value && !interacting;
  }
  function tick() {
    if (!eligible()) { stop(); return; }
    const text = examples[example];
    length += erasing ? -1 : 1;
    input.placeholder = text.slice(0, Math.max(length, 0)) + '│';
    let delay = erasing ? 35 : 75;
    if (!erasing && length >= text.length) { erasing = true; delay = 2600; }
    else if (erasing && length <= 0) {
      erasing = false;
      example = (example + 1) % examples.length;
      delay = 500;
    }
    timer = setTimeout(tick, delay);
  }
  function start() {
    stop();
    length = 0;
    erasing = false;
    if (eligible()) timer = setTimeout(tick, 1800);
  }
  for (const event of ['focus', 'pointerdown', 'keydown', 'compositionstart', 'input']) {
    input.addEventListener(event, () => { interacting = true; stop(); });
  }
  input.addEventListener('blur', () => { interacting = false; start(); });
  document.addEventListener('visibilitychange', start);
  motion.addEventListener?.('change', start);
  new MutationObserver(start).observe(document.body, {attributes:true, attributeFilter:['class']});
  start();
})();
