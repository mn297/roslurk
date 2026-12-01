/**
 * Draw a card view with React Flow: frames, cards with one row per topic, folded boxes, quiet lists and lines.
 *
 * A `LayoutScheduler` gives the layout each view is drawn on, one ELK run at a time. The first drawing with a card or a
 * box sets the start zoom (`startZoom`), and the viewport then stays where the user puts it. A click on a card, a row, a
 * line or a box selects it; resting the pointer on a row or a line lights its topic. Lighting changes classes only,
 * never the view, so it never runs the layout. While the mini-map is on, a corner of the canvas shows every frame,
 * card, box and quiet list as a rectangle, lit as the canvas is, and a click there moves the canvas. The nodes are
 * drawn in `canvasNodes.tsx`, the lines in `LineEdge.tsx` and the mini-map's rectangles in `MiniNode.tsx`.
 */
import { MiniMap, ReactFlow, useReactFlow, useStoreApi } from '@xyflow/react'
import ELK from 'elkjs/lib/elk-api'
import workerUrl from 'elkjs/lib/elk-worker.min.js?url'
import { memo, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { type CardLayout, layoutBounds } from './cardLayout'
import { layoutFor } from './tileLayout'
import type { CardView } from './cards'
import { Actions, LookContext, nodeTypes, type CanvasActions, type FlowNode, type Look } from './canvasNodes'
import { LayoutScheduler } from './layoutScheduler'
import { ArrowHeads, edgeTypes, type FlowEdge } from './LineEdge'
import { MINIMAP_PX, MiniNode, miniColour, miniKind } from './MiniNode'
import type { Settings } from './settings'
import { loadedAt, patchHook } from './testHook'
import { startZoom } from './viewport'
import { useStores } from './useSession'


const elk = new ELK({ workerUrl })

const FRAME_HEADER = 26 // px, the strip at the top of an open frame that holds its toggle, label and tail

function toFlow(view: CardView, layout: CardLayout): { nodes: FlowNode[]; edges: FlowEdge[] } {
  const place = (id: string, parent: string | null) => {
    const rect = layout.rects.get(id)!
    return { position: { x: rect.x, y: rect.y }, width: rect.width, height: rect.height, parentId: parent ?? undefined, draggable: false, connectable: false }
  }
  // React Flow needs a parent before its children: frames come in tree order, each followed by its header.
  const nodes: FlowNode[] = view.frames.flatMap((frame): FlowNode[] => {
    const body: FlowNode = { id: frame.id, type: 'roslurkFrame', data: { frame }, ...place(frame.id, frame.parent) }
    return [body, { ...body, id: `${frame.id}#header`, type: 'roslurkFrameHeader', position: { x: 0, y: 0 }, height: FRAME_HEADER, parentId: frame.id }]
  })
  for (const card of view.cards) nodes.push({ id: card.id, type: 'roslurkCard', data: { card }, ...place(card.id, card.frame) })
  for (const box of view.boxes) nodes.push({ id: box.id, type: 'roslurkBox', data: { box }, ...place(box.id, box.frame) })
  for (const quiet of view.quiet) nodes.push({ id: quiet.id, type: 'roslurkQuiet', data: { quiet }, ...place(quiet.id, quiet.frame) })
  const edges = view.lines.map((line): FlowEdge => ({
    id: line.id, source: line.source, target: line.target, type: 'roslurkLine', data: { line, route: layout.routes.get(line.id)! },
  }))
  return { nodes, edges }
}

type Drawing = { view: CardView; seq: number; layout: CardLayout; nodes: FlowNode[]; edges: FlowEdge[] }
type DrawProps = {
  view: CardView
  seq: number
  density: Settings['density']
  layout: Settings['layout']
  minimap: Settings['minimapCorner'] | null // the corner of the mini-map; null draws none
  minimapSize: Settings['minimapSize']
}

function DrawnCanvas({ view, seq, density, layout, minimap, minimapSize }: DrawProps) {
  const { setViewport, setCenter, getZoom } = useReactFlow()
  const store = useStoreApi()
  const { onSelect, onWindow } = useContext(Actions)
  const { lights } = useStores()
  const [drawing, setDrawing] = useState<Drawing | null>(null)
  const shown = useRef<Drawing | null>(null)
  shown.current = drawing
  const reportWindow = useCallback(() => {
    const d = shown.current
    if (d === null) return
    const { transform: [x, y, zoom], width, height } = store.getState()
    onWindow({ x: -x / zoom, y: -y / zoom, width: width / zoom, height: height / zoom }, d.view, d.layout)
  }, [store, onWindow])
  const [scheduler] = useState(() => new LayoutScheduler((job) => layoutFor(job.view, job, elk)))
  const zoomed = useRef(false)

  useEffect(() => {
    const stopDrawn = scheduler.onDrawn(({ job, layout }) => setDrawing({ view: job.view, seq: job.seq, layout, ...toFlow(job.view, layout) }))
    const stopFailed = scheduler.onFailed(({ error }) => console.error('roslurk: layout failed', error))
    return () => {
      stopDrawn()
      stopFailed()
    }
  }, [scheduler])

  useEffect(() => {
    scheduler.submit({ view, seq, density, layout })
  }, [scheduler, view, seq, density, layout])

  useEffect(() => {
    if (!drawing) return
    let cancelled = false
    const publish = async () => {
      if (!zoomed.current && drawing.view.cards.length + drawing.view.boxes.length > 0) {
        zoomed.current = true
        const { width, height } = store.getState() // the canvas in screen px
        await setViewport(startZoom(layoutBounds(drawing.view, drawing.layout), { width, height }))
      }
      if (cancelled) return
      reportWindow()
      const v = drawing.view
      patchHook({
        seq: drawing.seq,
        layoutMs: Math.round(scheduler.lastMs),
        layouts: scheduler.layouts,
        cards: v.cards.length,
        frames: v.frames.length,
        boxes: v.boxes.length,
        quiet: v.quiet.length,
        lines: v.lines.length,
        loadedAt,
      })
    }
    void publish()
    return () => {
      cancelled = true
    }
  }, [drawing, setViewport, store, reportWindow, scheduler])

  return (
    <>
      <ArrowHeads />
      <ReactFlow
        nodes={drawing?.nodes ?? []}
        edges={drawing?.edges ?? []}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        minZoom={0.02}
        onNodeClick={(_, node) => onSelect(node.type === 'roslurkCard' || node.type === 'roslurkBox' ? node.id : null)}
        onEdgeClick={(_, edge) => onSelect(edge.id)}
        onEdgeMouseEnter={(_, edge) => lights.hover(edge.id)}
        onEdgeMouseLeave={() => lights.hover(null)}
        onPaneClick={() => onSelect(null)}
        onMoveEnd={reportWindow}
      >
        {minimap !== null && (
          <MiniMap
            className="roslurk-minimap"
            position={minimap}
            style={MINIMAP_PX[minimapSize]}
            nodeComponent={MiniNode}
            nodeClassName={miniKind}
            nodeColor={miniColour}
            maskStrokeColor="var(--accent)"
            maskStrokeWidth={1.5}
            pannable
            zoomable
            ariaLabel="Mini-map"
            onClick={(_, at) => void setCenter(at.x, at.y, { zoom: getZoom() })}
          />
        )}
      </ReactFlow>
    </>
  )
}

// A new selection, search or hover changes classes through the light store and does not render the canvas again.
const Canvas = memo(DrawnCanvas)

type CanvasProps = DrawProps & Look & CanvasActions

/**
 * Draw the latest card view, lit by the page's light store.
 *
 * `seq` is the snapshot the view came from. The light store comes from the page's `Lights` provider, which the topic
 * table shares. It renders inside the page's `ReactFlowProvider`, which the status bar shares for its fit button.
 */
export function CardCanvas(props: CanvasProps) {
  const { view, seq, density, layout, lineShape, minimap, minimapSize, onToggle, onSelect, onWindow } = props
  const actions = useMemo(() => ({ onToggle, onSelect, onWindow }), [onToggle, onSelect, onWindow])
  const look = useMemo(() => ({ density, lineShape }), [density, lineShape])
  return (
    <Actions.Provider value={actions}>
      <LookContext.Provider value={look}>
        <Canvas view={view} seq={seq} density={density} layout={layout} minimap={minimap} minimapSize={minimapSize} />
      </LookContext.Provider>
    </Actions.Provider>
  )
}
