/**
 * Turn each `GoalStatusArray` an action server writes into the page's rows of its goals, keyed by goal id.
 *
 * Pure: the caller keeps the rows of the selected action and hands them back with each decoded array.
 */
import type { Finding } from './wire'

/** The name of each status code of `action_msgs/msg/GoalStatus`, by its value. */
export const STATUS_NAMES = ['UNKNOWN', 'ACCEPTED', 'EXECUTING', 'CANCELING', 'SUCCEEDED', 'CANCELED', 'ABORTED'] as const
export const GOALS_MAX = 400 // rows; past that the oldest start goes

/** What the page knows of one goal: its status, and its start and end in s since 1970. */
export type GoalRow = {
  id: string // the 32 hex digits of goal_info.goal_id.uuid
  status: number // 0 to 6, named by STATUS_NAMES
  start: number // goal_info.stamp: the server's clock when it accepted the goal
  end: number | null
  bound: boolean // whether `end` is only an upper bound
  gone: boolean // whether the goal left the newest array
}

/** When a sample came: its send time on the writer's clock, or null, and the page's clock at its arrival. */
export type SampleTimes = { sent: number | null; got: number }

const isTerminal = (status: number) => status >= 4 // SUCCEEDED, CANCELED, ABORTED

/** Tell whether a goal still runs: its status is not yet SUCCEEDED, CANCELED or ABORTED. */
export const isRunning = (row: GoalRow) => !isTerminal(row.status)

type Goal = { goal_info: { goal_id: { uuid: ArrayLike<number> }; stamp: { sec: number; nanosec: number } }; status: number }

/**
 * Fold one decoded status array into the rows, newest start first; `first` marks the first array since the selection.
 *
 * A goal that turns terminal ends once: in the first array at `sent` as an upper bound, since the stored array may be
 * old, and with no end when `sent` is null; in a later array at `sent`, else at `got`. A goal absent from the array
 * keeps its row as `gone`, since a second server of the same name writes an array of its own. A value with no
 * `status_list` array leaves the rows as they are.
 */
export function goalRows(previous: readonly GoalRow[], value: unknown, at: SampleTimes, first: boolean): readonly GoalRow[] {
  const list = (value as { status_list?: unknown } | null)?.status_list
  if (!Array.isArray(list)) return previous
  const rows = new Map(previous.map((row) => [row.id, { ...row, gone: true }]))
  for (const { goal_info: info, status } of list as Goal[]) {
    const id = Array.from(info.goal_id.uuid, (byte) => byte.toString(16).padStart(2, '0')).join('')
    const old = rows.get(id)
    const row = old ?? { id, status, start: info.stamp.sec + info.stamp.nanosec / 1e9, end: null, bound: false, gone: false }
    const ends = isTerminal(status) && (old === undefined || !isTerminal(old.status))
    const end = !ends ? row.end : first ? at.sent : (at.sent ?? at.got)
    rows.set(id, { ...row, status, end, bound: ends ? first && end !== null : row.bound, gone: false })
  }
  return [...rows.values()].sort((a, b) => b.start - a.start).slice(0, GOALS_MAX)
}

/** Give a row's duration in s: to its end, to the page's clock `now` while it runs, or null for an end not known. */
export function goalDuration(row: GoalRow, now: number): number | null {
  if (row.end !== null) return row.end - row.start
  return isRunning(row) ? now - row.start : null
}

/** What the stats line says of the rows: counts by outcome, slow rows, and the timing of the exact finished ones. */
export type GoalStats = {
  calls: number
  running: number
  ok: number // SUCCEEDED
  canceled: number
  failed: number // ABORTED
  slow: number // rows whose duration exceeds slowAfter
  timing: { avg: number; p95: number; max: number } | null // s; null with no finished row whose end is exact
}

/** Tell whether a row is slow: `slowAfter` is over 0 s and the row's duration at `now` exceeds it. */
export function isSlow(row: GoalRow, slowAfter: number, now: number): boolean {
  const d = goalDuration(row, now)
  return slowAfter > 0 && d !== null && d > slowAfter
}

/** Count the rows by outcome and time the finished ones whose end is exact; p95 is the nearest rank. */
export function goalStats(rows: readonly GoalRow[], slowAfter: number, now: number): GoalStats {
  const count = (status: number) => rows.filter((row) => row.status === status).length
  const times = rows.filter((row) => row.end !== null && !row.bound).map((row) => row.end! - row.start).sort((a, b) => a - b)
  const timing = times.length === 0 ? null : {
    avg: times.reduce((sum, t) => sum + t, 0) / times.length,
    p95: times[Math.max(0, Math.ceil(0.95 * times.length) - 1)],
    max: times[times.length - 1],
  }
  return {
    calls: rows.length, running: rows.filter(isRunning).length, ok: count(4), canceled: count(5), failed: count(6),
    slow: rows.filter((row) => isSlow(row, slowAfter, now)).length, timing,
  }
}

/** Write the stats line under the goals, such as `4 goals · 1 running · 1 ok · 1 canceled · 1 failed · avg 2.83 s`. */
export function statsText(stats: GoalStats): string {
  const counts = [`${stats.calls} goals`, `${stats.running} running`, `${stats.ok} ok`, `${stats.canceled} canceled`, `${stats.failed} failed`]
  const t = stats.timing
  return [...counts, ...(t ? [`avg ${t.avg.toFixed(2)} s`, `p95 ${t.p95.toFixed(2)} s`, `max ${t.max.toFixed(2)} s`] : [])].join(' · ')
}

/** List one info finding of check `slow` per running goal of `action` that is slow at `now`; a gone row gives none. */
export function slowFindings(action: string, rows: readonly GoalRow[], slowAfter: number, now: number): Finding[] {
  return rows.filter((row) => !row.gone && isRunning(row) && isSlow(row, slowAfter, now)).map((row) => ({
    check: 'slow', severity: 'info', subject: action, related: [], writers: [], readers: [], participants: [],
    detail: `goal ${row.id.slice(0, 6)} running for ${(now - row.start).toFixed(1)} s, over ${slowAfter} s`,
  }))
}
