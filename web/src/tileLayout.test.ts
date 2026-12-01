import ELK from 'elkjs/lib/elk.bundled.js'
import { expect, test } from 'vitest'
import { frameHeaderWidth, nameLines, nameSize } from './cardGeometry'
import type { Point, Rect } from './cardLayout'
import { ColourRegistry, type CardView } from './cards'
import { absolute, build, checkLayout, firstNodes, loadSnapshot, withOneMoreNode } from './testFixtures'
import { type TileTiming, layoutTiles } from './tileLayout'
import { OrderRegistry } from './order'

const elk = new ELK()
const big = loadSnapshot('snapshot_300.json')

/** Map each card, box and quiet list to its tile: the open frame around it when that frame holds no open frame, else itself. */
function tilesOf(view: CardView): Map<string, string> {
  const holdsFrame = new Set(view.frames.flatMap((f) => (f.parent === null ? [] : [f.parent])))
  return new Map([...view.cards, ...view.boxes, ...view.quiet].map((e) => [e.id, e.frame !== null && !holdsFrame.has(e.frame) ? e.frame : e.id]))
}

/** Tell whether the segment from p to q passes through the inside of r, shrunk by 1 px. */
function cuts(p: Point, q: Point, r: Rect): boolean {
  const [x1, y1, x2, y2] = [r.x + 1, r.y + 1, r.x + r.width - 1, r.y + r.height - 1]
  const [dx, dy] = [q.x - p.x, q.y - p.y]
  let [t0, t1] = [0, 1]
  for (const [num, den] of [[p.x - x1, -dx], [x2 - p.x, dx], [p.y - y1, -dy], [y2 - p.y, dy]]) {
    if (den === 0) {
      if (num < 0) return false
      continue
    }
    const t = num / den
    if (den < 0) t0 = Math.max(t0, t)
    else t1 = Math.min(t1, t)
    if (t0 > t1) return false
  }
  return t1 - t0 > 1e-9
}

const tileViews = () => [
  { name: 'card snapshot', view: build() },
  { name: 'condensed', view: build({ view: 'condensed' }) },
  { name: 'quiet merge', view: build({ quiet: 'merge' }) },
  { name: 'first 60 nodes by namespace', view: build({ frameBy: 'namespace' }, firstNodes(big, 60)) },
  { name: '300 nodes', view: build({}, big) },
]

test('W226 the tile layout boxes every element in its frame, keeps tiles apart and runs each line from row to row', async () => {
  for (const { name, view } of tileViews()) {
    const layout = await layoutTiles(view, elk, 'normal')
    const abs = checkLayout(view, layout)
    const tiles = [...new Set(tilesOf(view).values())].map((id) => ({ id, r: abs.get(id)! }))
    for (const [i, a] of tiles.entries()) {
      for (const b of tiles.slice(i + 1)) {
        const apart = a.r.x + a.r.width <= b.r.x || b.r.x + b.r.width <= a.r.x || a.r.y + a.r.height <= b.r.y || b.r.y + b.r.height <= a.r.y
        expect(apart, `${name}: ${a.id} and ${b.id} overlap`).toBe(true)
      }
    }
    for (const f of view.frames) expect(layout.rects.get(f.id)!.width, `${name}: ${f.id}`).toBeGreaterThanOrEqual(frameHeaderWidth(f))
  }
}, 60_000)

test('W227 lines between tiles run at right angles, and no line passes through a card or box it does not end on', async () => {
  for (const { name, view } of tileViews()) {
    const layout = await layoutTiles(view, elk, 'normal')
    const abs = absolute(view, layout)
    const tileOf = tilesOf(view)
    const blocks = [...view.cards, ...view.boxes].map((e) => ({ id: e.id, r: abs.get(e.id)! }))
    let between = 0
    for (const line of view.lines) {
      const pts = layout.routes.get(line.id)!.points
      if (tileOf.get(line.source) !== tileOf.get(line.target)) {
        between++
        for (let i = 1; i < pts.length; i++) {
          const level = Math.abs(pts[i].y - pts[i - 1].y) < 1e-6 || Math.abs(pts[i].x - pts[i - 1].x) < 1e-6
          expect(level, `${name}: ${line.id} segment ${i}`).toBe(true)
        }
      }
      const hit = blocks.find((b) => b.id !== line.source && b.id !== line.target && pts.some((p, i) => i > 0 && cuts(pts[i - 1], p, b.r)))
      expect(hit?.id, `${name}: ${line.id}`).toBeUndefined()
    }
    expect(between, name).toBeGreaterThan(0)
  }
}, 60_000)

