import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'
import { DEFAULTS, parseSettings, settingsQuery } from './settings'
import { dimRepeats, rpyOf, tfCounts, tfRows, tfStateLine, type TfRow } from './tf'
import type { Snapshot, TfMessage } from './wire'

// `python -m tools.tf_scenario` writes them: `scenario_tf.json` played 2.5 s through the fake observer.
const read = (name: string) => JSON.parse(readFileSync(new URL(`../../tests/fixtures/tf/${name}`, import.meta.url), 'utf8'))
const SNAPSHOT: Snapshot = read('snapshot_tf.json')
const AMR: TfMessage = read('tf_amr.json')
const CELL: TfMessage = read('tf_cell.json')
const CTX = { snapshot: SNAPSHOT, infra: false }
const NONE = new Set<string>()

const frames = (rows: readonly TfRow[]) => rows.map((row) => `${row.guide}${row.frame}`)
const row = (rows: readonly TfRow[], id: string) => rows.find((r) => r.id === id)!
/** A copy of the amr message with one transform changed. */
function amrWith(child: string, patch: object): TfMessage {
  const copy: TfMessage = structuredClone(AMR)
  const tree = copy.trees[0]
  tree.transforms = tree.transforms.map((t) => (t.child === child ? { ...t, ...patch } : t))
  return copy
}

test('W1242 bottomTab parses and round-trips in the URL, and the strip counts frames, transforms and writer nodes', () => {
  expect(DEFAULTS.bottomTab).toBe('topics')
  expect(parseSettings('bottomTab=tf').bottomTab).toBe('tf')
  expect(parseSettings('bottomTab=bogus').bottomTab).toBe('topics')
  expect(settingsQuery({ ...DEFAULTS, bottomTab: 'tf' })).toBe('bottomTab=tf')
  expect(parseSettings(settingsQuery({ ...DEFAULTS, bottomTab: 'tf' }))).toEqual({ ...DEFAULTS, bottomTab: 'tf' })
  // /robot_state_publisher writes /tf and /tf_static through two endpoints: one writer.
  expect(tfCounts(AMR, SNAPSHOT)).toBe('12 frames · 11 transforms · 4 writers')
  expect(tfCounts(CELL, SNAPSHOT)).toBe('19 frames · 18 transforms · 3 writers')
})

test('W1242 each state that is not counting gives its one line', () => {
  expect(tfStateLine(null)).toBe('waiting for /tf')
  expect(tfStateLine({ ...AMR, state: 'waiting' })).toBe('waiting for /tf')
  expect(tfStateLine({ ...AMR, state: 'no_topic' })).toBe('no TF topic in this system')
  expect(tfStateLine({ ...AMR, state: 'off' })).toBe('off: serve runs with --no-subscribe')
  expect(tfStateLine({ ...AMR, state: 'replay' })).toBe('no taps in a replay')
  expect(tfStateLine(AMR)).toBeNull()
})

test('W1243 tfRows lists the frames in tree order with their guides, roots first and children by name', () => {
  const rows = tfRows(AMR, 'tree', NONE, CTX)
  expect(frames(rows)).toEqual([
    'map', '└─odom', '  └─base_footprint', '    └─base_link',
    '      ├─battery_link', '      ├─caster_link', '      ├─front_bumper_link', '      ├─imu_link', '      ├─laser_frame',
    '      ├─left_wheel_link', '      ├─rear_bumper_link', '      └─right_wheel_link',
  ])
  const root = rows[0]
  expect([root.id, root.transform, root.cells.kind, root.cells.topic, root.cells.writer, root.fold]).toEqual(['tf:/:map', null, 'root', '', '', 'open'])
  expect(row(rows, 'tf:/:odom>base_footprint').fold).toBe('open')
  expect(row(rows, 'tf:/:base_link>imu_link').fold).toBeNull()
})

test('W1243 a tree other than / starts with its heading, a second root comes after the first, a two-parent frame sits under each parent', () => {
  const rows = tfRows(CELL, 'tree', NONE, CTX)
  expect([rows[0].kind, rows[0].frame]).toEqual(['tree', 'tree /cell · 19 frames'])
  expect(frames(rows.slice(1))).toEqual([
    'world', '└─base_link', '  ├─base_link_inertia', '  └─shoulder_link', '    └─upper_arm_link', '      └─forearm_link',
    '        └─wrist_1_link', '          └─wrist_2_link', '            └─wrist_3_link', '              └─flange',
    '                ├─gripper_base', '                │ ├─left_finger', '                │ └─right_finger',
    '                └─tool0', '                  └─gripper_base', '                    ├─left_finger', '                    └─right_finger',
    'camera_link', '├─camera_color_frame', '│ └─camera_color_optical_frame', '└─camera_depth_frame', '  └─camera_depth_optical_frame',
  ])
  const twice = rows.filter((r) => r.frame === 'gripper_base')
  expect(twice.map((r) => r.id)).toEqual(['tf:/cell:flange>gripper_base', 'tf:/cell:tool0>gripper_base'])
  expect(twice.map((r) => r.pills.map((p) => p.text))).toEqual([['2 parents'], ['2 parents']])
  expect(row(rows, 'tf:/cell:camera_link').pills).toEqual([{ text: 'second root', severity: 'warning' }])
  expect(row(rows, 'tf:/cell:world').pills).toEqual([])
})

