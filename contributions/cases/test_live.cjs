const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, 'live.js'), 'utf8');

// Independent documents with one origin, a controllable clock and no network.
function browser() {
  const locks = new Set(), channels = new Set(), calls = [];
  const manager = {
    async request(key, options, run) {
      assert.equal(options.ifAvailable, true);
      if (locks.has(key)) return run(null);
      locks.add(key);
      try { return await run({name:key}); } finally { locks.delete(key); }
    }
  };
  class Channel {
    constructor(key) { this.key = key; channels.add(this); }
    close() { channels.delete(this); }
    postMessage(data) {
      assert.ok(['expired','changed','current'].includes(data));
      for (const peer of channels) {
        if (peer !== this && peer.key === this.key) peer.onmessage({data});
      }
    }
  }
  function tab({inbox=true, hidden=false, share=true, deny=false}={}) {
    const events = {}, timers = new Map(), navigation = [];
    const signal = {dataset:{seq:'7',count:'1'},classList:{add(){},remove(){}}};
    const listen = (name,handler) => { events[name] = handler; };
    const document = {title:'Inbox',body:{},hidden,addEventListener:listen,
                      querySelector:()=>inbox ? signal : null};
    let now=0, next=0;
    const time = ms => { now += ms; };
    const api = {
      document, signal, navigation, events, time,
      status:200, seq:7,
      delay() {
        assert.equal(timers.size, 1);
        return [...timers.values()][0].ms;
      },
      async tick() {
        const [key, {fn, ms}] = timers.entries().next().value;
        timers.delete(key);
        time(ms);
        await fn();
      },
      pending:()=>timers.size,
    };
    const locks = deny ? {request:async()=>{ throw Error('disabled'); }} : manager;
    vm.runInNewContext(source, {
      document, window:{addEventListener:listen,BroadcastChannel:Channel}, navigator:share ? {locks} : {},
      BroadcastChannel:Channel, AbortSignal, performance:{now:()=>now},
      location:{replace:url=>navigation.push(url),reload:()=>navigation.push('reload')},
      setTimeout(fn,ms) { timers.set(++next,{fn,ms}); return next; },
      clearTimeout:id=>timers.delete(id),
      async fetch(url,options) {
        calls.push([url,options.cache]);
        if (api.wait) await api.wait;
        return {ok:api.status===200,status:api.status,json:async()=>({seq:api.seq})};
      },
    });
    return api;
  }
  return {tab,calls};
}

test('foreground, background and focus cadence use one timer', async () => {
  const {tab,calls} = browser();
  const a = tab();
  assert.equal(a.delay(),4000);
  a.document.hidden = true;
  a.events.visibilitychange();
  for (let i=0;i<60;i++) {
    assert.equal(a.delay(),60000);
    await a.tick();
  }
  assert.equal(calls.length,60);
  assert.deepEqual(calls[0],['/admin/pulse','no-store']);
  a.time(500);
  a.document.hidden = false;
  a.events.visibilitychange();
  a.events.focus();
  await new Promise(setImmediate);
  assert.equal(calls.length,61);
  assert.equal(a.delay(),4000);
  assert.equal(tab({inbox:false}).delay(),30000);
});

test('only one request per revision across tabs, with takeover after pagehide', async () => {
  const {tab,calls} = browser();
  const a = tab(), b = tab();
  await Promise.all([a.tick(),b.tick()]);
  assert.equal(calls.length,1);
  a.events.pagehide({persisted:false});
  assert.equal(a.pending(),0);
  await b.tick();
  assert.equal(calls.length,2);
  assert.equal(b.delay(),4000);
});

test('changes reload visible inboxes and hidden ones check on return', async () => {
  const {tab} = browser();
  const a = tab(), b = tab({hidden:true});
  a.seq = b.seq = 8;
  await a.tick();
  assert.deepEqual(a.navigation,['reload']);
  assert.deepEqual(b.navigation,[]);
  assert.match(b.document.title,/Updated/);
  b.document.hidden = false;
  b.events.visibilitychange();
  await new Promise(setImmediate);
  assert.deepEqual(b.navigation,['reload']);
});

test('expiry, explicit sign-out and back-forward cache clear private data', async () => {
  const {tab} = browser();
  const a = tab(), b = tab();
  a.status = 403;
  await a.tick();
  for (const page of [a,b]) {
    assert.equal(page.document.body.hidden,true);
    assert.deepEqual(page.navigation,['/admin']);
    assert.equal(page.pending(),0);
  }
  const c = tab();
  c.events.storage({key:'ci.admin.signout'});
  assert.equal(c.document.body.hidden,true);
  const d = tab();
  d.events.pagehide({persisted:true});
  assert.equal(d.document.body.hidden,true);
  d.events.pageshow({persisted:true});
  assert.deepEqual(d.navigation,['reload']);
});

test('unsupported or denied locks, transient errors and overlapping focus events', async () => {
  for (const config of [{share:false},{deny:true},{}]) {
    const {tab,calls} = browser();
    const a = tab(config);
    a.status=503;
    await a.tick();
    assert.equal(calls.length,1);
    assert.match(a.signal.textContent,/interrupted/);
    let finish;
    a.wait = new Promise(resolve=>{ finish=resolve; });
    a.status=200;
    const next = a.tick();
    a.time(500);
    a.events.focus();
    assert.equal(calls.length,2);
    finish();
    await next;
    assert.match(a.signal.textContent,/Watching/);
    assert.equal(a.delay(),4000);
  }
});
