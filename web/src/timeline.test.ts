import ELK from 'elkjs/lib/elk.bundled.js'
import { readFileSync } from 'node:fs'
import { afterEach, expect, test, vi } from 'vitest'
import { cardLayoutKey, layoutCards } from './cardLayout'
import { rateText } from './rates'
import { GraphSession } from './session'
import { CHOICES, DEFAULTS, GROUPS } from './settings'
import { FakeSocket, SendingSocket, build, cardSnapshot, chatterBytes, loadSnapshot, sampleFrame } from './testFixtures'
import {
  STALE_TEXT, axisEnd, changeWords, clockDateText, clockText, folded, markEntry, marks, pastSelection, pastText, place, replayText,
  staleCards, step,
} from './timeline'
import {
  inspectText, watchText, type Change, type ChangesMessage, type HistoryEntry, type HistoryMessage, type RecordingMessage, type StaleNote,
} from './wire'

const SOURCE = { transport: 'fake', domain: null } as const
const T0 = 1795960920 // s since 1970

const change = (op: Change['op'], kind: Change['kind'], name: string, role: Change['role'] = null, node: string | null = null): Change => ({
  op, kind, name, role, node, before: [], after: [], key: role === null ? `${kind}:${name}` : `${kind}:${name}:${role}:${node ?? ''}`,
})
const counts = (changes: Change[]) => ({
  added: changes.filter((c) => c.op === 'added').length,
  removed: changes.filter((c) => c.op === 'removed').length,
  changed: changes.filter((c) => c.op === 'changed').length,
})
const entry = (seq: number, changes: Change[] = [change('added', 'node', `/n${seq}`)]): HistoryEntry => ({
  seq, time: T0 + seq, counts: counts(changes), participants: [], changes,
})
const historyOf = (entries: HistoryEntry[], limit = 1000): HistoryMessage => ({ type: 'history', schema: 1, source: SOURCE, limit, entries })
const changesOf = (e: HistoryEntry): ChangesMessage => ({ type: 'changes', schema: 1, source: SOURCE, hidden: 0, ...e })

/** Make a session on a recording socket that the test opens. */
function session() {
  const s = new GraphSession('ws://x/ws', { socket: SendingSocket })
  s.start()
  const socket = FakeSocket.made.at(-1) as SendingSocket
  socket.onopen!({})
  socket.onmessage!({ data: JSON.stringify(cardSnapshot()) })
  const send = (message: object) => socket.onmessage!({ data: JSON.stringify(message) })
  return { s, socket, send }
}

const seqs = (s: GraphSession) => s.timeline.entries().map((e) => e.seq)

afterEach(() => {
  FakeSocket.made = []
  vi.useRealTimers()
})

test('W813 the session holds the history, appends each change, keeps the newest `limit`, and a new history replaces it', () => {
  vi.useFakeTimers()
  const { s, socket, send } = session()
  send(historyOf([entry(1, []), entry(2), entry(3)], 3))
  expect(seqs(s)).toEqual([1, 2, 3])
  expect(s.timeline.limit()).toBe(3)
  send(changesOf(entry(4)))
  send(changesOf(entry(5)))
  expect(seqs(s)).toEqual([3, 4, 5])
  send(changesOf(entry(5))) // not newer than the newest entry
  expect(seqs(s)).toEqual([3, 4, 5])
  send(historyOf([entry(7)], 3))
  expect(seqs(s)).toEqual([7])

  // After a reopen, a change that comes before the socket's history waits for it, and stays when it is newer.
  socket.onclose!({})
  expect(FakeSocket.made.at(-1)).toBe(socket) // reopens only after 2 s
  vi.advanceTimersByTime(2000)
  const second = FakeSocket.made.at(-1) as SendingSocket
  expect(second).not.toBe(socket)
  second.onopen!({})
  second.onmessage!({ data: JSON.stringify(changesOf(entry(9))) })
  expect(seqs(s)).toEqual([7])
  second.onmessage!({ data: JSON.stringify(historyOf([entry(8)], 3)) })
  expect(seqs(s)).toEqual([8, 9])

  // An early change that the history then holds too is dropped, not appended a second time.
  second.onclose!({})
  vi.advanceTimersByTime(2000)
  const third = FakeSocket.made.at(-1) as SendingSocket
  expect(third).not.toBe(second)
  third.onopen!({})
  third.onmessage!({ data: JSON.stringify(changesOf(entry(8))) })
  third.onmessage!({ data: JSON.stringify(historyOf([entry(7), entry(8)], 3)) })
  expect(seqs(s)).toEqual([7, 8])
  s.stop()
})

