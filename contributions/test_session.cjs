// Exercise both shipped scripts against the page's actual IDs and a network-free SDK stub.
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const read = file => fs.readFileSync(__dirname + '/' + file, 'utf8')
const auth = read('auth.js')
const client = read('client.js')
const markup = read('page.html').replace('$header', read('header.html')).replace('$content', read('form.html'))
const origin = 'http://localhost:8786'
const dashboard = origin + '/contribute/mine'
const email = 'author@example.test'
const submit = {preventDefault() {}}
const response = name => ({
  ok:true, status:200, headers:{get: ()=>'application/json'},
  json: async () => ({items:name ? [{name, status:'Published'}] : [], legacy:[]})
})

async function openPage({path = '/contribute/mine', signedIn = false, fetch = async () => response(),
                         proxy = '', scriptFailure = false, publicPage = false,
                         strategies = ['oauth_google', 'oauth_github', 'oauth_microsoft'],
                         callbackError, currentTask = null} = {}) {
  let listener, timer
  const calls = {}
  const nav = []
  const elements = new Map()
  const element = () => ({
    dataset: {}, value: '', append() {}, replaceChildren() {}, focus() {}, select() {}, reset() {},
    setAttribute(name, value) { this[name] = value }
  })
  const page = publicPage ? read('header.html') : markup
  for (const [tag, id] of page.matchAll(/<[^>]+\bid="([^"]+)"[^>]*>/g)) {
    elements.set(id, {...element(), hidden: /\bhidden\b/.test(tag)})
  }
  const get = id => elements.get(id)
  const document = {
    documentElement: {dataset:{issuer:'https://test.clerk.accounts.dev', key:'pk_test_example', proxy}},
    head: {append(tag) { (calls.scripts ??= []).push(tag); scriptFailure ? tag.onerror() : tag.onload() }},
    getElementById: get, createElement: element, addEventListener() {}
  }
  const user = {id:'user_A', fullName:'Example Author', primaryEmailAddress:{emailAddress:email}}
  const session = {getToken: async () => 'test', currentTask}
  function signOut() {
    Clerk.user = Clerk.session = null
    listener({user:null})
  }
  const Clerk = {
    __internal_environment: strategies && {userSettings: {authenticatableSocialStrategies: strategies}},
    user: signedIn ? user : null,
    session: signedIn ? session : null,
    async load(options) { calls.load = options },
    addListener(fn) { listener = fn },
    mountSignIn(node, options) { calls.login = options },
    client: {
      signIn: {
        async authenticateWithRedirect(options) { calls.redirect = {...options} },
        async create(options) { calls.create = {...options} },
        async attemptFirstFactor(options) {
          calls.attempt = {...options}
          return {status:'complete', createdSessionId:'session_A'}
        }
      },
      signUp: {}
    },
    async setActive(options) {
      calls.active = options.session
      Clerk.user = user
      Clerk.session = session
    },
    async handleRedirectCallback(options) {
      calls.callback = {...options}
      if (callbackError) throw callbackError
    },
    async signOut(options) { calls.logout = options; signOut() }
  }
  const location = new URL(path, origin)
  location.replace = url => nav.push(url)
  const window = {Clerk, addEventListener() {}, scrollTo() {}}
  const context = vm.createContext({
    document, location, window, URLSearchParams, fetch,
    setTimeout(fn) { timer = fn; return 1 }, clearTimeout() { timer = null }
  })
  vm.runInContext(auth, context, {filename:'auth.js'})
  const done = vm.runInContext(client, context, {filename:'client.js'})
  await new Promise(resolve => setImmediate(resolve))
  const sendCode = () => {
    get('signinEmail').value = ' ' + email + ' '
    return get('emailEntry').onsubmit(submit)
  }
  const verify = () => {
    get('signinCode').value = '123456'
    return get('codeEntry').onsubmit(submit)
  }
  return {get, nav, done, calls, signOut, sendCode, verify, ...Clerk.client, expireCooldown: () => timer()}
}

test('Contribute requires sign-in before showing any form, including on direct links', async () => {
  for (const path of ['/contribute', '/contribute?resume=1', '/contribute?edit=123', '/contribute/mine']) {
    const {get, done} = await openPage({path, proxy:'https://commonindices.com/auth', strategies:['oauth_github']})
    await done
    assert.equal(get('auth').hidden, false)
    for (const id of ['editor','library','mine','account','logout','secureSignIn','googleSignIn','microsoftSignIn','emailEntry']) {
      assert.equal(get(id).hidden, true, id)
    }
    assert.equal(get('githubSignIn').hidden, false)
    assert.equal(get('community').hidden, false)
  }
})

