import { expect, test, type Page } from '@playwright/test'
import { card, cardOrBoxDrawn, shot } from './helpers'
import { SMALL, SYSTEMS, ZENOH } from './servers'

const systemRow = (page: Page, address: string) => page.getByTestId('systems-table').locator(`[data-address="${address}"]`)
const query = (page: Page) => new URL(page.url()).searchParams

test('B401 the systems list shows the shell row, the scan rows and the scan lines', async ({ page }) => {
  await page.goto(SYSTEMS + '?systems=1')
  const list = page.getByTestId('systems')
  await cardOrBoxDrawn(page) // the fake start hub's graph, beside the panel
  const panel = (await list.boundingBox())!
  const canvas = (await page.locator('.react-flow').boundingBox())!
  expect(panel.x + panel.width).toBeLessThanOrEqual(canvas.x)
  await expect(list.getByTestId('scan-sentence')).toHaveText(
    'Listened 10 s on 233 domains and 3 interfaces; probed local domains 0, 74 on lo', { timeout: 5000 })
  const rows = page.getByTestId('systems-table').locator('[data-address]')
  await expect(rows).toHaveCount(4)
  expect(await rows.evaluateAll((els) => els.map((el) => el.getAttribute('data-address')))).toEqual(
    ['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1'])
  await expect(systemRow(page, 'dds:5')).toContainText('this shell')
  await expect(list.getByTestId('unread-line')).toHaveText(['unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing'])
  await expect(list.getByTestId('server-line')).toHaveText([
    'discovery server: fast-discovery-[1009] on udp 7411, 11811; roslurk cannot read its clients',
    'discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients',
  ])
  await expect(list.getByTestId('not-checked')).toHaveText(
    'not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports')
  const details = systemRow(page, 'dds:71:eno1').locator('details')
  await details.locator('summary').click()
  await expect(details.locator('li')).toHaveText(['talker[1005] on fake-host', 'listener[1006] on fake-robot'])
})

test('B402 a row opens its graph, keeps the look settings and names its address in the header', async ({ page }) => {
  await page.goto(SYSTEMS + '?systems=1&layout=tiles')
  await systemRow(page, 'dds:71:eno1').getByRole('link', { name: 'dds:71:eno1' }).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:71:eno1')
  expect([query(page).get('layout'), query(page).get('systems')]).toEqual(['tiles', '1'])
  await expect(page.getByTestId('status-bar').getByTestId('address')).toHaveText('dds:71:eno1')
  await expect(page.locator('[data-kind="card"][data-view-id="node:/demo/talker"]')).toBeVisible({ timeout: 5000 })
  await expect(systemRow(page, 'dds:71:eno1')).toBeVisible()
})

test('B403 the address form shows the env lines of its picks, copies them and opens the address', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.goto(SYSTEMS + '?systems=1')
  const form = page.getByTestId('address-form')
  const boxes = form.getByRole('checkbox')
  await expect(boxes.first()).toBeVisible({ timeout: 5000 })
  for (const box of await boxes.all()) await box.uncheck()
  const env = form.getByTestId('env-block')
  await expect(env).toHaveText('export ROS_DOMAIN_ID=5')
  await form.getByRole('checkbox', { name: 'lo', exact: true }).check()
  await expect(env).toContainText('CYCLONEDDS_URI')
  // The address says lo on every host; Cyclone gets the kernel's name, lo0 on macOS (R1237 of SPEC-scan).
  await expect(env).toContainText(`NetworkInterface name="${process.platform === 'darwin' ? 'lo0' : 'lo'}"`)
  await form.getByRole('button', { name: 'Copy' }).click()
  await expect(form.getByRole('button', { name: 'Copied' })).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('export ROS_DOMAIN_ID=5')
  await form.getByRole('button', { name: 'Open' }).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:5:lo')
  await expect(page.getByTestId('status-bar').getByTestId('address')).toHaveText('dds:5:lo')
  await expect(form).toBeVisible()
})

