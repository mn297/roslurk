/**
 * List every visible topic and action of the card view in a table under the canvas, one row per topic.
 *
 * The rows come from `tableRows` in the order of `tableSort` and `tableDir`, and each optional column shows only while
 * its setting is on. A click on a row selects its link id and a hover lights it, as on a card; with the rows focused,
 * the arrow keys, Home and End select too. Each row reads its classes from the page's light store, so a hover
 * re-renders only the rows whose classes change. A click on a header sorts by it, and a second click reverses it.
 * A filter field over the headers keeps the rows that match its terms and counts them; a right click on a cell offers
 * that cell's term to the field.
 */
import { getViewportForBounds, useReactFlow, useStoreApi } from '@xyflow/react'
import {
  memo, useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore,
  type CSSProperties, type KeyboardEvent, type MouseEvent,
} from 'react'
import type { CardView, TopicEntry } from './cards'
import { rateText } from './rates'
import type { Settings } from './settings'
import { plural } from './text'
import { cellTerm, filterRows, parseFilter, stepRow, tableRows, type ColumnKey, type RowFacts } from './topicRows'
import { useStores } from './useSession'

type Sort = Settings['tableSort']
type Dir = Settings['tableDir']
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
const rowDomId = (prefix: string, linkId: string) => `${prefix}${linkId}`

/** Show a topic's rate as its rows show it; only a topic the canvas window or a selection counts has one. */
function RateCell({ entry }: { entry: TopicEntry }) {
  const { rates } = useStores()
  const rate = useSyncExternalStore(rates.subscribe, () => (entry.kind === 'topic' ? rates.entry(entry.name) : undefined))
  const { text, title } = rateText(rate)
  return <div role="gridcell" data-column="rate" data-rate={rate?.state ?? 'none'} title={title ?? undefined}>{text}</div>
}

function Cell({ column, entry }: { column: ColumnKey; entry: TopicEntry }) {
  switch (column) {
    case 'state':
      return (
        <div role="gridcell" data-column="state">
          <span className={`roslurk-mark roslurk-mark-${entry.state}`} />
          {entry.state}
        </div>
      )
    case 'topic':
      return <div role="gridcell" data-column="topic" title={entry.name}>{entry.name}</div>
    case 'type': {
      const text = entry.types.join(', ')
      return <div role="gridcell" data-column="type" title={text}>{text}</div>
    }
    case 'writers':
    case 'readers': {
      const text = titles(entry[column])
      return <div role="gridcell" data-column={column} title={text}>{text}</div>
    }
    case 'qos':
      return <div role="gridcell" data-column="qos">{entry.tags.map((tag) => <span key={tag} className="roslurk-tag">{tag}</span>)}</div>
    case 'rate':
      return <RateCell entry={entry} />
  }
}

type RowProps = {
  entry: TopicEntry; columns: readonly Column[]; onSelect: (id: string) => void; onLocate: (entry: TopicEntry) => void
  idPrefix: string; marks: boolean
}

const TableRow = memo(function TableRow({ entry, columns, onSelect, onLocate, idPrefix, marks }: RowProps) {
  const { lights, rates, doctor } = useStores()
  const classes = useSyncExternalStore(lights.subscribe, () => lights.classOf(entry.id))
  const silent = useSyncExternalStore(rates.subscribe, () => entry.kind === 'topic' && rates.entry(entry.name)?.state === 'silent')
  const severity = useSyncExternalStore(doctor.subscribe, () => (marks ? doctor.view()?.topics.get(entry.name)?.[0] : undefined))
  return (
    <div
      role="row"
      id={rowDomId(idPrefix, entry.id)}
      aria-selected={classes.includes('roslurk-selected')}
      data-link={entry.id}
      data-state={entry.state}
      data-silent={silent ? '' : undefined}
      data-doctor={severity === 'error' || severity === 'warning' ? severity : undefined}
      className={classes ? `roslurk-trow ${classes}` : 'roslurk-trow'}
      onClick={() => onSelect(entry.id)}
      onDoubleClick={() => onLocate(entry)}
      onMouseEnter={() => lights.hover(entry.id)}
      onMouseLeave={() => lights.hover(null)}
    >
      {columns.map((column) => <Cell key={column.key} column={column.key} entry={entry} />)}
    </div>
  )
})

type Menu = { term: string; x: number; y: number } // the cell's filter term, and where the menu opens, in px of the window

