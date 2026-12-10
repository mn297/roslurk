import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { cardDrawn, cardOrBoxDrawn, hook, select, shot, view } from './helpers'
import { BIG, SERVICES, SMALL } from './servers'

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

const BACKGROUND = { light: 'rgb(245, 245, 244)', dark: 'rgb(13, 16, 17)' } // --bg of each scheme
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

test('B1230 the quick filters float over the canvas in three groups, count and write their settings; / focuses search; the doctor badge flips its list', async ({ page }) => {
  await page.goto(SERVICES)
  await cardDrawn(page)
  const strip = page.getByTestId('filters')
  const [box, canvas] = [(await strip.boundingBox())!, (await page.locator('.roslurk-canvas').boundingBox())!]
  expect([Math.round(box.x - canvas.x), Math.round(box.y - canvas.y)]).toEqual([12, 10])
  await expect(strip.locator('.roslurk-filter-label')).toHaveText(['show', 'layout', 'panels'])
  // Each group's label sits centred on its buttons' line.
  for (const group of await strip.locator('.roslurk-filter-group').all()) {
    const label = (await group.locator('.roslurk-filter-label').boundingBox())!
    const button = (await group.locator('.roslurk-button').first().boundingBox())!
    expect(Math.abs(label.y + label.height / 2 - (button.y + button.height / 2))).toBeLessThanOrEqual(1)
  }
  // The scenario has /get_ik and /stop and the action /move_action; the snapshot folds the action's hidden topic into
  // the action, so the infrastructure rule hides nothing.
  await expect(page.getByTestId('filter-services')).toHaveText('services2')
  await expect(page.getByTestId('filter-showServices')).toHaveText('srv count2')
  await expect(page.getByTestId('filter-actions')).toHaveText('actions1')
  await expect(page.getByTestId('filter-infra')).toHaveText('infra0')
  await page.screenshot({ path: shot('interaction', 'filters-light') })

  const services = page.getByTestId('filter-services')
  await expect(services).toHaveAttribute('aria-pressed', 'true') // on by default
  await services.click()
  await expect(services).toHaveAttribute('aria-pressed', 'false')
  await expect(page).toHaveURL(/[?&]services=false(&|$)/)
  const condensed = page.getByTestId('filter-view').locator('[data-value="condensed"]')
  await condensed.click()
  await expect(condensed).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('filter-view').locator('[data-value="full"]')).toHaveAttribute('aria-pressed', 'false')
  await expect(page).toHaveURL(/[?&]view=condensed(&|$)/)

  const search = page.getByTestId('search')
  await expect(page.locator('.roslurk-key')).toBeVisible()
  await page.keyboard.press('/')
  await expect(search).toBeFocused()
  await expect(search).toHaveValue('') // the key focused the field and typed nothing
  await expect(page.locator('.roslurk-key')).toBeHidden()
  await page.keyboard.type('a/b') // in the field, / is a character
  await expect(search).toHaveValue('a/b')

  const badge = page.getByTestId('status-bar').getByTestId('doctor-bar')
  await expect(badge).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('doctor')).toBeVisible()
  await badge.click()
  await expect(badge).toHaveAttribute('aria-pressed', 'false')
  await expect(page.getByTestId('doctor')).toHaveCount(0)
  await expect(page).toHaveURL(/[?&]doctorList=false(&|$)/)
})
