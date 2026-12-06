/** The row above the canvas: the systems switch, address, connection and counts, the doctor and the selection, then search, theme, settings and fit. */
import { useReactFlow } from '@xyflow/react'
import { useEffect, useRef, useSyncExternalStore } from 'react'
import { AddressPicker } from './AddressPicker'
import { filterInset } from './FilterStrip'
import { type ConnectionState, RECONNECT_MS } from './connection'
import { CHOICES, type Settings } from './settings'
import { isDemo, type SystemRow } from './systems'
import { plural } from './text'
import { useStores } from './useSession'


const STATE_TEXT: Record<ConnectionState, string> = {
  connecting: 'connecting',
  live: 'live',
  disconnected: `disconnected, retrying every ${RECONNECT_MS / 1000} s`,
  refused: 'refused by the server',
  waiting: `waiting for the domain, retrying every ${RECONNECT_MS / 1000} s`,
}

type Counts = { nodes: number; topics: number; processes: number }

/** What the header's address picker lists and whom it tells of a pick; the server's start facts must have arrived. */
export type Picker = {
  rows: SystemRow[]
  scanning: boolean
  onPick: (address: string) => void
  onOpen: () => void // the picker's pop-up opened
}

type StatusBarProps = {
  state: ConnectionState
  address: string | null // the address the page shows, `dds:77:lo` or `fake`; null before the server names one
  systems: boolean // the systems list shows in the left panel
  onSystems: ((show: boolean) => void) | null // null when the server has no systems list
  picker: Picker | null // null when the server has no systems list: the address shows as text
  counts: Counts | null
  selection: { label: string; detail: string } | null
  settingsOpen: boolean
  onSettingsOpen: (open: boolean) => void
  doctor: boolean // show the doctor's counts
  doctorList: boolean // the doctor's list shows in the side column
  onDoctorList: (show: boolean) => void
  search: string | null // the text of the search field; null hides the field
  onSearch: (text: string) => void
  theme: Settings['theme']
  onTheme: (theme: Settings['theme']) => void
  past: string | null // `not live:` and the past view's time, or a replay's line, in place of the state; null when live
  notice: string | null // a line the timeline says once, such as that the history lost an entry
}

/** Say while roslurk subscribes to topics of the watched system, and to how many, from the latest `rates` message. */
function Subscribed() {
  const { rates } = useStores()
  const latest = useSyncExternalStore(rates.subscribe, rates.latest)
  if (latest === null) return null
  if (!latest.subscribing) return <span className="roslurk-subscribed" data-testid="subscribed" title="serve --no-subscribe">not subscribing</span>
  if (latest.subscribed === 0) return null
  const { budget, used } = latest
  const title = `roslurk holds ${latest.subscribed} best-effort readers on this system; budget used: ${used.msgs} of ${budget.msgs} msg/s, ${used.bytes} of ${budget.bytes} B/s`
  return (
    <span className="roslurk-subscribed" data-testid="subscribed" title={title}>
      subscribed to {plural(latest.subscribed, 'topic')}
    </span>
  )
}

/**
 * Count the findings the page shows by severity on a badge in the colour of the worst, `doctor: 1 error, 2 info` with
 * only the counts that are not 0, or `✓ doctor`; nothing before the first doctor message. A click shows or hides the
 * doctor's list. The doctor store's messages redraw this badge only.
 */
function DoctorBadge({ open, onOpen }: { open: boolean; onOpen: (open: boolean) => void }) {
  const { doctor } = useStores()
  const view = useSyncExternalStore(doctor.subscribe, doctor.view)
  if (view === null) return null
  const { error, warning, info } = view.counts
  const parts: string[] = []
  if (error > 0) parts.push(plural(error, 'error'))
  if (warning > 0) parts.push(plural(warning, 'warning'))
  if (info > 0) parts.push(`${info} info`)
  const worst = error > 0 ? 'error' : warning > 0 ? 'warning' : info > 0 ? 'info' : 'clean'
  return (
    <button type="button" className={`roslurk-doctor-bar roslurk-doctor-${worst}`} data-testid="doctor-bar" aria-pressed={open}
      title={`${parts.length === 0 ? 'no finding' : 'the findings'}; a click ${open ? 'hides' : 'shows'} the doctor list`}
      onClick={() => onOpen(!open)}>
      {parts.length === 0 ? '✓ doctor' : `doctor: ${parts.join(', ')}`}
    </button>
  )
}

