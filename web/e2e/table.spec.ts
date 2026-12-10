/**
 * Check the topic table's Wireshark habits: a second header click reverses the order, the keys walk the rows, a row's
 * ground shows silence and the doctor's errors in every theme, the filter takes field terms and lives in the URL, and
 * a cell's menu writes a term into the filter.
 */
import { expect, test, type Page } from '@playwright/test'
import { cardDrawn, cardOrBoxDrawn, shot } from './helpers'
import { BIG, DOCTOR, SMALL } from './servers'

const tableRow = (page: Page, topic: string) => page.locator(`[data-testid="topic-table"] [data-link="link:topic:${topic}"]`)
const topics = (page: Page) => page.locator('.roslurk-tbody [data-column="topic"]').allTextContents()
const grid = (page: Page) => page.getByRole('grid', { name: 'Topic table' })
const field = (page: Page) => page.getByTestId('table-filter')
const filterParam = (page: Page) => new URL(page.url()).searchParams.get('tableFilter')

/** Resolve a CSS colour value inside the element of `testId`, so its `var()`s take that element's values. */
const colourIn = (page: Page, testId: string, value: string) =>
  page.getByTestId(testId).evaluate((el, value) => {
    const probe = document.createElement('span')
    probe.style.backgroundColor = value
    el.appendChild(probe)
    const colour = getComputedStyle(probe).backgroundColor
    probe.remove()
    return colour
  }, value)

/**
 * Give the lowest WCAG contrast of the texts on each row ground of `data-silent` and `data-doctor`, at rest and under
 * the hover's shade, and of the filter field's text on its ground while it has `data-parse`.
 *
 * Each ground is painted over the table's own ground on a 1 px canvas, so a colour with alpha reads as the eye sees it.
 */
function lowestContrasts(): Record<string, [number, number]> {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 1
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!
  const paint = (...colours: string[]) => {
    ctx.clearRect(0, 0, 1, 1)
    for (const colour of colours) {
      ctx.fillStyle = colour
      ctx.fillRect(0, 0, 1, 1)
    }
    return [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3)
  }
  const channel = (c: number) => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4)
  const luminance = ([r, g, b]: number[]) => 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
  const ratio = (a: number[], b: number[]) => {
    const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
  const table = document.querySelector('[data-testid="topic-table"]')!
  const probe = document.createElement('span')
  probe.style.backgroundColor = 'var(--group)'
  table.appendChild(probe)
  const shade = getComputedStyle(probe).backgroundColor
  probe.remove()
  const base = getComputedStyle(table).backgroundColor
  const result: Record<string, [number, number]> = {}
  for (const row of document.querySelectorAll<HTMLElement>('.roslurk-tbody .roslurk-trow:is([data-silent], [data-doctor])')) {
    const kind = row.dataset.doctor ?? 'silent'
    const rest = paint(base, getComputedStyle(row).backgroundColor)
    const hover = paint(base, getComputedStyle(row).backgroundColor, shade)
    for (const text of row.querySelectorAll<HTMLElement>('[data-column], .roslurk-tag')) {
      if (!text.textContent) continue
      const colour = paint(getComputedStyle(text).color)
      const old = result[kind] ?? [Infinity, Infinity]
      result[kind] = [Math.min(old[0], ratio(colour, rest)), Math.min(old[1], ratio(colour, hover))]
    }
  }
  const input = document.querySelector<HTMLInputElement>('[data-testid="table-filter"]')!
  if (input.dataset.parse) {
    const field = ratio(paint(getComputedStyle(input).color), paint(base, getComputedStyle(input).backgroundColor))
    result[`field ${input.dataset.parse}`] = [field, field]
  }
  return result
}

test('B1057 a click on the sorted header reverses the rows; a click on another header sorts it in its own direction', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const header = (name: string) => page.getByTestId('topic-table').getByRole('columnheader', { name })
  await expect(header('topic')).toHaveAttribute('aria-sort', 'ascending')
  await header('topic').click()
  await expect(page).toHaveURL(/[?&]tableDir=reverse(&|$)/)
  await expect(header('topic')).toHaveAttribute('aria-sort', 'descending')
  await expect.poll(() => topics(page)).toEqual(['/rosout', '/detections', '/chatter', '/camera/image_raw'])
  await header('topic').click()
  await expect(page).not.toHaveURL(/tableDir=/)
  await expect(header('topic')).toHaveAttribute('aria-sort', 'ascending')
  await expect.poll(() => topics(page)).toEqual(['/camera/image_raw', '/chatter', '/detections', '/rosout'])

  await header('writers').click()
  await expect(page).toHaveURL(/[?&]tableSort=writers(&|$)/)
  await expect(page).not.toHaveURL(/tableDir=/)
  await expect(header('writers')).toHaveAttribute('aria-sort', 'descending')
  await header('writers').click()
  await expect(page).toHaveURL(/[?&]tableDir=reverse(&|$)/)
  await expect(header('writers')).toHaveAttribute('aria-sort', 'ascending')
})

