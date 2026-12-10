/**
 * The sizes of the page's resizable parts: the systems list on the left, the side column on the right, the topic table
 * at the bottom, and the message body in the inspect panel.
 *
 * Each part has a drag handle on its inner edge, under it for the message body. A drag or an arrow key moves that edge;
 * the size stays inside the part's bounds. A double click returns a part to its start size. A side panel's size is its
 * width; the table's, its height; the message body's, its highest height.
 */

export type Side = 'left' | 'right' | 'bottom' | 'message'

/** px. The right column's start width follows `panelWidth` while the inspect panel shows, else `start`. */
export const PANELS: Readonly<Record<Side, { start: number; min: number; max: number }>> = {
  left: { start: 440, min: 240, max: 900 },
  right: { start: 260, min: 200, max: 900 },
  bottom: { start: 360, min: 120, max: 900 },
  message: { start: 420, min: 60, max: 2000 },
}

/** px one arrow key moves a focused handle. */
export const KEY_STEP = 16

const clamp = (side: Side, width: number) => Math.min(PANELS[side].max, Math.max(PANELS[side].min, Math.round(width)))

/**
 * Return a part's size after its inner edge moved `dx` px right, or down for the table and the message body: the left
 * panel and the message body grow, the right panel and the table shrink.
 */
export function dragWidth(side: Side, startWidth: number, dx: number): number {
  return clamp(side, side === 'left' || side === 'message' ? startWidth + dx : startWidth - dx)
}

/** Return a panel's size after an arrow key on its handle, or null for a key that does not move its edge. */
export function keyWidth(side: Side, width: number, key: string): number | null {
  const [back, forth] = side === 'bottom' || side === 'message' ? ['ArrowUp', 'ArrowDown'] : ['ArrowLeft', 'ArrowRight']
  if (key === back) return dragWidth(side, width, -KEY_STEP)
  if (key === forth) return dragWidth(side, width, KEY_STEP)
  return null
}