/** Offer one cell's filter term as two menu items, `filter by this value` and `hide this value`, at a point of the window. */
function CellMenu({ menu, onPick, onClose }: { menu: Menu; onPick: (term: string) => void; onClose: (refocus: boolean) => void }) {
  const box = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const element = box.current!
    const height = element.getBoundingClientRect().height
    // The table sits at the foot of the window, so a menu under a low row would leave it: it opens above the point.
    element.style.top = `${menu.y + height > innerHeight ? Math.max(0, menu.y - height) : menu.y}px`
    element.querySelector<HTMLElement>('[role="menuitem"]')?.focus()
  }, [menu])
  useEffect(() => {
    const away = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) onClose(false)
    }
    addEventListener('pointerdown', away, true)
    return () => removeEventListener('pointerdown', away, true)
  }, [onClose])
  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = [...box.current!.querySelectorAll<HTMLElement>('[role="menuitem"]')]
    const at = items.indexOf(document.activeElement as HTMLElement)
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      items[(at + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length].focus()
    } else if (event.key === 'Escape' || event.key === 'Tab') {
      onClose(true)
    } else {
      return
    }
    event.preventDefault()
    event.stopPropagation() // Escape here closes the menu only; the timeline's own Escape listens on the window
  }
  return (
    <div
      ref={box}
      role="menu"
      aria-label={menu.term}
      data-testid="cell-menu"
      className="roslurk-picker-pop roslurk-cell-menu"
      style={{ position: 'fixed', left: menu.x, top: menu.y }}
      onKeyDown={onKey}
    >
      <button type="button" role="menuitem" tabIndex={-1} onClick={() => onPick(menu.term)}>filter by this value</button>
      <button type="button" role="menuitem" tabIndex={-1} onClick={() => onPick(`-${menu.term}`)}>hide this value</button>
    </div>
  )
}

type TableProps = {
  view: CardView
  settings: Settings
  selected: string | null // the selection the status bar names; a change scrolls the first lit row into view
  onSelect: (id: string) => void
  onSort: (sort: Sort, dir: Dir) => void
  filter: string // the filter field's text; the page keeps it in the URL, so it holds while the table closes
  onFilter: (text: string) => void
  height: number // px
}

