/**
 * Route lines at right angles through the gaps between placed rectangles, as wires run in the channels of a circuit board.
 *
 * The free space is cut into rectangles ("cells") by a sweep from top to bottom: each band between two rectangle edges
 * splits into the free stretches between the rectangles that cross it, and a stretch equal to one in the band above
 * continues that cell. A path runs sideways only inside a cell and up or down only through the border two cells
 * share. A* picks the cells; then each run up or down takes the middle of the channel it passes through, and runs
 * that share a channel spread apart: 4 px for upright runs, up to 18 px for level runs, so a name fits between two.
 * Nothing here imports React, React Flow or elkjs.
 */
import type { Point, Rect } from './cardLayout'
import { compare } from './text'

/** One line to route: it leaves `from` on a rectangle's east edge and enters `to` on a rectangle's west edge. */
export type RouteRequest = { id: string; from: Point; to: Point } // page px

type Cell = { x1: number; x2: number; y1: number; y2: number; borders: Border[] }
type Border = { cell: number; y: number; a: number; b: number } // the cell on the other side; the border's height and x range
type Run = { axis: 'x' | 'y'; at: number; lo: number; hi: number; from: number; to: number; index: number }

const CLEARANCE = 4 // px kept free round each rectangle
const MARGIN = 24 // px of free space round everything, so a path can run round the outside
const MIN_BORDER = 2 // px two cells must share to count as neighbours
const JOG = 30 // px of cost per jog sideways, so a path keeps few corners
const CROWD = 6 // px of cost per path already through a border, so paths spread over the channels
const PITCH = 4 // px between two upright runs that share a channel
const LEVEL_PITCH = 18 // px between two level runs that share a wide channel: a 14 px name fits between them

/**
 * Route every request round the rectangles and give each a path of level and upright segments, in page px.
 *
 * A path starts and ends exactly at its request's points. A request with no free cell beside its start or its end
 * gets the straight segment between them and is listed in `failed`. Requests are routed in id order, and each path
 * makes the borders it uses dearer for the next, so the result does not depend on the order of `requests`.
 */
export function routeChannels(obstacles: readonly Rect[], requests: readonly RouteRequest[]): { paths: Map<string, Point[]>; failed: string[] } {
  const boxes = obstacles.map((r) => ({ x1: r.x - CLEARANCE, x2: r.x + r.width + CLEARANCE, y1: r.y - CLEARANCE, y2: r.y + r.height + CLEARANCE }))
  const ends = requests.flatMap((q) => [q.from, q.to])
  const xs = [...boxes.flatMap((b) => [b.x1, b.x2]), ...ends.map((p) => p.x)]
  const ys0 = [...boxes.flatMap((b) => [b.y1, b.y2]), ...ends.map((p) => p.y)]
  const paths = new Map<string, Point[]>()
  if (requests.length === 0) return { paths, failed: [] }
  const left = Math.min(...xs) - MARGIN
  const right = Math.max(...xs) + MARGIN
  const ys = [...new Set([Math.min(...ys0) - MARGIN, Math.max(...ys0) + MARGIN, ...boxes.flatMap((b) => [b.y1, b.y2])])].sort((p, q) => p - q)

  const { cells, bandCells } = sweep(boxes, ys, left, right)
  const bandOf = (y: number) => {
    let lo = 0
    let hi = ys.length - 2
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1
      if (ys[mid] <= y) lo = mid
      else hi = mid - 1
    }
    return lo
  }
  const locate = (x: number, y: number) => bandCells[bandOf(y)]?.find((id) => cells[id].x1 <= x && x <= cells[id].x2)

  const crowd = new Map<Border, number>()
  const raw = new Map<string, { points: Point[]; runs: Run[] }>()
  const failed: string[] = []
  for (const q of [...requests].sort((p, r) => compare(p.id, r.id))) {
    const start = locate(q.from.x + CLEARANCE + 0.5, q.from.y)
    const goal = locate(q.to.x - CLEARANCE - 0.5, q.to.y)
    const chain = start === undefined || goal === undefined ? null : search(cells, start, goal, q.from, q.to, crowd)
    if (chain === null) {
      failed.push(q.id)
      raw.set(q.id, { points: [q.from, q.to], runs: [] })
      continue
    }
    for (const border of chain.borders) crowd.set(border, (crowd.get(border) ?? 0) + 1)
    raw.set(q.id, extract(cells, chain.cells, chain.borders, q.from, q.to))
  }
  for (const [id, points] of nudge(raw)) paths.set(id, points)
  return { paths, failed }
}

