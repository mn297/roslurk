/**
 * A key to every mark the canvas draws now: each colour with what it stands for, the row marks, the tags, the lines
 * and the doctor's bars.
 *
 * The entries come from `legendEntries`, so a mark the view does not draw has no entry. Each mark here is drawn with
 * the same classes and tokens as on the canvas.
 */
import { useSyncExternalStore } from 'react'
import type { LegendEntry } from './legend'
import type { Severity } from './wire'
import { rateWordEntries } from './rates'
import { useStores } from './useSession'

function Mark({ entry }: { entry: LegendEntry }) {
  switch (entry.mark) {
    case 'colour':
      return <span className="roslurk-swatch" style={{ background: `var(--k${entry.colour})` }} />
    case 'linked':
    case 'loose':
    case 'bus':
      return <span className={`roslurk-mark roslurk-mark-${entry.mark}`} />
    case 'BE':
    case 'TL':
    case 'ACT':
    case 'SRV':
      return <span className="roslurk-tag">{entry.mark}</span>
    case 'Hz':
      return <span className="roslurk-row-rate">Hz</span>
    case 'solid':
    case 'dashed':
    case 'dotted':
      return (
        <svg className="roslurk-legend-line" width="30" height="10" aria-hidden="true">
          <path d="M1,5 H22" className={`roslurk-line${entry.mark === 'solid' ? '' : ` roslurk-line-${entry.mark}`}`} fill="none" />
          <path d="M22,1 L30,5 L22,9 z" className="roslurk-legend-arrow" />
        </svg>
      )
    case 'relative':
      return <code>~/</code>
    case 'frame':
      return <span className="roslurk-legend-frame" />
    case 'box':
      return <span className="roslurk-legend-box">&gt;</span>
    case 'quiet':
      return <span className="roslurk-legend-quiet" />
  }
}

/** List one entry per rate word the slots of `topics` show now; the store's messages redraw this list only. */
function RateWords({ topics }: { topics: ReadonlySet<string> }) {
  const { rates } = useStores()
  useSyncExternalStore(rates.subscribe, rates.latest)
  return (
    <>
      {rateWordEntries(rates, topics).map((entry) => (
        <li key={entry.state} data-mark={`rate-${entry.state}`}>
          <span className="roslurk-legend-mark"><span className="roslurk-row-rate">{entry.word}</span></span>
          <span>{entry.text}</span>
        </li>
      ))}
    </>
  )
}

const DOCTOR_TEXT: Record<Severity, string> = {
  error: 'error: this pair never delivers',
  warning: 'warning: certain, data may still flow',
  info: 'info: may be normal',
}

/** List one entry per severity the doctor's bars mark in the view now; the doctor store's messages redraw this list only. */
function DoctorWords() {
  const { doctor } = useStores()
  const view = useSyncExternalStore(doctor.subscribe, doctor.view)
  return (
    <>
      {(view?.marked ?? []).map((severity) => (
        <li key={severity} data-mark={`doctor-${severity}`}>
          <span className="roslurk-legend-mark"><span className="roslurk-legend-doctor" data-severity={severity} /></span>
          <span>{DOCTOR_TEXT[severity]}</span>
        </li>
      ))}
    </>
  )
}

/**
 * List the legend entries of the current view, each mark beside its meaning; `data-mark` names the mark. While rows
 * show rates, `rateTopics` holds their topics, and each state word a slot shows gets an entry too. While `doctor` is
 * on, each severity the doctor's bars mark gets an entry.
 */
export function Legend({ entries, rateTopics, doctor }: { entries: readonly LegendEntry[]; rateTopics: ReadonlySet<string> | null; doctor: boolean }) {
  return (
    <section className="roslurk-panel" data-testid="legend" aria-label="Legend">
      <header className="roslurk-panel-head">
        <strong>Legend</strong>
      </header>
      <ul className="roslurk-legend">
        {entries.map((entry, i) => (
          <li key={i} data-mark={entry.mark}>
            <span className="roslurk-legend-mark"><Mark entry={entry} /></span>
            <span>{entry.text}</span>
          </li>
        ))}
        {rateTopics !== null && <RateWords topics={rateTopics} />}
        {doctor && <DoctorWords />}
      </ul>
    </section>
  )
}