test('W1243 a folded frame keeps its row and loses its subtree, in its own tree only', () => {
  const rows = tfRows(CELL, 'tree', new Set(['/cell:wrist_1_link', '/:wrist_2_link']), CTX)
  expect(frames(rows.slice(6, 9))).toEqual(['      └─forearm_link', '        └─wrist_1_link', 'camera_link'])
  expect(row(rows, 'tf:/cell:forearm_link>wrist_1_link').fold).toBe('folded')
  expect(rows.some((r) => r.frame === 'flange')).toBe(false)
  expect(frames(tfRows(AMR, 'tree', new Set(['/:map']), CTX))).toEqual(['map'])
})

test('W1244 a transform row writes each cell of the column table', () => {
  const rows = tfRows(AMR, 'tree', NONE, CTX)
  // Two writers: each rate in writer order, both names, both nodes' inputs past the infrastructure topics.
  const odom = row(rows, 'tf:/:odom>base_footprint')
  expect(odom.cells).toEqual({
    kind: 'dynamic', topic: '/tf', rate: '50 + 30', age: '0', delay: '—', writer: '/diff_drive_controller, /ekf_filter_node',
    fedBy: '/cmd_vel, /imu/data, /odom', x: '3.866', y: '1.031', z: '0.000', roll: '0.0', pitch: '0.0', yaw: '40.6',
  })
  expect([odom.pills, odom.severity]).toEqual([[{ text: '2 writers', severity: 'error' }], 'error'])
  expect(odom.writers.map((w) => [w.node, w.process])).toEqual([
    ['/diff_drive_controller', 'ros2_control_node'], ['/ekf_filter_node', 'ekf_node']])
  // A static transform: latched, no rate and no delay.
  expect(row(rows, 'tf:/:base_footprint>base_link').cells).toMatchObject(
    { kind: 'static', topic: '/tf_static', rate: '—', age: 'latched', delay: '—', writer: '/robot_state_publisher', fedBy: '/joint_states' })
  // A stale transform: its age with thousands, its pill; minus signs and a half turn.
  const map = row(rows, 'tf:/:map>odom')
  expect([map.cells.age, map.cells.rate, map.cells.y, map.stale, map.pills]).toEqual(
    ['1,520', '20', '−1.204', true, [{ text: 'stale 1.5 s', severity: 'warning' }]])
  expect(row(rows, 'tf:/:base_link>left_wheel_link').cells.roll).toBe('−90.0')
  expect(row(rows, 'tf:/:base_link>rear_bumper_link').cells.yaw).toBe('180.0')
  expect(row(rows, 'tf:/:base_link>imu_link').cells.fedBy).toBe('/joint_states')
  expect(tfRows(AMR, 'tree', NONE, { ...CTX, infra: true }).find((r) => r.id === 'tf:/:odom>base_footprint')!.cells.fedBy)
    .toBe('/cmd_vel, /imu/data, /odom, /tf, /tf_static')
})

test('W1244 the delay reads whole ms, a dash with none, clocks differ past 5 s; a writer reads gone or one of N', () => {
  const delay = (value: number | null) => row(tfRows(amrWith('odom', { delay: value }), 'tree', NONE, CTX), 'tf:/:map>odom').cells.delay
  expect([delay(0.0123), delay(-0.004), delay(null), delay(4.9), delay(5.2), delay(-6)]).toEqual(
    ['12', '−4', '—', '4900', 'clocks differ', 'clocks differ'])
  const unnamed = amrWith('odom', { writers: [{ endpoint: null, hz: null, last: 0 }] })
  const twoWriters: Snapshot = structuredClone(SNAPSHOT)
  const tf = twoWriters.topics.find((t) => t.name === '/tf')!
  tf.publishers = tf.publishers.filter((e) => e.node === '/amcl' || e.node === '/ekf_filter_node')
  const one = row(tfRows(unnamed, 'tree', NONE, { snapshot: twoWriters, infra: false }), 'tf:/:map>odom')
  expect([one.cells.writer, one.writers[0].title, one.cells.rate, one.cells.fedBy]).toEqual(['one of 2', '/amcl, /ekf_filter_node', '—', '—'])
  const gone = amrWith('odom', { writers: [{ endpoint: 'ff'.repeat(16), hz: 20, last: 0 }] })
  expect(row(tfRows(gone, 'tree', NONE, CTX), 'tf:/:map>odom').cells.writer).toBe('gone')
  expect(row(tfRows(amrWith('odom', { age: 12.4 }), 'tree', NONE, CTX), 'tf:/:map>odom').cells.age).toBe('12,400')
})

