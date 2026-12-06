import { expect, test } from 'vitest'
import { askedTopic, commandText, nodeFacts, panelFacts, topicFacts } from './facts'
import { DEFAULTS, type Settings } from './settings'
import { build, cardSnapshot, clone, loadSnapshot, settingsWith, withLateNode } from './testFixtures'

const joint = 'sensor_msgs/msg/JointState'
const string = 'std_msgs/msg/String'
const be = { reliability: 'best effort', durability: 'volatile' }
const plain = { reliability: 'reliable', durability: 'volatile' }
const ctrl = { participant: 'P1', name: 'ctrl', pid: 100, host: 'robot', vendor: 'Cyclone DDS' }
const viz = { participant: 'P2', name: 'viz', pid: 200, host: 'robot', vendor: 'Cyclone DDS' }
const move = { name: '/move', type: 'nav2_msgs/action/NavigateToPose', link: 'link:action:/move' }

test('W301 nodeFacts lists the process, the topics with type, QoS and link id, and the actions of /ctrl/manager', () => {
  const manager = nodeFacts(cardSnapshot(), '/ctrl/manager', DEFAULTS)!
  expect(manager.kind).toBe('node')
  expect(manager.id).toBe('/ctrl/manager')
  expect(manager.namespace).toBe('/ctrl')
  expect(manager.process).toEqual({ processes: [ctrl], duplicate: null })
  expect(manager.subscribes).toEqual([
    { name: '/cmd', type: 'geometry_msgs/msg/Twist', qos: plain, link: 'link:topic:/cmd' },
    { name: '/joint_states', type: joint, qos: be, link: 'link:topic:/joint_states' },
  ])
  expect(manager.publishes.map((entry) => entry.name)).toEqual([
    '/ctrl/manager/activity', '/ctrl/manager/stat1', '/ctrl/manager/stat2', '/ctrl/manager/stat3', '/ctrl/manager/stat4',
  ])
  expect(manager.publishes[0]).toEqual({
    name: '/ctrl/manager/activity', type: string, qos: { reliability: 'reliable', durability: 'transient local' },
    link: 'link:topic:/ctrl/manager/activity',
  })
  expect(manager.services).toEqual({ serves: [], calls: [], actionsServed: [move], actionsCalled: [] })
})

test('W301 nodeFacts lists the process, the topics and the called action of /viz', () => {
  const v = nodeFacts(cardSnapshot(), '/viz', DEFAULTS)!
  expect(v.process).toEqual({ processes: [viz], duplicate: null })
  expect(v.subscribes.map((entry) => [entry.name, entry.qos])).toEqual([['/joint_states', be], ['/lowstate', plain]])
  expect(v.publishes).toEqual([])
  expect(v.services).toEqual({ serves: [], calls: [], actionsServed: [], actionsCalled: [move] })
  expect(nodeFacts(cardSnapshot(), '/nobody', DEFAULTS)).toBeNull()
})

test('W932 a kept program adds the executable, and a command that differs from it; nothing for any other process', () => {
  const exe = '/opt/ros/jazzy/lib/controller_manager/ros2_control_node'
  const snapshot = cardSnapshot()
  snapshot.local = {
    host: 'robot',
    programs: [
      { participant: 'P1', exe, argv: [exe] },
      { participant: 'P2', exe: '/usr/bin/python3.12', argv: ['/usr/bin/python3', '/opt/my nodes/viz'] },
    ],
  }
  expect(nodeFacts(snapshot, '/ctrl/manager', DEFAULTS)!.process).toEqual({ processes: [{ ...ctrl, exe }], duplicate: null })
  expect(nodeFacts(snapshot, '/viz', DEFAULTS)!.process!.processes[0]).toEqual({
    ...viz, exe: '/usr/bin/python3.12', command: "/usr/bin/python3 '/opt/my nodes/viz'",
  })
  const sim = panelFacts(build({}, snapshot), snapshot, 'proc:P3', DEFAULTS)!
  expect(sim.kind === 'process' && sim.process!.processes[0]).toEqual({ participant: 'P3', name: 'sim', pid: 300, host: 'robot', vendor: 'Cyclone DDS' })
  expect(nodeFacts(snapshot, '/viz', settingsWith({ panelProcess: false }))!.process).toBeNull()
  expect(commandText(['a', '', "it's", 'x y'])).toBe(`a '' 'it'"'"'s' 'x y'`)
})

