/**
 * Draw the drawer's tab strip and its TF tab: the TF table of the newest `tf` message, as a tree or by writer.
 *
 * The strip shows `Topics` and `TF`; on the TF tab it adds the counts and the `Tree` | `By writer` switch. The table
 * has a band of group names over its header, a Frame column and a header that stay put on scroll, and one 26 px row
 * per frame or transform from `tfRows`. A click on a fold toggle folds or opens the frame's subtree; a click on a row
 * selects its transform. Before the first message, and while the hub is not counting, the tab shows one line.
 */
import { useMemo, useSyncExternalStore, type CSSProperties, type ReactNode } from 'react'
import type { CardView } from './cards'
import { nodeCardId } from './ids'
import type { Settings } from './settings'
import { dimRepeats, tfCounts, tfRows, tfStateLine, type CellKey, type TfRow, type WriterName } from './tf'
import { useStores } from './useSession'
import type { Snapshot } from './wire'

type Column = { key: CellKey | 'frame' | 'findings'; title: string; unit: string; width: string; number?: boolean }
type Group = { title: string; columns: readonly Column[] }

// The columns under their band of group names, left to right; `width` is a CSS grid track.
const GROUPS: readonly Group[] = [
  { title: '', columns: [{ key: 'frame', title: 'Frame', unit: '', width: 'var(--frame-width)' }] },
  { title: 'Transform', columns: [
    { key: 'kind', title: 'Kind', unit: '', width: '76px' },
    { key: 'topic', title: 'Topic', unit: '', width: '140px' }] },
  { title: 'Timing', columns: [
    { key: 'rate', title: 'Rate', unit: 'Hz', width: '80px', number: true },
    { key: 'age', title: 'Age', unit: 'ms', width: '72px', number: true },
    { key: 'delay', title: 'Delay', unit: 'ms', width: '92px', number: true }] },
  { title: 'Who', columns: [
    { key: 'writer', title: 'Writer', unit: '', width: '300px' },
    { key: 'fedBy', title: 'Fed by', unit: '', width: '200px' }] },
  { title: 'Value', columns: [
    { key: 'x', title: 'x', unit: 'm', width: '68px', number: true },
    { key: 'y', title: 'y', unit: 'm', width: '68px', number: true },
    { key: 'z', title: 'z', unit: 'm', width: '68px', number: true },
    { key: 'roll', title: 'roll', unit: 'deg', width: '64px', number: true },
    { key: 'pitch', title: 'pitch', unit: 'deg', width: '64px', number: true },
    { key: 'yaw', title: 'yaw', unit: 'deg', width: '64px', number: true },
    { key: 'findings', title: 'Findings', unit: '', width: 'minmax(160px, 1fr)' }] },
]
const COLUMNS = GROUPS.flatMap((group) => group.columns)
const TRACKS = COLUMNS.map((column) => column.width).join(' ')
const BAND = GROUPS.map((group) => `span ${group.columns.length}`)
const CHAR_PX = 7.2 // px per character of the 12 px table font, the Frame column's measure
const FRAME_MAX_PX = 360

type StripProps = { settings: Settings; onSettings: (patch: Partial<Settings>) => void; snapshot: Snapshot | null }

/** Draw the 30 px strip of the drawer's tabs; on the TF tab, the counts and the mode switch at its right end. */
export function DrawerTabs({ settings, onSettings, snapshot }: StripProps) {
  const counts = useTfCounts(snapshot)
  const tab = (value: Settings['bottomTab'], text: string) => (
    <button type="button" role="tab" className="roslurk-drawer-tab" aria-selected={settings.bottomTab === value}
      data-testid={`tab-${value}`} onClick={() => onSettings({ bottomTab: value })}>{text}</button>
  )
  const mode = (value: Settings['tfMode'], text: string) => (
    <button type="button" className="roslurk-switch-option" aria-pressed={settings.tfMode === value}
      onClick={() => onSettings({ tfMode: value })}>{text}</button>
  )
  return (
    <div className="roslurk-drawer-strip">
      <div role="tablist" aria-label="Drawer" className="roslurk-drawer-tabs">
        {tab('topics', 'Topics')}
        {tab('tf', 'TF')}
      </div>
      {settings.bottomTab === 'tf' && (
        <>
          <span className="roslurk-muted roslurk-tf-counts" data-testid="tf-counts">{counts}</span>
          <div className="roslurk-switch" role="group" aria-label="TF table" data-testid="tf-mode">
            {mode('tree', 'Tree')}
            {mode('writer', 'By writer')}
          </div>
        </>
      )}
    </div>
  )
}

