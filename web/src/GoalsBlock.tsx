/**
 * The inspect panel's goals of the selected action: who calls it, then one row per goal its status topic names.
 *
 * The block decodes each `GoalStatusArray` the server forwards and folds it into its rows with `goalRows`; the rows
 * live in the block, so they reset when the panel shows another action.
 */
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { ActionFacts } from './facts'
import { goalDuration, goalRows, goalStats, isRunning, isSlow, slowFindings, statsText, STATUS_NAMES, type GoalRow } from './goals'
import { Block } from './PanelBlock'
import { useStores } from './useSession'
import type { Sample } from './wire'

const KIND = ['unknown', 'run', 'run', 'run', 'ok', 'canceled', 'failed'] // a status code's colour class
const BAR_S = 60 // s of the past a row's bar spans

type Goals = { rows: readonly GoalRow[]; changes: ReadonlyMap<string, number> } // changes: the array count at each id's last change

const pad = (n: number) => String(n).padStart(2, '0')
const clockText = (s: number) => {
  const d = new Date(s * 1000)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${Math.floor(d.getMilliseconds() / 100)}`
}

function durationText(row: GoalRow, now: number): string {
  const d = goalDuration(row, now)
  if (d === null) return 'ended before the click'
  const s = `${d.toFixed(1)}\u00a0s` // a no-break space keeps a number on one line; the text above may wrap
  return row.bound ? `≤\u00a0${s}` : s
}

/** Read the page's clock in s, again every `ms` while `ms` is not null. */
function useNow(ms: number | null): number {
  const [now, setNow] = useState(() => Date.now() / 1000)
  useEffect(() => {
    if (ms === null) return
    const timer = setInterval(() => setNow(Date.now() / 1000), ms)
    return () => clearInterval(timer)
  }, [ms])
  return now
}

function Bar({ row, now }: { row: GoalRow; now: number }) {
  const running = isRunning(row)
  const end = row.end ?? (running ? now : null)
  const at = (s: number) => Math.min(100, Math.max(0, ((s - (now - BAR_S)) / BAR_S) * 100))
  const fill = end !== null && end >= now - BAR_S
  const kind = running ? ' roslurk-goal-bar-run' : row.bound ? ' roslurk-goal-bar-bound' : ''
  return (
    <div className="roslurk-goal-bar">
      {fill && <i className={kind.trim()} style={{ left: `${at(row.start)}%`, width: `${Math.max(1, at(end) - at(row.start))}%` }} />}
    </div>
  )
}

function GoalLine({ row, now, slowAfter }: { row: GoalRow; now: number; slowAfter: number }) {
  const name = STATUS_NAMES[row.status] ?? String(row.status)
  // A row that is not gone lights as it mounts; its key changes with each status change, so it mounts again then.
  const lit = row.gone ? '' : ' roslurk-goal-lit'
  return (
    <div className={`roslurk-goal${row.gone ? ' roslurk-goal-gone' : lit}`} title={row.id} data-goal={row.id} data-status={name}>
      <code>{row.id.slice(0, 6)}</code>
      <span className={`roslurk-goal-${KIND[row.status] ?? 'unknown'}`}>{name}</span>
      <span className="roslurk-muted">{clockText(row.start)}</span>
      <span className={isRunning(row) && isSlow(row, slowAfter, now) ? 'roslurk-goal-time roslurk-goal-slow' : 'roslurk-goal-time'}>
        {durationText(row, now)}
      </span>
      <Bar row={row} now={now} />
    </div>
  )
}

/** Show the caller of the selected action and the goals of its status topic, newest first, the forgotten ones folded. */
export function GoalsBlock({ facts, slowAfter }: { facts: ActionFacts; slowAfter: number }) {
  const topic = `${facts.name}/_action/status`
  const { samples, definitions, doctor } = useStores()
  const subscribe = useCallback((listener: () => void) => samples.subscribeDecoded(topic, listener), [samples, topic])
  const newest = useSyncExternalStore(subscribe, () => samples.latest(topic))
  const type = newest?.header.ros_type ?? ''
  const hash = newest?.header.type_hash ?? null
  const key = useSyncExternalStore(definitions.subscribe, () => definitions.keyOf(type, hash))
  useEffect(() => {
    if (newest !== undefined) definitions.prepare(newest)
  }, [definitions, newest, key])
  const decoded = useSyncExternalStore(definitions.subscribe, () => (newest === undefined ? null : definitions.decoded(newest)))
  const [goals, setGoals] = useState<Goals & { arrays: number }>({ rows: [], changes: new Map(), arrays: 0 })
  const folded = useRef<Sample | null>(null)
  useEffect(() => {
    if (newest === undefined || !decoded?.ok || folded.current === newest) return
    const first = folded.current === null
    folded.current = newest
    const at = { sent: newest.header.sent ?? null, got: Date.now() / 1000 }
    setGoals(({ rows, changes, arrays }) => {
      const next = goalRows(rows, decoded.value, at, first)
      const before = new Map(rows.map((row) => [row.id, row.status]))
      const changed = next.filter((row) => before.get(row.id) !== row.status).map((row) => [row.id, arrays + 1] as const)
      return { rows: next, changes: new Map([...changes, ...changed]), arrays: arrays + 1 }
    })
  }, [newest, decoded])
  const running = goals.rows.some(isRunning)
  const now = useNow(goals.rows.length === 0 ? null : running ? 100 : 1000)
  // The doctor list shows one `slow` finding per slow running goal while this block shows the action.
  const slow = slowFindings(facts.name, goals.rows, slowAfter, now)
  useEffect(() => doctor.setGoals(slow)) // the store ignores a list equal to the last
  useEffect(() => () => doctor.setGoals([]), [doctor])

  const callers = facts.clients.filter((client) => !facts.servers.some((server) => server.title === client.title))
  const line = (row: GoalRow) => <GoalLine key={`${row.id}/${goals.changes.get(row.id)}`} row={row} now={now} slowAfter={slowAfter} />
  const gone = goals.rows.filter((row) => row.gone)
  return (
    <>
      <Block name="caller">
        <span data-testid="caller" title={callers.length > 1 ? callers.map((c) => c.title).join('\n') : undefined}>
          {callers.length === 0 ? <span className="roslurk-muted">none</span>
            : callers.length === 1 ? <code>{callers[0].title}</code> : `one of ${callers.length}`}
        </span>
      </Block>
      <Block name="goals">
        <div data-testid="goals">
          {goals.arrays === 0 && <span className="roslurk-muted">waiting for the status</span>}
          {goals.rows.filter((row) => !row.gone).map(line)}
          {gone.length > 0 && (
            <details className="roslurk-goals-gone">
              <summary>{gone.length} forgotten</summary>
              {gone.map(line)}
            </details>
          )}
          {goals.arrays > 0 && (
            <div className="roslurk-muted roslurk-goal-stats" data-testid="goal-stats">{statsText(goalStats(goals.rows, slowAfter, now))}</div>
          )}
        </div>
      </Block>
    </>
  )
}