test('W301 each panel setting off removes only its own part', () => {
  const snapshot = cardSnapshot()
  const full = nodeFacts(snapshot, '/ctrl/manager', DEFAULTS)!
  expect(nodeFacts(snapshot, '/ctrl/manager', settingsWith({ panelProcess: false }))).toEqual({ ...full, process: null })
  expect(nodeFacts(snapshot, '/ctrl/manager', settingsWith({ panelServices: false }))).toEqual({ ...full, services: null })
  const noQos = (entries: typeof full.publishes) => entries.map((entry) => ({ ...entry, qos: null }))
  expect(nodeFacts(snapshot, '/ctrl/manager', settingsWith({ panelQos: false }))).toEqual({
    ...full, publishes: noQos(full.publishes), subscribes: noQos(full.subscribes),
  })
})

test('W301 topics and actions follow infra and actions as the cards do; services follow the hidden-name rule', () => {
  const snapshot = clone(cardSnapshot())
  snapshot.services.push(
    { name: '/ctrl/manager/get_parameters', types: ['rcl_interfaces/srv/GetParameters'], servers: ['/ctrl/manager'], clients: ['/viz'] },
    { name: '/move/_action/send_goal', types: ['nav2_msgs/action/NavigateToPose_SendGoal'], servers: ['/ctrl/manager'], clients: [] },
  )
  const manager = nodeFacts(snapshot, '/ctrl/manager', DEFAULTS)!
  expect(manager.services!.serves).toEqual([
    { name: '/ctrl/manager/get_parameters', type: 'rcl_interfaces/srv/GetParameters', servers: ['/ctrl/manager'], clients: ['/viz'] },
  ])
  expect(nodeFacts(snapshot, '/viz', DEFAULTS)!.services!.calls.map((s) => s.name)).toEqual(['/ctrl/manager/get_parameters'])
  const infra = nodeFacts(snapshot, '/ctrl/manager', settingsWith({ infra: true }))!
  expect(infra.publishes.map((entry) => entry.name)).toContain('/parameter_events')
  expect(infra.services!.serves.map((s) => s.name)).toEqual(['/ctrl/manager/get_parameters', '/move/_action/send_goal'])
  expect(manager.publishes.map((entry) => entry.name)).not.toContain('/parameter_events')
  expect(nodeFacts(snapshot, '/ctrl/manager', settingsWith({ actions: false }))!.services!.actionsServed).toEqual([])
})

test('W301 a duplicate node name lists each of its processes and says how many', () => {
  const snapshot = clone(cardSnapshot())
  snapshot.nodes.find((n) => n.id === '/viz')!.participants = ['P2', 'P3']
  const v = nodeFacts(snapshot, '/viz', DEFAULTS)!
  expect(v.process).toEqual({
    processes: [viz, { participant: 'P3', name: 'sim', pid: 300, host: 'robot', vendor: 'Cyclone DDS' }], duplicate: 2,
  })
})

