// Google Analytics is configured by the Google-provided container. No second
// config command: it owns the first page_view. History tracking is off in GA4.
(() => {
  'use strict';
  if (!['commonindices.com', 'www.commonindices.com'].includes(location.hostname) ||
      navigator.globalPrivacyControl || navigator.doNotTrack === '1' || window.ciTagLoaded) return;
  const path = location.pathname;
  if (/^\/(admin|requests|auth|api)(\/|$)/.test(path) ||
      (path.startsWith('/contribute') && !/^\/contribute\/(listings|listing\/\d+|terms)\/?$/.test(path))) return;
  window.ciTagLoaded = true;
  const listing = document.currentScript.dataset;
  const stream = 'G-5707BGEL82';
  const root = 'https://commonindices.com';
  window.dataLayer = window.dataLayer || [];
  function gtag(){ window.dataLayer.push(arguments); }
  window.gtag = gtag;
  // No advertising, personalization or cross-product matching. Respect the
  // browser's privacy preferences before loading any Google code.
  gtag('consent','default',{ad_storage:'denied', ad_user_data:'denied', ad_personalization:'denied'});
  gtag('consent','default',{analytics_storage:'denied',region:[
    'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IS','IE','IT','LV',
    'LI','LT','LU','MT','NL','NO','PL','PT','RO','SK','SI','ES','SE','GB','CH'
  ]});
  gtag('set',{allow_google_signals:false,allow_ad_personalization_signals:false});
  const clean = (text, max=100) => Array.from(String(text || '').replace(/\s+/g,' ').trim()).slice(0,max).join('');
  function resource({kind,id,name}) {
    if (!['api','dataset'].includes(kind) || !id || !name) return {};
    const publicName = clean(name).replace(/https?:\/\/\S+|\S+@\S+/gi,'').trim();
    return {resource_type:kind,resource_id:clean(id),resource_name:publicName || clean(id)};
  }
  // One pageview per public screen, including navigation without a reload.
  function publicVisit() {
    // The client can attach document.referrer outside beforeSend. Skip unsafe
    // referrals and private query inputs (also present in same-origin headers).
    if (document.referrer) {
      const from = new URL(document.referrer);
      if (from.host !== location.host && (from.search || from.hash || from.username || from.password)) return false;
    }
    for (const key of new URLSearchParams(location.search).keys()) {
      if (!/^(library|utm_(source|medium|campaign|content|term|id)|gclid|fbclid|ref)$/i.test(key)) return false;
    }
    return true;
  }
  function redact(event) {
    if (event.type !== 'pageview' || !publicVisit()) return null;
    const url = new URL(event.url);
    if (url.origin !== location.origin) return null;
    return {...event, url:url.origin + url.pathname};
  }
  function loadSpeedInsights() {
    const src = '/_vercel/speed-insights/script.js';
    // These are document loads. Hash-based search is part of the homepage.
    const route = path.replace(/^\/record\/(api|dataset)\/[A-Za-z0-9][\w.:-]{0,199}\/?$/, '/record/$1/[id]');
    if (!['/', '/index.html', '/record/api/[id]', '/record/dataset/[id]'].includes(route) ||
        location.search || !publicVisit() || window.si || window.sil || window.siq ||
        document.querySelector(`script[src="${src}"]`)) return;
    const tag = document.createElement('script');
    tag.src = src;
    tag.async = true;
    tag.fetchPriority = 'low';
    tag.referrerPolicy = 'no-referrer';
    tag.setAttribute('data-route', route);
    tag.setAttribute('data-soft-navs', 'false');
    // Also reject queries when sending. A same-origin Referer may include them.
    window.siq = [['beforeSend', event => {
      const url = new URL(event.url);
      if (event.type !== 'vital' || location.search || url.search ||
          url.origin !== location.origin || url.pathname !== path) return null;
      return {...event, url:url.origin + path};
    }]];
    document.head.append(tag);
  }
  loadSpeedInsights();
  let enabled = false;
  function vercel(command, value) {
    if (enabled) {
      try { window.va(command, value); } catch { enabled = false; }
    }
  }
  function loadVercel() {
    if (window.va || window.vai || window.vaq || !publicVisit() ||
        document.querySelector('script[src*="/_vercel/insights/"]')) return;
    const tag = document.createElement('script');
    tag.src = '/_vercel/insights/script.js';
    tag.setAttribute('data-disable-auto-track','1');
    tag.async = true;
    tag.fetchPriority = 'low';
    tag.referrerPolicy = 'no-referrer';
    const queue = window.vaq = [];
    window.va = function() { if (queue.length < 100) queue.push(arguments); };
    enabled = true;
    vercel('beforeSend', redact);
    tag.onerror = () => { enabled = false; queue.length = 0; };
    document.head.append(tag);
  }
  let measuredKey;
  function measurePage(route, key = route) {
    if (key === measuredKey) return;
    if (measuredKey === undefined) {
      try { loadVercel(); } catch { enabled = false; }
    }
    measuredKey = key;
    const pattern = route.replace(/^\/record\/(api|dataset)\/[^/]+\/?$/, '/record/$1/[id]')
                         .replace(/^\/contribute\/listing\/\d+\/?$/, '/contribute/listing/[id]');
    vercel('pageview', {path:route, route:pattern});
  }
  let current, lastKey, since = null;
  const send = (name, extra={}) => {
    if (current) gtag('event',name,{send_to:stream,...current,...extra});
  };
  function flush() {
    if (since === null) return;
    const active_ms = Math.round(performance.now() - since);
    since = null;
    if (active_ms > 0) send('page_engagement',{active_ms});
  }
  function start() {
    if (since === null && current && !document.hidden && document.hasFocus()) since = performance.now();
  }
  function referrer() {
    try { return new URL(document.referrer).origin + '/'; } catch { return ''; }
  }
  function show(page) {
    const res = resource(page);
    let route = path, title = res.resource_name || clean(document.title, 240);
    let key = page.type;
    switch(page.type) {
      case 'detail':
        if (!['api','dataset'].includes(page.kind) || !/^[A-Za-z0-9][\w.:-]{0,199}$/.test(page.id)) return;
        route = '/record/' + page.kind + '/' + page.id;
        title = res.resource_name || 'Catalog record';
        key = route;
        break;
      case 'search': {
        const tab = ['apis','datasets','countries','explore'].includes(page.tab) ? page.tab : 'all';
        route = '/search/' + tab;
        title = 'Search · ' + tab;
        // Compare locally only. Never send the search, URL fragment or inputs.
        key = route + location.hash;
        break;
      }
      case 'home': route = '/'; title = 'Common Indices'; break;
      case 'library': route = '/library'; title = 'Library'; break;
      case 'unavailable': route = '/unavailable'; title = 'Unavailable listing'; break;
    }
    measurePage(route, key);
    if (key === lastKey) return;
    lastKey = key;
    flush();
    const first = !current;
    current = {page_type:page.type,page_title:title,page_location:root+route,
      page_referrer:first ? referrer() : current.page_location,
      resource_type:'',resource_id:'',resource_name:'',...res};
    gtag('set',{...current});
    if (first) {
      gtag('js', new Date());
      const tag = document.createElement('script');
      tag.async = true;
      tag.referrerPolicy = 'no-referrer';
      tag.src = 'https://www.googletagmanager.com/gtm.js?id=GTM-M9K4DXBQ';
      document.head.append(tag);
    } else {
      send('page_view');
    }
    if (res.resource_id) send('view_resource');
    if (page.type === 'search') send('catalog_search');
    start();
  }
  document.addEventListener('visibilitychange',()=>document.hidden ? flush() : start());
  window.addEventListener('blur',flush);
  window.addEventListener('focus',start);
  window.addEventListener('pagehide',flush);
  window.addEventListener('pageshow',start);
  document.addEventListener('ci:page',e=>show(e.detail));
  document.addEventListener('ci:citation-copied',()=>send('copy_citation'));
  if (path === '/' || path === '/index.html') {
    document.dispatchEvent(new CustomEvent('ci:ready'));
    const initial = new URLSearchParams(location.hash.slice(1));
    if (!current && !['s','d'].includes(initial.get('view'))) {
      show(initial.has('q') || initial.has('tab') ? {type:'search',tab:initial.get('tab')} : {type:'home'});
    }
  } else {
    const section = path.split('/')[1];
    show({type:listing.kind ? 'record' : section==='directory' && path.startsWith('/directory/guides') ?
      'comparison' : section, ...listing});
  }

  function cardData(node) {
    const card = node.closest('.rc-card');
    const cite = card?.querySelector('.source-actions a[href^="/record/"]');
    if (!cite) return {};
    const [, ,kind,id] = cite.pathname.split('/');
    return resource({kind,id,name:card.querySelector('h2')?.textContent});
  }
  document.addEventListener('click',e=>{
    const el = e.target.closest?.('a,button,summary,[data-act]');
    if (!el || el.closest('.credit,#account,#reportPanel,form:not(#searchForm)')) return;
    const data = cardData(el);
    const href = el.getAttribute('href') || '';
    const external = /^https?:\/\//i.test(href) && el.origin !== location.origin;
    if (external && el.matches('a[data-ci-action="open_original_source"]')) send('open_original_source',data);
    if (el.matches('[data-act^="open:"]')) send('select_resource',data);
    else if (el.matches('summary.ci-cite') || /^\/record\/.*#cite$/.test(href)) send('open_citation',data);
    else if (href.startsWith('/directory/guides#build=')) send('compare_resource',data);
    else if (el.matches('a[download]')) send('download_click',data);
    else if (/^\/(api\/v[12]\/|metadata\/)/.test(href)) send('open_metadata',data);
    else if (el.matches('.actions .primary') && href.includes('#')) send('open_interactive',data);
    else if (external) send('source_click',data);
    else if (el.matches('[data-act="try"],[data-act^="removeFacet:"]')) send('filter_change');
  },true);

  // Only read status flags, never the request, response, clipboard or URL.
  const detail = document.getElementById('detail');
  const results = document.getElementById('results');
  // The tabbed detail layout exposes a public ID through its metadata link.
  if (detail && (path === '/' || path === '/index.html')) {
    function measureTabbedDetail() {
      if (detail.hidden || !detail.classList.contains('ciIntake')) return;
      const link = detail.querySelector('a[data-ci-action="download_metadata"]');
      const match = /^\/intake\/([A-Za-z0-9][\w.:-]{0,199})\.json$/.exec(link?.getAttribute('href'));
      const view = new URLSearchParams(location.hash.slice(1)).get('view');
      const title = detail.querySelector('h1');
      if (match && title && (view === 's' || view === 'd')) {
        show({type:'detail', kind:view === 's' ? 'api' : 'dataset', id:match[1], name:title.textContent});
      }
    }
    new MutationObserver(measureTabbedDetail).observe(detail, {
      childList:true, attributes:true, attributeFilter:['hidden']
    });
    measureTabbedDetail();
  }
  const waiting = new WeakSet();
  if (detail) new MutationObserver(mutations=>{
    for (const {target} of mutations) {
      if (!target.isConnected || detail.hidden || !target.matches) continue;
      if (target.matches('#trialStatus,.directStatus,.sgBar [role="status"]')) {
        if (/^(Custom inputs\. )?(Waiting for |Loading preview)/.test(target.textContent)) {
          if (!waiting.has(target)) send('api_request_start');
          waiting.add(target);
        } else if (waiting.delete(target)) {
          const status = target.dataset.signal;
          if (status === 'get') send('api_request_success');
          else if (status === 'del') send('api_request_error');
          else if (/cancelled/i.test(target.textContent)) send('api_request_cancel');
        }
      } else if (target.closest('button:not([data-ci-action="copy_citation"])') && target.textContent === 'Copied') send('copy_example');
    }
  }).observe(detail,{subtree:true,childList:true});
  if (results) new MutationObserver(mutations=>{
    for (const {target} of mutations) {
      if (target.matches('.rc-transfer[data-copied]')) send('copy_endpoint',cardData(target));
    }
  }).observe(results,{subtree:true,attributes:true,attributeFilter:['data-copied']});
})();
