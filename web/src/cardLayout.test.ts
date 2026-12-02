import ELK from 'elkjs/lib/elk.bundled.js'
import { expect, test } from 'vitest'
import { CHAR_PX, frameHeaderWidth, rowWidth } from './cardGeometry'
import { cardLayoutKey, layoutBounds, layoutCards } from './cardLayout'
import { FIELDS_OUTSIDE_VIEW, ColourRegistry, type CardView, buildCards } from './cards'
import { CHOICES, DEFAULTS, type Settings } from './settings'
import { RATE_SLOT, RateStore } from './rates'
import { absolute, build, cardSnapshot, checkLayout, clone, firstNodes, loadSnapshot, withOneMoreNode } from './testFixtures'
import { OrderRegistry } from './order'

const elk = new ELK()
const big = loadSnapshot('snapshot_300.json')

test('W211 the one-pass layout boxes every frame and card in its frame and runs each port line from row to row', async () => {
  const view = build()
  expect(view.frames.map((f) => f.id)).toEqual(['pg:P1', 'pg:P2'])
  const layout = await layoutCards(view, elk, 'normal')
  checkLayout(view, layout)
  const room = view.lines.filter((l) => l.name === 'room')
  expect(room.length).toBeGreaterThan(0)
  for (const line of room) expect(layout.routes.get(line.id)!.label).not.toBeNull()
})

test('W211 a merged quiet list and a folded frame get rectangles; a pair line runs from box edge to box edge', async () => {
  const quiet = build({ quiet: 'merge' })
  expect(quiet.quiet.map((q) => q.id)).toEqual(['quiet:pg:P2'])
  checkLayout(quiet, await layoutCards(quiet, elk, 'normal'))
  const condensed = build({ view: 'condensed' })
  expect(condensed.boxes).toHaveLength(3)
  expect(condensed.lines.every((l) => l.kind === 'pair')).toBe(true)
  checkLayout(condensed, await layoutCards(condensed, elk, 'compact'))
})

test('W211 an open frame is at least as wide as its header, so its label and tail stay readable', async () => {
  const s = cardSnapshot()
  const settings = { ...DEFAULTS, view: 'condensed' as const, showRate: false } // a rate slot makes the card wider than the header
  const view = buildCards(s, settings, new Set(['pg:P3']), new OrderRegistry(), new ColourRegistry())
  const frame = view.frames.find((f) => f.id === 'pg:P3')!
  const card = view.cards.find((c) => c.id === 'proc:P3')!
  expect(frameHeaderWidth(frame)).toBeGreaterThan(card.width + 24)
  const layout = await layoutCards(view, elk, 'normal')
  expect(layout.rects.get('pg:P3')!.width).toBeGreaterThanOrEqual(frameHeaderWidth(frame))
  checkLayout(view, layout)
})

test('W211 a view over 150 lines keeps the flow columns, with each line two points from row to row; records its time', async () => {
  const view = build({}, big)
  expect(view.lines.length).toBeGreaterThan(150)
  const started = performance.now()
  const layout = await layoutCards(view, elk, 'normal')
  const ms = performance.now() - started
  console.log(`layoutCards on snapshot_300.json, default settings: ${ms.toFixed(0)} ms in Node, ${view.cards.length} cards, ${view.lines.length} lines`)
  checkLayout(view, layout)
  for (const route of layout.routes.values()) expect([route.points.length, route.label]).toEqual([2, null])
}, 60_000)

test('W211 cardLayoutKey follows what the layout reads and ignores seq', () => {
  const view = build()
  const again = build({}, { ...clone(cardSnapshot()), seq: 9 })
  const more = build({}, withOneMoreNode(firstNodes(big, 30), '/base/unit0'))
  const fewer = build({}, firstNodes(big, 30))
  expect(cardLayoutKey(again, 'normal')).toBe(cardLayoutKey(view, 'normal'))
  expect(cardLayoutKey(view, 'compact')).not.toBe(cardLayoutKey(view, 'normal'))
  expect(cardLayoutKey(more, 'normal')).not.toBe(cardLayoutKey(fewer, 'normal'))
})

/** Return the share of cards in both views whose top left corner moved more than 180 px, and print it. */
async function movedShare(name: string, before: CardView, after: CardView): Promise<number> {
  const a = absolute(before, await layoutCards(before, elk, 'normal'))
  const b = absolute(after, await layoutCards(after, elk, 'normal'))
  const ids = before.cards.map((c) => c.id).filter((id) => b.has(id))
  const moved = ids.filter((id) => Math.hypot(b.get(id)!.x - a.get(id)!.x, b.get(id)!.y - a.get(id)!.y) > 180)
  const share = moved.length / ids.length
  console.log(`${name}: ${moved.length} of ${ids.length} cards moved more than 180 px (${(share * 100).toFixed(1)}%), ${before.lines.length} then ${after.lines.length} lines`)
  return share
}

test('C203 one added node on a one-pass view: record the share of cards that moved', async () => {
  const order = new OrderRegistry()
  const colours = new ColourRegistry()
  const small = firstNodes(big, 30)
  const before = build({}, small, { order, colours })
  const after = build({}, withOneMoreNode(small, '/base/unit0'), { order, colours })
  expect(after.lines.length).toBeLessThanOrEqual(150)
  await movedShare('C203', before, after)
}, 60_000)

test('C204 one added node on the 300-card view with namespace frames moves fewer than 10% of cards by more than 180 px', async () => {
  const order = new OrderRegistry()
  const colours = new ColourRegistry()
  const settings = { frameBy: 'namespace' } as const
  const before = build(settings, big, { order, colours })
  const after = build(settings, withOneMoreNode(big), { order, colours })
  expect(before.lines.length).toBeGreaterThan(150)
  expect(await movedShare('C204', before, after)).toBeLessThan(0.1)
}, 120_000)