test('W302 topicFacts gives the type, the state and every writer and reader of /joint_states with its QoS', () => {
  const snapshot = cardSnapshot()
  const facts = topicFacts(snapshot, '/joint_states', DEFAULTS, build())
  expect(facts).toEqual({
    kind: 'topic', name: '/joint_states', types: [joint], state: 'linked',
    writers: [{ title: 'ctrl/broadcaster', process: 'ctrl · pid 100', qos: be, target: 'node:/ctrl/broadcaster' }],
    readers: [
      { title: 'ctrl/manager', process: 'ctrl · pid 100', qos: be, target: 'node:/ctrl/manager' },
      { title: 'viz', process: 'viz · pid 200', qos: be, target: 'node:/viz' },
    ],
  })
  const noQos = topicFacts(snapshot, '/joint_states', settingsWith({ panelQos: false }), build())!
  expect([...noQos.writers, ...noQos.readers].map((end) => end.qos)).toEqual([null, null, null])
  expect(topicFacts(snapshot, '/lowstate', DEFAULTS, build())!.writers).toEqual([{ title: 'sim', process: 'sim · pid 300', qos: plain, target: 'proc:P3' }])
  expect(topicFacts(snapshot, '/cmd', DEFAULTS, build())!.state).toBe('loose')
  expect(topicFacts(snapshot, '/nothing', DEFAULTS, build())).toBeNull()
})

test('W302 topicFacts of /chatter with the late node lists two readers', () => {
  const snapshot = withLateNode(loadSnapshot('snapshot_small.json'))
  const facts = topicFacts(snapshot, '/chatter', DEFAULTS, build({}, snapshot))!
  expect(facts.types).toEqual([string])
  expect(facts.writers.map((end) => end.title)).toEqual(['demo/talker'])
  expect(facts.readers.map((end) => end.title)).toEqual(['demo/late_node', 'demo/listener'])
})

test('W313 panelFacts of a process card, a process box and a namespace box', () => {
  const snapshot = cardSnapshot()
  const sim = panelFacts(build(), snapshot, 'proc:P3', DEFAULTS)
  expect(sim).toEqual({
    kind: 'process', id: 'P3', title: 'sim',
    process: { processes: [{ participant: 'P3', name: 'sim', pid: 300, host: 'robot', vendor: 'Cyclone DDS' }], duplicate: null },
    publishes: [{ name: '/lowstate', type: 'unitree_go/msg/LowState', qos: plain, link: 'link:topic:/lowstate' }],
    subscribes: [],
  })
  const byProcess = build({ view: 'condensed' })
  expect(panelFacts(byProcess, snapshot, 'pg:P1', DEFAULTS)).toEqual({
    kind: 'process-box', id: 'P1', title: 'ctrl', process: { processes: [ctrl], duplicate: null },
    nodes: ['ctrl/broadcaster', 'ctrl/manager'],
  })
  expect(panelFacts(byProcess, snapshot, 'pg:P1', settingsWith({ panelProcess: false }))).toMatchObject({ process: null })
  const byNamespace = build({ view: 'condensed', frameBy: 'namespace' })
  const settings = settingsWith({ view: 'condensed', frameBy: 'namespace' })
  expect(panelFacts(byNamespace, snapshot, 'ns:/ctrl', settings)).toEqual({
    kind: 'namespace', namespace: '/ctrl', nodes: ['broadcaster', 'manager'],
  })
})

