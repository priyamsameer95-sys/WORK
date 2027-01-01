/* Run with node --test test_ci_analytics.cjs. No network or real visitors. */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');
const source = readFileSync(join(__dirname, 'ci-analytics.js'), 'utf8');

const api = { kind: 'api', id: 'weather-api', name: 'Weather API' };
const dataset = { kind: 'dataset', id: 'abc123456789012345678901', name: 'District rainfall' };

function simulate(path = '/', data = {}, origin = 'https://commonindices.com', hash = '', options = {}) {
  let now = 1000;
  const location = new URL(path + (options.query ?? '?token=PRIVATE_KEY') + hash, origin);
  const attached = [];
  const append = element => attached.push(element);
  const script = { dataset: data, parentNode: { insertBefore: append } };
  const doc = Object.assign(new EventTarget(), {
    location, currentScript: script, readyState: 'interactive',
    title: data.name || 'Common Indices', referrer: options.referrer ?? 'https://example.org/?q=PRIVATE_REFERRER',
    visibilityState: 'visible', hidden: false, hasFocus: () => true,
    head: { append, appendChild: append }, body: { append, appendChild: append },
    getElementsByTagName: name => name === 'script' ? [script] : [],
    querySelector: () => null, querySelectorAll: () => [], getElementById: id => id === 'detail' ? options.detail : null,
    createElement: () => ({setAttribute(key, value) { this[key] = value; }})
  });
  const win = Object.assign(new EventTarget(), {
    document: doc, location, URL, URLSearchParams, Event, CustomEvent, navigator: options.navigator || {},
    performance: { now: () => now }, Date: class extends Date {static now() { return now; }},
    setTimeout, clearTimeout, console,
    MutationObserver: class {
      constructor(callback) { this.callback = callback; }
      observe(element, config) {
        if (config.attributeFilter?.includes('hidden')) element.changed = this.callback;
      }
      disconnect() {}
    }
  });
  win.window = win.self = win;
  win.addEventListener = win.addEventListener.bind(win);
  win.gtag = function () { (win.dataLayer ||= []).push(arguments); };
  vm.runInNewContext(source, win, {filename: 'ci-analytics.js'});
  doc.currentScript = null;
  doc.dispatchEvent(new Event('DOMContentLoaded'));
  const commands = () => Array.from(win.dataLayer || [], row => Array.from(row));
  return {
    attached, commands, win,
    vercel: command => Array.from(win.vaq || []).filter(row => row[0] === command).map(row => row[1]),
    events: name => commands().filter(([cmd, event]) => cmd === 'event' && event === name).map(row => row[2]),
    clickLink(href, originalSource = false) {
      const link = {
        origin: new URL(href, location.origin).origin,
        getAttribute: () => href,
        matches: selector => originalSource && selector === 'a[data-ci-action="open_original_source"]',
        closest: selector => selector.startsWith('a,') ? link : null
      };
      const event = new Event('click');
      Object.defineProperty(event, 'target', {value:link});
      doc.dispatchEvent(event);
    },
    copiedCitation() { doc.dispatchEvent(new Event('ci:citation-copied')); },
    navigate(detail) {
      doc.title = detail.name || 'PRIVATE_QUERY · Common Indices';
      doc.dispatchEvent(new CustomEvent('ci:page', {detail}));
    },
    tick(ms) { now += ms; },
    hide(hidden) {
      doc.hidden = hidden;
      doc.visibilityState = hidden ? 'hidden' : 'visible';
      doc.dispatchEvent(new Event('visibilitychange'));
    },
    leave() { win.dispatchEvent(new Event('pagehide')); }
  };
}

test('production boots once with a named resource and clean URL', () => {
  const page = simulate('/record/api/' + api.id, api, undefined, '#q=PRIVATE_QUERY');
  const commands = page.commands();
  const boot = commands.findIndex(([cmd]) => cmd === 'js');
  assert.equal(commands.filter(([cmd]) => cmd === 'js').length, 1);
  const initial = commands.slice(0, boot).find(([cmd, params]) => cmd === 'set' && params.page_location);
  assert.ok(initial, 'set sanitized page context before automatic first page view');
  assert.equal(new URL(initial[1].page_location).pathname, '/record/api/' + api.id);
  assert.equal(page.events('page_view').length, 0, 'avoid duplicating the automatic first view');
  assert.equal(page.events('view_resource').length, 1);
  const view = page.events('view_resource')[0];
  assert.equal(view.resource_type, api.kind);
  assert.equal(view.resource_id, api.id);
  assert.equal(view.resource_name, api.name);
  assert.doesNotMatch(JSON.stringify(commands), /PRIVATE_/);
});

