import { expect, test } from 'vitest'
import { filterCounts, sourceLabel, visibleCounts } from './names'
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

test('W1230 the quick filters count the services and actions the infrastructure rule lets through, and what it hides', () => {
  const snapshot = structuredClone(small)
  snapshot.services.push(
    { name: '/sum', types: ['example_interfaces/srv/AddTwoInts'], servers: ['/demo/talker'], clients: [] },
    { name: '/demo/talker/get_parameters', types: ['rcl_interfaces/srv/GetParameters'], servers: ['/demo/talker'], clients: [] },
    { name: '/_hidden/reset', types: ['std_srvs/srv/Trigger'], servers: ['/demo/talker'], clients: [] },
  )
  snapshot.actions.push(
    { name: '/move', types: ['nav2_msgs/action/NavigateToPose'], servers: ['/demo/talker'], clients: [] },
    { name: '/_private/move', types: ['nav2_msgs/action/NavigateToPose'], servers: ['/demo/talker'], clients: [] },
  )
  // small has one infrastructure topic, /rosout, and no hidden node.
  expect(filterCounts(snapshot, false)).toEqual({ services: 1, actions: 1, infra: 3 })
  expect(filterCounts(snapshot, true)).toEqual({ services: 3, actions: 2, infra: 3 })
})
