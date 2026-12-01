/** A thin bar on a side panel's inner edge that resizes the panel by a drag, by arrow keys, or back by a double click. */
import { useRef } from 'react'
import { PANELS, dragWidth, keyWidth, type Side } from './panels'

type Props = {
  side: Side
  width: number // the panel's width now, in px
  onWidth: (width: number) => void
  onReset: () => void // a double click: back to the panel's start width
}

export function ResizeHandle({ side, width, onWidth, onReset }: Props) {
  // The width and pointer x at the press: each move sets the width from these, so no move adds up rounding.
  const pressed = useRef<{ x: number; width: number } | null>(null)
  return (
    <div
      className={`roslurk-resize roslurk-resize-${side}`}
      role="separator"
      aria-orientation="vertical"
      aria-label={side === 'left' ? 'width of the systems list' : 'width of the side column'}
      aria-valuenow={width}
      aria-valuemin={PANELS[side].min}
      aria-valuemax={PANELS[side].max}
      tabIndex={0}
      data-testid={`resize-${side}`}
      onPointerDown={(event) => {
        if (event.button !== 0) return
        event.preventDefault() // no text selection while dragging
        event.currentTarget.setPointerCapture(event.pointerId)
        pressed.current = { x: event.clientX, width }
      }}
      onPointerMove={(event) => {
        if (pressed.current !== null) onWidth(dragWidth(side, pressed.current.width, event.clientX - pressed.current.x))
      }}
      onPointerUp={() => (pressed.current = null)}
      onPointerCancel={() => (pressed.current = null)}
      onDoubleClick={onReset}
      onKeyDown={(event) => {
        const next = keyWidth(side, width, event.key)
        if (next === null) return
        event.preventDefault()
        onWidth(next)
      }}
    />
  )
}
