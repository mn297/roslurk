/**
 * Lay out a card view as tiles packed to the window's shape, like prints on a contact sheet, with lines routed in the gaps.
 *
 * A tile is an open frame that holds no open frame, or a card, box or quiet list that sits in no such frame. ELK lays
 * out each frame tile alone, in one layered pass, and gives the frame one port on its own edge for each row whose
 * line leaves the tile. ELK `rectpacking` packs the tiles, and a frame that holds frames packs its own tiles first.
 * `routeChannels` routes each line between tiles from port to port through the gaps. The result has the shape of
 * `layoutCards`, so the page draws either one. Packing ignores data flow: about half the lines between tiles run
 * from right to left and loop round (measured on the live system and on the 300-node fixture).
 */
import type { ELK, ElkExtendedEdge, ElkNode, ElkPort } from 'elkjs/lib/elk-api'
import { FRAME_HEADER_PX, nameLines, nameSize, rowCentres } from './cardGeometry'
import { type CardLayout, type Point, type Rect, type Route, layoutCards, pageRects } from './cardLayout'
import type { CardView, Frame, Line } from './cards'
import { type RouteRequest, routeChannels } from './channelRouter'
import { LAYERED_OPTIONS, frameOptions, middlePort, nameLabel, rectOf, routeOf, sidePort, spacingOptions } from './elkGlue'
import type { Settings } from './settings'
import { compare } from './text'

/** The ms each stage of one `layoutTiles` run took, filled in when the caller passes one. */
export type TileTiming = { tiles: number; packing: number; routing: number }

type Density = Settings['density']
type Side = 'in' | 'out'
type Element = { id: string; frame: string | null; width: number; height: number }
type Tile = {
  id: string // the frame id, or the id of the one element
  parent: string | null // the open frame that holds the tile
  width: number // px
  height: number
  rects: Map<string, Rect> // the elements inside a frame tile, relative to the tile
  inner: Map<string, Route> // the lines with both ends in the tile, relative to the tile
  legs: Map<string, Point[]> // per row end: from the row to the tile's port, or from the port to the row; relative
  ports: Map<string, Point> // per row end: the port on the tile's edge, relative to the tile
}

const WINDOW_RATIO = 1568 / 968 // the canvas of a 1600 x 1000 browser
const TILE_GAP = 64 // px between packed tiles: four level runs 18 px apart, each with room for its 14 px name
const NAME_MARGIN = 6 // px a name keeps from each end of the level run it sits on
const NAME_STEP = 8 // px between two places a name tries along its run
const GRID_PX = 64 // px, the cell of the index that finds what lies under a name

/** Name the row end of a line: the row's port, or the middle of its card's or box's edge when it has no row. */
const endKey = (line: Line, side: Side) =>
  side === 'out' ? (line.sourcePort ?? middlePort(line.source, 'out')) : (line.targetPort ?? middlePort(line.target, 'in'))

/** Lay out a card view by the page's `layout` setting: packed tiles for `tiles`, else `layoutCards`. */
export function layoutFor(view: CardView, settings: Pick<Settings, 'layout' | 'density'>, elk: ELK): Promise<CardLayout> {
  return settings.layout === 'tiles' ? layoutTiles(view, elk, settings.density) : layoutCards(view, elk, settings.density)
}

/** Lay out a card view as packed tiles: one rectangle per frame, card, box and quiet list, and one route per line. */
export async function layoutTiles(view: CardView, elk: ELK, density: Density, timing?: TileTiming): Promise<CardLayout> {
  const t0 = performance.now()
  const cut = cutTiles(view)
  const tiles = await layoutEachTile(view, cut, elk, density)
  const t1 = performance.now()
  const packed = await packTiles(cut, tiles, elk)
  const t2 = performance.now()
  const layout = joinRoutes(view, cut, tiles, packed)
  if (timing) Object.assign(timing, { tiles: t1 - t0, packing: t2 - t1, routing: performance.now() - t2 })
  return layout
}

type Cut = ReturnType<typeof cutTiles>

