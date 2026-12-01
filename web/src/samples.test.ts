import { expect, test } from 'vitest'
import { SampleStore } from './samples'
import { chatterBytes } from './testFixtures'
import type { Sample } from './wire'

const sample = (topic: string, received: number): Sample => ({
  header: { type: 'sample', schema: 1, topic, ros_type: 'std_msgs/msg/String', type_hash: null, received, size: 4 },
  bytes: chatterBytes(),
})

test('W611 a sample wakes only its topic\'s listeners; a topic the page stops asking for is dropped, and its late samples too', () => {
  const store = new SampleStore()
  const woke: string[] = []
  const stopA = store.subscribe('/a', () => woke.push('a'))
  store.subscribe('/b', () => woke.push('b'))
  const a1 = sample('/a', 1)
  store.addSample(a1) // the page asks for no topic yet
  expect([store.latest('/a'), store.count, woke]).toEqual([undefined, 1, []])

  store.keep('/a')
  store.addSample(a1)
  store.addSample(sample('/b', 1)) // a late frame of a topic the page does not ask for
  expect(store.latest('/a')).toBe(a1)
  expect(store.latest('/b')).toBeUndefined()
  expect(woke).toEqual(['a'])
  expect(store.count).toBe(3)

  store.keep('/b')
  expect(store.latest('/a')).toBeUndefined()
  expect(woke).toEqual(['a', 'a']) // the dropped topic's readers see it go
  const b2 = sample('/b', 2)
  store.addSample(b2)
  store.addSample(sample('/a', 2))
  expect([store.latest('/b'), store.latest('/a')]).toEqual([b2, undefined])
  expect(woke).toEqual(['a', 'a', 'b'])

  stopA()
  store.keep('/a')
  store.addSample(sample('/a', 3))
  expect(woke).toEqual(['a', 'a', 'b', 'b'])
  store.keep(null)
  expect([store.latest('/a'), store.latest('/b')]).toEqual([undefined, undefined])
})

test('W612 a decoding listener gets each sample prepared before it wakes; a plain listener prepares nothing', () => {
  const prepared: Sample[] = []
  const store = new SampleStore({ prepare: (s) => prepared.push(s) })
  store.keep('/a')
  const plain = sample('/a', 1)
  store.subscribe('/a', () => {})
  store.addSample(plain)
  expect(prepared).toEqual([])

  const order: string[] = []
  const stop = store.subscribeDecoded('/a', () => order.push(`woke after ${prepared.length}`))
  const next = sample('/a', 2)
  store.addSample(next)
  expect(prepared).toEqual([next])
  expect(order).toEqual(['woke after 1'])
  stop()
  store.addSample(sample('/a', 3))
  expect(prepared).toHaveLength(1)
})
