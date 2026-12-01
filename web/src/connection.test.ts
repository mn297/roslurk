import { afterEach, expect, test, vi } from 'vitest'
import { connect, type ConnectionState } from './connection'
import { PageRequests } from './requests'
import { isRefused, isScan, isStart, type Rates, type Refused, type Sample } from './wire'
import { FakeSocket, START, SendingSocket, chatterBytes, loadScan, loadSnapshot, sampleFrame } from './testFixtures'

const BUSY: Refused = JSON.parse(
  '{"type":"refused","schema":1,"address":"0:lo","reason":"busy","held_by":"dds:0:eno1",' +
    '"text":"domain 0 is open as dds:0:eno1 in another page"}',
)

afterEach(() => {
  FakeSocket.made = []
  vi.useRealTimers()
})

test('W16 a valid snapshot passes, an invalid text does not', () => {
  const states: ConnectionState[] = []
  const snapshots: unknown[] = []
  connect('ws://x/ws', (s) => snapshots.push(s), (s) => states.push(s), FakeSocket)
  const socket = FakeSocket.made[0]
  socket.onopen!({})
  socket.onmessage!({ data: JSON.stringify(loadSnapshot('snapshot_small.json')) })
  socket.onmessage!({ data: 'not a snapshot' })
  socket.onmessage!({ data: JSON.stringify({ type: 'snapshot', schema: 2 }) })
  expect(states).toEqual(['live'])
  expect(snapshots).toHaveLength(1)
})

test('W17 a closed socket reports disconnected and reopens after 2 s', () => {
  vi.useFakeTimers()
  const states: ConnectionState[] = []
  const stop = connect('ws://x/ws', () => {}, (s) => states.push(s), FakeSocket)
  FakeSocket.made[0].onopen!({})
  FakeSocket.made[0].onclose!({})
  expect(states).toEqual(['live', 'disconnected'])
  vi.advanceTimersByTime(1999)
  expect(FakeSocket.made).toHaveLength(1)
  vi.advanceTimersByTime(1)
  expect(FakeSocket.made).toHaveLength(2)
  expect(states.at(-1)).toBe('disconnected')
  stop()
  expect(FakeSocket.made).toHaveLength(2) // stopping does not reconnect
})

test('W404 the guards, and a refusal stops the reconnect unless the domain is busy', () => {
  expect([isStart(START), isScan(loadScan()), isRefused(BUSY), isStart({ type: 'start', schema: 2 })]).toEqual([true, true, true, false])
  expect(isScan({ type: 'scan', schema: 1 })).toBe(false)
  vi.useFakeTimers()
  const refusals: Refused[] = []
  const states: string[] = []
  const stop = connect('ws://x/ws?on=0:lo', () => {}, (state) => states.push(state), FakeSocket, { onRefused: (r) => refusals.push(r) })
  FakeSocket.made[0].onopen!({})
  FakeSocket.made[0].onmessage!({ data: JSON.stringify(BUSY) })
  FakeSocket.made[0].onclose!({})
  vi.advanceTimersByTime(2000)
  expect(FakeSocket.made).toHaveLength(2)
  const bad = { ...BUSY, address: 'abc', reason: 'bad_address', held_by: null, text: "bad address 'abc'" }
  FakeSocket.made[1].onopen!({})
  FakeSocket.made[1].onmessage!({ data: JSON.stringify(bad) })
  FakeSocket.made[1].onclose!({})
  vi.advanceTimersByTime(10_000)
  expect(FakeSocket.made).toHaveLength(2)
  expect(refusals.map((r) => r.reason)).toEqual(['busy', 'bad_address'])
  expect(states).toEqual(['live', 'waiting', 'refused'])
  stop()
})

test('W408 a busy domain reports waiting until a snapshot shows it came free', () => {
  vi.useFakeTimers()
  const states: ConnectionState[] = []
  const snapshots: unknown[] = []
  const busy = { type: 'refused', schema: 1, address: 'dds:0:eno1', reason: 'busy', held_by: 'dds:0', text: 'domain 0 is open as dds:0 in another page' }
  const stop = connect('ws://x/ws?on=dds:0:eno1', (s) => snapshots.push(s), (s) => states.push(s), FakeSocket)
  FakeSocket.made[0].onopen!({})
  FakeSocket.made[0].onmessage!({ data: JSON.stringify(busy) })
  FakeSocket.made[0].onclose!({})
  expect(states).toEqual(['live', 'waiting'])
  vi.advanceTimersByTime(2000)
  FakeSocket.made[1].onopen!({})
  expect(states).toEqual(['live', 'waiting'])
  FakeSocket.made[1].onmessage!({ data: JSON.stringify(loadSnapshot('snapshot_small.json')) })
  expect(states).toEqual(['live', 'waiting', 'live'])
  expect(snapshots).toHaveLength(1)
  stop()
})