/** Map each element to its tile, and give each tile and container its parent and its place in view order. */
function cutTiles(view: CardView) {
  const holdsFrame = new Set(view.frames.flatMap((f) => (f.parent === null ? [] : [f.parent])))
  const frames = new Map(view.frames.map((f) => [f.id, f]))
  const elements: Element[] = [...view.cards, ...view.boxes, ...view.quiet]
  const tileOf = new Map<string, string>()
  const parentOf = new Map<string, string | null>() // tiles and containers
  const rank = new Map<string, number>() // the index of the first element inside
  for (const f of view.frames) parentOf.set(f.id, f.parent) // a container, or a frame tile that may hold nothing
  elements.forEach((e, i) => {
    const inFrameTile = e.frame !== null && !holdsFrame.has(e.frame)
    const tile = inFrameTile ? e.frame! : e.id
    tileOf.set(e.id, tile)
    if (!inFrameTile) parentOf.set(e.id, e.frame)
    for (let id: string | null = tile; id !== null; id = parentOf.get(id) ?? null) {
      if (!rank.has(id)) rank.set(id, i)
    }
  })
  const byRank = (a: string, b: string) => (rank.get(a) ?? Infinity) - (rank.get(b) ?? Infinity)
  const children = new Map<string | null, string[]>()
  for (const [id, parent] of parentOf) children.set(parent, [...(children.get(parent) ?? []), id])
  for (const list of children.values()) list.sort(byRank)
  return { holdsFrame, frames, elements: new Map(elements.map((e) => [e.id, e])), tileOf, parentOf, children }
}

/** Lay out every frame tile in one ELK call, each under a `fixed` wrapper at the origin; a lone element is its own tile. */
async function layoutEachTile(view: CardView, cut: Cut, elk: ELK, density: Density): Promise<Map<string, Tile>> {
  const cards = new Map(view.cards.map((c) => [c.id, c]))
  const endPoint = (id: string, key: string, side: Side): Point => {
    const e = cut.elements.get(id)!
    const card = cards.get(id)
    const i = card ? card.rows.findIndex((row) => row.port === key) : -1
    return { x: side === 'out' ? e.width : 0, y: i >= 0 ? rowCentres(card!, density)[i] : e.height / 2 }
  }
  // Sort each line into the tile it stays inside, or into the row ends it leaves its two tiles by.
  const inside = new Map<string, Line[]>()
  const leaving = new Map<string, Map<string, { element: string; side: Side }>>()
  for (const line of view.lines) {
    const [a, b] = [cut.tileOf.get(line.source)!, cut.tileOf.get(line.target)!]
    if (a === b) {
      inside.set(a, [...(inside.get(a) ?? []), line])
      continue
    }
    for (const [tile, element, side] of [[a, line.source, 'out'], [b, line.target, 'in']] as const) {
      if (!leaving.has(tile)) leaving.set(tile, new Map())
      leaving.get(tile)!.set(endKey(line, side), { element, side })
    }
  }

  const tiles = new Map<string, Tile>()
  const wrapper: ElkNode = { id: 'wrapper', layoutOptions: { 'elk.algorithm': 'fixed', 'elk.json.edgeCoords': 'ROOT' }, children: [] }
  for (const id of cut.parentOf.keys()) {
    if (cut.holdsFrame.has(id)) continue
    const ends = leaving.get(id) ?? new Map<string, { element: string; side: Side }>()
    const frame = cut.frames.get(id)
    if (frame === undefined) {
      const e = cut.elements.get(id)!
      const ports = new Map([...ends].map(([key, end]) => [key, endPoint(id, key, end.side)]))
      tiles.set(id, { id, parent: cut.parentOf.get(id)!, width: e.width, height: e.height, rects: new Map(), inner: new Map(), legs: new Map(), ports })
      continue
    }
    wrapper.children!.push(frameGraph(view, frame, inside.get(id) ?? [], ends, endPoint, density))
  }
  if (wrapper.children!.length === 0) return tiles

  const out = await elk.layout(wrapper)
  for (const node of out.children ?? []) {
    const rects = new Map<string, Rect>()
    for (const c of node.children ?? []) rects.set(c.id, rectOf(c))
    const inner = new Map<string, Route>()
    const legs = new Map<string, Point[]>()
    for (const edge of node.edges ?? []) {
      const route = routeOf(edge)
      if (edge.id.startsWith('leg:')) legs.set(edge.id.slice('leg:'.length), route.points)
      else inner.set(edge.id, route)
    }
    const ports = new Map<string, Point>()
    for (const p of node.ports ?? []) ports.set(p.id.slice(p.id.indexOf('|') + 1), { x: p.x ?? 0, y: p.y ?? 0 })
    tiles.set(node.id, { id: node.id, parent: cut.parentOf.get(node.id)!, width: node.width ?? 0, height: node.height ?? 0, rects, inner, legs, ports })
  }
  return tiles
}

/**
 * Build the ELK graph of one frame tile: its elements with fixed ports, its own lines with their names, and per row
 * that a line leaves by, a port on the frame's edge with a leg to it.
 */
