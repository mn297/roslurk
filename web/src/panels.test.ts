import { expect, test } from 'vitest'
import { PANELS, dragWidth, keyWidth } from './panels'

test('W406 a drag or an arrow key moves a panel edge inside its bounds', () => {
  expect(PANELS.left).toEqual({ start: 440, min: 240, max: 900 })
  expect([PANELS.right.min, PANELS.right.max]).toEqual([200, 900])
  expect(dragWidth('left', 440, 100)).toBe(540)
  expect(dragWidth('right', 260, 100)).toBe(200) // the right edge moved right: 160 px is under the bound
  expect(dragWidth('right', 260, -80)).toBe(340)
  expect(dragWidth('left', 440, -1000)).toBe(240)
  expect(dragWidth('left', 440, 1000)).toBe(900)
  expect(dragWidth('right', 400, -1000)).toBe(900)
  expect(keyWidth('left', 440, 'ArrowLeft')).toBe(424)
  expect(keyWidth('left', 440, 'ArrowRight')).toBe(456)
  expect(keyWidth('right', 300, 'ArrowLeft')).toBe(316)
  expect(keyWidth('right', 300, 'ArrowRight')).toBe(284)
  expect(keyWidth('right', 300, 'Enter')).toBeNull()
})

test('W1047 a drag or an arrow key moves the table top edge inside its bounds; up makes the table taller', () => {
  expect(PANELS.bottom).toEqual({ start: 360, min: 120, max: 900 })
  expect(dragWidth('bottom', 240, 100)).toBe(140) // the edge moved down
  expect(dragWidth('bottom', 240, -100)).toBe(340)
  expect(dragWidth('bottom', 240, 1000)).toBe(120)
  expect(dragWidth('bottom', 240, -1000)).toBe(900)
  expect(keyWidth('bottom', 240, 'ArrowUp')).toBe(256)
  expect(keyWidth('bottom', 240, 'ArrowDown')).toBe(224)
  expect(keyWidth('bottom', 240, 'ArrowLeft')).toBeNull()
  expect(keyWidth('left', 440, 'ArrowUp')).toBeNull()
})

test('W1240 a drag or an arrow key moves the message body bottom edge inside its bounds; down makes it taller', () => {
  expect(PANELS.message).toEqual({ start: 420, min: 60, max: 2000 })
  expect(dragWidth('message', 420, 100)).toBe(520) // the edge moved down
  expect(dragWidth('message', 420, -100)).toBe(320)
  expect(dragWidth('message', 420, -1000)).toBe(60)
  expect(dragWidth('message', 420, 5000)).toBe(2000)
  expect(keyWidth('message', 420, 'ArrowDown')).toBe(436)
  expect(keyWidth('message', 420, 'ArrowUp')).toBe(404)
  expect(keyWidth('message', 420, 'ArrowLeft')).toBeNull()
})
