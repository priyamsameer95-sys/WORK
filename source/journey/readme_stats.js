// A hand-reviewed guide, scoped to one service. The same request drives preview and embeds.
function statsEmbed(kind,params,url) {
  const {username,repo}=params;
  const target='https://github.com/'+username+(repo?'/'+repo:'');
  const alt=repo?username+'/'+repo:kind==='languages'?'Top languages used by '+username:'GitHub stats for '+username;
  return {alt,Markdown:`[![${alt}](${url})](${target})`,
    HTML:`<a href="${esc(target)}"><img src="${esc(url)}" alt="${esc(alt)}"></a>`,URL:url};
}

function statsField(f,value) {
  const labels={true:'Yes',false:'No',compact:'Compact',donut:'Donut',pie:'Pie',
    dark:'Dark',radical:'Radical',tokyonight:'Tokyo Night','':'Default'};
  const options=f.optional?['',...f.values]:f.values;
  const name=`name="${f.key}" aria-describedby="statsIssue"`;
  const control=options?`<select ${name}>${options.map(v=>`<option value="${esc(v)}"${value===v?' selected':''}>${esc(labels[v]||v)}</option>`).join('')}</select>`:
    `<input ${name} type="text" required spellcheck="false" autocapitalize="off" autocomplete="off" maxlength="${f.key==='username'?39:75}" value="${esc(value)}">`;
  return `<label>${esc(f.label)}${control}</label>`;
}

