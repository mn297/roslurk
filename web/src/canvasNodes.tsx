/**
 * Draw the canvas's React Flow nodes: an open frame and its header, a card with one row per topic, a folded box and a
 * quiet list.
 *
 * Each node reads its lit, faded and selected classes, its rates and its doctor marks from the page's stores through
 * `useSyncExternalStore`, so a hover, a rate or a finding redraws only the nodes it changes. A click on a toggle or a
 * row goes to the page through `Actions`; `LookContext` gives the density and the line shape.
 */
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import { createContext, useContext, useSyncExternalStore, type CSSProperties } from 'react'
import { CHAR_PX, ROW_PX, rowCentres } from './cardGeometry'
import type { CardLayout, Rect } from './cardLayout'
import type { Box, Card, CardView, Frame, QuietList, Row } from './cards'
import { rowId } from './ids'
import { RATE_SLOT, rateText } from './rates'
import type { Settings } from './settings'
import { STALE_TEXT } from './timeline'
import { useStores } from './useSession'

export type Look = { density: Settings['density']; lineShape: Settings['lineShape'] }
export type FlowNode = Node<{ frame?: Frame; card?: Card; box?: Box; quiet?: QuietList }>

/**
 * What the canvas asks of the page: fold or open a frame, select a card, row, line or box (null clears), and know the
 * canvas window in flow coordinates after each pan, zoom and new drawing.
 */
export type CanvasActions = {
  onToggle: (frameId: string) => void
  onSelect: (id: string | null) => void
  onWindow: (window: Rect, view: CardView, layout: CardLayout) => void
}
export const Actions = createContext<CanvasActions>({ onToggle: () => {}, onSelect: () => {}, onWindow: () => {} })
export const LookContext = createContext<Look>({ density: 'normal', lineShape: 'ortho' })

export const withClass = (base: string, extra: string | undefined) => (extra ? `${base} ${extra}` : base)

export const tint = (colour: number | null) => (colour === null ? undefined : ({ '--tint': `var(--k${colour})` } as CSSProperties))

/** Fold or open one frame; the click never reaches the element around it, so it does not select. */
function FrameToggle({ id, open }: { id: string; open: boolean }) {
  const { onToggle } = useContext(Actions)
  return (
    <button
      type="button"
      className="roslurk-toggle nodrag nopan"
      data-testid="group-toggle"
      aria-expanded={open}
      aria-label={open ? 'fold frame' : 'open frame'}
      onClick={(event) => {
        event.stopPropagation()
        onToggle(id)
      }}
    >
      {open ? 'v' : '>'}
    </button>
  )
}

const Ends = () => (
  <>
    <Handle type="target" position={Position.Left} isConnectable={false} />
    <Handle type="source" position={Position.Right} isConnectable={false} />
  </>
)

function FrameNode({ data }: NodeProps<FlowNode>) {
  return <div className={`roslurk-frame${data.frame!.colour === null ? '' : ' roslurk-tinted'}`} style={tint(data.frame!.colour)} />
}

/**
 * Draw an open frame's header as a child node of the frame, so it lies above the lines inside the frame.
 *
 * React Flow lifts a line between two children to the children's z-index, above their frame's own node, so a
 * header inside the frame node would sit under those lines, and a line across it would catch the toggle's clicks.
 */
function FrameHeaderNode({ data }: NodeProps<FlowNode>) {
  const f = data.frame!
  return (
    <div className="roslurk-frame-header" data-view-id={f.id} data-kind="frame">
      <FrameToggle id={f.id} open />
      <span className="roslurk-frame-label">{f.label}</span>
      <span className="roslurk-muted">{f.tail}</span>
    </div>
  )
}

/** Show a topic's rate in a slot of fixed width, so a rate never changes the card's size. */
function RateSlot({ topic }: { topic: string }) {
  const { rates } = useStores()
  const entry = useSyncExternalStore(rates.subscribe, () => rates.entry(topic))
  const { text, title } = rateText(entry)
  return (
    <span className="roslurk-row-rate" data-rate={entry?.state ?? 'none'} title={title ?? undefined} style={{ width: RATE_SLOT * CHAR_PX }}>
      {text}
    </span>
  )
}

