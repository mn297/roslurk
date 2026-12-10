/**
 * The roslurk page: the systems list as a left panel, beside a status bar over the latest snapshot of one address drawn
 * as port cards, with a side column for the inspect panel, the doctor's findings, the settings and the legend. Both
 * side panels resize.
 *
 * The page reads `GET /api/start` first. Its URL's `on` names the address it shows, and a click in the list or a pick
 * in the header's picker switches it in place; the panel shows unless `systems=0`, on a server that scans. A server that opens on the list names no
 * address, so a URL with none gets the shell's address and `systems=1` in place, and leaves an empty view for the busiest
 * system of the scan. The page holds the scan, so the list and the picker show the same systems. While the table setting is on, the topic
 * table sits under the cards, its height set by a drag on its top edge.
 * One light store lights the cards, the table and the mini-map, so a click or a hover in one shows in all three. The
 * inspect panel shows the same selection.
 */
import { ReactFlowProvider } from '@xyflow/react'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { CardCanvas } from './CardCanvas'
import { ColourRegistry, VIEW_FIELDS, buildCards, type CardView } from './cards'
import { DoctorPanel } from './DoctorPanel'
import { FilterStrip } from './FilterStrip'
import { askedTopic, panelFacts } from './facts'
import { InspectPanel, PANEL_PX } from './InspectPanel'
import { Legend } from './LegendPanel'
import { legendEntries } from './legend'
import { LightStore, searchSet } from './lights'
import { filterCounts, sourceLabel, visibleCounts } from './names'
import { OrderRegistry } from './order'
import type { CardLayout, Rect } from './cardLayout'
import { PANELS } from './panels'
import { ResizeHandle } from './ResizeHandle'
import type { Settings } from './settings'
import { cardSelectionText } from './selection'
import { SettingsPanel } from './SettingsPanel'
import { StatusBar, type Picker } from './StatusBar'
import { SystemsList, useScan } from './SystemsList'
import { nextAddress, systemRows, type SystemRow } from './systems'
import { pastSelection, pastText, replayText } from './timeline'
import { TimelineStrip } from './TimelineStrip'
import { useTimeline } from './useTimeline'
import { DrawerTabs, TfTable } from './TfTab'
import { TfDetail } from './TfDetail'
import { TfWriters } from './TfWriters'
import { TopicTable } from './TopicTable'
import { pushQuery, readPage, replaceQuery, writePage } from './url'
import { Stores, useGraphSession } from './useSession'
import { isStart, type StartMessage } from './wire'

const NOTHING: ReadonlySet<string> = new Set() // the search set while the field is empty
const SEEK_MS = 2000 // a view stays empty this long before a fresh page leaves it; a busier row may come meanwhile

/**
 * Give a URL with no address the shell's, with the list shown, in place: a serve that opens on the systems list names
 * no address of its own, and the page then shows the shell's graph beside the list. Return whether it did.
 */
function openOnShell(start: StartMessage | null): boolean {
  if (start === null || start.address !== null || readPage(location.search).on !== null) return false
  replaceQuery(writePage(location.search, { on: start.shell, systems: true }))
  return true
}

/**
 * Move a fresh page whose view stays empty to the busiest system of the scan that it has not shown, until a view shows
 * something, a pointer goes down or a key is pressed. `searching` says that it may still move.
 */
