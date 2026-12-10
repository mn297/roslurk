/**
 * Check the drawer's TF tab on `scenario_tf.json`: the tab shows both trees with their writers and faults, the Frame
 * column and the header stay put while the table scrolls both ways, and the switch groups the transforms by writer.
 * Then who is responsible: a transform's detail, the doctor's TF findings, the node panel's transforms, `Who writes
 * what`, the lights between rows and cards, and the writers' card rows and pills.
 */
import { expect, test, type Page } from '@playwright/test'
import { card, cardOrBoxDrawn, row as cardRow } from './helpers'
import { TF } from './servers'

const table = (page: Page) => page.getByTestId('tf')
const rows = (page: Page) => page.getByTestId('tf-rows')
const tfRow = (page: Page, id: string) => table(page).locator(`[data-tf-row="${id}"]`)

/** Give each row of the TF table as its guide and frame, or a heading's text in brackets. */
const listed = (page: Page) =>
  table(page).locator('.roslurk-tbody > [role="row"]').evaluateAll((all) => all.map((row) => {
    const name = row.querySelector('.roslurk-tf-name')
    if (name === null) return `[${row.textContent}]`
    return `${row.querySelector('.roslurk-tf-guide')?.textContent ?? ''}${name.textContent}`
  }))

const AMR = [
  'map', '└─odom', '  └─base_footprint', '    └─base_link',
  '      ├─battery_link', '      ├─caster_link', '      ├─front_bumper_link', '      ├─imu_link', '      ├─laser_frame',
  '      ├─left_wheel_link', '      ├─rear_bumper_link', '      └─right_wheel_link',
]

