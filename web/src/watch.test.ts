import ELK from 'elkjs/lib/elk.bundled.js'
import { expect, test } from 'vitest'
import { rowCentres } from './cardGeometry'
import { layoutBounds, layoutCards, type CardLayout, type Rect } from './cardLayout'
import { ColourRegistry, buildCards, type CardView } from './cards'
import { DEFAULTS } from './settings'
import { cardSnapshot } from './testFixtures'
import { OrderRegistry } from './order'
import { visibleTopics } from './watch'

/** Each row's page position: the middle of its card, at the row's height, in flow coordinates. */
function rowPoints(view: CardView, layout: CardLayout): { topic: string; x: number; y: number }[] {
  const parent = new Map<string, string | null>([...view.frames.map((f) => [f.id, f.parent] as const), ...view.cards.map((c) => [c.id, c.frame] as const)])
  const origin = (id: string | null): { x: number; y: number } => {
    if (id === null) return { x: 0, y: 0 }
    const rect = layout.rects.get(id)!
    const up = origin(parent.get(id) ?? null)
    return { x: up.x + rect.x, y: up.y + rect.y }
  }
  return view.cards.flatMap((card) => {
    const at = origin(card.id)
    const ys = rowCentres(card, 'normal')
    return card.rows.map((row, i) => ({ topic: row.topic, x: at.x + card.width / 2, y: at.y + ys[i] }))
  })
}

test('W305 the topics with a publisher and a row in the window, nearest its centre first', async () => {
  const snapshot = cardSnapshot()
  const view = buildCards(snapshot, DEFAULTS, new Set(), new OrderRegistry(), new ColourRegistry())
  const layout = await layoutCards(view, new ELK(), 'normal')
  const bounds = layoutBounds(view, layout)
  const all = visibleTopics(view, layout, bounds, snapshot)
  const published = new Set(snapshot.topics.filter((t) => t.publishers.length > 0).map((t) => t.name))
  expect(all.length).toBeGreaterThan(3)
  expect(all).not.toContain('/cmd') // a reader only
  expect(all).not.toContain('/move') // an action
  for (const topic of all) expect(published.has(topic)).toBe(true)
  expect(new Set(all)).toEqual(new Set(rowPoints(view, layout).map((p) => p.topic).filter((t) => published.has(t))))

  const left: Rect = { ...bounds, width: bounds.width / 2 }
  const inLeft = visibleTopics(view, layout, left, snapshot)
  const points = rowPoints(view, layout)
  const inside = (p: { x: number; y: number }) => p.x >= left.x && p.x <= left.x + left.width && p.y >= left.y && p.y <= left.y + left.height
  const expected = new Set(points.filter(inside).map((p) => p.topic).filter((t) => published.has(t)))
  expect(new Set(inLeft)).toEqual(expected)
  expect(inLeft.length).toBeLessThan(all.length)
  const centre = { x: left.x + left.width / 2, y: left.y + left.height / 2 }
  const distance = (topic: string) => Math.min(...points.filter((p) => p.topic === topic && inside(p)).map((p) => Math.hypot(p.x - centre.x, p.y - centre.y)))
  const distances = inLeft.map(distance)
  expect(distances).toEqual([...distances].sort((a, b) => a - b))

  expect(visibleTopics(view, layout, { x: bounds.x - 5000, y: bounds.y, width: 100, height: 100 }, snapshot)).toEqual([])
})