test('B404 a busy domain waits, a bad address stops', async ({ context }) => {
  const first = await context.newPage()
  await first.goto(SYSTEMS + '?on=dds:0:eno1')
  await cardOrBoxDrawn(first)
  const second = await context.newPage()
  await second.goto(SYSTEMS + '?on=dds:0:lo')
  await expect(second.getByTestId('refused')).toContainText(
    'domain 0 is open as dds:0:eno1 in another page; waiting for it to close', { timeout: 5000 })
  const third = await context.newPage()
  let sockets = 0
  third.on('websocket', () => (sockets += 1))
  await third.goto(SYSTEMS + '?on=abc&systems=0')
  await expect(third.getByTestId('refused')).toContainText("bad address 'abc'", { timeout: 5000 })
  await third.waitForTimeout(5000)
  expect(sockets).toBe(1)
  await expect(third.getByTestId('systems')).toHaveCount(0)
  await third.getByTestId('refused').getByRole('button', { name: 'Systems list' }).click()
  await expect(third.getByTestId('systems')).toBeVisible()
})

test('B413 a switch to another address on the same domain draws at once', async ({ page }) => {
  await page.goto(SYSTEMS + '?on=dds:0:eno1&systems=1')
  await cardOrBoxDrawn(page)
  await expect(systemRow(page, 'dds:0:lo')).toBeVisible({ timeout: 5000 })
  // The fake source draws the same cards on every address, so a notice in between is the only sign of a refusal.
  await page.evaluate(() => {
    const seen = window as unknown as { sawRefused: boolean }
    seen.sawRefused = false
    new MutationObserver(() => {
      if (document.querySelector('[data-testid="refused"]')) seen.sawRefused = true
    }).observe(document.body, { childList: true, subtree: true })
  })
  await systemRow(page, 'dds:0:lo').getByRole('link', { name: 'dds:0:lo' }).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:0:lo')
  await expect(page.locator('[data-kind="card"][data-view-id="node:/demo/talker"]')).toBeVisible({ timeout: 1500 })
  await expect(page.getByTestId('status-bar').locator('.roslurk-state')).toHaveText('live', { timeout: 1500 })
  expect(await page.evaluate(() => (window as unknown as { sawRefused: boolean }).sawRefused)).toBe(false)
})

test('B405 a fake source with no scan file still draws its graph, and its list holds the shell row only', async ({ page }) => {
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('status-bar').getByTestId('address')).toHaveText('fake')
  await expect(page.getByTestId('systems')).toHaveCount(0)
  const toggle = page.getByTestId('status-bar').getByRole('button', { name: 'Systems' })
  await toggle.click()
  const list = page.getByTestId('systems')
  await expect(list).toContainText('scan is off for this serve', { timeout: 5000 })
  await expect(page.getByTestId('systems-table').locator('[data-address]')).toHaveCount(1)
  await expect(list.getByRole('button', { name: /^Scan/ })).toHaveCount(0)
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('[data-kind="card"]').first()).toBeVisible()
  expect(query(page).get('systems')).toBe('1')
  await toggle.click()
  await expect(list).toHaveCount(0)
  expect(query(page).get('systems')).toBe('0')
})

test('B406 three screenshots of the systems list and the refused notice', async ({ context }) => {
  const page = await context.newPage()
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme })
    await page.goto(SYSTEMS + '?systems=1&on=dds:71:eno1')
    await expect(page.getByTestId('scan-sentence')).toBeVisible({ timeout: 5000 })
    await systemRow(page, 'dds:71:eno1').locator('summary').click()
    await expect(page.getByTestId('env-block')).toContainText('ROS_DOMAIN_ID=5')
    await cardOrBoxDrawn(page)
    await page.screenshot({ path: shot('networks', `systems-${scheme}`), fullPage: true })
  }
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto(SYSTEMS + '?on=dds:0:eno1')
  await cardOrBoxDrawn(page)
  const second = await context.newPage()
  await second.emulateMedia({ colorScheme: 'light' })
  await second.goto(SYSTEMS + '?on=dds:0:lo')
  await expect(second.getByTestId('refused')).toContainText('waiting for it to close', { timeout: 5000 })
  await second.screenshot({ path: shot('networks', 'refused-light') })
})

/** Drag a handle's centre `dx` px sideways with the mouse. */
async function drag(page: Page, testId: string, dx: number) {
  const box = (await page.getByTestId(testId).boundingBox())!
  const x = box.x + box.width / 2
  const y = box.y + box.height / 2
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x + dx, y, { steps: 5 })
  await page.mouse.up()
}

