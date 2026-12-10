import { expect, test, type Page } from '@playwright/test'
import { existsSync } from 'node:fs'
import { CHOICES } from '../src/settings'
import { card, cardDrawn, cardOrBoxDrawn, hook, row, select, shot } from './helpers'
import { BIG, SMALL } from './servers'

const element = (page: Page, kind: string, id: string) => page.locator(`[data-kind="${kind}"][data-view-id="${id}"]`)

test('B201 the page draws each node as a card with one row per topic', async ({ page }) => {
  await page.goto(SMALL)
  const talker = element(page, 'card', 'node:/demo/talker')
  await expect(talker).toBeVisible({ timeout: 5000 })
  await expect(talker.locator('[data-row="/chatter"]')).toBeVisible()
  await expect(talker.locator('[data-row="/chatter"]')).toHaveAttribute('data-state', 'linked')
  await expect(page.locator('[data-kind="dot"]')).toHaveCount(0)
  await cardOrBoxDrawn(page)
  expect((await hook(page))!.cards).toBeGreaterThanOrEqual(5)
  await expect(page.locator('[data-kind="line"]')).not.toHaveCount(0)
})

test('B202 the condensed view draws boxes, and a box toggle opens that box to a frame with its card', async ({ page }) => {
  await page.goto(SMALL + '?view=condensed')
  await cardOrBoxDrawn(page)
  await expect(page.locator('[data-kind="box"]').first()).toBeVisible()
  await expect(page.locator('[data-kind="card"]')).toHaveCount(0)
  const id = (await page.locator('[data-kind="box"]', { hasText: 'demo/talker' }).getAttribute('data-view-id'))!
  // The small scenario adds and removes a node every 3 s, and the new layout can move a box under a click.
  await expect(async () => {
    if (await element(page, 'box', id).count()) await element(page, 'box', id).getByTestId('group-toggle').click()
    await expect(element(page, 'frame', id)).toBeVisible({ timeout: 1000 })
  }).toPass({ timeout: 10_000 })
  await expect(element(page, 'card', 'node:/demo/talker')).toBeVisible()
  await expect(element(page, 'box', id)).toHaveCount(0)
})

test('C201 layout time of the small card page', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const { layoutMs, cards, frames, boxes, lines } = (await hook(page))!
  console.log(`C201: layout ${layoutMs} ms for ${cards} cards, ${frames} frames, ${boxes} boxes, ${lines} lines (threshold 300 ms)`)
  expect(cards).toBeGreaterThanOrEqual(5)
})

test('C202 layout time of the 300-node card page in the full view', async ({ page }) => {
  await page.goto(BIG)
  await cardOrBoxDrawn(page)
  const { layoutMs, cards, frames, boxes, lines } = (await hook(page))!
  console.log(`C202: layout ${layoutMs} ms for ${cards} cards, ${frames} frames, ${boxes} boxes, ${lines} lines (threshold 2000 ms)`)
  expect(cards).toBe(300)
})

test('B203 a change in the settings panel rebuilds the view and writes the URL, with no reload', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const loadedAt = (await hook(page))!.loadedAt
  await expect(page.locator('.roslurk-row-type').first()).toBeVisible()
  await page.getByTestId('open-settings').click()
  const panel = page.getByTestId('settings')
  const fields = await panel.locator('[data-setting]').evaluateAll((els) => [...new Set(els.map((e) => e.getAttribute('data-setting')))])
  expect(fields.sort()).toEqual(Object.keys(CHOICES).sort()) // the panel draws every field of the settings table
  await panel.locator('[data-setting="showType"]').uncheck()
  await expect(page).toHaveURL(/[?&]showType=false(&|$)/)
  await expect(page.locator('.roslurk-row-type')).toHaveCount(0)
  expect((await hook(page))!.loadedAt).toBe(loadedAt)
  await page.reload() // the URL is the saved look
  await cardOrBoxDrawn(page)
  await expect(page.locator('[data-kind="card"]').first()).toBeVisible()
  await expect(page.locator('.roslurk-row-type')).toHaveCount(0)
})