const ROSOUT = [change('added', 'topic', '/rosout', 'publisher', '/n4')]
const NOTE: StaleNote = { time: T0 + 2.5, participant: 'p'.repeat(32), nodes: ['/n2'], label: 'n2[1002] on robot' }

test('W814 one mark per entry with a change the page shows and one per stale note, in time order', () => {
  const entries = [entry(1), entry(2), entry(3), entry(4, ROSOUT)]
  const shown = marks(entries, [NOTE], false)
  expect(shown.map((m) => [m.kind, m.time])).toEqual([['change', T0 + 2], ['stale', T0 + 2.5], ['change', T0 + 3]])
  expect(shown[0]).toMatchObject({ seq: 2, words: ['+ node /n2'] })
  expect(shown[1]).toMatchObject({ seq: null, words: ['process ended: n2[1002] on robot (/n2)'] })
  expect(marks(entries, [], true).map((m) => m.seq)).toEqual([2, 3, 4]) // with infra shown, /rosout counts
  // A node that came brings its links: the node's line says it, and the links fold.
  const late = [change('added', 'node', '/late'), change('added', 'topic', '/chatter', 'subscriber', '/late')]
  expect(marks([entry(1), entry(2, late)], [], false)[0].words).toEqual(['+ node /late'])
  // A change on a service gets no mark: the page draws no service.
  expect(marks([entry(1), entry(2, [change('added', 'service', '/s')])], [], false)).toEqual([])
})

test('W814 the words of a change name its op, its kind or role, its name and its node', () => {
  const restart = { ...change('changed', 'node', '/talker'), before: ['a'], after: ['b'] }
  const second = { ...change('changed', 'node', '/talker'), before: ['a'], after: ['a', 'b'] }
  const gone = { ...change('changed', 'node', '/talker'), before: ['a', 'b'], after: ['b'] }
  const types = { ...change('changed', 'topic', '/t'), before: ['A'], after: ['A', 'B'] }
  const count = { ...change('changed', 'topic', '/t', 'publisher', '/x'), before: ['T r v'], after: ['T r v', 'T r v'] }
  expect([restart, second, gone, types, count].map(changeWords)).toEqual([
    '~ node /talker restarted', '~ node /talker second process', '~ node /talker process gone',
    '~ topic /t types: A -> A, B', '~ pub /t /x 1 -> 2 endpoints',
  ])
  expect(changeWords(change('removed', 'topic', '/t', 'subscriber', null))).toBe('- sub /t ?')
  expect(changeWords(change('added', 'action', '/move', 'server', '/x'))).toBe('+ server /move /x')
})

test('W823 the page folds the changes of the parity fixture as Python does', () => {
  type Case = { name: string; changes: Change[]; folded: string[] }
  const fixture: { cases: Case[] } = JSON.parse(readFileSync(new URL('../../tests/fixtures/changes_fold.json', import.meta.url), 'utf8'))
  expect(fixture.cases).toHaveLength(6)
  for (const c of fixture.cases) {
    expect([...folded(c.changes)].map((f) => f.key).sort(), c.name).toEqual(c.folded)
  }
})

