import { expect, test } from '@playwright/test'
import { createServer } from 'node:http'
import type { AddressInfo } from 'node:net'
import { cardDrawn, cardOrBoxDrawn, row } from './helpers'
import { BIG, INSPECT, SMALL } from './servers'

test('B951 a page of another origin opens no socket of serve and reads none of its API', async ({ page }) => {
  // A page of another origin, on this host so that Chrome lets it reach 127.0.0.1, with no policy of serve's.
  const site = createServer((_, response) => response.end('<p>another site</p>'))
  await new Promise<void>((resolve) => site.listen(0, '127.0.0.1', resolve))
  await page.goto(`http://127.0.0.1:${(site.address() as AddressInfo).port}/`)
  const opened = await page.evaluate(
    (host) =>
      new Promise<string>((resolve) => {
        const socket = new WebSocket(`ws://${host}/ws`)
        socket.onopen = () => {
          socket.close()
          resolve('open')
        }
        socket.onclose = () => resolve('closed')
      }),
    new URL(BIG).host,
  )
  expect(opened).toBe('closed')
  // An opaque answer: the page cannot read it, but Playwright reads its status.
  const answer = page.waitForResponse(`${BIG}api/snapshot`)
  await page.evaluate((url) => fetch(url, { mode: 'no-cors' }).then(() => 'sent', () => 'failed'), `${BIG}api/snapshot`)
  expect((await answer).status()).toBe(403)
  site.close()
})

test('B952 the page raises no Content Security Policy violation while it draws, decodes and opens its panels', async ({ page }) => {
  const problems: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error' && /Content Security Policy/i.test(message.text())) problems.push(message.text())
  })
  await page.addInitScript(() => {
    const seen: string[] = []
    ;(window as unknown as { violations: string[] }).violations = seen
    document.addEventListener('securitypolicyviolation', (event) => seen.push(`${event.violatedDirective} ${event.blockedURI}`))
  })
  const violations = () => page.evaluate(() => (window as unknown as { violations: string[] }).violations)

  await page.goto(SMALL + '?table=true&minimap=true')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('topic-table')).toBeVisible()
  await page.getByTestId('open-settings').click()
  expect(await violations()).toEqual([])

  await page.goto(INSPECT)
  await cardDrawn(page)
  await row(page, 'node:/demo/talker', '/chatter').click()
  await expect(page.getByTestId('message')).toContainText('RIHS01 checked', { timeout: 5000 })
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  await expect(page.getByTestId('message')).toContainText('knee', { timeout: 5000 })
  expect(await violations()).toEqual([])
  expect(problems).toEqual([])
})
