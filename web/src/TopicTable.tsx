/**
 * List every visible topic and action of the card view in a table under the canvas, one row per topic.
 *
 * The rows come from `tableRows` in the order of `tableSort`, and each optional column shows only while its setting
 * is on. A click on a row selects its link id and a hover lights it, as on a card. Each row reads its classes from the
 * page's light store, so a hover re-renders only the rows whose classes change. A click on a header sorts by it.
 */
import { memo, useEffect, useMemo, useRef, useSyncExternalStore, type CSSProperties } from 'react'
import type { CardView, TopicEntry } from './cards'
import { rateText } from './rates'
import type { Settings } from './settings'
import { tableRows } from './topicRows'
import { useStores } from './useSession'

type Sort = Settings['tableSort']
type ColumnKey = 'state' | 'topic' | 'type' | 'writers' | 'readers' | 'qos' | 'rate'
type Column = { key: ColumnKey; title: string; setting: keyof Settings | null; sort: Sort | null; width: string }

// The columns in the order the table shows them; `setting` null means always shown, `width` is a CSS grid track.
const COLUMNS: readonly Column[] = [
  { key: 'state', title: 'state', setting: 'tableState', sort: 'state', width: '76px' },
  { key: 'topic', title: 'topic', setting: null, sort: 'name', width: 'minmax(0, 3fr)' },
  { key: 'type', title: 'type', setting: 'tableType', sort: 'type', width: 'minmax(0, 2fr)' },
  { key: 'writers', title: 'writers', setting: 'tableWriters', sort: 'writers', width: 'minmax(0, 2fr)' },
  { key: 'readers', title: 'readers', setting: 'tableReaders', sort: 'readers', width: 'minmax(0, 2fr)' },
  { key: 'qos', title: 'QoS', setting: 'tableQos', sort: null, width: '84px' },
  { key: 'rate', title: 'rate', setting: 'tableRate', sort: null, width: '72px' },
]
const MOST_FIRST: readonly Sort[] = ['writers', 'readers']

const titles = (list: readonly string[]) => (list.length === 0 ? '-' : list.join(', '))

/** Show a topic's rate as its rows show it; only a topic the canvas window or a selection counts has one. */
function RateCell({ entry }: { entry: TopicEntry }) {
  const { rates } = useStores()
  const rate = useSyncExternalStore(rates.subscribe, () => (entry.kind === 'topic' ? rates.entry(entry.name) : undefined))
  const { text, title } = rateText(rate)
  return <div role="cell" data-column="rate" data-rate={rate?.state ?? 'none'} title={title ?? undefined}>{text}</div>
}

function Cell({ column, entry }: { column: ColumnKey; entry: TopicEntry }) {
  switch (column) {
    case 'state':
      return (
        <div role="cell" data-column="state">
          <span className={`roslurk-mark roslurk-mark-${entry.state}`} />
          {entry.state}
        </div>
      )
    case 'topic':
      return <div role="cell" data-column="topic" title={entry.name}>{entry.name}</div>
    case 'type': {
      const text = entry.types.join(', ')
      return <div role="cell" data-column="type" title={text}>{text}</div>
    }
    case 'writers':
    case 'readers': {
      const text = titles(entry[column])
      return <div role="cell" data-column={column} title={text}>{text}</div>
    }
    case 'qos':
      return <div role="cell" data-column="qos">{entry.tags.map((tag) => <span key={tag} className="roslurk-tag">{tag}</span>)}</div>
    case 'rate':
      return <RateCell entry={entry} />
  }
}

type RowProps = { entry: TopicEntry; columns: readonly Column[]; onSelect: (id: string) => void }

const TableRow = memo(function TableRow({ entry, columns, onSelect }: RowProps) {
  const { lights } = useStores()
  const classes = useSyncExternalStore(lights.subscribe, () => lights.classOf(entry.id))
  return (
    <div
      role="row"
      data-link={entry.id}
      className={classes ? `roslurk-trow ${classes}` : 'roslurk-trow'}
      onClick={() => onSelect(entry.id)}
      onMouseEnter={() => lights.hover(entry.id)}
      onMouseLeave={() => lights.hover(null)}
    >
      {columns.map((column) => <Cell key={column.key} column={column.key} entry={entry} />)}
    </div>
  )
})

type TableProps = {
  view: CardView
  settings: Settings
  selected: string | null // the selection the status bar names; a change scrolls the first lit row into view
  onSelect: (id: string) => void
  onSort: (sort: Sort) => void
}

/** Draw the topic table of `view` with the columns and the order that `settings` give. */
export function TopicTable({ view, settings, selected, onSelect, onSort }: TableProps) {
  const { lights } = useStores()
  const rows = useMemo(() => tableRows(view, settings.tableSort), [view, settings.tableSort])
  const shown = COLUMNS.filter((column) => column.setting === null || settings[column.setting] === true)
    .map((column) => column.key)
    .join(' ')
  // One array per set of shown columns: a new array would re-render all 1000 memoised rows on every click that selects.
  const columns = useMemo(() => COLUMNS.filter((column) => shown.split(' ').includes(column.key)), [shown])
  const body = useRef<HTMLDivElement>(null)
  const latestRows = useRef(rows)
  latestRows.current = rows

  // The page sets the light store in a layout effect, so it already holds this selection here.
  useEffect(() => {
    if (selected === null) return
    const first = latestRows.current.find((entry) => lights.isLit(entry.id))
    if (first === undefined) return
    body.current?.querySelector(`[data-link="${CSS.escape(first.id)}"]`)?.scrollIntoView({ block: 'nearest' })
  }, [selected, lights])

  // Grid rows, not a <table>: Chrome skips the layout of a grid row out of view (content-visibility), and laying out
  // all 1000 rows of an HTML table took about 150 ms on the 300-card page.
  const tracks = { '--columns': columns.map((column) => column.width).join(' ') } as CSSProperties
  return (
    <section className="roslurk-table" data-testid="topic-table" role="table" aria-label="Topic table" style={tracks}>
      <div role="rowgroup" className="roslurk-thead">
        <div role="row" className="roslurk-trow">
          {columns.map((column) => {
            const current = column.sort !== null && column.sort === settings.tableSort
            return (
              <div
                key={column.key}
                role="columnheader"
                data-column={column.key}
                aria-sort={current ? (MOST_FIRST.includes(column.sort!) ? 'descending' : 'ascending') : undefined}
                className={column.sort === null ? undefined : 'roslurk-sortable'}
                onClick={column.sort === null ? undefined : () => onSort(column.sort!)}
              >
                {column.title}
              </div>
            )
          })}
        </div>
      </div>
      <div role="rowgroup" className="roslurk-tbody" ref={body}>
        {rows.map((entry) => <TableRow key={entry.id} entry={entry} columns={columns} onSelect={onSelect} />)}
      </div>
    </section>
  )
}
