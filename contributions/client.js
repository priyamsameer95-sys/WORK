'use strict'

const get = id => document.getElementById(id)
const text = (id, value) => { get(id).textContent = value }
const form = get('listing')
const route = location.pathname.replace(/\/$/, '')
const edit = new URLSearchParams(location.search).get('edit')
const editable = ['kind','url','role','name','provider','endpoint','method','identifier',
                  'access','description','build','notes','display']
const values = () => Object.fromEntries(new FormData(form))
let owner
let contactRequest = 0
let verifiedAddress = ''
let publicationProtection

function add(parent, tag, value, className = '') {
  const node = document.createElement(tag)
  node.textContent = value
  node.className = className
  parent.append(node)
  return node
}

async function publicationProof(data, headers) {
  const controller = new AbortController()
  let timer
  const check = async () => {
    publicationProtection ||= import('/contribute/botid-client.js').catch(error => {
      publicationProtection = undefined
      throw error
    })
    await publicationProtection
    const response = await fetch('/api/contribution-botid', {
      method:'POST', headers, body:data, cache:'no-store', signal:controller.signal,
    })
    const result = await response.json().catch(() => ({}))
    if (!response.ok || !result.proof) {
      throw Error(result.error || 'Browser verification is temporarily unavailable. Try again.')
    }
    return result.proof
  }
  const timeout = new Promise((resolve, reject) => {
    timer = setTimeout(() => {
      controller.abort()
      reject(Error('Browser verification timed out. Reload the page and try again.'))
    }, 15_000)
  })
  try { return await Promise.race([check(), timeout]) }
  finally { clearTimeout(timer) }
}

async function request(path, data) {
  const headers = {}
  const token = await window.Clerk.session?.getToken()
  if (!token || window.Clerk.user?.id !== owner) throw Error('Sign in again to continue.')
  headers.Authorization = 'Bearer ' + token
  if (path === '' && data && document.documentElement.dataset.botid === 'basic') {
    headers['X-CI-Contribution-Proof'] = await publicationProof(data, headers)
    if (!owner || window.Clerk.user?.id !== owner) throw Error('The account changed. Reload to continue.')
  }
  const response = await fetch('/contribute' + path, {
    method: data ? 'POST' : 'GET', headers, body: data, cache: 'no-store'
  })
  if (response.status === 401) throw Error('Your session expired. Reload to sign in again.')
  if (!response.headers.get('content-type')?.includes('application/json')) throw Error('Could not connect. Try again.')
  const result = await response.json()
  if (!owner || window.Clerk.user?.id !== owner) {
    throw Error('The account changed. Reload to continue.')
  }
  if (!response.ok) throw Error(result.error || 'Please try again.')
  return result
}

// Load the identity client only on contributor account pages.
const loginProxy = document.documentElement.dataset.proxy
function script(file, key) {
  return new Promise((resolve, reject) => {
    const tag = document.createElement('script')
    tag.crossOrigin = 'anonymous'
    if (key) tag.dataset.clerkPublishableKey = key
    if (key && loginProxy) tag.dataset.clerkProxyUrl = loginProxy
    tag.onload = resolve
    tag.onerror = () => reject(Error('Sign-in couldn’t load. Check your connection and reload.'))
    tag.src = (loginProxy || document.documentElement.dataset.issuer) + '/npm/@clerk/' + file
    document.head.append(tag)
  })
}
async function identify() {
  await Promise.all([script('ui@1/dist/ui.browser.js'),
    script('clerk-js@6/dist/clerk.browser.js', document.documentElement.dataset.key)])
  const clerk = window.Clerk
  await clerk.load({
    ...(loginProxy ? {proxyUrl: loginProxy} : {}),
    ui: {ClerkUI: window.__internal_ClerkUICtor},
    afterSignOutUrl: location.origin + '/contribute',
    appearance: {options: {socialButtonsVariant: 'blockButton'}},
    localization: {signIn: {start: {
      title: 'Sign in to continue', titleCombined: 'Sign in or create an account'
    }}}
  })
  if (!clerk.user || clerk.session?.currentTask) return
  owner = clerk.user.id
  const closeAccount = contributorAuth.account(clerk)
  clerk.addListener(({user}) => {
    if (user?.id === owner) return
    // Clerk emits an empty session before sign-out finishes. Navigating here
    // can abort revocation. Hide the old account and let Clerk redirect.
    if (form) {
      get('editor').hidden = get('library').hidden = true
      form.reset()
      get('preview').replaceChildren()
      get('history').replaceChildren()
    }
    closeAccount()
    owner = null
    contactRequest++
    verifiedAddress = ''
    if (form) {
      text('loading', 'You’re signed out. ')
      add(get('loading'), 'a', 'Sign in again').href = '/contribute'
    }
  })
}
function signIn(mode) {
  return contributorAuth.show(window.Clerk, {route, edit, mode})
}

