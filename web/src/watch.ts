/**
 * The topics drawn in the canvas window, nearest its centre first: the list the page sends as `watch`, so the server
 * counts the rates of what the user looks at.
 *
 * Pure: it reads a card view, its layout and the window, all in flow coordinates.
 */
import { rowCentres } from './cardGeometry'
import { pageRects, type CardLayout, type Rect } from './cardLayout'
import type { CardView } from './cards'
import type { Settings } from './settings'
import { WATCH_MAX, type Snapshot } from './wire'
import { compare } from './text'

/**
 * List the topics that have a row on an open card with the row's centre inside `window`, and a publisher.
 *
 * A `more` row and an action row do not count. The list is sorted by the distance from the window's centre to the
 * topic's nearest such row, then by name, and cut at 1000 names.
 */
export function visibleTopics(
  view: CardView,
  layout: CardLayout,
  window: Rect,
  snapshot: Snapshot,
  density: Settings['density'] = 'normal',
): string[] {
  const published = new Set(snapshot.topics.filter((t) => t.publishers.length > 0).map((t) => t.name))
  const topicEnds = new Map(view.topics.filter((t) => t.kind === 'topic').map((t) => [t.name, new Set(t.ends)]))
  const page = pageRects(view, layout)
  const centre = { x: window.x + window.width / 2, y: window.y + window.height / 2 }
  const nearest = new Map<string, number>()
  for (const card of view.cards) {
    const at = page.get(card.id)
    if (at === undefined) continue
    const x = at.x + card.width / 2
    const ys = rowCentres(card, density)
    card.rows.forEach((row, i) => {
      if (row.state === 'more' || !published.has(row.topic) || !topicEnds.get(row.topic)?.has(card.id)) return
      const y = at.y + ys[i]
      if (x < window.x || x > window.x + window.width || y < window.y || y > window.y + window.height) return
      const distance = Math.hypot(x - centre.x, y - centre.y)
      nearest.set(row.topic, Math.min(distance, nearest.get(row.topic) ?? Infinity))
    })
  }
  return [...nearest.entries()]
    .sort(([a, da], [b, db]) => da - db || compare(a, b))
    .slice(0, WATCH_MAX)
    .map(([topic]) => topic)
}
