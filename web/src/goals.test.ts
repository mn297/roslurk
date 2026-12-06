import { expect, test } from 'vitest'
import { GOALS_MAX, STATUS_NAMES, goalDuration, goalRows, goalStats, isSlow, slowFindings, statsText, type GoalRow } from './goals'
import { DEFAULTS, parseSettings, settingsQuery } from './settings'

const [EXECUTING, SUCCEEDED, CANCELED, ABORTED] = [2, 4, 5, 6]
const id = (n: number) => n.toString(16).padStart(2, '0').repeat(16)

/** One goal of a decoded `GoalStatusArray`, as `decode.ts` gives it: id byte `n` repeated, accepted at `sec` + 0.25 s. */
const goal = (n: number, sec: number, status: number) => {
  const uuid = new Uint8Array(16).fill(n & 255)
  uuid[15] ^= n >> 8 // keeps ids past 255 apart
  return { goal_info: { goal_id: { uuid }, stamp: { sec, nanosec: 250_000_000 } }, status }
}
const array = (...goals: ReturnType<typeof goal>[]) => ({ status_list: goals })

test('W1201 goalRows reads one running row from the stamp, keeps a row that leaves as gone, and a second writer removes none', () => {
  expect(STATUS_NAMES[EXECUTING]).toBe('EXECUTING')
  const running = goalRows([], array(goal(0x58, 100, EXECUTING)), { sent: 100.3, got: 101 }, true)
  expect(running).toEqual([{ id: id(0x58), status: EXECUTING, start: 100.25, end: null, bound: false, gone: false }])
  expect(goalDuration(running[0], 103.75)).toBeCloseTo(3.5)
  // The array of a second server of the same name holds only its own goal.
  const both = goalRows(running, array(goal(0x22, 102, EXECUTING)), { sent: 102.3, got: 102.4 }, false)
  expect(both.map((row) => [row.id.slice(0, 6), row.gone])).toEqual([['222222', false], ['585858', true]])
  const back = goalRows(both, array(goal(0x58, 100, SUCCEEDED)), { sent: 109, got: 109.1 }, false)
  expect(back.map((row) => [row.id.slice(0, 6), STATUS_NAMES[row.status], row.gone])).toEqual(
    [['222222', 'EXECUTING', true], ['585858', 'SUCCEEDED', false]])
  expect(goalRows(back, { status_list: 'broken' }, { sent: null, got: 110 }, false)).toBe(back)
})

test('W1202 goalRows keeps the 400 newest starts, newest first', () => {
  const goals = Array.from({ length: GOALS_MAX + 5 }, (_, n) => goal(n, 1000 + n, SUCCEEDED))
  const rows = goalRows([], array(...goals), { sent: 2000, got: 2000 }, true)
  expect(GOALS_MAX).toBe(400)
  expect(rows).toHaveLength(400)
  expect(rows[0].start).toBe(1000 + GOALS_MAX + 4.25)
  expect(rows.at(-1)!.start).toBe(1005.25)
})

test('W1203 goalRows ends the first array terminal goal at sent as a bound, none with no sent, and a later one at sent or got', () => {
  const first = array(goal(1, 100, SUCCEEDED), goal(2, 110, EXECUTING))
  const stored = goalRows([], first, { sent: 150, got: 400 }, true)
  expect(stored.find((row) => row.status === SUCCEEDED)).toMatchObject({ end: 150, bound: true })
  expect(goalDuration(stored.find((row) => row.status === SUCCEEDED)!, 400)).toBe(49.75)
  const untimed = goalRows([], first, { sent: null, got: 400 }, true)
  const noEnd: GoalRow = untimed.find((row) => row.status === SUCCEEDED)!
  expect([noEnd.end, noEnd.bound, goalDuration(noEnd, 400)]).toEqual([null, false, null])
  // The page clock never ends a goal of the first array, and a goal that read terminal keeps its end.
  expect(goalRows(untimed, first, { sent: 410, got: 410 }, false).find((row) => row.status === SUCCEEDED)!.end).toBeNull()
  const canceled = goalRows(stored, array(goal(1, 100, SUCCEEDED), goal(2, 110, CANCELED)), { sent: 412.5, got: 413 }, false)
  expect(canceled.find((row) => row.status === CANCELED)).toMatchObject({ end: 412.5, bound: false })
  expect(canceled.find((row) => row.status === SUCCEEDED)).toMatchObject({ end: 150, bound: true })
  const aborted = goalRows([], array(goal(3, 500, EXECUTING)), { sent: null, got: 501 }, true)
  expect(goalRows(aborted, array(goal(3, 500, ABORTED)), { sent: null, got: 506 }, false)[0]).toMatchObject({ end: 506, bound: false })
})

const row = (status: number, start: number, end: number | null, bound = false): GoalRow =>
  ({ id: `${status}${start}`.padEnd(32, '0'), status, start, end, bound, gone: false })

test('W1204 goalStats counts the goals and times the finished ones with an exact end; statsText writes the line', () => {
  const four = [row(EXECUTING, 100, null), row(SUCCEEDED, 90, 90.5), row(CANCELED, 80, 82), row(ABORTED, 70, 76)]
  const stats = goalStats(four, 5, 103)
  expect(stats).toMatchObject({ calls: 4, running: 1, ok: 1, canceled: 1, failed: 1, slow: 1 })
  expect(statsText(stats)).toBe('4 goals · 1 running · 1 ok · 1 canceled · 1 failed · avg 2.83 s · p95 6.00 s · max 6.00 s')
  // A bound end is no exact time, so with no other finished goal the line has no timing.
  const untimed = goalStats([row(EXECUTING, 100, null), row(SUCCEEDED, 50, 60, true)], 0, 103)
  expect([untimed.timing, untimed.slow]).toEqual([null, 0])
  expect(statsText(untimed)).toBe('2 goals · 1 running · 1 ok · 0 canceled · 0 failed')
  expect(goalStats([], 5, 0)).toMatchObject({ calls: 0, timing: null })
})

test('W1205 a goal over slowAfter is slow, 0 never; each slow running goal is one slow finding until it ends; slowAfter round-trips in the URL', () => {
  const running = { ...row(EXECUTING, 100, null), id: '467971'.padEnd(32, 'a') }
  expect(isSlow(running, 5, 105.1)).toBe(true)
  expect(isSlow(running, 5, 104.9)).toBe(false)
  expect(isSlow(running, 0, 1e9)).toBe(false)
  const done = row(SUCCEEDED, 50, 60)
  expect(slowFindings('/move_action', [running, done, { ...running, id: 'f'.repeat(32), gone: true }], 5, 112.34)).toEqual([{
    check: 'slow', severity: 'info', subject: '/move_action', related: [], writers: [], readers: [], participants: [],
    detail: 'goal 467971 running for 12.3 s, over 5 s',
  }])
  expect(slowFindings('/move_action', [{ ...running, status: SUCCEEDED, end: 113 }], 5, 120)).toEqual([])
  expect(slowFindings('/move_action', [running], 0, 120)).toEqual([])
  expect(DEFAULTS.slowAfter).toBe(5)
  expect(parseSettings('slowAfter=30').slowAfter).toBe(30)
  expect(parseSettings('slowAfter=0').slowAfter).toBe(0)
  expect(parseSettings('slowAfter=7').slowAfter).toBe(5)
  expect(parseSettings(settingsQuery({ ...DEFAULTS, slowAfter: 60 })).slowAfter).toBe(60)
})