const width = async (page: Page, selector: string) => (await page.locator(selector).boundingBox())!.width

test('B407 both side panels resize by a drag, by arrow keys, and back by a double click', async ({ page }) => {
  await page.goto(SMALL + '?systems=1')
  await cardOrBoxDrawn(page)
  await page.getByTestId('open-settings').click()
  const left = '[data-testid="systems"]'
  const right = '.roslurk-side'
  expect([await width(page, left), await width(page, right)]).toEqual([440, 260])
  await drag(page, 'resize-left', 100)
  await expect.poll(() => width(page, left)).toBe(540)
  await drag(page, 'resize-right', -80)
  await expect.poll(() => width(page, right)).toBe(340)
  await page.getByTestId('resize-right').focus()
  await page.keyboard.press('ArrowRight')
  await expect.poll(() => width(page, right)).toBe(324)
  await expect(page.getByTestId('resize-right')).toHaveAttribute('role', 'separator')
  const canvas = (await page.locator('.react-flow').boundingBox())!
  const side = (await page.locator(right).boundingBox())!
  const panel = (await page.locator(left).boundingBox())!
  expect(canvas.x).toBeGreaterThanOrEqual(panel.x + panel.width)
  expect(canvas.x + canvas.width).toBeLessThanOrEqual(side.x)
  expect(side.x - (canvas.x + canvas.width)).toBeLessThan(10) // the canvas fills the room between the handles
  await page.getByTestId('resize-left').dblclick()
  await page.getByTestId('resize-right').dblclick()
  await expect.poll(() => width(page, left)).toBe(440)
  await expect.poll(() => width(page, right)).toBe(260)
})

test('B408 a row switches the graph in place and keeps the scan', async ({ page }) => {
  let scans = 0
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === '/api/scan') scans += 1
  })
  await page.goto(SYSTEMS + '?systems=1')
  await expect(page.getByTestId('scan-sentence')).toBeVisible({ timeout: 5000 })
  await page.evaluate(() => ((window as unknown as { __mark: number }).__mark = 1))
  const address = page.getByTestId('status-bar').getByTestId('address')
  const talker = page.locator('[data-kind="card"][data-view-id="node:/demo/talker"]')
  for (const target of ['dds:71:eno1', 'dds:0:eno1']) {
    await systemRow(page, target).getByRole('link', { name: target }).click()
    await expect(address).toHaveText(target)
    await expect(talker).toBeVisible({ timeout: 5000 })
    expect(query(page).get('on')).toBe(target)
  }
  expect(await page.evaluate(() => (window as unknown as { __mark?: number }).__mark)).toBe(1)
  await expect(page.getByTestId('systems-table').locator('[data-address]')).toHaveCount(4)
  await page.goBack()
  await expect(address).toHaveText('dds:71:eno1')
  await expect(talker).toBeVisible({ timeout: 5000 })
  expect(await page.evaluate(() => (window as unknown as { __mark?: number }).__mark)).toBe(1)
  expect(scans).toBe(1)
})

const picker = (page: Page) => page.getByTestId('status-bar').getByTestId('address')
const field = (page: Page) => page.getByRole('combobox', { name: 'address' })
const options = (page: Page) => page.getByTestId('address-options').getByRole('option')

/** Make the fake server answer `/api/start` as a serve with no --on does: `address` null, where it names `fake`. */
const listOnly = (page: Page) =>
  page.route('**/api/start', async (route) => {
    const answer = await route.fetch()
    await route.fulfill({ response: answer, json: { ...(await answer.json()), address: null } })
  })

test('B409 a row click keeps the left panel on a page that had no address', async ({ page }) => {
  await listOnly(page)
  await page.goto(SYSTEMS)
  // A hub on domain 5 from B403 may linger 10 s; the page then waits on `busy` and draws when it closes.
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 15000 })
  await expect(picker(page)).toHaveText('dds:5')
  await expect(page.getByTestId('systems')).toBeVisible()
  await systemRow(page, 'dds:71:eno1').getByRole('link', { name: 'dds:71:eno1' }).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:71:eno1')
  expect(query(page).get('systems')).toBe('1')
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 5000 })
  await expect(page.getByTestId('systems')).toBeVisible()
  await expect(picker(page)).toHaveText('dds:71:eno1')
})