test('W215 the bounds of a laid-out view hold every rectangle, route point and line name, and touch them', async () => {
  for (const view of [build(), build({}, big)]) {
    const layout = await layoutCards(view, elk, 'normal')
    const bounds = layoutBounds(view, layout)
    const inside = (x: number, y: number) =>
      x >= bounds.x - 0.5 && y >= bounds.y - 0.5 && x <= bounds.x + bounds.width + 0.5 && y <= bounds.y + bounds.height + 0.5
    const rects = [...absolute(view, layout).values()]
    for (const r of rects) expect(inside(r.x, r.y) && inside(r.x + r.width, r.y + r.height)).toBe(true)
    const routes = [...layout.routes.values()]
    const points = [...routes.flatMap((route) => route.points), ...routes.flatMap((route) => (route.label ? [route.label] : []))]
    for (const p of points) expect(inside(p.x, p.y)).toBe(true)
    for (const name of routes.flatMap((route) => (route.label ? [route.label] : []))) {
      expect(inside(name.x + name.width, name.y + name.height)).toBe(true)
    }
    const xs = [...rects.map((r) => r.x), ...points.map((p) => p.x)]
    const ys = [...rects.map((r) => r.y), ...points.map((p) => p.y)]
    expect(bounds.x).toBeCloseTo(Math.min(...xs))
    expect(bounds.y).toBeCloseTo(Math.min(...ys))
  }
})

test('W211 a setting that changes no size, no id and no density keeps the layout key, so the layout does not run again', () => {
  const key = (patch: Partial<Settings>) => cardLayoutKey(build(patch), 'normal')
  const base = key({})
  const lookOnly: Partial<Settings>[] = [
    { focus: 'fade' }, { hover: false }, { search: false }, { legend: false }, { table: false }, { minimap: false }, { lineShape: 'curved' },
  ]
  for (const patch of lookOnly) expect(key(patch)).toBe(base)
  expect(key({ showType: false })).not.toBe(base) // narrower cards: the layout must run
})

test('W223 the table and the mini-map, and every one of their settings, keep the layout key', () => {
  const key = (patch: Partial<Settings>) => cardLayoutKey(build(patch), 'normal')
  const base = key({})
  const panels: Partial<Settings>[] = [
    { table: false }, { tableState: false }, { tableType: false }, { tableWriters: false }, { tableReaders: false },
    { tableQos: false }, { tableSort: 'type' }, { tableSort: 'state' }, { tableSort: 'writers' }, { tableSort: 'readers' }, { tableDir: 'reverse' },
    { minimap: false }, { minimapCorner: 'top-left' }, { minimapCorner: 'bottom-left' }, { minimapCorner: 'top-right' },
    { minimapSize: 'small' }, { minimapSize: 'large' },
  ]
  for (const patch of panels) expect(key(patch), JSON.stringify(patch)).toBe(base)
})

test('W225 the layout key holds the layout value, and flow is the key with no value', () => {
  const view = build()
  expect(cardLayoutKey(view, 'normal', 'flow')).toBe(cardLayoutKey(view, 'normal'))
  expect(cardLayoutKey(view, 'normal', 'tiles')).not.toBe(cardLayoutKey(view, 'normal', 'flow'))
})
test('W312 rates and the fields outside VIEW_FIELDS keep cardLayoutKey; showRate widens a row by its slot', () => {
  const snapshot = cardSnapshot()
  const base = build({}, snapshot)
  const key = cardLayoutKey(base, 'normal')
  const store = new RateStore()
  const rates = (hz: number) => ({
    type: 'rates' as const, schema: 1 as const, subscribing: true, subscribed: 1, budget: { msgs: 100, bytes: 1, readers: 200 },
    used: { msgs: hz, bytes: 0 }, topics: [{ topic: '/joint_states', state: 'counting' as const, hz, bytes_per_s: 24, matched: 1 }],
  })
  store.set(rates(10))
  expect(cardLayoutKey(build({}, snapshot), 'normal')).toBe(key)
  store.set(rates(1234))
  expect(cardLayoutKey(build({}, snapshot), 'normal')).toBe(key)
  const inspectFields = FIELDS_OUTSIDE_VIEW.filter((f) => f.startsWith('panel') || f === 'msgView' || f === 'arrayCap' || f === 'tableRate')
  expect(inspectFields).toHaveLength(12)
  for (const field of FIELDS_OUTSIDE_VIEW) {
    for (const value of CHOICES[field]) {
      expect(cardLayoutKey(build({ [field]: value } as Partial<Settings>, snapshot), 'normal'), `${field}=${value}`).toBe(key)
    }
  }
  const off = build({ showRate: false }, snapshot)
  expect(cardLayoutKey(off, 'normal')).not.toBe(key)
  const slot = 8 + RATE_SLOT * CHAR_PX
  const rowOn = base.cards.flatMap((c) => c.rows).find((r) => r.topic === '/joint_states')!
  const rowOff = off.cards.flatMap((c) => c.rows).find((r) => r.topic === '/joint_states')!
  expect(rowOn.rate).toBe(true)
  expect(rowOff.rate).toBe(false)
  expect(rowWidth(rowOn) - rowWidth(rowOff)).toBeCloseTo(slot, 6)
  const action = base.cards.flatMap((c) => c.rows).find((r) => r.topic === '/move')!
  expect(action.rate).toBe(false) // an action row gets no slot
  const widest = (view: CardView, id: string) => view.cards.find((c) => c.id === id)!.width
  expect(widest(base, 'node:/ctrl/manager') - widest(off, 'node:/ctrl/manager')).toBeGreaterThanOrEqual(Math.floor(slot))
})
