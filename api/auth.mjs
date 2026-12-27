// Only forward the login subtree. No change to the public catalog or its cache.
import { isIP } from 'node:net'
import { clerkFrontendApiProxy } from '@clerk/backend/proxy'

const origin = 'https://commonindices.com'
const proxyPath = '/auth'
const plain = status => new Response(null, {
  status, headers: {'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex'}
})

export default {
  async fetch(request) {
    const url = new URL(request.url)
    if (process.env.VERCEL_ENV !== 'production' || url.origin !== origin ||
        !process.env.CLERK_SECRET_KEY?.startsWith('sk_live_') ||
        !process.env.CLERK_PUBLISHABLE_KEY?.startsWith('pk_live_')) return plain(404)
    if (!['GET','HEAD','POST','PUT','PATCH','DELETE','OPTIONS'].includes(request.method)) return plain(405)

    // Vercel may preserve the public path or supply it as a rewrite parameter.
    if (url.pathname === '/api/auth' && url.searchParams.has('__ci_path')) {
      url.pathname = proxyPath + '/' + url.searchParams.get('__ci_path')
    }
    // Vercel also passes the named :path* capture as a query field. Clerk
    // rejects that routing metadata on POST, including OAuth starts.
    for (const param of ['__ci_path','path']) {
      if (url.searchParams.has(param)) url.searchParams.delete(param)
    }
    if (url.pathname !== proxyPath && !url.pathname.startsWith(proxyPath + '/')) return plain(404)

    const headers = new Headers(request.headers)
    // Our private request cookies do not belong at the external login provider.
    if (headers.has('cookie')) {
      const remaining = headers.get('cookie').split(';').filter(pair =>
        !/^__Host-ci-(admin|requests)=/.test(pair.trim())).join(';')
      if (remaining.trim()) headers.set('cookie', remaining)
      else headers.delete('cookie')
    }
    const ip = (headers.get('x-vercel-forwarded-for') || headers.get('x-real-ip') ||
      headers.get('x-forwarded-for') || '').split(',')[0].trim()
    if (!isIP(ip)) return plain(400)
    for (const key of [...headers.keys()]) {
      if (/^(?:x-vercel-|x-forwarded-|cf-|clerk-|forwarded$|x-real-ip$|connection$|host$)/i.test(key)) headers.delete(key)
    }
    headers.set('x-real-ip', ip)
    headers.set('x-forwarded-for', ip)
    const safe = new Request(url, {method: request.method, headers,
      ...(request.body ? {body: request.body, duplex: 'half'} : {})})
    const response = await clerkFrontendApiProxy(safe, {
      proxyPath, fapiUrl: 'https://frontend-api.clerk.dev',
    })
    response.headers.set('cache-control', 'private, no-store')
    response.headers.set('x-robots-tag', 'noindex, nofollow')
    response.headers.delete('vercel-cdn-cache-control')
    response.headers.delete('cdn-cache-control')
    response.headers.delete('clerk-secret-key')
    return response
  }
}