test('W821 the settings group Timeline holds five fields, and none changes a card size or the layout', async () => {
  const timeline = GROUPS.find(([name]) => name === 'Timeline')
  expect(GROUPS.at(-1)).toBe(timeline)
  expect(timeline![1]).toEqual(['timeline', 'timelineSide', 'pastTint', 'pastNext', 'staleMarks'])
  expect(timeline![1].map((field) => [field, CHOICES[field]])).toEqual([
    ['timeline', [true, false]], ['timelineSide', ['bottom', 'top']], ['pastTint', [true, false]], ['pastNext', [true, false]],
    ['staleMarks', [true, false]],
  ])
  expect(timeline![1].map((field) => DEFAULTS[field])).toEqual([true, 'bottom', true, true, true])
  const big = loadSnapshot('snapshot_300.json')
  const on = build({ timeline: true, timelineSide: 'top', pastTint: true, pastNext: true, staleMarks: true }, big)
  const off = build({ timeline: false, timelineSide: 'bottom', pastTint: false, pastNext: false, staleMarks: false }, big)
  expect(on.cards.map((c) => [c.id, c.width, c.height])).toEqual(off.cards.map((c) => [c.id, c.width, c.height]))
  expect(cardLayoutKey(on, 'normal')).toBe(cardLayoutKey(off, 'normal'))
  const elk = new ELK()
  const [a, b] = [await layoutCards(on, elk, 'normal'), await layoutCards(off, elk, 'normal')]
  expect([...a.rects]).toEqual([...b.rects])
})

test('W1049 a click on a change mark opens its own entry, the newest too; a stale note opens the entry of its time', () => {
  const entries = [entry(1), entry(2), entry(3), entry(4, ROSOUT)]
  const shown = marks(entries, [NOTE], false)
  expect(shown.map((m) => markEntry(entries, m)?.seq)).toEqual([2, 2, 3]) // the note at T0 + 2.5 opens the graph of then
  expect(markEntry(entries.slice(2), shown[0])).toBeNull() // the history no longer holds the mark's entry
  const newest = marks(entries, [], true).at(-1)!
  expect(markEntry(entries, newest)).toBe(entries[3]) // a past view of the newest entry, not the live view
})

test('W815 the steps walk one entry and forward from the newest is live', () => {
  const entries = [entry(1), entry(2), entry(3), entry(4, ROSOUT)]
  expect(step(entries, 4, -1)).toBe(entries[2])
  expect(step(entries, 4, 1)).toBe('live')
  expect(step(entries, 2, 1)).toBe(entries[2])
  expect(step(entries, 1, -1)).toBe(entries[0]) // the oldest entry stays
  expect(step(entries, null, -1)).toBe(entries[2]) // back from live: the newest entry is the live graph
  expect(step(entries, null, 1)).toBe('live')
  expect(step([entry(1)], null, -1)).toBe('live')
})

const pastSnapshot = () => ({ ...cardSnapshot(), seq: 2 })
const PAST_DOCTOR = {
  type: 'doctor', schema: 1, source: SOURCE, checks: [], counts: { error: 0, warning: 0, info: 0 }, hidden: 0, findings: [],
}

/** Answer the session's reads of a kept snapshot and its findings, and record each URL; `missing` answers 404. */
function fakeFetch(missing = false) {
  const urls: string[] = []
  const answer = async (url: string) => {
    urls.push(url)
    const body = url.includes('/api/doctor') ? PAST_DOCTOR : pastSnapshot()
    return { ok: !missing, status: missing ? 404 : 200, json: async () => body }
  }
  return { urls, answer }
}

