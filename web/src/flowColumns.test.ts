import ELK from 'elkjs/lib/elk.bundled.js'
import type { ELK as ElkApi, ElkNode } from 'elkjs/lib/elk-api'
import { expect, test } from 'vitest'
import { flowInput, pageRects } from './cardLayout'
import { ColourRegistry } from './cards'
import { type FlowInput, layoutView } from './flowColumns'
import { parseId } from './ids'
import { OrderRegistry } from './order'
import { build, loadSnapshot, withOneMoreNode } from './testFixtures'

const elk = new ELK()
const small = loadSnapshot('snapshot_small.json')
const big = loadSnapshot('snapshot_300.json')
// Open namespace frames nest by namespace, so the input holds containers inside containers.
const byNamespace = { frameBy: 'namespace' } as const

test('W13 every view node gets a box inside its parent', async () => {
  const view = build(byNamespace, small)
  const input = flowInput(view)
  const boxes = await layoutView(input, elk)
  expect([...boxes.keys()].sort()).toEqual(input.nodes.map((n) => n.id).sort())
  const abs = pageRects(view, { rects: boxes })
  for (const node of input.nodes) {
    const box = abs.get(node.id)!
    expect(box.width).toBeGreaterThan(0)
    if (!node.parent) continue
    const p = abs.get(node.parent)!
    expect(box.x).toBeGreaterThanOrEqual(p.x)
    expect(box.y).toBeGreaterThanOrEqual(p.y)
    expect(box.x + box.width).toBeLessThanOrEqual(p.x + p.width)
    expect(box.y + box.height).toBeLessThanOrEqual(p.y + p.height)
  }
})

/** Build a flat input of a chain of boxes, `edges` edges long, all at the root. */
function chain(edges: number): FlowInput {
  const nodes = Array.from({ length: edges + 1 }, (_, i) => ({ id: `node:/n${i}`, parent: null, width: 120, height: 32, container: false }))
  const links = nodes.slice(1).map((n, i) => ({ id: `edge:topic:/t${i}:${nodes[i].id}>${n.id}`, source: nodes[i].id, target: n.id }))
  return { nodes, edges: links }
}

test('W13 a container of nodes with more than 150 edges of its own skips ELK and still boxes every node', async () => {
  const sent: string[] = []
  const spy = { layout: (graph: ElkNode) => { sent.push(...(graph.children ?? []).map((c) => c.id)); return elk.layout(graph) } } as unknown as ElkApi
  for (const [edges, viaElk] of [[150, true], [151, false]] as const) {
    sent.length = 0
    const view = chain(edges)
    const boxes = await layoutView(view, spy)
    expect(sent.includes('root')).toBe(viaElk)
    expect([...boxes.keys()].sort()).toEqual(view.nodes.map((n) => n.id).sort())
    for (const box of boxes.values()) expect(box.width).toBe(120)
  }
})

test('W14 one added node moves fewer than 10% of node boxes by more than 180 px', async () => {
  const order = new OrderRegistry()
  const colours = new ColourRegistry()
  const before = build(byNamespace, big, { order, colours })
  const after = build(byNamespace, withOneMoreNode(big), { order, colours })
  const a = pageRects(before, { rects: await layoutView(flowInput(before), elk) })
  const b = pageRects(after, { rects: await layoutView(flowInput(after), elk) })
  const ids = before.cards.filter((c) => parseId(c.id).kind === 'node-card').map((c) => c.id)
  const moved = ids.filter((id) => Math.hypot(b.get(id)!.x - a.get(id)!.x, b.get(id)!.y - a.get(id)!.y) > 180)
  const share = moved.length / ids.length
  console.log(`W14: ${moved.length} of ${ids.length} node boxes moved more than 180 px (${(share * 100).toFixed(1)}%)`)
  expect(share).toBeLessThan(0.1)
}, 120_000)
