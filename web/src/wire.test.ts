import { expect, test } from 'vitest'
import { chatterBytes, clone, loadSnapshot, sampleFrame } from './testFixtures'
import { inspectText, isDefinitions, isRates, isSnapshot, parseSampleFrame, watchText } from './wire'

const small = loadSnapshot('snapshot_small.json')
const big = loadSnapshot('snapshot_300.json')

test('W1 isSnapshot accepts both fixtures and rejects another schema', () => {
  expect(isSnapshot(small)).toBe(true)
  expect(isSnapshot(big)).toBe(true)
  expect(isSnapshot({ ...clone(small), schema: 3 })).toBe(false)
  expect(isSnapshot('nope')).toBe(false)
  expect(isSnapshot(null)).toBe(false)
})

test('W933 isSnapshot reads schema 1 with no local section and schema 2 with or without one', () => {
  const { local: _, ...old } = clone(small)
  const section = { host: 'fake-host', programs: [{ participant: small.participants[0].id, exe: '/opt/x/talker', argv: ['/opt/x/talker'] }] }
  expect(small.schema).toBe(2)
  expect(isSnapshot({ ...old, schema: 1 })).toBe(true)
  expect(isSnapshot({ ...clone(small), local: null })).toBe(true)
  expect(isSnapshot({ ...clone(small), local: section })).toBe(true)
  expect(isSnapshot({ ...clone(small), local: section, schema: 3 })).toBe(false)
})

const RATES =
  '{"type":"rates","schema":1,"subscribing":true,"subscribed":2,"budget":{"msgs":5000,"bytes":4000000,"readers":200},' +
  '"used":{"msgs":51.0,"bytes":6024},"topics":[{"topic":"/chatter","state":"counting","hz":1.0,"bytes_per_s":24,' +
  '"matched":1},{"topic":"/joint_states","state":"counting","hz":50.0,"bytes_per_s":6000,"matched":1}]}'
const DEFINITIONS =
  '{"type":"definitions","schema":1,"ros_type":"std_msgs/msg/String","source":"/opt/ros/jazzy/share",' +
  '"texts":{"std_msgs/msg/String":"string data\\n"}}'

test('W304 guards, the sample frame and the two page texts', () => {
  expect(isRates(JSON.parse(RATES))).toBe(true)
  expect(isDefinitions(JSON.parse(DEFINITIONS))).toBe(true)
  expect(isRates(JSON.parse(DEFINITIONS))).toBe(false)
  expect(isDefinitions({ ...JSON.parse(DEFINITIONS), schema: 3 })).toBe(false)
  const others = [{ source: '/b', texts: { 'std_msgs/msg/String': 'int32 data\n' } }]
  expect(isDefinitions({ ...JSON.parse(DEFINITIONS), schema: 2, others })).toBe(true)
  expect(isDefinitions({ ...JSON.parse(DEFINITIONS), schema: 2, others: [{ source: null, texts: {} }] })).toBe(false)
  expect(isDefinitions({ ...JSON.parse(DEFINITIONS), schema: 2, others: {} })).toBe(false)
  expect(isRates({ ...JSON.parse(RATES), topics: 'x' })).toBe(false)

  const bytes = chatterBytes()
  const header = {
    type: 'sample', schema: 1, topic: '/chatter', ros_type: 'std_msgs/msg/String',
    type_hash: 'RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18', received: 7, size: bytes.length,
  }
  const sample = parseSampleFrame(sampleFrame(header, bytes))
  expect(sample?.header).toEqual(header)
  expect([...sample!.bytes]).toEqual([...bytes])
  expect(parseSampleFrame(sampleFrame(header, bytes, 1000))).toBeNull()
  expect(parseSampleFrame(sampleFrame({ ...header, size: 3 }, bytes))).toBeNull()
  expect(parseSampleFrame(new ArrayBuffer(2))).toBeNull()

  expect(inspectText('/chatter')).toBe('{"type":"inspect","schema":1,"topic":"/chatter"}')
  expect(inspectText(null)).toBe('{"type":"inspect","schema":1,"topic":null}')
  expect(watchText(['/joint_states', '/chatter'])).toBe('{"type":"watch","schema":1,"topics":["/joint_states","/chatter"]}')
})

test('W1207 parseSampleFrame reads a schema 1 sample with no times and a schema 2 sample with its send and take times', () => {
  const bytes = chatterBytes()
  const old = { type: 'sample', schema: 1, topic: '/chatter', ros_type: 'std_msgs/msg/String', type_hash: null, received: 1, size: bytes.length }
  expect(parseSampleFrame(sampleFrame(old, bytes))?.header).toEqual(old)
  const timed = { ...old, schema: 2, sent: 1796502842.258204, seen: 1796502850.5 }
  expect(parseSampleFrame(sampleFrame(timed, bytes))?.header).toEqual(timed)
  expect(parseSampleFrame(sampleFrame({ ...timed, sent: null }, bytes))?.header.sent).toBeNull()
  expect(parseSampleFrame(sampleFrame({ ...timed, sent: '5' }, bytes))).toBeNull()
  expect(parseSampleFrame(sampleFrame({ ...timed, seen: null }, bytes))).toBeNull()
  expect(parseSampleFrame(sampleFrame({ ...timed, schema: 3 }, bytes))).toBeNull()
})
