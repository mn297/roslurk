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
