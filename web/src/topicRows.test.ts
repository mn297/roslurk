import { expect, test } from 'vitest'
import type { Settings } from './settings'
import { STATS, build, topicIds } from './testFixtures'
import { tableRows } from './topicRows'

test('W221 tableRows orders the topic list by name, type, state, most writers or most readers', () => {
  const view = build()
  const before = topicIds(view)
  const names = (sort: Settings['tableSort']) => tableRows(view, sort).map((t) => t.name)
  expect(names('name')).toEqual(view.topics.map((t) => t.name))
  expect(names('type')).toEqual(['/cmd', '/move', '/joint_states', '/ctrl/manager/activity', ...STATS, '/lowstate'])
  expect(names('state')).toEqual(['/joint_states', '/lowstate', '/move', '/cmd', '/ctrl/manager/activity', ...STATS])
  expect(names('writers')).toEqual(['/ctrl/manager/activity', ...STATS, '/joint_states', '/lowstate', '/move', '/cmd'])
  expect(names('readers')).toEqual(['/joint_states', '/cmd', '/lowstate', '/move', '/ctrl/manager/activity', ...STATS])
  expect(topicIds(view)).toEqual(before) // the table sorts a copy
})