test('search and detail navigation deduplicate renders and reset resource fields', () => {
  const page = simulate();
  page.navigate({type: 'search'});
  page.navigate({type: 'detail', ...api});
  page.navigate({type: 'detail', ...api});
  page.navigate({type: 'detail', ...dataset});
  page.navigate({type: 'home'});
  assert.deepEqual(page.events('view_resource').map(e => e.resource_name), [api.name, dataset.name]);
  const views = page.events('page_view');
  assert.equal(views.length, 4);
  assert.equal(views[1].resource_id, api.id);
  assert.equal(views[2].resource_id, dataset.id);
  assert.equal(views[2].resource_type, 'dataset');
  assert.ok(!views[3].resource_name && !views[3].resource_id && !views[3].resource_type);
  assert.doesNotMatch(JSON.stringify(page.commands()), /PRIVATE_/);
});

test('engagement follows the departing page, excludes hidden time and avoids double flush', () => {
  const page = simulate('/record/api/' + api.id, api, undefined, '#q=PRIVATE_QUERY');
  page.tick(2200);
  page.navigate({type: 'detail', ...dataset});
  page.tick(3400);
  page.hide(true);
  page.tick(30000);
  page.hide(false);
  page.tick(1600);
  page.hide(true);
  page.leave();
  assert.deepEqual(page.events('page_engagement').map(e => [e.resource_id, e.active_ms]),
    [[api.id, 2200], [dataset.id, 3400], [dataset.id, 1600]]);
});

test('preview host does not load a production tag or send traffic', () => {
  const page = simulate('/', {}, 'https://work-preview.vercel.app');
  page.navigate({type: 'detail', ...api});
  page.tick(2000);
  page.hide(true);
  assert.equal(page.attached.length, 0);
  assert.equal(page.commands().length, 0);
});

test('direct search arrivals never send a query or a second initial view', () => {
  const page = simulate('/', {}, undefined, '#q=PRIVATE_QUERY&tab=apis');
  page.navigate({type:'search', tab:'apis'});
  assert.equal(page.events('catalog_search').length, 1);
  assert.equal(page.events('page_view').length, 0);
  assert.doesNotMatch(JSON.stringify(page.commands()), /PRIVATE_/);
});

test('a deep link boots only after the canonical record resolves', () => {
  const page = simulate('/', {}, undefined, '#q=PRIVATE_QUERY&view=d&id=0');
  assert.equal(page.attached.length, 0);
  page.navigate({type:'detail', ...dataset});
  assert.equal(page.attached.length, 1);
  assert.equal(page.events('view_resource')[0].resource_name, dataset.name);
  assert.equal(page.events('page_view').length, 0);
});

test('private forms and administrative routes are excluded', () => {
  for (const path of ['/admin', '/requests', '/contribute/mine', '/contribute/notice','/api/auth']) {
    assert.equal(simulate(path).commands().length, 0);
  }
});


function publicPage(path = '/', data = {}, hash = '', options = {}) {
  return simulate(path, data, options.origin, hash, {query:'', referrer:'https://example.org/', ...options});
}

test('Vercel uses one manual view for each screen including history navigation', () => {
  const page = publicPage();
  const scripts = page.attached.filter(tag => tag.src === '/_vercel/insights/script.js');
  assert.equal(scripts.length, 1);
  assert.equal(scripts[0]['data-disable-auto-track'], '1');
  assert.equal(scripts[0].referrerPolicy, 'no-referrer');
  assert.equal(page.win.vaq[0][0], 'beforeSend');
  page.navigate({type:'home'});
  page.navigate({type:'search', tab:'apis'});
  page.navigate({type:'search', tab:'apis'});
  page.navigate({type:'detail', ...api});
  page.navigate({type:'detail', ...api});
  page.navigate({type:'search', tab:'apis'});
  const views = page.vercel('pageview');
  assert.deepEqual(views.map(v => v.path), ['/','/search/apis','/record/api/weather-api','/search/apis']);
  assert.equal(views[2].route, '/record/api/[id]');
  assert.equal(page.events('page_view').length, 3);
  page.tick(1000);
  page.hide(true);
  assert.equal(page.vercel('event').length, 0);
  assert.doesNotMatch(JSON.stringify(page.win.vaq), /PRIVATE_|Weather API/);
});

