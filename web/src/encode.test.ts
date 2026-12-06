import * as common from '@foxglove/rosmsg-msgs-common'
import { expect, test } from 'vitest'
import { decodeSample, definitionsFromBundle, definitionsFromTexts, long, type Definitions } from './decode'
import { encodeMessage, prototype } from './encode'

const ALL = 'test_msgs/msg/All'
const TEXTS = {
  [ALL]: [
    'bool flag', 'int8 i8', 'uint8 u8', 'int16 i16', 'uint16 u16', 'int32 i32', 'uint32 u32', 'int64 i64', 'uint64 u64',
    'float32 f32', 'float64 f64', 'char c', 'byte b', 'string s', 'string<=5 short', 'builtin_interfaces/Time stamp',
    'builtin_interfaces/Duration span', 'test_msgs/Inner inner', 'float64[3] fixed', 'test_msgs/Inner[2] pair',
    'int32[<=3] bounded', 'string<=3[] names', 'uint8[] data', 'int64[] bigs', 'bool[] flags', 'test_msgs/Inner[] items',
    'builtin_interfaces/Time[] stamps', 'int32 LIMIT=9',
  ].join('\n') + '\n',
  'test_msgs/msg/Inner': 'float32 x\nstring label\n',
}

function definitions(rosType: string, texts: Record<string, string>): Definitions {
  const parsed = definitionsFromTexts(rosType, texts)
  expect(parsed).not.toBeNull()
  return parsed!
}

const all = () => definitions(ALL, TEXTS)

/** A value of `All` in the form `decodeSample` gives: typed arrays for primitive sequences, bigint for 64-bit integers. */
const VALUE = {
  flag: true, i8: -128, u8: 255, i16: -32768, u16: 65535, i32: -2147483648, u32: 4294967295,
  i64: -9223372036854775808n, u64: 18446744073709551615n, f32: 0.5, f64: Math.PI, c: 65, b: 7, s: 'héllo ✓', short: 'abcde',
  stamp: { sec: -1, nanosec: 999999999 }, span: { sec: 3, nanosec: 4 }, inner: { x: -1.5, label: 'in' },
  fixed: new Float64Array([1, 2, 3]), pair: [{ x: 1, label: 'a' }, { x: 2, label: '' }], bounded: new Int32Array([1, 2, 3]),
  names: ['abc', ''], data: new Uint8Array([0, 255]), bigs: new BigInt64Array([1n, -2n]), flags: [true, false], items: [],
  stamps: [{ sec: 1, nanosec: 2 }],
}

const roundTrip = (defs: Definitions, rosType: string, value: unknown) => decodeSample(defs, encodeMessage(defs, rosType, value))

test('W1146 encodeMessage writes what decodeSample reads back, for every field kind', () => {
  const defs = all()
  expect(roundTrip(defs, ALL, VALUE)).toEqual({ ok: true, value: VALUE })
  // The same value as JSON text gives it: plain arrays, and 64-bit integers as numbers or decimal strings.
  const plain = {
    ...VALUE, i64: '-9223372036854775808', u64: '18446744073709551615', fixed: [1, 2, 3], bounded: [1, 2, 3], data: [0, 255],
    bigs: [1, '-2'],
  }
  expect(roundTrip(defs, ALL, plain)).toEqual({ ok: true, value: VALUE })
  const empty = definitions('std_srvs/srv/Trigger_Request', { 'std_srvs/srv/Trigger_Request': '' })
  // ROS 2 gives an empty type one uint8, so a server reads one byte after the header.
  expect([...encodeMessage(empty, 'std_srvs/srv/Trigger_Request', {})]).toEqual([0, 1, 0, 0, 0])
  expect(roundTrip(empty, 'std_srvs/srv/Trigger_Request', {})).toEqual({ ok: true, value: {} })
})

test('W1146 the bytes are little-endian plain CDR after the header 00 01 00 00, and an int64 takes a number, a bigint or a decimal string', () => {
  const type = 'example_interfaces/srv/AddTwoInts_Request'
  const defs = definitions(type, { [type]: 'int64 a\nint64 b\n' })
  const bytes = [0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0]
  for (const value of [{ a: 1, b: 2 }, { a: 1n, b: 2n }, { a: '1', b: '2' }]) expect([...encodeMessage(defs, type, value)]).toEqual(bytes)
  expect(roundTrip(defs, type, { a: '9007199254740993', b: '-1' })).toEqual({ ok: true, value: { a: 9007199254740993n, b: -1n } })
})