/** Draw the topic table of `view` with the columns and the order that `settings` give, cut to the filter's rows. */
export function TopicTable({ view, settings, selected, onSelect, onSort, filter, onFilter, height }: TableProps) {
  const { lights, rates, doctor } = useStores()
  const sorted = useMemo(() => tableRows(view, settings.tableSort, settings.tableDir), [view, settings.tableSort, settings.tableDir])
  const parsed = useMemo(() => parseFilter(filter), [filter])
  // A `rate` or `doctor` term filters again on each rates message or doctor view; the snapshots stay null without one.
  const readsRate = parsed.terms.some((term) => term.field === 'rate')
  const readsDoctor = parsed.terms.some((term) => term.field === 'doctor')
  const rateMessage = useSyncExternalStore(rates.subscribe, () => (readsRate ? rates.latest() : null))
  const doctorView = useSyncExternalStore(doctor.subscribe, () => (readsDoctor ? doctor.view() : null))
  const facts = useMemo<RowFacts>(() => ({
    rate: (entry) => {
      const rate = entry.kind === 'topic' ? rates.entry(entry.name) : undefined
      return rate?.state === 'counting' ? rate.hz : rate?.state === 'silent' ? 0 : null
    },
    doctor: (entry) => doctorView?.topics.get(entry.name) ?? [],
  }), [rates, rateMessage, doctorView])
  const rows = useMemo(() => filterRows(sorted, filter, facts), [sorted, filter, facts])
  const shown = COLUMNS.filter((column) => column.setting === null || settings[column.setting] === true)
    .map((column) => column.key)
    .join(' ')
  // One array per set of shown columns: a new array would re-render all 1000 memoised rows on every click that selects.
  const columns = useMemo(() => COLUMNS.filter((column) => shown.split(' ').includes(column.key)), [shown])
  const body = useRef<HTMLDivElement>(null)
  const grid = useRef<HTMLDivElement>(null)
  const latestRows = useRef(rows)
  latestRows.current = rows
  const idPrefix = useId()
  const errorId = useId()
  const [menu, setMenu] = useState<Menu | null>(null)

  // The page sets the light store in a layout effect, so it already holds this selection here.
  useEffect(() => {
    if (selected === null) return
    const first = latestRows.current.find((entry) => lights.isLit(entry.id))
    if (first === undefined) return
    body.current?.querySelector(`[data-link="${CSS.escape(first.id)}"]`)?.scrollIntoView({ block: 'nearest' })
  }, [selected, lights])

  const active = rows.some((entry) => entry.id === selected) ? rowDomId(idPrefix, selected!) : undefined
  const closeMenu = useCallback((refocus: boolean) => {
    setMenu(null)
    if (refocus) grid.current?.focus()
  }, [])
  const pick = (term: string) => {
    onFilter(filter.trim() === '' ? term : `${filter.trimEnd()} ${term}`)
    closeMenu(true)
  }
  // From the keyboard, the menu offers the selected row's topic, under that row; with no shown row selected, nothing.
  const menuOnSelected = (event: { preventDefault: () => void }) => {
    const entry = rows.find((row) => row.id === selected)
    const term = entry && cellTerm('topic', entry)
    if (!term) return
    event.preventDefault()
    const box = document.getElementById(rowDomId(idPrefix, entry!.id))!.getBoundingClientRect()
    setMenu({ term, x: box.left + 16, y: box.bottom })
  }
  const flow = useReactFlow()
  const canvas = useStoreApi()
  // A double click, or Enter, moves the canvas to the cards at the topic's ends. The zoom stops at 1 and the cards keep
  // 30% of the window around them, so the picture still shows where in the graph they are.
  const onLocate = useCallback((entry: TopicEntry) => {
    const ends = entry.ends.filter((id) => flow.getNode(id) !== undefined)
    if (ends.length === 0) return
    const { width, height, minZoom } = canvas.getState()
    void flow.setViewport(getViewportForBounds(flow.getNodesBounds(ends), width, height, minZoom, 1, 0.3), { duration: 200 })
  }, [flow, canvas])
  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) return menuOnSelected(event)
    const row = rows.find((entry) => entry.id === selected)
    if (event.key === 'Enter' && row !== undefined) return onLocate(row)
    const next = stepRow(rows, selected, event.key)
    if (next === null) return
    event.preventDefault()
    onSelect(next)
  }
  const onContextMenu = (event: MouseEvent<HTMLDivElement>) => {
    const target = event.target as Element
    if (target === event.currentTarget) return menuOnSelected(event) // the keyboard's menu, sent to the focused box
    const link = target.closest('[data-link]')?.getAttribute('data-link')
    const column = target.closest('[data-column]')?.getAttribute('data-column') as ColumnKey | undefined
    const entry = rows.find((row) => row.id === link)
    const term = entry && column && cellTerm(column, entry, target.closest('.roslurk-tag')?.textContent ?? null)
    if (!term) return
    event.preventDefault()
    setMenu({ term, x: event.clientX, y: event.clientY })
  }

  const parse = filter.trim() === '' ? undefined : parsed.bad === null ? 'ok' : 'bad'
  // Grid rows, not a <table>: Chrome skips the layout of a grid row out of view (content-visibility), and laying out
  // all 1000 rows of an HTML table took about 150 ms on the 300-card page.
  const tracks = { '--columns': columns.map((column) => column.width).join(' '), height } as CSSProperties
  return (
    <section className="roslurk-table" data-testid="topic-table" style={tracks}>
      <div className="roslurk-table-bar">
        <input
          type="search"
          className="roslurk-search"
          data-testid="table-filter"
          data-parse={parse}
          placeholder="filter topics"
          aria-label="filter the topic table"
          aria-invalid={parse === 'bad' || undefined}
          aria-describedby={parse === 'bad' ? errorId : undefined}
          spellCheck={false}
          value={filter}
          onChange={(event) => onFilter(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Escape') onFilter('')
          }}
        />
        <span className="roslurk-muted" data-testid="table-count">{rows.length} of {plural(view.topics.length, 'topic')}</span>
        {parsed.bad !== null && (
          <span id={errorId} className="roslurk-filter-error" data-testid="table-filter-error">
            {parsed.bad.term}: {parsed.bad.why}
          </span>
        )}
      </div>
      <div
        ref={grid}
        className="roslurk-table-rows"
        role="grid"
        aria-label="Topic table"
        tabIndex={0}
        aria-activedescendant={active}
        onKeyDown={onKey}
        onContextMenu={onContextMenu}
      >
        <div role="rowgroup" className="roslurk-thead">
          <div role="row" className="roslurk-trow">
            {columns.map((column) => {
              const current = column.sort !== null && column.sort === settings.tableSort
              const down = MOST_FIRST.includes(column.sort!) !== (settings.tableDir === 'reverse')
              return (
                <div
                  key={column.key}
                  role="columnheader"
                  data-column={column.key}
                  aria-sort={current ? (down ? 'descending' : 'ascending') : undefined}
                  className={column.sort === null ? undefined : 'roslurk-sortable'}
                  onClick={column.sort === null ? undefined : () =>
                    onSort(column.sort!, current && settings.tableDir === 'natural' ? 'reverse' : 'natural')}
                >
                  {column.title}
                </div>
              )
            })}
          </div>
        </div>
        <div role="rowgroup" className="roslurk-tbody" ref={body}>
          {rows.map((entry) => (
            <TableRow key={entry.id} entry={entry} columns={columns} onSelect={onSelect} onLocate={onLocate} idPrefix={idPrefix} marks={settings.doctorMarks} />
          ))}
        </div>
      </div>
      {menu !== null && <CellMenu menu={menu} onPick={pick} onClose={closeMenu} />}
    </section>
  )
}
