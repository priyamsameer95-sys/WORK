let operations = [],
  opRendered = [],
  models = [],
  shownOps = 0;
const has = (x) =>
  x !== null && x !== undefined && x !== '' && (typeof x !== 'object' || Object.keys(x).length > 0);
const para = (s) => (has(s) ? '<p>' + clean(s) + '</p>' : '');
const sect = (title, body, id = '') =>
  body
    ? '<section class="part" id="' + id + '"><h2>' + esc(title) + '</h2>' + body + '</section>'
    : '';
const entry = (name, value) =>
  has(value)
    ? '<div class="fact"><dt>' + esc(name) + '</dt><dd>' + clean(value) + '</dd></div>'
    : '';
const facts = (a) =>
  a.some((x) => has(x[1])) ? '<dl>' + a.map(([k, v]) => entry(k, v)).join('') + '</dl>' : '';
const asList = (a) =>
  a?.length ? '<ul>' + a.map((v) => '<li>' + clean(v) + '</li>').join('') + '</ul>' : '';
const toggle = (label, body, open = false) =>
  body
    ? '<details class="fold" ' +
      (open ? 'open' : '') +
      '><summary>' +
      esc(label) +
      svg('down') +
      '</summary><div class="inside">' +
      body +
      '</div></details>'
    : '';
const code = (value, label = 'Copy') =>
  has(value)
    ? '<div class="codeBlock">' +
      (label ? action('copy', label, 'copyBtn') : '') +
      '<pre>' +
      clean(value) +
      '</pre></div>'
    : '';