test('W1146 encodeMessage throws an Error naming the field path for each wrong value', () => {
  const defs = all()
  const without = (key: string) => Object.fromEntries(Object.entries(VALUE).filter(([k]) => k !== key))
  const cases: [unknown, string][] = [
    [without('flag'), 'flag: missing'],
    [{ ...VALUE, extra: 1 }, 'extra: no such field'],
    [{ ...VALUE, LIMIT: 9 }, 'LIMIT: no such field'],
    [{ ...VALUE, i64: 'x' }, 'i64: not an int64'],
    [{ ...VALUE, i64: '1.5' }, 'i64: not an int64'],
    [{ ...VALUE, u64: null }, 'u64: not a uint64'],
    [{ ...VALUE, flag: 1 }, 'flag: not a bool'],
    [{ ...VALUE, i32: 1.5 }, 'i32: not an int32'],
    [{ ...VALUE, u8: '1' }, 'u8: not a uint8'],
    [{ ...VALUE, f64: '1' }, 'f64: not a float64'],
    [{ ...VALUE, s: 5 }, 's: not a string'],
    [{ ...VALUE, inner: [] }, 'inner: not an object'],
    [{ ...VALUE, fixed: 'abc' }, 'fixed: not an array'],
    [{ ...VALUE, u8: 256 }, 'u8: 256 is out of range for uint8'],
    [{ ...VALUE, i8: -129 }, 'i8: -129 is out of range for int8'],
    [{ ...VALUE, u32: -1 }, 'u32: -1 is out of range for uint32'],
    [{ ...VALUE, i64: '9223372036854775808' }, 'i64: 9223372036854775808 is out of range for int64'],
    [{ ...VALUE, u64: -1 }, 'u64: -1 is out of range for uint64'],
    [{ ...VALUE, f32: 1e39 }, 'f32: 1e+39 is out of range for float32'],
    [{ ...VALUE, i64: 2 ** 53 + 2 }, 'i64: 9007199254740994 is past 2^53, where a number loses digits; write it as a decimal string'],
    [{ ...VALUE, fixed: [1, 2] }, 'fixed: 2 items, not 3'],
    [{ ...VALUE, pair: [{ x: 1, label: 'a' }] }, 'pair: 1 items, not 2'],
    [{ ...VALUE, bounded: [1, 2, 3, 4] }, 'bounded: 4 items, over the bound 3'],
    [{ ...VALUE, short: 'abcdef' }, 'short: 6 bytes, over the bound 5'],
    [{ ...VALUE, names: ['abcd'] }, 'names[0]: 4 bytes, over the bound 3'],
    [{ ...VALUE, data: [0, 300] }, 'data[1]: 300 is out of range for uint8'],
    [{ ...VALUE, flags: [1] }, 'flags[0]: not a bool'],
    [{ ...VALUE, inner: { x: 1 } }, 'inner.label: missing'],
    [{ ...VALUE, items: [{ x: 'a', label: '' }] }, 'items[0].x: not a float32'],
    [{ ...VALUE, stamp: { sec: 1, nsec: 2 } }, 'stamp.nsec: no such field'],
    [{ ...VALUE, stamps: [{ sec: 1, nanosec: -1 }] }, 'stamps[0].nanosec: -1 is out of range for uint32'],
    [5, 'test_msgs/msg/All: not an object'],
    [null, 'test_msgs/msg/All: not an object'],
  ]
  for (const [value, message] of cases) expect(() => encodeMessage(defs, ALL, value), message).toThrow(new Error(message))
  const wide = definitions('test_msgs/msg/Wide', { 'test_msgs/msg/Wide': 'wstring w\n' })
  expect(() => encodeMessage(wide, 'test_msgs/msg/Wide', { w: '' })).toThrow(new Error('w: wstring is not supported'))
})

test('W1147 prototype gives each field its default, else zero, false, empty, a fixed array of its length or a nested prototype', () => {
  const type = 'test_msgs/msg/Defaults'
  const defs = definitions(type, {
    [type]: [
      'int32 a 5', 'int64 big 7', 'uint64 huge 18446744073709551615', 'string s "hi"', 'bool on true', 'float64[3] v [1.0, 2.0, 3.0]',
      'int32[] xs [1, 2]', 'int32 MAX=9', 'int32 plain', 'int64 zero', 'bool off', 'string empty', 'float64[2] zeros', 'int64[] none',
      'test_msgs/Inner inner', 'test_msgs/Inner[2] two', 'builtin_interfaces/Time stamp', 'builtin_interfaces/Time[1] stamps',
    ].join('\n') + '\n',
    'test_msgs/msg/Inner': 'float32 x\nstring label\n',
  })
  const inner = { x: 0, label: '' }
  const start = prototype(defs, type)
  expect(start).toEqual({
    a: 5, big: 7, huge: '18446744073709551615', s: 'hi', on: true, v: [1, 2, 3], xs: [1, 2], plain: 0, zero: 0, off: false,
    empty: '', zeros: [0, 0], none: [], inner, two: [inner, inner], stamp: { sec: 0, nanosec: 0 }, stamps: [{ sec: 0, nanosec: 0 }],
  })
  expect(JSON.parse(JSON.stringify(start))).toEqual(start) // the text box holds it as JSON
  expect(decodeSample(defs, encodeMessage(defs, type, start))).toMatchObject({ ok: true, value: { huge: 18446744073709551615n } })
  expect(prototype(all(), ALL)).toMatchObject({ i64: 0, u64: 0, fixed: [0, 0, 0], pair: [{ x: 0, label: '' }, { x: 0, label: '' }] })
})

test('W1147 the prototype of each of the 151 bundled Jazzy types encodes and decodes', async () => {
  const names = Object.keys(common.ros2jazzy)
  expect(names).toHaveLength(151)
  // These two hold only constants: they write the one uint8 of an empty type, and `MessageReader` finds no root in them.
  const constantsOnly = ['rcl_interfaces/ParameterType', 'statistics_msgs/StatisticDataType']
  for (const name of names) {
    const defs = await definitionsFromBundle(long(name))
    expect(defs, name).not.toBeNull()
    const bytes = encodeMessage(defs!, long(name), prototype(defs!, long(name)))
    if (constantsOnly.includes(name)) expect([...bytes], name).toEqual([0, 1, 0, 0, 0])
    else expect(decodeSample(defs!, bytes).ok, name).toBe(true)
  }
})
