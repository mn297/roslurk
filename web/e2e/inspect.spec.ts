import { expect, test, type Page } from '@playwright/test'
import { card, cardDrawn, hook, row, shot } from './helpers'
import { INSPECT, SERVICES } from './servers'

// A click on the title lands on the card itself, not on one of its rows.
const clickCard = (page: Page, id: string) => card(page, id).locator('.roslurk-card-title').click()
const background = (page: Page) => page.locator('.react-flow__pane').click({ position: { x: 8, y: 8 } })

test('B301 a click on a card opens its node panel; close and the background shut it; the panel ticks hide it and its parts', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const layouts = (await hook(page))!.layouts
  await clickCard(page, 'node:/demo/talker')
  await expect(card(page, 'node:/demo/talker')).toHaveClass(/\broslurk-selected\b/)
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'node')
  await expect(panel).toContainText('/demo/talker')
  await expect(panel).toContainText('pid 1002')
  const entry = panel.locator('[data-select="link:topic:/chatter"]')
  await expect(entry).toContainText('reliable')
  await expect(entry).toContainText('volatile')
  expect((await hook(page))!.layouts).toBe(layouts)

  await entry.click()
  await expect(panel).toHaveAttribute('data-panel', 'topic')
  await expect(panel).toContainText('/chatter')
  await expect(panel).toContainText('demo/listener')
  await page.getByTestId('close-inspect').click()
  await expect(page.getByTestId('inspect')).toHaveCount(0)

  await clickCard(page, 'node:/demo/talker')
  await expect(panel).toBeVisible()
  await background(page)
  await expect(page.getByTestId('inspect')).toHaveCount(0)
  await expect(card(page, 'node:/demo/talker')).not.toHaveClass(/\broslurk-selected\b/)

  await page.goto(INSPECT + '?panel=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/demo/talker')
  await expect(card(page, 'node:/demo/talker')).toHaveClass(/\broslurk-selected\b/)
  await expect(page.getByTestId('inspect')).toHaveCount(0)

  await page.goto(INSPECT + '?panelProcess=false&panelQos=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/demo/talker')
  await expect(panel).toContainText('/demo/talker')
  await expect(panel.locator('[data-select="link:topic:/chatter"]')).toBeVisible()
  await expect(panel).not.toContainText('pid')
  await expect(panel).not.toContainText('reliable')
})

test('B932 a node whose program the scenario keeps shows its executable, and its command when that differs', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const panel = page.getByTestId('inspect')
  await clickCard(page, 'node:/demo/talker')
  await expect(panel.getByTestId('exe')).toHaveText('executable /opt/ros/jazzy/lib/demo_nodes_cpp/talker')
  await expect(panel.getByTestId('command')).toHaveCount(0)
  await clickCard(page, 'node:/demo/listener')
  await expect(panel.getByTestId('exe')).toHaveText('executable /usr/bin/python3.12')
  await expect(panel.getByTestId('command')).toHaveText('command /usr/bin/python3 /opt/ros/jazzy/lib/demo_nodes_py/listener')
  await expect(panel).not.toContainText('--ros-args')
  await clickCard(page, 'node:/robot/viz')
  await expect(panel).toContainText('/robot/viz')
  await expect(panel.getByTestId('exe')).toHaveCount(0)
  await expect(panel.getByTestId('command')).toHaveCount(0)
})

test('B308 the panel and the canvas light each other, and an entry selects its topic or its card', async ({ page }) => {
  const panel = page.getByTestId('inspect')
  const entry = (id: string) => panel.locator(`[data-select="${id}"]`)
  const row = (cardId: string, topic: string) => card(page, cardId).locator(`[data-row="${topic}"]`)
  const lit = /\broslurk-lit\b/
  await page.goto(INSPECT)
  await cardDrawn(page)
  await clickCard(page, 'node:/robot/viz')
  await entry('link:topic:/joint_states').hover()
  await expect(row('node:/robot/viz', '/joint_states')).toHaveClass(lit)
  await expect(row('node:/robot/viz', '/goal_pose')).not.toHaveClass(lit)
  await row('node:/robot/planner', '/goal_pose').hover()
  await expect(entry('link:topic:/goal_pose')).toHaveClass(lit)
  await expect(entry('link:topic:/joint_states')).not.toHaveClass(lit)
  await entry('link:topic:/joint_states').click()
  await expect(panel).toHaveAttribute('data-panel', 'topic')
  await entry('node:/robot/state_publisher').click()
  await expect(panel).toHaveAttribute('data-panel', 'node')
  await expect(panel).toContainText('/robot/state_publisher')
  await expect(card(page, 'node:/robot/state_publisher')).toHaveClass(/\broslurk-selected\b/)

  await page.goto(INSPECT + '?panelLit=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/robot/viz')
  await row('node:/robot/planner', '/goal_pose').hover()
  await expect(row('node:/robot/planner', '/goal_pose')).toHaveClass(lit)
  await expect(panel.locator('.roslurk-lit')).toHaveCount(0)

  await page.goto(INSPECT + '?hover=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/robot/viz')
  await entry('link:topic:/joint_states').hover()
  await expect(entry('link:topic:/joint_states')).toBeVisible()
  await expect(row('node:/robot/viz', '/joint_states')).not.toHaveClass(lit)
})

