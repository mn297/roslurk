import { expect, test } from '@playwright/test'
import { cardDrawn, row, shot } from './helpers'
import { GOALS } from './servers'

// The nine arrays of `scenario_goals.json` come from a real fibonacci server: goal A ends before the first array, B
// succeeds, C is canceled, D succeeds, E still runs; the last array holds only E and B, as the server forgot the rest.
const [A, B, C, D, E] = ['0e1013', '063157', 'af9155', '5a9467', '420751']

test('B1200 a click on an action shows its caller, then its goals newest first with status, start, duration and a bar, the forgotten ones folded', async ({ page }) => {
  await page.goto(GOALS)
  await cardDrawn(page)
  await row(page, 'node:/arm/move_group', '/move_action').click()
  const panel = page.getByTestId('inspect')
  await expect(panel.getByTestId('caller')).toHaveText('arm/task')
  const goals = panel.getByTestId('goals')
  await expect(goals.locator('summary')).toHaveText('3 forgotten', { timeout: 10_000 })
  const shown = goals.locator(':scope > [data-goal]')
  await expect(shown.locator('code')).toHaveText([E, B])
  // A's end is unknown, so B, C and D alone are timed.
  await expect(goals.getByTestId('goal-stats')).toHaveText(
    /^5 goals · 1 running · 3 ok · 1 canceled · 0 failed · avg \d+\.\d\d s · p95 \d+\.\d\d s · max \d+\.\d\d s$/)
  await expect(shown.nth(0)).toHaveAttribute('data-status', 'EXECUTING')
  await expect(shown.nth(0)).toHaveAttribute('title', new RegExp(`^${E}[0-9a-f]{26}$`))
  await expect(shown.nth(0).locator('.roslurk-goal-run')).toHaveText('EXECUTING')
  await expect(shown.nth(1).locator('.roslurk-goal-ok')).toHaveText('SUCCEEDED')
  await expect(shown.nth(0).locator('.roslurk-muted').first()).toHaveText(/^\d\d:\d\d:\d\d\.\d$/)
  await expect(shown.nth(0).locator('.roslurk-goal-time')).toHaveText(/^\d+\.\d\ss$/)
  await expect(shown.locator('.roslurk-goal-bar')).toHaveCount(2)
  await expect(shown.nth(0).locator('.roslurk-goal-bar-run')).toHaveCount(1)
  const forgotten = goals.locator('details [data-goal]')
  await expect(forgotten.first()).toBeHidden()
  await goals.locator('summary').click()
  await expect(forgotten.locator('code')).toHaveText([D, C, A])
  await expect(forgotten.nth(1).locator('.roslurk-goal-canceled')).toHaveText('CANCELED')
  // A fake sample has no send time, so A, finished in the first array, gets no end.
  await expect(forgotten.nth(2).locator('.roslurk-goal-time')).toHaveText('ended before the click')
  await expect(forgotten.nth(0)).toHaveClass(/roslurk-goal-gone/)
  await panel.screenshot({ path: shot('goals', 'goals-block-light') })
})

test('B1201 a running goal over slowAfter shows its duration in the warning colour and one slow finding in the doctor list', async ({ page }) => {
  await page.goto(GOALS) // slowAfter is 5 s by default, and goal E has run for hours
  await cardDrawn(page)
  await row(page, 'node:/arm/move_group', '/move_action').click()
  const goals = page.getByTestId('inspect').getByTestId('goals')
  // From the last array on, E is the one running goal. The tap B1200 opened may still be open, so this page's first
  // array can be that one, with B already ended.
  await expect(goals.locator(':scope > [data-goal]').first()).toHaveAttribute('data-goal', new RegExp(`^${E}`), { timeout: 10_000 })
  const warning = await page.evaluate(() => {
    const probe = document.body.appendChild(document.createElement('span'))
    probe.style.color = 'var(--doctor-warning)'
    const colour = getComputedStyle(probe).color
    probe.remove()
    return colour
  })
  const shown = goals.locator(':scope > [data-goal]')
  await expect(shown.nth(0).locator('.roslurk-goal-time')).toHaveCSS('color', warning)
  await expect(shown.nth(1).locator('.roslurk-goal-time')).not.toHaveCSS('color', warning) // B has ended
  const slow = page.locator('[data-testid="doctor-entry"][data-check="slow"]')
  await expect(slow).toHaveCount(1)
  await expect(slow).toHaveAttribute('data-subject', '/move_action')
  await expect(slow).toContainText(/goal 420751 running for \d+\.\d s, over 5 s/)
  await page.getByTestId('inspect').getByRole('button', { name: 'close' }).click()
  await expect(slow).toHaveCount(0) // the finding goes with the selection
})