test('B1242 the TF tab shows both trees, each transform with its writers, and its faults as pills', async ({ page }) => {
  await page.goto(TF)
  await cardOrBoxDrawn(page)
  const tabs = page.getByRole('tablist', { name: 'Drawer' })
  await expect(tabs.getByRole('tab')).toHaveText(['Topics', 'TF'])
  await expect(tabs.getByRole('tab', { name: 'Topics' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByTestId('topic-table')).toBeVisible()
  await expect(page.getByTestId('tf-counts')).toHaveCount(0)

  await tabs.getByRole('tab', { name: 'TF' }).click()
  await expect(page).toHaveURL(/[?&]bottomTab=tf(&|$)/)
  await expect(page.getByTestId('topic-table')).toHaveCount(0)
  await expect(page.getByTestId('tf-counts')).toHaveText('31 frames · 29 transforms · 7 writers')
  await expect.poll(() => listed(page)).toEqual(expect.arrayContaining(AMR))
  const all = await listed(page)
  expect(all.slice(0, 13)).toEqual([...AMR, '[tree /cell · 19 frames]'])
  expect(all.slice(13, 15)).toEqual(['world', '└─base_link'])

  const odom = tfRow(page, 'tf:/:odom>base_footprint')
  await expect(odom.locator('[data-column="writer"]')).toHaveText('/diff_drive_controller, /ekf_filter_node')
  await expect(odom.locator('[data-column="fedBy"]')).toHaveText('/cmd_vel, /imu/data, /odom')
  await expect(odom.locator('[data-column="findings"]')).toHaveText('2 writers')
  await expect(odom).toHaveAttribute('data-severity', 'error')
  await expect(tfRow(page, 'tf:/:base_footprint>base_link').locator('[data-column="age"]')).toHaveText('latched')
  await expect(tfRow(page, 'tf:/cell:camera_link').locator('[data-column="kind"]')).toHaveText('root')
  await expect(tfRow(page, 'tf:/cell:camera_link').locator('[data-column="findings"]')).toHaveText('second root')
  await expect(tfRow(page, 'tf:/cell:flange>gripper_base').locator('[data-column="findings"]')).toHaveText('2 parents')
  // /amcl stops 1 s after the taps open, so map → odom turns stale.
  await expect(tfRow(page, 'tf:/:map>odom').locator('[data-column="findings"]')).toHaveText(/^stale \d+\.\d s$/, { timeout: 10_000 })

  // A fold toggle hides the frame's subtree and keeps its row; the tab and the fold outlast nothing but the page.
  await tfRow(page, 'tf:/:base_footprint>base_link').getByTestId('tf-fold').click()
  await expect.poll(async () => (await listed(page)).slice(0, 5)).toEqual([...AMR.slice(0, 4), '[tree /cell · 19 frames]'])
  await tfRow(page, 'tf:/:base_footprint>base_link').getByTestId('tf-fold').click()
  await expect.poll(async () => (await listed(page)).slice(0, 12)).toEqual(AMR)

  await page.reload()
  await expect(page.getByTestId('tf-counts')).toHaveText('31 frames · 29 transforms · 7 writers')
})

test('B1243 the Frame column and the header stay put while the TF table scrolls both ways', async ({ page }) => {
  await page.goto(`${TF}?bottomTab=tf`)
  await cardOrBoxDrawn(page)
  await expect.poll(() => listed(page)).toEqual(expect.arrayContaining(AMR))
  const band = table(page).locator('.roslurk-tf-band > *')
  await expect(band).toHaveText(['', 'Transform', 'Timing', 'Who', 'Value'])
  await expect(table(page).getByRole('columnheader')).toHaveText([
    'Frame', 'Kind', 'Topic', 'Rate Hz', 'Age ms', 'Delay ms', 'Writer', 'Fed by', 'x m', 'y m', 'z m', 'roll deg', 'pitch deg', 'yaw deg', 'Findings',
  ])
  const box = async () => {
    const [port, head, kindHead, frame, kind] = await Promise.all([
      rows(page).boundingBox(), table(page).locator('.roslurk-thead [data-column="frame"]').boundingBox(),
      table(page).locator('.roslurk-thead [data-column="kind"]').boundingBox(),
      tfRow(page, 'tf:/cell:world>base_link').locator('[data-column="frame"]').boundingBox(),
      tfRow(page, 'tf:/cell:world>base_link').locator('[data-column="kind"]').boundingBox(),
    ])
    return { port: port!, head: head!, kindHead: kindHead!, frame: frame!, kind: kind! }
  }
  const before = await box()
  const scrolled = await rows(page).evaluate((el) => {
    el.scrollTop = 200
    el.scrollLeft = 300
    return [el.scrollTop, el.scrollLeft]
  })
  expect(scrolled).toEqual([200, 300])
  const after = await box()
  // The header and the band stay at the top: the header row's top is the band's 18 px under the port's top.
  expect(after.head.y).toBeCloseTo(before.head.y, 0)
  expect(after.head.y - after.port.y).toBeCloseTo(18, 0)
  // The Frame column stays at the left; the Kind column moved 300 px under it.
  expect(after.head.x).toBeCloseTo(after.port.x, 0)
  expect(after.frame.x).toBeCloseTo(after.port.x, 0)
  expect(after.kindHead.x).toBeCloseTo(before.kindHead.x - 300, 0)
  expect(after.kind.y).toBeCloseTo(before.kind.y - 200, 0)
  // The Frame cell covers what passes under it: its ground is opaque.
  const ground = await tfRow(page, 'tf:/cell:world>base_link').locator('[data-column="frame"]')
    .evaluate((el) => getComputedStyle(el).backgroundImage)
  expect(ground).toContain('linear-gradient')
  // Each row is 26 px; every second row takes the zebra's ground.
  const heights = await table(page).locator('.roslurk-tbody .roslurk-trow').evaluateAll((all) => [...new Set(all.map((r) => r.getBoundingClientRect().height))])
  expect(heights).toEqual([26])
})

test('B1244 the switch lists the transforms under each writer node, and back', async ({ page }) => {
  await page.goto(`${TF}?bottomTab=tf`)
  await cardOrBoxDrawn(page)
  await expect.poll(() => listed(page)).toEqual(expect.arrayContaining(AMR))
  const mode = page.getByTestId('tf-mode')
  await expect(mode.getByRole('button', { name: 'Tree' })).toHaveAttribute('aria-pressed', 'true')
  await mode.getByRole('button', { name: 'By writer' }).click()
  await expect(page).toHaveURL(/[?&]tfMode=writer(&|$)/)
  await expect.poll(async () => (await listed(page)).filter((text) => text.startsWith('['))).toEqual([
    '[/amcl process component_container_isolated · writes 1]',
    '[/cell/camera/camera process realsense2_camera_node · writes 4]',
    '[/cell/robot_state_publisher process robot_state_publisher · writes 13]',
    '[/cell/static_transform_publisher_7c1e process static_transform_publisher · writes 1]',
    '[/diff_drive_controller process ros2_control_node · writes 1]',
    '[/ekf_filter_node process ekf_node · writes 1]',
    '[/robot_state_publisher process robot_state_publisher · writes 9]',
  ])
  const all = await listed(page)
  expect(all.filter((text) => text === 'odom → base_footprint')).toHaveLength(2)
  expect(all.slice(0, 2)).toEqual(['[/amcl process component_container_isolated · writes 1]', 'map → odom'])
  await mode.getByRole('button', { name: 'Tree' }).click()
  await expect(page).not.toHaveURL(/tfMode=/)
  await expect.poll(async () => (await listed(page)).slice(0, 12)).toEqual(AMR)
})

/** Open the TF tab and wait for the first rows of its table. */
async function openTf(page: Page, query = '') {
  await page.goto(`${TF}?bottomTab=tf${query}`)
  await cardOrBoxDrawn(page)
  await expect.poll(() => listed(page)).toEqual(expect.arrayContaining(AMR))
}

const litCards = (page: Page) =>
  page.locator('[data-kind="card"].roslurk-lit').evaluateAll((all) => all.map((c) => (c as HTMLElement).dataset.viewId).sort())
const litRows = (page: Page) =>
  table(page).locator('.roslurk-tbody .roslurk-trow.roslurk-lit').evaluateAll((all) => all.map((r) => (r as HTMLElement).dataset.tfRow).sort())

test('B1245 a click on a transform shows its detail, who is responsible and its note, and lights its two writers', async ({ page }) => {
  await openTf(page)
  await tfRow(page, 'tf:/:odom>base_footprint').click()
  const detail = page.getByTestId('tf-detail')
  await expect(page.getByTestId('tf-title')).toHaveText('odom → base_footprint')
  await expect(detail.locator('[data-line="Topic"] dd')).toHaveText('/tf')
  await expect(detail.locator('[data-line="Writer"] dd')).toHaveText(/^\/diff_drive_controller at \d+ Hz, \/ekf_filter_node at \d+ Hz$/)
  await expect(detail.locator('[data-line="rpy"] dd')).toHaveText(/^0\.0 0\.0 \d+\.\d deg$/)
  const ekf = detail.locator('[data-writer="/ekf_filter_node"]')
  await expect(ekf.locator('.roslurk-tf-input')).toHaveText(['/imu/data  from /imu_driver', '/odom  from /diff_drive_controller'])
  await expect(ekf.locator('.roslurk-tf-writer')).toHaveText('↓ /ekf_filter_node  (process ekf_node)')
  await expect(ekf.locator('.roslurk-tf-writes')).toHaveText('↓ odom → base_footprint on /tf')
  await expect(page.getByTestId('tf-note')).toHaveText([
    '/diff_drive_controller and /ekf_filter_node both write this transform, so tf2 keeps whichever sample came last and the pose jumps between the two.',
  ])
  await expect(page.getByTestId('tf-readers')).toHaveText(/^\/tf and \/tf_static are read by 8 nodes here\. Every tf2 listener/)
  await expect(tfRow(page, 'tf:/:odom>base_footprint')).toHaveAttribute('aria-selected', 'true')
  await expect.poll(() => litCards(page)).toEqual(['node:/diff_drive_controller', 'node:/ekf_filter_node'])
  // A name in the chain selects its card.
  await ekf.locator('.roslurk-tf-writer').getByRole('button', { name: '/ekf_filter_node' }).click()
  await expect(page.getByTestId('inspect')).toHaveAttribute('data-panel', 'node')
  await expect(card(page, 'node:/ekf_filter_node')).toHaveClass(/\broslurk-selected\b/)
})

test('B1246 the doctor list holds the four TF findings while the TF tab shows, and a click selects their row', async ({ page }) => {
  await openTf(page)
  const tfEntries = () => page.getByTestId('doctor-entry').evaluateAll((all) => all
    .map((e) => `${(e as HTMLElement).dataset.check} ${(e as HTMLElement).dataset.subject}`).filter((text) => text.startsWith('tf-')))
  await expect.poll(tfEntries, { timeout: 10_000 }).toEqual([
    'tf-two-writers odom → base_footprint', 'tf-two-parents /cell: gripper_base', 'tf-roots /cell: camera_link', 'tf-stale map → odom',
  ])
  await page.locator('[data-testid="doctor-entry"][data-check="tf-two-parents"] .roslurk-entry').click()
  await expect(tfRow(page, 'tf:/cell:flange>gripper_base')).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByTestId('tf-title')).toHaveText('flange → gripper_base')
  await page.locator('[data-testid="doctor-entry"][data-check="tf-roots"] .roslurk-entry').click()
  await expect(tfRow(page, 'tf:/cell:camera_link')).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByTestId('tf-note')).toHaveText(['camera_link has no parent, so no lookup joins its 5 frames to world.'])
  // A hidden TF tab hands the doctor no TF finding.
  await page.getByTestId('tab-topics').click()
  await expect.poll(tfEntries).toEqual([])
})

