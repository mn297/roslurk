/**
 * Place the frames, cards, boxes and quiet lists of a card view, and route each line from the writer's row to the reader's.
 *
 * A view of at most 150 lines goes to ELK in one layered pass over the whole view: frames are compound nodes, each
 * row with a line is a port fixed on its card's edge, and ELK routes the lines at right angles with room for their
 * names. A larger view goes to `layoutView`, which places frames in data-flow columns; each line then runs straight
 * from row to row, with no name. One pass at 200 nodes and 1154 lines took 23 s in Node, so the large path must not
 * reach it.
 */
import type { ELK, ElkExtendedEdge, ElkNode } from 'elkjs/lib/elk-api'
import { frameHeaderWidth, nameLines, rowCentres } from './cardGeometry'
import type { CardView } from './cards'
import { LAYERED_OPTIONS, frameOptions, middlePort, nameLabel, rectOf, routeOf, sidePort, spacingOptions } from './elkGlue'
import { type FlowInput, layoutView } from './flowColumns'
import type { Settings } from './settings'

export type Rect = { x: number; y: number; width: number; height: number } // px
export type Point = { x: number; y: number } // px, page coordinates
export type Route = { points: Point[]; label: Rect | null } // from the writer's end to the reader's; label in page coordinates
export type CardLayout = {
  rects: Map<string, Rect> // frame, card, box and quiet list ids, each relative to the frame around it
  routes: Map<string, Route> // line ids
}
type Density = Settings['density']

const ONE_PASS_MAX_LINES = 150 // one pass took 258 ms at 146 lines and 881 ms at 359 in Node
const NAME_ROOM = 12 // px a level run needs beyond a name's width to carry it

/** Find where a name of this width sits on a route: the middle of its longest level run, if the name fits on that run. */
export function fitPlace(points: readonly Point[], width: number): Point | null {
  let best: { at: Point; length: number } | null = null
  for (let i = 1; i < points.length; i++) {
    const [a, b] = [points[i - 1], points[i]]
    const length = Math.abs(b.x - a.x)
    if (a.y !== b.y || length < width + NAME_ROOM || (best && best.length >= length)) continue
    best = { at: { x: (a.x + b.x) / 2, y: a.y }, length }
  }
  return best?.at ?? null
}

const parentOf = (view: CardView) =>
  new Map<string, string | null>([
    ...view.frames.map((f) => [f.id, f.parent] as const),
    ...[...view.cards, ...view.boxes, ...view.quiet].map((e) => [e.id, e.frame] as const),
  ])

/**
 * Turn a layout's rectangles, each relative to the frame around it, into page rectangles in px.
 *
 * An id with no rectangle gets none, and what it holds sits relative to the next frame out that has one.
 */
export function pageRects(view: CardView, layout: Pick<CardLayout, 'rects'>): Map<string, Rect> {
  const parent = parentOf(view)
  const origins = new Map<string, Point>()
  const origin = (id: string | null): Point => {
    if (id === null) return { x: 0, y: 0 }
    const known = origins.get(id)
    if (known) return known
    const rect = layout.rects.get(id)
    const up = origin(parent.get(id) ?? null)
    const at = rect ? { x: up.x + rect.x, y: up.y + rect.y } : up
    origins.set(id, at)
    return at
  }
  const page = new Map<string, Rect>()
  for (const id of parent.keys()) {
    const rect = layout.rects.get(id)
    if (rect !== undefined) page.set(id, { ...rect, ...origin(id) })
  }
  return page
}

/** Give the page rectangle in px that holds every frame, card, box, quiet list, line and line name of a layout. */
export function layoutBounds(view: CardView, layout: CardLayout): Rect {
  const boxes: Rect[] = []
  for (const [id, parent] of parentOf(view)) {
    const rect = layout.rects.get(id)
    if (parent === null && rect !== undefined) boxes.push(rect) // A child lies inside its frame, so the roots suffice.
  }
  for (const route of layout.routes.values()) {
    for (const p of route.points) boxes.push({ ...p, width: 0, height: 0 })
    if (route.label !== null) boxes.push(route.label)
  }
  if (boxes.length === 0) return { x: 0, y: 0, width: 0, height: 0 }
  const x = Math.min(...boxes.map((b) => b.x))
  const y = Math.min(...boxes.map((b) => b.y))
  const right = Math.max(...boxes.map((b) => b.x + b.width))
  const bottom = Math.max(...boxes.map((b) => b.y + b.height))
  return { x, y, width: right - x, height: bottom - y }
}

/** Lay out a card view in px: one rectangle per frame, card, box and quiet list, and one route per line. */
export async function layoutCards(view: CardView, elk: ELK, density: Density): Promise<CardLayout> {
  return view.lines.length <= ONE_PASS_MAX_LINES ? onePass(view, elk, density) : flowColumns(view, elk, density)
}

