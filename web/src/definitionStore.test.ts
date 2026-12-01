import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'
import { definitionsFromBundle, type Decoded } from './decode'
import { DefinitionStore } from './definitionStore'
import { chatterBytes } from './testFixtures'
import type { DefinitionsMessage, Sample } from './wire'

const TABLE: Record<string, string> = JSON.parse(readFileSync(new URL('../../tests/fixtures/type_hashes.json', import.meta.url), 'utf8'))
const STRING = 'std_msgs/msg/String'
const HASH = TABLE[STRING]
const TEXTS: DefinitionsMessage = {
  type: 'definitions', schema: 1, ros_type: STRING, source: '/opt/ros/jazzy/share/std_msgs', texts: { [STRING]: 'string data\n' },
  announced: true,
}

const chatter = (received: number, hash: string | null = HASH): Sample => ({
  header: { type: 'sample', schema: 1, topic: '/chatter', ros_type: STRING, type_hash: hash, received, size: chatterBytes().length },
  bytes: chatterBytes(),
})

/** Make a store whose bundle loads are counted, and count the store's wakes. */
function store() {
  const counts = { loads: 0, wakes: 0 }
  const definitions = new DefinitionStore((rosType) => {
    counts.loads += 1
    return definitionsFromBundle(rosType)
  })
  definitions.subscribe(() => {
    counts.wakes += 1
  })
  return { definitions, counts }
}

test('W609 one pick per type, hash, source and announced type, shared by every reader; new texts for the type pick again', async () => {
  const { definitions, counts } = store()
  const first = definitions.pick(STRING, HASH)
  expect(definitions.pick(STRING, HASH)).toBe(first) // the message block and the type block share one promise
  expect(definitions.choice(STRING, HASH)).toBeNull()
  const bundled = await first
  expect(bundled).toMatchObject({ pick: { check: 'checked' }, fromServer: false, source: null, announced: false })
  expect(definitions.choice(STRING, HASH)).toBe(bundled)
  expect(definitions.choice(STRING, HASH)).toBe(definitions.choice(STRING, HASH))
  expect([counts.loads, counts.wakes]).toEqual([1, 1])

  definitions.add(TEXTS)
  expect(counts.wakes).toBe(2)
  expect(definitions.texts(STRING)).toBe(TEXTS)
  expect(definitions.choice(STRING, HASH)).toBeNull() // the key holds the source and the announced flag
  const served = await definitions.pick(STRING, HASH)
  expect(served).toMatchObject({ pick: { check: 'checked' }, fromServer: true, source: TEXTS.source, announced: true })
  expect(served.pick.definitions).toBe((await definitions.pick(STRING, HASH)).pick.definitions)
  const unchecked = await definitions.pick(STRING, null)
  expect(unchecked).toMatchObject({ pick: { check: 'unchecked' }, fromServer: true, announced: true })
  const none = 'RIHS01_' + '0'.repeat(64)
  expect(await definitions.pick(STRING, none)).toMatchObject({ pick: { definitions: null, announced: none }, fromServer: false, announced: false })
  expect(counts.loads).toBe(4)
})

test('W610 a prepared sample is decoded once its pick settles, before any reader asks; every read gets that one result', async () => {
  const { definitions } = store()
  const one = chatter(1)
  const seen: (Decoded | null)[] = []
  definitions.subscribe(() => seen.push(definitions.decoded(one)))
  expect(definitions.decoded(one)).toBeNull()
  definitions.prepare(one)
  definitions.prepare(one)
  expect(definitions.decoded(one)).toBeNull() // the pick runs
  await definitions.pick(STRING, HASH)
  expect(seen).toHaveLength(1)
  expect(seen[0]).toEqual({ ok: true, value: { data: 'Hello World: 4' } }) // decoded before the wake
  expect(definitions.decoded(one)).toBe(seen[0])

  const two = chatter(2) // the pick is known: decoded at once
  expect(definitions.decoded(two)).toBeNull()
  definitions.prepare(two)
  const decoded = definitions.decoded(two)
  expect(decoded).toEqual({ ok: true, value: { data: 'Hello World: 4' } })
  definitions.prepare(two)
  expect(definitions.decoded(two)).toBe(decoded)

  const unknown = { ...chatter(3, 'RIHS01_' + '1'.repeat(64)) } // no candidate has this hash: nothing to decode with
  definitions.prepare(unknown)
  await definitions.pick(STRING, unknown.header.type_hash)
  expect(definitions.decoded(unknown)).toBeNull()

  definitions.add(TEXTS) // new texts: the next prepare decodes with the server's definition
  definitions.prepare(one)
  await definitions.pick(STRING, HASH)
  const again = definitions.decoded(one)
  expect(again).toEqual({ ok: true, value: { data: 'Hello World: 4' } })
  expect(again).not.toBe(seen[0])
})

test('W983 the first server candidate whose hash matches wins, wherever it stands; with no hash the first one', async () => {
  const definitions = new DefinitionStore(async () => null) // no bundle: only the server's candidates count
  const message: DefinitionsMessage = {
    type: 'definitions', schema: 2, ros_type: STRING, source: '/msgs', texts: { [STRING]: 'int32 data\n' }, announced: false,
    others: [{ source: "roslurk's built-in set (Jazzy, Kilted, Lyrical)", texts: { [STRING]: 'string data\n' } }],
  }
  definitions.add(message)
  const checked = await definitions.pick(STRING, HASH)
  expect(checked).toMatchObject({ pick: { check: 'checked' }, fromServer: true, source: "roslurk's built-in set (Jazzy, Kilted, Lyrical)" })
  expect(checked.pick.definitions?.definitions[0].definitions.map((f) => f.type)).toEqual(['string'])
  const unchecked = await definitions.pick(STRING, null)
  expect(unchecked).toMatchObject({ pick: { check: 'unchecked' }, fromServer: true, source: '/msgs' })
  definitions.add({ ...message, others: [] })
  expect(await definitions.pick(STRING, HASH)).toMatchObject({ pick: { definitions: null, announced: HASH }, fromServer: false })
})