test('an unavailable identity service cannot open the form or block the public directory', async () => {
  const {get, done} = await openPage({path:'/contribute', scriptFailure:true})
  await done
  assert.equal(get('editor').hidden, true)
  assert.equal(get('library').hidden, true)
  assert.match(get('loading').textContent, /couldn’t load/)
  for (const scriptFailure of [false, true]) {
    const view = await openPage({path:'/contribute/listings', publicPage:true, scriptFailure, signedIn:true})
    await view.done
    assert.equal(view.get('community').hidden, false)
    assert.equal(view.get('logout').hidden, scriptFailure)
    assert.equal(view.get('mine').hidden, scriptFailure)
    if (!scriptFailure) {
      await view.get('logout').onclick()
      assert.equal(view.get('logout').hidden, true)
    }
  }
})

test('signed-out dashboard uses the local sign-in screen for all three providers', async () => {
  const {get, calls, done} = await openPage({path:'/contribute/mine?redirect_url=https://outside.example'})
  await done
  assert.equal(get('auth').hidden, false)
  assert.equal(get('authOptions').hidden, false)
  assert.equal(get('login').hidden, true)
  assert.equal(calls.login, undefined)
  for (const provider of ['google','github','microsoft']) {
    await get(provider + 'SignIn').onclick()
    assert.deepEqual(calls.redirect, {
      strategy:'oauth_' + provider, redirectUrl:dashboard + '?ci_auth=callback', redirectUrlComplete:dashboard
    })
  }
})

test('direct sign-in keeps all provider requests and the draft return on Common Indices', async () => {
  const proxy = 'https://commonindices.com/auth'
  const {get, calls, done} = await openPage({proxy, path:'/contribute?ci_auth=start'})
  await done
  assert.equal(calls.load.proxyUrl, proxy)
  assert.equal(calls.scripts.length, 2)
  assert.ok(calls.scripts.every(s => s.src.startsWith(proxy + '/npm/')))
  assert.equal(calls.scripts[1].dataset.clerkProxyUrl, proxy)
  assert.equal(get('emailEntry').hidden, true)
  assert.equal(get('authTitle').textContent, 'Sign in to contribute')
  for (const provider of ['google','github','microsoft']) {
    assert.equal(get(provider + 'SignIn').hidden, false)
    await get(provider + 'SignIn').onclick()
    assert.equal(calls.redirect.strategy, 'oauth_' + provider)
    assert.equal(calls.redirect.redirectUrlComplete, origin + '/contribute?resume=1')
  }
})

test('production uses the full sign-in screen when the provider list is unavailable', async () => {
  const {get, calls} = await openPage({proxy:'https://commonindices.com/auth',strategies:null})
  assert.equal(get('login').hidden, false)
  assert.equal(calls.login.forceRedirectUrl,dashboard)
})

test('email works with no social providers or missing provider metadata', async () => {
  for (const strategies of [[], null, ['oauth_other']]) {
    const {get, sendCode, calls} = await openPage({strategies})
    assert.equal(get('providerButtons').hidden, true)
    assert.equal(get('providerDivider').hidden, true)
    await sendCode()
    assert.equal(calls.create.strategy, 'email_code')
  }
})

test('only connected sign-in providers appear', async () => {
  const {get} = await openPage({strategies: ['oauth_github']})
  assert.equal(get('providerButtons').hidden, false)
  assert.equal(get('providerDivider').hidden, false)
  assert.equal(get('googleSignIn').hidden, true)
  assert.equal(get('microsoftSignIn').hidden, true)
  assert.equal(get('githubSignIn').hidden, false)
})

test('OAuth callbacks resume only the local dashboard, draft or encoded edit', async () => {
  for (const [path, destination] of [
    ['/contribute/mine?ci_auth=callback&redirect_url=https://outside.example', dashboard],
    ['/contribute?ci_auth=callback&returnTo=//outside.example', origin + '/contribute?resume=1'],
    ['/contribute?edit=id%26x%3D1%23end&ci_auth=callback', origin + '/contribute?edit=id%26x%3D1%23end']
  ]) {
    const {calls, get, done} = await openPage({path})
    await done
    const secure = destination + (destination.includes('?') ? '&' : '?') + 'ci_auth=secure'
    assert.deepEqual(calls.callback, {
      signInUrl:secure, signUpUrl:secure + '#/create',
      signInForceRedirectUrl:destination, signUpForceRedirectUrl:destination
    })
    assert.equal(get('authOptions').hidden, true)
    assert.equal(calls.login, undefined)
  }
})

test('a failed callback allows retry without displaying a raw provider error', async () => {
  const {get, nav, done} = await openPage({
    path:'/contribute?ci_auth=callback', callbackError:new Error('sensitive error details')
  })
  await done
  assert.equal(get('authOptions').hidden, false)
  assert.match(get('authError').textContent, /try again/)
  assert.doesNotMatch(get('authError').textContent, /sensitive/)
  assert.deepEqual(nav, [])
})

