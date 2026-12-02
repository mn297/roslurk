/**
 * The sizes of the page's three resizable panels: the systems list on the left, the side column on the right, and the
 * topic table at the bottom.
 *
 * Each panel has a drag handle on its inner edge. A drag or an arrow key moves that edge; the size stays inside the
 * panel's bounds. A double click returns a panel to its start size. A side panel's size is its width; the table's,
 * its height.
 */

export type Side = 'left' | 'right' | 'bottom'

/** px. The right column's start width follows `panelWidth` while the inspect panel shows, else `start`. */
export const PANELS: Readonly<Record<Side, { start: number; min: number; max: number }>> = {
  left: { start: 440, min: 240, max: 900 },
  right: { start: 260, min: 200, max: 900 },
  bottom: { start: 240, min: 120, max: 900 },
}

/** px one arrow key moves a focused handle. */
export const KEY_STEP = 16

const clamp = (side: Side, width: number) => Math.min(PANELS[side].max, Math.max(PANELS[side].min, Math.round(width)))

/**
 * Return a panel's size after its inner edge moved `dx` px right, or down for the table: the left panel grows, the
 * right panel and the table shrink.
 */
export function dragWidth(side: Side, startWidth: number, dx: number): number {
  return clamp(side, side === 'left' ? startWidth + dx : startWidth - dx)
}

/** Return a panel's size after an arrow key on its handle, or null for a key that does not move its edge. */
export function keyWidth(side: Side, width: number, key: string): number | null {
  const [back, forth] = side === 'bottom' ? ['ArrowUp', 'ArrowDown'] : ['ArrowLeft', 'ArrowRight']
  if (key === back) return dragWidth(side, width, -KEY_STEP)
  if (key === forth) return dragWidth(side, width, KEY_STEP)
  return null
}
