/**
 * Pick the canvas's first picture of a laid-out graph: a React Flow viewport, its scale and offset.
 *
 * Nothing here imports React, React Flow or elkjs, so the rule runs in Node tests.
 */

/** A React Flow viewport: a point on screen is the flow point times `zoom`, plus (`x`, `y`). */
export type Viewport = { x: number; y: number; zoom: number }

const TEXT_PX = 11 // px, the card text at zoom 1
const MIN_TEXT_PX = 10 // px, the smallest text the first picture may show
const MAX_ZOOM = 1.25 // a small graph grows to this scale at most
const MARGIN_PX = 16 // px between the graph and each edge of the window

/**
 * Pick the page's first picture: the whole graph while its text stays 10 px or larger, else its top left at 10 px text.
 *
 * `graph` is the bounds of the layout in flow px and `window` the size of the canvas in screen px. A graph that fits
 * sits centred, at least 16 px from each edge, and grows to 1.25 times at most. A larger graph keeps its top left
 * corner 16 px from the canvas's, and the user pans to the rest. The top `top` px of the window are covered, by the
 * quick filters, so the graph is placed in the window below them.
 */
export function startZoom(graph: { x: number; y: number; width: number; height: number }, window: { width: number; height: number }, top = 0): Viewport {
  const height = window.height - top
  const fit = Math.min((window.width - 2 * MARGIN_PX) / graph.width, (height - 2 * MARGIN_PX) / graph.height)
  if (TEXT_PX * fit >= MIN_TEXT_PX) {
    const zoom = Math.min(fit, MAX_ZOOM)
    return {
      zoom,
      x: (window.width - graph.width * zoom) / 2 - graph.x * zoom,
      y: top + (height - graph.height * zoom) / 2 - graph.y * zoom,
    }
  }
  const zoom = MIN_TEXT_PX / TEXT_PX
  return { zoom, x: MARGIN_PX - graph.x * zoom, y: top + MARGIN_PX - graph.y * zoom }
}

type Box = { x: number; y: number; width: number; height: number }

/**
 * Give the viewport that keeps one card at its place on the screen when a new layout moves the cards.
 *
 * `before` and `after` hold the page rectangles of the cards of the old and of the new layout, in flow px, and `window`
 * the size of the canvas in screen px. The card held is `acted`, the element a person just clicked, when both layouts
 * hold it; else `selected` when the old layout shows it in the window; else the card of both layouts whose centre was
 * nearest the window's centre. Null when no card is in both layouts.
 */
export function heldViewport(
  viewport: Viewport, window: { width: number; height: number },
  before: ReadonlyMap<string, Box>, after: ReadonlyMap<string, Box>, acted: string | null, selected: string | null,
): Viewport | null {
  const { x, y, zoom } = viewport
  const seen = { x: -x / zoom, y: -y / zoom, width: window.width / zoom, height: window.height / zoom }
  const centre = (box: Box) => ({ x: box.x + box.width / 2, y: box.y + box.height / 2 })
  const shows = (box: Box) =>
    box.x < seen.x + seen.width && box.x + box.width > seen.x && box.y < seen.y + seen.height && box.y + box.height > seen.y
  const both = (id: string | null): id is string => id !== null && before.has(id) && after.has(id)
  let held = both(acted) ? acted : both(selected) && shows(before.get(selected)!) ? selected : null
  if (held === null) {
    const middle = centre(seen)
    let nearest = Infinity
    for (const [id, box] of before) {
      const at = centre(box)
      const far = Math.hypot(at.x - middle.x, at.y - middle.y)
      if (after.has(id) && far < nearest) [nearest, held] = [far, id]
    }
  }
  if (held === null) return null
  const from = before.get(held)!
  const to = after.get(held)!
  return { x: x - (to.x - from.x) * zoom, y: y - (to.y - from.y) * zoom, zoom }
}
