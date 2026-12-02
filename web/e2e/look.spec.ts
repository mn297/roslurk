/**
 * Check the page's look and its font: the three font variables and the setting `font`, the shipped fonts as `serve`
 * answers them, the 13 px type with its small capitals, the title strips, the table's dense rows and their grounds,
 * and panel heads that keep their parts apart at their minimum width.
 */
import { expect, test, type Locator, type Page } from '@playwright/test'
import { card, cardDrawn, select } from './helpers'
import { DOCTOR, INSPECT, SMALL, SYSTEMS } from './servers'

const MONO = 'ui-monospace, "DejaVu Sans Mono", monospace' // --font-mono as Chrome writes it back

/** Read the three font variables of `<html>` as Chrome computes them. */
const fontVars = (page: Page) =>
  page.evaluate(() => {
    const style = getComputedStyle(document.documentElement)
    const read = (name: string) => style.getPropertyValue(name).trim()
    return { ui: read('--font-ui'), table: read('--font-table'), mono: read('--font-mono') }
  })

/** Read computed style properties of the element `locator` finds. */
const styleOf = (locator: Locator, names: string[]) =>
  locator.evaluate((el, names) => names.map((name) => getComputedStyle(el).getPropertyValue(name)), names)

/** Resolve a CSS colour value in the context of the element `locator` finds, so its `var()`s take that element's values. */
const colourIn = (locator: Locator, value: string) =>
  locator.evaluate((el, value) => {
    const probe = document.createElement('span')
    probe.style.backgroundColor = value
    el.appendChild(probe)
    const colour = getComputedStyle(probe).backgroundColor
    probe.remove()
    return colour
  }, value)

test('B1051 the font setting sets the UI and table variables; by default the rows draw in a loaded Inter and the cards stay mono', async ({ page }) => {
  await page.goto(SMALL)
  await cardDrawn(page)
  const talker = card(page, 'node:/demo/talker')
  const cardFont = () => talker.evaluate((el) => [getComputedStyle(el).fontFamily, (el as HTMLElement).offsetWidth] as const)
  expect(await fontVars(page)).toEqual({ ui: MONO, table: '"Inter", system-ui, sans-serif', mono: MONO })
  const row = page.locator('.roslurk-tbody .roslurk-trow').first()
  expect((await styleOf(row, ['font-family']))[0]).toMatch(/^"?Inter"?, /)
  await expect.poll(() => page.evaluate(async () => {
    await document.fonts.ready
    const loaded = [...document.fonts].some((face) => face.family.replace(/"/g, '') === 'Inter' && face.status === 'loaded')
    return loaded && document.fonts.check('11px Inter')
  })).toBe(true)
  const [family, width] = await cardFont()
  expect(family).toBe(MONO)

  for (const [font, stack] of [
    ['inter', '"Inter", system-ui, sans-serif'],
    ['system', 'system-ui, sans-serif'],
    ['plex', '"IBM Plex Sans", system-ui, sans-serif'],
  ] as const) {
    await page.goto(`${SMALL}?font=${font}`)
    await cardDrawn(page)
    expect(await page.evaluate(() => document.documentElement.dataset.font)).toBe(font)
    expect(await fontVars(page), font).toEqual({ ui: stack, table: stack, mono: MONO })
    expect(await cardFont(), font).toEqual([MONO, width]) // the card keeps its font and its laid-out width
  }
})

test('B1052 serve answers each font file of the stylesheet with font/woff2', async ({ page }) => {
  await page.goto(SMALL)
  await cardDrawn(page)
  const faces = await page.evaluate(() =>
    [...document.styleSheets].flatMap((sheet) =>
      [...sheet.cssRules].filter((rule) => rule instanceof CSSFontFaceRule).map((rule) => {
        const style = (rule as CSSFontFaceRule).style
        const src = /url\("?([^")]+)"?\)/.exec(style.getPropertyValue('src'))![1]
        return {
          face: `${style.getPropertyValue('font-family').replace(/"/g, '')} ${style.getPropertyValue('font-weight')}`,
          url: new URL(src, sheet.href ?? location.href).href,
        }
      })))
  expect(faces.map(({ face }) => face)).toEqual([
    'Inter 400', 'Inter 600', 'Inter 700', 'IBM Plex Sans 400', 'IBM Plex Sans 600', 'IBM Plex Sans 700',
  ])
  for (const { face, url } of faces) {
    const response = await page.request.get(url)
    expect(response.status(), face).toBe(200)
    expect(response.headers()['content-type'], face).toBe('font/woff2')
    expect((await response.body()).subarray(0, 4).toString('latin1'), face).toBe('wOF2') // the WOFF2 signature
  }
})

