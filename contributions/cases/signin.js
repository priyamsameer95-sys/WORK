'use strict';
(() => {
  const data = document.body.dataset;
  const button = document.getElementById('google');
  const label = document.getElementById('label');
  const feedback = document.getElementById('feedback');
  const root = location.origin + '/admin';
  const callback = root + '/callback';
  const complete = root + '/complete';
  const switching = 'ci.admin.choose';
  const rejected = 'ci.admin.denied';
  const target = 'ci.admin.target';
  const privatePath = /^\/admin\/(?:alerts|[1-9][0-9]{0,15})$/;
  if (data.adminLogin==='login' && privatePath.test(location.pathname))
    sessionStorage.setItem(target,location.pathname);
  if (data.adminLogin==='out') {
    sessionStorage.removeItem(target);
    try { localStorage.setItem('ci.admin.signout',String(Date.now())); } catch {}
  }
  let sdk;
  function script(file, key) {
    return new Promise((resolve, reject) => {
      const tag = document.createElement('script');
      tag.crossOrigin = 'anonymous';
      if (key) tag.dataset.clerkPublishableKey = key;
      if (key && data.proxy) tag.dataset.clerkProxyUrl = data.proxy;
      tag.onload = resolve;
      tag.onerror = reject;
      tag.src = (data.proxy || data.issuer) + '/npm/@clerk/' + file;
      document.head.append(tag);
    });
  }
  async function load() {
    await Promise.all([script('ui@1/dist/ui.browser.js'),
      script('clerk-js@6/dist/clerk.browser.js',data.key)]);
    await window.Clerk.load({...(data.proxy ? {proxyUrl:data.proxy} : {}), ui:{ClerkUI:window.__internal_ClerkUICtor},afterSignOutUrl:root});
    return window.Clerk;
  }
  function reset(text, denied=false) {
    feedback.textContent = text;
    feedback.classList.toggle('denied',denied);
    label.textContent = denied ? 'Choose another Google account' : 'Continue with Google';
    button.disabled = false;
  }
  function denied() {
    sessionStorage.setItem(rejected,'1');
    history.replaceState(null,'',root);
    reset('This Google account doesn’t have admin access. Choose the site owner’s account to try again.',true);
  }
  async function check(clerk) {
    if (!clerk.session || clerk.session.currentTask) {
      reset('Google sign-in was not completed. Please try again.');
      return;
    }
    feedback.textContent = 'Verifying access…';
    const token = await clerk.session.getToken({skipCache:true});
    if (!token) throw Error();
    const response = await fetch('/admin/session', {
      method:'POST', headers:{Authorization:'Bearer ' + token},
      body:new URLSearchParams(),cache:'no-store',redirect:'error'
    });
    if (response.ok && (await response.json()).ok) {
      sessionStorage.removeItem(rejected);
      const requested = sessionStorage.getItem(target);
      sessionStorage.removeItem(target);
      location.replace(privatePath.test(requested) ? location.origin+requested : root);
      return;
    }
    if (response.status===403 || response.status===401) return denied();
    reset('We couldn’t verify access. Try again shortly.');
  }
  async function run(mode) {
    if (button.disabled) return;
    button.disabled = true;
    feedback.classList.remove('denied');
    feedback.textContent = mode==='out' ? 'Signing out…' : 'Opening secure sign-in…';
    try {
      const clerk = await (sdk ||= load());
      if (mode==='out') {
        sessionStorage.removeItem(switching);
        sessionStorage.removeItem(rejected);
        if (clerk.session) await clerk.signOut({sessionId:clerk.session.id,redirectUrl:root});
        else location.replace(root);
        return;
      }
      if (mode==='callback') {
        await clerk.handleRedirectCallback({
          signInUrl:root,signUpUrl:root,
          signInForceRedirectUrl:complete, signUpForceRedirectUrl:complete
        });
        return;
      }
      if (mode==='complete') return await check(clerk);
      // Never exchange an old session again on a retry. End only the current
      // app session. Google itself and other devices remain signed in.
      if (clerk.session) {
        if (mode==='choose') {
          reset('The previous session is still active. Try switching accounts again.',true);
          return;
        }
        sessionStorage.setItem(switching,'1');
        feedback.textContent = 'Switching accounts…';
        await clerk.signOut({sessionId:clerk.session.id,redirectUrl:root+'?choose=1'});
        return;
      }
      feedback.textContent = 'Opening Google…';
      await clerk.client.signIn.authenticateWithRedirect({
        strategy:'oauth_google', redirectUrl:callback, redirectUrlComplete:complete
      });
    } catch {
      sessionStorage.removeItem(switching);
      sdk = undefined;
      reset(mode==='out' ? 'Admin access ended. Return to the sign-in page to continue.'
        : 'Sign-in didn’t finish. Check your connection and try again.');
    }
  }
  button.addEventListener('click',()=>run('login'));
  if (data.adminLogin!=='login') run(data.adminLogin);
  else if (location.search==='?choose=1' && sessionStorage.getItem(switching)==='1') {
    sessionStorage.removeItem(switching);
    history.replaceState(null,'',root);
    run('choose');
  } else if (sessionStorage.getItem(rejected)==='1') denied();
  window.addEventListener('pageshow',e=>{
    if (e.persisted) location.replace(root);
  });
})();