test('W1245 dimRepeats dims a Kind, Topic, Writer or Fed by cell equal to the one above, never across a tree or group', () => {
  const rows = dimRepeats(tfRows(AMR, 'tree', NONE, CTX))
  const dim = (id: string) => [...row(rows, id).dim].sort()
  expect(dim('tf:/:map>odom')).toEqual([]) // under the root, whose cells are empty
  expect(dim('tf:/:odom>base_footprint')).toEqual(['kind', 'topic'])
  expect(dim('tf:/:base_link>battery_link')).toEqual(['fedBy', 'kind', 'topic', 'writer'])
  expect(dim('tf:/:base_link>left_wheel_link')).toEqual(['fedBy', 'writer'])
  // Two trees in one message: the first row of /cell follows its heading, not the last row of /.
  const both: TfMessage = { ...AMR, trees: [...AMR.trees, ...CELL.trees], findings: [...AMR.findings, ...CELL.findings] }
  const joined = dimRepeats(tfRows(both, 'tree', NONE, CTX))
  expect(row(joined, 'tf:/cell:world>base_link').dim.size).toBe(0)
  // By writer: the first row of each group starts afresh.
  const grouped = dimRepeats(tfRows(AMR, 'writer', NONE, CTX))
  for (const [i, r] of grouped.entries()) if (grouped[i - 1]?.kind === 'group') expect(r.dim.size, r.id).toBe(0)
  expect(grouped.filter((r) => r.kind === 'frame' && r.dim.has('writer')).length).toBeGreaterThan(0)
})

test('W1246 writer mode lists a transform under each of its writers and writer unknown last; tfMode round-trips', () => {
  expect(DEFAULTS.tfMode).toBe('tree')
  expect(parseSettings('tfMode=writer').tfMode).toBe('writer')
  expect(settingsQuery({ ...DEFAULTS, tfMode: 'writer' })).toBe('tfMode=writer')
  const rows = tfRows(amrWith('base_link', { writers: [{ endpoint: null, hz: null, last: 0 }] }), 'writer', NONE, CTX)
  expect(rows.map((r) => (r.kind === 'group' ? `[${r.frame}] ${r.cells.topic}` : r.frame))).toEqual([
    '[/amcl] process component_container_isolated · writes 1', 'map → odom',
    '[/diff_drive_controller] process ros2_control_node · writes 1', 'odom → base_footprint',
    '[/ekf_filter_node] process ekf_node · writes 1', 'odom → base_footprint',
    '[/robot_state_publisher] process robot_state_publisher · writes 8',
    'base_link → battery_link', 'base_link → caster_link', 'base_link → front_bumper_link', 'base_link → imu_link',
    'base_link → laser_frame', 'base_link → left_wheel_link', 'base_link → rear_bumper_link', 'base_link → right_wheel_link',
    '[writer unknown] ', 'base_footprint → base_link',
  ])
  expect(rows.filter((r) => r.kind === 'frame').every((r) => r.guide === '' && r.fold === null)).toBe(true)
})

test('W1253 rpyOf gives roll, pitch and yaw in degrees by the ZYX rule, with the sine of pitch clamped', () => {
  const s45 = Math.SQRT1_2
  expect(rpyOf([0, 0, s45, s45]).map((a) => Math.round(a * 1e6) / 1e6)).toEqual([0, 0, 90])
  // The quaternion of roll 30, pitch 20, yaw 10, as tf2's setRPY makes it.
  const [r, p, y] = [30, 20, 10].map((deg) => (deg * Math.PI) / 360)
  const q = [
    Math.sin(r) * Math.cos(p) * Math.cos(y) - Math.cos(r) * Math.sin(p) * Math.sin(y),
    Math.cos(r) * Math.sin(p) * Math.cos(y) + Math.sin(r) * Math.cos(p) * Math.sin(y),
    Math.cos(r) * Math.cos(p) * Math.sin(y) - Math.sin(r) * Math.sin(p) * Math.cos(y),
    Math.cos(r) * Math.cos(p) * Math.cos(y) + Math.sin(r) * Math.sin(p) * Math.sin(y),
  ]
  expect(rpyOf(q).map((a) => Math.round(a * 1e6) / 1e6)).toEqual([30, 20, 10])
  const half = Math.sqrt(1.0000001 / 2) // 2 (w y − z x) = 1.0000001: past 1 by rounding
  expect(rpyOf([0, half, 0, half])[1]).toBe(90)
})