test('B1058 Tab reaches the rows; the arrow keys, Home and End select a row as a click does; Left still steps the timeline', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await field(page).focus()
  await page.keyboard.press('Tab')
  await expect(grid(page)).toBeFocused()
  const steps: [string, string][] = [
    ['ArrowDown', '/camera/image_raw'], ['ArrowDown', '/chatter'], ['End', '/rosout'], ['Home', '/camera/image_raw'],
    ['ArrowUp', '/camera/image_raw'],
  ]
  for (const [key, topic] of steps) {
    await page.keyboard.press(key)
    const row = tableRow(page, topic)
    await expect(row, key).toHaveAttribute('aria-selected', 'true')
    await expect(row).toHaveClass(/\broslurk-selected\b/)
    await expect(grid(page)).toHaveAttribute('aria-activedescendant', (await row.getAttribute('id'))!)
    await expect(page.getByTestId('selection')).toContainText(topic)
    await expect(page.getByTestId('inspect')).toContainText(topic)
  }
  await expect(page.getByTestId('timeline-mark').first()).toBeAttached({ timeout: 10_000 }) // a change to step back to
  await page.keyboard.press('ArrowLeft')
  await expect(page.getByTestId('status-bar').getByTestId('state')).toHaveText(/^not live:/)

  await page.goto(BIG)
  await cardOrBoxDrawn(page)
  await grid(page).focus()
  await page.keyboard.press('End')
  const last = page.locator('.roslurk-tbody .roslurk-trow').last()
  await expect(last).toHaveAttribute('aria-selected', 'true')
  await expect(last).toBeInViewport()
  const box = (await grid(page).boundingBox())!
  const lastBox = (await last.boundingBox())!
  expect(lastBox.y + lastBox.height).toBeLessThanOrEqual(box.y + box.height + 1) // scrolled into the table, not past it
})

test('B1059 silent and doctor rows take their grounds, a lit row keeps its light, and every text on them reads at 4.5:1', async ({ page }) => {
  await page.goto(`${DOCTOR}?theme=light`)
  await cardDrawn(page)
  const scan = tableRow(page, '/scan')
  await expect(scan).toHaveAttribute('data-doctor', 'error')
  await expect(tableRow(page, '/odom')).toHaveAttribute('data-silent', '', { timeout: 15_000 }) // silent after 5 s with no message
  await expect(tableRow(page, '/odom').locator('[data-column="rate"]')).toHaveText('0 Hz')
  for (const topic of ['/joint_state', '/joint_states']) await expect(tableRow(page, topic)).not.toHaveAttribute('data-doctor') // info only

  const ground = (topic: string) => tableRow(page, topic).evaluate((el) => getComputedStyle(el).backgroundColor)
  const measured: Record<string, string> = {}
  const themes = ['light', 'dark', 'sepia', 'sequoia']
  for (const [at, theme] of themes.entries()) {
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
    // No check of today gives a topic a warning; the loose /joint_states row stands in for one, for its ground. The
    // filter below draws the row anew, so each theme sets it again.
    await tableRow(page, '/joint_states').evaluate((el) => el.setAttribute('data-doctor', 'warning'))
    const mix = (token: string, share: number) => colourIn(page, 'topic-table', `color-mix(in srgb, var(${token}) ${share}%, transparent)`)
    expect(await ground('/scan'), theme).toBe(await mix('--doctor-error', 16))
    expect(await ground('/joint_states'), theme).toBe(await mix('--doctor-warning', 16))
    expect(await ground('/odom'), theme).toBe(await mix('--doctor-info', 14))
    expect(await ground('/joint_state'), theme).toBe(await mix('--state-lost', 10)) // loose, unchanged
    const error = await colourIn(page, 'topic-table', 'var(--doctor-error)')
    expect(await scan.evaluate((el) => getComputedStyle(el).boxShadow)).toContain(error) // the doctor's bar

    const lowest = await page.evaluate(lowestContrasts)
    for (const [kind, [rest, hover]] of Object.entries(lowest)) {
      measured[`${theme} ${kind}`] = `${rest.toFixed(2)}, ${hover.toFixed(2)}`
      expect(Math.min(rest, hover), `${theme} ${kind}`).toBeGreaterThanOrEqual(4.5)
    }
    expect(Object.keys(lowest).sort(), theme).toEqual(['error', 'silent', 'warning'])
    await page.screenshot({ path: shot('table', `grounds-${theme}`) })
    await scan.locator('[data-column="type"]').click({ button: 'right' })
    await expect(page.getByTestId('cell-menu')).toBeVisible()
    await page.screenshot({ path: shot('table', `cell-menu-${theme}`) })
    await page.keyboard.press('Escape')
    for (const [text, parse] of [['scan', 'ok'], ['scan foo:1', 'bad']]) {
      await field(page).fill(text)
      await expect(field(page)).toHaveAttribute('data-parse', parse)
      const [ratio] = (await page.evaluate(lowestContrasts))[`field ${parse}`]
      measured[`${theme} field ${parse}`] = ratio.toFixed(2)
      expect(ratio, `${theme} field ${parse}`).toBeGreaterThanOrEqual(4.5)
      await page.screenshot({ path: shot('table', `filter-${parse}-${theme}`) })
    }
    await field(page).fill('')
    await page.locator('.roslurk-theme').hover() // the pointer leaves the rows, as it does on the way to the bar
    if (at + 1 < themes.length) await page.getByTestId('theme').selectOption(themes[at + 1])
  }
  console.log(`B1059 lowest text contrast on each ground (rest, hover), and of the filter field: ${JSON.stringify(measured)}`)

  await scan.click()
  await expect(scan).toHaveClass(/\broslurk-lit\b/)
  expect(await ground('/scan')).toBe(await colourIn(page, 'topic-table', 'var(--hl)')) // the light wins over the ground
})

