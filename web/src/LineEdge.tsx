/**
 * Draw one line of the card view as an SVG path from the writer's row to the reader's, with its name on a plate and a
 * closed arrowhead in the line's colour.
 *
 * A line of two points, or any line while `lineShape` is `curved`, is one bezier curve; else it follows its route
 * with rounded corners. A 10 px wide invisible path under it takes the pointer. Its classes come from the light store.
 */
import { Position, getBezierPath, type Edge, type EdgeProps } from '@xyflow/react'
import { useContext, useSyncExternalStore } from 'react'
import { nameLines, nameSize } from './cardGeometry'
import { type Point, type Rect, type Route, fitPlace } from './cardLayout'
import { PALETTE_SIZE, isDashed, isDotted, type Line } from './cards'
import { LookContext, withClass } from './canvasNodes'
import { useStores } from './useSession'

const CORNER = 5 // px, the radius of a line's corners

export type FlowEdge = Edge<{ line: Line; route: Route }>

/** Join route points with straight runs and rounded corners of at most 5 px. */
function cornerPath(points: readonly Point[]): string {
  let d = `M${points[0].x},${points[0].y}`
  for (let i = 1; i < points.length - 1; i++) {
    const [a, b, c] = [points[i - 1], points[i], points[i + 1]]
    const inLen = Math.hypot(b.x - a.x, b.y - a.y)
    const outLen = Math.hypot(c.x - b.x, c.y - b.y)
    const r = Math.min(CORNER, inLen / 2, outLen / 2)
    if (r === 0) continue
    const p = { x: b.x - ((b.x - a.x) / inLen) * r, y: b.y - ((b.y - a.y) / inLen) * r }
    const q = { x: b.x + ((c.x - b.x) / outLen) * r, y: b.y + ((c.y - b.y) / outLen) * r }
    d += ` L${p.x},${p.y} Q${b.x},${b.y} ${q.x},${q.y}`
  }
  const last = points[points.length - 1]
  return `${d} L${last.x},${last.y}`
}

export function LineEdge({ id, data }: EdgeProps<FlowEdge>) {
  const { line, route } = data!
  const { lineShape } = useContext(LookContext)
  const { lights } = useStores()
  const classes = useSyncExternalStore(lights.subscribe, () => lights.classOf(id))
  const points = route.points
  const start = points[0]
  const end = points[points.length - 1]
  const path =
    lineShape === 'curved' || points.length === 2
      ? getBezierPath({ sourceX: start.x, sourceY: start.y, sourcePosition: Position.Right, targetX: end.x, targetY: end.y, targetPosition: Position.Left })[0]
      : cornerPath(points)
  const colour = line.colour
  const texts = nameLines(line)
  // The name stands on a plate in --bg, so its own line does not run through the letters.
  let plate: Rect | null = route.label
  if (plate === null && line.name === 'fit') {
    const size = nameSize(texts)
    const at = fitPlace(points, size.width)
    if (at !== null) plate = { x: at.x - size.width / 2, y: at.y - size.height / 2, ...size }
  }
  return (
    <g className={withClass('roslurk-line-group', classes)} data-view-id={id} data-kind="line">
      <title>{line.links.map((link) => link.topic).join('\n')}</title>
      <path d={path} className="roslurk-line-hit" fill="none" />
      <path
        d={path}
        className={`roslurk-line${isDashed(line) ? ' roslurk-line-dashed' : isDotted(line) ? ' roslurk-line-dotted' : ''}`}
        style={colour === null ? undefined : { stroke: `var(--k${colour})` }}
        markerEnd={`url(#roslurk-arrow${colour === null ? '' : `-k${colour}`})`}
        fill="none"
      />
      {plate !== null && (
        <>
          <rect className="roslurk-line-plate" x={plate.x} y={plate.y} width={plate.width} height={plate.height} rx={3} />
          <text className="roslurk-line-name" x={plate.x + 4} y={plate.y}>
            {texts.map((text, i) => <tspan key={i} x={plate!.x + 4} dy={i === 0 ? 11 : 14}>{text}</tspan>)}
          </text>
        </>
      )}
    </g>
  )
}

/** Define the closed arrowheads that lines end with: one neutral and one per palette colour, referred to by id. */
export function ArrowHeads() {
  const head = (id: string, fill: string) => (
    <marker key={id} id={id} viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" style={{ fill }} />
    </marker>
  )
  return (
    <svg className="roslurk-defs" aria-hidden="true">
      <defs>
        {head('roslurk-arrow', 'var(--edge)')}
        {Array.from({ length: PALETTE_SIZE }, (_, k) => head(`roslurk-arrow-k${k}`, `var(--k${k})`))}
      </defs>
    </svg>
  )
}

export const edgeTypes = { roslurkLine: LineEdge }