function showReadmeStats(root,ctx,guide) {
  const {repository,provider,title,status,cases,examples}=guide;
  const g=pilotGuides[guide.id], start=initialTask(g);
  const readme=repository+'/blob/'+guide.revision+'/'+guide.readme;
  const stars=cardIndex.popularity['s'+byID.get(guide.id)]?.stars;
  const marks={
    profile:'M20 21v-2a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    pin:'M5 18V5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1 0-4h12M10 7h5M10 10h3',
    languages:'M10 3a9 9 0 1 0 11 11H10ZM14 2v8h8a9 9 0 0 0-8-8Z',
    star:'M12 2.5l2.9 6 6.6.9-4.8 4.7 1.2 6.5-5.9-3.1-5.9 3.1 1.2-6.5-4.8-4.7 6.6-.9Z',
    archive:'M3 4h18v4H3zM5 8v12h14V8M10 12h4',
    play:'M6 4v16l13-8z',
    copy:'M9 9h11v12H9zM15 6V3H4v12h2'
  };
  const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${marks[k]}"/></svg>`;
  const link=(url,name)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(name)}${svg('external')}</a>`;
  root.classList.add('guide-page');
  root.innerHTML=`<div class="statsGuide">
    <div class="above">${action('back',history.state?.nested?'← Back':'← Back to results','back')}
      <div>${link(repository,'GitHub')}${link(readme,'README')}</div></div>
    <header>
      <div class="sgMeta"><span>${esc(title)}</span><span>${esc(provider)}</span><span data-signal="get">No API key required</span></div>
      <h1>${esc(g.outcome)}</h1>
      <p>${esc(g.audience)}</p>
      <div class="sgStatus">${icon('archive')}<span>${esc(status)}. See ${link(guide.successor,'GitHub Stats Extended')}</span></div>
    </header>
    ${guideReason(g)}
    <div class="sgWorkspace">
      <section class="sgCases" aria-label="Examples">
        <h2>What you can build</h2>
        <div>${cases.map((c,i)=>`<button type="button" data-case="${i}" aria-controls="statsEditor">
          ${icon(c.key)}<span><b>${esc(c.name)}</b><strong>${esc(c.compact)}</strong>
          <small>${esc(c.benefit)}</small></span></button>`).join('')}</div>
        <p class="sgMobile"></p>
      </section>
      <section id="statsEditor" aria-label="Card builder">
        <div class="sgCanvas">
          <div class="sgBar"><span role="status"></span><a target="_blank" rel="noopener noreferrer">Open SVG ${svg('external')}</a></div>
          <div class="sgOutput"></div>
        </div>
        <form novalidate>
          <div class="sgFields"></div>
          <div id="statsIssue" role="alert"></div>
          <div class="sgBar">
            <button type="button" class="sgReset">Reset example</button>
            ${cardLive?`<button type="submit" class="sgRun">${icon('play')}Preview card</button>`:'<span>Use Open SVG to test online.</span>'}
          </div>
        </form>
        <div class="sgEmbed">
          <h3>Where will you put the card?</h3><div role="group" aria-label="Embed format">${['Markdown','HTML','URL'].map(m=>`<button type="button" data-format="${m}">${m==='Markdown'?'GitHub':m==='HTML'?'Website':'Image URL'}</button>`).join('')}</div>
          <button type="button" class="sgCopy">${icon('copy')}<span>Copy</span></button>
          <p></p>
          <pre tabindex="0"></pre>
        </div>
      </section>
    </div>
    <section class="sgRef">
      ${guideLinks(g)}
      ${stars?signalDetails('s'+g.position):''}
      <h2>API reference</h2>
      <p>Send a GET request to ${link(guide.homepage,guide.homepage)} with one of the paths below. Each returns an <code>image/svg+xml</code> response.</p>
      ${cases.map(c=>`<details><summary><code>GET ${esc(c.path)}</code><span>${esc(c.name)}</span>${svg('down')}</summary>
        <p>${esc(c.details)}</p>
        <p>Required <code>username</code>${c.key==='pin'?' and <code>repo</code>':''}. Optional <code>theme</code>${c.key==='profile'?' and <code>show_icons</code>':c.key==='languages'?' and <code>layout</code>':''}.</p>
        ${link(readme+'#'+c.anchor,'Full options in the README')}</details>`).join('')}
      <h3>Before you publish</h3>
      <p>Use public account and repository names only. Preview sends these values to the public service. The service caches results and may hit rate limits. For scheduled updates, the README suggests ${link(guide.action,'GitHub Readme Stats Action')}.</p>
      <div class="sgFoot">${link(repository,'Repository')}${link(readme,'Source README')}${link(repository+'/blob/'+guide.revision+'/LICENSE',guide.license+' license')}<span>Examples saved ${shortDay(examples.date)}</span></div>
    </section>
  </div>`;

  const $=selector=>root.querySelector('.statsGuide '+selector);
  attachGuideExport($('.guideLinks')||$('.sgRef'),ctx.r,g,()=>g.tasks[ctx.i]);
  const form=$('form'),canvas=$('.sgOutput'),state=$('.sgBar span'),open=$('.sgBar a');
  const copy=$('.sgCopy'),code=$('pre'),run=$('.sgRun'),issue=$('#statsIssue');
  const selectors=[...root.querySelectorAll('[data-case]')],formats=[...root.querySelectorAll('[data-format]')];
  // Keep at most one successful preview per case, only for this visit.
  const received=[];
  const edits=ctx.options.map(p=>Object.fromEntries(p.fields.map(f=>[f.key,f.default])));
  let mode=start.key==='pin'||/\b(website|html)\b/i.test(active)?'HTML':'Markdown',snippet=null,feedback;
  function updateCode() {
    clearTimeout(feedback);
    copy.disabled=!snippet;
    copy.querySelector('span').textContent='Copy';
    copy.setAttribute('aria-label','Copy '+mode);
    formats.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.format===mode)));
    code.textContent=snippet?snippet[mode]:'Complete the fields to generate your code.';
    code.setAttribute('aria-label',mode+' example');
    const name=edits[ctx.i].username;
    const help=mode==='HTML'?'Paste this HTML into the page where you want the card.':
      mode==='URL'?'Use this URL as an image source. It returns an SVG image.':
      ctx.i===0 && snippet?`Open ${name}/${name} on GitHub. Paste this into its top-level README.md and save. The repository must be public and you need edit access.`:
      cases[ctx.i].place;
    $('.sgEmbed p').innerHTML=esc(help)+(mode==='Markdown'&&ctx.i===0?' '+link('https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme','Set up a profile README'):'');
  }
  function display(label,message,src) {
    state.textContent=label;
    canvas.setAttribute('role',label==='Preview failed'?'alert':'group');
    canvas.replaceChildren();
    if(src){
      // Never inline a provider's SVG into the page.
      const img=document.createElement('img');
      img.alt=snippet.alt;
      img.src=src;
      canvas.append(img);
    }else canvas.textContent=message;
  }
  function update() {
    cancelTrial();
    if(run&&run.disabled)run.innerHTML=icon('play')+'Preview card';
    const plan=ctx.options[ctx.i],params=edits[ctx.i],data=new FormData(form);
    let warning='';
    for(const f of plan.fields){
      const value=data.get(f.key).trim();
      params[f.key]=value;
      let error='';
      if(f.key==='username'&&!/^[a-z0-9]+(?:-[a-z0-9]+)*$/i.test(value))error='Enter a GitHub username without @ or a profile URL.';
      if(f.key==='repo'&&(!/^[a-z0-9_.-]{1,75}$/i.test(value)||/^\.{1,2}$/.test(value)))error='Use just the repository name, without the owner or URL.';
      form.elements.namedItem(f.key).setAttribute('aria-invalid',String(!!error));
      warning=warning||error;
    }
    issue.textContent=warning;
    snippet=warning?null:statsEmbed(cases[ctx.i].key,params,requestURL(plan,params));
    if(run)run.disabled=!!warning;
    open.hidden=!!warning;
    if(warning)open.removeAttribute('href');
    else open.href=snippet.URL;
    updateCode();
    const sample=snippet&&examples.cards[snippet.URL];
    const last=received[ctx.i];
    if(last && last.url===snippet?.URL)display('Last preview · '+last.at,'',last.data);
    else if(sample)display('Saved example · '+shortDay(examples.date),'',sample);
    else if(!snippet)display('Preview unavailable','Check the highlighted field below.');
    else display('Inputs changed',cardLive?'Select Preview card to see your changes.':'Select Open SVG to see your changes online.');
  }
  function select(i) {
    ctx.i=i;
    const task=g.tasks[i];
    $('header h1').textContent=task.key==='profile'?g.outcome:task.key==='pin'?'Feature a GitHub project on your page':'Show the languages in your GitHub projects';
    $('header p').textContent=task.key==='profile'?g.audience:task.key==='pin'?'Give visitors a project summary they can click to open the repository.':'Help visitors see what you work with. The chart measures code volume. It cannot assess skill.';
    rememberTask(task);
    selectors.forEach((b,k)=>b.setAttribute('aria-pressed',String(i===k)));
    $('.sgMobile').textContent=cases[i].benefit;
    $('.sgFields').innerHTML=ctx.options[i].fields.map(f=>statsField(f,edits[i][f.key])).join('');
    update();
  }
  selectors.forEach((b,i)=>b.onclick=()=>{if(i!==ctx.i)select(i)});
  formats.forEach(b=>b.onclick=()=>{mode=b.dataset.format;updateCode()});
  $('.sgReset').onclick=()=>{
    received[ctx.i]=null;
    for(const f of ctx.options[ctx.i].fields)edits[ctx.i][f.key]=f.default;
    select(ctx.i);
  };
  form.oninput=update;
  copy.onclick=async()=>{
    const value=code.textContent;
    try {
      await navigator.clipboard.writeText(value);
      if(code.textContent!==value)return;
      copy.querySelector('span').textContent='Copied';
      say(mode+' copied');
      clearTimeout(feedback);
      feedback=setTimeout(()=>copy.querySelector('span').textContent='Copy',1600);
    }catch{
      if(!code.isConnected||code.textContent!==value)return;
      const range=document.createRange();
      range.selectNodeContents(code);
      getSelection().removeAllRanges();getSelection().addRange(range);
      copy.querySelector('span').textContent='Selected';
      say('Text selected. Use your device’s Copy command.');
    }
  };
  form.onsubmit=async event=>{
    event.preventDefault();
    if(!cardLive||!snippet||ctx.controller)return;
    const url=snippet.URL,controller=new AbortController();
    ctx.controller=controller;
    const current=()=>view===ctx&&ctx.controller===controller;
    const timer=setTimeout(()=>controller.abort(),16500);
    run.disabled=true;run.textContent='Loading…';
    display('Loading preview','Requesting a card from the public service…');
    try{
      const response=typeof hostedIndex!=='undefined'&&hostedIndex?await hostedRead({url,format:'SVG'},controller.signal):await fetch('/api/try',{method:'POST',credentials:'omit',cache:'no-store',
        headers:{'Content-Type':'application/json'},signal:controller.signal,
        body:JSON.stringify({id:ctx.provider,choice:ctx.i,params:edits[ctx.i]})});
      const body=await response.json();
      if(!current())return;
      if(!response.ok||body.error||body.url!==url||!/^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+=*$/.test(body.data))
        display('Preview failed',body.error||'The service did not return the requested card. Check your inputs or try again later.');
      else {
        received[ctx.i]={url,data:body.data,at:new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})};
        display('Live response · HTTP '+body.http,'',body.data);
      }
    }catch(err){
      if(current())display('Preview failed',err.name==='AbortError'?'The service took too long to respond. Try again later.':typeof hostedIndex!=='undefined'&&hostedIndex?hostedError(err):'Could not reach the local tester. You can still open the SVG or copy the code.');
    }finally{
      clearTimeout(timer);
      if(current()){ctx.controller=null;run.disabled=false;run.innerHTML=icon('play')+'Preview card'}
    }
  };
  select(Math.max(0,cases.findIndex(c=>c.key===start.key)));
}