test('B1061 the filter field is green while its terms parse, red with the bad term named while one does not', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const rows = page.locator('[data-testid="topic-table"] [data-link]')
  const ground = () => field(page).evaluate((el) => getComputedStyle(el).backgroundColor)
  await field(page).fill('type:String writers:1')
  await expect.poll(() => topics(page)).toEqual(['/chatter'])
  await expect(field(page)).toHaveAttribute('data-parse', 'ok')
  expect(await ground()).toBe(await colourIn(page, 'topic-table', 'color-mix(in srgb, var(--state-live) 14%, var(--bg))'))
  await expect(page.getByTestId('table-filter-error')).toHaveCount(0)

  await field(page).fill('type:String writers:1 rate<x')
  await expect(field(page)).toHaveAttribute('data-parse', 'bad')
  await expect(field(page)).toHaveAttribute('aria-invalid', 'true')
  const note = page.getByTestId('table-filter-error')
  await expect(note).toHaveText('rate<x: not a number')
  await expect(field(page)).toHaveAttribute('aria-describedby', (await note.getAttribute('id'))!)
  expect(await ground()).toBe(await colourIn(page, 'topic-table', 'color-mix(in srgb, var(--state-lost) 14%, var(--bg))'))
  await expect.poll(() => topics(page)).toEqual(['/chatter']) // the good terms still filter
  await page.screenshot({ path: shot('table', 'filter-bad') })

  await field(page).press('Escape')
  await expect(field(page)).toHaveValue('')
  await expect(field(page)).not.toHaveAttribute('data-parse')
  await expect(rows).toHaveCount(4)
})

test('B1062 the filter text lives in the URL: a link opens its rows, typing rewrites it in place, Escape drops it', async ({ page }) => {
  await page.goto(`${SMALL}?tableFilter=type%3AImage`)
  await cardOrBoxDrawn(page)
  await expect(field(page)).toHaveValue('type:Image')
  await expect.poll(() => topics(page)).toEqual(['/camera/image_raw'])
  const entries = await page.evaluate(() => history.length)
  await field(page).press('End')
  await field(page).pressSequentially(' -topic:raw')
  await expect.poll(() => topics(page)).toEqual([])
  expect(filterParam(page)).toBe('type:Image -topic:raw')
  expect(await page.evaluate(() => history.length)).toBe(entries) // no history entry per key
  await field(page).press('Escape')
  await expect.poll(() => filterParam(page)).toBeNull()
})

