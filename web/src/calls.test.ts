import { afterEach, expect, test, vi } from 'vitest'
import { CLOSED_TEXT, CallStore, NOT_LIVE_TEXT, NO_REQUEST_TEXT, PAST_TEXT, callOff } from './calls'
import { connect } from './connection'
import { GraphSession } from './session'
import { CHOICES, DEFAULTS, GROUPS, parseSettings, settingsQuery } from './settings'
import { FakeSocket, SendingSocket, chatterBytes, sampleFrame } from './testFixtures'
import { READS, callText, parseReplyFrame, type Reply, type ReplyHeader, type Sample } from './wire'

const HEADER: ReplyHeader = {
  type: 'reply', schema: 1, id: 7, service: '/add_two_ints', ros_type: 'example_interfaces/srv/AddTwoInts_Response',
  type_hash: null, error: null, matched: true, seconds: 0.021, size: 12,
}
const RESPONSE = new Uint8Array([0, 1, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0])

const replyOf = (id: number, service = '/add_two_ints'): Reply => ({ header: { ...HEADER, id, service }, bytes: RESPONSE })

afterEach(() => {
  FakeSocket.made = []
})

test('W1149 callText writes the call message with the request in standard base64, keys in the wire order', () => {
  expect(callText(7, '/add_two_ints', 'example_interfaces/srv/AddTwoInts', new Uint8Array([0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0]))).toBe(
    '{"type":"call","schema":1,"id":7,"service":"/add_two_ints","ros_type":"example_interfaces/srv/AddTwoInts",' +
      '"request":"AAEAAAEAAAAAAAAAAgAAAAAAAAA="}',
  )
  const bytes = Uint8Array.from({ length: 65536 }, (_, i) => i % 256)
  const request: string = JSON.parse(callText(1, '/s', 'a/srv/B', bytes)).request
  expect(Uint8Array.from(atob(request), (c) => c.charCodeAt(0))).toEqual(bytes)
})

test('W1149 parseReplyFrame reads a reply frame as the server writes it, and returns null for a sample or a broken frame', () => {
  expect(READS.reply).toEqual([1])
  const reply = parseReplyFrame(sampleFrame(HEADER, RESPONSE))
  expect(reply?.header).toEqual(HEADER)
  expect([...reply!.bytes]).toEqual([...RESPONSE])
  const failed = { ...HEADER, error: 'no server answers /add_two_ints', matched: false, size: 0 }
  expect(parseReplyFrame(sampleFrame(failed, new Uint8Array()))).toMatchObject({ header: failed, bytes: new Uint8Array() })
  const sample = { type: 'sample', schema: 1, topic: '/chatter', ros_type: 'std_msgs/msg/String', type_hash: null, received: 1, size: chatterBytes().length }
  expect(parseReplyFrame(sampleFrame(sample, chatterBytes()))).toBeNull()
  expect(parseReplyFrame(sampleFrame({ ...HEADER, schema: 2 }, RESPONSE))).toBeNull()
  expect(parseReplyFrame(sampleFrame({ ...HEADER, size: 3 }, RESPONSE))).toBeNull()
  expect(parseReplyFrame(sampleFrame({ ...HEADER, id: 1.5 }, RESPONSE))).toBeNull()
  expect(parseReplyFrame(sampleFrame({ ...HEADER, matched: 1 }, RESPONSE))).toBeNull()
  expect(parseReplyFrame(sampleFrame({ ...HEADER, error: 5 }, RESPONSE))).toBeNull()
  expect(parseReplyFrame(sampleFrame(HEADER, RESPONSE, 1000))).toBeNull()
  expect(parseReplyFrame(new ArrayBuffer(2))).toBeNull()
})

test('W1149 the connection hands a binary frame to the sample reader, then to the reply reader', () => {
  const samples: Sample[] = []
  const replies: Reply[] = []
  connect('ws://x/ws', () => {}, () => {}, SendingSocket, { onSample: (s) => samples.push(s), onReply: (r) => replies.push(r) })
  const socket = FakeSocket.made[0]
  socket.onopen!({})
  socket.onmessage!({ data: sampleFrame(HEADER, RESPONSE) })
  const sample = { type: 'sample', schema: 1, topic: '/chatter', ros_type: 'std_msgs/msg/String', type_hash: null, received: 1, size: chatterBytes().length }
  socket.onmessage!({ data: sampleFrame(sample, chatterBytes()) })
  socket.onmessage!({ data: sampleFrame({ ...HEADER, type: 'other' }, RESPONSE) })
  expect(replies.map((r) => r.header)).toEqual([HEADER])
  expect(samples.map((s) => s.header.topic)).toEqual(['/chatter'])
})