test('B410 the header picker lists the scan rows first, switches the graph and takes a typed address', async ({ page }) => {
  await page.goto(SYSTEMS + '?on=dds:71:eno1&systems=0')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('systems')).toHaveCount(0)
  await picker(page).click()
  await expect(options(page)).toHaveText(
    ['dds:5 · this shell', 'dds:0:eno1 · 1 process', 'dds:0:lo · 3 processes', 'dds:71:eno1 · 2 processes'], { timeout: 5000 })
  await expect(options(page).nth(3)).toHaveAttribute('aria-selected', 'true')
  await options(page).nth(1).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:0:eno1')
  await expect(picker(page)).toHaveText('dds:0:eno1')
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 5000 })
  expect(query(page).get('systems')).toBe('0') // a pick keeps the panel as it was
  await expect(page.getByTestId('systems')).toHaveCount(0)
  await picker(page).click()
  await field(page).fill('abc')
  await field(page).press('Enter')
  await expect(page.getByTestId('refused')).toContainText("bad address 'abc'", { timeout: 5000 })
  await expect(picker(page)).toHaveText('abc')
  await picker(page).click()
  await field(page).fill('dds:0')
  await expect(options(page)).toHaveText(['dds:0:eno1 · 1 process', 'dds:0:lo · 3 processes'])
  await options(page).first().click()
  await expect.poll(() => query(page).get('on')).toBe('dds:0:eno1')
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 5000 })
})

test('B411 the picker starts the first scan when it opens and switches while the scan runs', async ({ page }) => {
  let scans = 0
  let letGo: () => void = () => {}
  const held = new Promise<void>((resolve) => (letGo = resolve))
  await page.route('**/api/scan', async (route) => {
    scans += 1
    await held
    await route.continue()
  })
  await page.goto(SYSTEMS + '?on=dds:71:eno1&systems=0')
  await cardOrBoxDrawn(page)
  await page.waitForTimeout(1000)
  expect(scans).toBe(0)
  await picker(page).click()
  await expect(page.getByTestId('status-bar').getByTestId('toggle-systems').getByTestId('scanning')).toBeVisible()
  expect(scans).toBe(1)
  await expect(options(page)).toHaveText(['dds:5 · this shell', 'dds:71:eno1'])
  await options(page).first().click()
  await expect.poll(() => query(page).get('on')).toBe('dds:5')
  // A hub on domain 5 from B403 may linger 10 s; the page then waits on `busy` and draws when it closes.
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 15000 })
  await expect(page.getByTestId('status-bar').getByTestId('toggle-systems').getByTestId('scanning')).toBeVisible()
  letGo()
  await expect(page.getByTestId('status-bar').getByTestId('toggle-systems').getByTestId('scanning')).toHaveCount(0, { timeout: 5000 })
  await picker(page).click()
  await expect(options(page)).toHaveCount(4)
  await options(page).nth(1).click()
  await expect.poll(() => query(page).get('on')).toBe('dds:0:eno1')
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 5000 })
  expect(scans).toBe(1)
})

test('B412 a fresh page with no address opens the shell address beside the list and names it in the URL', async ({ page }) => {
  await listOnly(page)
  await page.goto(SYSTEMS + '?layout=tiles')
  const length = await page.evaluate(() => history.length)
  await expect.poll(() => query(page).get('on')).toBe('dds:5')
  expect([query(page).get('systems'), query(page).get('layout')]).toEqual(['1', 'tiles'])
  await expect(picker(page)).toHaveText('dds:5')
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 15000 })
  await expect(page.getByTestId('systems')).toBeVisible()
  await expect(page.getByTestId('scan-sentence')).toBeVisible({ timeout: 5000 })
  await expect(page.getByTestId('no-address')).toHaveCount(0)
  expect(await page.evaluate(() => history.length)).toBe(length)
})

