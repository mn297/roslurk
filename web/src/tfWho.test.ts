import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'
import { ColourRegistry, buildCards } from './cards'
import { DoctorStore, checksOn, doctorFilters, findingTarget, subjectKind } from './doctor'
import { nodeCardId, rowId } from './ids'
import { OrderRegistry } from './order'
import { DEFAULTS } from './settings'
import { settingsWith } from './testFixtures'
import { tfBadges, tfDetail, tfLit, writersOf } from './tf'
import type { DoctorMessage, Finding, Snapshot, TfMessage } from './wire'

// `python -m tools.tf_scenario` writes them: `scenario_tf.json` played 2.5 s through the fake observer.
const read = (name: string) => JSON.parse(readFileSync(new URL(`../../tests/fixtures/tf/${name}`, import.meta.url), 'utf8'))
const SNAPSHOT: Snapshot = read('snapshot_tf.json')
const AMR: TfMessage = read('tf_amr.json')
const CELL: TfMessage = read('tf_cell.json')
const BOTH: TfMessage = { ...AMR, trees: [...AMR.trees, ...CELL.trees], topics: [...AMR.topics, ...CELL.topics], findings: [...AMR.findings, ...CELL.findings] }
const CTX = { snapshot: SNAPSHOT, infra: false }
const TF_SHOWN = settingsWith({ table: true, bottomTab: 'tf' })

/** The `/tf` publisher endpoint of a node. */
const endpointOf = (node: string, topic = '/tf') => SNAPSHOT.topics.find((t) => t.name === topic)!.publishers.find((e) => e.node === node)!.id
const stale = (subject: string, writers: string[], detail: string): Finding => ({
  check: 'tf-stale', severity: 'warning', subject, related: [], writers, readers: [], participants: [], detail,
})
const view = (settings = settingsWith(), tf = false) =>
  buildCards(SNAPSHOT, settings, new Set(), new OrderRegistry(), new ColourRegistry(), tf)

const READERS = 'Every tf2 listener reads the whole tree, so which frames a node looks up is not on the wire: roslurk shows who writes each transform, never who uses it.'

test('W1247 the detail of odom → base_footprint gives its lines, each writer\'s chain, a note per finding and the readers line', () => {
  // A second finding on the transform, so its detail holds two notes.
  const ekf = endpointOf('/ekf_filter_node')
  const message = { ...AMR, findings: [...AMR.findings, stale('odom → base_footprint', [ekf], 'no sample for 1.2 s, after 30 Hz')] }
  const detail = tfDetail(message, 'tf:/:odom>base_footprint', CTX)!
  expect(detail.title).toBe('odom → base_footprint')
  expect(detail.lines).toEqual([
    ['Topic', '/tf'], ['Writer', '/diff_drive_controller at 50 Hz, /ekf_filter_node at 30 Hz'], ['Age', '0 ms'], ['Delay', '—'],
    ['xyz', '3.866 1.031 0.000 m'], ['rpy', '0.0 0.0 40.6 deg'], ['q', '0 0 0.346936 0.937889'],
  ])
  expect(detail.chains).toEqual([
    {
      inputs: [{ topic: '/cmd_vel', from: ['/velocity_smoother'] }],
      writer: '/diff_drive_controller', process: 'ros2_control_node', transform: 'odom → base_footprint on /tf', topic: '/tf',
    },
    {
      inputs: [{ topic: '/imu/data', from: ['/imu_driver'] }, { topic: '/odom', from: ['/diff_drive_controller'] }],
      writer: '/ekf_filter_node', process: 'ekf_node', transform: 'odom → base_footprint on /tf', topic: '/tf',
    },
  ])
  expect(detail.notes).toEqual([
    {
      check: 'tf-two-writers', severity: 'error',
      text: '/diff_drive_controller and /ekf_filter_node both write this transform, so tf2 keeps whichever sample came last and the pose jumps between the two.',
    },
    {
      check: 'tf-stale', severity: 'warning',
      text: 'No sample for 1.2 s, after 30 Hz. A lookup through odom fails with an extrapolation error. Look first at what feeds /ekf_filter_node: /imu/data, /odom.',
    },
  ])
  expect(detail.readers).toBe(`/tf and /tf_static are read by 8 nodes here. ${READERS}`)
  // A static transform's age reads latched; its writer has no rate.
  expect(tfDetail(AMR, 'tf:/:base_footprint>base_link', CTX)!.lines.slice(1, 3)).toEqual([['Writer', '/robot_state_publisher'], ['Age', 'latched']])
})