test('B1053 UI text is 13 px with digits of one width, cards 11 px, four headings in small capitals, titles on a strip', async ({ page }) => {
  await page.goto(`${SYSTEMS}?systems=1`)
  await cardDrawn(page)
  await page.getByTestId('open-settings').click()
  await select(card(page, 'node:/demo/talker'))
  expect(await styleOf(page.locator('body'), ['font-size', 'font-variant-numeric'])).toEqual(['13px', 'tabular-nums'])
  for (const testId of ['inspect', 'systems']) expect(await styleOf(page.getByTestId(testId), ['font-size'])).toEqual(['13px'])
  expect(await styleOf(card(page, 'node:/demo/talker'), ['font-size'])).toEqual(['11px'])

  const headings = {
    'settings group': page.getByTestId('settings').locator('legend').first(),
    'table header': page.locator('.roslurk-thead [role="columnheader"]').first(),
    'fact key': page.getByTestId('inspect').locator('.roslurk-fact-key').first(),
    'systems header': page.getByTestId('systems-table').locator('th').first(),
  }
  for (const [name, heading] of Object.entries(headings)) {
    const caps = await styleOf(heading, ['text-transform', 'font-size', 'font-weight', 'letter-spacing'])
    expect(caps, name).toEqual(['uppercase', '10px', '600', '0.6px'])
  }

  const head = card(page, 'node:/demo/talker').locator('.roslurk-card-head')
  const strip = (await styleOf(head, ['background-color']))[0]
  expect(strip).not.toBe('rgba(0, 0, 0, 0)')
  expect(strip).toBe(await colourIn(head, 'color-mix(in srgb, var(--tint, var(--edge)) 16%, transparent)'))
})

test('B1055 table rows are 17 px, every second one shaded, a loose row on its state ground, a lit row on its light', async ({ page }) => {
  // With no doctor mark and no rate, no row takes the error or the silent ground of R1059: /scan and /odom keep R1055's.
  await page.goto(`${DOCTOR}?doctorMarks=false&showRate=false&tableRate=false`)
  await cardDrawn(page)
  const rows = page.locator('.roslurk-tbody .roslurk-trow')
  // The doctor scenario's rows by name: two loose, then two linked. The second loose row is also a shaded one.
  await expect(rows).toHaveCount(4)
  expect(await rows.evaluateAll((els) => els.map((el) => el.getAttribute('data-state')))).toEqual(['loose', 'loose', 'linked', 'linked'])
  const table = page.getByTestId('topic-table')
  const ground = {
    loose: await colourIn(table, 'color-mix(in srgb, var(--state-lost) 10%, transparent)'),
    zebra: await colourIn(table, 'var(--group)'),
    lit: await colourIn(table, 'var(--hl)'),
    bar: await colourIn(table, 'color-mix(in srgb, var(--text) 9%, var(--box))'),
  }
  const look = (i: number) => styleOf(rows.nth(i), ['height', 'background-color', 'background-image'])
  expect([await look(0), await look(1), await look(2), await look(3)]).toEqual([
    ['17px', ground.loose, 'none'],
    ['17px', ground.loose, 'none'], // the state ground wins over the zebra shade
    ['17px', 'rgba(0, 0, 0, 0)', 'none'],
    ['17px', ground.zebra, 'none'],
  ])
  expect(await styleOf(page.locator('.roslurk-thead'), ['background-color'])).toEqual([ground.bar])

  for (const i of [0, 3]) {
    await rows.nth(i).hover()
    expect((await look(i))[2], `row ${i}`).toMatch(/^linear-gradient/) // the hover lays its shade over any ground
  }
  await rows.nth(2).click()
  await expect(rows.nth(2)).toHaveClass(/\broslurk-lit\b/)
  expect((await look(2)).slice(1)).toEqual([ground.lit, expect.stringMatching(/^linear-gradient/)])
})

