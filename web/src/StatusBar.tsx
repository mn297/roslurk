/** The row above the canvas: address, connection, counts, the doctor's counts and the selection, then the theme, search, the panel switches and fit. */
import { useReactFlow } from '@xyflow/react'
import { useSyncExternalStore } from 'react'
import { AddressPicker } from './AddressPicker'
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
  legend: boolean
  onLegend: (legend: boolean) => void
  doctor: boolean // show the doctor's counts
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
 * Count the findings the page shows by severity, `doctor: 1 error, 2 info` with only the counts that are not 0, or
 * `doctor: clean`; nothing before the first doctor message. The doctor store's messages redraw this text only.
 */
function DoctorCounts() {
  const { doctor } = useStores()
  const view = useSyncExternalStore(doctor.subscribe, doctor.view)
  if (view === null) return null
  const { error, warning, info } = view.counts
  const parts: string[] = []
  if (error > 0) parts.push(plural(error, 'error'))
  if (warning > 0) parts.push(plural(warning, 'warning'))
  if (info > 0) parts.push(`${info} info`)
  return (
    <span className="roslurk-doctor-bar" data-testid="doctor-bar">
      {parts.length === 0 ? 'doctor: clean' : `doctor: ${parts.join(', ')}`}
    </span>
  )
}

/**
 * Show the address the page reads, in a picker that switches it, a button for the systems list, the connection state, the counts and the selected
 * element, with the page's controls.
 *
 * The fit button needs the React Flow store, so the bar renders inside the page's `ReactFlowProvider`.
 */
export function StatusBar(props: StatusBarProps) {
  const {
    state, address, systems, onSystems, picker, counts, selection, settingsOpen, onSettingsOpen, legend, onLegend, doctor, search, onSearch,
    theme, onTheme, past, notice,
  } = props
  const { fitView } = useReactFlow()
  return (
    <header className="roslurk-bar" data-testid="status-bar">
      <strong>roslurk</strong>
      {address && picker && <AddressPicker current={address} {...picker} />}
      {address && !picker && <span className="roslurk-source" data-testid="address">{address}</span>}
      {onSystems && (
        <button type="button" className="roslurk-button" data-testid="toggle-systems" aria-pressed={systems} onClick={() => onSystems(!systems)}>
          Systems
        </button>
      )}
      {past !== null
        ? <span className="roslurk-state roslurk-past" data-testid="state">{past}</span>
        : state === 'live' && isDemo(address)
          // A bundled mock robot is never `live`: the dot of `connecting` and words that say so.
          ? <span className="roslurk-state roslurk-state-connecting" data-testid="state">not a live system</span>
          : <span className={`roslurk-state roslurk-state-${state}`} data-testid="state">{STATE_TEXT[state]}</span>}
      {notice !== null && <span className="roslurk-notice" data-testid="notice">{notice}</span>}
      {counts && (
        <span className="roslurk-counts">
          {plural(counts.nodes, 'node')} · {plural(counts.topics, 'topic')} · {plural(counts.processes, 'process', 'processes')}
        </span>
      )}
      {doctor && <DoctorCounts />}
      <Subscribed />
      {selection && (
        <span className="roslurk-selection" data-testid="selection">
          <strong>{selection.label}</strong>
          {selection.detail && <span className="roslurk-detail">{selection.detail}</span>}
        </span>
      )}
      <span className="roslurk-tools">
        <label className="roslurk-button roslurk-theme" title={`theme: ${theme}`}>
          <span aria-hidden="true">◐</span>
          <select data-testid="theme" aria-label="theme" value={theme} onChange={(event) => onTheme(event.target.value as Settings['theme'])}>
            {CHOICES.theme.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        {search !== null && (
          <input
            type="search"
            className="roslurk-search"
            data-testid="search"
            placeholder="search topics"
            aria-label="search topics"
            value={search}
            onChange={(event) => onSearch(event.target.value)}
          />
        )}
        <button
          type="button"
          className="roslurk-button"
          data-testid="open-settings"
          aria-expanded={settingsOpen}
          onClick={() => onSettingsOpen(!settingsOpen)}
        >
          settings
        </button>
        <button type="button" className="roslurk-button" data-testid="toggle-legend" aria-pressed={legend} onClick={() => onLegend(!legend)}>
          legend
        </button>
        <button type="button" className="roslurk-button" data-testid="fit" onClick={() => void fitView()}>
          fit
        </button>
      </span>
    </header>
  )
}