test('W229 a name on a line covers no other line, no other name, no card and no frame header; fit and none put none between tiles', async () => {
  const meet = (a: Rect, b: Rect) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height
  const views = [
    { name: 'card snapshot', view: build() },
    { name: 'condensed', view: build({ view: 'condensed' }) },
    { name: 'first 60 nodes by namespace', view: build({ frameBy: 'namespace' }, firstNodes(big, 60)) },
    { name: '300 nodes', view: build({}, big) },
  ]
  for (const { name, view } of views) {
    const layout = await layoutTiles(view, elk, 'normal')
    const abs = absolute(view, layout)
    const tileOf = tilesOf(view)
    const blocks = [...view.cards, ...view.boxes, ...view.quiet].map((e) => abs.get(e.id)!)
    const headers = view.frames.map((f) => ({ ...abs.get(f.id)!, height: 30 }))
    const named = view.lines.filter((l) => layout.routes.get(l.id)!.label !== null)
    let between = 0
    for (const line of named) {
      const { points, label } = layout.routes.get(line.id)!
      const plate = label!
      if (tileOf.get(line.source) !== tileOf.get(line.target)) {
        between++
        expect([plate.width, plate.height], `${name}: ${line.id}`).toEqual([nameSize(nameLines(line)).width, nameSize(nameLines(line)).height])
        const y = plate.y + plate.height / 2
        const run = points.slice(1).map((p, i) => ({ a: points[i], b: p }))
          .find((r) => r.a.y === y && r.b.y === y && Math.min(r.a.x, r.b.x) <= plate.x && plate.x + plate.width <= Math.max(r.a.x, r.b.x))
        expect(run, `${name}: ${line.id} sits on a level run of its route`).toBeDefined()
      }
      for (const other of view.lines) {
        if (other.id === line.id) continue
        const route = layout.routes.get(other.id)!
        const over = route.points.some((p, i) => i > 0 && cuts(route.points[i - 1], p, plate))
        expect(over, `${name}: the name of ${line.id} covers ${other.id}`).toBe(false)
        if (route.label) expect(meet(plate, route.label), `${name}: the names of ${line.id} and ${other.id} meet`).toBe(false)
      }
      expect(blocks.some((b) => meet(plate, b)), `${name}: the name of ${line.id} covers a card`).toBe(false)
      expect(headers.some((h) => meet(plate, h)), `${name}: the name of ${line.id} covers a frame header`).toBe(false)
    }
    if (name === 'card snapshot') expect(between).toBeGreaterThan(0)
    console.log(`W229 ${name}: ${between} of ${view.lines.filter((l) => tileOf.get(l.source) !== tileOf.get(l.target)).length} lines between tiles carry their name`)
  }
  for (const lineName of ['fit', 'none'] as const) {
    const other = build({ lineName })
    const out = await layoutTiles(other, elk, 'normal')
    for (const line of other.lines) {
      if (tilesOf(other).get(line.source) !== tilesOf(other).get(line.target)) expect(out.routes.get(line.id)!.label, `${lineName} ${line.id}`).toBeNull()
    }
  }
}, 60_000)

test('C209 record the time of the tile layout on the 300-node fixture, part by part', async () => {
  for (const [name, patch] of [['defaults', {}], ['frameBy=namespace', { frameBy: 'namespace' }]] as const) {
    const view = build(patch, big)
    const timing: TileTiming = { tiles: 0, packing: 0, routing: 0 }
    const started = performance.now()
    await layoutTiles(view, elk, 'normal', timing)
    const ms = performance.now() - started
    console.log(`C209 layoutTiles on snapshot_300.json, ${name}: ${ms.toFixed(0)} ms in Node (tiles ${timing.tiles.toFixed(0)}, packing ${timing.packing.toFixed(0)}, routing ${timing.routing.toFixed(0)}), ${view.cards.length} cards, ${view.lines.length} lines`)
  }
}, 120_000)

test('C210 record the share of cards that one added node moves on the tile layout', async () => {
  for (const [name, patch] of [["C204's setup", { frameBy: 'namespace' }], ['defaults', {}]] as const) {
    const order = new OrderRegistry()
    const colours = new ColourRegistry()
    const before = build(patch, big, { order, colours })
    const after = build(patch, withOneMoreNode(big), { order, colours })
    const a = absolute(before, await layoutTiles(before, elk, 'normal'))
    const b = absolute(after, await layoutTiles(after, elk, 'normal'))
    const ids = before.cards.map((c) => c.id).filter((id) => b.has(id))
    const moved = ids.filter((id) => Math.hypot(b.get(id)!.x - a.get(id)!.x, b.get(id)!.y - a.get(id)!.y) > 180)
    console.log(`C210 tiles, ${name}: ${moved.length} of ${ids.length} cards moved more than 180 px (${((100 * moved.length) / ids.length).toFixed(1)}%)`)
  }
}, 120_000)