function frameGraph(
  view: CardView, frame: Frame, lines: Line[], ends: Map<string, { element: string; side: Side }>,
  endPoint: (id: string, key: string, side: Side) => Point, density: Density,
): ElkNode {
  const used = new Map<string, Map<string, Side>>() // element id -> its row ends with a line
  const use = (element: string, key: string, side: Side) => used.set(element, (used.get(element) ?? new Map()).set(key, side))
  for (const l of lines) {
    use(l.source, endKey(l, 'out'), 'out')
    use(l.target, endKey(l, 'in'), 'in')
  }
  for (const [key, end] of ends) use(end.element, key, end.side)

  const members = [...view.cards, ...view.boxes, ...view.quiet].filter((e) => e.frame === frame.id)
  const children: ElkNode[] = members.map((e) => ({
    id: e.id, width: e.width, height: e.height, layoutOptions: { 'elk.portConstraints': 'FIXED_POS' },
    ports: [...(used.get(e.id) ?? [])].map(([key, side]) => sidePort(key, side, endPoint(e.id, key, side))),
  }))
  const edges: ElkExtendedEdge[] = lines.map((l) => {
    const edge: ElkExtendedEdge = { id: l.id, sources: [endKey(l, 'out')], targets: [endKey(l, 'in')] }
    if (l.name === 'room') edge.labels = [nameLabel(l)]
    return edge
  })
  const tilePorts: ElkPort[] = []
  for (const [key, end] of ends) {
    // The frame's port carries the row end's key after its side, so the result maps back to the row.
    const id = `${end.side}|${key}`
    tilePorts.push(sidePort(id, end.side))
    edges.push({ id: `leg:${key}`, sources: [end.side === 'out' ? key : id], targets: [end.side === 'out' ? id : key] })
  }
  return {
    id: frame.id,
    layoutOptions: { ...LAYERED_OPTIONS, 'elk.portConstraints': 'FIXED_SIDE', ...frameOptions(frame), ...spacingOptions(density) },
    ports: tilePorts,
    children,
    edges,
  }
}

/** Pack the tiles in one ELK `rectpacking` call; return each tile's and container's rectangle relative to its parent. */
async function packTiles(cut: Cut, tiles: Map<string, Tile>, elk: ELK): Promise<Map<string, Rect>> {
  const pack = { 'elk.algorithm': 'rectpacking', 'elk.aspectRatio': String(WINDOW_RATIO), 'elk.spacing.nodeNode': String(TILE_GAP) }
  const node = (id: string): ElkNode => {
    const tile = tiles.get(id)
    if (tile) return { id, width: tile.width, height: tile.height }
    const frame = cut.frames.get(id)!
    return {
      id,
      layoutOptions: { ...pack, ...frameOptions(frame) },
      children: (cut.children.get(id) ?? []).map(node),
    }
  }
  const root: ElkNode = {
    id: 'root',
    layoutOptions: { ...pack, 'elk.padding': `[top=${TILE_GAP},left=${TILE_GAP},bottom=${TILE_GAP},right=${TILE_GAP}]` },
    children: (cut.children.get(null) ?? []).map(node),
  }
  const out = await elk.layout(root)
  const rects = new Map<string, Rect>()
  const visit = (n: ElkNode) => {
    for (const c of n.children ?? []) {
      rects.set(c.id, rectOf(c))
      if (!tiles.has(c.id)) visit(c)
    }
  }
  visit(out)
  return rects
}

/** Place every rectangle and route every line: ELK's routes inside tiles, the router's paths between them. */
function joinRoutes(view: CardView, cut: Cut, tiles: Map<string, Tile>, packed: Map<string, Rect>): CardLayout {
  const rects = new Map<string, Rect>(packed)
  for (const tile of tiles.values()) for (const [id, r] of tile.rects) rects.set(id, r)
  const page = pageRects(view, { rects })
  const origin = (id: string): Point => {
    const { x, y } = page.get(id)!
    return { x, y }
  }
  const shift = (p: Point, o: Point) => ({ x: p.x + o.x, y: p.y + o.y })

  const routes = new Map<string, Route>()
  for (const tile of tiles.values()) {
    const o = origin(tile.id)
    for (const [id, r] of tile.inner) {
      routes.set(id, { points: r.points.map((p) => shift(p, o)), label: r.label ? { ...r.label, ...shift(r.label, o) } : null })
    }
  }

  const between = view.lines.filter((l) => cut.tileOf.get(l.source) !== cut.tileOf.get(l.target))
  const portAt = (line: Line, side: Side) => {
    const tile = tiles.get(cut.tileOf.get(side === 'out' ? line.source : line.target)!)!
    return shift(tile.ports.get(endKey(line, side))!, origin(tile.id))
  }
  const requests: RouteRequest[] = between.map((l) => ({ id: l.id, from: portAt(l, 'out'), to: portAt(l, 'in') }))
  const obstacles = [...tiles.values()].map((t) => ({ ...origin(t.id), width: t.width, height: t.height }))
  const { paths } = routeChannels(obstacles, requests)
  for (const line of between) {
    const leg = (side: Side) => {
      const tile = tiles.get(cut.tileOf.get(side === 'out' ? line.source : line.target)!)!
      return (tile.legs.get(endKey(line, side)) ?? []).map((p) => shift(p, origin(tile.id)))
    }
    const raw = [...leg('out'), ...paths.get(line.id)!, ...leg('in')]
    routes.set(line.id, { points: raw.filter((p, i) => i === 0 || Math.hypot(p.x - raw[i - 1].x, p.y - raw[i - 1].y) > 0.01), label: null })
  }

  // Elements and frame headers in page px: a name between tiles must cover none of them.
  const blocks = [...cut.elements.keys()].map((id) => page.get(id)!)
  const headers = view.frames.map((f) => ({ ...page.get(f.id)!, height: FRAME_HEADER_PX }))
  placeNames(between.filter((l) => l.name === 'room'), routes, [...blocks, ...headers])
  return { rects, routes }
}

