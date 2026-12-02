/**
 * The promo scenes: each test drives the real page of `roslurk serve` on the mock systems through one short story,
 * with a caption per step, and saves the frames of one GIF.
 *
 * `tools/promo.py` runs one test by name, after it has started the systems the scene's entry in `SCENES` names. A
 * scene waits for what it shows, such as a card or a row's text, and never for a fixed time alone.
 */
import { expect, test, type Page } from '@playwright/test'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { card, row } from '../e2e/helpers'
import { installOverlay, machineFilter, openStage, RUN, Stage } from './stage'
import { clearScreen, openTerminal, printLines, runCommand, typeCommand } from './terminal'

/** Wait until the page draws `cards` node cards and no card of an unclaimed process, so the graph is whole. */
async function whole(page: Page, cards: number): Promise<void> {
  await expect(page.locator('[data-kind="card"][data-view-id^="node:"]')).toHaveCount(cards, { timeout: 40_000 })
  await expect(page.locator('[data-kind="card"][data-view-id^="proc:"]')).toHaveCount(0, { timeout: 40_000 })
}

/** Wait until a row shows a rate in Hz, so the first frame already carries live numbers. */
const rated = (page: Page, node: string, topic: string) =>
  expect(row(page, `node:${node}`, topic).locator('[data-rate]')).toHaveText(/Hz$/, { timeout: 30_000 })

/** Click `fit` without the pointer, before the recording starts. */
async function fitted(page: Page): Promise<void> {
  await page.getByTestId('fit').click()
  await page.waitForTimeout(700)
}

/** End a scene: rest on the last frame, so the loop does not cut the last caption short. */
async function close(stage: Stage): Promise<void> {
  await stage.hold(2300)
  await stage.finish()
}

// No side column until a click opens the inspect panel, and no topic table under the canvas: the GIFs are framed
// without them. The page takes the set's theme from the URL, not from Chrome's colour scheme.
const FRAMING = `legend=false&doctorList=false&table=false&theme=${RUN.theme}`

test('graph', async ({ page }) => {
  // The whole page first, at 1800 CSS px shrunk into the frame: the graph of a Nav2 robot fitted, the topic table on,
  // and Inspect open on /joint_states, whose stamp changes 50 times a second. Then the camera visits each part.
  const stage = await openStage(page, `?legend=false&doctorList=false&theme=${RUN.theme}`, 5)
  await stage.widen(1800)
  await whole(page, 19)
  await fitted(page)
  const jointStates = page.getByRole('gridcell', { name: '/joint_states', exact: true })
  await page.getByTestId('topic-table').getByRole('row').filter({ has: jointStates }).click()
  await expect(page.getByTestId('inspect')).toHaveAttribute('data-panel', 'topic')
  await expect(page.getByTestId('message')).toContainText('nanosec', { timeout: 15_000 })
  await fitted(page)
  await rated(page, '/sick_scan', '/scan')
  await stage.startAt(page.locator('.react-flow__minimap'))
  await stage.caption('A live robot on one page: graph, topics, message')
  await stage.record()
  await stage.hold(1500)

  await stage.caption('The graph: rest on a row to light its topic')
  const scan = card(page, 'node:/sick_scan')
  await stage.look(scan, await stage.scaleFor(scan, 260))
  await stage.hover(row(page, 'node:/sick_scan', '/scan'), undefined, 600)
  await stage.hold(1400)

  await stage.caption('The topic table: filter by field, type:sensor_msgs')
  await stage.look(page.getByTestId('topic-table'), 1.7, 'start')
  await stage.click(page.getByTestId('table-filter'), undefined, 600)
  await stage.type('type:sensor_msgs', 60)
  await stage.glide(600, 560, 400) // off the typed text, onto the table's empty space under its rows
  await expect(page.getByTestId('table-filter')).toHaveAttribute('data-parse', 'ok')
  // The rows of a sensor_msgs type stay, a handful of the robot's 37 topics, and the TYPE column in view shows why.
  await expect.poll(async () => Number((await page.getByTestId('table-count').textContent())?.split(' ')[0])).toBeLessThan(20)
  await stage.hold(1300)

  await stage.caption('Inspect: the live message and its definition')
  const message = page.getByTestId('message')
  await stage.look(message, 1.4, 'start')
  await stage.hover(message, { x: 150, y: 40 }, 600)
  await stage.hold(1800)

  await stage.caption('All of it live, from one command: roslurk serve')
  await stage.glide(890, 12, 400) // an empty stretch of the status bar once the page is whole again, where it lights nothing
  await stage.look(null)
  await close(stage)
})

