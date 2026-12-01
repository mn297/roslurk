/**
 * Draw the timeline strip: a time axis from the oldest history entry to now, or to the newest entry in a replay, one
 * mark per change the page shows and per stale note, buttons that step one entry back and forward, and `live`.
 *
 * A mark's hover names its changes. The strip sits in the graph's column, under or over the canvas, and changes no
 * card's size and no layout. It redraws once a second, so the right end of a live page's axis stays at now; a
 * replay's axis ends at its newest entry.
 */
import { useEffect, useState } from 'react'
import type { Settings } from './settings'
import { axisEnd, clockText, place, type Mark } from './timeline'

type StripProps = {
  side: Settings['timelineSide'] // the strip sits under the canvas, or over it
  marks: readonly Mark[]
  start: number | null // the oldest entry's time in s since 1970; null while the history holds none
  newest: number | null // the newest entry's time in s since 1970; null while the history holds none
  replay: boolean // the page shows a recording of `serve --from FILE`, whose axis ends at its newest entry
  viewed: number | null // the time of the entry the past view shows; null in the live view
  live: boolean // the page shows the live graph; false in a past view, or in a replay with no live graph
  canLive: boolean // a live graph exists to return to
  onMark: (mark: Mark) => void
  onStep: (direction: -1 | 1) => void
  onLive: () => void
}

const TICK_MS = 1000 // ms between two redraws of the axis

export function TimelineStrip({ side, marks, start, newest, replay, viewed, live, canLive, onMark, onStep, onLive }: StripProps) {
  const [now, setNow] = useState(() => Date.now() / 1000)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() / 1000), TICK_MS)
    return () => clearInterval(timer)
  }, [])
  const end = axisEnd(now, newest, marks, viewed, replay)
  return (
    <div className={side === 'top' ? 'roslurk-strip roslurk-strip-top' : 'roslurk-strip'} data-testid="timeline" data-live={live}>
      <button type="button" className="roslurk-button" data-testid="timeline-back" title="one entry back (left arrow)" onClick={() => onStep(-1)}>
        {'<'}
      </button>
      <button type="button" className="roslurk-button" data-testid="timeline-forward" title="one entry forward (right arrow)" disabled={live}
        onClick={() => onStep(1)}>
        {'>'}
      </button>
      <span className="roslurk-strip-time">{start === null ? '' : clockText(start)}</span>
      <div className="roslurk-strip-axis">
        {start !== null && marks.map((mark) => (
          <button
            key={mark.id}
            type="button"
            className={`roslurk-strip-mark roslurk-strip-${mark.kind}`}
            data-testid="timeline-mark"
            data-kind={mark.kind}
            data-seq={mark.seq ?? undefined}
            title={`${clockText(mark.time)}\n${mark.words.join('\n')}`}
            style={{ left: `${place(mark.time, start, end)}%` }}
            onClick={() => onMark(mark)}
          />
        ))}
        {start !== null && viewed !== null && (
          <span className="roslurk-strip-cursor" data-testid="timeline-cursor" style={{ left: `${place(viewed, start, end)}%` }} />
        )}
      </div>
      {canLive && (
        <button type="button" className="roslurk-button" data-testid="timeline-live" aria-pressed={live} title="the live graph (Esc)" onClick={onLive}>
          live
        </button>
      )}
    </div>
  )
}