test('W501 a doctor frame reaches onDoctor only, and a snapshot frame onSnapshot only', () => {
  const doctors: unknown[] = []
  const snapshots: unknown[] = []
  const others: unknown[] = []
  const doctor = {
    type: 'doctor', schema: 1, source: { transport: 'fake', domain: null }, checks: ['types'],
    counts: { error: 0, warning: 0, info: 0 }, hidden: 0, findings: [],
  }
  connect('ws://x/ws', (s) => snapshots.push(s), () => {}, FakeSocket, {
    onDoctor: (d) => doctors.push(d),
    onRates: (r) => others.push(r),
    onDefinitions: (d) => others.push(d),
    onRefused: (r) => others.push(r),
  })
  const socket = FakeSocket.made[0]
  socket.onopen!({})
  socket.onmessage!({ data: JSON.stringify(doctor) })
  socket.onmessage!({ data: JSON.stringify(loadSnapshot('snapshot_small.json')) })
  socket.onmessage!({ data: JSON.stringify({ ...doctor, schema: 2 }) })
  expect(doctors).toEqual([doctor])
  expect(snapshots).toHaveLength(1)
  expect(others).toEqual([])
})

test('W1041 define goes at once, also while a past view holds the topics, and each type again after a reopen', () => {
  const sent: string[] = []
  const requests = new PageRequests((text) => sent.push(text))
  const define = (type: string) => `{"type":"define","schema":1,"ros_type":"${type}"}`
  requests.hold(true)
  sent.length = 0
  for (const type of ['a/srv/B', 'a/action/C', 'a/srv/B']) requests.define(type)
  expect(sent).toEqual([define('a/srv/B'), define('a/action/C'), define('a/srv/B')])
  sent.length = 0
  requests.resend()
  expect(sent.slice(0, 2)).toEqual([define('a/srv/B'), define('a/action/C')])
  expect(sent.slice(2).map((text) => JSON.parse(text).type)).toEqual(['inspect', 'watch'])
})

test('W303 inspect goes at once, watch 500 ms after the last pan, both again after a reopen', () => {
  vi.useFakeTimers()
  const rates: Rates[] = []
  const samples: Sample[] = []
  let requests: PageRequests | undefined
  const connection = connect('ws://x/ws', () => {}, () => {}, SendingSocket, {
    onRates: (r) => rates.push(r),
    onSample: (s) => samples.push(s),
    onOpen: () => requests!.resend(),
  })
  requests = new PageRequests(connection.send)
  const first = FakeSocket.made[0] as SendingSocket
  expect(first.binaryType).toBe('arraybuffer')
  requests.ask('/chatter') // before the open: dropped, and sent again on open
  expect(first.sent).toEqual([])
  first.onopen!({})
  expect(first.sent).toEqual(['{"type":"inspect","schema":1,"topic":"/chatter"}', '{"type":"watch","schema":1,"topics":[]}'])
  first.sent = []

  requests.ask('/joint_states')
  expect(first.sent).toEqual(['{"type":"inspect","schema":1,"topic":"/joint_states"}'])
  requests.ask('/joint_states')
  expect(first.sent).toHaveLength(1) // the same topic is not sent twice
  requests.watch(['/a'])
  vi.advanceTimersByTime(100)
  requests.watch(['/a', '/b'])
  vi.advanceTimersByTime(100)
  requests.watch(['/b', '/a'])
  vi.advanceTimersByTime(499)
  expect(first.sent).toHaveLength(1)
  vi.advanceTimersByTime(1)
  expect(first.sent.at(-1)).toBe('{"type":"watch","schema":1,"topics":["/b","/a"]}')
  requests.watch(['/b', '/a'])
  vi.advanceTimersByTime(600)
  expect(first.sent).toHaveLength(2) // an unchanged list is not sent again

  first.onmessage!({ data: '{"type":"rates","schema":1,"subscribing":true,"subscribed":0,"budget":{"msgs":1,"bytes":1,"readers":1},"used":{"msgs":0,"bytes":0},"topics":[]}' })
  const bytes = chatterBytes()
  first.onmessage!({ data: sampleFrame({ type: 'sample', schema: 1, topic: '/joint_states', ros_type: 'x/msg/Y', type_hash: null, received: 1, size: bytes.length }, bytes) })
  expect(rates).toHaveLength(1)
  expect(samples.map((s) => s.header.topic)).toEqual(['/joint_states'])

  first.onclose!({})
  connection.send('{"type":"inspect","schema":1,"topic":null}') // closed: dropped
  vi.advanceTimersByTime(2000)
  const second = FakeSocket.made[1] as SendingSocket
  expect(second.sent).toEqual([])
  second.onopen!({})
  expect(second.sent).toEqual([
    '{"type":"inspect","schema":1,"topic":"/joint_states"}',
    '{"type":"watch","schema":1,"topics":["/b","/a"]}',
  ])
  connection()
})
