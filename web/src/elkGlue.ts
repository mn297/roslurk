/**
 * The ELK glue that both card layouts share: the layered and frame options, the ports, and the readers that turn
 * ELK's answer into rectangles and routes.
 *
 * `layoutCards` runs one layered pass over a small view and `layoutTiles` one per frame tile; both build their graphs
 * with these options and read the result with these readers, so a change of spacing or of the route reader reaches
 * both layouts at once.
 */
import type { ElkExtendedEdge, ElkLabel, ElkPort, ElkShape } from 'elkjs/lib/elk-api'
import { FRAME_HEADER_PX, frameHeaderWidth, nameLines, nameSize } from './cardGeometry'
import type { Point, Rect, Route } from './cardLayout'
import type { Frame, Line } from './cards'
import type { Settings } from './settings'

/** The options of every layered ELK run of the card page: left to right, lines at right angles, the view's order kept. */
export const LAYERED_OPTIONS: Readonly<Record<string, string>> = {
  'elk.algorithm': 'layered',
  'elk.direction': 'RIGHT',
  'elk.edgeRouting': 'ORTHOGONAL',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
  'elk.layered.nodePlacement.strategy': 'BRANDES_KOEPF',
  'elk.separateConnectedComponents': 'true',
}

export const FRAME_PADDING = `[top=${FRAME_HEADER_PX},left=12,bottom=12,right=12]` // px; the top holds the frame's header

const SPACING = {
  normal: { layers: 56, nodes: 16, edges: 9, edgeNode: 14 },
  compact: { layers: 36, nodes: 10, edges: 7, edgeNode: 10 },
} // px

/** Give ELK's layered spacing options for a density, set on the root and on every frame of a layered run. */
export function spacingOptions(density: Settings['density']): Record<string, string> {
  const gap = SPACING[density]
  return {
    'elk.layered.spacing.nodeNodeBetweenLayers': String(gap.layers),
    'elk.spacing.nodeNode': String(gap.nodes),
    'elk.spacing.edgeEdge': String(gap.edges),
    'elk.layered.spacing.edgeEdgeBetweenLayers': String(gap.edges),
    'elk.spacing.edgeNode': String(gap.edgeNode),
    'elk.layered.spacing.edgeNodeBetweenLayers': String(gap.edgeNode),
  }
}

/** Give the ELK options of an open frame: its padding, and a minimum width that fits its header. */
export const frameOptions = (frame: Frame): Record<string, string> => ({
  'elk.padding': FRAME_PADDING,
  'elk.nodeSize.constraints': 'MINIMUM_SIZE',
  'elk.nodeSize.minimum': `(${frameHeaderWidth(frame)}, 0)`,
})

/** Name the end of a line that has no row: a port at the middle height of a card or box, on its right or left edge. */
export const middlePort = (id: string, side: 'in' | 'out') => `${id}|middle-${side}`

/** Build a port on the left edge for an in end or the right edge for an out end, at `at` when the port is fixed. */
export const sidePort = (id: string, side: 'in' | 'out', at?: Point): ElkPort => ({
  id, ...at, width: 0, height: 0, layoutOptions: { 'elk.port.side': side === 'in' ? 'WEST' : 'EAST' },
})

/** Give the label of a line's name, which ELK keeps room for on the line. */
export function nameLabel(line: Line): ElkLabel {
  const lines = nameLines(line)
  return { id: `${line.id}#name`, text: lines.join('\n'), ...nameSize(lines), layoutOptions: { 'elk.edgeLabels.inline': 'true' } }
}

/** Read the place and size that ELK gave a node or a label; a missing number reads as 0. */
export const rectOf = (shape: ElkShape): Rect => ({ x: shape.x ?? 0, y: shape.y ?? 0, width: shape.width ?? 0, height: shape.height ?? 0 })

/** Read an edge's route from its sections, from start through each bend to end with repeated points dropped, and its name's place. */
export function routeOf(edge: ElkExtendedEdge): Route {
  const points = (edge.sections ?? []).flatMap((s) => [s.startPoint, ...(s.bendPoints ?? []), s.endPoint])
  const label = edge.labels?.[0]
  return {
    points: points.filter((p, i) => i === 0 || p.x !== points[i - 1].x || p.y !== points[i - 1].y),
    label: label ? rectOf(label) : null,
  }
}