test('returning contributor can resend and verify a code before returning to the dashboard', async () => {
  const {get, calls, nav, signIn, sendCode, verify, expireCooldown} = await openPage()
  await sendCode()
  assert.deepEqual(calls.create, {identifier:email, strategy:'email_code'})
  assert.equal(get('codeEntry').hidden, false)
  assert.equal(get('resendCode').disabled, true)
  signIn.supportedFirstFactors = [{strategy:'email_code', emailAddressId:'address_A'}]
  signIn.prepareFirstFactor = async options => { calls.resend = {...options} }
  expireCooldown()
  assert.equal(get('resendCode').disabled, false)
  await get('resendCode').onclick()
  assert.deepEqual(calls.resend, {strategy:'email_code', emailAddressId:'address_A'})
  assert.deepEqual(nav, [])
  await verify()
  assert.deepEqual(calls.attempt, {strategy:'email_code', code:'123456'})
  assert.equal(calls.active, 'session_A')
  assert.equal(get('signinCode').value, '')
  assert.deepEqual(nav, [dashboard])
})

test('a new contributor verifies the signup email and returns to the original edit', async () => {
  const {calls, nav, signIn, signUp, sendCode, verify} = await openPage({path:'/contribute?edit=abc&redirect_url=//outside.example'})
  signIn.create = async () => { throw {errors:[{code:'form_identifier_not_found'}]} }
  signUp.create = async options => { calls.signup = {...options} }
  signUp.prepareEmailAddressVerification = async options => { calls.prepare = {...options} }
  signUp.attemptEmailAddressVerification = async options => {
    calls.verify = {...options}
    return {status:'complete', createdSessionId:'new_session'}
  }
  await sendCode()
  assert.deepEqual(calls.signup, {emailAddress:email})
  assert.deepEqual(calls.prepare, {strategy:'email_code'})
  assert.equal(calls.active, undefined)
  await verify()
  assert.deepEqual(calls.verify, {code:'123456'})
  assert.equal(calls.attempt, undefined)
  assert.equal(calls.active, 'new_session')
  assert.deepEqual(nav, [origin + '/contribute?edit=abc'])
})

test('an incorrect email code allows retry without activating a session', async () => {
  const {get, calls, nav, signIn, sendCode, verify} = await openPage()
  signIn.attemptFirstFactor = async () => { throw {errors:[{code:'form_code_incorrect'}]} }
  await sendCode()
  await verify()
  assert.match(get('authError').textContent, /try again/)
  assert.equal(get('verifyCode').disabled, false)
  assert.equal(get('codeEntry').hidden, false)
  assert.equal(calls.active, undefined)
  assert.deepEqual(nav, [])
})

test('extra factors and pending session tasks require the full security flow', async () => {
  for (const currentTask of [null, {key:'choose-organization'}]) {
    const {get, calls, nav, signIn, sendCode, verify} = await openPage({currentTask})
    if (!currentTask) signIn.attemptFirstFactor = async () => ({status:'needs_second_factor'})
    await sendCode()
    await verify()
    assert.equal(calls.active, currentTask ? 'session_A' : undefined)
    assert.equal(get('login').hidden, false)
    assert.equal(get('codeEntry').hidden, true)
    assert.equal(calls.login.forceRedirectUrl, dashboard)
    assert.equal(calls.login.signUpForceRedirectUrl, dashboard)
    assert.deepEqual(nav, [])
  }
})

test('sign-out clears the account and hides private views without interrupting the redirect', async () => {
  const {get, done, calls, nav} = await openPage({signedIn:true})
  await done
  assert.equal(get('library').hidden, false)
  assert.equal(get('logout').hidden, false)
  get('accountOpen').onclick()
  assert.equal(get('accountAddress').textContent, email)
  await get('logout').onclick()
  assert.equal(get('accountAddress').textContent, '')
  assert.equal(get('account').hidden, true)
  assert.equal(get('logout').hidden, true)
  assert.equal(get('library').hidden, true)
  assert.equal(get('editor').hidden, true)
  assert.equal(calls.load.afterSignOutUrl, origin + '/contribute')
  assert.equal(calls.logout.redirectUrl, origin + '/contribute')
  assert.deepEqual(nav, [])
})

test('a delayed owner response cannot reopen My listings after sign-out', async () => {
  let finish
  const page = await openPage({signedIn:true, fetch:() => new Promise(resolve => { finish = resolve })})
  page.signOut()
  finish(response('Old user listing'))
  await page.done
  assert.equal(page.get('library').hidden, true)
  assert.match(page.get('loading').textContent, /account changed/)
})