/** Give the strip's counts of the newest `tf` message, or null before one that counts. */
function useTfCounts(snapshot: Snapshot | null): string | null {
  const { tf } = useStores()
  const message = useSyncExternalStore(tf.subscribe, tf.latest)
  return message !== null && message.state === 'counting' && snapshot !== null ? tfCounts(message, snapshot) : null
}

type TfProps = {
  settings: Settings
  snapshot: Snapshot
  view: CardView
  selected: string | null
  onSelect: (id: string) => void
  folded: ReadonlySet<string> // `TREE:FRAME` keys
  onFold: (key: string) => void
  height: number // px
}

/** Draw the TF table of the newest `tf` message, or the line that says why there is none. */
export function TfTable({ settings, snapshot, view, selected, onSelect, folded, onFold, height }: TfProps) {
  const { tf } = useStores()
  const message = useSyncExternalStore(tf.subscribe, tf.latest)
  const line = tfStateLine(message)
  const rows = useMemo(
    () => (message === null || line !== null ? [] : dimRepeats(tfRows(message, settings.tfMode, folded, { snapshot, infra: settings.infra }))),
    [message, line, settings.tfMode, settings.infra, folded, snapshot],
  )
  const colours = useMemo(() => new Map(view.cards.map((card) => [card.id, card.colour])), [view])
  const frameChars = rows.reduce((most, row) => Math.max(most, row.guide.length + row.frame.length + (row.fold !== null ? 2 : 0)), 5)
  const style = {
    height, '--columns': TRACKS, '--frame-width': `${Math.min(FRAME_MAX_PX, Math.ceil(frameChars * CHAR_PX) + 28)}px`,
  } as CSSProperties
  if (line !== null) {
    return (
      <section className="roslurk-table roslurk-tf" data-testid="tf" style={{ height }}>
        <p className="roslurk-muted roslurk-tf-line" data-testid="tf-line">{line}</p>
      </section>
    )
  }
  return (
    <section className="roslurk-table roslurk-tf" data-testid="tf" style={style}>
      <div className="roslurk-table-rows" role="grid" aria-label="TF table" data-testid="tf-rows">
        <div role="rowgroup" className="roslurk-thead roslurk-tf-head">
          <div className="roslurk-trow roslurk-tf-band" aria-hidden="true">
            {GROUPS.map((group, i) => <div key={group.title} style={{ gridColumn: BAND[i] }} data-band={group.title || 'frame'}>{group.title}</div>)}
          </div>
          <div role="row" className="roslurk-trow">
            {COLUMNS.map((column) => (
              <div key={column.key} role="columnheader" data-column={column.key} className={column.number ? 'roslurk-tf-number' : undefined}>
                {column.title}{column.unit && <span className="roslurk-muted roslurk-tf-unit"> {column.unit}</span>}
              </div>
            ))}
          </div>
        </div>
        <div role="rowgroup" className="roslurk-tbody">
          {rows.map((row) => (
            <Row key={`${row.group ?? ''}|${row.id}|${row.guide}`} row={row} selected={row.id === selected} colours={colours}
              onSelect={onSelect} onFold={onFold} />
          ))}
        </div>
      </div>
    </section>
  )
}

type RowProps = {
  row: TfRow
  selected: boolean
  colours: ReadonlyMap<string, number | null> // palette index by card id
  onSelect: (id: string) => void
  onFold: (key: string) => void
}