function card(container, item) {
  container.replaceChildren()
  const article = add(container, 'article', '', 'listingCard')
  const meta = add(article, 'div', '', 'meta')
  add(meta, 'span', item.kind)
  add(meta, 'span', item.access)
  add(article, 'h2', item.name)
  add(article, 'div', 'Provided by ' + item.provider, 'byline')
  const section = (heading, content) => {
    add(article, 'h3', heading, 'topic')
    add(article, 'p', content)
  }
  section('Who it helps', item.description)
  section('What you could build', item.build)
  if (item.kind === 'API' && item.endpoint) {
    add(article, 'h3', 'Example request', 'topic')
    const op = add(article, 'div', '', 'operation')
    add(op, 'b', item.method, item.method)
    add(op, 'code', item.endpoint)
    const copy = add(op, 'button', 'Copy URL', 'link')
    copy.type = 'button'
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(item.endpoint)
        copy.textContent = 'Copied'
      } catch { copy.textContent = 'Select and copy manually' }
    }
  }
  if (item.kind === 'Dataset' && item.identifier) section('Dataset ID or DOI', item.identifier)
  if (item.notes) section(item.kind === 'API' ? 'Response and limits' : 'Coverage and reuse', item.notes)
  const source = add(article, 'a', (item.kind === 'API' ? 'Read documentation' : 'Open dataset page') + ' ↗', 'docs')
  if (/^https?:\/\//i.test(item.url)) source.href = item.url
  source.target = '_blank'
  source.rel = 'noopener noreferrer nofollow ugc'
  add(article, 'small', item.url, 'address')
  const credit = add(article, 'div', '', 'credit')
  const creator = item.role === 'creator'
  if (item.display) add(credit, 'strong', item.display)
  add(credit, item.display ? 'small' : 'strong', creator ? 'Creator or representative · Self-declared' : 'Shared by a community member')
  if (item.contactEmail) {
    add(credit, 'a', item.contactEmail).href = 'mailto:' + item.contactEmail
    add(credit, 'small', 'We’ll check this email again when you publish.')
  }
  add(credit, 'small', 'Common Indices has not tested or endorsed this ' + (item.kind === 'API' ? 'API.' : 'dataset.'))
}

async function library() {
  document.title = 'My listings · Common Indices'
  get('mine').href = '/contribute'
  text('mine', 'Contribute')
  const before = new URLSearchParams(location.search).get('before')
  const {items, next} = await request('/history' + (before ? '?' + new URLSearchParams({before}) : ''))
  get('history').replaceChildren()
  text('summary', items.length ? 'Manage your published listings and their public contact details.' : 'You haven’t published a listing here yet.')
  get('library').hidden = false
  for (const item of items) {
    const row = add(get('history'), 'article', '')
    const live = item.status === 'Published'
    add(row, 'strong', item.status + ' · ' + item.kind, 'meta')
    add(row, 'h2', item.name)
    add(row, 'div', item.provider)
    add(row, 'small', item.contactEmail ? 'Public email · ' + item.contactEmail : 'No public email')
    const actions = add(row, 'div', '', 'manage')
    if (live) add(actions, 'a', 'View listing').href = '/contribute/listing/' + item.id
    add(actions, 'a', live ? 'Edit' : 'Edit and republish').href = '/contribute?edit=' + item.id
    function action(label, path, message) {
      const btn = add(actions, 'button', label, 'link')
      btn.onclick = async () => {
        if (path === '/unpublish' && !confirm('Remove this listing and contact email from public view? You can republish later.')) return
        btn.disabled = true
        try {
          await request(path, new URLSearchParams({id:item.id}))
          await library()
          text('result', message)
        } catch (e) { text('result', e.message) }
        finally { btn.disabled = false }
      }
    }
    if (item.contactEmail) action('Hide email', '/hide-email', 'Email removed from ' + item.name + '.')
    if (live) action('Unpublish', '/unpublish', item.name + ' is now private.')
  }
  const paging = add(get('history'), 'nav', '', 'manage')
  paging.setAttribute('aria-label', 'Listing pages')
  if (before) add(paging, 'a', 'Newest listings').href = '/contribute/mine'
  if (next) add(paging, 'a', 'Older listings').href = '/contribute/mine?' + new URLSearchParams({before: next})
}

