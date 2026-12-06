import { expect, test } from 'vitest'
import { heldViewport, startZoom } from './viewport'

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

test('W1094 a new layout moves the view with the selected card, else with the card nearest the centre', () => {
  const box = (x: number, y: number) => ({ x, y, width: 200, height: 100 })
  const window = { width: 1000, height: 600 }
  const view = { x: -100, y: -50, zoom: 2 } // shows flow x 50 to 550 and y 25 to 325
  const before = new Map([['a', box(100, 100)], ['b', box(280, 150)], ['far', box(5000, 100)], ['gone', box(260, 130)]])
  const after = new Map([['a', box(400, 700)], ['b', box(290, 120)], ['far', box(5100, 100)], ['new', box(0, 0)]])

  // The selected card moved by (300, 600) flow px: the view moves by that times the zoom, so the card stays on screen.
  expect(heldViewport(view, window, before, after, null, 'a')).toEqual({ x: -700, y: -1250, zoom: 2 })
  // With no selection the view holds `b`, the nearest to the window's centre (300, 175) that is in both layouts; `gone` is nearer but left.
  expect(heldViewport(view, window, before, after, null, null)).toEqual({ x: -120, y: 10, zoom: 2 })
  // A selected card outside the window, a selected topic and a card of one layout only do not hold the view: `b` does.
  for (const selected of ['far', 'topic:/chatter', 'gone', 'new']) expect(heldViewport(view, window, before, after, null, selected)).toEqual({ x: -120, y: 10, zoom: 2 })
  // The element a person just clicked holds the view before the selection does, and outside the window too.
  expect(heldViewport(view, window, before, after, 'far', 'a')).toEqual({ x: -300, y: -50, zoom: 2 })
  expect(heldViewport(view, window, before, after, 'gone', 'a')).toEqual({ x: -700, y: -1250, zoom: 2 })
  // No card in both layouts: nothing to hold.
  expect(heldViewport(view, window, new Map([['gone', box(0, 0)]]), after, null, null)).toBeNull()
})

test('W1231 with the top of the window covered, the start zoom places the graph in the window below the cover', () => {
  const small = startZoom({ x: 0, y: 0, width: 1000, height: 500 }, WINDOW, 60)
  expect(small.zoom).toBe(1.25)
  expect(small.y).toBeCloseTo(60 + (840 - 500 * 1.25) / 2) // centred in the 840 px under the cover
  const large = startZoom({ x: 0, y: 0, width: 3000, height: 2000 }, WINDOW, 60)
  expect(large.y).toBeCloseTo(60 + 16) // the top left corner, 16 px under the cover
  expect(large.x).toBeCloseTo(16)
})
