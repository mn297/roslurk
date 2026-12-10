/**
 * A thin bar on a panel's inner edge that resizes the panel by a drag, by arrow keys, or back by a double click: a side
 * panel's width, the topic table's height, or the message body's highest height.
 */
import { useRef } from 'react'
import { PANELS, dragWidth, keyWidth, type Side } from './panels'

const LABELS: Record<Side, string> = {
  left: 'width of the systems list',
  right: 'width of the side column',
  bottom: 'height of the topic table',
  message: 'height of the message',
}

type Props = {
  side: Side
  width: number // the panel's size now, in px: the width of a side panel, the height of the table, the message body's highest height
  onWidth: (width: number) => void
  onReset: () => void // a double click: back to the panel's start size
}

export function ResizeHandle({ side, width, onWidth, onReset }: Props) {
  // The size and the pointer's place along the drag axis at the press: each move sets the size from these, so no move
  // adds up rounding.
  const pressed = useRef<{ at: number; width: number } | null>(null)
  const vertical = side === 'bottom' || side === 'message'
  const along = (event: { clientX: number; clientY: number }) => (vertical ? event.clientY : event.clientX)
  return (
    <div
      className={`roslurk-resize roslurk-resize-${side}`}
      role="separator"
      aria-orientation={vertical ? 'horizontal' : 'vertical'}
      aria-label={LABELS[side]}
      aria-valuenow={width}
      aria-valuemin={PANELS[side].min}
      aria-valuemax={PANELS[side].max}
      tabIndex={0}
      data-testid={`resize-${side}`}
      onPointerDown={(event) => {
        if (event.button !== 0) return
        event.preventDefault() // no text selection while dragging
        event.currentTarget.setPointerCapture(event.pointerId)
        pressed.current = { at: along(event), width }
      }}
      onPointerMove={(event) => {
        if (pressed.current !== null) onWidth(dragWidth(side, pressed.current.width, along(event) - pressed.current.at))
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
