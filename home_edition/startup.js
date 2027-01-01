// Keep plain visits light. Both classic scripts share globals, so run them in order.
(() => {
  const assets = document.currentScript.dataset;
  const field = document.getElementById('q');
  const form = document.getElementById('searchForm');
  const clear = document.getElementById('clear');
  const message = document.getElementById('searchBoot');
  const controls = '.examples [data-query], .home-footer button, .home-nav button, .result-tools button';
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  let started = false, failed = false, pending = null;

  function fail() {
    failed = true;
    message.hidden = false;
    message.innerHTML = 'Search could not load. <a href="/">Reload</a> or <a href="/browse">browse the catalog</a>.';
  }

  function start() {
    if (started) return;
    started = true;
    if (typeof firstLoad !== 'undefined') firstLoad.start(field.value);
    for (const name of ['preview', 'search']) {
      const script = document.createElement('script');
      script.async = false;
      script.src = assets[name];
      script.onerror = fail;
      if (name === 'search') script.onload = () => {
        if (failed || typeof readyPromise === 'undefined') return fail();
        closeSuggestions();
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
    closeSuggestions();
    pending = button;
    message.textContent = field.value.trim() ? 'Searching the catalog…' : 'Loading the search index…';
    message.hidden = false;
    start();
  }

  // The cold homepage can suggest public topics and names with no catalog,
  // telemetry or provider requests on focus or input. Submit loads the index.
  const box = document.getElementById('box');
  const panel = document.getElementById('suggest');
  const live = document.getElementById('announce');
  const examples = Array.from(document.querySelectorAll('.examples [data-query]'), b => b.dataset.query);
  const catalog = JSON.parse(document.getElementById('ci-public-topics')?.textContent || '{}');
  const topics = [...new Set([...examples, ...Object.keys(catalog), 'groundwater levels in Rajasthan',
    'weather forecast', 'air quality', 'exchange rates', 'rainfall by district', 'education', 'population'])];
  const names = [...new Set(Object.values(catalog).flatMap(group => group.map(row => row[0])))];
  // A single static dictionary serves both the cold field and loaded client.
  // Index only five prefix characters and scan the tiny bucket at deeper levels.
  const fold=value=>value.normalize('NFKD').trim().toLowerCase();
  const root=new Map(), all=[], seen=new Set(), preferred=new Set(topics.map(fold));
  function add(name,kind){
    const key=fold(name), identity=kind+'\0'+key;
    if(!key || seen.has(identity))return;
    seen.add(identity);
    const row={name,key,kind};
    all.push(row);
    let node=root;
    for(const letter of key.slice(0,5)){
      if(!node.has(letter))node.set(letter,{next:new Map(),entries:[]});
      const child=node.get(letter);
      child.entries.push(row);
      node=child.next;
    }
  }
  // A bounded edit distance, including adjacent transpositions, for spelling
  // mistakes in the beginning of a suggestion. Never applies to short input.
  function typoDistance(a,b,limit){
    if(Math.abs(a.length-b.length)>limit)return limit+1;
    let prev2=null, prev=Array.from({length:b.length+1},(_,i)=>i);
    for(let i=1;i<=a.length;i++){
      const next=[i];let best=i;
      for(let j=1;j<=b.length;j++){
        let v=Math.min(next[j-1]+1,prev[j]+1,prev[j-1]+(a[i-1]===b[j-1]?0:1));
        if(i>1 && j>1 && a[i-1]===b[j-2] && a[i-2]===b[j-1])v=Math.min(v,prev2[j-2]+1);
        next.push(v);best=Math.min(best,v);
      }
      if(best>limit)return limit+1;
      prev2=prev;prev=next;
    }
    return prev[b.length];
  }
  globalThis.ciSuggest=raw=>{
    const query=fold(raw);
    if(!query)return [];
    let node=root, bucket;
    for(const letter of query.slice(0,5)){
      bucket=node.get(letter);
      if(!bucket){bucket=null;break;}
      node=bucket.next;
    }
    const matches=[];
    for(const row of bucket?.entries||[]){
      if(row.key!==query && row.key.startsWith(query))matches.push(row);
      if(matches.length===5)break;
    }
    // Preserve literal matches for non-Latin scripts without applying Latin
    // edit-distance rules. Prefixes still rank first; a single character alone
    // never triggers a broad substring scan.
    if(!/^[a-z0-9 ]+$/.test(query)){
      if([...query].length<2)return matches;
      for(const row of all){
        if(matches.length>=5)break;
        if(row.key!==query && !row.key.startsWith(query) && row.key.includes(query))matches.push(row);
      }
      return matches;
    }
    // Keep prefixes first; apply typo matching only once input is substantial.
    if(matches.length>=5 || query.length<4 || query.length>48)return matches;
    const limit=query.length>=7?2:1, fuzzy=[];
    for(const row of all){
      if(row.key===query || row.key.startsWith(query) || !/^[a-z0-9 ]/.test(row.key))continue;
      if(row.key[0]!==query[0] && row.key[1]!==query[0])continue;
      let score=limit+1;
      for(let n=Math.max(1,query.length-limit);n<=Math.min(row.key.length,query.length+limit);n++)
        score=Math.min(score,typoDistance(query,row.key.slice(0,n),limit));
      if(score>0 && score<=limit)fuzzy.push({row,score});
    }
    fuzzy.sort((a,b)=>a.score-b.score || Number(preferred.has(b.row.key))-Number(preferred.has(a.row.key)) ||
      a.row.key.length-b.row.key.length || a.row.key.localeCompare(b.row.key));
    return matches.concat(fuzzy.slice(0,5-matches.length).map(item=>item.row));
  };
  for(const name of topics)add(name,'Topic');
  for(const name of names)add(name,'Publisher');
  function loadSuggestions(){
    fetch('/autocomplete.json',{mode:'same-origin',credentials:'omit',redirect:'error',
      cache:'force-cache',priority:'low',referrerPolicy:'no-referrer'}).then(r=>r.ok?r.json():null).then(data=>{
      if(!Array.isArray(data?.publishers)||!Array.isArray(data?.topics))return;
      for(let i=0;i<5000;i++){
        for(const [name,kind] of [[data.publishers[i],'Publisher'],[data.topics[i],'Topic']])
          if(typeof name==='string'&&name.length<=100)add(name,kind);
      }
      if(!started&&field.value&&document.activeElement===field&&selected<0)suggest();
    }).catch(()=>{}); // The built-in topics still work offline.
  }
  if(globalThis.requestIdleCallback)globalThis.requestIdleCallback(loadSuggestions);else setTimeout(loadSuggestions,0);
  let selected = -1, items = [], delay;
  function closeSuggestions() {
    clearTimeout(delay);
    selected = -1;
    items = [];
    box.classList.remove('open');
    document.body.classList.remove('short-suggestions');
    panel.hidden = true;
    panel.replaceChildren();
    field.removeAttribute('aria-activedescendant');
    field.setAttribute('aria-expanded','false');
    live.textContent = '';
  }
  function sizeList() {
    if (panel.hidden) return;
    const height = window.visualViewport?.height || innerHeight;
    document.body.classList.toggle('short-suggestions', innerWidth <= 720 && height <= 500);
    const space = height + (window.visualViewport?.offsetTop || 0) - panel.getBoundingClientRect().top - 12;
    panel.style.maxHeight = Math.max(48,Math.min(space,360))+'px';
  }
  function suggest() {
    closeSuggestions();
    if (started || failed || document.activeElement !== field) return;
    const typed = field.value.trim().toLowerCase();
    const indexed=typed?globalThis.ciSuggest(typed):[];
    const pick=kind=>indexed.filter(r=>r.kind===kind).map(r=>r.name);
    const lines = typed ? [...new Set(pick('Topic'))].slice(0,3) : examples;
    const byName = typed.length > 1 ? [...new Set(pick('Publisher'))].filter(x=>!lines.includes(x)).slice(0,5-lines.length) : [];
    function group(label, values) {
      if (!values.length) return;
      const list=document.createElement('div');
      list.setAttribute('role','group');
      list.setAttribute('aria-label',label);
      const heading=document.createElement('div');
      heading.className='matchHeading';
      heading.textContent=label;
      heading.setAttribute('aria-hidden','true');
      list.append(heading);
      for(const value of values){
        const option=document.createElement('div');
        option.className='query';
        option.id='idleSuggestion'+items.length;
        option.dataset.idle=String(items.length);
        option.setAttribute('role','option');
        option.setAttribute('aria-selected','false');
        option.textContent=value;
        list.append(option);
        items.push(option);
      }
      panel.append(list);
    }
    group('Topics',lines);
    group('Publishers and names',byName);
    if(!items.length)return;
    panel.hidden=false;
    box.classList.add('open');
    field.setAttribute('aria-expanded','true');
    live.textContent=items.length+(items.length===1?' suggestion.':' suggestions.')+' Use the arrow keys to select.';
    sizeList();
  }
  function choose(item) {
    field.value=item.textContent;
    clear.hidden=false;
    closeSuggestions();
    form.requestSubmit();
  }
  panel.addEventListener('mousedown', event=>event.preventDefault(),options);
  panel.addEventListener('click', event=>{
    const item=event.target.closest('[data-idle]');
    if(item)choose(item);
  },options);
  document.addEventListener('pointerdown', event=>{
    if(!form.contains(event.target)) closeSuggestions();
  },options);
  window.visualViewport?.addEventListener('resize',sizeList,options);
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (!field.value.trim()) {
      field.focus();
      suggest();
      return;
    }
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
  function edit(event) {
    pending = null;
    clear.hidden = !field.value;
    if (!failed) message.hidden = true;
    if (event?.isComposing || !field.value.trim()) closeSuggestions();
    else { closeSuggestions(); delay=setTimeout(suggest,80); }
  }
  field.addEventListener('input', edit, options);
  field.addEventListener('compositionend',edit,options);
  field.addEventListener('click',suggest,options);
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
      suggest();
    } else if (event.target === field && ['ArrowDown','ArrowUp'].includes(event.key)) {
      event.preventDefault();
      if(panel.hidden)suggest();
      if(!items.length)return;
      if(selected>=0)items[selected].setAttribute('aria-selected','false');
      selected=(selected+(event.key==='ArrowDown'?1:selected<0?0:-1)+items.length)%items.length;
      const node=items[selected];
      node.setAttribute('aria-selected','true');
      field.setAttribute('aria-activedescendant',node.id);
      node.scrollIntoView({block:'nearest'});
    } else if (event.target===field && event.key==='Enter' && selected>=0) {
      event.preventDefault();
      choose(items[selected]);
    } else if (event.key==='Escape'||event.key==='Tab') closeSuggestions();
  }, options);
  window.addEventListener('hashchange', start, options);
  if (location.hash.length > 1 || new URLSearchParams(location.search).has('library') || field.value) {
    const state = new URLSearchParams(location.hash.slice(1));
    if (state.get('q') || state.has('view') || state.has('tab')) {
      document.body.classList.remove('start');
      field.value = (state.get('q') || '').slice(0,200);
      clear.hidden = !field.value;
    }
    queue(null);
  } else if (!matchMedia('(pointer:coarse)').matches) {
    field.focus({preventScroll:true});
  }
})();