test('B204 the legend lists the marks the page draws with one colour per process, hides no card, and switches off', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const legend = page.getByTestId('legend')
  await expect(legend).toBeVisible()
  await expect(legend.locator('[data-mark="linked"]')).toHaveCount(1)
  // Here each card is the only node of its process, so the cards' process lines are the colour keys.
  await expect(async () => {
    const processes = await page.locator('[data-kind="card"] .roslurk-card-sub').allTextContents()
    const colours = await legend.locator('[data-mark="colour"]').allTextContents()
    expect(colours.sort()).toEqual(processes.sort())
  }).toPass({ timeout: 10_000 })
  const side = (await legend.boundingBox())!
  for (const card of await page.locator('[data-kind="card"]').all()) {
    const box = (await card.boundingBox())!
    expect(box.x + box.width).toBeLessThanOrEqual(side.x) // the start zoom fits the canvas left of the legend
  }
  await page.getByTestId('filter-legend').click() // the legend's switch is in the quick filters over the canvas
  await expect(legend).toHaveCount(0)
  await expect(page).toHaveURL(/[?&]legend=false(&|$)/)
})

const chatterRow = (page: Page, card: string) => page.locator(`[data-view-id="${card}"] [data-row="/chatter"]`)

test('B205 a click on a row lights its topic on every card; with focus=fade the rest fades; the bar names the topic', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await select(chatterRow(page, 'node:/demo/talker'))
  await expect(chatterRow(page, 'node:/demo/listener')).toHaveClass(/\broslurk-lit\b/)
  await expect(page.locator('.faded')).toHaveCount(0)
  await expect(page.getByTestId('selection')).toContainText('/chatter')
  await expect(page.getByTestId('selection')).toContainText('std_msgs/msg/String')

  await page.goto(SMALL + '?focus=fade')
  await cardOrBoxDrawn(page)
  await select(chatterRow(page, 'node:/demo/talker'))
  await expect(chatterRow(page, 'node:/demo/listener')).toHaveClass(/\broslurk-lit\b/)
  await expect(element(page, 'card', 'node:/camera/driver')).toHaveClass(/\bfaded\b/)
  await expect(element(page, 'card', 'node:/demo/listener')).not.toHaveClass(/\bfaded\b/)
  await expect(page.getByTestId('selection')).toContainText('/chatter')
})

test('B205 a click on a line selects it and the bar names its topic', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const line = page.locator('[data-kind="line"][data-view-id="line:topic:/chatter:node:/demo/talker>node:/demo/listener"]')
  await expect(async () => {
    // Click the middle of the drawn path: the line's bounding box can be empty in its middle.
    const at = await line.locator('path.roslurk-line').evaluate((el) => {
      const path = el as SVGPathElement
      const p = path.getPointAtLength(path.getTotalLength() / 2)
      const m = path.getScreenCTM()!
      return { x: p.x * m.a + p.y * m.c + m.e, y: p.x * m.b + p.y * m.d + m.f }
    })
    await page.mouse.click(at.x, at.y)
    await expect(line).toHaveClass(/\broslurk-selected\b/, { timeout: 500 })
  }).toPass({ timeout: 10_000 })
  await expect(page.getByTestId('selection')).toContainText('/chatter')
  await expect(chatterRow(page, 'node:/demo/talker')).toHaveClass(/\broslurk-lit\b/)
})

test('B206 a search lights every row of each matching topic, and an empty field lights nothing', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await page.getByTestId('search').fill('chat')
  // Read every /chatter row at one moment: late_node and its row come and go every 3 s.
  await expect(async () => {
    const classes = await page.locator('[data-row="/chatter"]').evaluateAll((rows) => rows.map((row) => row.className))
    expect(classes.length).toBeGreaterThanOrEqual(2)
    for (const c of classes) expect(c).toMatch(/\broslurk-lit\b/)
  }).toPass({ timeout: 10_000 })
  await expect(page.locator('[data-row="/camera/image_raw"].roslurk-lit')).toHaveCount(0)
  expect(new URL(page.url()).search).toBe('') // the search text is not a setting
  await page.getByTestId('search').fill('')
  await expect(page.locator('.roslurk-lit')).toHaveCount(0)
})

