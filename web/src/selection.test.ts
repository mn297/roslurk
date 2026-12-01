import { expect, test } from 'vitest'
import { cardSelectionText } from './selection'
import { cardSnapshot, cards } from './testFixtures'

test('W217 the status bar names a card or box by its title, a row or port line by its topic and types, a pair line by its ends', () => {
  const view = cards()
  const snapshot = cardSnapshot()
  expect(cardSelectionText(view, snapshot, 'node:/viz')).toEqual({ label: 'viz', detail: '' })
  expect(cardSelectionText(view, snapshot, 'node:/viz|in|/joint_states')).toEqual({ label: '/joint_states', detail: 'sensor_msgs/msg/JointState' })
  expect(cardSelectionText(view, snapshot, 'line:action:/move:node:/viz>node:/ctrl/manager')).toEqual(
    { label: '/move', detail: 'nav2_msgs/action/NavigateToPose' },
  )
  const folded = cards(new Set(['pg:P1']))
  expect(cardSelectionText(folded, snapshot, 'pg:P1')).toEqual({ label: 'ctrl · pid 100', detail: '' })
  expect(cardSelectionText(folded, snapshot, 'line:pair:pg:P1>node:/viz')).toEqual({ label: 'ctrl · pid 100 to viz', detail: '1 link' })
  expect(cardSelectionText(view, snapshot, 'node:/gone')).toBeNull()
  expect(cardSelectionText(view, snapshot, 'node:/viz|out|/joint_states')).toBeNull() // the view has no such row
})