test('B302 a selected topic shows its live message, hash-checked, and pause holds it while the count goes on', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  await row(page, 'node:/demo/talker', '/chatter').click()
  const block = page.getByTestId('message')
  await expect(block).toContainText('Hello World: ', { timeout: 5000 })
  await expect(block).toContainText('RIHS01 checked')
  const received = async () => Number((await block.locator('.roslurk-message-head span').first().textContent())!.split(' ')[1])
  await page.getByTestId('pause').click()
  await expect(page.getByTestId('pause')).toHaveText('resume')
  const text = await block.locator('pre').textContent()
  const before = await received()
  await page.waitForTimeout(1000)
  expect(await block.locator('pre').textContent()).toBe(text)
  expect(await received()).toBeGreaterThan(before)
  await page.getByTestId('pause').click()
  await expect(page.getByTestId('pause')).toHaveText('pause')
  expect((await hook(page))!.samples ?? 0).toBeGreaterThanOrEqual(1)
})

test('B1240 the message sits in a grey box; wrap, on at the start, breaks its lines; copy copies it; the handle on its border sets its height', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.goto(INSPECT + '?msgView=json')
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  const block = page.getByTestId('message')
  await expect(block).toContainText('"position"', { timeout: 5000 })
  const box = block.locator('.roslurk-message-box')
  const height = async () => Math.round((await box.boundingBox())!.height)
  const whiteSpace = () => block.locator('pre').evaluate((pre) => getComputedStyle(pre).whiteSpace)
  const wrap = page.getByTestId('wrap')
  const reset = page.getByTestId('reset-size')
  const handle = page.getByTestId('resize-message')
  await expect(wrap).toHaveAttribute('aria-pressed', 'true')
  expect(await whiteSpace()).toBe('pre-wrap')
  await wrap.click()
  await expect(wrap).toHaveAttribute('aria-pressed', 'false')
  expect(await whiteSpace()).toBe('pre')
  expect(await box.evaluate((el) => getComputedStyle(el).backgroundColor)).not.toBe('rgba(0, 0, 0, 0)')

  // The handle's middle lies on the box's bottom border, within 2 px.
  const edge = (await box.boundingBox())!
  const bar = (await handle.boundingBox())!
  expect(Math.abs(bar.y + bar.height / 2 - (edge.y + edge.height))).toBeLessThanOrEqual(2)

  await expect(reset).toBeDisabled()
  const drag = async (dy: number) => {
    const at = (await handle.boundingBox())!
    await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2)
    await page.mouse.down()
    await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2 + dy, { steps: 5 })
    await page.mouse.up()
  }
  await drag(-1000)
  await expect.poll(height).toBe(60)
  await handle.focus()
  await page.keyboard.press('ArrowDown')
  await expect.poll(height).toBe(76)
  await reset.click()
  await expect(reset).toBeDisabled()
  expect(await height()).toBeLessThanOrEqual(420)

  // A box shorter than its cap follows the pointer from the first pixel.
  await row(page, 'node:/demo/talker', '/chatter').click()
  await expect(block).toContainText('Hello World: ', { timeout: 5000 })
  await expect(wrap).toHaveAttribute('aria-pressed', 'true') // another topic starts wrapped
  await page.getByTestId('pause').click()
  await page.getByTestId('copy').click()
  await expect(page.getByTestId('copy')).toHaveText('copied')
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(await box.textContent())
  await expect(page.getByTestId('copy')).toHaveText('copy')
  const short = await height()
  expect(short).toBeLessThan(100)
  await drag(100)
  await expect.poll(height).toBe(short + 100)
})