/** Make a session with a history of entries 1 to 3 on a recording socket, the page asking for `/chatter` and a window. */
function historySession(missing = false) {
  const fetched = fakeFetch(missing)
  const s = new GraphSession('ws://host:8767/ws?on=dds%3A71', { socket: SendingSocket, fetch: fetched.answer })
  s.start()
  const socket = FakeSocket.made.at(-1) as SendingSocket
  socket.onopen!({})
  const send = (message: object) => socket.onmessage!({ data: JSON.stringify(message) })
  send(cardSnapshot())
  send(historyOf([entry(1, []), entry(2), entry(3)]))
  return { s, socket, send, fetched }
}

test('W817 Esc returns to live and names the topics again; a change in a past view adds its mark and keeps the view', async () => {
  const { s, socket, send, fetched } = historySession()
  s.ask('/chatter')
  await s.showPast(2)
  expect(fetched.urls).toEqual(['http://host:8767/api/snapshot?on=dds%3A71&seq=2', 'http://host:8767/api/doctor?on=dds%3A71&seq=2'])
  expect(s.timeline.past()).toMatchObject({ seq: 2, time: T0 + 2, snapshot: pastSnapshot(), doctor: PAST_DOCTOR })
  send(changesOf(entry(4)))
  expect(marks(s.timeline.entries(), [], false)).toHaveLength(3)
  expect(s.timeline.past()?.seq).toBe(2)
  socket.sent = []
  s.showLive()
  expect(s.timeline.past()).toBeNull()
  expect(socket.sent).toContain('{"type":"inspect","schema":1,"topic":"/chatter"}')
  s.stop()
})

const LIVE_DOCTOR = { ...PAST_DOCTOR, counts: { error: 1, warning: 0, info: 0 } }
const ratesOf = (hz: number) => ({
  type: 'rates', schema: 1, subscribing: true, subscribed: 1, budget: { msgs: 5000, bytes: 4000000, readers: 200 }, used: { msgs: hz, bytes: 0 },
  topics: [{ topic: '/joint_states', state: 'counting', hz, bytes_per_s: 6000, matched: 1 }],
})
const chatterSample = () =>
  sampleFrame({ type: 'sample', schema: 1, topic: '/chatter', ros_type: 'std_msgs/msg/String', type_hash: null, received: 1, size: chatterBytes().length }, chatterBytes())

test('W816 a past view names no topic, shows no rate, no message and no silent check, and says not live: with its time', async () => {
  const { s, socket, send } = historySession()
  s.ask('/chatter')
  send(LIVE_DOCTOR)
  send(ratesOf(50))
  socket.onmessage!({ data: chatterSample() })
  expect(rateText(s.rates.entry('/joint_states')).text).toBe('50 Hz')
  expect(s.samples.latest('/chatter')).toBeDefined()
  socket.sent = []
  await s.showPast(2)
  expect(socket.sent).toEqual([inspectText(null), watchText([])])
  expect(rateText(s.rates.entry('/joint_states')).text).toBe('')
  expect(s.samples.latest('/chatter')).toBeUndefined()
  expect(s.doctor.latest()).toEqual(PAST_DOCTOR)
  send(ratesOf(40))
  send(LIVE_DOCTOR)
  socket.onmessage!({ data: chatterSample() })
  expect(rateText(s.rates.entry('/joint_states')).text).toBe('')
  expect(s.samples.latest('/chatter')).toBeUndefined()
  expect(s.doctor.latest()).toEqual(PAST_DOCTOR)
  expect(pastText(s.timeline.past()!.time)).toMatch(/^not live: \d\d:\d\d:\d\d \d{4}-\d\d-\d\d$/)
  s.showLive()
  expect(s.doctor.latest()).toEqual(LIVE_DOCTOR)
  s.stop()
})

test('W819 a past view keeps a selection its snapshot holds, and says not in the graph at TIME for one it lacks', () => {
  const past = loadSnapshot('snapshot_small.json') // the first frame: no /demo/late_node
  const view = build({}, past)
  const gone = pastSelection(view, past, 'node:/demo/late_node', DEFAULTS, T0)
  expect(gone.facts).toBeNull()
  expect(gone.missing).toBe(`not in the graph at ${clockText(T0)}`)
  const talker = pastSelection(view, past, 'node:/demo/talker', DEFAULTS, T0)
  expect(talker.missing).toBeNull()
  expect(talker.facts).toMatchObject({ kind: 'node', id: '/demo/talker' })
})

