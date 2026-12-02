import { expect, test, type Page } from '@playwright/test'
import { card, cardDrawn, row, shot } from './helpers'
import { REPLAY, STALE, TIMELINE } from './servers'

// The timeline server plays six nodes, then five from 3 s on, with no loop: its history holds two entries, and the
// second removes /demo/doomed. /chatter is tapped at 10 Hz, so its rows show a rate.

const mark = (page: Page) => page.locator('[data-testid="timeline-mark"]')
const state = (page: Page) => page.getByTestId('status-bar').getByTestId('state')
const DOOMED = 'node:/demo/doomed'

/** Open the page and wait until its strip shows the mark of the node that left. */
async function opened(page: Page, query = '') {
  await page.goto(`${TIMELINE}${query}`)
  await cardDrawn(page)
  await expect(mark(page)).toHaveCount(1, { timeout: 10_000 })
}

test('B801 the strip has one mark for the node that left', async ({ page }) => {
  await opened(page) // The server started with the run, so its node left long before; `opened` waits up to 10 s.
  await expect(mark(page)).toHaveAttribute('data-kind', 'change')
  await expect(mark(page)).toHaveAttribute('title', /- node \/demo\/doomed/)
  await expect(card(page, DOOMED)).toHaveCount(0)
})

test('B1049 a click on the mark shows the graph right after the node left, the cursor on the mark; one step back shows the node', async ({ page }) => {
  await opened(page)
  await mark(page).click()
  await expect(state(page)).toHaveText(/^not live: \d\d:\d\d:\d\d \d{4}-\d\d-\d\d$/)
  await expect(page.getByTestId('timeline-cursor')).toBeVisible()
  const lefts = await page.evaluate(() =>
    ['timeline-cursor', 'timeline-mark'].map((id) => (document.querySelector(`[data-testid="${id}"]`) as HTMLElement).style.left))
  expect(lefts[0]).toBe(lefts[1])
  await expect(card(page, DOOMED)).toHaveCount(0)
  await page.keyboard.press('ArrowLeft')
  await expect(card(page, DOOMED)).toBeVisible()
  await expect(state(page)).toHaveText(/^not live:/)
  await page.screenshot({ path: shot('timeline', 'past-view') })
})

test('B802 a past view shows no rate and no message; Esc returns to the live graph without the node', async ({ page }) => {
  await opened(page)
  const rate = row(page, 'node:/demo/talker', '/chatter').locator('[data-rate]')
  await expect(rate).toHaveText(/Hz$/, { timeout: 10_000 })
  await row(page, 'node:/demo/talker', '/chatter').click()
  await expect(page.getByTestId('message')).toContainText('Hello World: ', { timeout: 5000 })
  await mark(page).click()
  await page.keyboard.press('ArrowLeft') // the mark shows the graph after the node left; one step back holds it
  await expect(card(page, DOOMED)).toBeVisible()
  await expect(rate).toHaveText('')
  await expect(page.getByTestId('message')).toHaveCount(0)
  await expect(page.getByTestId('inspect')).toBeVisible() // the past snapshot holds /chatter, so the selection stays
  await page.keyboard.press('Escape')
  await expect(state(page)).toHaveText('live')
  await expect(card(page, DOOMED)).toHaveCount(0)
  await expect(rate).toHaveText(/Hz$/, { timeout: 10_000 })
})

test('B803 a past view writes at= to the URL, a reload opens it again, and an at before the history opens live', async ({ page }) => {
  await opened(page)
  await mark(page).click()
  await page.keyboard.press('ArrowLeft') // the mark shows the graph after the node left; one step back holds it
  await expect(card(page, DOOMED)).toBeVisible()
  await expect(page).toHaveURL(/[?&]at=\d+(\.\d+)?(&|$)/)
  const at = new URL(page.url()).searchParams.get('at')
  await page.reload()
  await cardDrawn(page)
  await expect(state(page)).toHaveText(/^not live:/)
  await expect(card(page, DOOMED)).toBeVisible()
  expect(new URL(page.url()).searchParams.get('at')).toBe(at)
  await page.goto(`${TIMELINE}?at=1`)
  await cardDrawn(page)
  await expect(mark(page)).toHaveCount(1)
  await expect(page).not.toHaveURL(/[?&]at=/)
  await expect(state(page)).toHaveText('live')
  await expect(card(page, DOOMED)).toHaveCount(0)
})

test('B804 a node whose process ended while it is still announced reads stale; its note is a mark of its own kind', async ({ page }) => {
  await page.goto(STALE)
  await cardDrawn(page)
  const talker = card(page, 'node:/demo/talker')
  await expect(talker).toHaveAttribute('data-stale', 'true', { timeout: 10_000 })
  await expect(talker.getByTestId('stale')).toHaveText('process ended, still announced')
  await expect(card(page, 'node:/demo/listener')).not.toHaveAttribute('data-stale')
  await expect(page.locator('[data-testid="timeline-mark"][data-kind="stale"]')).toHaveCount(1)
  await page.screenshot({ path: shot('timeline', 'stale') })
})

test('B982 a replay of an old recording spreads its marks over the axis, and a click on a mark shows its frame', async ({ page }) => {
  const late = 'node:/demo/late_node'
  await page.goto(REPLAY)
  await cardDrawn(page)
  await expect(mark(page)).toHaveCount(3)
  const lefts = await mark(page).evaluateAll((marks) => marks.map((m) => parseFloat((m as HTMLElement).style.left)))
  expect(lefts.map(Math.round)).toEqual([33, 67, 100]) // 60 s apart on an axis of 180 s, not on one pixel at its start
  await expect(card(page, late)).toBeVisible() // the page opens on the last frame, which holds the late node
  await mark(page).nth(1).click() // the second mark's frame is the one in which the late node left
  await expect(state(page)).toHaveText(/^not live: \d\d:\d\d:\d\d 2026-05-2\d$/)
  await expect(card(page, late)).toHaveCount(0)
})
