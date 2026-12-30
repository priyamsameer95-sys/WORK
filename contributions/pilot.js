'use strict'

;(() => {
  const el = id => document.getElementById(id)
  const destination = location.origin + '/agents/verify'
  const labels = {external: 'Independent work', internal: 'Staff', monitor: 'Monitoring', test: 'Test', evaluation: 'Evaluation'}
  const names = {open: 'In progress', connected: 'Connected', expired: 'Expired', witnessed: 'Manually witnessed', failed: 'Failed attempt'}
  const dates = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
  })
  const instant = value => typeof value === 'number' ? value * 1000 : Date.parse(value)
  function stamp(value) {
    const time = instant(value)
    return Number.isFinite(time) ? dates.format(time) + ' IST' : 'Time unavailable'
  }
  const put = (id, text) => { el(id).textContent = text }
  function add(parent, tag, text = '', style = '') {
    const node = document.createElement(tag)
    if (text !== '') node.textContent = text
    if (style) node.className = style
    parent.append(node)
    return node
  }
  function button(parent, title, action, style = '') {
    const node = add(parent, 'button', title, style)
    node.type = 'button'
    node.onclick = action
    return node
  }
  function fold(parent, label) {
    const node = add(parent, 'details')
    add(node, 'summary', label)
    return node
  }
  function notice(message, error = false) {
    put('notice', error ? '' : message)
    put('alert', error ? message : '')
    if (error) el('alert').focus()
  }

  let account, state, selected, pending, reviewing = false
  function clearKey() {
    el('value').value = ''
    el('value').type = 'password'
    put('owner', '')
    put('show', 'Show key')
    put('copyStatus', '')
    el('secret').hidden = true
  }
  function reset() {
    clearKey()
    pending?.abort()
    account = state = selected = undefined
    reviewing = false
    el('private').hidden = el('signout').hidden = true
    el('enroll').reset()
    for (const section of ['picker', 'current', 'admin']) el(section).replaceChildren()
    notice('')
  }
  window.addEventListener('pagehide', reset)
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload() })
  el('clear').onclick = clearKey
  el('show').onclick = () => {
    const hide = el('value').type === 'text'
    el('value').type = hide ? 'password' : 'text'
    put('show', hide ? 'Show key' : 'Hide key')
  }
  el('copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(el('value').value)
      put('copyStatus', 'Copied. Save it securely and clear your clipboard.')
    } catch {
      el('value').focus()
      el('value').select()
      put('copyStatus', 'Automatic copying is unavailable. Use your device’s Copy command.')
    }
  }
  // The credential is shown once, never persisted or passed back through the dashboard API.
  function receiveKey(result) {
    clearKey()
    const item = result.workflows.find(w => w.id === result.workflowId)
    if (!item || !result.key) return
    selected = item.id
    put('owner', item.team + ' / ' + item.name)
    el('value').value = result.key
    delete result.key
    el('secret').hidden = false
    el('secret').focus()
  }
  function sessionCurrent() {
    return account && window.Clerk.user?.id === account && window.Clerk.session && !window.Clerk.session.currentTask
  }
  async function request(data, message = '') {
    if (!sessionCurrent() || pending) return
    const controller = new AbortController()
    pending = controller
    const locked = document.querySelectorAll('#private button:enabled, #private input:enabled:not(#value), #private select:enabled')
    locked.forEach(node => { node.disabled = true })
    el('private').setAttribute('aria-busy', 'true')
    notice(data ? 'Saving…' : 'Updating your private history…')
    try {
      const token = await window.Clerk.session.getToken()
      if (controller.signal.aborted) return
      if (!sessionCurrent() || !token) return expired()
      const response = await fetch('/agents/verify/state', {
        method: data ? 'POST' : 'GET', cache: 'no-store', redirect: 'error',
        headers: {Authorization: 'Bearer ' + token, ...(data ? {'Content-Type': 'application/json'} : {})},
        body: data ? JSON.stringify(data) : undefined, signal: controller.signal
      })
      if (response.status === 401) return expired()
      const result = await response.json()
      if (!sessionCurrent() || controller.signal.aborted) return
      if (!response.ok) return notice(result.error || 'Unable to save your changes. Try again.', true)
      if (!Array.isArray(result.workflows)) throw Error()
      if (data?.action === 'enroll') {
        el('enroll').reset()
        el('register').open = false
      }
      if (data && ['delete', 'revoke', 'rotate', 'enroll'].includes(data.action)) receiveKey(result)
      if (!result.workflows.some(item => item.id === selected && !item.revoked)) clearKey()
      state = result
      render()
      notice(message)
      if (message && el('secret').hidden) el('notice').scrollIntoView({block: 'nearest'})
    } catch {
      if (!controller.signal.aborted) notice(data ? 'We could not confirm the change. Refresh to check before trying again.' :
        'We could not load your latest activity. Refresh to try again.', true)
    } finally {
      locked.forEach(node => { node.disabled = false })
      el('private').removeAttribute('aria-busy')
      pending = undefined
    }
  }

  function code(form, title, name, value = '') {
    const field = add(add(form, 'label', title), 'input')
    Object.assign(field, {name, value, type: 'text', pattern: '[A-Za-z0-9_\\-]{4,64}', maxLength: 64,
      required: true, title: '4–64 letters, digits, underscores or hyphens', spellcheck: false, autocapitalize: 'none'})
    return field
  }
  function form(parent, action, send) {
    const node = add(parent, 'form')
    node.method = 'post'
    node.autocomplete = 'off'
    node.onsubmit = event => {
      event.preventDefault()
      send(Object.fromEntries(new FormData(node)), event.submitter)
    }
    node.setAttribute('aria-label', action)
    return node
  }
  function evidence(parent, id, action) {
    const failed = action === 'failed'
    const title = failed ? 'Record a failed attempt' : action === 'manual' ? 'Record a witnessed walkthrough' : 'Confirm source use'
    const box = fold(parent, title)
    const fields = form(box, title, data => {
      request({action, id, ...data}, failed ? 'Failed attempt recorded.' : 'Submitted for review.')
    })
    if (action === 'manual') add(fields, 'p', 'Only record a walkthrough a reviewer has witnessed. Manual checks stay separate from server verification.')
    add(fields, 'p', failed ? 'Use a private code for the redacted failed attempt. Do not enter logs.' :
      'Enter the two separate codes agreed with the reviewer for a dated, redacted output and confirmation of use.')
    add(fields, 'p', 'Use 4–64 letters, digits, underscores or hyphens. Do not paste documents, links, names or secrets.', 'muted')
    const proof = code(fields, failed ? 'Failure reference' : 'Output reference', 'proof')
    if (!failed) {
      const confirm = code(fields, 'Confirmation reference', 'confirmation')
      fields.oninput = () => confirm.setCustomValidity(proof.value && proof.value.toLowerCase() === confirm.value.toLowerCase() ? 'Choose a different confirmation reference.' : '')
      const check = add(fields, 'label', '', 'check')
      Object.assign(add(check, 'input'), {type: 'checkbox', required: true})
      add(check, 'span', 'I used the selected source in the dated output.')
    }
    add(fields, 'button', failed ? 'Save failed attempt' : 'Submit for review').type = 'submit'
  }

  function showRun(parent, run, item) {
    const card = add(parent, 'article')
    const bar = add(card, 'div', '', 'bar')
    add(bar, 'h3', stamp(run.started))
    const active = run.status === 'open'
    const reviewed = {pending: 'Pending review', approved: 'Approved', rejected: 'Rejected'}
    const label = (names[run.status] || run.status) + (run.review ? ' · ' + reviewed[run.review] : '')
    add(bar, 'span', label, 'badge' + (run.review === 'approved' ? ' ok' :
      run.review === 'rejected' || ['expired', 'failed'].includes(run.status) ? ' issue' : ''))
    if (active) add(card, 'p', 'Window ends ' + stamp(run.expires) + '. Refresh to check for new activity.')
    if (run.channel === 'server') {
      if (run.ok == null || instant(run.started) <= Date.now() - 30 * 86400000) {
        add(card, 'p', 'Tool counts are no longer available after 30 days.', 'muted')
      } else {
        add(card, 'p', 'Successful calls ' + run.ok + '  ·  Empty searches ' + run.empty + '  ·  Errors ' + run.errors)
      }
    }
    add(card, 'code', 'Run ' + run.id)
    if (run.receipt) add(card, 'p', 'Receipt ' + run.receipt, 'muted')
    if (run.proof) add(card, 'p', 'Reference ' + run.proof + (run.confirmation ? ' · Confirmation ' + run.confirmation : ''), 'muted')
    if (!item && run.status === 'connected' && !run.proof && !run.review && parent.dataset.kind === 'external') {
      evidence(card, run.id, 'confirm')
    }
    return card
  }
  function display(item) {
    const parent = el('current')
    parent.replaceChildren()
    if (!item) return
    parent.dataset.kind = item.kind
    const bar = add(parent, 'div', '', 'bar')
    add(bar, 'h2', item.name)
    add(bar, 'span', item.revoked ? 'Key revoked' : labels[item.kind], item.revoked ? 'badge issue' : 'badge')
    add(parent, 'p', item.team + ' · ' + item.id, 'muted')
    const layout = add(parent, 'div', '', 'layout')
    const setup = add(layout, 'div')
    add(setup, 'h3', 'Set up your MCP client')
    add(setup, 'p', 'Set this header on the Common Indices endpoint only. Read the key from your server environment.')
    add(setup, 'code', 'POST ' + location.origin + '/api/mcp', 'sample')
    const example = add(setup, 'code', 'import os\nheaders = {\n    "X-CI-Integration-Key":\n        os.environ["CI_INTEGRATION_KEY"]\n}', 'sample')
    const sample = add(setup, 'div', '', 'actions')
    button(sample, 'Copy Python headers', async () => {
      try {
        await navigator.clipboard.writeText(example.textContent)
        feedback.textContent = 'Copied without the key.'
      } catch {
        feedback.textContent = 'Select and copy the example above.'
      }
    }, 'quiet')
    const feedback = add(sample, 'span', '', 'muted')
    feedback.setAttribute('role', 'status')
    add(setup, 'p', 'Keep the key out of tool inputs and prompts.', 'muted')
    const check = add(layout, 'div', '', 'panel')
    const active = item.runs.find(run => run.status === 'open')
    add(check, 'h2', active ? 'Run in progress' : 'Check a connection')
    add(check, 'p', 'Use one workflow per run. Call search_catalog, then read a returned ID with get_api_details, get_dataset_details or get_guidance.')
    if (item.revoked) add(check, 'p', 'Issue a new key below to start another run.')
    else if (active) {
      add(check, 'p', 'Window ends ' + stamp(active.expires), 'muted')
      button(check, 'Refresh run', () => request())
    } else button(check, 'Start 30-minute run', () => request({action: 'start', id: item.id}, 'Run started. Use your agent, then refresh this page.'))
    add(parent, 'h2', 'Run history')
    if (!item.runs.length) add(parent, 'p', 'No runs yet. Start a run to check a live connection.', 'muted')
    item.runs.forEach(run => showRun(parent, run))
    if (item.kind === 'external') {
      evidence(parent, item.id, 'failed')
      evidence(parent, item.id, 'manual')
    }
    const manage = fold(parent, 'Key and privacy controls')
    add(manage, 'p', 'Replacing or revoking the key ends any active run. Rotation preserves the workflow ID and history. Deletion removes this workflow and its history.')
    const controls = add(manage, 'div', '', 'actions')
    function control(label, action, question, message) {
      button(controls, label, () => {
        if (window.confirm(question + '\n\n' + item.team + ' / ' + item.name)) request({action, id: item.id}, message)
      }, action === 'delete' ? 'quiet danger' : 'secondary')
    }
    control(item.revoked ? 'Issue new key' : 'Rotate key', 'rotate', 'Issue a new key and invalidate any previous key?', 'New key issued.')
    if (!item.revoked) control('Revoke key', 'revoke', 'Stop attributing calls to this workflow?', 'Key revoked.')
    control('Delete workflow', 'delete', 'Permanently delete this workflow, key and private history? This cannot be undone.', 'Workflow deleted.')
  }
  function queue(data) {
    const target = el('admin')
    add(target, 'h2', 'Pilot outcomes')
    const metrics = data.metrics
    if (metrics) {
      add(target, 'p', 'Connected workflows include technical tests. Only approved server receipts count toward verified teams and integrations.', 'muted')
      const list = add(target, 'dl', '', 'metrics')
      const titles = {teams: 'Verified teams', integrations: 'Verified integrations', connected: 'Connected workflows',
        trials: 'Trial teams', activated: 'Activated in 7 days', pending: 'Pending', late: 'Late activations',
        unconverted: 'Unconverted trials', returning: 'Returning teams', manual: 'Manual only', cohort: 'Cohort size', retained: 'Retained all 4 weeks'}
      for (const [key, title] of Object.entries(titles)) {
        const tile = add(list, 'div')
        add(tile, 'dt', title)
        add(tile, 'dd', metrics[key] ?? 'Unavailable')
      }
      if (metrics.weeks?.length) {
        add(target, 'h3', 'Weekly cohort use · 2027 IST')
        add(target, 'p', 'Up to 25 teams that began by 18 January and activated within seven days. The cohort closes on 26 January. Retention requires an approved output in all four weeks.', 'muted')
        const weeks = add(target, 'dl', '', 'metrics')
        const periods = ['30 Jan – 5 Feb', '6 – 12 Feb', '13 – 19 Feb', '20 – 26 Feb']
        metrics.weeks.forEach((count, i) => {
          const tile = add(weeks, 'div')
          add(tile, 'dt', periods[i])
          const future = Date.now() < Date.parse('2027-01-30T00:00:00+05:30') + i * 604800000
          add(tile, 'dd', future || count == null ? 'Pending' : count + (count === 1 ? ' team' : ' teams'))
          const outputs = metrics.weeklyOutputs?.[i]
          if (!future && outputs != null) add(tile, 'dd', outputs + (outputs === 1 ? ' output' : ' outputs'), 'weekly')
        })
      }
    }
    add(target, 'h2', 'Review submissions')
    add(target, 'p', 'Approving an output confirms independent control, a dated redacted example and operator confirmation of use. Reuse one team code per controlling organisation. Reject duplicates and internal checks. Manual checks and failed trials stay separate.')
    add(target, 'p', 'Assign a team only after you verify external control. This registers a trial. Leave unverified attempts unassigned.', 'muted')
    const own = new Set(data.workflows.map(work => work.id))
    const submissions = (data.queue || []).filter(item => item.kind === 'external' && !own.has(item.workflowId))
    if (!submissions.length) add(target, 'p', 'No external attempts to review.', 'muted')
    const group = item => item.review === 'pending' ? 0 : !item.review && !item.teamCode ? 1 : 2
    const groups = ['Awaiting a decision', 'Unassigned trials', 'Assigned and reviewed']
    for (const [index, name] of groups.entries()) {
      const entries = submissions.filter(item => group(item) === index)
      if (!entries.length) continue
      const groupPanel = fold(target, name + ' · ' + entries.length)
      groupPanel.open = index < 2
      for (const item of entries) reviewEntry(groupPanel, item)
    }
  }
  function reviewEntry(target, item) {
    const section = add(target, 'section')
    add(section, 'h3', item.team + ' / ' + item.name)
    add(section, 'p', labels[item.kind] + ' · ' + item.workflowId, 'muted')
    const card = showRun(section, item, true)
    const hasEvidence = item.proof && item.confirmation &&
      (item.status === 'witnessed' || (item.status === 'connected' && item.receipt))
    if (!hasEvidence) {
      if (item.teamCode) {
        add(card, 'p', 'Trial assigned to ' + item.teamCode, 'muted')
        return
      }
      const assignment = form(card, 'Assign trial team', values => {
        if (window.confirm('Confirm independent control and register this team as a trial?')) {
          request({action: 'classify', id: item.id, ...values}, 'Trial team assigned.')
        }
      })
      code(assignment, 'Shared team code', 'teamCode')
      add(assignment, 'button', 'Assign trial team', 'secondary').type = 'submit'
      return
    }
    const fields = form(card, 'Review run', (values, submitter) => {
      if (!submitter) return
      const decision = submitter.value
      if (window.confirm('Mark this submission as ' + decision + '?')) {
        request({action: 'review', id: item.id, decision, ...values}, 'Review saved.')
      }
    })
    const team = code(fields, 'Shared team code', 'teamCode', item.teamCode || '')
    if (item.teamCode) team.readOnly = true
    add(fields, 'p', 'Approval confirms independent control, dated output and operator confirmation. Rejection leaves a new workflow unassigned.', 'muted')
    const actions = add(fields, 'div', '', 'actions')
    for (const [value, name] of [['approved','Approve'], ['rejected','Reject']]) {
      if (value === item.review) continue
      Object.assign(add(actions, 'button', name, value === 'approved' ? '' : 'secondary'), {type: 'submit', value})
    }
  }
  function render() {
    if (!state) return
    const items = state.workflows
    reviewing = reviewing && state.admin
    el('review').hidden = !state.admin
    el('mine').setAttribute('aria-pressed', String(!reviewing))
    el('review').setAttribute('aria-pressed', String(reviewing))
    el('workflows').hidden = reviewing
    el('admin').hidden = !reviewing
    for (const id of ['picker', 'current', 'admin']) el(id).replaceChildren()
    if (reviewing) return queue(state)
    if (!items.length) {
      el('register').open = true
      return
    }
    const item = items.find(w => w.id === selected) || items[0]
    selected = item.id
    if (items.length > 1) {
      const picker = add(add(el('picker'), 'label', 'Choose a workflow'), 'select')
      for (const w of items) picker.add(new Option(w.team + ' / ' + w.name, w.id, false, w === item))
      picker.onchange = () => {
        clearKey()
        notice('')
        selected = picker.value
        display(items.find(w => w.id === selected))
      }
    }
    display(item)
  }
  el('mine').onclick = () => { if (reviewing) { reviewing = false; notice(''); render() } }
  el('review').onclick = () => { clearKey(); reviewing = true; notice(''); render() }
  el('refresh').onclick = () => request(null, 'History updated.')
  el('enroll').onsubmit = event => {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    if (!data.consent) return
    request({action: 'enroll', team: data.team.trim(), name: data.name.trim(), kind: data.kind, consent: true}, 'Workflow created.')
  }

  function expired() {
    reset()
    el('welcome').hidden = false
    el('signinPanel').hidden = false
    el('availability').hidden = false
    el('signin').hidden = true
    put('availability', 'Your account changed or the session expired. Reload this page to continue.')
    add(el('availability'), 'a', ' Reload').href = destination
  }
  async function init() {
    const {key, proxy} = document.documentElement.dataset
    if (!key) {
      put('availability', 'Sign-in is not configured in this environment. You can review the steps here or use the free catalog.')
      return
    }
    const clerk = window.Clerk
    await clerk.load({...(proxy ? {proxyUrl: proxy} : {}), ui: {ClerkUI: window.__internal_ClerkUICtor},
      afterSignOutUrl: destination, appearance: {options: {socialButtonsVariant: 'blockButton'}}})
    if (!clerk.user || !clerk.session || clerk.session.currentTask) {
      el('availability').hidden = true
      el('signin').hidden = false
      const login = () => {
        el('signinPanel').hidden = true
        el('login').hidden = false
        clerk.mountSignIn(el('login'), {routing: 'hash', forceRedirectUrl: destination,
          signUpForceRedirectUrl: destination, withSignUp: true})
        el('login').scrollIntoView({block: 'nearest'})
      }
      el('signin').onclick = login
      if (location.hash.startsWith('#/') || clerk.session?.currentTask) login()
      return
    }
    account = clerk.user.id
    clerk.addListener(({user}) => { if (account && account !== user?.id) expired() })
    put('title', 'Integration activity')
    put('intro', 'Check your MCP connection and confirm when a source makes it into your work.')
    el('welcome').hidden = true
    el('private').hidden = el('signout').hidden = false
    el('signout').onclick = async () => {
      reset()
      try { await clerk.signOut({redirectUrl: destination}) }
      catch { expired(); notice('Sign-out could not be confirmed. Reload and try again.', true) }
    }
    await request()
  }
  init().catch(() => {
    reset()
    el('welcome').hidden = el('signinPanel').hidden = el('availability').hidden = false
    put('availability', 'Sign-in could not load. Reload the page to try again.')
  })
})()