test('W822 a past snapshot that answers 404, or a socket that closes, returns to live and says so once', async () => {
  const lost = historySession(true)
  await lost.s.showPast(2)
  expect(lost.s.timeline.past()).toBeNull()
  expect(lost.s.timeline.notice()).toBe(`the history no longer holds ${clockText(T0 + 2)}`)
  lost.s.stop()

  const { s, socket } = historySession()
  await s.showPast(3)
  expect(s.timeline.past()?.seq).toBe(3)
  expect(s.timeline.notice()).toBeNull()
  socket.sent = []
  socket.onclose!({})
  expect(s.timeline.past()).toBeNull()
  expect(s.timeline.notice()).toBe(`the history no longer holds ${clockText(T0 + 3)}`)
  s.stop()
})

test('W820 a node whose every participant is stale gets the stale look while staleMarks is on; one live participant keeps it off', () => {
  const snapshot = cardSnapshot()
  snapshot.nodes.find((n) => n.id === '/viz')!.participants.push('P1') // /viz runs in P2 and in P1
  const view = build({}, snapshot)
  const stale = new Set(['P1'])
  expect([...staleCards(view, snapshot, stale, DEFAULTS)].sort()).toEqual(['node:/ctrl/broadcaster', 'node:/ctrl/manager'])
  expect(staleCards(view, snapshot, stale, { ...DEFAULTS, staleMarks: false })).toEqual(new Set())
  expect(staleCards(view, snapshot, new Set(), DEFAULTS)).toEqual(new Set())
  expect(STALE_TEXT).toBe('process ended, still announced')
})

test('W822 a page of serve --from FILE has no live view: the recording line names what it shows and since when', () => {
  const { s, send } = historySession()
  expect(s.timeline.recording()).toBeNull()
  const recording = { type: 'recording', schema: 1, source: { transport: 'dds', domain: 71 }, address: 'dds:71', started: T0 }
  send(recording)
  expect(s.timeline.recording()).toEqual(recording)
  expect(replayText(s.timeline.recording()!)).toBe(`replay: dds:71 recorded from ${clockText(T0)} ${clockDateText(T0).slice(9)}`)
  expect(replayText({ ...recording, address: null } as RecordingMessage)).toMatch(/^replay: dds:71 recorded from /)
  s.stop()
})

test('W982 a replay\'s axis ends at its newest entry, a live page\'s at now', () => {
  const T = 1779960000 // s since 1970: May 2026
  const entries = [entry(0), entry(60), entry(180)].map((e, i) => ({ ...e, time: T + [0, 60, 180][i] }))
  const shown = marks(entries, [], false)
  const weekLater = T + 7 * 24 * 3600
  const replayEnd = axisEnd(weekLater, entries.at(-1)!.time, shown, null, true)
  expect(replayEnd).toBe(T + 180)
  expect(shown.map((m) => Math.round(place(m.time, T, replayEnd)))).toEqual([33, 100])
  expect(axisEnd(weekLater, entries.at(-1)!.time, shown, T + 60, true)).toBe(T + 180) // a past view moves no end
  expect(axisEnd(weekLater, entries.at(-1)!.time, shown, null, false)).toBe(weekLater)
  // On a live page every mark of an old history sits at the start: the reason a replay ends at its own newest time.
  expect(shown.map((m) => place(m.time, T, weekLater)).every((left) => left < 0.1)).toBe(true)
  expect(axisEnd(T + 10, T + 180, shown, T + 200, false)).toBe(T + 200)
  expect(axisEnd(weekLater, null, [], null, true)).toBe(weekLater) // no entry yet: the live rule
})