test('B1044 a fresh page leaves an empty view for the busiest system, and stays after a key press', async ({ page }) => {
  await listOnly(page)
  const empty = { type: 'snapshot', schema: 2, seq: 0, source: { transport: 'dds', domain: 5 }, participants: [], nodes: [], topics: [],
    services: [], actions: [], local: null }
  const opened: string[] = []
  await page.routeWebSocket(/\/ws\?on=dds(%3A|:)(5|0(%3A|:)lo)$/, (ws) => {
    opened.push(new URL(ws.url()).searchParams.get('on')!)
    ws.send(JSON.stringify(empty))
  })
  await page.goto(SYSTEMS)
  const length = await page.evaluate(() => history.length)
  await expect(page.locator('.roslurk-empty')).toContainText('Looking for a system that is running')
  await expect.poll(() => query(page).get('on'), { timeout: 15000 }).toBe('dds:71:eno1')
  expect(opened).toEqual(['dds:5', 'dds:0:lo'])
  await expect(card(page, 'node:/demo/talker')).toBeVisible({ timeout: 5000 })
  expect(query(page).get('systems')).toBe('1')
  await expect(page.getByTestId('systems')).toBeVisible()
  expect(await page.evaluate(() => history.length)).toBe(length)

  await page.goto(SYSTEMS)
  await expect(page.locator('.roslurk-empty')).toContainText('Looking for a system that is running')
  await page.keyboard.press('Shift')
  await expect(page.locator('.roslurk-empty')).toContainText('roslurk scan')
  await page.waitForTimeout(4000)
  expect(query(page).get('on')).toBe('dds:5')
})

test('B1077 the two demo rows sit under the scanned rows, turtlesim first, and each opens its mock robot', async ({ page }) => {
  await page.goto(SYSTEMS + '?systems=1')
  const rows = page.getByTestId('systems-table').locator('[data-address]')
  await expect(rows).toHaveCount(4, { timeout: 5000 })
  const demos = page.getByTestId('demo-row')
  await expect(demos).toHaveText([/^demo\s*mock turtlesim, not a live system$/, /^demo-amr\s*mock AMR, not a live system$/])
  expect((await demos.first().boundingBox())!.y).toBeGreaterThan((await rows.last().boundingBox())!.y)
  for (const [address, cardId] of [['demo', 'node:/turtlesim'], ['demo-amr', 'node:/sick_scan']]) {
    await demos.getByRole('link', { name: address, exact: true }).click()
    await expect.poll(() => query(page).get('on')).toBe(address)
    expect(query(page).get('systems')).toBe('1')
    await expect(page.getByTestId('status-bar').getByTestId('address')).toHaveText(address)
    await expect(card(page, cardId)).toBeVisible({ timeout: 5000 })
    await expect(demos).toHaveCount(2)
    await expect(rows).toHaveCount(4)
  }
})

test('B1078 the status bar marks each demo as not a live system, a turtle moves, and the bar keeps one line at 960 px', async ({ page }) => {
  const bar = page.getByTestId('status-bar')
  const oneLine = async (width: number) => {
    for (const part of await bar.locator('> *').all()) {
      const box = await part.boundingBox()
      if (box !== null) expect(box.height, (await part.textContent()) ?? '').toBeLessThanOrEqual(24)
    }
    const fit = (await page.getByTestId('fit').boundingBox())!
    expect(fit.x + fit.width).toBeLessThanOrEqual(width)
  }
  await page.setViewportSize({ width: 1100, height: 700 })
  const state = bar.getByTestId('state')
  // In a 700 px window the 360 px table leaves a 300 px canvas: the mini-map covers the turtle's row and the IMU row
  // falls outside the window, so it gets no rate. This test reads the bar, a message and a rate, not the table.
  await page.goto(SYSTEMS + '?on=demo&systems=0&table=false')
  await expect(card(page, 'node:/turtlesim')).toBeVisible({ timeout: 5000 })
  await expect(state).toHaveText('not a live system')
  await expect(bar.getByTestId('doctor-bar')).toHaveText('✓ doctor', { timeout: 5000 })
  await card(page, 'node:/turtlesim').locator('[data-row="/turtle1/pose"]').click()
  const message = page.getByTestId('message')
  await expect(message).toContainText('linear_velocity: 2', { timeout: 5000 })
  const x = async () => (await message.locator('.roslurk-message-body').innerText()).split('\n')[0]
  const first = await x()
  await expect.poll(x, { timeout: 5000 }).not.toBe(first) // the turtle drives in a circle
  await page.goto(SYSTEMS + '?on=demo-amr&systems=0&table=false')
  await expect(card(page, 'node:/sick_scan')).toBeVisible({ timeout: 5000 })
  await expect(state).toHaveText('not a live system')
  const [dot, connecting] = await state.evaluate((el) => {
    const probe = document.body.appendChild(document.createElement('span'))
    probe.style.background = 'var(--state-connecting)'
    const colours = [getComputedStyle(el, '::before').backgroundColor, getComputedStyle(probe).backgroundColor]
    probe.remove()
    return colours
  })
  expect(dot).toBe(connecting)
  await expect(bar.getByTestId('doctor-bar')).toHaveText('doctor: 1 error, 1 info', { timeout: 5000 })
  await expect(card(page, 'node:/imu_driver').locator('[data-row="/imu/data"] .roslurk-row-rate')).toContainText('100', { timeout: 10_000 })
  await oneLine(1100)
  await card(page, 'node:/sick_scan').locator('[data-row="/scan"]').click()
  await expect(page.getByTestId('message')).toContainText('ranges', { timeout: 5000 })
  await oneLine(1100)
  await page.setViewportSize({ width: 960, height: 700 })
  await oneLine(960)
})