test('C304 the time from a click on a row to its first decoded message', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const clicked = await page.evaluate(() => performance.now())
  await row(page, 'node:/demo/talker', '/chatter').click()
  await page.waitForFunction((t) => (window.__roslurk?.decodedAt ?? 0) > t, clicked)
  const ms = (await hook(page))!.decodedAt! - clicked
  console.log(`C304: first decoded /chatter message ${Math.round(ms)} ms after the click (fake source at 10 Hz, no threshold)`)
})

test('B303 a JointState shows its names and positions as fields, and as JSON with msgView=json', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  const block = page.getByTestId('message')
  for (const word of ['hip', 'knee', 'ankle', 'position']) await expect(block).toContainText(word, { timeout: 5000 })
  await expect(block).toContainText('RIHS01 checked')

  await page.goto(INSPECT + '?msgView=json')
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  await expect(block).toContainText('"hip"', { timeout: 5000 })
  await expect(block).toContainText('"position"')
})

test('B306 a type with no definition shows its bytes; a large type and an unmatched writer show their rate words', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const block = page.getByTestId('message')
  const rate = page.getByTestId('rate-line')
  await row(page, 'node:/robot/sim', '/lowstate').click()
  await expect(block).toContainText('no definition for unitree_go/msg/LowState', { timeout: 5000 })
  await expect(block).toContainText('1000 bytes')
  await expect(block.locator('pre')).toContainText('00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00')
  await expect(rate).toContainText('500 Hz', { timeout: 5000 })

  await row(page, 'node:/camera/driver', '/camera/image_raw').click()
  await expect(rate).toContainText('30 Hz', { timeout: 5000 })

  await row(page, 'node:/robot/typed_writer', '/typed').click()
  await expect(rate).toContainText('no match', { timeout: 10000 })
  await expect(rate).toHaveAttribute('data-rate', 'unmatched')
})

const slot = (page: Page, cardId: string, topic: string) => row(page, cardId, topic).locator('.roslurk-row-rate')

test('B304 each row in the window shows its rate inside the budget, the status bar says what roslurk subscribes to, and no layout runs', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const layouts = (await hook(page))!.layouts
  const reads = [
    ['node:/demo/talker', '/chatter', '10 Hz'],
    ['node:/demo/listener', '/chatter', '10 Hz'],
    ['node:/robot/state_publisher', '/joint_states', '50 Hz'],
    ['node:/robot/planner', '/goal_pose', '10 Hz'],
    ['node:/robot/sim', '/lowstate', 'budget'],
    ['node:/camera/driver', '/camera/image_raw', 'large'],
    ['node:/robot/typed_writer', '/typed', 'no match'],
  ] as const
  for (const [cardId, topic, text] of reads) await expect(slot(page, cardId, topic)).toHaveText(text, { timeout: 10000 })
  await expect(slot(page, 'node:/robot/sim', '/lowstate')).toHaveAttribute('data-rate', 'over_budget')
  await expect(slot(page, 'node:/demo/talker', '/chatter')).toHaveAttribute('title', /best effort, so it may read low/)
  await expect(page.getByTestId('subscribed')).toHaveText('subscribed to 4 topics')
  await expect(page.getByTestId('subscribed')).toHaveAttribute('title', /holds 4 best-effort readers.*of 100 msg\/s/)
  expect((await hook(page))!.subscribed).toBe(4)
  await page.waitForTimeout(3000)
  await expect(slot(page, 'node:/demo/talker', '/chatter')).toHaveText('10 Hz')
  expect((await hook(page))!.layouts).toBe(layouts)
  await expect(page.getByTestId('legend').locator('[data-mark="Hz"]')).toHaveCount(1)
})

test('B305 the table has a rate column while tableRate is on', async ({ page }) => {
  await page.goto(INSPECT + '?table=true')
  await cardDrawn(page)
  const table = page.getByTestId('topic-table')
  const cell = table.locator('[role="row"][data-link="link:topic:/chatter"] [data-column="rate"]')
  await expect(cell).toHaveText('10 Hz', { timeout: 10000 })
  await expect(table.getByRole('columnheader', { name: 'rate' })).toHaveCount(1)
  await page.goto(INSPECT + '?table=true&tableRate=false')
  await cardDrawn(page)
  await expect(page.locator('[data-testid="topic-table"] [data-column="rate"]')).toHaveCount(0)
})

