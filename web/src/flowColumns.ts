/**
 * Place a tree of boxes in data-flow columns, so one added box moves few others and containers read left to right.
 *
 * A container, such as a frame of cards, holds boxes and other containers; an edge joins two boxes at any depth. A
 * container that holds no container goes to ELK's layered algorithm, on its own, while it holds 150 edges of its own
 * or fewer. Any other container is placed here, without ELK. Its children, the blocks, stand in columns ordered by
 * data flow, each column a top-aligned stack in input order. A block changes column only when a path between two
 * blocks appears or goes, or when the number of blocks of its rank changes. A block that grows pushes the blocks
 * right of its column and below it by the growth, and moves no other block.
 *
 * ELK does not place the containers: given edges whose ends lie deeper than a child, its layered run treats the
 * children as unconnected parts and packs them by size, so one grown container reorders the others. On the 300-node
 * fixture that moved 12% of the node boxes over 180 px for one node. ELK also does not place a large flat container:
 * one run over 300 cards with 1338 edges took 30 s in Node.
 */
import type { ELK, ElkNode } from 'elkjs/lib/elk-api'

const PAD = { top: 32, left: 12, bottom: 12, right: 12 } // px, inside every container; the top holds the group header
const NODE_GAP = 14 // px, between two boxes stacked in one column
const LAYER_GAP = 48 // px, between two columns
const ELK_MAX_EDGES = 150 // edges of its own; ELK took 30 s on one container of 300 boxes and 1338 edges

export const ELK_OPTIONS: Record<string, string> = {
  'elk.algorithm': 'layered',
  'elk.direction': 'RIGHT',
  'elk.hierarchyHandling': 'SEPARATE_CHILDREN',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
  'elk.padding': `[top=${PAD.top},left=${PAD.left},bottom=${PAD.bottom},right=${PAD.right}]`,
  'elk.spacing.nodeNode': String(NODE_GAP),
  'elk.layered.spacing.nodeNodeBetweenLayers': String(LAYER_GAP),
}

export type Box = { x: number; y: number; width: number; height: number } // px, relative to the parent

/** One box to place; a container holds the boxes whose `parent` names it, and the layout sets its size. */
export type FlowNode = { id: string; parent: string | null; width: number; height: number; container: boolean } // px
export type FlowEdge = { id: string; source: string; target: string }
/** The boxes to place, a parent before its children, and the edges between them. */
export type FlowInput = { nodes: FlowNode[]; edges: FlowEdge[] }

type Size = { width: number; height: number } // px
type Link = { id: string; source: string; target: string } // an edge, with each end lifted to a child of one container

const ROOT = 'root'

/** Place every box of the input and return its rectangle in px, relative to its parent. */
export async function layoutView(input: FlowInput, elk: ELK): Promise<Map<string, Box>> {
  const children = new Map<string, FlowNode[]>([[ROOT, []]]) // per container, in input order
  const parentOf = new Map<string, string>()
  for (const node of input.nodes) {
    const parent = node.parent ?? ROOT
    children.get(parent)!.push(node)
    parentOf.set(node.id, parent)
    if (node.container) children.set(node.id, [])
  }

  // Containers from the root down to the id itself.
  const chain = (id: string) => {
    const out = [id]
    for (let p = parentOf.get(id); p !== undefined; p = parentOf.get(p)) out.unshift(p)
    return out
  }
  // Each edge belongs to the deepest container that holds both ends, as a link between the two children that hold them.
  const links = new Map<string, Link[]>([...children.keys()].map((id) => [id, []]))
  for (const edge of input.edges) {
    const a = chain(edge.source)
    const b = chain(edge.target)
    let shared = 0
    while (shared < a.length && shared < b.length && a[shared] === b[shared]) shared++
    links.get(a[shared - 1])!.push({ id: edge.id, source: a[shared], target: b[shared] })
  }

  const boxes = new Map<string, Box>()
  const sizes = new Map<string, Size>() // of each container
  // A flat container goes to ELK: no container child, and few enough edges of its own for ELK to finish in time.
  const isFlat = (id: string) => children.get(id)!.every((n) => !n.container) && links.get(id)!.length <= ELK_MAX_EDGES

  // One ELK call lays out every flat container. The `fixed` algorithm on the wrapper leaves each one to its own layered run.
  const wrapper: ElkNode = {
    id: 'flat-containers',
    layoutOptions: { 'elk.algorithm': 'fixed' },
    children: [...children.keys()].filter(isFlat).map((id) => ({
      id,
      layoutOptions: ELK_OPTIONS,
      children: children.get(id)!.map((n) => ({ id: n.id, width: n.width, height: n.height })),
      edges: links.get(id)!.map((l) => ({ id: l.id, sources: [l.source], targets: [l.target] })),
    })),
  }
  for (const flat of (await elk.layout(wrapper)).children ?? []) {
    sizes.set(flat.id, { width: flat.width ?? 0, height: flat.height ?? 0 })
    for (const c of flat.children ?? []) boxes.set(c.id, { x: c.x ?? 0, y: c.y ?? 0, width: c.width ?? 0, height: c.height ?? 0 })
  }

  // A parent comes before its children in the input, so the reverse order sizes every container before its parent places it.
  const sizeOf = (n: FlowNode): Size => sizes.get(n.id) ?? { width: n.width, height: n.height }
  for (const id of [...children.keys()].filter((c) => !isFlat(c)).reverse()) {
    sizes.set(id, placeInColumns(children.get(id)!, links.get(id)!, sizeOf, boxes))
  }
  return boxes
}