test('C205 a hover on a row of the 300-card page lights its topic, and the layout does not run again', async ({ page }) => {
  await page.goto(BIG)
  await cardOrBoxDrawn(page)
  const before = (await hook(page))!
  const row = page.locator('[data-kind="card"] [data-state="linked"]').first()
  const topic = await row.getAttribute('data-row')
  const ms = await row.evaluate(
    (el) =>
      new Promise<number>((resolve) => {
        const observer = new MutationObserver(() => {
          if (!el.classList.contains('roslurk-lit')) return
          observer.disconnect()
          resolve(performance.now() - start)
        })
        observer.observe(el, { attributes: true, attributeFilter: ['class'] })
        setTimeout(() => resolve(-1), 5000)
        const start = performance.now()
        // React turns a mouseover from outside its root into a mouseenter on the row.
        el.dispatchEvent(new MouseEvent('mouseover', { bubbles: true, relatedTarget: document.body }))
      }),
  )
  const lit = await page.locator(`[data-row="${topic}"].roslurk-lit`).count()
  console.log(`C205: hover lit ${topic} on ${lit} rows in ${ms.toFixed(1)} ms (300 cards, ${before.lines} lines, no threshold)`)
  expect(ms).toBeGreaterThanOrEqual(0)
  const after = (await hook(page))!
  expect([after.seq, after.layoutMs]).toEqual([before.seq, before.layoutMs])
})

const tableRow = (page: Page, id: string) => page.locator(`[data-testid="topic-table"] [data-link="${id}"]`)

test('B208 the topic table lists every topic under the canvas; its columns and its order follow the settings', async ({ page }) => {
  await page.goto(SMALL + '?table=false') // the table is on by default (R1045)
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('topic-table')).toHaveCount(0)
  await page.getByTestId('open-settings').click()
  const panel = page.getByTestId('settings')
  await panel.locator('[data-setting="table"]').check()
  const table = page.getByTestId('topic-table')
  await expect(table).toBeVisible()
  await expect(page).not.toHaveURL(/[?&]table=/) // on is the default, so the URL drops the key
  await expect(table.getByRole('columnheader')).toHaveCount(7) // state, topic, type, writers, readers, QoS and rate
  await expect(tableRow(page, 'link:topic:/chatter').locator('[data-column="writers"]')).toHaveText('demo/talker')
  await expect(tableRow(page, 'link:topic:/rosout')).toHaveCount(1) // the table lists infrastructure the canvas hides (R1241)
  const canvas = (await page.locator('.react-flow').boundingBox())!
  const strip = (await table.boundingBox())!
  expect(canvas.y + canvas.height).toBeLessThanOrEqual(strip.y + 1) // the table sits under the canvas

  await panel.locator('[data-setting="tableType"]').uncheck()
  await expect(table.locator('[data-column="type"]')).toHaveCount(0)
  await expect(page).toHaveURL(/[?&]tableType=false(&|$)/)
  await table.getByRole('columnheader', { name: 'writers' }).click()
  await expect(page).toHaveURL(/[?&]tableSort=writers(&|$)/)
  await expect(table.getByRole('columnheader', { name: 'writers' })).toHaveAttribute('aria-sort', 'descending')
  await expect(panel.locator('[data-setting="tableSort"][value="writers"]')).toBeChecked()
})

test('B209 a table row lights its topic on the cards, the cards light the table, and a hover on a table row lights too', async ({ page }) => {
  await page.goto(SMALL + '?table=true')
  await cardOrBoxDrawn(page)
  await select(tableRow(page, 'link:topic:/chatter'))
  await expect(chatterRow(page, 'node:/demo/talker')).toHaveClass(/\broslurk-lit\b/)
  await expect(chatterRow(page, 'node:/demo/listener')).toHaveClass(/\broslurk-lit\b/)
  await expect(page.getByTestId('selection')).toContainText('/chatter')
  await expect(page.getByTestId('selection')).toContainText('std_msgs/msg/String')

  await select(row(page, 'node:/perception/detector', '/camera/image_raw'))
  await expect(tableRow(page, 'link:topic:/camera/image_raw')).toHaveClass(/\broslurk-lit\b/)
  await expect(tableRow(page, 'link:topic:/chatter')).not.toHaveClass(/\broslurk-lit\b/)
  await tableRow(page, 'link:topic:/detections').hover()
  await expect(row(page, 'node:/perception/detector', '/detections')).toHaveClass(/\broslurk-lit\b/)
  await expect(row(page, 'node:/perception/tracker', '/detections')).toHaveClass(/\broslurk-lit\b/)

  await page.goto(SMALL + '?table=true&focus=fade')
  await cardOrBoxDrawn(page)
  await select(tableRow(page, 'link:topic:/chatter'))
  await expect(tableRow(page, 'link:topic:/detections')).toHaveClass(/\bfaded\b/)
  await expect(tableRow(page, 'link:topic:/chatter')).not.toHaveClass(/\bfaded\b/)
})

