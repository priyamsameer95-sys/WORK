import { test } from 'node:test'
import assert from 'node:assert/strict'
import handler from './api/auth.mjs'

test('the login proxy only forwards production sign-in traffic and keeps sessions private', async t => {
  const env = {VERCEL_ENV:'production', CLERK_PUBLISHABLE_KEY:'pk_live_fixture', CLERK_SECRET_KEY:'sk_live_fixture'}
  const original = Object.fromEntries(Object.keys(env).map(k => [k, process.env[k]]))
  Object.assign(process.env, env)
  t.after(() => {
    for (const [key,value] of Object.entries(original)) {
      if (value == null) delete process.env[key]
      else process.env[key] = value
    }
  })
  const calls = []
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({url,options})
    const res = new Response(null, {status:302, headers:{location:'https://frontend-api.clerk.dev/v1/next'}})
    res.headers.append('set-cookie','one=1; Secure')
    res.headers.append('set-cookie','two=2; Secure')
    return res
  })
  const site = 'https://commonindices.com'
  const headers = {'x-vercel-forwarded-for':'192.0.2.25', 'x-vercel-id':'private',
    cookie:'__Host-ci-requests=private; __Host-ci-admin=private; provider=ok'}
  for (const url of [site+'/api/auth', site+'/record', 'https://example.org/auth/v1/environment']) {
    assert.equal((await handler.fetch(new Request(url, {headers}))).status,404)
  }
  assert.equal(calls.length,0)
  const response = await handler.fetch(new Request(site+'/api/auth?__ci_path=v1%2Fclient&test=1&path=v1%2Fclient', {
    method:'POST', body:'example', headers
  }))
  assert.equal(calls[0].url,'https://frontend-api.clerk.dev/v1/client?test=1')
  assert.equal(calls[0].options.redirect,'manual')
  assert.equal(calls[0].options.headers.get('clerk-proxy-url'),site+'/auth')
  assert.equal(calls[0].options.headers.get('x-forwarded-for'),'192.0.2.25')
  assert.equal(calls[0].options.headers.has('x-vercel-id'),false)
  assert.equal(calls[0].options.headers.get('cookie').trim(),'provider=ok')
  assert.equal(response.headers.get('location'),site+'/auth/v1/next')
  assert.equal(response.headers.getSetCookie().length,2)
  assert.match(response.headers.get('cache-control'),/no-store/)
  assert.equal(response.headers.has('clerk-secret-key'),false)
  await handler.fetch(new Request(site+'/auth/v1/oauth_callback?state=fixture&path=v1%2Foauth_callback',{headers}))
  assert.equal(calls[1].url,'https://frontend-api.clerk.dev/v1/oauth_callback?state=fixture')
})
