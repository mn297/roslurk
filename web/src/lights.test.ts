import { expect, test } from 'vitest'
import { LightStore, lightClass, lightState, litSet, searchSet } from './lights'
import { cardSelectionText } from './selection'
import type { Settings } from './settings'
import { build, cardSnapshot, cards } from './testFixtures'

test('W314 hoverLights tells what the hovered element lights; the selection alone and hover off light nothing', () => {
  const view = build()
  const store = new LightStore()
  const input = { view, selected: null, found: new Set<string>(), focus: 'highlight' as const, hover: true }
  store.set(input)
  store.hover('node:/viz|in|/joint_states')
  expect(store.hoverLights('link:topic:/joint_states')).toBe(true)
  expect(store.hoverLights('node:/viz')).toBe(true)
  expect(store.hoverLights('node:/ctrl/broadcaster')).toBe(true)
  expect(store.hoverLights('link:topic:/cmd')).toBe(false)
  store.hover(null)
  store.set({ ...input, selected: 'node:/viz' })
  expect(store.isLit('link:topic:/joint_states')).toBe(true)
  expect(store.hoverLights('link:topic:/joint_states')).toBe(false)
  store.set({ ...input, hover: false })
  store.hover('node:/viz|in|/joint_states')
  expect(store.hoverLights('link:topic:/joint_states')).toBe(false)
})

test('W212 a row or a line lights its topic; a card lights its lines and their far ends', () => {
  const view = build()
  expect(litSet(view, 'node:/viz|in|/joint_states')).toEqual(new Set([
    'node:/ctrl/broadcaster|out|/joint_states', 'node:/ctrl/manager|in|/joint_states', 'node:/viz|in|/joint_states',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/ctrl/manager',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/viz',
    'node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz',
  ]))
  expect(litSet(view, 'node:/viz')).toEqual(new Set([
    'node:/viz',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/viz', 'line:topic:/lowstate:proc:P3>node:/viz',
    'line:action:/move:node:/viz>node:/ctrl/manager',
    'node:/ctrl/broadcaster|out|/joint_states', 'proc:P3|out|/lowstate', 'node:/ctrl/manager|in|/move',
    'node:/ctrl/broadcaster', 'proc:P3', 'node:/ctrl/manager',
  ]))
  expect(litSet(view, 'line:action:/move:node:/viz>node:/ctrl/manager')).toEqual(new Set([
    'node:/viz|out|/move', 'node:/ctrl/manager|in|/move', 'line:action:/move:node:/viz>node:/ctrl/manager',
    'node:/viz', 'node:/ctrl/manager',
  ]))
  const folded = build({}, cardSnapshot(), { folded: new Set(['pg:P1']) })
  expect(litSet(folded, 'pg:P1')).toEqual(new Set(['pg:P1', 'line:pair:node:/viz>pg:P1', 'line:pair:pg:P1>node:/viz', 'node:/viz']))
})

test('W216 a search lights the rows and lines of each matching topic and the cards and boxes they sit on or join', () => {
  const view = build()
  expect(searchSet(view, 'JOINT')).toEqual(new Set([
    'node:/ctrl/broadcaster|out|/joint_states', 'node:/ctrl/manager|in|/joint_states', 'node:/viz|in|/joint_states',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/ctrl/manager',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/viz',
    'node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz',
  ]))
  expect(searchSet(view, '')).toEqual(new Set())
  expect(searchSet(view, 'nosuch')).toEqual(new Set())
  const folded = build({}, cardSnapshot(), { folded: new Set(['pg:P1']) })
  expect(searchSet(folded, 'joint')).toEqual(new Set(['line:pair:pg:P1>node:/viz', 'pg:P1', 'node:/viz|in|/joint_states', 'node:/viz']))
})

test('W222 a link id lights its topic as a row does, with the link itself and the cards or boxes at its ends', () => {
  const view = build()
  const joint = litSet(view, 'link:topic:/joint_states')
  expect(joint).toEqual(new Set([
    'link:topic:/joint_states', 'node:/ctrl/broadcaster|out|/joint_states', 'node:/ctrl/manager|in|/joint_states',
    'node:/viz|in|/joint_states', 'line:topic:/joint_states:node:/ctrl/broadcaster>node:/ctrl/manager',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/viz', 'node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz',
  ]))
  expect(litSet(view, 'link:topic:/joint_states')).toEqual(new Set([...litSet(view, 'node:/viz|in|/joint_states'), 'link:topic:/joint_states']))

  const hidden = build({ loose: 'hide' }) // /cmd has no row left, yet its card lights
  expect(litSet(hidden, 'link:topic:/cmd')).toEqual(new Set(['link:topic:/cmd', 'node:/ctrl/manager']))

  const folded = build({}, cardSnapshot(), { folded: new Set(['pg:P1']) })
  const lit = litSet(folded, 'link:topic:/joint_states')
  for (const id of ['pg:P1', 'line:pair:pg:P1>node:/viz', 'node:/viz|in|/joint_states', 'node:/viz']) expect(lit.has(id)).toBe(true)
})

