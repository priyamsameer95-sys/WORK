function coveragePanel(){
  return '<div role="status" data-coverage>'+indexCoverage()+'</div>'+
    (cardLive?'<p><a href="/items">Reviewed guides</a> · <a href="/api/v1/items">Guide list (JSON)</a>'+
      (hostedIndex?' · <a href="/browse">Browse the catalogue</a>':'')+'</p>':'');
}
function saveSourceRequest(report){
  const key='ci.local-source-requests.v1';
  if(!report.source.trim()||/(@|[?&](api[-_]?key|token|password|secret)=|bearer\s)/i.test(report.source+' '+(report.note||'')))
    return 'Enter a source name without contact details or credentials.';
  try{
    const previous=JSON.parse(localStorage.getItem(key)||'[]');
    const rows=Array.isArray(previous)?previous:[];
    const items=rows.filter(x=>x.reason!==report.reason||x.source!==report.source);
    localStorage.setItem(key,JSON.stringify([{...report,saved:new Date().toISOString()},...items].slice(0,30)));
    return 'Saved in this browser only.';
  }catch{return 'Could not save. Check browser storage settings.'}
}
(function(){
  const dialog=el('homePanel'),title=el('panelTitle'),body=el('panelBody');
  if(location.protocol==='file:'){
    document.querySelectorAll('.home-nav a,.result-tools a').forEach(link=>{
      link.href='https://commonindices.com'+link.getAttribute('href');
    });
    const terms=document.querySelector('.home-footer a[href="/contribute/terms"]');
    if(terms)terms.href='https://commonindices.com/contribute/terms';
    const privacy=document.querySelector('.home-footer a[href="/contribute/notice"]');
    if(privacy){
      const button=document.createElement('button');
      button.type='button';
      button.dataset.homePanel='privacy';
      button.setAttribute('aria-haspopup','dialog');
      button.textContent=privacy.textContent;
      privacy.replaceWith(button);
    }
  }
  const visit=(link,label,summary='')=>'<a href="'+esc(link)+'"><span>'+esc(label)+(summary?'<small>'+esc(summary)+'</small>':'')+'</span><span aria-hidden="true">→</span></a>';
  function openPanel(key){
    closeList();
    let html='';
    if(key==='report'){
      title.textContent='Report or suggest a source';
      html='<form class="report-form"><label>Reason<select name="reason"><option>Report broken link</option><option>Suggest a source</option></select></label>'+
        '<label>Source name or public link<input name="source" required maxlength="350" autocomplete="off"></label>'+
        '<label>Notes (optional)<textarea name="note" rows="3" maxlength="500"></textarea></label>'+
        '<small>Saved only in this browser. Leave out credentials and personal details.</small>'+
        '<button type="submit">Save locally</button><div role="status"></div></form>';
    }else if(key==='status'){
      title.textContent='Index coverage';
      html=coveragePanel()+'<p>These counts describe the catalog. Only a new request can confirm whether a provider is responding now.</p>';
    }else if(key==='privacy'){
      title.textContent='Privacy';
      html='<p>Submitted searches go to Common Indices. Suggestions are generated in your browser. Your query appears in the page address and may be visible in browser history and links you share.</p>'+
        '<p>We use Google Analytics for public page views, actions and time in focus. Search text and request inputs are excluded. <a href="/contribute/notice#storage">Privacy and cookies</a></p><p>Recent suggestions use a short list of recognized topics stored on this device. You can clear them from the search menu.</p>'+
        '<p>Running a request shares its inputs with the provider. Avoid entering personal data, passwords or secret keys. External links open services with their own privacy policies.</p>';
    }else if(key==='menu'){
      title.textContent='Common Indices';
      const site=location.protocol==='file:'?'https://commonindices.com':'';
      html='<div class="packList">'+visit('#','Home','Start over with an empty search')+
        visit(tabURL('apis'),'APIs')+visit(tabURL('datasets'),'Datasets')+visit(tabURL('countries'),'Countries')+
        visit(tabURL('explore'),'Explore')+visit(tabURL('explore',true),'Reviewed guides')+
        visit(site+'/directory/guides#compare','Compare sources')+
        visit(site+'/agents','Connect AI')+visit(site+'/about','Methodology')+'</div>';
    }else return;
    body.innerHTML=html;
    if(key==='report'){
      const form=body.querySelector('form');
      const hit=detail.hidden?null:detail.querySelector('h1');
      form.elements.reason.selectedIndex=hit?0:1;
      form.elements.source.value=hit?.textContent.slice(0,350)||active||'';
      form.onsubmit=event=>{
        event.preventDefault();
        const report=Object.fromEntries(new FormData(form));
        form.querySelector('[role=status]').textContent=saveSourceRequest(report);
      };
    }
    dialog.removeAttribute('data-navigate');
    dialog.showModal();
    dialog.scrollTop=0;
  }
  document.addEventListener('click',event=>{
    const btn=event.target.closest('[data-home-panel]');
    if(btn)openPanel(btn.dataset.homePanel);
  });
  document.addEventListener('click',event=>{
    const link=event.target.closest('dialog a[href]');
    if(!link||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const panel=link.closest('dialog');
    panel.setAttribute('data-navigate','');
    panel.close();
    if(link.hash&&link.pathname===location.pathname&&link.origin===location.origin){
      if(!detail.hidden)rememberDetail(el('pageMenu'));
      else remember();
    }
    if(link.getAttribute('href')==='#'){
      event.preventDefault();
      reset(!event.detail||!matchMedia('(pointer:coarse)').matches);
    }else if(link.hash && link.href===location.href){
      event.preventDefault();
      navigate();
    }
  });
  window.addEventListener('popstate',()=>document.querySelectorAll('dialog[open]').forEach(panel=>panel.close()));
})();
