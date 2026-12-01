import { expect, test, type Page } from '@playwright/test'
import { EARLY } from './servers'

const HEAD = ' 10 s on 233 domains and 3 interfaces'
const RUNNING = `Listening${HEAD}; probing dds:5 on eth0, lo; probing local domains 0, 74 on lo`
const DONE = `Listened${HEAD}; probed dds:5 on eth0, lo; probed local domains 0, 74 on lo`
const ALL = ['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1']

const rows = (page: Page) => page.getByTestId('systems-table').locator('[data-address]')
const addresses = (page: Page) => rows(page).evaluateAll((els) => els.map((el) => el.getAttribute('data-address')))

// This server's scan plays three lines 2 s apart: no row, the row `dds:0:eno1`, then the finished scan.

test('B1020 a row shows in the list while the scan still runs', async ({ page }) => {
  // The first scan of this server: no scan is remembered yet, so the list starts with the shell row alone.
  await page.goto(EARLY + '?systems=1')
  const list = page.getByTestId('systems')
  const sentence = list.getByTestId('scan-sentence')
  await expect(sentence).toHaveText(RUNNING, { timeout: 5000 })
  expect(await addresses(page)).toEqual(['dds:5'])
  await expect(list.getByTestId('scan-age')).toHaveCount(0)

  await expect(rows(page)).toHaveCount(2, { timeout: 5000 })
  expect(await addresses(page)).toEqual(['dds:5', 'dds:0:eno1'])
  await expect(list.getByTestId('scan-bar')).toBeVisible()
  await expect(list.getByTestId('scan-button')).toBeDisabled()
  await expect(sentence).toHaveText(RUNNING)

  await expect(rows(page)).toHaveCount(4, { timeout: 5000 })
  expect(await addresses(page)).toEqual(ALL)
  await expect(sentence).toHaveText(DONE)
  await expect(list.getByTestId('scan-bar')).toHaveCount(0)
  await expect(list.getByTestId('scan-button')).toBeEnabled()
})

test('B1021 the rows of the last scan stay, with their age, until the new scan has a row', async ({ page }) => {
  await page.goto(EARLY + '?systems=1')
  const list = page.getByTestId('systems')
  const age = list.getByTestId('scan-age')
  // The scan that the page starts at load has ended once the list shows a finished scan with no age line. After
  // an earlier scan of this server, the page first shows that one, which reads as finished too but has an age.
  await expect(list.getByTestId('scan-sentence')).toHaveText(DONE, { timeout: 10000 })
  await expect(age).toHaveCount(0, { timeout: 10000 })
  await expect(list.getByTestId('scan-sentence')).toHaveText(DONE, { timeout: 10000 })
  await expect(list.getByTestId('scan-button')).toBeEnabled()

  await list.getByTestId('scan-button').click()
  await expect(age).toHaveText(/^Rows from a scan \d+ s ago\. A new scan is running\.$/)
  expect(await addresses(page)).toEqual(ALL)
  await expect(list.getByTestId('scan-bar')).toBeVisible()

  // The new scan's first row replaces the remembered rows, and the age line goes.
  await expect(rows(page)).toHaveCount(2, { timeout: 5000 })
  expect(await addresses(page)).toEqual(['dds:5', 'dds:0:eno1'])
  await expect(age).toHaveCount(0)
  await expect(list.getByTestId('scan-bar')).toBeVisible()

  await expect(rows(page)).toHaveCount(4, { timeout: 5000 })
  await expect(list.getByTestId('scan-sentence')).toHaveText(DONE)
})
