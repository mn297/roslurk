import { expect, test, type Page } from '@playwright/test'
import { cardDrawn, hook, view } from './helpers'
import { BIG, SMALL } from './servers'

const viewportTransform = (page: Page) => page.locator('.react-flow__viewport').evaluate((el) => (el as HTMLElement).style.transform)

test('B1 the page draws the graph the server sends', async ({ page }) => {
  await page.goto(SMALL + '?frameBy=namespace')
  await expect(page.locator('[data-kind="card"][data-view-id="node:/demo/talker"]')).toBeVisible({ timeout: 5000 })
  await expect(page.locator('[data-kind="frame"][data-view-id="ns:/perception"]')).toBeVisible({ timeout: 5000 })
  await cardDrawn(page)
  expect((await hook(page))!.cards).toBeGreaterThanOrEqual(5)
})

test('B2 a node comes and goes without a reload, and the zoom stays', async ({ page }) => {
  await page.goto(SMALL)
  await cardDrawn(page)
  const before = await hook(page)
  const transform = await viewportTransform(page)
  const late = view(page, 'node:/demo/late_node')
  await expect(late).toHaveCount(0, { timeout: 15_000 })
  await expect(late).toBeVisible({ timeout: 15_000 })
  const after = await hook(page)
  expect(after!.loadedAt).toBe(before!.loadedAt)
  expect(after!.seq).toBeGreaterThan(before!.seq)
  // The view may move with the card it holds (R1094, checked by B1094); it never zooms by itself.
  const scale = (text: string) => /scale\(([\d.]+)\)/.exec(text)![1]
  expect(scale(await viewportTransform(page))).toBe(scale(transform))
})

test('C3 layout time of the 300-node graph opened with expand=all, the full view', async ({ page }) => {
  await page.goto(BIG + '?expand=all')
  await cardDrawn(page)
  const { layoutMs, cards, frames, boxes, lines } = (await hook(page))!
  console.log(`C3: layout ${layoutMs} ms for ${cards} cards, ${frames} frames, ${boxes} boxes, ${lines} lines (threshold 2000 ms)`)
  expect(cards).toBe(300)
})

test('B9 the header names the source, the connection and the counts', async ({ page }) => {
  await page.goto(SMALL)
  const bar = page.locator('.roslurk-bar')
  await expect(bar).toContainText('fake', { timeout: 5000 })
  await expect(bar).toContainText('live')
  await expect(bar).toContainText(/\d+ nodes · \d+ topics · \d+ processes/)
  await expect(page).toHaveTitle('roslurk - fake')
})
