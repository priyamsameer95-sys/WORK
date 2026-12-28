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
    if (el.matches('[data-act^="open:"]')) send('select_resource',data);
    else if (el.matches('summary.ci-cite') || /^\/record\/.*#cite$/.test(href)) send('open_citation',data);
    else if (href.startsWith('/directory/guides#build=')) send('compare_resource',data);
    else if (el.matches('a[download]')) send('download_click',data);
    else if (/^\/(api\/v[12]\/|metadata\/)/.test(href)) send('open_metadata',data);
    else if (el.matches('.actions .primary') && href.includes('#')) send('open_interactive',data);
    else if (/^https?:\/\//i.test(href) && el.origin !== location.origin) send('source_click',data);
    else if (el.matches('[data-act="try"],[data-act^="removeFacet:"]')) send('filter_change');
  },true);

  // Only read status flags, never the request, response, clipboard or URL.
  const detail = document.getElementById('detail');
  const results = document.getElementById('results');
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
      } else if (target.closest('button') && target.textContent === 'Copied') send('copy_example');
    }
  }).observe(detail,{subtree:true,childList:true});
  if (results) new MutationObserver(mutations=>{
    for (const {target} of mutations) {
      if (target.matches('.rc-transfer[data-copied]')) send('copy_endpoint',cardData(target));
    }
  }).observe(results,{subtree:true,attributes:true,attributeFilter:['data-copied']});
})();
