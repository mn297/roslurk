import { expect, test } from 'vitest'
import type { Point, Rect } from './cardLayout'
import { routeChannels } from './channelRouter'

const rect = (x: number, y: number, width: number, height: number): Rect => ({ x, y, width, height })

/** Tell whether the segment from p to q, level or upright, passes through the inside of r. */
const crosses = (p: Point, q: Point, r: Rect) =>
  Math.max(p.x, q.x) > r.x && Math.min(p.x, q.x) < r.x + r.width && Math.max(p.y, q.y) > r.y && Math.min(p.y, q.y) < r.y + r.height

function checkPath(path: Point[], from: Point, to: Point, tiles: Rect[]) {
  expect(path[0]).toEqual(from)
  expect(path.at(-1)).toEqual(to)
  expect(path.length).toBeGreaterThan(2)
  for (let i = 1; i < path.length; i++) {
    const [p, q] = [path[i - 1], path[i]]
    expect(Math.abs(p.x - q.x) < 1e-9 || Math.abs(p.y - q.y) < 1e-9, `segment ${i} is level or upright`).toBe(true)
    for (const t of tiles) expect(crosses(p, q, t), `segment ${i} crosses a tile`).toBe(false)
  }
}

test('W228 a path goes round a tile that stands between its two ends', () => {
  const tiles = [rect(0, 0, 100, 100), rect(200, -50, 100, 200), rect(400, 0, 100, 100)]
  const from = { x: 100, y: 50 }
  const to = { x: 400, y: 50 }
  const { paths, failed } = routeChannels(tiles, [{ id: 'a', from, to }])
  expect(failed).toEqual([])
  checkPath(paths.get('a')!, from, to, tiles)
})

test('W228 a reader left of its writer: the path leaves east and enters from the west', () => {
  const tiles = [rect(300, 0, 100, 100), rect(0, 0, 100, 100)]
  const from = { x: 400, y: 50 }
  const to = { x: 0, y: 50 }
  const { paths, failed } = routeChannels(tiles, [{ id: 'back', from, to }])
  expect(failed).toEqual([])
  const path = paths.get('back')!
  checkPath(path, from, to, tiles)
  expect(path[1].x).toBeGreaterThan(from.x)
  expect(path.at(-2)!.x).toBeLessThan(to.x)
})

test('W228 two paths through one gap run 4 px apart', () => {
  const tiles = [rect(0, 0, 100, 300), rect(140, 0, 100, 300), rect(300, 400, 100, 100)]
  const requests = [
    { id: 'one', from: { x: 100, y: 100 }, to: { x: 300, y: 450 } },
    { id: 'two', from: { x: 100, y: 150 }, to: { x: 300, y: 470 } },
  ]
  const { paths, failed } = routeChannels(tiles, requests)
  expect(failed).toEqual([])
  for (const q of requests) checkPath(paths.get(q.id)!, q.from, q.to, tiles)
  // The first upright run of each path stands in the 40 px gap between the two tall tiles.
  const run = (id: string) => paths.get(id)![1].x
  expect(run('one')).toBeGreaterThan(100)
  expect(run('one')).toBeLessThan(140)
  expect(Math.abs(run('one') - run('two'))).toBeCloseTo(4)
})
