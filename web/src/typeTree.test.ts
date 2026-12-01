import { expect, test } from 'vitest'
import { definitionsFromBundle, definitionsFromTexts } from './decode'
import { partTypes, typeTree, type TypeLine } from './typeTree'

/** Flatten a tree to `path type`, with ` = value` for a value and a `const ` prefix for a constant. */
const flat = (line: TypeLine): string[] =>
  line.children.flatMap((child) => [
    `${child.constant ? 'const ' : ''}${child.path} ${child.type}${child.value === null ? '' : ` = ${child.value}`}`,
    ...flat(child),
  ])

test('W316 the type tree of a bundled Imu reaches the primitives, with Time as ROS 2 declares it', async () => {
  const imu = (await definitionsFromBundle('sensor_msgs/msg/Imu'))!
  const tree = typeTree(imu)
  expect(tree.type).toBe('sensor_msgs/msg/Imu')
  const lines = flat(tree).map((line) => line.split(' = ')[0]) // the bundle's defaults are not checked here
  expect(lines.slice(0, 11)).toEqual([
    'header std_msgs/msg/Header',
    'header.stamp builtin_interfaces/msg/Time',
    'header.stamp.sec int32',
    'header.stamp.nanosec uint32',
    'header.frame_id string',
    'orientation geometry_msgs/msg/Quaternion',
    'orientation.x float64',
    'orientation.y float64',
    'orientation.z float64',
    'orientation.w float64',
    'orientation_covariance float64[9]',
  ])
  expect(lines).toContain('angular_velocity.x float64')
  expect(lines).toContain('linear_acceleration_covariance float64[9]')
  expect(lines.some((line) => line.startsWith('const '))).toBe(false)
  expect(tree.children[0].children.map((child) => child.name)).toEqual(['stamp', 'frame_id'])
})

test('W316 the type tree shows bytes, bounds, arrays, a nested array, a default and a constant after the fields', () => {
  const mixed = definitionsFromTexts('test_msgs/msg/Mixed', {
    'test_msgs/msg/Mixed':
      'uint8 FOO=1\nbyte b\nstring<=10 s\nfloat64[3] fixed\nfloat64[<=3] bounded\nint32[] open\n' +
      'geometry_msgs/Point[] points\nint32 count 2\n',
    'geometry_msgs/msg/Point': 'float64 x\nfloat64 y\nfloat64 z\n',
  })!
  expect(flat(typeTree(mixed))).toEqual([
    'b byte',
    's string<=10',
    'fixed float64[3]',
    'bounded float64[<=3]',
    'open int32[]',
    'points geometry_msgs/msg/Point[]',
    'points.x float64',
    'points.y float64',
    'points.z float64',
    'count int32 = 2',
    'const FOO uint8 = 1',
  ])
})

test('W1040 a service and an action have parts, a message none; a part with no field gives a tree with no line', () => {
  expect(partTypes('a/srv/B')).toEqual([{ name: 'request', type: 'a/srv/B_Request' }, { name: 'response', type: 'a/srv/B_Response' }])
  expect(partTypes('a/action/B').map((part) => part.type)).toEqual(['a/action/B_Goal', 'a/action/B_Result', 'a/action/B_Feedback'])
  expect(partTypes('a/msg/B')).toEqual([])
  expect(partTypes('B')).toEqual([])
  expect(typeTree(definitionsFromTexts('a/srv/B_Request', { 'a/srv/B_Request': '' })!).children).toEqual([])
  const goal = definitionsFromTexts('a/action/B_Goal', { 'a/action/B_Goal': 'Pose to\nbyte flag\n', 'a/msg/Pose': 'float64 x\n' })!
  expect(flat(typeTree(goal))).toEqual(['to a/msg/Pose', 'to.x float64', 'flag byte'])
})