test('C206 the topic table of the 300-card page shows its 1000 rows', async ({ page }) => {
  await page.goto(BIG + '?table=false') // the click below opens it; it is on by default (R1045)
  await cardOrBoxDrawn(page)
  await page.getByTestId('open-settings').click()
  const result = await page.locator('[data-setting="table"]').evaluate(
    (box) =>
      new Promise<{ commit: number; frame: number; rows: number }>((resolve) => {
        const observer = new MutationObserver(() => {
          const rows = document.querySelectorAll('[data-testid="topic-table"] [data-link]').length
          if (rows === 0) return
          observer.disconnect()
          const commit = performance.now() - start
          // The timeout after the animation frame runs once the browser has painted that frame.
          requestAnimationFrame(() => setTimeout(() => resolve({ commit, frame: performance.now() - start, rows }), 0))
        })
        observer.observe(document.body, { childList: true, subtree: true })
        const start = performance.now()
        ;(box as HTMLInputElement).click()
      }),
  )
  console.log(
    `C206: table of ${result.rows} rows: ${result.commit.toFixed(1)} ms to the commit, ` +
      `${result.frame.toFixed(1)} ms to the next frame (proposed budget 100 ms)`,
  )
  expect(result.rows).toBe(1000)
})

for (const [name, query, threshold] of [
  ['C3', '?expand=all&table=true', 2000],
  ['C4', '?view=condensed&frameBy=namespace&table=true', 300],
] as const) {
  test(`C207 layout time of the ${name} setup with the topic table open`, async ({ page }) => {
    await page.goto(BIG + query)
    await cardOrBoxDrawn(page)
    await expect(page.getByTestId('topic-table').locator('[data-link]').first()).toBeVisible()
    const { layoutMs, cards, boxes, lines } = (await hook(page))!
    console.log(`C207: ${name} with the table open: layout ${layoutMs} ms for ${cards} cards, ${boxes} boxes, ${lines} lines (threshold ${threshold} ms)`)
    expect(cards + boxes).toBeGreaterThan(0)
  })
}

test('B210 the mini-map draws every card in its corner at its size, lights with the canvas, and a click moves the canvas', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const map = page.getByTestId('rf__minimap')
  await expect(map).toBeVisible()
  // Count both at one moment: late_node and its card come and go every 3 s.
  await expect(async () => {
    const [onCanvas, onMap] = await page.evaluate(() =>
      ['[data-kind="card"]', '[data-mini-kind="card"]'].map((selector) => document.querySelectorAll(selector).length),
    )
    expect(onMap).toBe(onCanvas)
    expect(onMap).toBeGreaterThanOrEqual(5)
  }).toPass({ timeout: 10_000 })
  const near = (a: number, b: number) => expect(Math.abs(a - b)).toBeLessThanOrEqual(3)
  let canvas = (await page.locator('.react-flow').boundingBox())!
  let box = (await map.boundingBox())!
  near(box.width, 200)
  near(box.height, 150)
  expect(canvas.x + canvas.width - (box.x + box.width)).toBeLessThan(40) // bottom right
  expect(canvas.y + canvas.height - (box.y + box.height)).toBeLessThan(40)

  await page.getByTestId('search').fill('chat')
  await expect(map.locator('[data-mini="node:/demo/talker"]')).toHaveClass(/\broslurk-lit\b/)
  await expect(map.locator('[data-mini="node:/demo/listener"]')).toHaveClass(/\broslurk-lit\b/)
  await expect(map.locator('[data-mini="node:/camera/driver"]')).not.toHaveClass(/\broslurk-lit\b/)
  const viewport = () => page.locator('.react-flow__viewport').getAttribute('style')
  const before = await viewport()
  await map.click({ position: { x: 12, y: 12 } })
  await expect.poll(viewport).not.toBe(before)

  await page.goto(SMALL + '?minimapCorner=top-left&minimapSize=large')
  await cardOrBoxDrawn(page)
  canvas = (await page.locator('.react-flow').boundingBox())!
  box = (await page.getByTestId('rf__minimap').boundingBox())!
  near(box.width, 300)
  near(box.height, 225)
  expect(box.x - canvas.x).toBeLessThan(40) // top left
  expect(box.y - canvas.y).toBeLessThan(40)
  await page.goto(SMALL + '?minimap=false')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('rf__minimap')).toHaveCount(0)
})

