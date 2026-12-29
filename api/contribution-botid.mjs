import {createHash, createHmac} from 'node:crypto'
import {checkBotId} from 'botid/server'

const maxFormBytes = 32_768
const lifetimeSeconds = 60

function reply(body, status = 200) {
  return Response.json(body, {status, headers: {'Cache-Control': 'private, no-store'}})
}

function isPublisherOrigin(url, settings) {
  if (url.protocol !== 'https:') return false
  if (settings.VERCEL_ENV === 'production') {
    return ['commonindices.com', 'www.commonindices.com'].includes(url.host)
  }
  return settings.VERCEL_ENV === 'preview' &&
    [settings.VERCEL_URL, settings.VERCEL_BRANCH_URL].includes(url.host)
}

const hash = value => createHash('sha256').update(value).digest('hex')

function makeProof(secret, origin, authorization, bytes) {
  const expires = Math.floor(Date.now() / 1000) + lifetimeSeconds
  // Bind this verdict to one origin, Clerk bearer and exact publication body.
  const payload = JSON.stringify(['ci-contribution-botid-v1', expires, origin, hash(authorization), hash(bytes)])
  const digest = createHmac('sha256', Buffer.from(secret, 'hex')).update(payload).digest('hex')
  return `${expires}.${digest}`
}

async function readFormBytes(body) {
  const chunks = []
  let length = 0
  if (!body) return null
  for await (const chunk of body) {
    length += chunk.byteLength
    if (length > maxFormBytes) return null
    chunks.push(chunk)
  }
  return length ? Buffer.concat(chunks, length) : null
}

export default {
  async fetch(request) {
    const url = new URL(request.url)
    const settings = process.env
    const secret = settings.CI_CONTRIBUTOR_BOTID_SECRET ?? ''
    if (!secret || !isPublisherOrigin(url, settings)) return reply({error: 'Page unavailable.'}, 404)
    if (!/^[a-f0-9]{64}$/.test(secret)) return reply({error: 'Verification is temporarily unavailable.'}, 503)
    if (request.method !== 'POST') return reply({error: 'Use POST.'}, 405)
    if (request.headers.get('origin') !== url.origin) return reply({error: 'Open Common Indices to submit this form.'}, 403)
    const authorization = request.headers.get('authorization') ?? ''
    if (!/^Bearer [\w-]+\.[\w-]+\.[\w-]+$/.test(authorization) || authorization.length > 8192) {
      return reply({error: 'Please sign in again.'}, 401)
    }
    const type = request.headers.get('content-type')?.split(';', 1)[0].trim()
    if (type !== 'application/x-www-form-urlencoded') return reply({error: 'Expected form data.'}, 415)

    try {
      const bytes = await readFormBytes(request.body)
      if (!bytes) return reply({error: 'Check the form size.'}, 413)
      const verdict = await checkBotId({developmentOptions: {isDevelopment: false}, advancedOptions: {checkLevel: 'basic'}})
      if (verdict.isBot !== false || verdict.isVerifiedBot || verdict.bypassed) {
        return reply({error: 'Browser verification failed. Reload the page and try publishing again.'}, 403)
      }
      return reply({proof: makeProof(secret, url.origin, authorization, bytes)})
    } catch {
      // Keep credentials, browser challenge data and contributor inputs out of logs.
      console.warn('Contribution browser verification unavailable')
      return reply({error: 'Verification is temporarily unavailable. Try again.'}, 503)
    }
  }
}