/** Cut the free space between `left` and `right` into cells, band by band down the sorted edges `ys`. */
function sweep(boxes: { x1: number; x2: number; y1: number; y2: number }[], ys: number[], left: number, right: number) {
  const cells: Cell[] = []
  const bandCells: number[][] = [] // per band, its cells in x order
  let open = new Map<string, number>() // "x1,x2" of a stretch -> the cell it continues
  for (let k = 0; k + 1 < ys.length; k++) {
    const [y1, y2] = [ys[k], ys[k + 1]]
    const blocked = boxes.filter((b) => b.y1 < y2 && b.y2 > y1).sort((p, q) => p.x1 - q.x1)
    const free: [number, number][] = []
    let x = left
    for (const b of blocked) {
      if (b.x1 > x) free.push([x, b.x1])
      x = Math.max(x, b.x2)
    }
    if (x < right) free.push([x, right])
    const next = new Map<string, number>()
    const row: number[] = []
    for (const [a, b] of free) {
      const key = `${a},${b}`
      let id = open.get(key)
      if (id === undefined) {
        id = cells.push({ x1: a, x2: b, y1, y2, borders: [] }) - 1
      } else {
        cells[id].y2 = y2
      }
      next.set(key, id)
      row.push(id)
    }
    // A cell that starts at this band's top meets each cell of the band above that ends there.
    const ending = (bandCells[k - 1] ?? []).filter((id) => cells[id].y2 === y1)
    for (const id of row) {
      if (cells[id].y1 !== y1) continue
      for (const above of ending) {
        const a = Math.max(cells[id].x1, cells[above].x1)
        const b = Math.min(cells[id].x2, cells[above].x2)
        if (b - a < MIN_BORDER) continue
        cells[id].borders.push({ cell: above, y: y1, a, b })
        cells[above].borders.push({ cell: id, y: y1, a, b })
      }
    }
    bandCells.push(row)
    open = next
  }
  return { cells, bandCells }
}

/** A* over the cells; the cost follows a point that keeps its x through a border while it can. */
function search(cells: Cell[], start: number, goal: number, from: Point, to: Point, crowd: Map<Border, number>) {
  const best = new Map<number, number>([[start, 0]])
  const prev = new Map<number, { cell: number; border: Border }>()
  const at = new Map<number, Point>([[start, from]])
  const heap = new Heap()
  heap.push(start, Math.abs(from.x - to.x) + Math.abs(from.y - to.y))
  const done = new Set<number>()
  while (heap.size > 0) {
    const cell = heap.pop()
    if (done.has(cell)) continue
    done.add(cell)
    if (cell === goal) break
    const p = at.get(cell)!
    for (const border of cells[cell].borders) {
      if (done.has(border.cell)) continue
      const x = Math.min(Math.max(p.x, border.a + 1), border.b - 1)
      const cost = best.get(cell)! + Math.abs(x - p.x) + Math.abs(border.y - p.y) + (x !== p.x ? JOG : 0) +
        CROWD * (crowd.get(border) ?? 0)
      if (cost >= (best.get(border.cell) ?? Infinity)) continue
      best.set(border.cell, cost)
      prev.set(border.cell, { cell, border })
      at.set(border.cell, { x, y: border.y })
      heap.push(border.cell, cost + Math.abs(x - to.x) + Math.abs(border.y - to.y))
    }
  }
  if (!done.has(goal)) return null
  const chain = [goal]
  const borders: Border[] = []
  for (let c = goal; c !== start; ) {
    const step = prev.get(c)!
    borders.unshift(step.border)
    c = step.cell
    chain.unshift(c)
  }
  return { cells: chain, borders }
}

/**
 * Turn a chain of cells into a path with few jogs: each run up or down keeps one x through as many borders as it can,
 * at the middle of the stretch they share; a jog sideways sits at the middle height of its cell.
 */