test('inspect', async ({ page }) => {
  const stage = await openStage(page, `?${FRAMING}`, 5)
  await whole(page, 19)
  await fitted(page)
  const scan = row(page, 'node:/sick_scan', '/scan')
  await rated(page, '/sick_scan', '/scan')
  await stage.startAt(card(page, 'node:/sick_scan'))
  await stage.zoomUntil(card(page, 'node:/sick_scan'), 280)
  await page.waitForTimeout(800)
  await stage.caption('Live rates, right on the topic rows')
  await stage.record()
  await stage.hover(scan, undefined, 900)
  await stage.hold(1400)

  await stage.caption('Click a topic: every reader lights up')
  await stage.press()
  const panel = page.getByTestId('inspect')
  await expect(panel).toHaveAttribute('data-panel', 'topic')
  await stage.hold(900)
  // The panel took the right of the canvas: bring the readers of /scan back into view.
  await stage.dragTo(card(page, 'node:/amcl'), 330, 330)
  await stage.hold(1000)

  await stage.caption('Inspect: writers, readers and their QoS')
  await stage.hover(panel.getByText('readers', { exact: true }), { x: 120, y: 18 }, 900)
  await stage.hold(2000)

  await stage.caption('The live rate and the live message')
  await expect(page.getByTestId('message')).toContainText('angle_min', { timeout: 15_000 })
  await stage.hover(page.getByTestId('message'), { x: 120, y: 40 }, 800)
  await stage.hold(2200)

  await stage.caption('The message type, down to primitives')
  await stage.wheel(900, 1200)
  await close(stage)
})

test('search', async ({ page }) => {
  const stage = await openStage(page, `?${FRAMING}`, 4)
  await whole(page, 11)
  await fitted(page)
  await rated(page, '/joint_state_broadcaster', '/joint_states')
  const broadcaster = card(page, 'node:/joint_state_broadcaster')
  await stage.startAt(broadcaster)
  await stage.zoomUntil(broadcaster, 215)
  await page.waitForTimeout(800)
  await stage.caption('Search topics: every match lights up')
  await stage.record()
  await stage.click(page.getByTestId('search'), undefined, 800)
  await stage.type('joint', 150)
  await stage.hold(2400)

  await stage.caption('Settings: one box per OS process')
  await stage.click(page.getByTestId('open-settings'), undefined, 700)
  const settings = page.getByTestId('settings')
  await stage.click(settings.locator('[data-setting="view"][value="condensed"]'), undefined, 800)
  await expect(page.locator('[data-kind="box"]').first()).toBeVisible()
  await stage.hold(2400)

  await stage.caption('Settings: a topic table under the graph')
  const table = settings.locator('[data-setting="table"]')
  await stage.hover(settings, { x: 130, y: 260 }, 600)
  await table.scrollIntoViewIfNeeded()
  await stage.click(table, undefined, 700)
  await expect(page.getByTestId('topic-table')).toBeVisible()
  await stage.hold(1400)
  await stage.click(page.getByTestId('open-settings'), undefined, 700)
  await expect(settings).toHaveCount(0)
  await stage.hold(700)

  await stage.caption('Click a table row: Inspect opens on its topic')
  await stage.click(page.getByTestId('topic-table').locator('[data-link]').filter({ hasText: '/detections' }).first(), { x: 140, y: 9 }, 900)
  await expect(page.getByTestId('inspect')).toHaveAttribute('data-panel', 'topic')
  await close(stage)
})