test('C208 a hover on a row of the 300-card page lights it, its table row and its mini-map card', async ({ page }) => {
  await page.goto(BIG + '?table=true')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('rf__minimap')).toBeVisible()
  const before = (await hook(page))!
  const row = page.locator('[data-kind="card"] [data-state="linked"]').first()
  const topic = (await row.getAttribute('data-row'))!
  const ms = await row.evaluate(
    (el, link) =>
      new Promise<{ row: number; table: number; mini: number }>((resolve) => {
        const card = el.closest('[data-kind="card"]')!.getAttribute('data-view-id')!
        const targets = {
          row: el,
          table: document.querySelector(`[data-link="${CSS.escape(link)}"]`)!,
          mini: document.querySelector(`[data-mini="${CSS.escape(card)}"]`)!,
        }
        const times = { row: -1, table: -1, mini: -1 }
        const observer = new MutationObserver(() => {
          const now = performance.now() - start
          for (const key of ['row', 'table', 'mini'] as const) {
            if (times[key] < 0 && targets[key].classList.contains('roslurk-lit')) times[key] = now
          }
          if (Object.values(times).every((t) => t >= 0)) {
            observer.disconnect()
            resolve(times)
          }
        })
        for (const target of Object.values(targets)) observer.observe(target, { attributes: true, attributeFilter: ['class'] })
        setTimeout(() => resolve(times), 5000)
        const start = performance.now()
        // React turns a mouseover from outside its root into a mouseenter on the row.
        el.dispatchEvent(new MouseEvent('mouseover', { bubbles: true, relatedTarget: document.body }))
      }),
    'link:topic:' + topic,
  )
  console.log(
    `C208: hover lit ${topic}: its row in ${ms.row.toFixed(1)} ms, its table row in ${ms.table.toFixed(1)} ms, ` +
      `its mini-map card in ${ms.mini.toFixed(1)} ms (table and mini-map on, no threshold)`,
  )
  for (const t of Object.values(ms)) expect(t).toBeGreaterThanOrEqual(0)
  const after = (await hook(page))!
  expect([after.seq, after.layouts]).toEqual([before.seq, before.layouts])
})

test('B211 the table, the mini-map, each of their settings, and a click or a hover on a table row run no layout', async ({ page }) => {
  await page.goto(BIG + '?table=false') // the table is on by default (R1045)
  await cardOrBoxDrawn(page)
  const before = (await hook(page))!
  expect(before.layouts).toBeGreaterThanOrEqual(1)
  await page.getByTestId('open-settings').click()
  const panel = page.getByTestId('settings')
  await panel.locator('[data-setting="table"]').check()
  const table = page.getByTestId('topic-table')
  await expect(table.locator('[data-link]').first()).toBeVisible()
  await panel.locator('[data-setting="tableType"]').uncheck()
  await table.getByRole('columnheader', { name: 'readers' }).click()
  await panel.locator('[data-setting="minimapCorner"][value="top-left"]').check()
  await panel.locator('[data-setting="minimapSize"][value="small"]').check()
  await panel.locator('[data-setting="minimap"]').uncheck()
  await expect(page.getByTestId('rf__minimap')).toHaveCount(0)
  await panel.locator('[data-setting="minimap"]').check()
  await expect(page.getByTestId('rf__minimap')).toBeVisible()
  const rows = table.locator('[data-link]')
  await rows.nth(0).click()
  await expect(rows.nth(0)).toHaveClass(/\broslurk-selected\b/)
  await rows.nth(1).hover()
  await expect(rows.nth(1)).toHaveClass(/\broslurk-lit\b/)
  await page.waitForTimeout(500) // A layout of the 300 cards takes about 20 ms, so one that started would end by now.
  const after = (await hook(page))!
  expect([after.layouts, after.seq]).toEqual([before.layouts, before.seq])
  // The count does move: compact rows change the layout key, and the page lays out once.
  await panel.locator('[data-setting="density"][value="compact"]').check()
  await expect.poll(async () => (await hook(page))!.layouts).toBe(before.layouts + 1)
})

