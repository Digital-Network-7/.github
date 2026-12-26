// One verified Server, a real WebApp browser and the portable MiniApp
// page controller. The identity adapter is in memory and never calls a provider.
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const [webRoot, miniRoot] = process.argv.slice(2).map(path => resolve(path))
const requireWeb = createRequire(resolve(webRoot, 'package.json'))
const { preview } = await import(pathToFileURL(requireWeb.resolve('vite')))
const { chromium, firefox } = requireWeb('@playwright/test')
const { verifiedServer } = await import(pathToFileURL(resolve(webRoot, 'tests/verified-server.ts')))
const { createPage, loopback, origin } = await import(pathToFileURL(resolve(miniRoot, 'scripts/loopback.mjs')))
const api = 'http://127.0.0.1:18700'
const headers = { Origin: origin }
assert.equal(origin, 'http://localhost:5173')

async function exercise(browserType, lab) {
  const browser = await browserType.launch()
  let mobile
  try {
    const context = await browser.newContext({ baseURL: origin, serviceWorkers: 'block' })
    await context.route('**/*', route => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort())
    const page = await context.newPage()
    page.setDefaultTimeout(10000)
    const post = async (path, data, status) => {
      const response = await page.request.post('/api/v1/auth/' + path, {
        data, headers, maxRedirects: 0, timeout: 8000,
      })
      assert.equal(response.status(), status)
      return response.json()
    }
    const subject = randomUUID()
    const name = 'elm' + randomUUID().slice(0, 8)
    const auxiliary_email = randomUUID() + '@example.invalid'
    const password = randomUUID()
    const { challenge_id, email } = await post('signup/start', { source: 'web', name, auxiliary_email }, 202)
    const { grant } = await post('signup/verify', { challenge_id, code: lab.code(auxiliary_email) }, 200)
    await post('signup/finish', { challenge_id, grant, password }, 201)
    const initial = await post('login', { email, password }, 200)
    let cookie = ''
    mobile = createPage((request, signal) =>
      loopback(api, cookie, token => { cookie = token })(request, signal),
      async () => lab.assertion(subject))
    const panel = () => mobile.data.accountPanel
    const act = async (action, fields) => {
      const event = { currentTarget: { dataset: { action, token: panel().token } }, detail: { value: fields } }
      if (fields) await mobile.accountSubmit(event)
      else await mobile.accountAction(event)
    }
    mobile.onLoad()
    await mobile.onShow()
    await mobile.manageAccount()
    assert.equal(panel().stage, 'welcome')
    const click = name => page.getByRole('button', { name, exact: true }).click()
    const fill = (name, value) => page.getByLabel(name, { exact: true }).fill(value)
    await page.goto('/')
    await click('账户 EL')
    await click('小程序绑定')
    await fill('当前密码', password)
    await click('生成绑定码')
    const code = await page.locator('.mini-entry').innerText()
    await act('link')
    await act('previewLink', { code })
    assert.equal(panel().stage, 'linkReview')
    assert.ok(panel().account === email && !panel().approval)
    await act('approveLink', { review: [email] })
    assert.equal(panel().stage, 'linkApproved')
    await act('linkedLogin')
    assert.ok(!cookie && panel().stage === 'linkApproved')
    await fill('小程序确认码', panel().approval)
    await fill('辅助邮箱验证码', lab.linkCode(auxiliary_email))
    await page.getByRole('checkbox', { name: /退出全部/ }).check()
    await click('确认绑定并退出')
    await page.getByRole('status').filter({ hasText: '小程序已绑定' }).waitFor()
    assert.equal((await page.request.get('/api/v1/auth/me', { headers })).status(), 401)
    assert.ok(!cookie)
    await act('linkedLogin')
    assert.ok(cookie && mobile.data.stage === 'ready' && !panel())
    const me = async () => fetch(api + '/api/v1/auth/me', {
      headers: { ...headers, Cookie: cookie }, redirect: 'error', signal: AbortSignal.timeout(6000),
    })
    const current = await (await me()).json()
    assert.ok(current.user.id === initial.user.id && current.user.email === email)
    assert.ok(current.csrf_token && current.csrf_token !== initial.csrf_token)
    await fill('邮箱', email)
    await fill('密码', password)
    await click('登录')
    await click('账户 EL')
    await click('小程序绑定')
    await page.getByText('已绑定小程序', { exact: true }).waitFor()
    assert.equal((await me()).status, 200)
  } finally {
    mobile?.onHide()
    mobile?.onUnload()
    await browser.close()
  }
}

const lab = await verifiedServer()
let site
try {
  site = await preview({ root: webRoot, envFile: false, logLevel: 'silent' })
  for (const engine of [chromium, firefox]) await exercise(engine, lab)
} finally {
  await site?.close()
  await lab.close()
}
