/**
 * The canvas's mini-map parts: one rectangle per frame, card, box and quiet list, the kind and colour React Flow passes
 * to it, and the mini-map's size in px by `minimapSize`.
 */
import type { MiniMapNodeProps, Node } from '@xyflow/react'
import { useSyncExternalStore, type CSSProperties } from 'react'
import { type FlowNode, nodeTypes, withClass } from './canvasNodes'
import { useStores } from './useSession'

export const MINIMAP_PX = { medium: { width: 200, height: 150 }, small: { width: 140, height: 105 }, large: { width: 300, height: 225 } }
const MINI_KIND: Record<keyof typeof nodeTypes, string> = {
  roslurkFrame: 'frame', roslurkFrameHeader: 'header', roslurkCard: 'card', roslurkBox: 'box', roslurkQuiet: 'quiet',
}
export const miniKind = (node: Node) => MINI_KIND[node.type as keyof typeof nodeTypes]
export const miniColour = (node: Node) => {
  const { card, box, frame } = (node as FlowNode).data
  const colour = (card ?? box ?? frame)?.colour ?? null
  return colour === null ? '' : `var(--k${colour})`
}

/**
 * Draw one frame, card, box or quiet list on the mini-map as a rectangle, lit and faded as the canvas draws it.
 *
 * React Flow passes the kind as `className` and the colour token as `color`. A frame header draws nothing. Each card
 * and box reads its classes from the light store, so a hover redraws only the rectangles whose classes change.
 */
export function MiniNode({ id, x, y, width, height, className, color }: MiniMapNodeProps) {
  const { lights } = useStores()
  const lightable = className === 'card' || className === 'box'
  const classes = useSyncExternalStore(lights.subscribe, () => (lightable ? lights.classOf(id) : ''))
  if (className === 'header') return null
  return (
    <rect
      data-mini={id}
      data-mini-kind={className}
      className={withClass(`roslurk-mini roslurk-mini-${className}`, classes)}
      x={x}
      y={y}
      width={width}
      height={height}
      rx={3}
      vectorEffect="non-scaling-stroke"
      style={color ? ({ '--tint': color } as CSSProperties) : undefined}
    />
  )
}
