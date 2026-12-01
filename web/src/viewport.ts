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
 * corner 16 px from the canvas's, and the user pans to the rest.
 */
export function startZoom(graph: { x: number; y: number; width: number; height: number }, window: { width: number; height: number }): Viewport {
  const fit = Math.min((window.width - 2 * MARGIN_PX) / graph.width, (window.height - 2 * MARGIN_PX) / graph.height)
  if (TEXT_PX * fit >= MIN_TEXT_PX) {
    const zoom = Math.min(fit, MAX_ZOOM)
    return {
      zoom,
      x: (window.width - graph.width * zoom) / 2 - graph.x * zoom,
      y: (window.height - graph.height * zoom) / 2 - graph.y * zoom,
    }
  }
  const zoom = MIN_TEXT_PX / TEXT_PX
  return { zoom, x: MARGIN_PX - graph.x * zoom, y: MARGIN_PX - graph.y * zoom }
}