const ROUTED = 'zenoh:80:127.0.0.1:17447' // the bench router's port: no browser test names port 7447

test('B1123 a Zenoh row reads its processes, host, vendor and router, and opens its own address', async ({ page }) => {
  await page.goto(ZENOH + '?systems=1')
  const cells = systemRow(page, ROUTED).locator('td')
  await expect(cells.first()).toHaveText(ROUTED, { timeout: 5000 })
  await expect(cells.nth(1).locator('summary')).toHaveText('3')
  await expect(cells.nth(2)).toHaveText('1')
  await expect(cells.nth(3)).toHaveText('Zenoh 3')
  await expect(cells.nth(4)).toHaveText('router')
  await expect(page.getByTestId('not-checked')).toHaveText(
    'not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports')
  await cells.first().getByRole('link', { name: ROUTED }).click()
  await expect.poll(() => query(page).get('on')).toBe(ROUTED)
  await expect(picker(page)).toHaveText(ROUTED)
  await cardOrBoxDrawn(page) // the fake source plays its scenario on this address too
})

test('B1124 a typed Zenoh address opens, and one with a bad router host shows the server reason', async ({ page }) => {
  await page.goto(ZENOH)
  await cardOrBoxDrawn(page)
  await picker(page).click()
  await field(page).fill(ROUTED)
  await field(page).press('Enter')
  await expect.poll(() => query(page).get('on')).toBe(ROUTED)
  await expect(picker(page)).toHaveText(ROUTED)
  await picker(page).click()
  await field(page).fill('zenoh:80:ro_bot')
  await field(page).press('Enter')
  await expect(page.getByTestId('refused')).toContainText(
    "bad address 'zenoh:80:ro_bot': router host may hold letters, digits, '.' and '-' only", { timeout: 5000 })
})

test("B1235 the systems list's head shows the version of the roslurk that serves the page", async ({ page }) => {
  const { version } = await (await page.request.get(`${SYSTEMS}api/start`)).json()
  expect(version).toMatch(/^\d+\.\d+\.\d+/)
  await page.goto(`${SYSTEMS}?systems=1`)
  await expect(page.getByTestId('systems').getByTestId('version')).toHaveText(`v${version}`)
})

test('B1154 a page of a scanning serve opens with the systems list; the toggle hides it and a reload keeps it hidden', async ({ page }) => {
  await page.goto(SYSTEMS + '?on=dds:71:eno1')
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('systems')).toBeVisible()
  await expect(page.getByTestId('systems-table').locator('tbody tr').first()).toBeVisible({ timeout: 5000 }) // the scan ran
  await page.getByTestId('toggle-systems').click()
  await expect(page.getByTestId('systems')).toHaveCount(0)
  expect(query(page).get('systems')).toBe('0')
  await page.reload()
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('systems')).toHaveCount(0)
  await page.getByTestId('toggle-systems').click()
  await expect(page.getByTestId('systems')).toBeVisible()
  expect(query(page).get('systems')).toBe('1')

  // A server that cannot scan, such as a replay, has no list to show unless the URL asks.
  await page.goto(SMALL)
  await cardOrBoxDrawn(page)
  await expect(page.getByTestId('systems')).toHaveCount(0)
})