/** Place the children of one container in data-flow columns, write their boxes, and return the container's size. */
function placeInColumns(blocks: FlowNode[], links: Link[], sizeOf: (n: FlowNode) => Size, boxes: Map<string, Box>): Size {
  const next = new Map(blocks.map((b) => [b.id, new Set<string>()])) // block to the blocks it sends data to
  for (const { source, target } of links) next.get(source)!.add(target)

  const rank = flowRanks(blocks.map((b) => b.id), next)
  const bands: FlowNode[][] = [] // blocks of equal rank, in input order
  for (const b of blocks) (bands[rank.get(b.id)!] ??= []).push(b)
  const columns = dealBands(bands)

  let x = PAD.left
  let bottom = PAD.top
  columns.forEach((stack, c) => {
    if (c > 0) x += LAYER_GAP
    let y = PAD.top
    for (const b of stack) {
      boxes.set(b.id, { x, y, ...sizeOf(b) })
      y += sizeOf(b).height + NODE_GAP
    }
    bottom = Math.max(bottom, y - NODE_GAP)
    x += Math.max(...stack.map((b) => sizeOf(b).width))
  })
  return { width: x + PAD.right, height: bottom + PAD.bottom }
}

/**
 * Rank each block by data flow: 0 for a block that nothing feeds, else one more than the highest rank that feeds it.
 *
 * Blocks that feed each other in a loop have no flow order, so they share one rank. The rank
 * depends only on which paths exist, never on how many edges form them or on any size.
 */
function flowRanks(ids: string[], next: Map<string, Set<string>>): Map<string, number> {
  // Tarjan's strongly connected components. The recursion goes as deep as the longest path between blocks of one container.
  const index = new Map<string, number>()
  const low = new Map<string, number>()
  const loopOf = new Map<string, number>()
  const loops: string[][] = []
  const open: string[] = []
  const visit = (v: string) => {
    index.set(v, index.size)
    low.set(v, index.get(v)!)
    open.push(v)
    for (const w of next.get(v)!) {
      if (!index.has(w)) {
        visit(w)
        low.set(v, Math.min(low.get(v)!, low.get(w)!))
      } else if (!loopOf.has(w)) {
        low.set(v, Math.min(low.get(v)!, index.get(w)!))
      }
    }
    if (low.get(v) !== index.get(v)) return
    const members: string[] = []
    for (let w = ''; w !== v; ) {
      w = open.pop()!
      loopOf.set(w, loops.length)
      members.push(w)
    }
    loops.push(members)
  }
  for (const id of ids) if (!index.has(id)) visit(id)

  // Tarjan closes a loop only after every loop it feeds, so the reverse order runs from sources to sinks.
  const rank = loops.map(() => 0)
  for (let c = loops.length - 1; c >= 0; c--) {
    for (const v of loops[c]) {
      for (const w of next.get(v)!) {
        const d = loopOf.get(w)!
        if (d !== c) rank[d] = Math.max(rank[d], rank[c] + 1)
      }
    }
  }
  return new Map(ids.map((id) => [id, rank[loopOf.get(id)!]]))
}

/**
 * Deal each band into columns, left to right: a band of n blocks gets round(sqrt(n / 2)) columns, and block i goes to column i mod that count.
 *
 * Boxes are wider than tall, so about twice as many rows as columns keeps a big band from
 * becoming one long stack. The count depends only on n, so a size change never moves a block to
 * another column, and a new block joins the foot of one column.
 */
function dealBands(bands: FlowNode[][]): FlowNode[][] {
  return bands.flatMap((band) => {
    const columns: FlowNode[][] = Array.from({ length: Math.max(1, Math.round(Math.sqrt(band.length / 2))) }, () => [])
    band.forEach((block, i) => columns[i % columns.length].push(block))
    return columns
  })
}
