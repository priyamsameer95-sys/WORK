// Local formatting and export. Bibliographic text is data, never executable markup.
(() => {
  document.querySelectorAll('[data-copy-mcp]').forEach(button=>{
    button.hidden=false;
    button.addEventListener('click', async ()=>{
      try {
        await navigator.clipboard.writeText(button.dataset.copyMcp);
        button.textContent='MCP call copied';
        setTimeout(()=>button.textContent='Copy MCP call',1800);
      } catch {
        const field=document.createElement('textarea');
        field.value=button.dataset.copyMcp;
        field.setAttribute('aria-label','MCP call to copy');
        field.readOnly=true;
        button.after(field);
        field.select();
        field.onblur=()=>field.remove();
      }
    });
  });
  const payload = document.querySelector('#ci-references');
  const disclosure = document.querySelector('details.ci-ref');
  if (!payload || !disclosure || typeof HTMLDialogElement === 'undefined') return;
  const refs = JSON.parse(payload.textContent);
  const trigger = disclosure.querySelector('summary');
  const dialog = document.createElement('dialog');
  dialog.setAttribute('aria-labelledby','ci-ref-title');
  dialog.className = 'ci-dialog';
  dialog.innerHTML = '<div class="ci-modal-head"><h2 id="ci-ref-title">Cite a source</h2>'+
    '<button type="button" class="ci-close" aria-label="Close citation dialog">×</button></div>'+
    '<label for="ci-target">What are you citing?</label><select id="ci-target"></select>'+
    '<p class="ci-help"></p><div role="group" aria-label="Citation format" class="ci-formats"></div>'+
    '<pre class="ci-output" tabindex="0" aria-label="Citation preview"></pre>'+
    '<div class="ci-transfer"><button type="button" class="ci-cite ci-solid ci-copy">'+
    '<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M8 8h13v13H8zM4 16H2V2h14v2"/></svg>Copy citation</button>'+
    '<button type="button" class="ci-cite ci-download">Download</button></div>'+
    '<p class="ci-status" role="status"></p>';
  document.body.append(dialog);
  const $ = s => dialog.querySelector(s);
  const confirm=document.createElement('button');
  confirm.type='button'; confirm.className='ci-cite';
  confirm.textContent='I checked this citation against the original';
  confirm.onclick=()=>{
    window.ciLocalEvent?.('citation_verified');
    confirm.disabled=true; confirm.textContent='Citation checked';
  };
  if(['localhost','127.0.0.1'].includes(location.hostname))dialog.append(confirm);
  const target = $('#ci-target'), output = $('.ci-output'), status = $('.ci-status');
  const formats = {markdown:['Markdown','md','text/markdown'],apa:['APA','txt','text/plain'],bibtex:['BibTeX','bib','application/x-bibtex'],
    ris:['RIS','ris','application/x-research-info-systems'],csl:['CSL JSON','json','application/json']};
  let selected = 'apa';
  const originalLabel = trigger.textContent.trim();
  const onLocal = ['localhost','127.0.0.1','[::1]'].includes(location.hostname);
  refs.forEach((ref,i) => {
    const mdText = s=>s.replace(/[\\[\]*_`<>]/g, '\\$&');
    ref.formats.markdown = mdText(ref.author) + '. [' + mdText(ref.title) + '](<' + ref.url.replace(/>/g,'%3E') + '>)';
    const label = i ? ref.author+' · '+ref.title : 'Common Indices · This '+(ref.kind==='record'?'listing':ref.kind);
    target.add(new Option(label,i));
  });
  function refresh() {
    const ref = refs[target.selectedIndex];
    confirm.hidden=!target.selectedIndex; confirm.disabled=false;
    confirm.textContent='I checked this citation against the original';
    for (const btn of dialog.querySelectorAll('[data-format]')) {
      btn.setAttribute('aria-pressed',String(btn.dataset.format===selected));
    }
    output.textContent = ref.formats[selected];
    output.scrollTop = 0;
    status.textContent = '';
    $('#ci-ref-title').textContent = target.selectedIndex ? 'Cite the original source' : originalLabel;
    $('.ci-help').textContent = target.selectedIndex
      ? 'Credit the provider for its data or documentation. Check the original for preferred credit and version details.'
      : (onLocal ? 'Local preview. This reference uses the intended public URL. ' : '')+
        (refs.length>1 ? 'For underlying data, choose its provider above.' : 'Check the original publication for data attribution.');
    $('.ci-download').textContent = 'Download .'+formats[selected][1];
  }
  for (const [key,[label]] of Object.entries(formats)) {
    const button=document.createElement('button');
    button.type='button';
    button.textContent=label;
    button.dataset.format=key;
    button.addEventListener('click',()=>{ selected=key; refresh(); });
    $('.ci-formats').append(button);
  }
  function open(index=0) {
    target.selectedIndex = refs[index] ? index : 0;
    refresh();
    dialog.showModal();
    target.focus({preventScroll:true});
  }
  trigger.addEventListener('click', e=>{e.preventDefault();open();});
  target.addEventListener('change', refresh);
  document.querySelectorAll('[data-cite]').forEach(btn=>{
    btn.hidden=false;
    btn.addEventListener('click',()=>{selected=btn.dataset.prefer||'apa';open(Number(btn.dataset.cite));});
  });
  $('.ci-close').onclick=()=>dialog.close();
  dialog.addEventListener('click',e=>{
    if(e.target!==dialog)return;
    const r=dialog.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
  });
  const copy = $('.ci-copy');
  copy.onclick=async ()=>{
    const text = output.textContent;
    try {
      await navigator.clipboard.writeText(text);
      if(output.textContent===text) status.textContent='Citation copied.';
    } catch {
      if(output.textContent!==text)return;
      const sel=window.getSelection(),range=document.createRange();
      range.selectNodeContents(output);sel.removeAllRanges();sel.addRange(range);
      status.textContent='Citation selected. Use your device’s Copy command.';
      return;
    }
    copy.dispatchEvent(new CustomEvent('ci:citation-copied',{bubbles:true}));
  };
  $('.ci-download').onclick=()=>{
    const [,ext,type] = formats[selected];
    const file=new Blob([output.textContent+'\n'],{type:type+';charset=utf-8'});
    const a=document.createElement('a');
    a.href=URL.createObjectURL(file);
    const ref=refs[target.selectedIndex];
    const slug=ref.title.normalize('NFKD').replace(/[^a-zA-Z0-9]+/g,'-').toLowerCase().replace(/^-+|-+$/g,'');
    a.download=(target.selectedIndex?'source-':'common-indices-')+(slug.slice(0,56)||ref.kind)+'.'+ext;
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    status.textContent='Download requested · '+a.download;
  };
  function showLinkedCitation() {
    if (location.hash !== '#cite' && location.hash !== '#cite-source') return;
    const index = location.hash === '#cite-source' ? 1 : 0;
    history.replaceState(null,'',location.pathname + location.search);
    open(index);
  }
  window.addEventListener('hashchange',showLinkedCitation);
  showLinkedCitation();
})();