test('B1063 a right click on a cell, or Shift+F10 on the rows, offers its term; a pick appends it to the filter', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const menu = page.getByTestId('cell-menu')
  const items = menu.getByRole('menuitem')
  const typeCell = tableRow(page, '/chatter').locator('[data-column="type"]')
  await typeCell.click({ button: 'right' })
  await expect(menu).toBeVisible()
  await expect(items).toHaveText(['filter by this value', 'hide this value'])
  await expect(items.first()).toBeFocused()
  await page.screenshot({ path: shot('table', 'cell-menu') })
  await page.keyboard.press('Escape')
  await expect(menu).toHaveCount(0)
  await expect(page.getByTestId('status-bar').getByTestId('state')).not.toHaveText(/^not live/)

  await typeCell.click({ button: 'right' })
  await page.getByTestId('table-count').click()
  await expect(menu).toHaveCount(0)

  await typeCell.click({ button: 'right' })
  await items.filter({ hasText: 'filter by this value' }).click()
  await expect(field(page)).toHaveValue('type:std_msgs/msg/String')
  await expect.poll(() => topics(page)).toEqual(['/chatter'])
  await tableRow(page, '/chatter').locator('[data-column="topic"]').click({ button: 'right' })
  await items.filter({ hasText: 'hide this value' }).click()
  await expect(field(page)).toHaveValue('type:std_msgs/msg/String -topic:/chatter')
  await expect.poll(() => topics(page)).toEqual([])

  await field(page).fill('')
  await grid(page).focus()
  await page.keyboard.press('ArrowDown')
  await expect(tableRow(page, '/camera/image_raw')).toHaveAttribute('aria-selected', 'true')
  await page.keyboard.press('Shift+F10')
  await expect(items.first()).toBeFocused()
  const rowBox = (await tableRow(page, '/camera/image_raw').boundingBox())!
  const menuBox = (await menu.boundingBox())!
  expect(Math.abs(menuBox.y - (rowBox.y + rowBox.height))).toBeLessThan(2) // under the row
  await page.keyboard.press('ArrowDown')
  await expect(items.nth(1)).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(menu).toHaveCount(0)
  await expect(field(page)).toHaveValue('-topic:/camera/image_raw')
  await expect(grid(page)).toBeFocused()
})

test('B1095 a double click on a row, or Enter, moves the canvas to the topic\'s cards at a zoom of 1 at most; one click does not move it', async ({ page }) => {
  await page.goto(BIG)
  await cardDrawn(page)
  const viewport = () => page.evaluate(() => (document.querySelector('.react-flow__viewport') as HTMLElement).style.transform)
  const zoom = async () => Number(/scale\(([\d.]+)\)/.exec(await viewport())![1])
  /** Whether every lit card lies inside the canvas, and how many are lit. */
  const litCards = () =>
    page.evaluate(() => {
      const canvas = document.querySelector('.roslurk-canvas')!.getBoundingClientRect()
      const lit = [...document.querySelectorAll('[data-kind="card"].roslurk-lit, [data-kind="box"].roslurk-lit')].map((el) => el.getBoundingClientRect())
      const inside = lit.every((box) => box.left >= canvas.left && box.right <= canvas.right && box.top >= canvas.top && box.bottom <= canvas.bottom)
      return { count: lit.length, inside }
    })

  // A topic whose cards the first picture does not show: the last row by name.
  const row = page.locator('[data-testid="topic-table"] .roslurk-tbody .roslurk-trow').last()
  const start = await viewport()
  await row.scrollIntoViewIfNeeded()
  await row.click()
  await expect(row).toHaveAttribute('aria-selected', 'true')
  expect(await viewport()).toBe(start) // one click selects and leaves the canvas
  expect((await litCards()).inside).toBe(false)

  await row.dblclick()
  await expect.poll(async () => (await litCards()).inside).toBe(true)
  expect((await litCards()).count).toBeGreaterThan(0)
  expect(await zoom()).toBeLessThanOrEqual(1)

  // Enter on the selected row does the same from the keyboard.
  await page.goto(BIG)
  await cardDrawn(page)
  await row.scrollIntoViewIfNeeded()
  await row.click()
  expect((await litCards()).inside).toBe(false)
  await page.getByRole('grid').focus()
  await page.keyboard.press('Enter')
  await expect.poll(async () => (await litCards()).inside).toBe(true)
  expect(await zoom()).toBeLessThanOrEqual(1)
})
