// Only these four public reads passed a CORS preflight and returned JSON
// from the catalog endpoint. Never pass an endpoint or query through from the DOM.
function publicPostPlan(r) {
  if (r.method !== 'POST' || r.access !== 'No key' || r.family === 'dataset') return;
  const entur = {'ET-Client-Name': 'commonindices-apitester'};
  const plans = {
    'api-0100': {
      url: 'https://www.parlament.gv.at/Filter/api/json/post?jsMode=EVAL&FBEZ=WFP_007&listeId=11070&showAll=true',
      note: 'Find sittings of the Austrian National Council by legislative period.',
      fields: [['Legislative period', ['XXVII', 'XXVIII', 'XXVI']]],
      body: period => ({NRBRBV:['NR'], GP:[period]})
    },
    'api-0217': {
      url: 'https://api.entur.io/journey-planner/v3/graphql',
      headers: entur,
      note: 'See upcoming train departures in Norway.',
      fields: [['Station', [['337', 'Oslo Central'], ['269', 'Oslo Airport']]],
               ['Departures', ['2','3','5','10']]],
      body: (stop, count) => ({query:'{ stopPlace(id:"NSR:StopPlace:' + stop +
        '") { id name estimatedCalls(numberOfDepartures:' + count +
        ') { expectedDepartureTime destinationDisplay { frontText } } } }'})
    },
    'api-0219': {
      url: 'https://api.entur.io/mobility/v2/graphql',
      headers: entur,
      note: 'Find shared mobility stations near a city centre in Norway.',
      fields: [['City centre', ['Oslo', 'Bergen']], ['Radius in metres', ['300','200','100']]],
      body: (city, radius) => ({query:'{ stations(' +
        (city === 'Oslo' ? 'lat:59.91, lon:10.75' : 'lat:60.393, lon:5.325') +
        ', range:' + radius + ') { id name { translation { language value } } } }'})
    },
    'api-0257': {
      url: 'https://data.bafu.admin.ch/api',
      note: 'List Swiss water monitoring stations and the rivers they measure.',
      fields: [['Station limit', ['1','4','10','20']]],
      body: limit => ({query:'{ water { observations { stations(limit:' + limit +
        ') { no name riverName } } } }'})
    }
  };
  const plan = Object.hasOwn(plans, r.service_id) && plans[r.service_id];
  if (plan && plan.url === r.url) return plan;
}

function postTrial(help, r) {
  const plan = publicPostPlan(r);
  if (!plan) return;
  const ctx = view;
  const host = new URL(plan.url).hostname;
  const panel = document.createElement('section');
  panel.className = 'trial directTrial';
  panel.innerHTML = '<h2>Try this API</h2><p>' + esc(plan.note) + '</p>' +
    '<form autocomplete="off"><div class="paramGrid"></div>' +
    '<div class="tryActions"><button class="run" type="submit"></button>' +
    '<button class="link" type="reset" hidden>Reset inputs</button></div></form>' +
    '<div class="requestNote">This read-only POST goes directly from your browser to ' +
    esc(host) + '.</div><details><summary>Request body</summary><div></div></details>' +
    '<div role="status" aria-atomic="true" class="directStatus"></div><div class="part jsonView"></div>';
  help.after(panel);
  const form = panel.querySelector('form');
  const grid = form.querySelector('.paramGrid');
  const button = form.querySelector('[type=submit]');
  const reset = form.querySelector('[type=reset]');
  const request = panel.querySelector('details div');
  const output = panel.querySelector('.jsonView');
  const status = panel.querySelector('.directStatus');
  const controls = plan.fields.map(([name, options]) => {
    const label = document.createElement('label');
    label.className = 'picker';
    label.textContent = name;
    const select = document.createElement('select');
    const allowed = options.map(item => {
      const [value, title] = Array.isArray(item) ? item : [item, item];
      select.add(new Option(title, value));
      return value;
    });
    label.append(select);
    grid.append(label);
    return {select, allowed};
  });
  function body() {
    // Recheck choices at submit, including options changed programmatically.
    if (controls.some(c => !c.allowed.includes(c.select.value))) return null;
    return JSON.stringify(plan.body(...controls.map(c => c.select.value)), null, 2);
  }
  function refresh(message='') {
    if (ctx !== view) return;
    if(ctx.controller&&!message)message='Request cancelled because the inputs changed. ';
    cancelTrial();
    const json = body();
    button.textContent = 'Run POST';
    button.disabled = !json;
    reset.hidden = controls.every(c => c.select.value === c.allowed[0]);
    request.innerHTML = json ? code(json, 'Copy request body') : '';
    output.replaceChildren();
    requestStatus(status,message+(json?'Ready to send a POST request.':'Select one of the provided choices.'),json?'':'del');
  }
  form.onchange = () => refresh();
  form.onreset = event => {
    event.preventDefault();
    controls.forEach(c => {c.select.value = c.allowed[0]});
    refresh((ctx.controller?'Request cancelled. ':'')+'Inputs restored. ');
    controls[0].select.focus();
  };
  refresh();
  form.onsubmit = async event => {
    event.preventDefault();
    if (ctx !== view) return;
    if (ctx.controller) {
      refresh('Request cancelled. ');
      return;
    }
    const json = body();
    if (!json) return refresh();
    const headers = {'Content-Type':'application/json', ...plan.headers};
    const controller = new AbortController();
    ctx.controller = controller;
    const current = () => view === ctx && ctx.controller === controller;
    const timer = setTimeout(() => controller.abort(), 15000);
    button.textContent = 'Cancel request';
    output.replaceChildren();
    const sent=new Date().toLocaleString();
    requestStatus(status,'Waiting for ' + host + '…');
    try {
      const response = await fetch(plan.url, {
        method:'POST', mode:'cors', credentials:'omit', redirect:'error',
        referrerPolicy:'no-referrer', cache:'no-store', signal:controller.signal,
        headers, body:json
      });
      if (!current()) return;
      if (!response.ok) throw new Error('Provider returned HTTP ' + response.status + '.');
      const wire={}, text = await directData(response,wire);
      if (!current()) return;
      const data = JSON.parse(text);
      requestStatus(status,data?.errors?.length ? 'The provider returned query errors.' :
        'Live response · HTTP ' + response.status+' · POST · '+sent,data?.errors?.length?'del':'get');
      output.innerHTML = code(text, 'Copy response');
      if(wire.rawJSON)output.querySelector('pre').copySource=wire.rawJSON;
    } catch (err) {
      if (!current()) return;
      requestStatus(status,err.name === 'AbortError' ? 'Request timed out.' :
        err instanceof TypeError ? 'The browser could not read the response. Check the network and provider CORS policy.' :
        err instanceof SyntaxError ? 'The provider did not return JSON.' : err.message,'del');
      output.innerHTML = '<div class="tryError"><div class="sub">'+
        providerRecovery({url:plan.url, method:'POST', headers, body:json},r)+'</div></div>';
    } finally {
      clearTimeout(timer);
      if (current()) {ctx.controller = null; button.textContent = 'Run POST'}
    }
  };
}
