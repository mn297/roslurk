import { expect, test, type Page } from '@playwright/test'
import { cardDrawn, hook, row, shot } from './helpers'
import { DOCTOR } from './servers'

// B504 comes first: it needs a server whose tap on /odom has not run yet, and serve keeps a tap open after a page leaves.

const doctored = (page: Page) => page.waitForFunction(() => (window.__roslurk?.doctor?.messages ?? 0) > 0)
const entry = (page: Page, check: string, subject: string) =>
  page.locator(`[data-testid="doctor-entry"][data-check="${check}"][data-subject="${subject}"]`)
/** Read the list as `<check> <subject>`, one per entry, in its order. */
const entries = (page: Page) =>
  page.getByTestId('doctor-entry').evaluateAll((els) => els.map((el) => `${el.getAttribute('data-check')} ${el.getAttribute('data-subject')}`))
const waitUntil = (page: Page, opened: number, ms: number) => page.waitForTimeout(Math.max(0, opened + ms - Date.now()))

test('B504 the list shows no silent entry at 2 s and silent /odom once the tap has heard nothing for 5 s', async ({ page }) => {
  const opened = Date.now()
  await page.goto(DOCTOR)
  await cardDrawn(page)
  await doctored(page)
  await waitUntil(page, opened, 2000)
  expect(await entries(page)).toEqual(['types /scan', 'near-name /joint_state'])
  // The tap opens after the page's 500 ms watch delay, and serve reports `silent` 5 s later on its once-a-second
  // rates message: 5.9 to 6.9 s after the page opened in three runs on a fresh server, so the deadline is 9 s.
  await entry(page, 'silent', '/odom').waitFor({ timeout: Math.max(0, opened + 9000 - Date.now()) })
  const at = Date.now() - opened
  console.log(`B504: silent /odom ${at} ms after the page opened`)
  expect(at).toBeGreaterThanOrEqual(5000)
  expect(await entries(page)).toEqual(['types /scan', 'near-name /joint_state', 'silent /odom'])
})

test('B501 the scenario marks its rows, lists three findings and counts them, saved in light and dark', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto(DOCTOR)
  await cardDrawn(page)
  await doctored(page)
  await page.waitForTimeout(7000)
  for (const card of ['node:/robot/lidar', 'node:/robot/slam', 'node:/robot/old_slam']) {
    await expect(row(page, card, '/scan')).toHaveAttribute('data-doctor', 'error')
  }
  await expect(row(page, 'node:/robot/viz', '/joint_state')).toHaveAttribute('data-doctor', 'info')
  await expect(row(page, 'node:/robot/state_publisher', '/joint_states')).toHaveAttribute('data-doctor', 'info')
  await expect(entry(page, 'silent', '/odom')).toBeVisible({ timeout: 3000 }) // B504 times this entry
  await expect(row(page, 'node:/robot/odom', '/odom')).toHaveAttribute('data-doctor', 'info')
  await expect(row(page, 'node:/robot/planner', '/odom')).not.toHaveAttribute('data-doctor') // silent marks its writer only
  expect(await entries(page)).toEqual(['types /scan', 'near-name /joint_state', 'silent /odom'])
  await expect(page.getByTestId('doctor-head')).toHaveText('1 error · 0 warnings · 2 info')
  await expect(page.getByTestId('status-bar').getByTestId('doctor-bar')).toHaveText('doctor: 1 error, 2 info')
  const legend = page.getByTestId('legend')
  await expect(legend.locator('[data-mark^="doctor-"]')).toHaveText(['error: this pair never delivers', 'info: may be normal'])
  expect((await hook(page))!.doctor).toMatchObject({ findings: ['types /scan', 'near-name /joint_state', 'silent /odom'], marks: 6 })
  await page.screenshot({ path: shot('doctor', 'doctor-light') })

  await page.emulateMedia({ colorScheme: 'dark' })
  await expect(row(page, 'node:/robot/lidar', '/scan')).toHaveAttribute('data-doctor', 'error')
  await page.screenshot({ path: shot('doctor', 'doctor-dark') })
})

test('B502 a click on the near-name entry shows /joint_state, and its ignore button drops the entry and its marks', async ({ page }) => {
  await page.goto(DOCTOR)
  await cardDrawn(page)
  const nearName = entry(page, 'near-name', '/joint_state')
  await expect(nearName).toBeVisible()
  await nearName.locator('.roslurk-entry').click()
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'topic')
  await expect(panel.locator('.roslurk-inspect-head')).toHaveText('topic /joint_state')
  await expect(row(page, 'node:/robot/viz', '/joint_state')).toHaveAttribute('data-doctor', 'info')

  await nearName.getByTestId('doctor-ignore').click()
  await expect(page).toHaveURL(/[?&]ignore=%2Fjoint_state(&|$)/)
  expect(new URL(page.url()).searchParams.get('ignore')).toBe('/joint_state')
  await expect(nearName).toHaveCount(0)
  await expect(row(page, 'node:/robot/viz', '/joint_state')).not.toHaveAttribute('data-doctor')
  await expect(row(page, 'node:/robot/state_publisher', '/joint_states')).not.toHaveAttribute('data-doctor')
  await expect(entry(page, 'types', '/scan')).toBeVisible()
})

test('B503 check, skip and the doctor settings in the URL set the list, the marks and the status bar', async ({ page }) => {
  // The silent entry comes once the server's tap on /odom has heard nothing for 5 s, so it is left out of these lists.
  const settled = async () => (await entries(page)).filter((name) => !name.startsWith('silent '))

  await page.goto(DOCTOR + '?check=dead-end')
  await cardDrawn(page)
  await doctored(page)
  await expect(entry(page, 'types', '/scan')).toBeVisible()
  expect(await settled()).toEqual(['types /scan', 'near-name /joint_state', 'dead-end /joint_state', 'dead-end /joint_states'])

  await page.goto(DOCTOR + '?skip=types')
  await cardDrawn(page)
  await doctored(page)
  await expect(entry(page, 'near-name', '/joint_state')).toBeVisible()
  expect(await settled()).toEqual(['near-name /joint_state'])
  await expect(row(page, 'node:/robot/viz', '/joint_state')).toHaveAttribute('data-doctor', 'info')
  await expect(page.locator('[data-doctor="error"]')).toHaveCount(0)

  await page.goto(DOCTOR + '?doctorMarks=false&doctorList=false&doctorBar=false')
  await cardDrawn(page)
  await doctored(page)
  await expect(row(page, 'node:/robot/lidar', '/scan')).toBeVisible()
  expect((await hook(page))!.doctor!.findings).toContain('types /scan') // the store holds it; no view draws it
  await expect(page.locator('[data-doctor]')).toHaveCount(0)
  await expect(page.getByTestId('doctor')).toHaveCount(0)
  await expect(page.getByTestId('doctor-bar')).toHaveCount(0)
  await expect(page.getByTestId('status-bar')).not.toContainText('doctor')

  await page.goto(DOCTOR + '?doctorMin=error')
  await cardDrawn(page)
  await doctored(page)
  await expect(entry(page, 'types', '/scan')).toBeVisible()
  expect(await entries(page)).toEqual(['types /scan'])
  await expect(page.getByTestId('doctor-bar')).toHaveText('doctor: 1 error')
  await expect(page.locator('[data-doctor="info"]')).toHaveCount(0)
})
