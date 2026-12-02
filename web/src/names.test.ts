import { expect, test } from 'vitest'
import { sourceLabel, visibleCounts } from './names'
import { loadSnapshot } from './testFixtures'
import { isSnapshot } from './wire'

const small = loadSnapshot('snapshot_small.json')

test('W21 the header counts hide infrastructure as the canvas does, and name the source as the CLI does', () => {
  expect(visibleCounts(small, false)).toEqual({ nodes: 5, topics: 3 })
  expect(visibleCounts(small, true)).toEqual({ nodes: 5, topics: 4 })
  expect(sourceLabel(small.source)).toBe('fake')
  expect(sourceLabel({ transport: 'dds', domain: 77 })).toBe('dds:77')
})

test('W1122 a Zenoh source reads zenoh:D as the CLI names it, and its snapshot passes the envelope check', () => {
  expect(sourceLabel({ transport: 'zenoh', domain: 80 })).toBe('zenoh:80')
  expect(sourceLabel({ transport: 'dds', domain: 77 })).toBe('dds:77')
  expect(sourceLabel({ transport: 'fake', domain: null })).toBe('fake')
  expect(isSnapshot({ ...small, source: { transport: 'zenoh', domain: 80 } })).toBe(true)
})