test('B1045 the topic table shows by default, and table=false hides it', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await expect(tableRow(page, 'link:topic:/chatter')).toBeVisible()
  await page.goto(SMALL + '?table=false')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('topic-table')).toHaveCount(0)
})

test('B1046 the table filter hides the rows it does not match and counts the rest; Escape empties it; the search stays apart', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const rows = page.locator('[data-testid="topic-table"] [data-link]')
  const count = page.getByTestId('table-count')
  const field = page.getByTestId('table-filter')
  await expect(count).toHaveText(/^(\d+) of \1 topics$/)
  await field.fill('CHAT')
  await expect(rows).toHaveCount(1)
  await expect(tableRow(page, 'link:topic:/chatter')).toBeVisible()
  await expect(count).toHaveText(/^1 of \d+ topics$/)
  await expect(page.locator('.roslurk-row.roslurk-lit')).toHaveCount(0) // the filter lights nothing on the cards
  await expect(page.getByTestId('search')).toHaveValue('')

  await field.fill('msg/String')
  await expect(tableRow(page, 'link:topic:/chatter')).toBeVisible()
  await expect.poll(async () => (await rows.locator('[data-column="type"]').allTextContents()).every((t) => /msg\/String/i.test(t))).toBe(true)

  await field.press('Escape')
  await expect(field).toHaveValue('')
  await expect(count).toHaveText(/^(\d+) of \1 topics$/)
  const all = await rows.count()
  await page.getByTestId('search').fill('chat') // the search lights the /chatter rows and hides no table row
  await expect(chatterRow(page, 'node:/demo/talker')).toHaveClass(/\broslurk-lit\b/)
  await expect(rows).toHaveCount(all)
  await expect(field).toHaveValue('')
})

test('B1047 the table height follows a drag on its top edge and the arrow keys, holds while it closes, and a double click resets it', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const table = page.getByTestId('topic-table')
  const height = async () => (await table.boundingBox())!.height
  await expect.poll(height).toBe(360)
  const handle = page.getByTestId('resize-bottom')
  await expect(handle).toHaveAttribute('role', 'separator')
  await expect(handle).toHaveAttribute('aria-orientation', 'horizontal')
  const box = (await handle.boundingBox())!
  const [x, y] = [box.x + box.width / 2, box.y + box.height / 2]
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x, y - 100, { steps: 5 })
  await page.mouse.up()
  await expect.poll(height).toBe(460)
  await handle.focus()
  await page.keyboard.press('ArrowDown')
  await expect.poll(height).toBe(444)
  const canvas = (await page.locator('.react-flow').boundingBox())!
  expect(canvas.y + canvas.height).toBeLessThanOrEqual((await handle.boundingBox())!.y + 1) // the canvas ends above the handle

  await page.getByTestId('open-settings').click()
  const tableSetting = page.getByTestId('settings').locator('[data-setting="table"]')
  await tableSetting.uncheck()
  await expect(table).toHaveCount(0)
  await tableSetting.check()
  await expect.poll(height).toBe(444)
  await page.getByTestId('resize-bottom').dblclick()
  await expect.poll(height).toBe(360)
})

const THEME_BG = { light: 'rgb(245, 245, 244)', dark: 'rgb(13, 16, 17)', sepia: 'rgb(232, 220, 198)', sequoia: 'rgb(25, 20, 17)' } // --bg of each theme