test('B307 four screenshots of the panels and the rates, in light and dark', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto(INSPECT)
  await cardDrawn(page)
  await clickCard(page, 'node:/demo/talker')
  await expect(slot(page, 'node:/demo/talker', '/chatter')).toHaveText('10 Hz', { timeout: 10000 })
  await page.screenshot({ path: shot('inspect', 'node-panel-light') })
  await background(page)
  await expect(slot(page, 'node:/robot/sim', '/lowstate')).toHaveText('budget', { timeout: 10000 })
  await expect(slot(page, 'node:/robot/typed_writer', '/typed')).toHaveText('no match', { timeout: 10000 })
  await expect(page.getByTestId('subscribed')).toHaveText('subscribed to 4 topics')
  await page.screenshot({ path: shot('inspect', 'rates-light') })

  await page.emulateMedia({ colorScheme: 'dark' })
  await page.goto(INSPECT)
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  await expect(page.getByTestId('message')).toContainText('knee', { timeout: 5000 })
  await expect(page.getByTestId('rate-line')).toContainText('50 Hz', { timeout: 5000 })
  await expect(slot(page, 'node:/demo/talker', '/chatter')).toHaveText('10 Hz', { timeout: 10000 })
  await page.screenshot({ path: shot('inspect', 'topic-panel-dark') })
  await row(page, 'node:/robot/sim', '/lowstate').click()
  await expect(page.getByTestId('message')).toContainText('1000 bytes', { timeout: 5000 })
  await expect(page.getByTestId('rate-line')).toContainText('500 Hz', { timeout: 5000 })
  await page.screenshot({ path: shot('inspect', 'no-definition-dark') })
})

/** Read a card's outline colour and box shadow, and the colours its own `--tint` and the page's `--accent` resolve to. */
const outlineOf = (page: Page, id: string) =>
  card(page, id).evaluate((el) => {
    const resolve = (value: string) => {
      const probe = document.createElement('span')
      probe.style.color = value
      el.appendChild(probe)
      const colour = getComputedStyle(probe).color
      probe.remove()
      return colour
    }
    const style = getComputedStyle(el)
    return { outline: style.outlineColor, shadow: style.boxShadow, tint: resolve('var(--tint)'), accent: resolve('var(--accent)') }
  })

test('B309 the selected card draws its outline and a halo in its own colour; a lit neighbour keeps the accent', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  const layouts = (await hook(page))!.layouts
  await clickCard(page, 'node:/demo/talker')
  await expect(card(page, 'node:/demo/talker')).toHaveClass(/\broslurk-selected\b/)
  const talker = await outlineOf(page, 'node:/demo/talker')
  expect(talker.tint).not.toBe(talker.accent)
  expect(talker.outline).toBe(talker.tint)
  expect(talker.shadow).toMatch(/0px 0px 0px 3px/) // the halo around the outline
  await expect(card(page, 'node:/demo/listener')).toHaveClass(/\broslurk-lit\b/)
  const listener = await outlineOf(page, 'node:/demo/listener')
  expect(listener.outline).toBe(listener.accent)

  await page.getByTestId('open-settings').click()
  await page.getByTestId('settings').locator('[data-setting="selectColour"]').uncheck()
  await expect(page).toHaveURL(/[?&]selectColour=false(&|$)/)
  const plain = await outlineOf(page, 'node:/demo/talker')
  expect(plain.outline).toBe(plain.accent)
  expect((await hook(page))!.layouts).toBe(layouts)

  await page.goto(INSPECT + '?selectColour=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/demo/talker')
  const off = await outlineOf(page, 'node:/demo/talker')
  expect(off.outline).toBe(off.accent)
})

test('B310 a topic panel ends with its type as a tree of folds down to the primitives; panelType=false hides it', async ({ page }) => {
  await page.goto(INSPECT)
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  const tree = page.getByTestId('type-tree')
  await expect(tree).toContainText('sensor_msgs/msg/JointState')
  await expect(tree).toContainText('RIHS01 checked', { timeout: 5000 })
  const line = (path: string) => tree.locator(`[data-field="${path}"]`)
  await expect(line('header.stamp.sec')).toContainText('int32')
  await expect(line('name')).toContainText('string[]')
  await expect(line('position')).toContainText('float64[]')
  await line('header').locator('summary').first().click()
  await expect(line('header.stamp')).toBeHidden()

  await page.goto(INSPECT + '?panelType=false')
  await cardDrawn(page)
  await row(page, 'node:/robot/state_publisher', '/joint_states').click()
  await expect(page.getByTestId('message')).toContainText('position', { timeout: 5000 })
  await expect(page.getByTestId('type-tree')).toHaveCount(0)
})