test('B1247 the node panel lists the transforms its node writes, or opens the TF tab; Who writes what lists the writers', async ({ page }) => {
  await page.goto(TF)
  await cardOrBoxDrawn(page)
  await card(page, 'node:/ekf_filter_node').locator('.roslurk-card-title').click()
  const block = page.getByTestId('node-tf')
  await expect(block.getByRole('button')).toHaveText('open the TF tab to read them')
  await expect(page.getByTestId('tf-writers')).toHaveCount(0)
  await block.getByRole('button').click()
  await expect(page).toHaveURL(/[?&]bottomTab=tf(&|$)/)
  await expect(block.locator('.roslurk-fact-key')).toHaveText('Transforms it writes · 1')
  await expect(block.getByRole('button')).toHaveText(/^odom → base_footprint \d+ Hz2 writers$/)
  const writers = page.getByTestId('tf-writers')
  await expect(writers.locator('li')).toHaveCount(7)
  expect(await writers.locator('li').evaluateAll((all) => all.map((li) => (li as HTMLElement).dataset.writer))).toEqual([
    '/amcl', '/cell/camera/camera', '/cell/robot_state_publisher', '/cell/static_transform_publisher_7c1e',
    '/diff_drive_controller', '/ekf_filter_node', '/robot_state_publisher',
  ])
  await expect(writers.locator('[data-writer="/amcl"] .roslurk-tf-writes-line')).toHaveText('map → odom')
  // A transform of the block selects its row; a writer of the list selects its card.
  await block.getByRole('button').click()
  await expect(tfRow(page, 'tf:/:odom>base_footprint')).toHaveAttribute('aria-selected', 'true')
  await writers.getByRole('button', { name: '/amcl' }).click()
  await expect(card(page, 'node:/amcl')).toHaveClass(/\broslurk-selected\b/)
})