test('B1048 a forced theme draws its colours whatever the browser prefers', async ({ page }) => {
  const look = () =>
    page.evaluate(() => ({
      theme: document.documentElement.dataset.theme,
      bg: getComputedStyle(document.body).backgroundColor,
      scheme: getComputedStyle(document.documentElement).colorScheme,
    }))
  const forced = [['dark', 'light', 'dark'], ['light', 'dark', 'light'], ['sepia', 'dark', 'light'], ['sequoia', 'light', 'dark']] as const
  for (const [theme, prefers, scheme] of forced) {
    await page.emulateMedia({ colorScheme: prefers })
    await page.goto(`${SMALL}?theme=${theme}`)
    await cardOrBoxDrawn(page)
    expect(await look()).toEqual({ theme, bg: THEME_BG[theme], scheme })
  }
})

test('B1093 the theme list in the bar holds the five themes, and one pick sets any of them', async ({ page }) => {
  const look = () =>
    page.evaluate(() => ({
      theme: document.documentElement.dataset.theme,
      bg: getComputedStyle(document.body).backgroundColor,
      scheme: getComputedStyle(document.documentElement).colorScheme,
    }))
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  const list = page.getByTestId('theme')
  expect(await list.evaluate((el) => (el as HTMLSelectElement).tabIndex)).toBe(0) // in the tab order
  await expect(list).toHaveAccessibleName('theme')
  expect(await list.locator('option').allTextContents()).toEqual(['system', 'light', 'dark', 'sepia', 'sequoia'])
  await expect(list).toHaveValue('system')
  expect(await look()).toEqual({ theme: 'system', bg: THEME_BG.light, scheme: 'light dark' })
  // The list covers the button, a sun and the word theme, so a click on the button opens it.
  const theme = list.locator('xpath=..')
  const [button, select] = await Promise.all([theme.boundingBox(), list.boundingBox()])
  expect([select!.width, select!.height]).toEqual([button!.width, button!.height])
  await expect(theme.locator('.roslurk-sun')).toBeVisible()
  await expect(theme.locator('.roslurk-theme-word')).toHaveText('theme')
  await expect(theme.locator('.roslurk-theme-word')).toBeVisible()
  expect(button!.width).toBeLessThan(80)
  // On a narrow bar, where the search field takes its smallest width, the word goes and the sun stays.
  await page.setViewportSize({ width: 1000, height: 1000 })
  await expect(theme.locator('.roslurk-theme-word')).toBeHidden()
  await expect(theme.locator('.roslurk-sun')).toBeVisible()
  expect((await theme.boundingBox())!.width).toBeLessThan(32)
  await page.setViewportSize({ width: 1600, height: 1000 })

  // One pick reaches any theme, in any order.
  for (const theme of ['sequoia', 'light', 'sepia', 'dark'] as const) {
    await list.selectOption(theme)
    await expect(list.locator('xpath=..')).toHaveAttribute('title', `theme: ${theme}`)
    await expect(page).toHaveURL(new RegExp(`[?&]theme=${theme}(&|$)`))
    expect((await look()).bg).toBe(THEME_BG[theme])
  }
  await list.selectOption('system')
  await expect(page).not.toHaveURL(/[?&]theme=/)
})

test('B1094 a new layout moves the cards, and the selected card stays where it was on the screen', async ({ page }) => {
  await page.goto(`${SMALL}?legend=false`)
  await cardDrawn(page)
  // The card lowest in the picture: tighter rows above it move it up in the layout.
  const id = await page.evaluate(() => {
    const top = (node: Element) => Number(/translate\([-\d.]+px, ([-\d.]+)px\)/.exec((node as HTMLElement).style.transform)?.[1] ?? 0)
    const nodes = [...document.querySelectorAll('.react-flow__node')].filter((node) => node.querySelector('[data-kind="card"]'))
    return nodes.reduce((low, node) => (top(node) > top(low) ? node : low)).getAttribute('data-id')!
  })
  await select(card(page, id))
  const read = async () => ({
    box: (await card(page, id).boundingBox())!,
    flow: await page.evaluate((id) => (document.querySelector(`.react-flow__node[data-id="${id}"]`) as HTMLElement).style.transform, id),
    layouts: (await hook(page))!.layouts,
  })
  const before = await read()
  await page.getByTestId('open-settings').click()
  await page.locator('[data-setting="density"][value="compact"]').check()
  await page.waitForFunction((n) => (window.__roslurk?.layouts ?? 0) > n, before.layouts)
  await expect.poll(async () => (await read()).flow).not.toBe(before.flow) // the layout moved the card
  const after = await read()
  expect(Math.abs(after.box.x - before.box.x)).toBeLessThan(1)
  expect(Math.abs(after.box.y - before.box.y)).toBeLessThan(1)
})