test('W1149 CallStore numbers the calls from 1, keeps text, state and last result by service, and drops a reply no call waits for', () => {
  const store = new CallStore()
  let wakes = 0
  store.subscribe(() => {
    wakes += 1
  })
  expect(store.entry('/a')).toEqual({ text: null, waiting: null, result: null })
  store.setLive(true)
  store.setText('/a', '{"a": 1}')
  const shown = store.entry('/a')
  expect(store.entry('/a')).toBe(shown) // one object until the entry changes
  expect(store.start('/a')).toBe(1)
  expect(store.start('/b')).toBe(2)
  expect(store.entry('/a')).toEqual({ text: '{"a": 1}', waiting: 1, result: null })
  expect(store.reply(replyOf(9))).toBe(false) // no call waits for id 9
  expect(store.entry('/a').waiting).toBe(1)
  expect(store.reply(replyOf(2, '/b'))).toBe(true)
  expect(store.entry('/b')).toEqual({ text: null, waiting: null, result: { reply: replyOf(2, '/b') } })
  expect(store.reply(replyOf(2, '/b'))).toBe(false) // the call got its reply: a second one is dropped
  expect(store.reply(replyOf(1))).toBe(true)
  expect(store.entry('/a')).toEqual({ text: '{"a": 1}', waiting: null, result: { reply: replyOf(1) } })
  store.fail('/a', 'a: missing')
  expect(store.entry('/a')).toEqual({ text: '{"a": 1}', waiting: null, result: { failed: 'a: missing' } })
  expect(store.start('/a')).toBe(3)
  expect(wakes).toBe(8)
})

test('W1149 a socket that closes fails the waiting calls, and a reply that comes later is dropped', () => {
  const store = new CallStore()
  store.setLive(true)
  expect(store.isLive()).toBe(true)
  store.start('/a')
  store.start('/b')
  store.reply(replyOf(2, '/b'))
  store.setLive(false)
  expect(store.isLive()).toBe(false)
  expect(store.entry('/a')).toEqual({ text: null, waiting: null, result: { failed: CLOSED_TEXT } })
  expect(CLOSED_TEXT).toBe('the connection closed before the reply')
  expect(store.entry('/b').result).toEqual({ reply: replyOf(2, '/b') }) // a call that had its reply keeps it
  expect(store.reply(replyOf(1))).toBe(false)
})

test('W1148 the call button is off for each reason, in this order, and on with live definitions and JSON text', () => {
  const on = { past: false, live: true, request: true, text: '{"a": 1}' }
  expect(callOff(on)).toBeNull()
  expect(callOff({ ...on, text: '{"a": }' })).toMatch(/^not JSON: /)
  expect(callOff({ ...on, request: false, text: '' })).toBe(NO_REQUEST_TEXT)
  expect(NO_REQUEST_TEXT).toBe('no definition of the request; start serve with --msgs DIR')
  expect(callOff({ ...on, live: false, request: false })).toBe(NOT_LIVE_TEXT)
  expect(callOff({ ...on, past: true, live: false })).toBe(PAST_TEXT)
  expect(PAST_TEXT).toBe('calls need the live system')
})

test('W1148 one call per press: the session sends one call with the next id, never on open, reopen or a timer, and feeds the reply', () => {
  vi.useFakeTimers()
  const s = new GraphSession('ws://x/ws', { socket: SendingSocket })
  s.start()
  const first = FakeSocket.made.at(-1) as SendingSocket
  expect(s.calls.isLive()).toBe(false)
  first.onopen!({})
  expect(s.calls.isLive()).toBe(true)
  const bytes = new Uint8Array([0, 1, 0, 0, 0])
  s.call('/stop', 'std_srvs/srv/Trigger', bytes)
  const calls = (socket: SendingSocket) => socket.sent.filter((text) => JSON.parse(text).type === 'call')
  expect(calls(first)).toEqual([callText(1, '/stop', 'std_srvs/srv/Trigger', bytes)])
  expect(s.calls.entry('/stop').waiting).toBe(1)
  first.onmessage!({ data: sampleFrame({ ...HEADER, id: 1, service: '/stop' }, RESPONSE) })
  expect(s.calls.entry('/stop')).toMatchObject({ waiting: null, result: { reply: { header: { id: 1 } } } })

  s.call('/stop', 'std_srvs/srv/Trigger', bytes)
  first.close()
  expect(s.calls.entry('/stop')).toMatchObject({ waiting: null, result: { failed: CLOSED_TEXT } })
  vi.advanceTimersByTime(10_000)
  const second = FakeSocket.made.at(-1) as SendingSocket
  expect(second).not.toBe(first)
  second.onopen!({})
  vi.advanceTimersByTime(10_000)
  expect(calls(first)).toHaveLength(2)
  expect(calls(second)).toEqual([]) // a reopen sends no call again
  s.stop()
  vi.useRealTimers()
})

test('W1148 panelCall is on by default, sits after panelType in the Inspect group and survives the round trip', () => {
  const keys = Object.keys(DEFAULTS)
  expect(keys[keys.indexOf('panelType') + 1]).toBe('panelCall')
  expect(CHOICES.panelCall).toEqual([true, false])
  expect(DEFAULTS.panelCall).toBe(true)
  const inspect = GROUPS.find(([name]) => name === 'Inspect')![1]
  expect(inspect[inspect.indexOf('panelType') + 1]).toBe('panelCall')
  expect(parseSettings('panelCall=false')).toEqual({ ...DEFAULTS, panelCall: false })
  expect(settingsQuery({ ...DEFAULTS, panelCall: false })).toBe('panelCall=false')
  expect(parseSettings('panelCall=no')).toEqual(DEFAULTS)
})