test('B1248 a card lights the rows of its transforms; a hovered row lights its writers; TF rows never fade', async ({ page }) => {
  await openTf(page, '&focus=fade')
  await card(page, 'node:/robot_state_publisher').locator('.roslurk-card-title').click()
  await expect.poll(() => litRows(page)).toEqual([
    'tf:/:base_footprint>base_link', 'tf:/:base_link>battery_link', 'tf:/:base_link>caster_link', 'tf:/:base_link>front_bumper_link',
    'tf:/:base_link>imu_link', 'tf:/:base_link>laser_frame', 'tf:/:base_link>left_wheel_link', 'tf:/:base_link>rear_bumper_link',
    'tf:/:base_link>right_wheel_link',
  ])
  expect(await table(page).locator('.roslurk-tbody .faded').count()).toBe(0)
  await tfRow(page, 'tf:/:map>odom').hover()
  await expect.poll(() => litCards(page)).toContain('node:/amcl')
  // A transform lights the other transforms its writers write.
  await tfRow(page, 'tf:/:base_link>imu_link').click()
  await expect.poll(async () => (await litRows(page)).length).toBe(9)
  await expect.poll(() => litCards(page)).toEqual(['node:/robot_state_publisher'])
})

test('B1249 while the TF tab shows, the writers\' cards show their TF rows with no line, and a pill per fault', async ({ page }) => {
  await page.goto(TF)
  await cardOrBoxDrawn(page)
  await expect(cardRow(page, 'node:/ekf_filter_node', '/tf')).toHaveCount(0)
  await page.getByTestId('tab-tf').click()
  for (const node of ['/diff_drive_controller', '/ekf_filter_node']) {
    await expect(cardRow(page, `node:${node}`, '/tf')).toHaveCount(1)
    await expect(card(page, `node:${node}`).getByTestId('tf-badges')).toHaveText('2 writers')
  }
  await expect(card(page, 'node:/amcl').getByTestId('tf-badges')).toHaveText('stale', { timeout: 10_000 })
  await expect(card(page, 'node:/cell/static_transform_publisher_7c1e').getByTestId('tf-badges')).toHaveText('2 parents')
  await expect(card(page, 'node:/bt_navigator').locator('[data-row="/tf"]')).toHaveCount(0) // a reader gets no row
  expect(await page.locator('[data-view-id^="line:topic:/tf:"], [data-view-id^="line:topic:/tf_static:"]').count()).toBe(0)
  // The node name gives way before a pill is cut.
  const head = await card(page, 'node:/cell/static_transform_publisher_7c1e').evaluate((el) => {
    const title = el.querySelector('.roslurk-card-title')!
    const pills = el.querySelector('[data-testid="tf-badges"]')!
    return { cut: title.scrollWidth > title.clientWidth, pills: pills.scrollWidth <= pills.clientWidth }
  })
  expect(head).toEqual({ cut: true, pills: true })
  await page.getByTestId('tab-topics').click()
  await expect(cardRow(page, 'node:/ekf_filter_node', '/tf')).toHaveCount(0)
  await expect(page.getByTestId('tf-badges')).toHaveCount(0)
})