/** List each part of a head that overlaps another part, leaves the head, or a head that leaves its panel. */
async function headProblems(head: Locator, panel: Locator): Promise<string[]> {
  const box = (await head.boundingBox())!
  const outer = (await panel.boundingBox())!
  const within = (a: typeof box, b: typeof box) =>
    a.x >= b.x - 0.5 && a.y >= b.y - 0.5 && a.x + a.width <= b.x + b.width + 0.5 && a.y + a.height <= b.y + b.height + 0.5
  const apart = (a: typeof box, b: typeof box) =>
    a.x + a.width <= b.x + 0.5 || b.x + b.width <= a.x + 0.5 || a.y + a.height <= b.y + 0.5 || b.y + b.height <= a.y + 0.5
  const parts: { name: string; box: typeof box }[] = []
  for (const part of await head.locator('> *').all()) {
    const partBox = await part.boundingBox()
    if (partBox !== null) parts.push({ name: (await part.textContent()) || (await part.getAttribute('data-testid')) || '?', box: partBox })
  }
  const found = within(box, outer) ? [] : ['the head leaves its panel']
  parts.forEach((part, i) => {
    if (!within(part.box, box)) found.push(`${part.name} leaves the head`)
    for (const other of parts.slice(i + 1)) if (!apart(part.box, other.box)) found.push(`${part.name} overlaps ${other.name}`)
  })
  return found
}

test('B1056 at their minimum widths, in the fonts mono and inter, no panel head overlaps itself or leaves its panel', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  for (const font of ['mono', 'inter']) {
    await page.goto(`${DOCTOR}?font=${font}`)
    await cardDrawn(page)
    await expect(page.getByTestId('doctor-entry').first()).toBeVisible()
    await page.getByTestId('open-settings').click()
    await select(page.locator('[data-kind="card"]').first())
    await expect(page.getByTestId('inspect')).toBeVisible()
    const right = page.getByTestId('resize-right')
    for (let i = 0; i < 30; i++) await right.press('ArrowRight') // 16 px each, down to the minimum
    await expect.poll(async () => (await page.locator('.roslurk-side').boundingBox())!.width).toBe(200)
    for (const testId of ['inspect', 'doctor', 'settings', 'legend']) {
      const panel = page.getByTestId(testId)
      expect(await headProblems(panel.locator('.roslurk-panel-head'), panel), `${font} ${testId}`).toEqual([])
    }

    await page.goto(`${SYSTEMS}?systems=1&font=${font}`)
    await expect(page.getByTestId('systems-table')).toBeVisible()
    const left = page.getByTestId('resize-left')
    for (let i = 0; i < 30; i++) await left.press('ArrowLeft')
    const list = page.getByTestId('systems')
    await expect.poll(async () => (await list.boundingBox())!.width).toBe(240)
    expect(await headProblems(list.locator('.roslurk-systems-head'), list), `${font} systems`).toEqual([])
  }
})

test('B1091 in the inspect panel a name is 12 px and a detail 11 px, a line parts the blocks, and a message shows names muted and values plain', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  await page.locator('.roslurk-tbody .roslurk-trow', { hasText: '/joint_states' }).first().click()
  const panel = page.getByTestId('inspect')
  const body = panel.locator('.roslurk-message-body')
  await expect(body).toContainText('position [3]')

  const size = async (locator: Locator) => (await styleOf(locator.first(), ['font-size']))[0]
  const colour = async (locator: Locator) => (await styleOf(locator.first(), ['color']))[0]
  expect(await size(panel.locator('.roslurk-fact-value code'))).toBe('12px')
  expect(await size(panel.locator('.roslurk-fact-value .roslurk-muted'))).toBe('11px')
  expect(await size(panel.getByTestId('check'))).toBe('11px')
  expect(await size(panel.locator('.roslurk-type-tree .roslurk-type-line code'))).toBe('11px')
  expect(await size(panel.locator('.roslurk-type-name'))).toBe('11px')

  const blocks = panel.locator(':scope > .roslurk-fact')
  for (const block of await blocks.all()) expect(await styleOf(block, ['border-top-width'])).toEqual(['1px'])
  expect(await styleOf(blocks.filter({ has: page.getByTestId('message') }), ['display'])).toEqual(['block'])
  expect(await styleOf(blocks.filter({ has: page.getByTestId('type-tree') }), ['display'])).toEqual(['block'])
  expect(await styleOf(blocks.first(), ['display'])).toEqual(['grid'])

  // The text of the message is the lines as before; only the names take the muted colour.
  expect(await body.textContent()).toMatch(/^header:\n {2}stamp:\n {4}sec: \d+\n/)
  const muted = await colour(panel.locator('.roslurk-fact-key'))
  expect(await colour(body.locator('.roslurk-message-name'))).toBe(muted)
  expect(await colour(body)).toBe(await colour(panel))
  expect(await colour(body)).not.toBe(muted)
  // A detail on a lit entry takes the text colour: the muted one is too faint on the light.
  expect(await colour(panel.locator('.roslurk-entry.roslurk-lit .roslurk-muted'))).toBe(await colour(panel))
})