/** Tell whether a key press lands in a field that takes text, where `/` is a character and not the search key. */
const typing = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))

/**
 * Show a button for the systems list that blinks while a scan runs, the address in a picker that switches it, the
 * connection state with the counts, the doctor's badge and the selected element, with search and the page's controls.
 *
 * The fit button needs the React Flow store, so the bar renders inside the page's `ReactFlowProvider`.
 */
export function StatusBar(props: StatusBarProps) {
  const {
    state, address, systems, onSystems, picker, counts, selection, settingsOpen, onSettingsOpen, doctor, doctorList, onDoctorList, search,
    onSearch, theme, onTheme, past, notice,
  } = props
  const { fitView } = useReactFlow()
  const field = useRef<HTMLInputElement>(null)
  const searchShown = search !== null
  useEffect(() => {
    if (!searchShown) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey || typing(event.target)) return
      event.preventDefault()
      field.current?.focus()
    }
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [searchShown])
  const stateText = past !== null
    ? <span className="roslurk-state roslurk-past" data-testid="state">{past}</span>
    : state === 'live' && isDemo(address)
      // A bundled mock robot is never `live`: the dot of `connecting` and words that say so.
      ? <span className="roslurk-state roslurk-state-connecting" data-testid="state">not a live system</span>
      : <span className={`roslurk-state roslurk-state-${state}`} data-testid="state">{STATE_TEXT[state]}</span>
  return (
    <header className="roslurk-bar" data-testid="status-bar">
      <strong>roslurk</strong>
      {onSystems && (
        <button type="button" className="roslurk-button" data-testid="toggle-systems" aria-pressed={systems} onClick={() => onSystems(!systems)}>
          Systems
          {picker?.scanning && <span className="roslurk-scan-dot" data-testid="scanning" role="img" aria-label="scanning" title="scanning" />}
        </button>
      )}
      {address && picker && <AddressPicker current={address} rows={picker.rows} onPick={picker.onPick} onOpen={picker.onOpen} />}
      {address && !picker && <span className="roslurk-source" data-testid="address">{address}</span>}
      <span className="roslurk-pill">
        {stateText}
        {counts && (
          <span className="roslurk-counts">
            · {plural(counts.nodes, 'node')} · {plural(counts.topics, 'topic')} · {plural(counts.processes, 'process', 'processes')}
          </span>
        )}
      </span>
      {notice !== null && <span className="roslurk-notice" data-testid="notice">{notice}</span>}
      {doctor && <DoctorBadge open={doctorList} onOpen={onDoctorList} />}
      <Subscribed />
      {search !== null && (
        <span className="roslurk-search-box">
          <input
            ref={field}
            type="search"
            className="roslurk-search"
            data-testid="search"
            placeholder="search topics"
            aria-label="search topics"
            aria-keyshortcuts="/"
            value={search}
            onChange={(event) => onSearch(event.target.value)}
          />
          {search === '' && <kbd className="roslurk-key" title="press / to search">/</kbd>}
        </span>
      )}
      {selection && (
        <span className="roslurk-selection" data-testid="selection">
          <strong>{selection.label}</strong>
          {selection.detail && <span className="roslurk-detail">{selection.detail}</span>}
        </span>
      )}
      <span className="roslurk-tools">
        <label className="roslurk-button roslurk-theme" title={`theme: ${theme}`}>
          <svg className="roslurk-sun" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
            <circle cx="8" cy="8" r="3" />
            <path d="M8 1.5v1.5M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1.06 1.06M11.54 11.54l1.06 1.06M3.4 12.6l1.06-1.06M11.54 4.46l1.06-1.06" />
          </svg>
          <span className="roslurk-theme-word" aria-hidden="true">theme</span>
          <select data-testid="theme" aria-label="theme" value={theme} onChange={(event) => onTheme(event.target.value as Settings['theme'])}>
            {CHOICES.theme.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <button
          type="button"
          className="roslurk-button"
          data-testid="open-settings"
          aria-expanded={settingsOpen}
          onClick={() => onSettingsOpen(!settingsOpen)}
        >
          settings
        </button>
        {/* The other sides keep React Flow's default padding of 0.1; the top also clears the quick filters. */}
        <button type="button" className="roslurk-button" data-testid="fit"
          onClick={() => void fitView({ padding: { top: `${filterInset() + 16}px`, right: 0.1, bottom: 0.1, left: 0.1 } })}>
          fit
        </button>
      </span>
    </header>
  )
}
