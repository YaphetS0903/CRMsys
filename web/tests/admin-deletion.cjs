const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require(process.env.CRM_PLAYWRIGHT_PATH || 'playwright')

const origin = 'http://127.0.0.1:5180'
const artifactDir = path.resolve(__dirname, '../test-artifacts/admin-deletion-20261028')
const customer = {
  id: 10, customer_no: 'C0010', name: '测试公司', follow_status: '成交', in_pool: 0,
  owner_id: 2, owner_name: '招商经理', contact: '联系人', phone: '13800138000',
  industry: '制造业', create_time: '2026-10-28 09:00', type: 'B', source: '独立开发',
}
const contract = {
  id: 20, customer_id: 10, contract_no: 'HT0020', title: '测试合同',
  customer_name: customer.name, amount: 1000, approval_status: '已通过',
  status: '执行中', start_date: '2026-10-28', owner_name: '招商经理',
}

async function runCase(browser, route, role, viewport, screenshot = true) {
  const context = await browser.newContext({ viewport })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let deleted = false
  let attempts = 0
  let failDelete = false
  await context.addInitScript(role => {
    localStorage.setItem('crm_token', 'local-ui-test')
    localStorage.setItem('crm_user', JSON.stringify({ id: role === 'admin' ? 1 : 2, role, username: role, display_name: role }))
  }, role)
  await context.route(`${origin}/api/**`, async requestRoute => {
    const request = requestRoute.request()
    const url = new URL(request.url())
    const target = route.includes('contract') ? '/api/crm/contracts/20' : '/api/crm/customers/10'
    if (request.method() === 'DELETE') {
      assert.equal(url.pathname, target)
      assert.equal(role, 'admin')
      attempts += 1
      if (failDelete) return requestRoute.fulfill({ status: 500, json: { detail: '删除失败，请稍后重试' } })
      deleted = true
      return requestRoute.fulfill({ json: { ok: true } })
    }
    if (url.pathname === '/api/crm/contracts') return requestRoute.fulfill({ json: deleted ? [] : [contract] })
    if (url.pathname === '/api/crm/customers/10') return requestRoute.fulfill({ json: customer })
    if (url.pathname.startsWith('/api/crm/customers')) {
      return requestRoute.fulfill({ json: { total: deleted ? 0 : 1, list: deleted ? [] : [customer] } })
    }
    return requestRoute.fulfill({ json: [] })
  })
  await page.goto(`${origin}${route}`)
  await page.addStyleTag({ content: '*, *::before, *::after { animation-duration: 0s !important; transition-duration: 0s !important; }' })
  const label = route.includes('contract') ? contract.title : customer.name
  await page.getByText(label, { exact: true }).first().waitFor()
  const deleteButton = page.getByRole('button', { name: '删除', exact: true })
  if (role !== 'admin') {
    assert.equal(await deleteButton.count(), 0, `${route}: manager must not see new deletion controls`)
  } else {
    await deleteButton.waitFor({ state: 'visible' })
    if (screenshot) await page.screenshot({ path: path.join(artifactDir, `${route.replaceAll('/', '_')}-${viewport.width}.png`), fullPage: true })
    await deleteButton.click()
    const dialog = page.getByRole('dialog').filter({ hasText: '删除后无法恢复' })
    await dialog.waitFor()
    await dialog.getByRole('button', { name: '取消', exact: true }).click()
    await dialog.waitFor({ state: 'hidden' })
    assert.equal(attempts, 0, 'cancelling must not send a delete request')
    await deleteButton.click()
    await dialog.waitFor()
    if (screenshot) await page.screenshot({ path: path.join(artifactDir, `${route.replaceAll('/', '_')}-${viewport.width}-confirm.png`), fullPage: true })
    if (route === '/pool' && viewport.width === 1115) {
      failDelete = true
      await dialog.getByRole('button', { name: '确认删除', exact: true }).click()
      await page.getByText('删除失败，请稍后重试', { exact: true }).waitFor()
      assert.equal(deleted, false)
      await deleteButton.waitFor({ state: 'visible' })
      await page.waitForFunction(() => [...document.querySelectorAll('button')].some(b => b.textContent.trim() === '删除' && !b.disabled))
      failDelete = false
      await deleteButton.click()
      await dialog.waitFor()
    }
    await dialog.getByRole('button', { name: '确认删除', exact: true }).click()
    await page.waitForFunction(() => ![...document.querySelectorAll('.el-table__body .cell, .m-card .m-name')].some(e => e.textContent.trim() === '测试公司' || e.textContent.trim() === '测试合同'))
    assert.equal(deleted, true)
    assert.equal(await deleteButton.count(), 0)
  }
  assert.deepEqual(errors, [])
  await context.close()
  console.log(`PASS ${role} ${route} ${viewport.width}px`)
}

async function main() {
  await fs.mkdir(artifactDir, { recursive: true })
  const browser = await chromium.launch({ executablePath: process.env.CRM_CHROMIUM_PATH, headless: true })
  try {
    for (const role of process.env.CRM_SNAPSHOT_ONLY ? ['admin'] : ['admin', 'manager']) {
      for (const route of ['/won', '/pool', '/contract']) await runCase(browser, route, role, { width: 1115, height: 898 })
      for (const route of ['/m/won', '/m/pool', '/m/contract']) await runCase(browser, route, role, { width: 390, height: 844 })
    }
    if (!process.env.CRM_SNAPSHOT_ONLY) {
      for (const route of ['/won', '/pool', '/contract']) await runCase(browser, route, 'admin', { width: 1440, height: 960 }, false)
    }
  } finally { await browser.close() }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
