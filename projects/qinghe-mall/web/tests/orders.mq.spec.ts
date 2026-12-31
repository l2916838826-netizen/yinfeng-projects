import { expect, test, type Page } from '@playwright/test'
import path from 'node:path'

const button = (p: Page, name: string) =>
  p.getByRole('button', { name, exact: true }).filter({ visible: true }).last()

async function checkout(page: Page) {
  await page.goto('/')
  await button(page, '立即选购').click()
  await button(page, '立即购买').click()
  await button(page, '使用演示账号体验').click()
  await expect(page.getByRole('heading', { name: '确认订单' })).toBeVisible()
  await expect(page.locator('.payment-hint')).toContainText('排队确认库存')
}

test('异步下单收到 202，刷新排队页面后仍能找到同一笔待付款订单', async ({ page, browser }) => {
  await checkout(page)
  // 仅延迟浏览器第一个查询请求，服务、数据库、RabbitMQ、Redis 都使用真实值。
  await page.route(
    '**/api/me/order-requests/*',
    async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 1200))
      await route.continue().catch(() => {})
    },
    { times: 1 }
  )
  const accepted = page.waitForResponse(
    (r) => r.url().endsWith('/api/me/orders') && r.request().method() === 'POST'
  )
  await button(page, '提交订单').click()
  const response = await accepted
  expect(response.status()).toBe(202)
  const receipt = await response.json()
  expect(receipt.state).toBe('PENDING')
  await expect(page.locator('.queue-panel')).toContainText('正在为你确认订单')
  expect(page.url()).toContain('request=' + receipt.requestId)
  await page.reload()
  const dialog = page.getByRole('dialog').last()
  await expect(dialog).toContainText('待支付金额', { timeout: 18000 })
  const result = await (await page.request.get('/api/me/order-requests/' + receipt.requestId)).json()
  expect(result.state).toBe('SUCCEEDED')
  expect(result.orderNo).toMatch(/^QH/)
  const other = await browser.newPage()
  await other.goto('/')
  await button(other, '登录').click()
  await button(other, '注册账号').click()
  await other.getByPlaceholder('如何称呼你').fill('其他用户')
  await other.getByPlaceholder(/字母、数字或下划线/).fill('mq_other_' + Date.now())
  await other.getByPlaceholder('至少 8 位密码').fill('OtherGuest2026')
  await button(other, '注册并登录').click()
  await expect(other.locator('.head-user')).toContainText('其他用户')
  expect((await other.request.get('/api/me/order-requests/' + receipt.requestId)).status()).toBe(404)
  await other.close()
  await button(page, '稍后付款').click()
  const row = page.locator('.order-row').filter({ hasText: result.orderNo })
  await expect(row).toHaveCount(1)
  await row.getByText('取消订单').click()
  await page.getByPlaceholder('请填写取消原因').fill('异步下单验收完毕')
  await button(page, '确认取消').click()
  await expect(dialog).toContainText('已取消')
})

test('排队期间结算金额失效时返回明确原因且不产生订单', async ({ page }) => {
  await checkout(page)
  await page.route(
    '**/api/me/orders',
    async (route) => {
      const payload = route.request().postDataJSON()
      await route.continue({
        postData: JSON.stringify({ ...payload, expectedTotal: payload.expectedTotal + 1 }),
      })
    },
    { times: 1 }
  )
  await button(page, '提交订单').click()
  await expect(page.locator('.queue-panel')).toContainText('本次未生成订单', { timeout: 18000 })
  await expect(page.locator('.queue-panel')).toContainText('订单金额有变化')
  if (process.env.QH_SCREENSHOTS)
    await page.screenshot({ path: path.join(process.env.QH_SCREENSHOTS, 'mq-rejected.png') })
  await button(page, '查看全部订单').click()
  await expect(page.locator('.order-tools')).toBeVisible()
})

test('同一浏览器在两个实例分别登录，另一台商家后台收到付款与取消提醒', async ({ page, context }) => {
  const merchant = await context.newPage()
  await merchant.goto('http://127.0.0.1:18095/#/admin')
  await button(merchant, '使用演示店长账号').click()
  await expect(merchant.getByText('实时提醒已连接')).toBeVisible()
  await checkout(page)
  await button(page, '提交订单').click()
  const dialog = page.getByRole('dialog').last()
  await expect(dialog).toContainText('待支付金额', { timeout: 18000 })
  await button(page, '确认模拟支付').click()
  await expect(dialog).toContainText('模拟支付成功')
  const orderNo = await dialog.locator('.order-body small').first().innerText()
  const alert = merchant.locator('.notice-bar')
  await expect(alert).toContainText(orderNo)
  await alert.locator('button').first().click()
  await expect(merchant.getByRole('dialog').last()).toContainText(orderNo)
  await button(page, '取消订单').click()
  await page.getByPlaceholder('请填写取消原因').fill('跨节点通知验证完成')
  await button(page, '确认取消').click()
  await expect(dialog).toContainText('已取消')
  await expect(alert).toContainText('取消')
  await expect(alert).toContainText(orderNo)
})
