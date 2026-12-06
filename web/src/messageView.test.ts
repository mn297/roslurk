import { expect, test } from 'vitest'
import { decodeSample, definitionsFromBundle } from './decode'
import { ageText, hexLines, lineParts, messageJson, messageLines } from './messageView'
import { sampleBytes } from './testFixtures'

const cap = (arrayCap: 20 | 100 | 0) => ({ arrayCap })

test('W309 the message as indented lines or JSON, with arrays capped, bytes in hex and 64-bit integers whole', async () => {
  const joint = decodeSample((await definitionsFromBundle('sensor_msgs/msg/JointState'))!, sampleBytes('joint_states-0.cdr'))
  expect(joint.ok).toBe(true)
  const lines = messageLines(joint.ok ? joint.value : null, cap(20))
  expect(lines.slice(0, 5)).toEqual(['header:', '  stamp:', '    sec: 0', '    nanosec: 0', '  frame_id: ""'])
  expect(lines).toContain('name [3]')
  expect(lines).toContain('  [0]: "hip"')
  expect(lines).toContain('position [3]')
  expect(lines).toContain('  [2]: 0.3')

  const literal = {
    items: Array.from({ length: 30 }, (_, i) => i),
    image: { data: new Uint8Array(921652).fill(171) },
    big: 2n ** 53n + 1n,
    nested: { inner: { flag: true, name: 'x' } },
    points: [{ x: 1, y: 2 }],
  }
  const at20 = messageLines(literal, cap(20))
  expect(at20[0]).toBe('items [30]')
  expect(at20).toContain('  [19]: 19')
  expect(at20).not.toContain('  [20]: 20')
  expect(at20).toContain('  +10 more')
  expect(messageLines(literal, cap(100))).toContain('  [29]: 29')
  const all = messageLines(literal, cap(0))
  expect(all).toContain('  [29]: 29')
  expect(all).not.toContain('  +10 more')
  expect(at20).toContain('image:')
  expect(at20).toContain('  data: 921652 bytes')
  expect(at20).toContain('    ab ab ab ab ab ab ab ab ab ab ab ab ab ab ab ab …')
  expect(at20).toContain('big: 9007199254740993')
  expect(at20).toContain('nested:')
  expect(at20).toContain('  inner:')
  expect(at20).toContain('    flag: true')
  expect(at20).toContain('points [1]')
  expect(at20).toContain('  [0]:')
  expect(at20).toContain('    x: 1')
  expect(messageLines({ short: new Uint8Array([1, 2]) }, cap(20))).toEqual(['short [2]', '  [0]: 1', '  [1]: 2'])

  const json = messageJson(literal, cap(20))
  const parsed = JSON.parse(json)
  expect(parsed.items).toHaveLength(21)
  expect(parsed.items[20]).toBe('+10 more')
  expect(parsed.image.data).toBe('921652 bytes: ab ab ab ab ab ab ab ab ab ab ab ab ab ab ab ab …')
  expect(json).toContain('"big": 9007199254740993')
  expect(json.split('\n')[1]).toBe('  "items": [')
  expect(JSON.parse(messageJson(literal, cap(0))).items).toHaveLength(30)

  const hex = hexLines(new Uint8Array(300).map((_, i) => i % 256))
  expect(hex[0]).toBe('300 bytes')
  expect(hex[1]).toBe('00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f')
  expect(hex).toHaveLength(1 + 16 + 1)
  expect(hex.at(-1)).toBe('… 44 more bytes')
  expect(hexLines(new Uint8Array(3))).toEqual(['3 bytes', '00 00 00'])
})

test('W1091 a shown line parts into its name and its value, and the two parts join to the line again', () => {
  const tree = ['header:', '  sec: 0', '  frame_id: "a: b"', 'name [3]', '  [0]: "hip"', '  +2 more']
  expect(tree.map((line) => lineParts(line, false))).toEqual([
    ['header:', ''], ['  sec:', ' 0'], ['  frame_id:', ' "a: b"'], ['name [3]', ''], ['  [0]:', ' "hip"'], ['  +2 more', ''],
  ])
  const json = ['{', '  "sec": 0,', '  "name": [', '    "hip"', '  ]', '}']
  expect(json.map((line) => lineParts(line, true))).toEqual([
    ['', '{'], ['  "sec":', ' 0,'], ['  "name":', ' ['], ['', '    "hip"'], ['', '  ]'], ['', '}'],
  ])
  for (const line of [...tree, ...json]) expect(lineParts(line, false).join('')).toBe(line)
})

test('W1206 ageText gives nothing with no send time, then a clock ahead, clocks that differ, or the age in ms', () => {
  expect(ageText(null, 100)).toBe('')
  expect(ageText(undefined, undefined)).toBe('')
  expect(ageText(100.25, 100)).toBe('source clock ahead by 250 ms')
  expect(ageText(100, 105.5)).toBe('clocks differ by 6 s')
  expect(ageText(100, 105)).toBe('age 5000 ms')
  expect(ageText(100, 100.0174)).toBe('age 17 ms')
})