test('B1040 an action shows its goal, result and feedback, a service its request and response once its fold opens', async ({ page }) => {
  await page.goto(SERVICES)
  await cardDrawn(page)
  await row(page, 'node:/arm/move_group', '/move_action').click()
  const panel = page.getByTestId('inspect')
  const trees = panel.getByTestId('type-tree')
  await expect(panel).toHaveAttribute('data-panel', 'action')
  await expect(trees).toHaveCount(3)
  // A part names its source in the tooltip of its type line, not on a line of its own.
  await expect(trees.nth(0).locator('[title]')).toHaveAttribute('title', /^from roslurk's built-in set \(Humble\)/)
  await expect(trees.nth(0)).not.toContainText('built-in set')
  await expect(trees.nth(0).locator('[data-field="request"]')).toContainText('moveit_msgs/msg/MotionPlanRequest')
  await expect(trees.nth(0).locator('[data-field="request.group_name"]')).toBeHidden()
  await expect(trees.nth(2)).toBeInViewport()
  await expect(trees.nth(1).locator('[data-field="error_code"]')).toContainText('moveit_msgs/msg/MoveItErrorCodes')
  await expect(trees.nth(2).locator('[data-field="state"]')).toContainText('string')
  await page.screenshot({ path: shot('inspect', 'action-parts-light') })

  await clickCard(page, 'node:/arm/move_group')
  await expect(panel).toHaveAttribute('data-panel', 'node')
  await expect(trees).toHaveCount(0)
  // One services block lists what the node serves under a label with the count; a node that calls none has no calls label.
  await expect(panel.locator('[data-services]')).toHaveText(['serves 2'])
  // The services block is as wide as the panel before a service opens, so opening one does not change its shape (R1091).
  const serves = panel.locator('.roslurk-fact', { has: page.locator('details[data-service="/get_ik"]') }) // not its call block
  await expect(serves.locator('> .roslurk-fact-key')).toHaveText('services')
  const shape = async () => ({ display: await serves.evaluate((el) => getComputedStyle(el).display), box: await panel.locator('[data-service="/get_ik"] > summary').boundingBox() })
  const closed = await shape()
  expect(closed.display).toBe('block')
  await panel.locator('[data-service="/get_ik"] > summary').click()
  await expect(trees).toHaveCount(2)
  expect(await shape()).toEqual(closed)
  // An open service has a rule down its left side, and the name of a part stands beside its tree.
  const fold = panel.locator('details[data-service="/get_ik"]') // not its call block
  expect(await fold.evaluate((el) => getComputedStyle(el).borderLeftWidth)).toBe('2px')
  const part = fold.locator('> .roslurk-fact').first()
  expect((await part.locator('> .roslurk-fact-key').boundingBox())!.y).toBe((await part.locator('> .roslurk-fact-value').boundingBox())!.y)
  await expect(trees.nth(0).locator('[data-field="ik_request"]')).toContainText('moveit_msgs/msg/PositionIKRequest')
  await expect(trees.nth(1).locator('[data-field="solution"]')).toContainText('moveit_msgs/msg/RobotState')
  await page.screenshot({ path: shot('inspect', 'service-parts-light') })
  await panel.locator('[data-service="/stop"] > summary').click()
  await expect(trees.nth(2)).toContainText('no field')
  await panel.locator('[data-service="/get_ik"] > summary').click()
  await expect(trees).toHaveCount(2)

  await page.goto(SERVICES + '?panelType=false')
  await cardDrawn(page)
  await row(page, 'node:/arm/move_group', '/move_action').click()
  await expect(panel).toContainText('moveit_msgs/action/MoveGroup')
  await expect(trees).toHaveCount(0)
  await clickCard(page, 'node:/arm/move_group')
  await expect(panel).toContainText('/get_ik')
  await expect(panel.locator('[data-service]')).toHaveCount(0)
})

test('B1148 a served service holds a call block: one press sends one call and shows the decoded reply; panelCall=false hides it', async ({ page }) => {
  const sent: string[] = []
  page.on('websocket', (ws) => ws.on('framesent', (frame) => {
    if (typeof frame.payload === 'string') sent.push(frame.payload)
  }))
  const calls = () => sent.filter((text) => JSON.parse(text).type === 'call')
  await page.goto(SERVICES)
  await cardDrawn(page)
  await clickCard(page, 'node:/arm/move_group')
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'node')
  await panel.locator('[data-service="/stop"] > summary').click()
  const block = panel.locator('[data-testid="call"][data-service="/stop"]')
  const request = block.getByTestId('call-request')
  const send = block.getByTestId('call-send')
  const result = block.getByTestId('call-result')
  await expect(request).toHaveValue('{}') // std_srvs/srv/Trigger_Request has no field
  await expect(send).toHaveText('Call')
  await expect(send).toBeEnabled()
  expect(calls()).toEqual([]) // nothing calls before a press

  await send.click()
  await expect(result).toContainText('reply in')
  await expect(result).toContainText('success: false') // the fake server answers with zero bytes
  await page.screenshot({ path: shot('inspect', 'service-call-light') })
  await expect(send).toBeEnabled()
  const [call] = calls()
  expect(JSON.parse(call)).toEqual({ type: 'call', schema: 1, id: 1, service: '/stop', ros_type: 'std_srvs/srv/Trigger', request: 'AAEAAAA=' })

  await request.fill('{')
  await expect(send).toBeDisabled()
  await expect(block.getByTestId('call-off')).toContainText('not JSON')
  await request.fill('{"stop": true}')
  await send.click()
  await expect(result).toContainText('stop: no such field')
  expect(calls()).toHaveLength(1) // a request that does not encode sends nothing

  const reset = block.getByTestId('call-reset')
  await reset.click()
  await expect(request).toHaveValue('{}')
  await expect(reset).toBeDisabled() // nothing to put back
  expect(calls()).toHaveLength(1) // a reset sends nothing

  await page.goto(SERVICES + '?panelCall=false')
  await cardDrawn(page)
  await clickCard(page, 'node:/arm/move_group')
  await panel.locator('[data-service="/stop"] > summary').click()
  await expect(panel.getByTestId('type-tree')).toHaveCount(2)
  await expect(panel.getByTestId('call')).toHaveCount(0)
})

