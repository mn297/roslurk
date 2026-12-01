/**
 * The widths of the page's two side panels: the systems list on the left and the side column on the right.
 *
 * Each panel has a drag handle on its inner edge. A drag or an arrow key moves that edge; the width stays inside the
 * panel's bounds. A double click returns a panel to its start width.
 */

export type Side = 'left' | 'right'

/** px. The right column's start width follows `panelWidth` while the inspect panel shows, else `start`. */
export const PANELS: Readonly<Record<Side, { start: number; min: number; max: number }>> = {
  left: { start: 440, min: 240, max: 900 },
  right: { start: 260, min: 200, max: 900 },
}

/** px one arrow key moves a focused handle. */
export const KEY_STEP = 16

const clamp = (side: Side, width: number) => Math.min(PANELS[side].max, Math.max(PANELS[side].min, Math.round(width)))

/** Return a panel's width after its inner edge moved `dx` px to the right: the left panel grows, the right shrinks. */
export function dragWidth(side: Side, startWidth: number, dx: number): number {
  return clamp(side, side === 'left' ? startWidth + dx : startWidth - dx)
}

/** Return a panel's width after an arrow key on its handle, or null for any other key. */
export function keyWidth(side: Side, width: number, key: string): number | null {
  if (key === 'ArrowLeft') return dragWidth(side, width, -KEY_STEP)
  if (key === 'ArrowRight') return dragWidth(side, width, KEY_STEP)
  return null
}
