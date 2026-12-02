const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require(process.env.CRM_PLAYWRIGHT_PATH || 'playwright')
const origin = 'http://127.0.0.1:5180'
const artifacts = path.resolve(__dirname, '../test-artifacts/contract-20261110')

async function run(browser, route, role, width) {
  const context = await browser.newContext({ viewport: { width, height: 898 }, acceptDownloads: true })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let creates = 0, uploads = 0, deletes = 0, fail = true, selectedWon = false
  let contract = null
  let attachments = []
  await context.addInitScript(role => {
    localStorage.setItem('crm_token', 'local-test')
    localStorage.setItem('crm_user', JSON.stringify({ id: role === 'admin' ? 1 : 2, role, username: role }))
  }, role)
  await context.route(`${origin}/api/**`, async handler => {
    const req = handler.request()
    const url = new URL(req.url())
    if (url.pathname === '/api/crm/contracts/customer-options') return handler.fulfill({ json: [{ id: 10, name: '已成交测试公司', follow_status: '成交' }] })
    if (url.pathname === '/api/crm/contracts' && req.method() === 'POST') {
      creates++
      const data = req.postDataJSON()
      selectedWon = data.customer_id === 10
      assert.equal(selectedWon, true)
      contract = { ...data, id: 20, approval_status: '已通过', customer_name: '已成交测试公司', contract_no: 'HT0020', owner_id: 2 }
      return handler.fulfill({ json: { ...contract, attachments: [] } })
    }
    if (url.pathname === '/api/crm/contracts/20' && req.method() === 'PUT') return handler.fulfill({ json: { ...contract, attachments } })
    if (url.pathname === '/api/crm/contracts/20/attachments' && req.method() === 'POST') {
      uploads++
      assert(req.postDataBuffer().includes(Buffer.from('%PDF-test')))
      if (fail) { fail = false; return handler.fulfill({ status: 500, json: { detail: '附件上传失败，请重试' } }) }
      const file = { id: 1, filename: '合同附件.pdf', size: 9 }
      attachments.push(file)
      return handler.fulfill({ json: file })
    }
    if (url.pathname === '/api/crm/contracts/20/attachments/1') {
      if (req.method() === 'DELETE') { deletes++; attachments = []; return handler.fulfill({ json: { ok: true } }) }
      return handler.fulfill({ contentType: 'application/octet-stream', body: Buffer.from('%PDF-test') })
    }
    if (url.pathname === '/api/crm/contracts') return handler.fulfill({ json: contract ? [{ ...contract, attachments }] : [] })
    return handler.fulfill({ json: [] })
  })
  try {
    await page.goto(origin + route)
    await page.addStyleTag({ content: '*,*::before,*::after { animation-duration:0s!important; transition-duration:0s!important; }' })
    await page.getByRole('button', { name: '新增合同', exact: true }).click()
    let dialog = page.getByRole('dialog')
    await dialog.locator('.el-select').first().click()
    await page.getByRole('option', { name: '已成交测试公司（已成交）', exact: true }).click()
    const field = name => dialog.locator('.el-form-item').filter({ has: page.locator('.el-form-item__label', { hasText: new RegExp(`^${name}$`) }) }).locator('input,textarea').first()
    await field('合同标题').fill('测试附件合同')
    await field('开始日期').fill('2026-11-10')
    await field('开始日期').press('Enter')
    const file = { name: '合同附件.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-test') }
    await dialog.locator('input[type=file]').setInputFiles(file)
    await dialog.getByText('合同附件.pdf', { exact: true }).waitFor()
    const save = () => dialog.getByRole('button', { name: route === '/contract' ? '确定' : '保存', exact: true })
    await page.screenshot({ path: path.join(artifacts, `${role}-${width}-new.png`), fullPage: true })
    const box = await save().boundingBox()
    assert(box.y >= 0 && box.y + box.height <= 898)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    await save().click()
    await page.getByText('合同已保存，部分附件处理失败。请保留此窗口，重新点击保存以重试附件。', { exact: true }).waitFor()
    assert.equal(creates, 1)
    await save().click()
    await dialog.waitFor({ state: 'hidden' })
    assert.equal(creates, 1, 'Retry must not create a duplicate contract')
    assert.equal(uploads, 2)
    await page.getByRole('button', { name: '编辑', exact: true }).first().click()
    dialog = page.getByRole('dialog')
    await dialog.getByText('合同附件.pdf', { exact: true }).waitFor()
    const downloading = page.waitForEvent('download')
    await dialog.getByRole('button', { name: '下载', exact: true }).click()
    const download = await downloading
    assert.equal(download.suggestedFilename(), '合同附件.pdf')
    assert.equal(await fs.readFile(await download.path(), 'utf8'), '%PDF-test')
    await dialog.getByRole('button', { name: '删除', exact: true }).click()
    await page.getByRole('button', { name: '确认删除', exact: true }).click()
    assert.equal(deletes, 0, 'Attachment removal waits for save')
    await save().click()
    await dialog.waitFor({ state: 'hidden' })
    assert.equal(deletes, 1)
    assert.deepEqual(errors, [])
    console.log(`PASS ${role} ${route}: won selection, queued upload, retry, download, removal`)
  } finally { await context.close() }
}
async function main() {
  await fs.mkdir(artifacts, { recursive: true })
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CRM_CHROMIUM_PATH })
  try {
    for (const role of ['admin', 'manager']) {
      await run(browser, '/contract', role, 1115)
      await run(browser, '/m/contract', role, 390)
    }
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