function useSeek(shell: string | null, on: string | null, rows: SystemRow[], scanning: boolean, move: (address: string) => void) {
  const [seeking, setSeeking] = useState(false)
  const [empty, setEmpty] = useState(false)
  const [tried, setTried] = useState<ReadonlySet<string>>(NOTHING)
  useEffect(() => {
    if (!seeking) return
    const stop = () => setSeeking(false)
    addEventListener('pointerdown', stop, true)
    addEventListener('keydown', stop, true)
    return () => {
      removeEventListener('pointerdown', stop, true)
      removeEventListener('keydown', stop, true)
    }
  }, [seeking])
  const onEmpty = useCallback((now: boolean) => {
    setEmpty(now)
    if (!now) setSeeking(false)
  }, [])
  const target = seeking ? (nextAddress(rows, tried) ?? (scanning ? null : shell)) : null
  const wanted = empty && target !== null && target !== on
  const newest = useRef(target)
  useLayoutEffect(() => {
    newest.current = target
  })
  useEffect(() => {
    if (!wanted) return
    // A busier row that comes meanwhile changes the target and not the wait.
    const timer = setTimeout(() => {
      const address = newest.current
      if (address === null) return
      setTried((old) => new Set(old).add(address))
      setEmpty(false) // until the new view says what it shows
      move(address)
    }, SEEK_MS)
    return () => clearTimeout(timer)
  }, [wanted, on, move])
  const seek = useCallback((from: string) => {
    setTried(new Set([from]))
    setSeeking(true)
  }, [])
  return { seek, onEmpty, searching: seeking && (scanning || wanted) }
}

/** Read the server's start facts once, then lay out the systems panel and the graph by the page's URL. */
export function App() {
  // undefined while the request runs; null when it failed, as on a server older than the systems list
  const [start, setStart] = useState<StartMessage | null | undefined>(undefined)
  const [place, setPlace] = useState(() => readPage(location.search))
  const [leftWidth, setLeftWidth] = useState(PANELS.left.start)
  const [rightWidth, setRightWidth] = useState<number | null>(null) // null: the start rule of the side column
  const [tableHeight, setTableHeight] = useState(PANELS.bottom.start)
  useEffect(() => {
    const back = () => {
      if (start !== undefined) openOnShell(start)
      setPlace(readPage(location.search)) // Back and Forward show the address and the panel of their URL
    }
    addEventListener('popstate', back)
    return () => removeEventListener('popstate', back)
  }, [start])
  const scanning = useScan(start?.scan === true)
  const rows = useMemo(() => (start ? systemRows(scanning.scan, start.shell) : []), [start, scanning.scan])
  const move = useCallback((address: string) => {
    replaceQuery(writePage(location.search, { on: address, systems: true }))
    setPlace(readPage(location.search))
  }, [])
  const { seek, onEmpty, searching } = useSeek(start?.shell ?? null, place.on, rows, scanning.running, move)
  useEffect(() => {
    fetch('/api/start')
      .then((answer) => (answer.ok ? answer.json() : null))
      .then((value: unknown) => {
        const facts = isStart(value) ? value : null
        if (openOnShell(facts)) seek(facts!.shell) // before the first graph, so no socket opens with no address
        setPlace(readPage(location.search))
        setStart(facts)
      })
      .catch(() => setStart(null))
  }, [seek])
  // A switch pushes its URL, so Back returns to the last address; showing or hiding the panel only rewrites the URL.
  // A switch from the list writes `systems=1`, so the list stays shown; the header's picker leaves the panel as it is.
  const go = useCallback((query: string) => {
    pushQuery(query)
    setPlace(readPage(location.search))
  }, [])
  // A time names an entry of one address's history, so a switch drops `at`.
  const openFromList = useCallback(
    (address: string) => go(writePage(location.search, { on: address, systems: true, at: null })), [go])
  const pick = useCallback((address: string) => go(writePage(location.search, { on: address, at: null })), [go])
  const picker: Picker | null = useMemo(
    () => (start ? { rows, scanning: scanning.running, onPick: pick, onOpen: scanning.first } : null),
    [start, rows, scanning.running, pick, scanning.first],
  )
  const showSystems = useCallback((show: boolean) => {
    replaceQuery(writePage(location.search, { systems: show }))
    setPlace(readPage(location.search))
  }, [])

  if (start === undefined) return <div className="app"><p className="roslurk-empty">Waiting for the roslurk server...</p></div>
  // With no `systems` key the list shows on a server that scans, so a live serve opens with it on every launch.
  const panel = start !== null && (place.systems ?? start.scan)
  return (
    <div className="roslurk-page">
      {panel && (
        <>
          <SystemsList start={start} scanning={scanning} rows={rows} width={leftWidth} onOpen={openFromList} />
          <ResizeHandle side="left" width={leftWidth} onWidth={setLeftWidth} onReset={() => setLeftWidth(PANELS.left.start)} />
        </>
      )}
      {/* A new address starts a new graph page: no selection, fold or search carries over; the URL keeps the settings
          and the table filter. */}
      <GraphPage key={place.on ?? ''} start={start} on={place.on} systems={panel} onSystems={start === null ? null : showSystems}
        picker={picker} rightWidth={rightWidth} onRightWidth={setRightWidth} tableHeight={tableHeight} onTableHeight={setTableHeight}
        onEmpty={onEmpty} searching={searching} />
    </div>
  )
}

