import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import * as common from '@foxglove/rosmsg-msgs-common'
import { expect, test } from 'vitest'
import { checkText, decodeSample, definitionsFromBundle, definitionsFromTexts, pickDefinition, typeHash, type Definitions } from './decode'
import { sampleBytes } from './testFixtures'

const TABLE: Record<string, string> = JSON.parse(readFileSync(new URL('../../tests/fixtures/type_hashes.json', import.meta.url), 'utf8'))
const STRING = { 'std_msgs/msg/String': 'string data\n' }
const JOINT_STATE = {
  'sensor_msgs/msg/JointState': '# names, then one value per name\nstd_msgs/Header header\nstring[] name\nfloat64[] position\nfloat64[] velocity\nfloat64[] effort\n',
  'std_msgs/msg/Header': 'builtin_interfaces/Time stamp\nstring frame_id\n',
  'builtin_interfaces/msg/Time': 'int32 sec\nuint32 nanosec\n',
}

function decoded(definitions: Definitions | null, file: string): any {
  expect(definitions).not.toBeNull()
  const result = decodeSample(definitions!, sampleBytes(file))
  if (!result.ok) throw new Error(result.error)
  return result.value
}

test('W306 the nine spike samples decode from the texts and from the bundle alike', async () => {
  const fromTexts = definitionsFromTexts('std_msgs/msg/String', STRING)
  const fromBundle = await definitionsFromBundle('std_msgs/msg/String')
  ;['4', '5', '6'].forEach((n, i) => {
    expect(decoded(fromTexts, `chatter-${i}.cdr`)).toEqual({ data: `Hello World: ${n}` })
    expect(decoded(fromBundle, `chatter-${i}.cdr`)).toEqual({ data: `Hello World: ${n}` })
  })
  const pose = await definitionsFromBundle('geometry_msgs/msg/PoseStamped')
  for (const i of [0, 1, 2]) {
    const value = decoded(pose, `goal_pose-${i}.cdr`)
    expect(value.header.frame_id).toBe('map')
    expect(value.pose.position).toEqual({ x: 1.5, y: -2, z: 0 })
    expect(value.pose.orientation.w).toBe(1)
  }
  const jointTexts = definitionsFromTexts('sensor_msgs/msg/JointState', JOINT_STATE)
  const jointBundle = await definitionsFromBundle('sensor_msgs/msg/JointState')
  for (const i of [0, 1, 2]) {
    const value = decoded(jointTexts, `joint_states-${i}.cdr`)
    expect(value.name).toEqual(['hip', 'knee', 'ankle'])
    expect(Array.from(value.position)).toEqual([0.1, 0.2, 0.3])
    expect(Array.from(value.velocity)).toEqual([1, 2, 3])
    expect(JSON.stringify(decoded(jointBundle, `joint_states-${i}.cdr`))).toBe(JSON.stringify(value))
  }
  expect(decodeSample(fromTexts!, new Uint8Array([0, 1, 0, 0, 200, 0, 0, 0])).ok).toBe(false)
})

type Entry = { text: string; in: Record<string, string | null> }
const DATABASE: { types: Record<string, Entry[]> } = JSON.parse(
  gunzipSync(readFileSync(new URL('../../src/roslurk/ros_msgs.json.gz', import.meta.url))).toString('utf8'),
)
const PRIMITIVE = new Set(['bool', 'byte', 'char', 'float32', 'float64', 'int8', 'uint8', 'int16', 'uint16', 'int32', 'uint32', 'int64', 'uint64', 'string', 'wstring'])

/** Give one distribution's built-in texts of `rosType` and of every type it nests, as `definitions.nested_types` reads them. */
function builtinTexts(rosType: string, distro: string): Record<string, string> {
  const texts: Record<string, string> = {}
  const queue = [rosType]
  while (queue.length > 0) {
    const name = queue.shift()!
    if (name in texts) continue
    texts[name] = DATABASE.types[name].find((entry) => distro in entry.in)!.text
    for (const line of texts[name].split('\n')) {
      const words = line.split('#')[0].trim().split(/\s+/)
      if (words.length < 2 || words.slice(1).join('').includes('=')) continue
      const base = words[0].split('[')[0].split('<=')[0]
      if (PRIMITIVE.has(base)) continue
      const parts = base.split('/')
      queue.push(parts.length === 1 ? `${name.split('/')[0]}/msg/${parts[0]}` : `${parts[0]}/msg/${parts[parts.length - 1]}`)
    }
  }
  return texts
}