const example = {
  API: {
    kind:'API', role:'creator', url:'https://transit.example.org/docs/arrivals',
    name:'Live bus arrivals', provider:'Harbor Transit', access:'API key',
    endpoint:'https://transit.example.org/v1/stops/{stop_id}/arrivals', method:'GET',
    description:'Commuters at a bus stop can find the next three arrivals, including delays.',
    build:'Build a station display that shows how many minutes remain until each bus arrives.',
    notes:'Send a stop ID. The JSON response includes route, destination and expected arrival in UTC. Refresh once every 30 seconds.',
    display:'Harbor Transit team'
  },
  Dataset: {
    kind:'Dataset', role:'recommender', url:'https://transit.example.org/data/stops',
    name:'Step-free bus stops', provider:'Harbor Transit', access:'Open access',
    identifier:'harbor-stops-2026',
    description:'Wheelchair users can check which stops have a level boarding area before planning a trip.',
    build:'Build a map that highlights step-free stops within walking distance of a destination.',
    notes:'Monthly CSV with coordinates, stop IDs and boarding access. Coverage excludes temporary diversions. See the source for the reuse license.'
  }
}

function fill(fields) {
  for (const key of editable) {
    if (fields[key] != null) form.elements[key].value = fields[key]
  }
}
function labels() {
  const api = form.elements.kind.value === 'API'
  const creator = get('role').value === 'creator'
  const hints = example[api ? 'API' : 'Dataset']
  text('urlLabel', api ? 'API documentation URL' : 'Dataset page URL')
  text('urlHelp', api ? 'Link to the provider’s public guide. You’ll add the endpoint next.' : 'Link to the page describing the data, including its source and license.')
  text('nameLabel', api ? 'API name' : 'Dataset name')
  text('endpointLabel', creator ? 'Example endpoint' : 'Example endpoint (optional)')
  text('notesLabel', api ? 'Response, limits and caveats (optional)' : 'Format, coverage and reuse terms (optional)')
  for (const field of ['name','description','build','notes']) get(field).placeholder = hints[field]
  get('method').disabled = get('endpoint').disabled = get('operation').hidden = get('endpointHelp').hidden = !api
  get('dataset').hidden = get('identifier').disabled = api
  get('endpoint').required = api && creator
  if (api && !get('method').value) get('method').value = 'GET'
  get('creatorContact').hidden = !creator
  text('authorityLabel', creator
    ? 'I created this resource or have authority to represent its creator. I have the rights to publish these details and they are accurate to my knowledge.'
    : 'I have the right to share these public details. They are accurate to my knowledge and I am not claiming to represent the provider.')
}

function contactChoice() {
  const shared = get('contact').checked && !!verifiedAddress && get('role').value === 'creator'
  return {contactMode: shared ? 'verified' : 'none', contactEmail: shared ? verifiedAddress : ''}
}
function preview() {
  card(get('preview'), {...values(), ...contactChoice()})
}
async function loadContact() {
  const current = ++contactRequest
  verifiedAddress = ''
  if (!owner || get('role').value !== 'creator') return
  get('optIn').hidden = true
  text('contactInfo', 'Checking whether your account has a verified address…')
  try {
    const result = await request('/contact')
    if (current !== contactRequest) return
    verifiedAddress = result.email || ''
    text('contactInfo', verifiedAddress
      ? 'Your verified address stays private until you choose to show it. Confirm it each time you publish.'
      : 'Your account has no verified address available for public contact. You can still publish without one.')
    text('contactLabel', verifiedAddress ? 'Show ' + verifiedAddress + ' publicly so readers can contact me about this resource.' : '')
    get('optIn').hidden = !verifiedAddress
  } catch {
    if (current !== contactRequest) return
    text('contactInfo', 'Couldn’t verify an email. You can publish without one. Leaving contact off removes any previous contact.')
  }
}

