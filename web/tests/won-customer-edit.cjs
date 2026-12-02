const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require(process.env.CRM_PLAYWRIGHT_PATH || 'playwright')
const origin = 'http://127.0.0.1:5180'
const artifacts = path.resolve(__dirname, '../test-artifacts/won-edit-20261109')

async function scenario(browser, route, role, width, foreign = false) {
  const context = await browser.newContext({ viewport: { width, height: 898 } })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let customer = {
    id: 10, customer_no: 'C0010', name: '原成交公司', owner_id: foreign ? 3 : 2,
    owner_name: '招商经理', type: 'B', follow_status: '成交', in_pool: 0,
    source: '独立开发', industry: '制造业', area: 300, legal_representative: '原法人',
    credit_code: '', latest_follow: '原跟进', next_follow_at: '',
    contacts: [
      { id: 1, name: '其他联系人', mobile: '13900139000', is_primary: 0 },
      { id: 2, name: '主要联系人', title: '总经理', mobile: '13800138000', phone: '029-12345678', email: 'primary@example.com', is_primary: 1 }
    ]
  }
  let failSave = false
  let writes = 0
  let lastPayload
  await context.addInitScript(role => {
    localStorage.setItem('crm_token', 'local-ui-test')
    localStorage.setItem('crm_user', JSON.stringify({ id: role === 'admin' ? 1 : 2, role, username: role }))
  }, role)
  await context.route(`${origin}/api/**`, async handler => {
    const request = handler.request()
    const url = new URL(request.url())
    if (request.method() === 'PUT') {
      assert.equal(url.pathname, '/api/crm/customers/10')
      writes += 1
      if (failSave) return handler.fulfill({ status: 500, json: { detail: '保存失败，请稍后重试' } })
      lastPayload = request.postDataJSON()
      customer = { ...customer, ...lastPayload, contacts: [{ ...lastPayload.primary_contact, is_primary: 1 }] }
      return handler.fulfill({ json: customer })
    }
    if (url.pathname === '/api/crm/customers/10') return handler.fulfill({ json: customer })
    if (url.pathname === '/api/crm/customers/won') return handler.fulfill({ json: { total: 1, list: [customer] } })
    return handler.fulfill({ json: [] })
  })
  try {
    await page.goto(origin + route)
    await page.addStyleTag({ content: '*, *::before, *::after { animation-duration:0s !important; transition-duration:0s !important; }' })
    await page.getByText('原成交公司', { exact: true }).first().waitFor()
    const edit = page.getByRole('button', { name: '编辑', exact: true })
    if (foreign && role === 'manager') {
      assert.equal(await edit.count(), 0)
      return
    }
    await page.screenshot({ path: path.join(artifacts, `${role}-${width}-list.png`), fullPage: true })
    await edit.click()
    const dialog = page.getByRole('dialog', { name: '编辑成交客户', exact: true })
    const field = label => dialog.locator('.el-form-item').filter({ has: page.locator('.el-form-item__label', { hasText: new RegExp(`^${label}$`) }) }).locator('input, textarea').first()
    await field('联系人').waitFor()
    assert.equal(await field('联系人').inputValue(), '主要联系人')
    assert.equal(await field('固定电话').inputValue(), '029-12345678')
    assert.equal(await field('邮箱').inputValue(), 'primary@example.com')
    await field('客户名称').fill('取消后的公司')
    await dialog.getByRole('button', { name: '取消', exact: true }).click()
    assert.equal(writes, 0)
    await edit.click()
    await field('联系人').waitFor()
    assert.equal(await field('客户名称').inputValue(), '原成交公司')
    await field('客户名称').fill('修改后的成交公司')
    await field('手机号').fill('123')
    await dialog.getByRole('button', { name: '保存', exact: true }).click()
    await page.getByText('主要联系人手机号必须为 11 位中国大陆手机号。', { exact: true }).waitFor()
    await page.getByRole('button', { name: '我知道了', exact: true }).click()
    assert.equal(writes, 0)
    await field('手机号').fill('13800138001')
    await field('公司法人').fill('新法人')
    await field('统一社会信用代码').fill('12345678901234567a')
    await page.screenshot({ path: path.join(artifacts, `${role}-${width}-form.png`), fullPage: true })
    const saveBox = await dialog.getByRole('button', { name: '保存', exact: true }).boundingBox()
    assert(saveBox && saveBox.y >= 0 && saveBox.y + saveBox.height <= 898, 'Save must remain visible')
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    if (role === 'admin') {
      failSave = true
      await dialog.getByRole('button', { name: '保存', exact: true }).click()
      await page.getByText('保存失败，请稍后重试', { exact: true }).waitFor()
      assert.equal(await field('客户名称').inputValue(), '修改后的成交公司')
      failSave = false
    }
    await dialog.getByRole('button', { name: '保存', exact: true }).click()
    await dialog.waitFor({ state: 'hidden' })
    await page.getByText('修改后的成交公司', { exact: true }).first().waitFor()
    assert.equal(lastPayload.follow_status, '成交')
    assert.equal(lastPayload.next_follow_at, null)
    assert.equal(lastPayload.credit_code, '12345678901234567A')
    assert.equal(lastPayload.primary_contact.mobile, '13800138001')
    assert.equal(lastPayload.primary_contact.phone, '029-12345678')
    assert.equal(lastPayload.primary_contact.email, 'primary@example.com')
    assert.equal(lastPayload.area, 300)
    assert.deepEqual(errors, [])
  } finally { await context.close() }
}

async function main() {
  await fs.mkdir(artifacts, { recursive: true })
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CRM_CHROMIUM_PATH })
  try {
    for (const [route, width] of [['/won', 1115], ['/m/won', 390]]) {
      for (const role of ['admin', 'manager']) {
        await scenario(browser, route, role, width)
        console.log(`PASS ${role} ${route} editing, validation, cancellation, save`)
      }
      await scenario(browser, route, 'manager', width, true)
      console.log(`PASS manager ${route} hides editing for another owner`)
    }
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
