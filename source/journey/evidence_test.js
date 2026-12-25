// Mount the actual detail component for each active API using only local files.
// No requests to providers, changes to browser history or live testers. Exercise local-only callbacks on the mounted preview.
document.addEventListener('DOMContentLoaded',async()=>{
  const narrowTest=location.hash.includes('intake');
  const followUp=location.hash.includes('followup');
  const display=document.createElement('pre');
  display.id='auditProgress';
  display.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;padding:10px;font-size:14px;max-width:100%';
  document.body.prepend(display);
  const results={checked:0,mutations:0,panels:0,guideControls:0,facts:0,types:{},errors:0,samples:[],viewport:innerWidth};
  const show=state=>display.textContent=JSON.stringify({state,...results},null,2);
  function checkProvider(root,r){
    const block=root.querySelector('.psNotes'), n=r.providerNote;
    if(!n||!block||!n.facts.every(f=>block.textContent.includes(f))||!block.textContent.includes(n.limitation))throw Error('Incomplete source notes '+r.id);
    if(![...block.querySelectorAll('a')].some(a=>a.href===new URL(n.source).href))throw Error('Missing reference link '+r.id);
    results.providerNotes=(results.providerNotes||0)+1;
  }
  try{
    await readyPromise;
    if(!ready)throw Error('Could not initialize catalog');
    document.body.classList.remove('start');
    detail.hidden=false;
    await document.fonts.ready;
    if(narrowTest){
      results.guideCount=0;results.files=0;results.operations=0;results.testers=0;
      for(const r of Object.values(extension.publicItems)){
        try{
          if(r.kind==='dataset'){
            const id=r.datasetPosition;
            if(!publicData(r.key).includes(id))throw Error('No dataset result');
            const item=await drec(id);
            if(item.docs_url!==r.url||item.code!==r.id)throw Error('Wrong dataset');
            detail.replaceChildren();mountView(item,[]);
            const first=detail.querySelector('#flPanel-overview');
            if(!first?.querySelector('.psTile'))throw Error('Missing dataset view');
            JSON.parse(first.querySelector('.flJSON pre').textContent);
            first.querySelector('.flChoices button[aria-pressed=false]').click();
            JSON.parse(first.querySelector('.flJSON pre').textContent);
            if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Dataset overflow');
            checkProvider(detail,r);results.files++;
          }else if(!r.existing&&r.kind!=='api'){
            const box=document.createElement('div');
            box.innerHTML=publicGuides(r.key,freshScope());
            const guide=box.querySelector('[data-source="'+r.id+'"]');
            if(!guide?.querySelector('a[href]'))throw Error('Missing source');
            guide.querySelector('summary').click();
            if(!guide.open)throw Error('Source failed to expand');
            checkProvider(guide,r);results.guideCount++;
          }else{
            const idx=byID.get(r.id);
            if(!lookup(r.key).ids.includes(idx))throw Error('Row search missed API');
            if(!lookup(r.title).ids.includes(idx))throw Error('Title search missed API');
          }
        }catch(err){results.errors++;results.samples.push([r.id,err.message])}
      }
    }
    for(let i=0;i<head.length;i++){
      if(hiddenAPIs.has(i))continue;
      const key=head[i][0];
      if(narrowTest&&!extension.publicItems[key])continue;
      const e=(await unpack('ev'+Math.floor(i/64)))[key];
      if(followUp&&!e?.check)continue;
      try{
        const item=await srec(i);
        if(!e||key!==item.service_id)throw Error('Missing or misaligned evidence');
        const r={...item,documentation:e};
        const refs=await Promise.all((item.spec_ids||[]).map(unpack));
        detail.replaceChildren();
        mountView(r,refs);
        const tabs=Array.from(detail.querySelectorAll('.flMenu [role=tab]'));
        const first=detail.querySelector('#flPanel-overview');
        if(!first||!first.textContent.trim()||first.hidden)throw Error('Empty overview');
        if(tabs.length<2||tabs[0].id!=='flTab-overview'||tabs.at(-1).id!=='flTab-sources')throw Error('Incorrect tab order');
        for(const t of tabs){
          const p=document.getElementById(t.getAttribute('aria-controls'));
          if(!p||!p.textContent.trim())throw Error('Empty section '+t.id);
          results.panels++;
        }
        if(e.check){
          if(!detail.querySelector('#flPanel-sources .evCheck'))throw Error('Missing demo note');
          if(e.check.demo==='withdrawn'&&detail.querySelector('#trial'))throw Error('Retired example still runnable');
          if(followUp){
            for(const tab of tabs){
              tab.click();
              if(document.getElementById(tab.getAttribute('aria-controls')).hidden)throw Error('Failed to open '+tab.id);
              if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Overflow '+tab.id);
            }
            tabs[0].click();
          }
          results.followUp=(results.followUp||0)+1;
        }
        if(narrowTest){
          const record=extension.publicItems[key];
          checkProvider(detail,record);
          for(const tab of tabs){
            tab.click();
            if(document.getElementById(tab.getAttribute('aria-controls')).hidden)throw Error('Tab failed');
            if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Overflow '+tab.id);
          }
          if(record.specFields){
            const toggle=detail.querySelector('.psSchema summary');
            if(!toggle)throw Error('Missing provider schema');
            toggle.click();
            if(!toggle.parentElement.open||document.documentElement.scrollWidth>innerWidth+1)throw Error('Specification overflow');
            toggle.click();
            results.schemas=(results.schemas||0)+1;
          }
          if(detail.querySelector('#trial'))results.testers++;
          const picker=detail.querySelector('.psRequest select');
          if(picker)for(let j=0;j<picker.options.length;j++){
            picker.selectedIndex=j;
            picker.onchange();
            if(!detail.querySelector('.psRequest code').textContent.includes(record.operations[j].path))throw Error('Path '+j);
            if(record.specFields){
              const spec=record.specFields.find(s=>s.route===record.operations[j].path);
              const schema=detail.querySelector('.psSchema');
              schema.querySelector('summary').click();
              if(!schema.open||!spec||!spec.inputs.every(f=>schema.textContent.includes(f.name))||document.documentElement.scrollWidth>innerWidth+1)throw Error('Wrong fields for operation '+j);
            }
            results.operations++;
          }
          tabs[0].click();
        }
        const fact=detail.querySelector('.flFacts button');
        if(!fact)throw Error('Missing access explanation');
        fact.onclick();
        if(detail.querySelector('#flInfo').hidden||fact.getAttribute('aria-expanded')!=='true')throw Error('Access explanation did not open');
        fact.onclick();
        if(!detail.querySelector('#flInfo').hidden)throw Error('Access explanation did not close');
        results.facts++;
        if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Initial horizontal overflow');
        const json=first.querySelector('.flJSON pre');
        if(json)JSON.parse(json.textContent);
        const kind=detailProfile(r)||pilotGuides[key]?'tailored':first.querySelector('.flVisual')?.dataset.evidenceMode||'legacy';
        if(kind!=='tailored'&&kind!=='legacy'){
          if(!json)throw Error('Missing preview JSON');
          const initial=json.textContent;
          const visual=first.querySelector('.flVisual');
          const checkbox=visual.querySelector('input[type=checkbox]');
          const select=visual.querySelector('select');
          const second=visual.querySelector('.flChoices button[aria-pressed=false]');
          const range=visual.querySelector('input[type=range]');
          if(checkbox){
            checkbox.checked=!checkbox.checked;
            checkbox.onchange();
          }else if(select&&select.options.length>1){
            select.selectedIndex=1;
            select.onchange();
          }else if(second)second.onclick();
          else if(range&&Number(range.max)>1){
            range.value='2';
            range.oninput();
          }else throw Error('Missing local interaction');
          const after=first.querySelector('.flJSON pre').textContent;
          JSON.parse(after);
          if(initial===after&&kind!=='response')throw Error('Preview did not react');
          results.mutations++;
        }
        if(kind==='tailored'||kind==='legacy'){
          const control=first.querySelector('.flChoices button[aria-pressed=false]');
          const slider=first.querySelector('.flPlot input[type=range]');
          if(control&&control.onclick){
            control.onclick();
            if(control.getAttribute('aria-pressed')!=='true')throw Error('Guide choice unchanged');
          }else if(slider){
            const old=slider.getAttribute('aria-valuetext');
            slider.value='0';
            slider.dispatchEvent(new Event('input'));
            if(slider.getAttribute('aria-valuetext')===old)throw Error('Chart did not react');
          }else{
            tabs.at(-1).onclick();
            if(detail.querySelector('#flPanel-sources').hidden)throw Error('Sources not reachable');
            tabs[0].onclick();
            if(first.hidden)throw Error('Could not return to overview');
          }
          results.guideControls++;
          const updated=first.querySelector('.flJSON pre');
          if(updated)JSON.parse(updated.textContent);
        }
        if(!first.querySelector('select,input,button:not(.flFoot button):not(.flBar button)'))throw Error('No interactive control');
        if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Page width '+document.documentElement.scrollWidth);
        results.types[kind]=(results.types[kind]||0)+1;
      }catch(error){
        if(results.samples.length<20)results.samples.push([i,key,error.message]);
        results.errors++;
      }
      results.checked++;
      if(results.checked%60===0){show('Checking');await new Promise(resolve=>setTimeout(resolve,0))}
    }
    const total=followUp?2063:narrowTest?Object.values(extension.publicItems).filter(r=>r.kind==='api'||r.existing).length:extension.stats.apis;
    show(results.checked===total&&!results.errors?'Passed':'Failed');
  }catch(e){results.error=e.message;show('Stopped')}
});
