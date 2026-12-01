import { expect, test } from 'vitest'
import { sourceLabel, visibleCounts } from './names'
import { loadSnapshot } from './testFixtures'

const small = loadSnapshot('snapshot_small.json')

test('W21 the header counts hide infrastructure as the canvas does, and name the source as the CLI does', () => {
  expect(visibleCounts(small, false)).toEqual({ nodes: 5, topics: 3 })
  expect(visibleCounts(small, true)).toEqual({ nodes: 5, topics: 4 })
  expect(sourceLabel(small.source)).toBe('fake')
  expect(sourceLabel({ transport: 'dds', domain: 77 })).toBe('dds:77')
})