test('B991 the status bar stays one line in a narrow window, with a topic selected and without', async ({ page }) => {
  const bar = page.getByTestId('status-bar')
  const counts = bar.locator('.roslurk-counts')
  /** Check that no part of the bar is taller than one line of its text and that `fit` ends inside the window. */
  const oneLine = async (width: number) => {
    for (const part of await bar.locator('> *').all()) {
      const box = await part.boundingBox()
      if (box !== null) expect(box.height, (await part.textContent()) ?? '').toBeLessThanOrEqual(24)
    }
    const fit = (await page.getByTestId('fit').boundingBox())!
    expect(fit.x + fit.width).toBeLessThanOrEqual(width)
  }

  await page.setViewportSize({ width: 1100, height: 700 })
  await page.goto(INSPECT)
  await cardDrawn(page)
  await expect(page.getByTestId('subscribed')).toBeVisible({ timeout: 10_000 })
  await oneLine(1100)
  const before = (await counts.boundingBox())!.width
  await row(page, 'node:/demo/talker', '/chatter').click()
  await expect(bar.getByTestId('selection')).toContainText('/chatter')
  await oneLine(1100)
  expect((await counts.boundingBox())!.width).toBe(before) // the selection took the room that was left, and no more

  await page.setViewportSize({ width: 960, height: 700 })
  await oneLine(960)
  expect(await counts.evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true) // too narrow: the counts are cut short
})

test('B1241 the table lists services and actions the canvas hides, and a click on a service row opens its call block', async ({ page }) => {
  await page.goto(SERVICES + '?services=false&actions=false')
  await cardDrawn(page)
  await expect(row(page, 'node:/arm/move_group', '/stop')).toHaveCount(0) // the canvas hides the service
  const tableRow = (id: string) => page.locator(`[data-testid="topic-table"] [data-link="${id}"]`)
  await expect(tableRow('link:action:/move_action')).toHaveCount(1)
  await tableRow('link:service:/stop').click()
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'service')
  await expect(panel.locator('[data-testid="call"][data-service="/stop"]').getByTestId('call-send')).toBeEnabled()
})

test('B1152 with services on, the default, a served service is a row with the tag SRV, and a click on it opens the service with its call block', async ({ page }) => {
  await page.goto(SERVICES + '?services=false')
  await cardDrawn(page)
  await expect(row(page, 'node:/arm/move_group', '/stop')).toHaveCount(0)

  await page.goto(SERVICES)
  await cardDrawn(page)
  const stop = row(page, 'node:/arm/move_group', '/stop')
  await expect(stop.locator('.roslurk-tag')).toHaveText('SRV')
  await stop.click()
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'service')
  await expect(panel.locator('[data-testid="call"][data-service="/stop"]').getByTestId('call-send')).toBeEnabled()
  await expect(page.getByTestId('legend')).toContainText('a service')
})