test('W1247 a root\'s detail and a two-parent frame\'s give their notes; an id the message lacks gives none', () => {
  const root = tfDetail(CELL, 'tf:/cell:camera_link', CTX)!
  expect([root.title, root.lines, root.chains]).toEqual(['camera_link', [['Kind', 'root']], []])
  expect(root.notes).toEqual([{ check: 'tf-roots', severity: 'warning', text: 'camera_link has no parent, so no lookup joins its 5 frames to world.' }])
  expect(root.readers).toBe(`/cell/tf and /cell/tf_static are read by 4 nodes here. ${READERS}`)
  expect(tfDetail(CELL, 'tf:/cell:tool0>gripper_base', CTX)!.notes).toEqual([{
    check: 'tf-two-parents', severity: 'error',
    text: 'gripper_base is the child of flange and of tool0; tf2 keeps the newest, so gripper_base jumps between two trees.',
  }])
  expect(tfDetail(AMR, 'tf:/:base_link>nowhere', CTX)).toBeNull()
  expect(tfDetail(AMR, 'node:/amcl', CTX)).toBeNull()
})

test('W1248 checksOn holds the tf- checks only while the TF tab is shown; each tf- finding names a transform and its row', () => {
  const filters = doctorFilters('')
  const TF = ['tf-two-writers', 'tf-two-parents', 'tf-roots', 'tf-stale']
  expect(checksOn(['types'], filters)).toEqual(['types', 'silent', 'slow'])
  expect(checksOn(['types'], filters, true)).toEqual(['types', 'silent', 'slow', ...TF])
  expect(checksOn(['types'], doctorFilters('skip=tf-stale'), true)).toEqual(['types', 'silent', 'slow', ...TF.slice(0, 3)])
  const all = [...AMR.findings, ...CELL.findings]
  expect(all.map((f) => subjectKind(f, SNAPSHOT))).toEqual(['transform', 'transform', 'transform', 'transform'])
  const target = (subject: string) => {
    const f = all.find((one) => one.subject === subject)!
    return findingTarget(f, subjectKind(f, SNAPSHOT))
  }
  expect(target('odom → base_footprint')).toBe('tf:/:odom>base_footprint')
  expect(target('map → odom')).toBe('tf:/:map>odom')
  expect(target('/cell: gripper_base')).toBe('tf:/cell:flange>gripper_base') // the child's first row
  expect(target('/cell: camera_link')).toBe('tf:/cell:camera_link') // the root's row
})

test('W1248 the doctor store shows the TF findings it was handed only while the TF tab is shown', () => {
  const doctor: DoctorMessage = {
    type: 'doctor', schema: 1, source: { transport: 'fake', domain: null }, checks: ['types'],
    counts: { error: 0, warning: 0, info: 0 }, hidden: 0, findings: [],
  }
  const store = new DoctorStore()
  store.set(doctor, 0)
  store.setTf(AMR.findings)
  const shown = () => store.view()!.findings.map((f) => `${f.check} ${f.subject}`)
  store.setInput({ view: null, snapshot: SNAPSHOT, filters: doctorFilters(''), settings: DEFAULTS })
  expect(shown()).toEqual([])
  store.setInput({ view: null, snapshot: SNAPSHOT, filters: doctorFilters(''), settings: TF_SHOWN })
  expect(shown()).toEqual(['tf-two-writers odom → base_footprint', 'tf-stale map → odom'])
  expect(store.view()!.kinds).toEqual(['transform', 'transform'])
  store.setTf([])
  expect(shown()).toEqual([])
  store.stop()
})

test('W1249 writersOf lists each writer node, sorted, with its transforms, and writer unknown last', () => {
  expect(writersOf(AMR, SNAPSHOT)).toEqual([
    { node: '/amcl', transforms: ['map → odom'] },
    { node: '/diff_drive_controller', transforms: ['odom → base_footprint'] },
    { node: '/ekf_filter_node', transforms: ['odom → base_footprint'] },
    {
      node: '/robot_state_publisher', transforms: [
        'base_footprint → base_link', 'base_link → battery_link', 'base_link → caster_link', 'base_link → front_bumper_link',
        'base_link → imu_link', 'base_link → laser_frame', 'base_link → left_wheel_link', 'base_link → rear_bumper_link',
        'base_link → right_wheel_link',
      ],
    },
  ])
  const unnamed: TfMessage = structuredClone(AMR)
  unnamed.trees[0].transforms.find((t) => t.child === 'odom')!.writers = [{ endpoint: null, hz: null, last: 0 }]
  const list = writersOf(unnamed, SNAPSHOT)
  expect(list.map((w) => w.node)).toEqual(['/diff_drive_controller', '/ekf_filter_node', '/robot_state_publisher', null])
  expect(list.at(-1)!.transforms).toEqual(['map → odom'])
})

