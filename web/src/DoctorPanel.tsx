/**
 * List the doctor findings the page shows in the side column, most severe first, each with its detail and an
 * `ignore` button.
 *
 * The list reads the doctor store through `useSyncExternalStore`, so a doctor message redraws it alone. Before the
 * first doctor message it draws nothing: a serve that sends none has said nothing either way.
 */
import { useSyncExternalStore } from 'react'
import { findingTarget, type DoctorView } from './doctor'
import { plural } from './text'
import { useStores } from './useSession'


/** Write the list header's counts: `1 error · 0 warnings · 2 info`, or `no finding`. */
const headText = (view: DoctorView) =>
  view.findings.length === 0
    ? 'no finding'
    : `${plural(view.counts.error, 'error')} · ${plural(view.counts.warning, 'warning')} · ${view.counts.info} info`

type DoctorPanelProps = {
  onSelect: (id: string) => void
  onIgnore: (subject: string) => void // add the subject to the URL's ignore list
}

/** Show one entry per shown finding; a click selects its subject, and `ignore` hands the subject to `onIgnore`. */
export function DoctorPanel({ onSelect, onIgnore }: DoctorPanelProps) {
  const { doctor } = useStores()
  const view = useSyncExternalStore(doctor.subscribe, doctor.view)
  if (view === null) return null
  return (
    <section className="roslurk-panel roslurk-doctor" data-testid="doctor" aria-label="Doctor">
      <header className="roslurk-panel-head">
        <strong>doctor</strong>
        <span className="roslurk-muted" data-testid="doctor-head">{headText(view)}</span>
      </header>
      <ul className="roslurk-doctor-list">
        {view.findings.map((finding, i) => {
          const target = findingTarget(finding, view.kinds[i]) // null: the subject names nothing on the canvas
          return (
            <li
              key={`${finding.check} ${finding.subject}`}
              className="roslurk-doctor-entry"
              data-testid="doctor-entry"
              data-check={finding.check}
              data-subject={finding.subject}
              data-severity={finding.severity}
            >
              <button type="button" className="roslurk-entry" data-select={target ?? undefined} onClick={() => target !== null && onSelect(target)}>
                <span className="roslurk-doctor-line">
                  <span className="roslurk-doctor-severity">{finding.severity}</span>
                  <span>{finding.check}</span>
                  <code>{finding.subject}</code>
                </span>
                <span className="roslurk-doctor-detail">{finding.detail}</span>
              </button>
              <button
                type="button"
                className="roslurk-button roslurk-doctor-ignore"
                data-testid="doctor-ignore"
                title={`add ${finding.subject} to ignore= in the URL`}
                onClick={() => onIgnore(finding.subject)}
              >
                ignore
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