const PAGES = [['small', SMALL], ['300', BIG]] as const

for (const scheme of ['light', 'dark'] as const) {
  for (const [name, url] of PAGES) {
    test(`B207 the ${name} card page in the ${scheme} scheme is saved as a screenshot`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme })
      await page.goto(url)
      await cardOrBoxDrawn(page)
      const file = shot('readable-graph', `${name}-${scheme}`)
      await page.screenshot({ path: file })
      expect(existsSync(file)).toBe(true)
    })
  }
}

// Each step 4 shot: the file name, the page, the scheme, and a search that lights some topics, or null.
const STEP4_SHOTS = [
  ['small-table-light', SMALL + '?table=true', 'light', 'chat'],
  ['300-table-dark', BIG + '?table=true&tableSort=readers', 'dark', 'topic_12'],
  ['small-minimap-dark', SMALL + '?minimapSize=large', 'dark', 'chat'],
  ['300-minimap-light', BIG + '?minimapSize=large', 'light', 'topic_12'],
] as const

for (const [name, url, scheme, search] of STEP4_SHOTS) {
  test(`B212 the ${name} page is saved as a screenshot`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme })
    await page.goto(url)
    await cardOrBoxDrawn(page)
    await page.getByTestId('search').fill(search)
    await expect(page.locator('[data-mini].roslurk-lit').first()).toBeVisible()
    const file = shot('readable-graph', name)
    await page.screenshot({ path: file })
    expect(existsSync(file)).toBe(true)
  })
}

test('B213 the tile layout draws every card and line, routed; a switch back to flow runs the layout once', async ({ page }) => {
  await page.goto(SMALL + '?layout=tiles')
  await cardOrBoxDrawn(page)
  const small = (await hook(page))!
  expect(small.cards).toBeGreaterThanOrEqual(5)
  await expect(page.locator('[data-kind="line"]')).toHaveCount(small.lines)
  // Each node of the small scenario is its own process, so every line runs between tiles and turns at least once.
  const paths = await page.locator('[data-kind="line"] path.roslurk-line').evaluateAll((els) => els.map((e) => e.getAttribute('d') ?? ''))
  expect(paths.some((d) => d.includes('Q'))).toBe(true)

  await page.goto(BIG + '?layout=tiles') // static, so only the switch can run a layout
  await cardOrBoxDrawn(page)
  const before = (await hook(page))!
  expect(before.cards).toBe(300)
  await page.getByTestId('open-settings').click()
  await page.getByTestId('settings').locator('[data-setting="layout"][value="flow"]').check()
  await expect(page).not.toHaveURL(/[?&]layout=/)
  await expect.poll(async () => (await hook(page))!.layouts).toBe(before.layouts + 1)
  expect((await hook(page))!.seq).toBe(before.seq)
})

test('C211 layout time of the 300-node card page with tiles', async ({ page }) => {
  for (const query of ['?layout=tiles', '?layout=tiles&frameBy=namespace']) {
    await page.goto(BIG + query)
    await cardOrBoxDrawn(page)
    const { layoutMs, cards, frames, lines } = (await hook(page))!
    console.log(`C211 ${query}: layout ${layoutMs} ms for ${cards} cards, ${frames} frames, ${lines} lines (threshold 2000 ms)`)
    expect(cards).toBe(300)
  }
})

// Each step 5 shot: the file name, the page and the scheme.
const STEP5_SHOTS = [
  ['small-tiles-light', SMALL + '?layout=tiles', 'light'],
  ['300-tiles-dark', BIG + '?layout=tiles&frameBy=namespace', 'dark'],
] as const

for (const [name, url, scheme] of STEP5_SHOTS) {
  test(`B214 the ${name} page is saved as a screenshot`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme })
    await page.goto(url)
    await cardOrBoxDrawn(page)
    const file = shot('readable-graph', name)
    await page.screenshot({ path: file })
    expect(existsSync(file)).toBe(true)
  })
}
