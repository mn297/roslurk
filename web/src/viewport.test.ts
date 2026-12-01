import { expect, test } from 'vitest'
import { startZoom } from './viewport'

const WINDOW = { width: 1600, height: 900 } // px, the canvas of W215

test('W215 the start zoom shows a small graph whole at 1.25 at most, and a large one from its top left at 10 px text', () => {
  const small = startZoom({ x: 0, y: 0, width: 1000, height: 500 }, WINDOW)
  expect(small.zoom).toBe(1.25)
  expect(small.x).toBeCloseTo((1600 - 1000 * 1.25) / 2) // centred
  expect(small.y).toBeCloseTo((900 - 500 * 1.25) / 2)
  const large = startZoom({ x: 0, y: 0, width: 3000, height: 2000 }, WINDOW)
  expect(large.zoom).toBeCloseTo(10 / 11)
  expect(large.x).toBeCloseTo(16) // the graph's top left corner, 16 px into the window
  expect(large.y).toBeCloseTo(16)
})

test('W215 a graph whose fit keeps 10 px text is shown whole at the fit scale, and an offset graph keeps its corner 16 px in', () => {
  const fit = (1600 - 32) / 1500 // the width binds: 11 px text shows at 11.5 px
  const middle = startZoom({ x: 0, y: 0, width: 1500, height: 800 }, WINDOW)
  expect(middle.zoom).toBeCloseTo(fit)
  expect(middle.x).toBeCloseTo(16)
  expect(middle.y).toBeCloseTo((900 - 800 * fit) / 2)
  const shifted = startZoom({ x: 200, y: -50, width: 3000, height: 2000 }, WINDOW)
  expect(shifted.x).toBeCloseTo(16 - 200 * (10 / 11))
  expect(shifted.y).toBeCloseTo(16 + 50 * (10 / 11))
  const placed = startZoom({ x: 300, y: 40, width: 1000, height: 500 }, WINDOW)
  expect(placed.x + 300 * placed.zoom).toBeCloseTo((1600 - 1000 * 1.25) / 2)
  expect(placed.y + 40 * placed.zoom).toBeCloseTo((900 - 500 * 1.25) / 2)
})
