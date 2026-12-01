import ELK from 'elkjs/lib/elk.bundled.js'
import { afterEach, expect, test, vi } from 'vitest'
import { layoutBounds, layoutCards } from './cardLayout'
import { doctorFilters } from './doctor'
import { GraphSession } from './session'
import { DEFAULTS } from './settings'
import type { RoslurkHook } from './testHook'
import { FakeSocket, SendingSocket, build, cardSnapshot, chatterBytes, sampleFrame } from './testFixtures'
import { visibleTopics } from './watch'
import { watchText, type DoctorMessage, type Rates } from './wire'

const URL = 'ws://x/ws?on=dds%3A0'
const BUSY = '{"type":"refused","schema":1,"address":"dds:0","reason":"busy","held_by":"dds:0:eno1","text":"domain 0 is open as dds:0:eno1 in another page"}'
const DOCTOR: DoctorMessage = {
  type: 'doctor', schema: 1, source: { transport: 'fake', domain: null }, checks: [], counts: { error: 0, warning: 0, info: 0 }, hidden: 0,
  findings: [],
}
const rates = (topics: Rates['topics'], subscribed = 1): Rates => ({
  type: 'rates', schema: 1, subscribing: true, subscribed, budget: { msgs: 5000, bytes: 4000000, readers: 200 }, used: { msgs: 0, bytes: 0 }, topics,
})
const sample = (topic: string) =>
  sampleFrame({ type: 'sample', schema: 1, topic, ros_type: 'std_msgs/msg/String', type_hash: null, received: 1, size: chatterBytes().length }, chatterBytes())

/** Make a session on a recording socket, with the hook's patches merged into one record. */
function session() {
  const hook: Partial<RoslurkHook> = {}
  const s = new GraphSession(URL, { socket: SendingSocket, hook: (patch) => Object.assign(hook, patch) })
  let wakes = 0
  s.subscribe(() => {
    wakes += 1
  })
  return { s, hook, wakes: () => wakes, socket: () => FakeSocket.made.at(-1) as SendingSocket }
}

afterEach(() => {
  FakeSocket.made = []
  vi.useRealTimers()
})

test('W613 the session opens its socket on start and holds the state, the newest snapshot and the refusal; stop ends it', () => {
  vi.useFakeTimers()
  const { s, wakes, socket } = session()
  expect(s.view()).toEqual({ state: 'connecting', snapshot: null, refused: null })
  expect(FakeSocket.made).toHaveLength(0) // made, not started: no socket yet
  s.start()
  expect(socket().url).toBe(URL)
  socket().onopen!({})
  expect(s.view().state).toBe('live')
  socket().onmessage!({ data: BUSY })
  expect(s.view()).toMatchObject({ state: 'waiting', snapshot: null, refused: { reason: 'busy' } })
  const snapshot = cardSnapshot()
  socket().onmessage!({ data: JSON.stringify(snapshot) })
  const shown = s.view()
  expect(shown).toEqual({ state: 'live', snapshot, refused: null }) // a snapshot shows the domain came free
  expect(s.view()).toBe(shown) // one object until the next change
  expect(wakes()).toBeGreaterThanOrEqual(3) // the open, the refusal and the snapshot
  socket().onmessage!({ data: JSON.stringify(DOCTOR) })
  expect(s.doctorMessage()).toEqual(DOCTOR)

  s.stop()
  vi.advanceTimersByTime(10_000)
  expect(FakeSocket.made).toHaveLength(1) // stopping does not reconnect
  expect(s.view().state).toBe('live')
})

test('W614 the session feeds its stores: rates reach the doctor store with no copy by the page; samples of the asked topic only', () => {
  const { s, hook, socket } = session()
  s.start()
  socket().onopen!({})
  const snapshot = cardSnapshot()
  socket().onmessage!({ data: JSON.stringify(snapshot) })
  s.doctor.setInput({ view: null, snapshot, filters: doctorFilters(''), settings: DEFAULTS })
  socket().onmessage!({ data: JSON.stringify(DOCTOR) })
  expect(s.doctor.view()!.findings).toEqual([])
  const silent = { topic: '/joint_states', state: 'silent', hz: null, bytes_per_s: null, matched: 1 } as const
  socket().onmessage!({ data: JSON.stringify(rates([silent], 2)) })
  expect(s.rates.entry('/joint_states')).toEqual(silent)
  expect(s.doctor.view()!.findings.map((f) => `${f.check} ${f.subject}`)).toEqual(['silent /joint_states'])
  expect(hook.subscribed).toBe(2)
  expect(hook.doctor).toMatchObject({ messages: 1, findings: ['silent /joint_states'], counts: { error: 0, warning: 0, info: 1 } })

  s.ask('/chatter')
  socket().onmessage!({ data: sample('/chatter') })
  socket().onmessage!({ data: sample('/other') })
  expect(s.samples.latest('/chatter')?.header.topic).toBe('/chatter')
  expect(s.samples.latest('/other')).toBeUndefined()
  expect(hook.samples).toBe(2)
  const texts = { type: 'definitions', schema: 1, ros_type: 'std_msgs/msg/String', source: null, texts: { 'std_msgs/msg/String': 'string data\n' } }
  socket().onmessage!({ data: JSON.stringify(texts) })
  expect(s.definitions.texts('std_msgs/msg/String')).toEqual(texts)
  s.ask(null)
  expect(s.samples.latest('/chatter')).toBeUndefined()
  s.stop()
})

test('W615 ask goes at once; the window list goes 500 ms after the window, from the newest snapshot; both again after a reopen', async () => {
  const snapshot = cardSnapshot()
  const view = build({}, snapshot)
  const layout = await layoutCards(view, new ELK(), 'normal')
  const window = layoutBounds(view, layout)
  const topics = visibleTopics(view, layout, window, snapshot, 'normal')
  expect(topics.length).toBeGreaterThan(3)
  vi.useFakeTimers()
  const { s, socket } = session()
  s.start()
  const first = socket()
  s.ask('/chatter') // before the open: sent on open
  expect(first.sent).toEqual([])
  first.onopen!({})
  expect(first.sent).toEqual(['{"type":"inspect","schema":1,"topic":"/chatter"}', '{"type":"watch","schema":1,"topics":[]}'])
  first.onmessage!({ data: JSON.stringify(snapshot) })
  first.sent = []

  s.setWatch(true, 'normal')
  s.setWindow(window, view, layout)
  vi.advanceTimersByTime(499)
  expect(first.sent).toEqual([])
  vi.advanceTimersByTime(1)
  expect(first.sent).toEqual([watchText(topics)])
  s.setWatch(false, 'normal') // no row and no table shows a rate: the page names no topic
  vi.advanceTimersByTime(500)
  expect(first.sent).toEqual([watchText(topics), watchText([])])
  s.setWatch(true, 'normal')
  vi.advanceTimersByTime(500)
  s.ask('/joint_states')
  expect(first.sent.slice(2)).toEqual([watchText(topics), '{"type":"inspect","schema":1,"topic":"/joint_states"}'])

  first.onclose!({})
  vi.advanceTimersByTime(2000)
  const second = socket()
  expect(second).not.toBe(first)
  second.onopen!({})
  expect(second.sent).toEqual(['{"type":"inspect","schema":1,"topic":"/joint_states"}', watchText(topics)])
  s.stop()
})