test('W1254 the page hashes each Unitree text of the built-in set to its stored Jazzy hash', async () => {
  const unitree = Object.keys(DATABASE.types).filter((name) => /^unitree_(api|go|hg)\//.test(name)).sort()
  expect(unitree.length).toBe(43)
  const wrong: string[] = []
  for (const name of unitree) {
    const [entry] = DATABASE.types[name]
    if ((await typeHash(definitionsFromTexts(name, builtinTexts(name, 'jazzy'))!)) !== entry.in.jazzy) wrong.push(name)
  }
  expect(wrong).toEqual([])
})

test('W307 the RIHS01 hash of every bundled type the table holds, and of the texts', async () => {
  const bundled = Object.keys(common.ros2jazzy).map((key) => key.replace('/', '/msg/')).filter((name) => name in TABLE)
  const wrong: string[] = []
  for (const name of bundled) {
    const hash = await typeHash((await definitionsFromBundle(name))!)
    if (hash !== TABLE[name]) wrong.push(name)
  }
  console.log(`W307: ${bundled.length} of ${Object.keys(common.ros2jazzy).length} bundled types are in the table of ${Object.keys(TABLE).length}; ${wrong.length} differ`)
  expect(wrong).toEqual([])
  expect(bundled.length).toBeGreaterThan(100)
  expect(await typeHash(definitionsFromTexts('std_msgs/msg/String', STRING)!)).toBe(TABLE['std_msgs/msg/String'])
  expect(await typeHash(definitionsFromTexts('sensor_msgs/msg/JointState', JOINT_STATE)!)).toBe(TABLE['sensor_msgs/msg/JointState'])
  const header = { 'std_msgs/msg/Header': JOINT_STATE['std_msgs/msg/Header'], 'builtin_interfaces/msg/Time': JOINT_STATE['builtin_interfaces/msg/Time'] }
  expect(await typeHash(definitionsFromTexts('std_msgs/msg/Header', header)!)).toBe(TABLE['std_msgs/msg/Header'])
  const bytes = { 'std_msgs/msg/Byte': 'byte data\n' }
  expect(await typeHash(definitionsFromTexts('std_msgs/msg/Byte', bytes)!)).toBe(TABLE['std_msgs/msg/Byte'])
  expect(await typeHash(definitionsFromTexts('std_msgs/msg/Empty', { 'std_msgs/msg/Empty': '# nothing\n' })!)).toBe(TABLE['std_msgs/msg/Empty'])
})

test('W308 the first candidate whose hash matches, unchecked with no hash, none when nothing matches', async () => {
  const announced = TABLE['std_msgs/msg/String']
  const texts = definitionsFromTexts('std_msgs/msg/String', STRING)!
  const other = definitionsFromTexts('std_msgs/msg/String', { 'std_msgs/msg/String': 'string data\nint32 extra\n' })!
  const bundle = (await definitionsFromBundle('std_msgs/msg/String'))!
  expect(await pickDefinition(announced, [texts, bundle])).toEqual({ definitions: texts, check: 'checked' })
  expect(await pickDefinition(announced, [other, bundle])).toEqual({ definitions: bundle, check: 'checked' })
  const none = 'RIHS01_' + '0'.repeat(64)
  expect(await pickDefinition(none, [other, bundle])).toEqual({ definitions: null, announced: none })
  expect(await pickDefinition(null, [other, bundle])).toEqual({ definitions: other, check: 'unchecked' })
  expect(await pickDefinition(announced, [])).toEqual({ definitions: null, announced })
})

test('W317 the texts of a writer\'s announced type decode its sample, and the check line says how far it is trusted', async () => {
  // The texts that `msg_texts` writes for F323's struct, and the bytes a Cyclone writer sends of its value.
  const texts = {
    'roslurk_test/msg/Point': 'float32 x\nstring<=8 label\n',
    'roslurk_test/msg/State': 'uint8[2] head\nuint32 tick\nbool flag\nstring name\nroslurk_test/Point origin\n' +
      'roslurk_test/Point[3] path\nfloat64[] trail\nint16[<=4] recent\n',
  }
  const value = decoded(definitionsFromTexts('roslurk_test/msg/State', texts), 'announced_state-0.cdr')
  // The decoder hands back typed arrays for numbers.
  expect({ ...value, head: [...value.head], trail: [...value.trail], recent: [...value.recent] }).toEqual({
    head: [0xfe, 0xef], tick: 7, flag: true, name: 'b2', origin: { x: 1.5, label: 'o' },
    path: [{ x: 0, label: 'p0' }, { x: 1, label: 'p1' }, { x: 2, label: 'p2' }], trail: [0.25, 0.5], recent: [-1, 2],
  })
  const string = definitionsFromTexts('std_msgs/msg/String', STRING)!
  expect(checkText({ definitions: string, check: 'unchecked' }, 'std_msgs/msg/String', true)).toBe('exact: the type the writer announces')
  expect(checkText({ definitions: string, check: 'unchecked' }, 'std_msgs/msg/String', false)).toBe('unchecked: the writers announce no hash')
  expect(checkText({ definitions: string, check: 'checked' }, 'std_msgs/msg/String', true)).toBe('RIHS01 checked')
  expect(checkText({ definitions: null, announced: '' }, 'pkg/msg/X', false)).toBe('no definition for pkg/msg/X; add its share/ folder with serve --msgs DIR')
})

/** Build CDR bytes: the 4-byte encapsulation header, then each value as a uint32 or as raw bytes, in one byte order. */
function cdr(littleEndian: boolean, parts: (number | number[])[]): Uint8Array {
  const out: number[] = [0, littleEndian ? 1 : 0, 0, 0]
  for (const part of parts) {
    if (Array.isArray(part)) out.push(...part)
    else {
      const word = [part & 0xff, (part >>> 8) & 0xff, (part >>> 16) & 0xff, (part >>> 24) & 0xff]
      out.push(...(littleEndian ? word : word.reverse()))
    }
  }
  return new Uint8Array(out)
}

test('W951 a sequence count larger than the bytes left fails the decode before the sequence is allocated', () => {
  const definitions = definitionsFromTexts('roslurk_test/msg/Seq', { 'roslurk_test/msg/Seq': 'uint8[] data\nfloat64[] values\nstring[] names\n' })!
  const bytes = definitionsFromTexts('roslurk_test/msg/Bytes', { 'roslurk_test/msg/Bytes': 'uint8[] data\n' })!
  const cases: [Definitions, Uint8Array, string][] = [
    [definitions, cdr(true, [0xffffffff]), 'sequence of 4294967295 elements in 0 bytes'],
    // Big-endian floats take the decoder's slow path, which allocates the whole array before it reads one element.
    [definitions, cdr(false, [0, 100_000_000]), 'sequence of 100000000 elements in 0 bytes'],
    [definitions, cdr(true, [0, 0, 0x7fffffff, [1, 2]]), 'sequence of 2147483647 elements in 2 bytes'],
    [bytes, cdr(true, [4, [1, 2, 3]]), 'sequence of 4 elements in 3 bytes'],
  ]
  for (const [definition, sample, error] of cases) {
    const start = performance.now()
    expect(decodeSample(definition, sample)).toEqual({ ok: false, error })
    expect(performance.now() - start).toBeLessThan(50)
  }
  const exact = decodeSample(bytes, cdr(true, [3, [1, 2, 3]]))
  expect(exact.ok && Array.from((exact.value as { data: Uint8Array }).data)).toEqual([1, 2, 3])
})