/**
 * Give each line between tiles its name on a level run of its route, at the first place that covers no other line,
 * no other name and no block; a line with no such place keeps no name on the line, and its rows still show it.
 *
 * Places are tried from the middle of the longest run outward, then on shorter runs. Lines go in id order, and each
 * name placed blocks the next, so two names never meet.
 */
function placeNames(lines: Line[], routes: Map<string, Route>, blocks: Rect[]) {
  const index = new Grid()
  for (const [id, route] of routes) {
    route.points.forEach((p, i) => {
      if (i > 0) index.add({ owner: id, ...box(route.points[i - 1], p) })
    })
    if (route.label) index.add({ owner: id, ...route.label })
  }
  for (const b of blocks) index.add({ owner: '', ...b })
  for (const line of [...lines].sort((a, b) => compare(a.id, b.id))) {
    const route = routes.get(line.id)!
    const size = nameSize(nameLines(line))
    const runs = route.points
      .slice(1)
      .map((p, i) => ({ a: route.points[i], b: p }))
      .filter(({ a, b }) => a.y === b.y && Math.abs(b.x - a.x) >= size.width + 2 * NAME_MARGIN)
      .sort((r, q) => Math.abs(q.b.x - q.a.x) - Math.abs(r.b.x - r.a.x))
    for (const { a, b } of runs) {
      const lo = Math.min(a.x, b.x) + NAME_MARGIN + size.width / 2
      const hi = Math.max(a.x, b.x) - NAME_MARGIN - size.width / 2
      const mid = (lo + hi) / 2
      let placed: Rect | null = null
      for (let k = 0; placed === null && mid - k * NAME_STEP >= lo - 1e-9; k++) {
        for (const cx of k === 0 ? [mid] : [mid - k * NAME_STEP, mid + k * NAME_STEP]) {
          const plate = { x: cx - size.width / 2, y: a.y - size.height / 2, ...size }
          if (cx >= lo - 1e-9 && cx <= hi + 1e-9 && index.clear(plate, line.id)) {
            placed = plate
            break
          }
        }
      }
      if (placed === null) continue
      route.label = placed
      index.add({ owner: line.id, ...placed })
      break
    }
  }
}

const box = (p: Point, q: Point): Rect => ({ x: Math.min(p.x, q.x), y: Math.min(p.y, q.y), width: Math.abs(q.x - p.x), height: Math.abs(q.y - p.y) })

/** Hold rectangles and line segments in square buckets, to find what lies under a name. */
class Grid {
  private cells = new Map<string, (Rect & { owner: string })[]>()

  private keys(r: Rect): string[] {
    const out: string[] = []
    for (let i = Math.floor(r.x / GRID_PX); i <= Math.floor((r.x + r.width) / GRID_PX); i++) {
      for (let j = Math.floor(r.y / GRID_PX); j <= Math.floor((r.y + r.height) / GRID_PX); j++) out.push(`${i},${j}`)
    }
    return out
  }

  add(item: Rect & { owner: string }) {
    for (const k of this.keys(item)) {
      const cell = this.cells.get(k)
      if (cell) cell.push(item)
      else this.cells.set(k, [item])
    }
  }

  /** Tell whether nothing but `owner`'s own items reaches into the inside of `r`. */
  clear(r: Rect, owner: string): boolean {
    for (const k of this.keys(r)) {
      for (const it of this.cells.get(k) ?? []) {
        if (it.owner === owner) continue
        // Strict bounds: a level or upright segment, which has no height or no width, counts only inside r, not on its edge.
        if (it.x < r.x + r.width && r.x < it.x + it.width && it.y < r.y + r.height && r.y < it.y + it.height) return false
      }
    }
    return true
  }
}