test('doctor', async ({ page, context }) => {
  const [amr, cell, fleet] = [0, 1, 2].map((offset) => `dds:${RUN.base + offset}`)
  // Two more tabs keep `serve` reading the other two systems, so a switch of address shows a whole graph at once.
  for (const address of [amr, fleet]) await openStage(await context.newPage(), `?on=${address}`, 0)
  const stage = await openStage(page, `?on=${cell}&legend=false&table=false&theme=${RUN.theme}`, 4)
  await page.bringToFront()
  await whole(page, 11)
  await fitted(page)
  const finding = (check: string) => page.locator(`[data-testid="doctor-entry"][data-check="${check}"] .roslurk-entry`)
  /** Type an address into the header's picker and open it; the next caption comes with the new graph. */
  const openAddress = async (address: string, cards: number, caption: string) => {
    await stage.click(page.getByTestId('address'), undefined, 800)
    await stage.type(address, 70)
    await page.keyboard.press('Enter')
    await stage.caption(caption)
    await whole(page, cards)
    await page.waitForTimeout(700)
  }
  // The page shows a duplicate only after it stood for 25 s, so the scene starts on the system that has one.
  await expect(finding('duplicate')).toBeVisible({ timeout: 60_000 })
  const detector = card(page, 'node:/object_detector')
  await stage.startAt(detector)
  await stage.zoomUntil(detector, 250)
  await page.waitForTimeout(800)
  await stage.caption('doctor checks the wiring of a live system')
  await stage.record()
  await stage.hold(2000)

  await stage.caption('Two processes announce one node name')
  await stage.click(finding('duplicate'), { x: 90, y: 14 }, 900)
  await expect(page.getByTestId('inspect')).toHaveAttribute('data-panel', 'node')
  await stage.hold(2700)

  await openAddress(amr, 21, 'A reliable reader of a best-effort topic')
  await expect(finding('reliability')).toBeVisible({ timeout: 20_000 })
  await stage.click(finding('reliability'), { x: 90, y: 14 }, 800)
  await expect(page.getByTestId('inspect')).toHaveAttribute('data-panel', 'topic')
  await stage.hold(2700)

  await openAddress(fleet, 44, 'One topic carries two message types')
  await expect(finding('types')).toBeVisible({ timeout: 20_000 })
  await stage.click(finding('types'), { x: 90, y: 14 }, 800)
  await close(stage)
})

test('timeline', async ({ page }) => {
  const stage = await openStage(page, `?${FRAMING}`, 6)
  await whole(page, 11)
  await fitted(page)
  const camera = card(page, 'node:/camera/camera')
  const pid = Number(/pid (\d+)/.exec((await camera.textContent()) ?? '')?.[1])
  expect(pid).toBeGreaterThan(1)
  await rated(page, '/camera/camera', '/camera/color/camera_info')
  await stage.startAt(camera)
  await stage.zoomUntil(camera, 300)
  await stage.dragTo(camera, 40, 230)
  await page.waitForTimeout(800)
  await stage.caption('kill -9 the camera driver of a live system')
  await stage.record()
  await stage.hover(camera, undefined, 900)
  await stage.hold(900)
  process.kill(pid, 'SIGKILL') // the PID the card shows: one child of tools/demo_systems.py

  await expect(camera).toHaveAttribute('data-stale', 'true', { timeout: 10_000 })
  await stage.caption('The card reads: process ended, still announced')
  await stage.hold(2100)

  await stage.caption('The timeline marks the moment')
  await stage.hover(page.locator('[data-testid="timeline-mark"][data-kind="stale"]').last(), undefined, 900)
  await stage.hold(1300)

  await stage.caption('DDS drops the node when its lease ends')
  await expect(camera).toHaveCount(0, { timeout: 40_000 })
  await stage.hold(1100)

  // A change mark shows the graph after its change, without the camera; the stale mark shows the graph of the kill.
  await stage.caption('Click the mark: the graph when the process ended')
  const mark = page.locator('[data-testid="timeline-mark"][data-kind="stale"]').last()
  await stage.click(mark, undefined, 800)
  // The mark moves while the pointer aims; a click that lands beside it changes nothing, so the pointer tries again.
  for (let again = 0; again < 3 && (await page.getByTestId('state').textContent()) === 'live'; again++) {
    await page.waitForTimeout(250)
    if ((await page.getByTestId('state').textContent()) === 'live') await stage.click(mark, undefined, 150)
  }
  await expect(page.getByTestId('state')).toHaveText(/^not live:/)
  await expect(camera).toBeVisible()
  await stage.hold(2200)

  await stage.caption('Back to the live graph')
  await stage.click(page.getByTestId('timeline-live'), undefined, 800)
  await expect(page.getByTestId('state')).toHaveText('live')
  await close(stage)
})

