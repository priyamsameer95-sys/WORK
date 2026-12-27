'use strict'

// Standalone Clerk JS adapter. The editor never receives codes or OAuth tokens.
const contributorAuth = (() => {
  const el = id => document.getElementById(id)
  const message = (id, value) => { el(id).textContent = value }

  function account(clerk) {
    const trigger = el('accountOpen')
    const panel = el('accountPanel')
    el('account').hidden = false
    el('logout').hidden = false
    el('mine').hidden = false
    function toggle(open) {
      trigger.setAttribute('aria-expanded', String(open))
      panel.hidden = !open
      const user = open && clerk.user
      message('accountName', user ? user.fullName || user.username || 'Your account' : '')
      message('accountAddress', user ? user.primaryEmailAddress?.emailAddress || '' : '')
    }
    trigger.onclick = () => toggle(panel.hidden)
    document.addEventListener('click', event => {
      if (!panel.hidden && !el('account').contains(event.target)) toggle(false)
    })
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !panel.hidden) {
        toggle(false)
        trigger.focus()
      }
    })
    el('accountSettings').onclick = () => {
      toggle(false)
      clerk.openUserProfile()
    }
    el('logout').onclick = async () => {
      toggle(false)
      message('logoutError', '')
      el('logout').disabled = true
      message('logout', 'Signing out…')
      try {
        await clerk.signOut({redirectUrl: location.origin + '/contribute'})
      } catch {
        message('logoutError', 'Couldn’t sign out. Please try again.')
        message('logout', 'Sign out')
        el('logout').disabled = false
      }
    }
    return () => {
      toggle(false)
      el('account').hidden = true
      el('logout').hidden = true
      el('mine').hidden = true
    }
  }

  function errorMessage(error) {
    const code = error.errors?.[0]?.code
    if (code === 'form_code_incorrect') return 'That code didn’t match. Check the six digits and try again.'
    if (code === 'verification_expired') return 'That code expired. Request a new code.'
    if (code === 'form_identifier_invalid' || code === 'form_param_format_invalid') return 'Check your email address and try again.'
    if (error.status === 429 || code === 'too_many_requests') return 'Too many attempts. Wait a few minutes before trying again.'
    return 'We couldn’t complete sign-in. Please try again.'
  }

  // Only use the two known editor routes. Never accept a return URL from the query string.
  function show(clerk, {route, edit, mode}) {
    const manage = route === '/contribute/mine' || !!edit
    const destination = location.origin + route + (edit ? '?edit=' + encodeURIComponent(edit)
      : manage ? '' : '?resume=1')
    const authURL = mode => destination + (destination.includes('?') ? '&' : '?') + 'ci_auth=' + mode
    const title = manage ? 'Sign in to manage your listings' : 'Sign in to contribute'
    const intro = manage ? 'Sign in with the account you used to publish on Common Indices.'
      : 'Publish an API or dataset and manage your listings in one place.'
    el('mine').hidden = true
    const providers = {google: 'Google', github: 'GitHub', microsoft: 'Microsoft'}
    const controls = ['sendCode', 'verifyCode', 'changeEmail', 'resendCode', 'secureSignIn',
      'signinEmail', 'signinCode', ...Object.keys(providers).map(key => key + 'SignIn')]
    let busy = false
    let signup = false
    let cooldown
    const email = el('signinEmail')
    const code = el('signinCode')
    el('auth').hidden = false
    el('editor').hidden = el('library').hidden = true
    function view(step, heading, copy) {
      el('authOptions').hidden = step !== 'options'
      el('codeEntry').hidden = step !== 'code'
      el('secureSignIn').hidden = !!document.documentElement.dataset.proxy || step === 'secure' || step === 'callback'
      message('authTitle', heading)
      message('authIntro', copy)
      message('authProgress', '')
      message('authError', '')
      document.title = heading + ' · Common Indices'
      el('authTitle').focus()
    }
    function options() {
      code.value = ''
      view('options', title, intro)
    }
    // Retain the full security flow for extra factors, account recovery, and
    // in-flight hash callbacks from the original sign-in screen.
    function secure() {
      code.value = ''
      view('secure', 'Continue signing in', 'Complete the remaining steps to return to Common Indices.')
      el('login').hidden = false
      clerk.mountSignIn(el('login'), {
        routing: 'hash', forceRedirectUrl: destination, signUpForceRedirectUrl: destination, withSignUp: true
      })
    }
    async function run(status, action) {
      if (busy) return
      busy = true
      for (const id of controls) el(id).disabled = true
      message('authProgress', status)
      message('authError', '')
      try {
        await action()
      } catch (error) {
        message('authError', errorMessage(error))
      } finally {
        busy = false
        for (const id of controls) el(id).disabled = false
        el('resendCode').disabled = !!cooldown
        message('authProgress', '')
        if (!el('codeEntry').hidden) {
          code.focus()
          code.select()
        }
      }
    }
    // Read only presentation hints from the loaded SDK. If the SDK changes,
    // email and the built-in sign-in fallback remain available.
    const strategies = clerk.__internal_environment?.userSettings?.authenticatableSocialStrategies
    let hasSocial = false
    for (const [key, name] of Object.entries(providers)) {
      const strategy = 'oauth_' + key
      const button = el(key + 'SignIn')
      button.hidden = !Array.isArray(strategies) || !strategies.includes(strategy)
      if (button.hidden) continue
      hasSocial = true
      button.onclick = () => run('Opening ' + name + '…', () =>
        clerk.client.signIn.authenticateWithRedirect({
          strategy,
          redirectUrl: authURL('callback'),
          redirectUrlComplete: destination
        }))
    }
    el('providerButtons').hidden = !hasSocial
    // Production keeps its password requirement. Let the full sign-in
    // component handle any extra factors rather than starting a code-only signup.
    const useFullEmail = !!document.documentElement.dataset.proxy
    el('emailEntry').hidden = useFullEmail
    el('providerDivider').hidden = !hasSocial || useFullEmail

    async function sendCode(resend) {
      if (!resend) {
        signup = false
        try {
          await clerk.client.signIn.create({identifier: email.value.trim(), strategy: 'email_code'})
        } catch (error) {
          if (error.errors?.[0]?.code !== 'form_identifier_not_found') throw error
          signup = true
          await clerk.client.signUp.create({emailAddress: email.value.trim()})
        }
      }
      if (signup) {
        await clerk.client.signUp.prepareEmailAddressVerification({strategy: 'email_code'})
      } else if (resend) {
        const signIn = clerk.client.signIn
        const factor = signIn.supportedFirstFactors?.find(f => f.strategy === 'email_code')
        if (!factor) return secure()
        await signIn.prepareFirstFactor({strategy: 'email_code', emailAddressId: factor.emailAddressId})
      }
      code.value = ''
      view('code', 'Check your email', 'Enter the code sent to ' + email.value.trim() + '.')
      clearTimeout(cooldown)
      cooldown = setTimeout(() => {
        cooldown = null
        if (!busy) el('resendCode').disabled = false
      }, 30000)
    }
    el('emailEntry').onsubmit = event => {
      event.preventDefault()
      return run('Sending your code…', () => sendCode(false))
    }
    el('resendCode').onclick = () => run('Sending a new code…', () => sendCode(true))
    el('changeEmail').onclick = () => {
      options()
      email.focus()
    }
    el('codeEntry').onsubmit = event => {
      event.preventDefault()
      return run('Verifying your code…', async () => {
        const result = signup
          ? await clerk.client.signUp.attemptEmailAddressVerification({code: code.value})
          : await clerk.client.signIn.attemptFirstFactor({strategy: 'email_code', code: code.value})
        code.value = ''
        if (result.status !== 'complete' || !result.createdSessionId) return secure()
        await clerk.setActive({session: result.createdSessionId})
        if (!clerk.session || clerk.session.currentTask) return secure()
        location.replace(destination)
      })
    }
    el('secureSignIn').onclick = secure
    window.scrollTo(0, 0)
    if (mode === 'callback') {
      view('callback', 'Signing you in', 'Returning to Common Indices…')
      return clerk.handleRedirectCallback({
        signInUrl: authURL('secure'), signUpUrl: authURL('secure') + '#/create',
        signInForceRedirectUrl: destination, signUpForceRedirectUrl: destination
      }).catch(error => {
        options()
        const blocked = error?.errors?.some(e => e.code === 'action_blocked')
        message('authError', blocked ? 'Browser verification didn’t finish. Allow the security check, then try again.'
          : 'Sign-in didn’t finish. Please try again.')
      })
    }
    if (mode === 'secure' || location.hash.startsWith('#/') || (useFullEmail && !hasSocial)) return secure()
    options()
  }
  return {show, account}
})()