test('direct search and resolved deep links exclude queries, fragments and titles', () => {
  const page = publicPage('/', {}, '#q=PRIVATE_QUERY&tab=datasets', {query:'?utm_source=example'});
  page.navigate({type:'search', tab:'datasets'});
  assert.deepEqual(page.vercel('pageview').map(v => v.path), ['/search/datasets']);
  const [redact] = page.vercel('beforeSend');
  const event = redact({type:'pageview',url:'https://commonindices.com/search/datasets?token=PRIVATE_KEY#q=PRIVATE_QUERY'});
  assert.equal(event.url, 'https://commonindices.com/search/datasets');
  assert.doesNotMatch(JSON.stringify(event), /PRIVATE_/);
  assert.equal(redact({type:'event',url:page.win.location.href,payload:{name:'PRIVATE_NAME'}}), null);
  assert.equal(redact({type:'pageview',url:'https://example.com/'}), null);
  const detail = publicPage('/', {}, '#view=d&q=PRIVATE_QUERY&id=0');
  assert.deepEqual(detail.attached.map(tag=>tag.src), ['/_vercel/speed-insights/script.js']);
  detail.navigate({type:'detail', ...dataset});
  assert.deepEqual(detail.vercel('pageview').map(v => v.path), ['/record/dataset/' + dataset.id]);
  assert.doesNotMatch(JSON.stringify(detail.win.vaq), /PRIVATE_|rainfall/);
});

test('public sections opt in once, private traffic and privacy signals stay out', () => {
  for (const path of ['/directory/guides','/agents','/browse','/contribute/listings','/contribute/terms','/contribute/listing/42']) {
    assert.deepEqual(publicPage(path).vercel('pageview').map(v => v.path), [path]);
  }
  for (const path of ['/requests','/admin/dashboard','/auth','/contribute/notice','/contribute/mine','/api/v2/search']) {
    assert.equal(publicPage(path).attached.length, 0);
  }
  for (const options of [{origin:'https://work-preview.vercel.app'},{origin:'http://localhost:8000'},
    {navigator:{doNotTrack:'1'}},{navigator:{globalPrivacyControl:true}}]) {
    assert.equal(publicPage('/', {}, '', options).attached.length, 0);
  }
  for (const options of [{query:'?token=PRIVATE_KEY'},{query:'?q=PRIVATE_QUERY'},
    {referrer:'https://example.com/?q=PRIVATE_REFERRER'}]) {
    const page = publicPage('/', {}, '', options);
    assert.equal(page.win.vaq, undefined);
    assert.doesNotMatch(JSON.stringify(page.commands()), /PRIVATE_/);
  }
});

test('a blocked Vercel script never interrupts GA or accumulates a queue', () => {
  const page = publicPage();
  page.attached.find(t => t.src === '/_vercel/insights/script.js').onerror();
  page.navigate({type:'search'});
  assert.equal(page.win.vaq.length, 0);
  assert.equal(page.events('catalog_search').length, 1);
  assert.equal(page.events('page_view').length, 1);
});

test('Speed Insights observes public document loads with a redacted URL', () => {
  const page = publicPage('/', {}, '#q=PRIVATE_QUERY');
  const src = '/_vercel/speed-insights/script.js';
  const script = page.attached.find(tag => tag.src === src);
  assert.equal(script.referrerPolicy, 'no-referrer');
  assert.equal(script['data-soft-navs'], 'false');
  assert.equal(script['data-route'], '/');
  page.navigate({type:'detail', ...api});
  assert.equal(page.attached.filter(tag => tag.src === src).length, 1);
  const [[command, redact]] = page.win.siq;
  assert.equal(command, 'beforeSend');
  const vital = {type:'vital', url:page.win.location.href};
  assert.equal(redact(vital).url, 'https://commonindices.com/');
  assert.equal(redact({...vital, url:'https://commonindices.com/?token=PRIVATE_KEY'}), null);
  assert.equal(redact({...vital, url:'https://commonindices.com/admin'}), null);
  assert.equal(redact({...vital, url:'https://example.com/'}), null);
  page.win.location.search = '?q=PRIVATE_QUERY';
  assert.equal(redact(vital), null);
  const record = publicPage('/record/api/' + api.id, api);
  assert.equal(record.attached.find(tag => tag.src === src)['data-route'], '/record/api/[id]');
  assert.equal(publicPage('/requests').win.siq, undefined);
  assert.equal(publicPage('/', {}, '', {query:'?q=PRIVATE_QUERY'}).win.siq, undefined);
  assert.equal(publicPage('/', {}, '', {query:'?utm_source=example'}).win.siq, undefined);
  assert.equal(publicPage('/', {}, '', {referrer:'https://example.org/?token=PRIVATE_KEY'}).win.siq, undefined);
});