test('W1250 a transform lights its writers\' cards and their other transforms; a card lights its node\'s transforms', () => {
  const cards = view(settingsWith(), true)
  const lit = tfLit('tf:/:odom>base_footprint', BOTH, SNAPSHOT, cards)
  expect([...lit].sort()).toEqual([
    nodeCardId('/diff_drive_controller'), nodeCardId('/ekf_filter_node'), 'tf:/:odom>base_footprint',
  ])
  const rsp = tfLit('tf:/:base_link>imu_link', BOTH, SNAPSHOT, cards)
  expect(rsp.has(nodeCardId('/robot_state_publisher'))).toBe(true)
  expect([...rsp].filter((id) => id.startsWith('tf:')).length).toBe(9)
  expect([...tfLit(nodeCardId('/cell/static_transform_publisher_7c1e'), BOTH, SNAPSHOT, cards)]).toEqual(['tf:/cell:flange>gripper_base'])
  expect([...tfLit(nodeCardId('/amcl'), BOTH, SNAPSHOT, cards)]).toEqual(['tf:/:map>odom'])
  expect(tfLit(nodeCardId('/bt_navigator'), BOTH, SNAPSHOT, cards).size).toBe(0)
  // A writer folded into a box lights the box.
  const condensed = view(settingsWith({ view: 'condensed' }), true)
  const box = condensed.drawnAs.get(nodeCardId('/amcl'))!
  expect(box).not.toBe(nodeCardId('/amcl'))
  expect(tfLit('tf:/:map>odom', BOTH, SNAPSHOT, condensed).has(box)).toBe(true)
})

test('W1251 while the TF tab is shown, a TF writer\'s card gets its TF topic rows with infra off, and they draw no line', () => {
  const rowsOf = (cards: ReturnType<typeof view>, node: string) =>
    cards.cards.find((c) => c.id === nodeCardId(node))!.rows.filter((r) => r.topic.endsWith('tf') || r.topic.endsWith('tf_static'))
  const shown = view(settingsWith(), true)
  expect(rowsOf(shown, '/robot_state_publisher').map((r) => [r.side, r.topic, r.state, r.port])).toEqual([
    ['out', '/tf', 'bus', null], ['out', '/tf_static', 'bus', null]])
  expect(rowsOf(shown, '/amcl').map((r) => [r.side, r.topic])).toEqual([['out', '/tf']]) // a reader of /tf gets no in row
  expect(rowsOf(shown, '/bt_navigator')).toEqual([])
  expect(shown.lines.some((l) => l.links.some((link) => link.topic === '/tf' || link.topic === '/tf_static'))).toBe(false)
  expect(shown.cardOfEndpoint.get(endpointOf('/amcl'))).toBe(nodeCardId('/amcl'))
  // Hidden tab: no /tf row with infra off; /cell/tf, no infrastructure name, keeps its lines either way.
  const hidden = view(settingsWith(), false)
  expect(rowsOf(hidden, '/robot_state_publisher')).toEqual([])
  expect(hidden.lines.some((l) => l.links.some((link) => link.topic === '/cell/tf'))).toBe(true)
  expect(shown.lines.filter((l) => l.links.some((link) => link.topic === '/cell/tf')).length)
    .toBe(hidden.lines.filter((l) => l.links.some((link) => link.topic === '/cell/tf')).length)
  // With infra on, the rows are there without the tab, as bus rows.
  expect(rowsOf(view(settingsWith({ infra: true }), false), '/robot_state_publisher').map((r) => r.state)).toEqual(['bus', 'bus'])
  expect(rowId(nodeCardId('/amcl'), { side: 'out', topic: '/tf' })).toBe(rowsOf(shown, '/amcl').map((r) => rowId(nodeCardId('/amcl'), r))[0])
})

test('W1252 a TF writer\'s card shows one pill per tf- check that names its endpoint, errors first', () => {
  const ekf = endpointOf('/ekf_filter_node')
  const message = { ...BOTH, findings: [stale('odom → base_footprint', [ekf], 'no sample for 1.2 s, after 30 Hz'), ...BOTH.findings] }
  const badges = tfBadges(message, SNAPSHOT)
  expect(Object.fromEntries(badges)).toEqual({
    [nodeCardId('/amcl')]: ['stale'],
    [nodeCardId('/cell/robot_state_publisher')]: ['2 parents'],
    [nodeCardId('/cell/static_transform_publisher_7c1e')]: ['2 parents'],
    [nodeCardId('/diff_drive_controller')]: ['2 writers'],
    [nodeCardId('/ekf_filter_node')]: ['2 writers', 'stale'],
  })
})