function extract(cells: Cell[], chain: number[], borders: Border[], from: Point, to: Point) {
  const points: Point[] = [from]
  const runs: Run[] = []
  let y = from.y
  for (let i = 0; ; ) {
    let lo = cells[chain[i]].x1 + 1
    let hi = cells[chain[i]].x2 - 1
    let j = i
    while (j < borders.length && Math.max(lo, borders[j].a + 1) <= Math.min(hi, borders[j].b - 1)) {
      lo = Math.max(lo, borders[j].a + 1)
      hi = Math.min(hi, borders[j].b - 1)
      j++
    }
    const x = (lo + hi) / 2
    const last = j === borders.length
    const nextY = last ? to.y : (cells[chain[j]].y1 + cells[chain[j]].y2) / 2
    points.push({ x, y }, { x, y: nextY })
    runs.push({ axis: 'x', at: x, lo, hi, from: y, to: nextY, index: points.length - 2 })
    if (i > 0) {
      const c = cells[chain[i]]
      const jog = points.length - 3 // the jog runs from the previous run's foot to this run's head
      runs.push({ axis: 'y', at: y, lo: c.y1 + 1, hi: c.y2 - 1, from: points[jog].x, to: x, index: jog })
    }
    y = nextY
    if (last) break
    i = j
  }
  points.push(to)
  return { points, runs }
}

/** Spread the runs that share a channel: runs at one x, or one y, whose spans overlap take separate tracks, closer in a narrow channel. */
function nudge(raw: Map<string, { points: Point[]; runs: Run[] }>): Map<string, Point[]> {
  const groups = new Map<string, { id: string; run: Run }[]>()
  for (const [id, r] of raw) {
    for (const run of r.runs) {
      const key = `${run.axis}${Math.round(run.at)}`
      groups.set(key, [...(groups.get(key) ?? []), { id, run }])
    }
  }
  const moved = new Map<string, Point[]>([...raw].map(([id, r]) => [id, r.points.map((p) => ({ ...p }))]))
  for (const members of groups.values()) {
    members.sort((p, q) => Math.min(p.run.from, p.run.to) - Math.min(q.run.from, q.run.to))
    const ends: number[] = [] // per track, where its last span ends
    const tracks = members.map(({ run }) => {
      const [s, e] = [Math.min(run.from, run.to), Math.max(run.from, run.to)]
      let t = ends.findIndex((end) => end < s - PITCH)
      if (t < 0) t = ends.push(e) - 1
      else ends[t] = e
      return t
    })
    const count = ends.length
    if (count < 2) continue
    const room = Math.min(...members.map(({ run }) => run.hi - run.lo))
    const pitch = Math.min(members[0].run.axis === 'y' ? LEVEL_PITCH : PITCH, room / (count - 1))
    members.forEach(({ id, run }, m) => {
      const offset = (tracks[m] - (count - 1) / 2) * pitch
      const pts = moved.get(id)!
      for (const p of [pts[run.index], pts[run.index + 1]]) {
        if (run.axis === 'x') p.x += offset
        else p.y += offset
      }
    })
  }
  return moved
}

/** Keep cell ids in a binary min-heap by priority. */
class Heap {
  private items: { id: number; key: number }[] = []

  get size() {
    return this.items.length
  }

  push(id: number, key: number) {
    const a = this.items
    a.push({ id, key })
    for (let i = a.length - 1; i > 0; ) {
      const up = (i - 1) >> 1
      if (a[up].key <= a[i].key) break
      ;[a[up], a[i]] = [a[i], a[up]]
      i = up
    }
  }

  pop(): number {
    const a = this.items
    const top = a[0].id
    const last = a.pop()!
    if (a.length > 0) {
      a[0] = last
      for (let i = 0; ; ) {
        const l = 2 * i + 1
        const r = l + 1
        let m = i
        if (l < a.length && a[l].key < a[m].key) m = l
        if (r < a.length && a[r].key < a[m].key) m = r
        if (m === i) break
        ;[a[m], a[i]] = [a[i], a[m]]
        i = m
      }
    }
    return top
  }
}