test('GA4 distinguishes original-source clicks from other links and receives no raw action data', () => {
  const page = publicPage('/record/api/' + api.id, api, '#q=PRIVATE_QUERY');
  page.clickLink('https://catalog.example/original?secret=PRIVATE_SOURCE', true);
  page.clickLink('https://catalog.example/docs?secret=PRIVATE_DOCS');
  page.clickLink('/metadata/record.json', true);
  page.copiedCitation();
  // A designated provider handoff counts once, separately from other links.
  assert.equal(page.events('source_click').length, 1);
  assert.equal(page.events('open_metadata').length, 1);
  assert.equal(page.events('open_original_source').length, 1);
  assert.equal(page.events('copy_citation').length, 1);
  assert.equal(page.events('copy_citation')[0].resource_id, api.id);
  assert.doesNotMatch(JSON.stringify(page.commands()), /PRIVATE_|catalog\.example/);
  const optedOut = publicPage('/record/api/' + api.id, api, '', {navigator:{globalPrivacyControl:true}});
  optedOut.clickLink('https://catalog.example/original', true);
  optedOut.copiedCitation();
  assert.equal(optedOut.commands().length, 0);
});


test('tabbed detail counts only a rendered public record and restores search once', () => {
  let href = '/intake/weather-api.json';
  const detail = {
    hidden:true, classList:{contains: name => name === 'ciIntake'},
    querySelector: selector => selector === 'h1' ? {textContent:'Tabbed record'} : {getAttribute: () => href}
  };
  const page = publicPage('/', {}, '#q=PRIVATE_QUERY', {detail});
  page.win.location.hash = '#q=PRIVATE_QUERY&view=s&id=4';
  detail.hidden = false;
  detail.changed();
  detail.changed();
  detail.hidden = true;
  detail.changed();
  page.win.location.hash = '#q=PRIVATE_QUERY';
  page.navigate({type:'search'});
  page.navigate({type:'search'});
  assert.deepEqual(page.vercel('pageview').map(e => e.path),
    ['/search/all','/record/api/weather-api','/search/all']);
  assert.equal(page.events('view_resource').length, 1);
  assert.deepEqual(page.events('page_view').map(e => e.page_location),
    ['https://commonindices.com/record/api/weather-api', 'https://commonindices.com/search/all']);
  assert.equal(page.events('view_resource')[0].resource_id, 'weather-api');
  assert.doesNotMatch(JSON.stringify(page.commands()), /PRIVATE_|id=4/);
  assert.doesNotMatch(JSON.stringify(page.win.vaq), /PRIVATE_|id=4/);
  detail.hidden = false;
  href = '/intake/PRIVATE_INPUT.json?token=PRIVATE_KEY';
  const direct = publicPage('/', {}, '#view=d&id=7', {detail});
  assert.equal(direct.vercel('pageview').length, 0);
  href = '/intake/abc123.json';
  detail.changed();
  assert.deepEqual(direct.vercel('pageview').map(e => e.path), ['/record/dataset/abc123']);
  assert.equal(direct.events('view_resource')[0].resource_id, 'abc123');
  assert.equal(direct.events('page_view').length, 0, 'the Google tag owns the first page view');
  detail.changed();
  assert.equal(direct.events('view_resource').length, 1);
  direct.clickLink('https://catalog.example/original', true);
  direct.copiedCitation();
  assert.equal(direct.events('copy_citation')[0].resource_id, 'abc123');
  assert.equal(direct.events('open_original_source')[0].resource_id, 'abc123');
  assert.equal(direct.attached.filter(tag => tag.src.includes('googletagmanager.com')).length, 1);
  assert.doesNotMatch(JSON.stringify(direct.commands()), /PRIVATE_|id=7/);
  assert.doesNotMatch(JSON.stringify(direct.win.vaq), /PRIVATE_|id=7/);
});