type GraphProps = {
  start: StartMessage | null
  on: string | null
  systems: boolean // the systems list shows in the left panel
  onSystems: ((show: boolean) => void) | null
  picker: Picker | null // the header's address picker; null when the server has no systems list
  rightWidth: number | null // px from a drag, or null for the start rule
  onRightWidth: (width: number | null) => void
  tableHeight: number // px, from a drag or the start height
  onTableHeight: (height: number) => void
  onEmpty: (empty: boolean) => void // told what the view shows once the first snapshot or a refusal came
  searching: boolean // a fresh page may still leave this view for a system with activity
}

/** Draw the live graph of one address: the page's `on`, or the server's start hub when the page names none. */
function GraphPage({ start, on, systems, onSystems, picker, rightWidth, onRightWidth, tableHeight, onTableHeight, onEmpty, searching }: GraphProps) {
  const session = useGraphSession(on)
  const { state, snapshot, refused } = useSyncExternalStore(session.subscribe, session.view)
  const { doctor } = session
  const [order] = useState(() => new OrderRegistry())
  const [colours] = useState(() => new ColourRegistry())
  const [settings, setSettings] = useState<Settings>(() => readPage(location.search).settings)
  const firstSettings = useRef(settings)
  const [toggled, setToggled] = useState<ReadonlySet<string>>(() => new Set())
  const [selected, setSelected] = useState<string | null>(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [tableFilter, setTableFilter] = useState(() => readPage(location.search).filter)
  const [lights] = useState(() => new LightStore())
  const stores = useMemo(
    () => ({
      rates: session.rates, samples: session.samples, definitions: session.definitions, doctor: session.doctor, timeline: session.timeline,
      lights, define: session.define, calls: session.calls, call: session.call, tf: session.tf,
    }),
    [session, lights],
  )
  // A past view draws the snapshot of one history entry in place of the live one, by the same rules.
  const past = useSyncExternalStore(session.timeline.subscribe, session.timeline.past)
  const drawn = past?.snapshot ?? snapshot
  const [doctorUrl, setDoctorUrl] = useState(() => readPage(location.search).doctor) // the URL's check, skip and ignore

  const doctorShown = useSyncExternalStore(doctor.subscribe, () => doctor.latest() !== null) // false until the first message
  const onIgnore = useCallback((subject: string) => {
    replaceQuery(writePage(location.search, { ignore: subject }))
    setDoctorUrl(readPage(location.search).doctor)
  }, [])

  const onToggle = useCallback((frameId: string) => {
    setToggled((old) => {
      const next = new Set(old)
      if (!next.delete(frameId)) next.add(frameId)
      return next
    })
  }, [])
  const onSettings = useCallback((patch: Partial<Settings>) => setSettings((old) => ({ ...old, ...patch })), [])
  // The TF tab is shown while the drawer is open on it; meanwhile serve taps the TF topics and sends `tf`.
  const tfShown = settings.table && settings.bottomTab === 'tf' && drawn !== null
  // A click that names a TF row shows the TF tab and selects the row; any other id selects as before.
  const onSelect = useCallback((id: string) => {
    if (id.startsWith('tf:')) onSettings({ table: true, bottomTab: 'tf' })
    setSelected(id)
  }, [onSettings])
  const onOpenTf = useCallback(() => onSettings({ table: true, bottomTab: 'tf' }), [onSettings])
  useEffect(() => {
    if (settings === firstSettings.current) return // The page writes the URL only after the user changes a setting.
    replaceQuery(writePage(location.search, { settings }))
  }, [settings])
  // The colour tokens and the font variables of styles.css key on these attributes, so the systems list beside the
  // graph takes the theme and the font too.
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = settings.theme
    document.documentElement.dataset.font = settings.font
  }, [settings.theme, settings.font])
  const onTheme = useCallback((theme: Settings['theme']) => onSettings({ theme }), [onSettings])

  // The view reads VIEW_FIELDS only: a change of the table, the mini-map or the lighting keeps it, and the 300 cards
  // of a large system are not drawn again. W224 checks that no other field changes the view.
  const viewKey = VIEW_FIELDS.map((field) => String(settings[field])).join('|')
  const viewSettings = useMemo(() => settings, [viewKey])
  const view = useMemo(() => {
    if (!drawn) return null
    return buildCards(drawn, viewSettings, toggled, order, colours, tfShown)
  }, [drawn, viewSettings, toggled, order, colours, tfShown])
  const timeline = useTimeline(session, settings, view, snapshot)
  const found = useMemo(() => (view !== null && settings.search ? searchSet(view, search) : NOTHING), [view, settings.search, search])
  const legend = useMemo(() => (view !== null && settings.legend ? legendEntries(view, viewSettings) : []), [view, viewSettings, settings.legend])
  const onDoctorList = useCallback((on: boolean) => onSettings({ doctorList: on }), [onSettings])
  const onSort = useCallback(
    (sort: Settings['tableSort'], dir: Settings['tableDir']) => onSettings({ tableSort: sort, tableDir: dir }), [onSettings])
  // A link with the filter gives the same rows, so each change rewrites the URL in place, with no history entry.
  const onFilter = useCallback((text: string) => {
    setTableFilter(text)
    replaceQuery(writePage(location.search, { filter: text }))
  }, [])
  const selection = view !== null && selected !== null ? cardSelectionText(view, drawn!, selected) : null
  const shown = selection ? selected : null
  const facts = useMemo(
    () => (settings.panel && shown !== null && view !== null ? panelFacts(view, drawn!, shown, settings) : null),
    [settings, shown, view, drawn],
  )
  // A selection the past snapshot lacks stays for the live view; meanwhile the panel says when it was not there.
  const missing = past !== null && selected !== null && view !== null && settings.panel
    ? pastSelection(view, past.snapshot, selected, settings, past.time).missing
    : null
  // A past view shows no rate and no live message, so its panel leaves both blocks out.
  const panelSettings = useMemo(() => (past !== null ? { ...settings, panelRate: false, panelMessage: false } : settings), [past, settings])
  const onCloseInspect = useCallback(() => setSelected(null), [])
  useEffect(() => session.setTfView(tfShown), [session, tfShown])
  // The light store reads each `tf` message for the TF rules; the page does not draw again for one.
  useEffect(() => {
    const push = () => {
      const message = session.tf.latest()
      lights.setTf(tfShown && message !== null && drawn !== null ? { message, snapshot: drawn } : null)
    }
    push()
    return session.tf.subscribe(push)
  }, [session, lights, tfShown, drawn])
  const tfSelected = tfShown && selected?.startsWith('tf:') ? selected : null
  // The folded TF frames, as `TREE:FRAME` keys, kept per tree and frame while the page lives.
  const [tfFolded, setTfFolded] = useState<ReadonlySet<string>>(() => new Set())
  const onTfFold = useCallback((key: string) => setTfFolded((old) => {
    const next = new Set(old)
    if (!next.delete(key)) next.add(key)
    return next
  }), [])
  const asked = askedTopic(facts, settings)
  useEffect(() => session.ask(asked), [session, asked])
  // The page names the topics with a row in the canvas window while a row or the table shows rates; else none.
  const watching = settings.showRate || (settings.table && settings.tableRate)
  useEffect(() => session.setWatch(watching, settings.density), [session, watching, settings.density])
  const onWindow = useCallback((window: Rect, drawn: CardView, layout: CardLayout) => session.setWindow(window, drawn, layout), [session])
  const rateTopics = useMemo(
    () => (view !== null && settings.showRate ? new Set(view.cards.flatMap((c) => c.rows.filter((r) => r.rate).map((r) => r.topic))) : null),
    [view, settings.showRate],
  )
  useEffect(() => {
    // The element left the live view; in a past view the selection waits for the return to live. A transform of the TF
    // table is no element of the view.
    if (past === null && selected !== null && !selected.startsWith('tf:') && view !== null && selection === null) setSelected(null)
  }, [past, selected, selection, view])
  // The light store reads the view before the browser paints, so no card shows the lights of the last view.
  useLayoutEffect(() => {
    if (view !== null) lights.set({ view, selected: shown ?? tfSelected, found, focus: settings.focus, hover: settings.hover })
  }, [lights, view, shown, tfSelected, found, settings.focus, settings.hover])
  // The doctor store also reads the view before the paint, so no row shows a mark of the last view.
  useLayoutEffect(() => doctor.setInput({ view, snapshot: drawn, filters: doctorUrl, settings }), [doctor, view, drawn, doctorUrl, settings])
  const source = drawn ? sourceLabel(drawn.source) : null
  const address = on ?? start?.address ?? source
  const counts = drawn && { ...visibleCounts(drawn, settings.infra), processes: drawn.participants.length }
  const shownCounts = useMemo(() => (drawn ? filterCounts(drawn, settings.infra) : null), [drawn, settings.infra])
  const bare = counts !== null && counts.nodes === 0 && counts.topics === 0 && past === null
  const known = refused !== null || counts !== null
  const empty = refused !== null || bare
  useEffect(() => {
    if (known) onEmpty(empty)
  }, [known, empty, onEmpty])
  useEffect(() => {
    document.title = address ? `roslurk - ${address}` : 'roslurk'
  }, [address])

  const strip = settings.timeline && (
    <TimelineStrip side={settings.timelineSide} marks={timeline.marks} start={timeline.entries[0]?.time ?? null}
      newest={timeline.entries.at(-1)?.time ?? null} replay={timeline.recording !== null}
      viewed={past?.time ?? null} live={past === null} canLive={timeline.recording === null}
      onMark={timeline.onMark} onStep={timeline.onStep} onLive={timeline.onLive} />
  )
  const canvasClass = ['roslurk-canvas', settings.selectColour && 'roslurk-select-colour', past !== null && settings.pastTint && 'roslurk-past-tint']
    .filter(Boolean).join(' ')

  const doctorList = settings.doctorList && doctorShown
  const tfDetail = settings.panel && tfSelected !== null
  const tfWriters = settings.panel && tfShown
  const side = facts !== null || tfDetail || missing !== null || doctorList || tfWriters || settingsOpen || legend.length > 0
  const sideWidth = rightWidth ?? (facts !== null || tfDetail ? PANEL_PX[settings.panelWidth] : PANELS.right.start)

  let body
  if (refused !== null) {
    body = (
      <div className="roslurk-refused" data-testid="refused">
        <p>{refused.text}{refused.reason === 'busy' ? '; waiting for it to close' : ''}</p>
        {onSystems && (
          <button type="button" className="roslurk-button" onClick={() => onSystems(true)}>Systems list</button>
        )}
      </div>
    )
  } else if (!drawn) {
    body = <p className="roslurk-empty">{state === 'disconnected' ? 'Cannot reach the roslurk server.' : 'Waiting for the first snapshot...'}</p>
  } else if (bare) {
    body = (
      <p className="roslurk-empty">
        Nothing seen on {source} yet.{' '}
        {searching ? 'Looking for a system that is running.' : <>Start the system, or run <code>roslurk scan</code> to find the address of one.</>}
      </p>
    )
  } else {
    body = (
      <div className="roslurk-stage">
        {settings.timelineSide === 'top' && strip}
        <div className={canvasClass}>
          <CardCanvas view={view!} seq={drawn.seq} density={settings.density} layout={settings.layout} lineShape={settings.lineShape}
            minimap={settings.minimap ? settings.minimapCorner : null} minimapSize={settings.minimapSize}
            onToggle={onToggle} onSelect={setSelected} onWindow={onWindow} />
          <FilterStrip settings={settings} counts={shownCounts!} onChange={onSettings} />
        </div>
        {settings.timelineSide === 'bottom' && strip}
        {settings.table && (
          <>
            <ResizeHandle side="bottom" width={tableHeight} onWidth={onTableHeight} onReset={() => onTableHeight(PANELS.bottom.start)} />
            <DrawerTabs settings={settings} onSettings={onSettings} snapshot={drawn} />
            {settings.bottomTab === 'tf'
              ? <TfTable settings={settings} snapshot={drawn} view={view!} selected={selected} onSelect={setSelected}
                folded={tfFolded} onFold={onTfFold} height={tableHeight} />
              : <TopicTable view={view!} settings={settings} selected={shown} onSelect={setSelected} onSort={onSort}
                filter={tableFilter} onFilter={onFilter} height={tableHeight} />}
          </>
        )}
      </div>
    )
  }

  return (
    <ReactFlowProvider>
      <Stores.Provider value={stores}>
        <div className="app">
          <StatusBar
            state={state}
            address={address}
            systems={systems}
            onSystems={onSystems}
            picker={picker}
            counts={counts}
            selection={selection}
            settingsOpen={settingsOpen}
            onSettingsOpen={setSettingsOpen}
            doctor={settings.doctorBar}
            doctorList={settings.doctorList}
            onDoctorList={onDoctorList}
            search={settings.search ? search : null}
            onSearch={setSearch}
            theme={settings.theme}
            onTheme={onTheme}
            past={past !== null ? pastText(past.time) : timeline.recording !== null ? replayText(timeline.recording) : null}
            notice={timeline.notice}
          />
          <div className="roslurk-body">
            <main className="roslurk-main">{body}</main>
            {side && (
              <ResizeHandle side="right" width={sideWidth} onWidth={onRightWidth} onReset={() => onRightWidth(null)} />
            )}
            {side && (
              <aside className="roslurk-side" style={{ width: sideWidth }}>
                {facts !== null && (
                  <InspectPanel facts={facts} settings={panelSettings} onSelect={onSelect} onClose={onCloseInspect} onOpenTf={onOpenTf} />
                )}
                {tfDetail && <TfDetail id={tfSelected!} snapshot={drawn!} infra={settings.infra} onSelect={onSelect} onClose={onCloseInspect} />}
                {missing !== null && (
                  <section className="roslurk-panel roslurk-inspect" data-testid="inspect-missing" aria-label="Inspect">
                    <p className="roslurk-muted">{missing}</p>
                  </section>
                )}
                {doctorList && <DoctorPanel onSelect={onSelect} onIgnore={onIgnore} />}
                {tfWriters && <TfWriters snapshot={drawn!} view={view} onSelect={onSelect} />}
                {settingsOpen && <SettingsPanel settings={settings} onChange={onSettings} onClose={() => setSettingsOpen(false)} />}
                {legend.length > 0 && <Legend entries={legend} rateTopics={rateTopics} doctor={settings.doctorMarks} />}
              </aside>
            )}
          </div>
        </div>
      </Stores.Provider>
    </ReactFlowProvider>
  )
}