test('W313 panelFacts of an action row and line, a pair line, a link id, a topic row, and an id the view lacks', () => {
  const snapshot = cardSnapshot()
  const view = build()
  const action = {
    kind: 'action', name: '/move', types: ['nav2_msgs/action/NavigateToPose'],
    servers: [{ title: 'ctrl/manager', target: 'node:/ctrl/manager' }], clients: [{ title: 'viz', target: 'node:/viz' }],
  }
  expect(panelFacts(view, snapshot, 'node:/viz|out|/move', DEFAULTS)).toEqual(action)
  const moveLine = view.lines.find((l) => l.kind === 'action')!
  expect(panelFacts(view, snapshot, moveLine.id, DEFAULTS)).toEqual(action)
  expect(panelFacts(view, snapshot, 'link:action:/move', DEFAULTS)).toEqual(action)
  const topic = topicFacts(snapshot, '/joint_states', DEFAULTS, view)
  expect(panelFacts(view, snapshot, 'link:topic:/joint_states', DEFAULTS)).toEqual(topic)
  expect(panelFacts(view, snapshot, 'node:/viz|in|/joint_states', DEFAULTS)).toEqual(topic)
  const jointLine = view.lines.find((l) => l.links[0].topic === '/joint_states')!
  expect(panelFacts(view, snapshot, jointLine.id, DEFAULTS)).toEqual(topic)
  expect(panelFacts(view, snapshot, 'node:/ctrl/manager', DEFAULTS)).toEqual(nodeFacts(snapshot, '/ctrl/manager', DEFAULTS))

  const condensed = build({ view: 'condensed' })
  const pair = condensed.lines.find((l) => l.id === 'line:pair:pg:P1>pg:P2')!
  expect(panelFacts(condensed, snapshot, pair.id, DEFAULTS)).toEqual({
    kind: 'pair', source: 'ctrl', target: 'viz',
    links: [{ id: 'link:topic:/joint_states', kind: 'topic', name: '/joint_states' }],
  })

  for (const id of ['node:/nobody', 'proc:P9', 'pg:P9', 'ns:/nowhere', 'line:topic:/x:a>b', 'link:topic:/x', 'node:/viz|in|/x']) {
    expect(panelFacts(view, snapshot, id, DEFAULTS), id).toBeNull()
  }
})

test('W314 each entry selects its link id, its card, or the box that stands for its folded card', () => {
  const snapshot = cardSnapshot()
  expect(nodeFacts(snapshot, '/ctrl/manager', DEFAULTS)!.services!.actionsServed.map((a) => a.link)).toEqual(['link:action:/move'])
  const ends = (patch: Partial<Settings>, name = '/joint_states') => {
    const facts = topicFacts(snapshot, name, settingsWith(patch), build(patch))!
    return [...facts.writers, ...facts.readers].map((end) => end.target)
  }
  expect(ends({})).toEqual(['node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz'])
  expect(ends({ view: 'condensed' })).toEqual(['pg:P1', 'pg:P1', 'pg:P2'])
  expect(ends({ view: 'condensed', frameBy: 'namespace' })).toEqual(['ns:/ctrl', 'ns:/ctrl', 'node:/viz'])
  expect(ends({}, '/lowstate')).toEqual(['proc:P3', 'node:/viz'])
  const action = panelFacts(build(), snapshot, 'link:action:/move', DEFAULTS)
  expect(action).toMatchObject({ servers: [{ title: 'ctrl/manager', target: 'node:/ctrl/manager' }] })
})

test('W1200 askedTopic names a selected topic while its rate or message shows, and the status topic of a selected action with a server while its message shows', () => {
  const snapshot = cardSnapshot()
  const view = build()
  const action = panelFacts(view, snapshot, 'link:action:/move', DEFAULTS)
  const topic = panelFacts(view, snapshot, 'link:topic:/joint_states', DEFAULTS)
  const off = settingsWith({ panelMessage: false, panelRate: false })
  expect(askedTopic(topic, settingsWith({ panelMessage: false, panelRate: true }))).toBe('/joint_states')
  expect(askedTopic(topic, settingsWith({ panelMessage: true, panelRate: false }))).toBe('/joint_states')
  expect(askedTopic(topic, off)).toBeNull()
  expect(askedTopic(action, settingsWith({ panelMessage: true, panelRate: false }))).toBe('/move/_action/status')
  expect(askedTopic(action, settingsWith({ panelMessage: false, panelRate: true }))).toBeNull()
  const serverless = { kind: 'action' as const, name: '/move', types: [], servers: [], clients: [{ title: 'viz', target: 'node:/viz' }] }
  expect(askedTopic(serverless, settingsWith({ panelMessage: true }))).toBeNull()
  expect(askedTopic(panelFacts(view, snapshot, 'node:/viz', DEFAULTS), settingsWith({ panelMessage: true }))).toBeNull()
  expect(askedTopic(null, settingsWith({ panelMessage: true }))).toBeNull()
})
