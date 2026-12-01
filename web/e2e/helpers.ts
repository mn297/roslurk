/**
 * Read and drive the card page from the browser tests: the test hook, waits for the first drawing, locators, a click
 * that retries until it selects, and the path of each screenshot.
 *
 * A spec file that imports another spec file runs its tests again, so every helper that two specs share lives here.
 */
import { expect, type Locator, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

/** Read the counts the page last wrote into `window.__roslurk`; undefined before its first drawing. */
export const hook = (page: Page) => page.evaluate(() => window.__roslurk)

/** Wait until the page has drawn at least one card; a page of boxes only never passes. */
export const cardDrawn = (page: Page) => page.waitForFunction(() => (window.__roslurk?.cards ?? 0) > 0)

/** Wait until the page has drawn at least one card or one box, so a condensed view of boxes only also passes. */
export const cardOrBoxDrawn = (page: Page) =>
  page.waitForFunction(() => (window.__roslurk?.cards ?? 0) + (window.__roslurk?.boxes ?? 0) > 0)

/** Find the drawn element of a view id, whatever its kind: frame, card, box, quiet list or line. */
export const view = (page: Page, id: string) => page.locator(`[data-view-id="${id}"]`)

/** Find the card of a view id, such as `node:/demo/talker` or `proc:P3`. */
export const card = (page: Page, id: string) => page.locator(`[data-kind="card"][data-view-id="${id}"]`)

/** Find the row of a topic on a card. */
export const row = (page: Page, cardId: string, topic: string) => card(page, cardId).locator(`[data-row="${topic}"]`)

/**
 * Click an element until it takes `roslurk-selected`, for up to 10 s.
 *
 * The small scenario adds and removes a node every 3 s, and the new layout can move the element under a click.
 */
export const select = (target: Locator) =>
  expect(async () => {
    await target.click()
    await expect(target).toHaveClass(/\broslurk-selected\b/, { timeout: 500 })
  }).toPass({ timeout: 10_000 })

// Relative to this file. Playwright empties web/test-results/ at the start of each run, and git ignores it.
const SHOTS = process.env.SHOTS === '1' ? '../../docs/shots/' : '../test-results/shots/'

/**
 * Give the path of the PNG screenshot `name` in the folder `dir`, and create that folder.
 *
 * With `SHOTS=1` the path lies in `docs/shots/`, the copies git tracks; else in `web/test-results/shots/`.
 */
export function shot(dir: string, name: string): string {
  const folder = fileURLToPath(new URL(`${SHOTS}${dir}/`, import.meta.url))
  mkdirSync(folder, { recursive: true })
  return `${folder}${name}.png`
}