test('scan', async ({ page, context }) => {
  const row = (address: string) => page.locator(`[data-testid="systems-table"] tr[data-address="${address}"]`)
  /** Find the `lo` row of the mock system on `base + offset`. */
  const lo = (offset: number) => row(`dds:${RUN.base + offset}:lo`)
  /** Find the row of `base + offset` that names one interface other than `lo`: the address a multicast system settles on. */
  const heard = (offset: number) =>
    page.locator(`[data-testid="systems-table"] tr[data-address^="dds:${RUN.base + offset}:"]:not([data-address$=":lo"]):not([data-address*=","])`)
  // While the scan runs a row's address changes, as `dds:41:lo`, then `dds:41:eth0,lo`, then `dds:41:eth0`. The
  // scene points at a row only when every mock system has the address it ends on.
  const settled = [heard(0), heard(1), lo(1), heard(2), lo(3)]
  // With the list open the graph's half is 750 px wide: without the doctor's counts and the search field its
  // status bar fits, and the page does not scroll sideways.
  // A second tab keeps `serve` reading the test rig, so the click on its row shows the whole graph at once. That tab
  // shows no list, so it starts no scan and the recorded list opens empty.
  await openStage(await context.newPage(), `?on=dds:${RUN.base + 3}:lo`, 0)
  const stage = await openStage(page, `?on=dds:${RUN.base}&${FRAMING}&doctorBar=false&search=false`, 5)
  await page.bringToFront()
  await whole(page, 19)
  await fitted(page)
  await stage.caption('Systems: a scan of every DDS domain starts')
  await stage.record()
  await stage.hold(500)
  await stage.click(page.getByTestId('toggle-systems'), undefined, 700)
  await stage.glide(300, 420, 600)
  await expect(page.locator(`[data-testid="systems-table"] tr[data-address^="dds:${RUN.base}:"]`)).toBeVisible({ timeout: 20_000 })

  await stage.caption('First rows in a second, more as it listens')
  await stage.hold(1500)
  for (const found of settled) await expect(found).toBeVisible({ timeout: 40_000 })
  // Two rows of one domain can stand for a moment before they join, so the table must also keep its text for 1.5 s.
  const table = page.getByTestId('systems-table').locator('tbody')
  for (let same = 0, last = ''; same < 3;) {
    const text = (await page.locator('[data-testid="systems-table"] tr[data-address*=","]').count()) > 0 ? '' : await table.innerText()
    same = text !== '' && text === last ? same + 1 : 0
    last = text
    await page.waitForTimeout(500)
  }

  await stage.caption('Heard by multicast, or probed on lo')
  await stage.hover(heard(0), { x: 60, y: 12 }, 800)
  await stage.hold(900)
  await stage.hover(lo(3), { x: 60, y: 12 }, 700)
  await stage.hold(1000)

  await expect(page.getByTestId('unread-line')).toBeVisible({ timeout: 40_000 })
  await stage.caption('Discovery Server clients: named, not read')
  await stage.hover(page.getByTestId('unread-line'), { x: 120, y: 10 }, 800)
  await stage.hold(2200)

  await stage.caption('Click a row: its live graph opens')
  await stage.click(lo(3).locator('a'), undefined, 800)
  await whole(page, 5)
  await close(stage)
})

test('cli', async ({ page }) => {
  const filter = machineFilter()
  const amr = `dds:${RUN.base}`
  const scan = runCommand('roslurk scan', filter)
  const summary = runCommand(`roslurk --on ${amr}`, filter)
  const doctor = runCommand(`roslurk doctor --on ${amr}`, filter)
  // Not shown: with -v the scan lists every process, about 50 lines that would scroll the table off the screen.
  const verbose = runCommand('roslurk scan -v', filter)
  const stage = new Stage(page, 5)
  await installOverlay(page)
  await openTerminal(page)
  await stage.caption('roslurk scan: every DDS system in reach')
  await stage.record(false)
  writeFileSync(join(RUN.frames, '..', 'transcript.txt'),
    [scan, summary, doctor, verbose].map((run) => `$ ${run.command}\n${run.lines.join('\n')}\n[exit ${run.exit}]\n`).join('\n'))
  expect(scan.lines.join('\n')).toContain('not checked:')
  expect(doctor.lines.join('\n')).toContain('reliability')
  await stage.hold(500)
  await typeCommand(page, scan.command)
  await printLines(page, scan, 70)
  await stage.hold(2200)

  await stage.caption('Found by multicast, or by a probe on lo')
  await stage.hold(2600)

  await stage.caption('Discovery Server clients: named, not read')
  await stage.hold(2600)

  await stage.caption('--on ADDRESS: a summary of that system')
  await clearScreen(page)
  await typeCommand(page, summary.command)
  await printLines(page, summary, 45)
  await stage.hold(2300)

  await stage.caption('doctor: the QoS pair that never delivers')
  await typeCommand(page, doctor.command)
  await printLines(page, doctor, 60)
  await close(stage)
})