test('W218 a selection lights its set; fade dims the rest but not the rows of a selected card; hover adds its set', () => {
  const view = cards()
  const none = new Set<string>()
  const row = 'node:/viz|in|/joint_states'
  const light = (patch: { selected?: string | null; hovered?: string | null; focus?: Settings['focus'] }) =>
    lightState(view, { selected: null, hovered: null, found: none, focus: 'highlight', ...patch })

  const lit = light({ selected: row })
  expect(lightClass(lit, row, 'node:/viz')).toBe('roslurk-selected roslurk-lit')
  expect(lightClass(lit, 'node:/ctrl/broadcaster|out|/joint_states', 'node:/ctrl/broadcaster')).toBe('roslurk-lit')
  expect(lightClass(lit, 'node:/ctrl/manager|in|/cmd', 'node:/ctrl/manager')).toBe('')
  expect(lightClass(lit, 'proc:P3')).toBe('')

  const faded = light({ selected: row, focus: 'fade' })
  expect(lightClass(faded, 'node:/ctrl/manager|in|/cmd', 'node:/ctrl/manager')).toBe('faded')
  expect(lightClass(faded, 'proc:P3')).toBe('faded')
  expect(lightClass(faded, 'node:/ctrl/manager')).toBe('roslurk-lit')

  const card = light({ selected: 'node:/viz', focus: 'fade' })
  expect(lightClass(card, 'node:/viz')).toBe('roslurk-selected roslurk-lit')
  expect(lightClass(card, 'node:/viz|in|/joint_states', 'node:/viz')).toBe('') // its own rows stay readable
  expect(lightClass(card, 'node:/ctrl/manager')).toBe('roslurk-lit')
  expect(lightClass(card, 'node:/ctrl/manager|in|/move', 'node:/ctrl/manager')).toBe('roslurk-lit')
  expect(lightClass(card, 'node:/ctrl/manager|in|/cmd', 'node:/ctrl/manager')).toBe('faded')

  const hovered = light({ selected: row, hovered: 'line:action:/move:node:/viz>node:/ctrl/manager' })
  for (const id of [row, 'node:/viz|out|/move', 'node:/ctrl/manager|in|/move', 'line:action:/move:node:/viz>node:/ctrl/manager']) {
    expect(hovered.lit.has(id)).toBe(true)
  }

  const dark = light({ focus: 'fade' })
  expect(dark.fade).toBe(false)
  expect(lightClass(dark, 'proc:P3')).toBe('')
})

test('W222 the canvas lights the link ids of the topics it lights, and the status bar names a link id', () => {
  const view = cards()
  const none = new Set<string>()
  const light = (patch: { selected?: string | null; found?: ReadonlySet<string>; focus?: Settings['focus'] }) =>
    lightState(view, { selected: null, hovered: null, found: none, focus: 'highlight', ...patch })

  const row = light({ selected: 'node:/viz|in|/joint_states' })
  expect(lightClass(row, 'link:topic:/joint_states')).toBe('roslurk-lit')
  expect(lightClass(row, 'link:topic:/cmd')).toBe('')
  expect(lightClass(light({ selected: 'node:/viz|in|/joint_states', focus: 'fade' }), 'link:topic:/cmd')).toBe('faded')

  const card = light({ selected: 'node:/viz' })
  expect(view.topics.filter((t) => card.lit.has(t.id)).map((t) => t.id)).toEqual([
    'link:topic:/joint_states', 'link:topic:/lowstate', 'link:action:/move',
  ])

  const search = light({ found: searchSet(view, 'LOW') })
  expect(lightClass(search, 'link:topic:/lowstate')).toBe('roslurk-lit')
  expect(lightClass(search, 'link:topic:/joint_states')).toBe('')

  const table = light({ selected: 'link:topic:/joint_states' })
  expect(lightClass(table, 'link:topic:/joint_states')).toBe('roslurk-selected roslurk-lit')
  expect(lightClass(table, 'node:/viz|in|/joint_states', 'node:/viz')).toBe('roslurk-lit')

  const snapshot = cardSnapshot()
  expect(cardSelectionText(view, snapshot, 'link:action:/move')).toEqual({ label: '/move', detail: 'nav2_msgs/action/NavigateToPose' })
  expect(cardSelectionText(view, snapshot, 'link:topic:/joint_states')).toEqual({ label: '/joint_states', detail: 'sensor_msgs/msg/JointState' })
  expect(cardSelectionText(view, snapshot, 'link:topic:/nope')).toBeNull()
  // With infra off the table still lists an infrastructure topic, so the status bar names it.
  expect(cardSelectionText(view, snapshot, 'link:topic:/parameter_events')).toEqual({ label: '/parameter_events', detail: 'rcl_interfaces/msg/ParameterEvent' })
})