function draftKey(account = owner) {
  return 'ci:publish:v1:' + (account || 'visitor') + ':' + (edit || 'new')
}
function discard(key = draftKey()) {
  try { sessionStorage.removeItem(key) } catch {}
}
function privateValue(value) {
  let check = value
  for (let i = 0; i < 3; i++) {
    try { check = decodeURIComponent(check) } catch { break }
  }
  return /@|%40|\b(?:api[-_ ]?key|key|token|access_token|password|auth|authorization|secret|signature|sig)\s*[:=]\s*\S|\bbearer\s|\b(?:sk[-_]|ghp_|AKIA|AIza)[\w-]{12,}|PRIVATE KEY/i.test(check)
}
function saveDraft(step) {
  // Only persist listing text. Contact, sign-in and legal choices are never restored.
  const fields = {}
  for (const [key, value] of Object.entries(values())) {
    if (!editable.includes(key)) continue
    if (privateValue(value)) {
      discard()
      return false
    }
    fields[key] = value
  }
  try {
    sessionStorage.setItem(draftKey(), JSON.stringify({fields, step}))
    return true
  } catch { return false }
}

function validate(step) {
  const panel = get(['source','details','publish'][step])
  for (const input of panel.querySelectorAll('input,textarea,select')) {
    if (input.disabled) continue
    if (input.type !== 'checkbox' && input.type !== 'radio') input.value = input.value.trim()
    input.setCustomValidity('')
    if (input.value && input.minLength > 0 && input.value.length < input.minLength) {
      input.setCustomValidity('Please add a little more detail (at least 10 characters).')
    } else if (['url','endpoint'].includes(input.name) && input.value && !/^https?:\/\//i.test(input.value)) {
      input.setCustomValidity('Use a public web address starting with https://.')
    } else if (privateValue(input.value)) {
      input.setCustomValidity('Remove email addresses and credentials from this field.')
    }
    if (!input.reportValidity()) return false
  }
  return true
}