function RowView({ row, card, className, top, height }: { row: Row; card: string; className: string; top: number; height: number }) {
  const { onSelect } = useContext(Actions)
  const { lights, doctor } = useStores()
  const id = rowId(card, row)
  const topic = row.state !== 'more' // A "more" row stands for its card, so a click on it selects the card.
  const severity = useSyncExternalStore(doctor.subscribe, () => (topic ? doctor.mark(id) : undefined))
  const mark = topic ? <span className={`roslurk-mark roslurk-mark-${row.state}`} style={tint(row.colour)} /> : null
  return (
    <div
      className={withClass(`roslurk-row roslurk-row-${row.side}${topic ? '' : ' roslurk-muted'}`, className)}
      style={{ top, height, lineHeight: `${height}px` }}
      data-row={row.topic}
      data-state={row.state}
      data-doctor={severity}
      title={row.topic || undefined}
      onClick={topic ? (event) => {
        event.stopPropagation()
        onSelect(id)
      } : undefined}
      onMouseEnter={topic ? () => lights.hover(id) : undefined}
      onMouseLeave={topic ? () => lights.hover(null) : undefined}
    >
      {mark}
      <span className="roslurk-row-name">{row.label}</span>
      {row.type && <span className="roslurk-row-type">{row.type}</span>}
      {row.rate && <RateSlot topic={row.topic} />}
      {row.tags.map((tag) => <span key={tag} className="roslurk-tag">{tag}</span>)}
    </div>
  )
}

function CardNode({ data }: NodeProps<FlowNode>) {
  const card = data.card!
  const { density } = useContext(LookContext)
  const { lights, doctor, timeline, tf } = useStores()
  const classes = useSyncExternalStore(lights.subscribe, () => lights.cardClasses(card)).split('\n')
  const pills = useSyncExternalStore(tf.subscribe, () => tf.pills(card.id)) // the TF faults that name its endpoints
  const severity = useSyncExternalStore(doctor.subscribe, () => doctor.mark(card.id)) // a duplicate marks the title
  const flag = useSyncExternalStore(timeline.subscribe, () => timeline.cardFlag(card.id))
  const stale = flag === 'stale'
  const rowPx = ROW_PX[density]
  const centres = rowCentres(card, density)
  return (
    <div className={withClass('roslurk-card', classes[0])} style={tint(card.colour)} data-view-id={card.id} data-kind="card"
      data-stale={stale || undefined} data-past-next={flag === 'next' || undefined}>
      <Ends />
      <div className="roslurk-card-head" data-doctor={severity}>
        <span className="roslurk-card-title">{card.title}</span>
        {pills.length > 0 && (
          <span className="roslurk-card-pills" data-testid="tf-badges">
            {pills.map((pill) => <span key={pill} className={`roslurk-tf-pill roslurk-tf-${pill === 'stale' ? 'warning' : 'error'}`}>{pill}</span>)}
          </span>
        )}
        {card.counts && <span className="roslurk-muted">{card.counts}</span>}
        {/* With no process line the words sit over the head's right end, so the card keeps its size. */}
        {stale && card.sub === null && <span className="roslurk-stale-words roslurk-stale-over" data-testid="stale" title={STALE_TEXT}>{STALE_TEXT}</span>}
      </div>
      {card.sub !== null && (stale
        ? <div className="roslurk-card-sub roslurk-stale-words" data-testid="stale" title={STALE_TEXT}>{STALE_TEXT}</div>
        : <div className="roslurk-card-sub roslurk-muted">{card.sub}</div>)}
      {card.rows.map((row, i) => (
        <RowView key={`${row.side}|${row.topic}|${i}`} row={row} card={card.id} className={classes[i + 1]} top={centres[i] - rowPx / 2} height={rowPx} />
      ))}
    </div>
  )
}

function BoxNode({ data }: NodeProps<FlowNode>) {
  const box = data.box!
  const { density } = useContext(LookContext)
  const { lights } = useStores()
  const classes = useSyncExternalStore(lights.subscribe, () => lights.classOf(box.id))
  const line = { height: ROW_PX[density], lineHeight: `${ROW_PX[density]}px` }
  return (
    <div className={withClass('roslurk-box', classes)} style={tint(box.colour)} data-view-id={box.id} data-kind="box">
      <Ends />
      <div className="roslurk-box-head">
        <FrameToggle id={box.id} open={false} />
        <span className="roslurk-frame-label">{box.title}</span>
      </div>
      {box.lines.map((text, i) => <div key={i} className="roslurk-box-line" style={line}>{text}</div>)}
      {box.foot.length > 0 && <div className="roslurk-box-foot">{box.foot.map((text, i) => <div key={i} className="roslurk-muted" style={line}>{text}</div>)}</div>}
    </div>
  )
}

function QuietNode({ data }: NodeProps<FlowNode>) {
  const list = data.quiet!
  const { density } = useContext(LookContext)
  return (
    <div className="roslurk-quiet" data-view-id={list.id} data-kind="quiet">
      {list.titles.map((title, i) => <div key={i} style={{ height: ROW_PX[density], lineHeight: `${ROW_PX[density]}px` }}>{title}</div>)}
    </div>
  )
}

export const nodeTypes = { roslurkFrame: FrameNode, roslurkFrameHeader: FrameHeaderNode, roslurkCard: CardNode, roslurkBox: BoxNode, roslurkQuiet: QuietNode }
