'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const script = readFileSync(__dirname + '/signin.js','utf8');
const origin = 'https://commonindices.com';
function simulate() {
  const store = new Map();
  const storage = {setItem:(k,v)=>store.set(k,v),getItem:k=>store.get(k),removeItem:k=>store.delete(k)};
  const exchanges = [], revocations = [], redirects = [], google = [];
  const provider = {
    load:async()=>{},
    client:{signIn:{authenticateWithRedirect:async options=>google.push(options)}},
    signOut:async ({sessionId,redirectUrl})=>{
      revocations.push(sessionId);
      provider.session = null;
      redirects.push(redirectUrl);
    },
    handleRedirectCallback:async opts=>redirects.push(opts.signInForceRedirectUrl)
  };
  function signIn(id) {
    provider.session = {id,getToken:async()=>id};
  }
  async function open(mode='login',url=origin+'/admin') {
    const address = new URL(url);
    address.replace = value=>redirects.push(value);
    const parts = {feedback:{classList:{remove(){},toggle(){}}},google:{addEventListener:(event,fn)=>parts.click=fn},label:{}};
    const document = {body:{dataset:{adminLogin:mode,issuer:'https://fixture.clerk.accounts.dev',key:'test'}},
      head:{append:node=>node.onload()},createElement:()=>({dataset:{}}),getElementById:id=>parts[id]};
    const window = {Clerk:provider,addEventListener(){}};
    const fetch = async (path,opts)=>{
      assert.equal(path,'/admin/session');
      exchanges.push(opts.headers.Authorization);
      const ok = opts.headers.Authorization==='Bearer correct';
      return {ok,status:ok?200:403,json:async()=>({ok})};
    };
    vm.runInNewContext(script,{document,window,location:address,history:{replaceState(){}},sessionStorage:storage,
      localStorage:storage,fetch,URLSearchParams,Date});
    await new Promise(resolve=>setImmediate(resolve));
    return parts;
  }
  return {open,signIn,store,exchanges,revocations,redirects,google};
}

test('denial, retry, Google chooser, correct sign-in and sign-out in one tab',async()=>{
  const browser=simulate();
  browser.signIn('wrong');
  const denial=await browser.open('complete');
  assert.equal(denial.label.textContent,'Choose another Google account');
  assert.match(denial.feedback.textContent,/doesn’t have admin access/);
  assert.deepEqual(browser.exchanges,['Bearer wrong']);
  const refresh=await browser.open();
  assert.equal(refresh.label.textContent,'Choose another Google account');
  await refresh.click();
  assert.deepEqual(browser.revocations,['wrong']);
  assert.equal(browser.redirects[0],origin+'/admin?choose=1');
  await browser.open('login',browser.redirects[0]);
  assert.equal(browser.google.length,1);
  assert.equal(browser.google[0].strategy,'oauth_google');
  assert.equal(browser.google[0].redirectUrlComplete,origin+'/admin/complete');
  assert.deepEqual(browser.exchanges,['Bearer wrong']);
  browser.signIn('correct');
  await browser.open('callback');
  await browser.open('complete');
  assert.deepEqual(browser.exchanges,['Bearer wrong','Bearer correct']);
  assert.equal(browser.redirects.at(-1),origin+'/admin');
  assert.equal(browser.store.has('ci.admin.denied'),false);
  await browser.open('out');
  assert.deepEqual(browser.revocations,['wrong','correct']);
});

test('signing in with an existing session never resubmits it or starts a redirect loop',async()=>{
  const b=simulate();
  b.signIn('previous');
  const page=await b.open();
  await page.click();
  b.signIn('stale');
  const failed=await b.open('login',b.redirects[0]);
  assert.match(failed.feedback.textContent,/still active/);
  assert.deepEqual(b.exchanges,[]);
  assert.equal(b.revocations.length,1);
  assert.equal(b.google.length,0);
});

test('the original case is restored only for known local routes',async()=>{
  const b=simulate();
  await b.open('login',origin+'/admin/2');
  b.signIn('correct');
  await b.open('complete');
  assert.equal(b.redirects.at(-1),origin+'/admin/2');
  b.store.set('ci.admin.target','https://elsewhere.example');
  await b.open('complete');
  assert.equal(b.redirects.at(-1),origin+'/admin');
});