async function editor() {
  const panels = ['source','details','publish']
  let step = 0
  let busy = false
  let original
  form.reset()
  get('example').hidden = !document.querySelector('.local')
  if (edit) {
    if (!/^[1-9]\d{0,15}$/.test(edit)) throw Error('Open My listings to find this entry.')
    const {item} = await request('/owned/' + edit)
    original = item
    fill(original)
    get('cancel').href = '/contribute/mine'
    get('example').hidden = true
  }
  const resume = !!owner && !edit && new URLSearchParams(location.search).has('resume')
  try {
    const key = resume && sessionStorage.getItem(draftKey(null)) ? draftKey(null) : draftKey()
    const saved = JSON.parse(sessionStorage.getItem(key))
    if (saved) {
      fill(saved.fields)
      step = [0,1,2].includes(saved.step) ? saved.step : 0
      if (resume && key !== draftKey() && saveDraft(step)) discard(key)
    }
  } catch {}
  if (resume) history.replaceState(null, '', route)

  function show(index, focus = true) {
    step = index
    labels()
    get('terms').checked = get('authority').checked = get('contact').checked = false
    panels.forEach((id, i) => {
      get(id).hidden = step !== i
      const marker = get('steps').children[i]
      marker.classList.toggle('done', i < step)
      if (step === i) marker.setAttribute('aria-current', 'step')
      else marker.removeAttribute('aria-current')
    })
    const kind = form.elements.kind.value === 'API' ? 'API' : 'dataset'
    const action = original?.status === 'Published' ? 'Publish changes' : 'Publish listing'
    text('title', [edit ? 'Edit listing' : 'Add a listing', 'Describe the ' + kind, 'Preview your listing'][step])
    text('intro', [
      'Help someone decide what to build. Your listing appears immediately after automated checks.',
      'Give a real use case and one concrete idea someone could build. Be specific about access and limits.',
      'This is what readers will see. Choose your public credit below. There’s no approval queue.'
    ][step])
    text('next', ['Continue', 'Preview listing', action][step])
    text('back', step === 2 ? 'Edit details' : 'Back')
    text('error', '')
    get('cancel').hidden = step !== 0
    get('back').hidden = step === 0
    if (step === 2) { preview(); loadContact() }
    if (focus) { get('title').focus(); window.scrollTo(0, 0) }
  }
  get('editor').hidden = false
  show(step, false)
  form.oninput = event => {
    event.target.setCustomValidity('')
    if (step === 0) labels()
    if (step === 2 && ['display','contact'].includes(event.target.id)) preview()
    if (event.target.id === 'display') get('authority').checked = get('terms').checked = false
    text('error', '')
    saveDraft(step)
  }
  get('example').onclick = () => {
    if (get('url').value && !confirm('Replace this draft with a fictional example?')) return
    const kind = form.elements.kind.value
    form.reset()
    fill(example[kind])
    get('sampleNote').hidden = false
    labels()
    saveDraft(0)
  }
  get('resetExample').onclick = () => {
    form.reset()
    discard()
    get('sampleNote').hidden = true
    show(0)
  }
  get('cancel').onclick = () => discard()
  get('back').onclick = () => { if (!busy) { show(step - 1); saveDraft(step) } }
  form.onsubmit = async event => {
    event.preventDefault()
    if (busy) return
    for (let i = 0; i < step; i++) {
      if (get(panels[i]).querySelector(':invalid')) {
        show(i)
        validate(i)
        return
      }
    }
    if (!validate(step)) return
    if (!owner) return location.replace('/contribute')
    const next = get('next')
    const label = next.textContent
    busy = next.disabled = get('back').disabled = true
    text('error', '')
    try {
      if (step === 0) {
        next.textContent = 'Checking link…'
        const data = new URLSearchParams({kind:form.elements.kind.value, url:get('url').value})
        get('source').disabled = true
        await request('/check', data)
      }
      if (step < 2) {
        get('source').disabled = false
        show(step + 1)
        saveDraft(step)
      } else {
        const data = new URLSearchParams(new FormData(form))
        if (edit) {
          data.set('edit', edit)
          data.set('revision', original.revision)
        }
        const {contactMode, contactEmail} = contactChoice()
        data.set('contactMode', contactMode)
        if (contactEmail) {
          data.set('contactConsent', 'yes')
          data.set('contactAddress', contactEmail)
        }
        if (!data.get('endpoint')) data.delete('method')
        next.textContent = 'Publishing…'
        get('publish').disabled = true
        const {id} = await request('', data)
        discard()
        location.replace('/contribute/listing/' + id + '#published')
      }
    } catch (e) {
      next.textContent = label
      text('error', e.message)
    } finally {
      get('source').disabled = get('publish').disabled = false
      busy = next.disabled = get('back').disabled = false
    }
  }
}

async function start() {
  // Public listings are server rendered. Never block them on identity services.
  if (!form) {
    try { await identify() } catch {}
    return
  }
  text('loading', 'Checking your sign-in…')
  const mode = new URLSearchParams(location.search).get('ci_auth')
  try { await identify() } catch {
    text('loading', 'Sign-in couldn’t load. ')
    add(get('loading'), 'a', 'Try again').href = route
    return
  }
  text('loading', '')
  if (mode === 'callback' && !owner) return signIn(mode)
  if (window.Clerk.session?.currentTask) return signIn('secure')
  if (!owner) return signIn(mode)
  if (route === '/contribute/mine') return library()
  return editor()
}

window.addEventListener('pageshow', event => { if (event.persisted) location.reload() })
start().catch(error => {
  if (!get('loading')) return
  text('loading', error.message + ' ')
  add(get('loading'), 'a', 'Try again').href = route
})
