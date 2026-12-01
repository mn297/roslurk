import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { cardOrBoxDrawn, hook, select, shot, view } from './helpers'
import { BIG, SMALL } from './servers'

// The 300-node page folded by namespace: six boxes, as the dot page drew six collapsed groups.
const FOLDED = BIG + '?view=condensed&frameBy=namespace'

test('B3 the 300-node graph folded by namespace shows its six top-level boxes', async ({ page }) => {
  await page.goto(FOLDED)
  await cardOrBoxDrawn(page)
  const boxes = page.locator('[data-kind="box"]')
  await expect(boxes).toHaveCount(6)
  for (const box of await boxes.all()) await expect(box).toBeVisible()
  await expect(page.locator('[data-kind="card"]')).toHaveCount(0)
})

test('C4 layout time of the 300-node graph folded by namespace', async ({ page }) => {
  await page.goto(FOLDED)
  await cardOrBoxDrawn(page)
  const { layoutMs, cards, frames, boxes, lines } = (await hook(page))!
  console.log(`C4: layout ${layoutMs} ms for ${cards} cards, ${frames} frames, ${boxes} boxes, ${lines} lines (threshold 300 ms)`)
  expect(boxes).toBe(6)
})

const toggle = (page: Page, id: string) => view(page, id).getByTestId('group-toggle')

test('B4 a box toggle opens a namespace to its folded children and folds it again', async ({ page }) => {
  await page.goto(FOLDED)
  await cardOrBoxDrawn(page)
  await toggle(page, 'ns:/navigation').click()
  const units = [0, 1, 2, 3].map((i) => view(page, `ns:/navigation/unit${i}`))
  for (const unit of units) {
    await expect(unit).toBeVisible()
    await expect(unit).toHaveAttribute('data-kind', 'box')
  }
  await toggle(page, 'ns:/navigation').click()
  for (const unit of units) await expect(unit).toHaveCount(0)
})

// The card page fades only with focus=fade; the default focus lights the linked elements and leaves the rest.
test('B5 a click fades what is not linked to the node, and a background click clears it', async ({ page }) => {
  await page.goto(SMALL + '?focus=fade')
  await cardOrBoxDrawn(page)
  await select(view(page, 'node:/camera/driver'))
  await expect(view(page, 'node:/demo/talker')).toHaveClass(/\bfaded\b/)
  await expect(view(page, 'node:/perception/detector')).not.toHaveClass(/\bfaded\b/)
  await page.locator('.react-flow__pane').click({ position: { x: 10, y: 10 } })
  await expect(page.locator('.faded')).toHaveCount(0)
})

test('B6 the infrastructure toggle shows the /rosout rows', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const rows = page.locator('[data-row="/rosout"]')
  await expect(rows).toHaveCount(0)
  await page.getByTestId('open-settings').click() // the switch lives in the settings panel
  await page.getByTestId('toggle-infrastructure').check()
  await expect(rows.first()).toBeVisible()
})

test('B7 the status bar names the state, the source, the counts and the selection', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await select(view(page, 'node:/demo/talker'))
  const bar = page.getByTestId('status-bar')
  await expect(bar).toContainText('live')
  await expect(bar).toContainText('fake')
  await expect(bar).toContainText(/(?<!\d)[56] nodes/)
  await expect(page.getByTestId('selection')).toContainText('talker')
})

const BACKGROUND = { light: 'rgb(247, 248, 250)', dark: 'rgb(20, 22, 26)' } // --bg of each scheme
const PAGES = [['small', SMALL], ['300', BIG]] as const

for (const scheme of ['light', 'dark'] as const) {
  for (const [name, url] of PAGES) {
    test(`B8 the ${name} page in the ${scheme} scheme uses its --bg and is saved as a screenshot`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme })
      await page.goto(url)
      await cardOrBoxDrawn(page)
      expect(await page.evaluate(() => getComputedStyle(document.body).backgroundColor)).toBe(BACKGROUND[scheme])
      const pane = page.locator('.react-flow')
      expect(await pane.evaluate((el) => getComputedStyle(el).backgroundColor)).toBe('rgba(0, 0, 0, 0)')
      const file = shot('clickable-graph', `${name}-${scheme}`)
      await page.screenshot({ path: file })
      expect(existsSync(file)).toBe(true)
    })
  }
}