async function onePass(view: CardView, elk: ELK, density: Density): Promise<CardLayout> {
  const spacing = spacingOptions(density)
  // Lines that start or end on a box, or on a card row with no port, use a port at the middle of that edge.
  const middles = new Map<string, Set<'in' | 'out'>>()
  for (const line of view.lines) {
    if (line.sourcePort === null) middles.set(line.source, (middles.get(line.source) ?? new Set()).add('out'))
    if (line.targetPort === null) middles.set(line.target, (middles.get(line.target) ?? new Set()).add('in'))
  }
  const middlePorts = (id: string, width: number, height: number) =>
    [...(middles.get(id) ?? [])].map((side) => sidePort(middlePort(id, side), side, { x: side === 'in' ? 0 : width, y: height / 2 }))

  const nodes = new Map<string, ElkNode>()
  const root: ElkNode = {
    id: 'root',
    layoutOptions: {
      ...LAYERED_OPTIONS,
      'elk.hierarchyHandling': 'INCLUDE_CHILDREN',
      'elk.json.edgeCoords': 'ROOT', // routes and labels come back in page coordinates
      ...spacing,
    },
    children: [],
    edges: [],
  }
  const add = (node: ElkNode, parent: string | null) => {
    nodes.set(node.id, node)
    ;(parent === null ? root : nodes.get(parent)!).children!.push(node)
  }
  // Frames come before what they hold, so each parent exists when its children arrive.
  for (const f of view.frames) add({ id: f.id, layoutOptions: { ...frameOptions(f), ...spacing }, children: [] }, f.parent)
  for (const card of view.cards) {
    const centres = rowCentres(card, density)
    const rowPorts = card.rows.flatMap((row, i) =>
      row.port === null ? [] : [sidePort(row.port, row.side, { x: row.side === 'in' ? 0 : card.width, y: centres[i] })])
    add({
      id: card.id, width: card.width, height: card.height, layoutOptions: { 'elk.portConstraints': 'FIXED_POS' },
      ports: [...rowPorts, ...middlePorts(card.id, card.width, card.height)],
    }, card.frame)
  }
  for (const box of view.boxes) {
    add({
      id: box.id, width: box.width, height: box.height, layoutOptions: { 'elk.portConstraints': 'FIXED_POS' },
      ports: middlePorts(box.id, box.width, box.height),
    }, box.frame)
  }
  for (const list of view.quiet) add({ id: list.id, width: list.width, height: list.height }, list.frame)
  for (const line of view.lines) {
    const edge: ElkExtendedEdge = {
      id: line.id,
      sources: [line.sourcePort ?? middlePort(line.source, 'out')],
      targets: [line.targetPort ?? middlePort(line.target, 'in')],
    }
    if (line.name === 'room') edge.labels = [nameLabel(line)]
    root.edges!.push(edge)
  }

  const out = await elk.layout(root)
  const rects = new Map<string, Rect>()
  const visit = (node: ElkNode) => {
    for (const child of node.children ?? []) {
      rects.set(child.id, rectOf(child))
      visit(child)
    }
  }
  visit(out)
  const routes = new Map<string, Route>()
  for (const edge of out.edges ?? []) routes.set(edge.id, routeOf(edge))
  return { rects, routes }
}

/** Give the flow-column layout a card view: each frame a container; each card, box and quiet list a box; each line an edge. */
export function flowInput(view: CardView): FlowInput {
  return {
    nodes: [
      ...view.frames.map((f) => ({ id: f.id, parent: f.parent, width: 0, height: 0, container: true })),
      ...[...view.cards, ...view.boxes, ...view.quiet].map((e) => ({ id: e.id, parent: e.frame, width: e.width, height: e.height, container: false })),
    ],
    edges: view.lines.map((l) => ({ id: l.id, source: l.source, target: l.target })),
  }
}

async function flowColumns(view: CardView, elk: ELK, density: Density): Promise<CardLayout> {
  const rects = await layoutView(flowInput(view), elk)
  const page = pageRects(view, { rects })
  const cards = new Map(view.cards.map((c) => [c.id, c]))
  const end = (id: string, port: string | null, side: 'in' | 'out'): Point => {
    const at = page.get(id)!
    const x = side === 'out' ? at.x + at.width : at.x
    const card = cards.get(id)
    if (port === null || card === undefined) return { x, y: at.y + at.height / 2 }
    return { x, y: at.y + rowCentres(card, density)[card.rows.findIndex((row) => row.port === port)] }
  }
  const routes = new Map<string, Route>(view.lines.map((l) => [
    l.id, { points: [end(l.source, l.sourcePort, 'out'), end(l.target, l.targetPort, 'in')], label: null },
  ]))
  return { rects, routes }
}

/** Fingerprint what the layout reads: density, layout rule, ids, frames with their header widths, sizes, ports in row order, and each line's ends and name. */
export function cardLayoutKey(view: CardView, density: Density, layout: Settings['layout'] = 'flow'): string {
  return JSON.stringify([
    density,
    layout,
    view.frames.map((f) => [f.id, f.parent, frameHeaderWidth(f)]),
    view.cards.map((c) => [c.id, c.frame, c.width, c.height, c.sub === null, c.rows.map((row) => row.port ?? row.side)]),
    [...view.boxes, ...view.quiet].map((e) => [e.id, e.frame, e.width, e.height]),
    view.lines.map((l) => [l.id, l.sourcePort, l.targetPort, l.name === 'room' ? nameLines(l) : null]),
  ])
}