function copyBlock(button) {
  copyText(button,button.parentElement.querySelector('pre'));
}
// Feedback belongs to one control, its current payload and its most recent click.
const copyState = new WeakMap();
function resetCopy(button) {
  const state = copyState.get(button);
  if (!state) return;
  clearTimeout(state.timer);
  state.help?.remove();
  state.label.textContent = state.original;
  if(button.style)button.style.minInlineSize = state.minWidth;
  copyState.delete(button);
}
async function copyText(button,node,label=button) {
  if (!node) return;
  resetCopy(button);
  const original = label.textContent;
  const state = {original,label,minWidth:button.style?.minInlineSize||''};
  if(button.style)button.style.minInlineSize = Math.ceil(button.getBoundingClientRect().width)+'px';
  copyState.set(button,state);
  const text = node.copySource ?? node.textContent;
  const current = () => copyState.get(button)===state && button.isConnected &&
    node.isConnected && (node.copySource ?? node.textContent)===text;
  try {
    await navigator.clipboard.writeText(text);
    if (!current()) return;
    label.textContent = 'Copied';
    say(original + ' · Copied.');
  } catch {
    if (!current()) return;
    node.hidden = false;
    for(let box=node.closest('details');box;box=box.parentElement?.closest('details'))box.open=true;
    // The fallback selects the exact source, including the provider's whitespace.
    node.textContent = text;
    const range = document.createRange();
    range.selectNodeContents(node);
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    label.textContent = 'Selected';
    const instructions='Text selected. Use your device’s Copy command.';
    if(node.after){
      state.help=document.createElement('small');
      state.help.className='copyHelp';
      state.help.textContent=instructions;
      node.after(state.help);
    }
    say(instructions);
  }
  state.timer = setTimeout(()=>resetCopy(button),state.help?4500:1600);
}
function table(labels, rows) {
  if (!rows?.length) return '';
  return (
    '<div class="tbl"><table><thead><tr>' +
    labels.map((x) => '<th scope="col">' + esc(x) + '</th>').join('') +
    '</tr></thead><tbody>' +
    rows
      .map(
        (row) =>
          '<tr>' +
          row
            .map(
              (v, j) =>
                '<td data-label="' + esc(labels[j]) + '">' + (has(v) ? clean(v) : '—') + '</td>',
            )
            .join('') +
          '</tr>',
      )
      .join('') +
    '</tbody></table></div>'
  );
}
function describeParams(arr) {
  if (!Array.isArray(arr) || !arr.length) return '';
  return table(
    ['Parameter', 'In', 'Type', 'Required', 'Notes'],
    arr.map((a) => [
      a.name || a.$ref,
      a.in,
      a.type || a.schema?.type || a.schema?.$ref,
      a.required === true ? 'Yes' : a.required === false ? 'No' : 'Unspecified',
      [
        a.description,
        has(a.minimum) ? 'Min ' + a.minimum : '',
        has(a.maximum) ? 'Max ' + a.maximum : '',
        has(a.enum) ? 'Choices ' + text(a.enum) : '',
        has(a.default) ? 'Default ' + text(a.default) : '',
      ]
        .filter(Boolean)
        .join(' · '),
    ]),
  );
}
function simpleUrl(r) {
  if (!r.url || !/^https?:\/\//.test(r.url)) return '';
  if (!href(r.url) && !r.url.startsWith('http://') && !/^https:\/\/\{/.test(r.url)) return '';
  return r.url;
}
const queryOf = (u) => {
  try {
    return Array.from(new URL(u).searchParams);
  } catch {
    return [];
  }
};
function route(r) {
  const u = simpleUrl(r);
  if (!u) return '';
  const isSample = !!r.verified || !!r.request_id;
  const label = (r.route_role || '').toLowerCase(),
    metaOnly = /meta|catalogue|catalog|discovery|registry|base/.test(label);
  const note = r.verified
    ? 'Read-only sample checked ' + r.verified
    : r.request_id
      ? 'Previously successful sample'
      : metaOnly
        ? 'This link describes the source. Check its scope before using it as a data endpoint.'
        : r.route_role === 'Request template'
          ? 'Replace placeholders privately. No credentials are stored here.'
          : '';
  let html =
    '<div class="routeTitle">' +
    (r.method ? pill(r.method) : '') +
    esc(r.route_role === 'Request' ? 'Example endpoint' : r.route_role || 'Provider request') +
    '</div>' +
    code(u, 'Copy URL') +
    (note ? '<p class="small">' + esc(note) + '</p>' : '');
  if (r.method === 'GET' && isSample && href(u) && !u.includes('{')) {
    html += '<div class="sub">' + out(u, 'View provider response') + '</div>';
    if (r.verified && r.example) {
      const path = r.example.result ? 'result.records' : r.example.features ? 'features' : 'data';
      const js =
        'async function getRecords() {\n  const response = await fetch(' +
        JSON.stringify(u) +
        ');\n  if (!response.ok) throw new Error("HTTP " + response.status);\n  const payload = await response.json();\n  const records = payload.' +
        path.replace('.', '?.') +
        ';\n  if (!Array.isArray(records)) throw new Error("Unexpected response");\n  return records;\n}\ngetRecords().then(console.log).catch(console.error);';
      html += toggle(
        'JavaScript example',
        code(js) +
          para(
            'This code calls the provider directly. If the provider blocks browser requests, run the example in Node.js 18 or later.',
          ),
      );
    }
    if (!r.request_id)
      html += toggle(
        'cURL example',
        code("curl --fail --silent --show-error --globoff '" + u.replaceAll("'", "'\\''") + "'"),
      );
  }
  return html;
}
function renderOps(r, sources) {
  operations = [];
  models = [];
  const enriched = new Map(
    (r.fresh || []).map((o) => [o.method + ' ' + o.path.replace(/\/$/, ''), o]),
  );
  for (const ref of sources) {
    for (const op of ref.ops)
      operations.push({
        op,
        source: ref.info,
        match: enriched.get(op.method + ' ' + op.path.replace(/\/$/, '')),
      });
    for (const [name, shape] of Object.entries(ref.models))
      models.push({ name, shape, ref: ref.info.title });
  }
  for (const op of r.extra_ops || [])
    operations.push({ op, source: { spec_url: op.source }, match: null });
  operations.sort((a, b) => {
    let score = (x) =>
      Number(x.op.method === r.method && r.url && r.url.split('?')[0].endsWith(x.op.path));
    return score(b) - score(a);
  });
  let html = '';
  if (operations.length)
    html +=
      '<div class="opbar">' +
      (operations.length > 5
        ? '<input id="filterOps" type="search" placeholder="Filter by method, path or parameter" aria-label="Filter endpoints">'
        : '') +
      '<span id="opCount" class="small" role="status" aria-atomic="true"></span></div><div id="ops"></div><button class="link" type="button" data-act="opmore" id="opMore" aria-controls="ops" hidden>More endpoints</button><button type="button" class="link" id="backToFilter" hidden>Back to filter</button>';
  if (models.length)
    html += toggle(
      count(models.length) + ' schema models',
      '<label class="small" for="modelSelect">Choose a response or request model</label><select id="modelSelect" aria-controls="shape">' +
        models.map((m, i) => '<option value="' + i + '">' + esc(m.name) + '</option>').join('') +
        '</select><div id="shape" role="region" tabindex="0" aria-label="Selected schema"></div>',
    );
  if (sources.length)
    html += toggle(
      'Specification sources',
      sources
        .map(
          (s) =>
            '<div class="spec">' +
            out(s.info.spec_url, s.info.title || 'Provider specification') +
            facts([
              ['Version', s.info.version],
              ['Snapshot', s.info.status],
              ['Operations', s.ops.length],
              ['Servers', s.info.servers?.join(' · ')],
            ]) +
            toggle('Security schemes', code(s.info.security_schemes, '')) +
            '</div>',
        )
        .join(''),
    );
  return sect('Endpoint reference', html, 'endpoints');
}
function bodyFor({ op: o, source: s, match: m }) {
  const base = o.url_template || (o.base || '').replace(/\/$/, '') + (o.path || '');
  const u = base && base.includes('://') ? base : '';
  const extra = m?.parameters || [];
  const main = o.parameters || [];
  const params = main.map((p) => ({
    ...extra.find((e) => e.name === p.name && e.in === p.in),
    ...p,
  }));
  const added = extra.filter((e) => !main.some((p) => e.name === p.name && e.in === p.in));
  let h = para(o.summary || m?.summary);
  if (u) h += code(u, 'Copy URL');
  else h += para('Relative path only. Verify the server address with the publisher.');
  h += facts([
    ['Operation', o.operation_name],
    ['Server basis', o.server_basis],
    ['Deprecated', o.deprecated ? 'Yes' : null],
    [
      'Request body',
      o.body_required === true ? 'Required' : o.body_required === false ? 'Optional' : null,
    ],
  ]);
  h += params.length
    ? '<h4>Parameters</h4>' + describeParams(params)
    : '<p class="small">No parameter definitions in this extract.</p>';
  if (added.length)
    h += toggle('Additional parameters in the retrieved reference', describeParams(added));
  if (has(o.body)) h += '<h4>Body schema</h4>' + code(o.body, '');
  if (has(o.security)) h += '<h4>Authorization options</h4>' + code(o.security, '');
  if (has(o.responses)) h += '<h4>Responses</h4>' + code(o.responses, '');
  if (has(m?.responses))
    h += toggle('Additional response fields from the publisher', code(m.responses, ''));
  if (o.produces) h += para(o.produces);
  return h + out(s.spec_url, 'Reference source');
}
function drawOps(reset = true) {
  const area = el('ops');
  if (!area) return;
  if (reset) {
    const term = normalize(el('filterOps')?.value || '');
    opRendered = operations.filter(
      ({ op }) =>
        !term ||
        normalize(
          [
            op.method,
            op.path,
            op.operation_name,
            op.summary,
            ...(op.parameters || []).map((x) => x.name),
          ]
            .filter(Boolean)
            .join(' '),
        ).includes(term),
    );
    area.innerHTML = '';
    shownOps = 0;
  }
  const first = shownOps;
  const group = opRendered.slice(shownOps, shownOps + 16);
  for (const { op } of group) {
    const row = document.createElement('details');
    row.className = 'op';
    const i = shownOps++;
    row.innerHTML =
      '<summary>' +
      pill(op.method || 'Path') +
      '<span>' +
      clean(op.path || op.url_template) +
      '</span>' +
      svg('down') +
      '</summary>';
    row.addEventListener('toggle', () => {
      if (row.open && row.children.length === 1)
        row.insertAdjacentHTML(
          'beforeend',
          '<div class="opbody">' + bodyFor(opRendered[i]) + '</div>',
        );
    });
    area.appendChild(row);
  }
  const filter = el('filterOps'), more = el('opMore'), back = el('backToFilter');
  if (!reset && group.length) {
    const next = area.children[first].querySelector('summary');
    next.focus({preventScroll:true});
    next.scrollIntoView({block:'start'});
  }
  more.hidden = shownOps >= opRendered.length;
  back.hidden = !filter || shownOps <= 16;
  back.onclick = () => filter.focus();
  el('opCount').textContent =
    (!reset && group.length ? 'Added '+count(first+1)+'–'+count(shownOps)+'. ' : '')+
    count(shownOps)+' shown · '+count(opRendered.length)+' matching · '+count(operations.length)+' total';
  if (!opRendered.length) {
    area.innerHTML = para('No matching operations. Try part of a path or field name.')+
      '<button type="button" class="link">Clear endpoint filter</button>';
    area.querySelector('button').onclick = () => {
      filter.value = '';
      filter.focus();
      drawOps(true);
    };
  }
}
function documentedInputs(r) {
  let html = para(r.parameters);
  let parts = r.query?.length ? r.query : queryOf(r.url);
  if (parts.length)
    html += toggle(
      'Query values in this URL',
      table(
        ['Name', 'Value'],
        parts.map((v) => (Array.isArray(v) ? v : [v.name, v.value])),
      ),
      parts.length <= 5,
    );
  if (has(r.headers)) html += '<h3>Headers</h3>' + code(r.headers, '');
  return html;
}
function replay(r) {
  const reqs = r.requests || [];
  let calls = reqs
    .map((req) =>
      toggle(
        req.request_id + ' · ' + req.method + ' · ' + (req.format || 'Sample'),
        route({ ...req, route_role: req.data_path ? 'Archived example' : 'Recorded request' }) +
          code(req.curl, 'Copy cURL') +
          facts([
            ['Data path', req.data_path],
            ['Observed fields', req.response_fields?.join(', ')],
            ['Format', req.format],
          ]) +
          documentedInputs(req),
      ),
    )
    .join('');
  let other = (r.routes || [])
    .map((t) =>
      toggle(
        t.title,
        route({ ...t, route_role: 'Documented route' }) +
          para(t.auth) +
          documentedInputs(t) +
          facts([
            ['Format', t.format],
            ['Response fields', t.response_fields?.join(', ')],
            ['Variants', t.variants],
            ['Notes', t.notes],
          ]) +
          out(t.source_url, 'Route source'),
      ),
    )
    .join('');
  return (
    sect('Archived requests', calls, 'replays') + sect('Related provider routes', other, 'routes')
  );
}
function references(r) {
  const urls = new Set();
  let srcs = '';
  const add = (u, t) => {
    const v = href(u);
    if (!v || urls.has(v)) return;
    urls.add(v);
    srcs += '<div>' + out(v, t) + '</div>';
  };
  add(r.docs_url, 'Provider documentation');
  add(r.source_url, r.key === 'ogd' ? 'Field names and metadata' : 'Original source');
  add(r.signup_url, 'Provider registration');
  add(r.field_metadata_url, 'Field metadata');
  for (const u of r.spec_urls || []) add(u, 'Specification');
  for (const t of r.resources || []) if (t.url !== r.url) add(t.url, t.label);
  const sections = (r.sections || []).map((t) => out(t.url, t.title)).filter(Boolean);
  const extras = sections.length
    ? toggle(
        'Pages and sections at the provider',
        sections.map((s) => '<div>' + s + '</div>').join(''),
      )
    : '';
  const src = r.sources || [];
  const st = {
    parsed: 'Reference facts extracted',
    metadata: 'Listing metadata',
    title_only: 'Page title only',
    no_reference: 'No structured reference',
    service_endpoint: 'Service route, not crawled',
    robots_disallowed: 'Crawling excluded',
    blocked_page: 'Access blocked',
    not_public_https: 'No public HTTPS reference',
    bulk: 'Official register export',
  };
  const audit = src.length
    ? toggle(
        'Documentation coverage',
        src
          .map(
            (s) =>
              '<div class="spec">' +
              out(s.url, s.title || 'Reference') +
              '<p class="small">' +
              esc(
                [
                  s.kind,
                  s.status === 'unavailable'
                    ? 'No new extract'
                    : st[s.status] || 'Unavailable · ' + s.status.replaceAll('_', ' '),
                ]
                  .filter(Boolean)
                  .join(' · '),
              ) +
              '</p></div>',
          )
          .join(''),
      )
    : '';
  return sect(
    'Sources and limits',
    facts([
      ['Rate limits', r.limits],
      ['License', r.licence],
      ['Catalog date', r.asof || r.snapshot],
      ['Registry', r.originName],
      ['Resource code', r.code],
      ['Catalog entry', r.service_id],
      ['Verification', r.verification],
    ]) +
      srcs +
      extras +
      audit,
    'sources',
  );
}
function downloadGuide(r) {
  const save = () => {
    const sections = [
      r.service,
      r.publisher,
      r.data,
      r.access,
      r.auth,
      r.notes,
      simpleUrl(r) ? [r.route_role, r.method, r.url].filter(Boolean).join(' ') : '',
      r.parameters,
      has(r.headers) ? 'Headers\n' + text(r.headers) : '',
      r.format,
      r.data_path,
      has(r.fields) ? 'Fields\n' + r.fields.join(', ') : '',
      has(r.example) ? 'Selected response fields\n' + text(r.example) : '',
      'Project ideas\n' + r.uses.map((s) => '• ' + s).join('\n'),
      'References\n' +
        Array.from(
          new Set([r.docs_url, r.source_url, r.signup_url, ...(r.spec_urls || [])].filter(href)),
        ).join('\n'),
      r.limits,
      r.licence,
      productTitle + ' · ' +
        (r.verified || r.snapshot || 'December 2026') +
        '\nDo not resell this guide. Provider terms govern access and reuse.',
    ];
    const link = document.createElement('a');
    link.download = 'common-indices-' + r.service_id + '.txt';
    link.href = URL.createObjectURL(
      new Blob([sections.filter(Boolean).join('\n\n') + '\n'], {
        type: 'text/plain;charset=utf-8',
      }),
    );
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  };
  if (consented) return save();
  el('agree').checked = false;
  el('exportGuide').onsubmit = (e) => {
    e.preventDefault();
    if (!el('agree').checked) return;
    consented = true;
    el('terms').close();
    save();
  };
  el('terms').showModal();
  el('terms').scrollTop=0;
}
function renderDetail(root, sources, variantIndex) {
  const variants = root.variants || [];
  const ix =
    variantIndex ??
    Math.max(
      0,
      variants.findIndex((it) => prepare(active).term.includes(normalize(it.label))),
    );
  const pick = variants[ix];
  const r = pick
    ? {
        ...root,
        url: pick.url,
        query: queryOf(pick.url),
        fields: pick.fields,
        example: pick.sample,
        parameters: root.parameters.replace(
          /returns one .+? record\./,
          'returns one ' + pick.label + ' record.',
        ),
        source_url: ix ? root.docs_url : root.source_url,
      }
    : root;
  const selector = pick
    ? '<div class="variant"><label for="variant">Sample region</label><select id="variant">' +
      variants
        .map(
          (v, i) =>
            '<option value="' +
            i +
            '"' +
            (ix === i ? ' selected' : '') +
            '>' +
            esc(v.label) +
            '</option>',
        )
        .join('') +
      '</select></div>'
    : '';
  const primary = simpleUrl(r),
    unconfirmed =
      r.review === 'No confirmed call' ||
      !r.method ||
      ['Provider link', 'Listing only', 'Discovery only'].includes(r.route_role);
  const verified = r.verified
    ? 'Checked ' + r.verified
    : r.review === 'Sample passed'
      ? 'Archived sample'
      : r.review;
  const showURL = primary && !unconfirmed;
  const access = facts([
    ['Access', r.access],
    ['How to authenticate', r.auth],
    ['Required header values', !showURL ? r.headers : null],
    ['Public query name', r.public_parameter],
    ['Published value', r.public_value],
  ]);
  const credentials = r.credentials?.length
    ? table(
        ['Credential', 'In', 'Prefix', 'Scope'],
        r.credentials.map((c) => [c.name || c.env, c.location, c.prefix, c.scope]),
      )
    : '';
  const group = renderOps(r, sources);
  let summary =
    '<div class="above">' +
    action('back', '← Back to results', 'back') +
    action('about', 'About the index', 'mild') +
    '</div>' +
    meta([r.area, r.kind, r.access, verified]) +
    '<h1>' +
    clean(r.service) +
    '</h1><p class="by">' +
    esc(r.publisher || 'Publisher unspecified') +
    '</p>' +
    para(r.data);
  const advisory =
    r.notes && r.notes !== r.data ? '<p class="advice">' + esc(r.notes) + '</p>' : '';
  let jumps = [
    r.parameters && ['inputs', 'Inputs'],
    group && ['endpoints', 'Endpoints'],
    r.example && ['sample', 'Response'],
    r.uses?.length && ['uses', 'Ideas'],
    r.routes?.length && ['routes', 'Other routes'],
    r.requests?.length && ['replays', 'Examples'],
    ['sources', 'Sources'],
  ].filter(Boolean);
  if (jumps.length > 1)
    summary +=
      '<div class="jumps">' +
      jumps.map(([k, v]) => action('jump:' + k, v, 'mild')).join('') +
      '</div>';
  let example = showURL
    ? route(r)
    : primary
      ? '<p class="small">This address is a reference or base URL. Confirm the method and path with the provider.</p>' +
        code(primary, 'Copy URL')
      : '';
  if (!showURL && !group && !r.routes?.length)
    example += para(
      'This listing has no confirmed request in the index. Check the linked provider reference for current instructions.',
    );
  if (!primary && r.docs_url) example += code(r.docs_url, 'Copy link');
  if (r.docs_url)
    example +=
      '<div class="sub">' +
      out(r.docs_url, 'Provider documentation') +
      out(r.signup_url, 'Registration') +
      '</div>';
  const alert = [
    'Failed check',
    'Auth conflict',
    'HTTP 401',
    'HTTP 429',
    'Side effect',
    'Protected',
    'Restricted or paid',
  ].includes(r.review)
    ? '<p class="caution">Review status · ' +
      esc(r.review) +
      '. Check permissions and current behavior with the provider before using this route.</p>'
    : '';
  const sample = r.example
    ? sect(
        'Sample response',
        '<p class="small">Selected fields from a provider response. The observation date can be earlier than the date the sample was checked.</p>' +
          code(r.example, 'Copy JSON'),
        'sample',
      )
    : '';
  let output =
    facts([
      ['Format', r.format],
      ['Data path', r.data_path],
      ['Filter fields', r.filter_ids?.join(', ')],
    ]) + para(r.response_text);
  if (r.field_meta?.length)
    output += toggle(
      count(r.field_meta.length) + ' published fields and filters',
      table(
        ['ID', 'Label', 'Type', 'Role'],
        r.field_meta.map((f) => [f.field, f.name, f.type, f.role]),
      ),
    );
  else if (r.fields?.length)
    output += toggle(
      count(r.fields.length) + ' response fields',
      '<div class="fields">' +
        r.fields.map((f) => '<code>' + clean(f) + '</code>').join('') +
        '</div>',
      r.fields.length <= 10,
    );
  const related = (r.linked || []).map((i) => action('open:s:' + i, head[i][1])).join('');
  const dataNotice = r.bulk ? 'French register metadata · ' + r.bulk : '';
  detail.innerHTML =
    summary +
    sect(
      showURL ? 'Request' : primary ? 'Provider address' : 'Documentation',
      alert + selector + example,
      'request',
    ) +
    advisory +
    sect('Access and authentication', access + credentials, 'access') +
    sect('Inputs', documentedInputs(r), 'inputs') +
    sample +
    sect('Outputs', output, 'outputs') +
    replay(r) +
    group +
    sect(
      'What you can build',
      r.uses?.length
        ? asList(r.uses) + '<button type="button" class="link" id="saveGuide">Save guide</button>'
        : '',
      'uses',
    ) +
    sect('Related APIs', related ? '<div class="sub">' + related + '</div>' : '', 'relatedApis') +
    references(r) +
    '<div class="foot">' +
    action('back', '← Back to results', 'back') +
    '<span>' +
    esc(dataNotice || 'Provider terms govern usage.') +
    '</span></div>';
  if (el('saveGuide')) el('saveGuide').onclick = () => downloadGuide(r);
  if (pick)
    el('variant').onchange = (e) => {
      const n = Number(e.target.value);
      currentVariant=n; drawView();
      el('variant').focus({ preventScroll: true });
      say('Updated example and response for ' + variants[n].label);
    };
  drawOps();
  if (el('filterOps')) el('filterOps').oninput = () => drawOps(true);
  if (models.length) {
    const show = () => {
      const m = models[+el('modelSelect').value];
      el('shape').setAttribute('aria-label','Schema for '+m.name);
      el('shape').innerHTML = para(m.ref) + code(m.shape, '');
    };
    el('modelSelect').onchange = show;
    show();
  }
}
detail.addEventListener('click', (e) => {
  const a = e.target.closest('[data-act]')?.dataset.act;
  if (a?.startsWith('jump:')) el(a.split(':')[1])?.scrollIntoView();
});
