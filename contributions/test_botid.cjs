const assert = require('node:assert/strict')
const {createHash, createHmac} = require('node:crypto')
const {test} = require('node:test')

test('the BotID adapter issues an exact body proof only for a successful Basic check', async t => {
  const {default: handler} = await import('../api/contribution-botid.mjs')
  const origin = 'https://commonindices.com'
  const url = origin + '/api/contribution-botid'
  const authorization = 'Bearer fixture.session.token'
  const body = 'title=Fictional+contribution'
  const secret = 'f0'.repeat(32)
  const requestContext = Symbol.for('@vercel/request-context')
  const saved = [process.env.VERCEL_ENV, process.env.CI_CONTRIBUTOR_BOTID_SECRET, globalThis[requestContext]]
  process.env.VERCEL_ENV = 'production'
  process.env.CI_CONTRIBUTOR_BOTID_SECRET = secret
  globalThis[requestContext] = {get: () => ({
    headers: {authorization, 'x-vercel-oidc-token': 'fixture', host: 'commonindices.com',
      'x-is-human': 'fixture', 'x-path': '/api/contribution-botid', 'x-method': 'POST'},
    url,
    mutateResponseHeadersBeforeFlush: () => {},
  })}
  t.after(() => {
    for (const [index, name] of ['VERCEL_ENV', 'CI_CONTRIBUTOR_BOTID_SECRET'].entries()) {
      if (saved[index] === undefined) delete process.env[name]
      else process.env[name] = saved[index]
    }
    if (saved[2] === undefined) delete globalThis[requestContext]
    else globalThis[requestContext] = saved[2]
  })
  let result = {isBot: false, isVerifiedBot: false}
  const checker = t.mock.method(globalThis, 'fetch', async (endpoint, options) => {
    assert.match(endpoint, /^https:\/\/api\.vercel\.com\/bot-protection\//)
    const payload = JSON.parse(options.body)
    assert.equal(payload.forceCheckLevel, 'basic')
    assert.ok(!options.body.includes(authorization))
    assert.ok(!options.body.includes(body))
    return Response.json(result)
  })
  const input = (opts = {}) => new Request(url, {method:'POST', body, headers:{
    origin, authorization, 'content-type':'application/x-www-form-urlencoded', ...opts,
  }})

  assert.equal((await handler.fetch(input({origin: 'https://example.org'}))).status, 403)
  assert.equal((await handler.fetch(input({authorization: ''}))).status, 401)
  assert.equal(checker.mock.callCount(), 0)

  const response = await handler.fetch(input())
  assert.equal(response.status, 200)
  const {proof} = await response.json()
  const [expiry, signature] = proof.split('.')
  const hash = value => createHash('sha256').update(value).digest('hex')
  const expected = JSON.stringify(['ci-contribution-botid-v1', Number(expiry), origin, hash(authorization), hash(body)])
  assert.equal(signature, createHmac('sha256', Buffer.from(secret, 'hex')).update(expected).digest('hex'))
  assert.equal(response.headers.get('cache-control'), 'private, no-store')

  result = {isBot: true}
  assert.equal((await handler.fetch(input())).status, 403)
  result = {isBot: false, isVerifiedBot: true}
  assert.equal((await handler.fetch(input())).status, 403)
  result = {isBot: false, bypassed: true}
  assert.equal((await handler.fetch(input())).status, 403)
  result = {error: 'unavailable'}
  assert.equal((await handler.fetch(input())).status, 403)

  delete process.env.CI_CONTRIBUTOR_BOTID_SECRET
  assert.equal((await handler.fetch(input())).status, 404)
})
