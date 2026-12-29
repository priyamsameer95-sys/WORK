import '/contribute/botid-client.js'

const button = document.querySelector('button')
const status = document.querySelector('[role="status"]')

button.addEventListener('click', async () => {
  button.disabled = true
  status.textContent = 'Checking this browser…'
  try {
    const response = await fetch('/api/contribution-botid', {
      method: 'POST',
      headers: {Authorization: 'Bearer preview.basic.fixture'},
      body: new URLSearchParams({kind: 'fixture'}),
      cache: 'no-store',
    })
    const result = await response.json()
    status.textContent = response.ok && typeof result.proof === 'string'
      ? 'Vercel BotID Basic accepted this browser.'
      : `Browser check returned HTTP ${response.status}.`
  } catch {
    status.textContent = 'The browser check did not complete.'
  } finally {
    button.disabled = false
  }
})