function Dot({ colour }: { colour: number | null | undefined }) {
  const style = { background: colour == null ? 'var(--text-muted)' : `var(--k${colour})` } as CSSProperties
  return <span className="roslurk-tf-dot" style={style} aria-hidden="true" />
}

function Writers({ writers, colours }: { writers: readonly WriterName[]; colours: ReadonlyMap<string, number | null> }) {
  return (
    <>
      {writers.map((w, i) => (
        <span key={`${w.endpoint}-${i}`} className={w.node === null ? 'roslurk-muted' : undefined} title={w.title ?? undefined}>
          {i > 0 && ', '}
          {w.node !== null && <Dot colour={colours.get(nodeCardId(w.node))} />}
          {w.text}
        </span>
      ))}
    </>
  )
}

function Row(props: RowProps) {
  return props.row.kind === 'frame' ? <FrameRow {...props} /> : <Heading row={props.row} colours={props.colours} />
}

/** Draw a tree's heading or a writer's group row. */
function Heading({ row, colours }: Pick<RowProps, 'row' | 'colours'>) {
  return (
    <div role="row" className="roslurk-tf-heading" data-tf-row={row.id}>
      <span>
        {row.kind === 'group' && row.group !== '' && <Dot colour={colours.get(nodeCardId(row.group!))} />}
        <strong>{row.frame}</strong>
        {row.cells.topic && <span className="roslurk-muted"> {row.cells.topic}</span>}
      </span>
    </div>
  )
}

/** Draw a frame's or a transform's row; it lights by the light store and sets its hover, as a table row does. */
function FrameRow({ row, selected, colours, onSelect, onFold }: RowProps) {
  const { lights } = useStores()
  const lit = useSyncExternalStore(lights.subscribe, () => lights.isLit(row.id))
  const cell = (key: Column['key']): ReactNode => {
    if (key === 'frame') {
      return (
        <>
          {row.guide && <span className="roslurk-tf-guide">{row.guide}</span>}
          {row.fold !== null && (
            <button type="button" className="roslurk-tf-fold" aria-expanded={row.fold === 'open'} data-testid="tf-fold"
              aria-label={`${row.fold === 'open' ? 'fold' : 'open'} ${row.frame}`}
              onClick={(event) => {
                event.stopPropagation()
                onFold(`${row.tree}:${row.transform?.child ?? row.frame}`)
              }}>
              {row.fold === 'open' ? '▾' : '▸'}
            </button>
          )}
          <span className="roslurk-tf-name" title={row.frame}>{row.frame}</span>
        </>
      )
    }
    if (key === 'findings') {
      return row.pills.map((pill) => <span key={pill.text} className={`roslurk-tf-pill roslurk-tf-${pill.severity}`}>{pill.text}</span>)
    }
    if (key === 'writer') return <Writers writers={row.writers} colours={colours} />
    return row.cells[key]
  }
  const root = row.transform === null
  return (
    <div role="row" className={`roslurk-trow${selected ? ' roslurk-selected' : ''}${lit ? ' roslurk-lit' : ''}`} data-tf-row={row.id}
      data-root={root || undefined} data-severity={row.severity ?? undefined} aria-selected={selected} onClick={() => onSelect(row.id)}
      onMouseEnter={() => lights.hover(row.id)} onMouseLeave={() => lights.hover(null)}>
      {COLUMNS.map((column) => (
        <div key={column.key} role="gridcell" data-column={column.key}
          className={[
            column.number && 'roslurk-tf-number',
            row.dim.has(column.key as CellKey) && 'roslurk-tf-dim',
            column.key === 'age' && row.stale && 'roslurk-tf-stale',
            column.key === 'writer' && row.writers.length > 1 && 'roslurk-tf-many',
            (column.key === 'kind' || column.key === 'topic' || (column.key === 'age' && row.transform?.static)) && 'roslurk-muted',
          ].filter(Boolean).join(' ') || undefined}>
          {cell(column.key)}
        </div>
      ))}
    </div>
  )
}
