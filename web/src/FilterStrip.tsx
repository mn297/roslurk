/**
 * The quick filters that float over the canvas's top left corner: a button for each setting people flip most, in three
 * labelled groups, each writing the same field the settings panel writes.
 */
import type { filterCounts } from './names'
import { CHOICES, type Settings } from './settings'

type Toggle = 'services' | 'showServices' | 'actions' | 'infra' | 'doctorMarks' | 'table' | 'timeline' | 'minimap' | 'legend'
type Pick = 'view' | 'frameBy' | 'layout'
type Counts = ReturnType<typeof filterCounts>

const WORDS: Record<Toggle, string> = {
  services: 'services', showServices: 'srv count', actions: 'actions', infra: 'infra', doctorMarks: 'doctor marks',
  table: 'table', timeline: 'timeline', minimap: 'mini-map', legend: 'legend',
}
const TITLES: Record<Toggle | Pick, string> = {
  services: 'each service as a dotted line from its client to its server',
  showServices: 'the count of the services a node serves, on each card',
  actions: 'each action as a line from its client to its server',
  infra: '/rosout, /parameter_events, the parameter services and the names with a part that starts with _',
  doctorMarks: "the doctor's marks on cards and rows",
  table: 'the topic table under the canvas',
  timeline: 'the strip of past graphs',
  minimap: 'the mini-map',
  legend: 'the legend in the side column',
  view: 'every card open, or each frame folded to a box',
  frameBy: 'what a frame around cards stands for',
  layout: 'cards by data flow, or tiles packed to the window',
}
const GROUPS: readonly (readonly [string, readonly (Toggle | Pick)[]])[] = [
  ['show', ['services', 'showServices', 'actions', 'infra', 'doctorMarks']],
  ['layout', ['view', 'frameBy', 'layout']],
  ['panels', ['table', 'timeline', 'minimap', 'legend']],
]
const PICKS: ReadonlySet<string> = new Set<Pick>(['view', 'frameBy', 'layout'])
const SHORT: Partial<Record<string, string>> = { namespace: 'ns' }

/** Name how many lines or names each counted button would show on this graph. */
const countOf = (field: Toggle, counts: Counts): number | null =>
  field === 'services' || field === 'showServices' ? counts.services : field === 'actions' ? counts.actions : field === 'infra' ? counts.infra : null

/** Measure, in px from the canvas's top edge, how far down the strip covers the canvas; 0 while no strip draws. */
export function filterInset(): number {
  const strip = document.querySelector<HTMLElement>('.roslurk-filters')
  return strip === null ? 0 : strip.offsetTop + strip.offsetHeight
}

type StripProps = { settings: Settings; counts: Counts; onChange: (patch: Partial<Settings>) => void }

/** Show the three groups of quick filters; a button is pressed while its setting is on or its value is picked. */
export function FilterStrip({ settings, counts, onChange }: StripProps) {
  return (
    <div className="roslurk-filters" data-testid="filters" role="toolbar" aria-label="quick filters">
      {GROUPS.map(([group, fields]) => (
        <span key={group} className="roslurk-filter-group" role="group" aria-label={group}>
          <span className="roslurk-filter-label" aria-hidden="true">{group}</span>
          {fields.map((field) => {
            if (PICKS.has(field)) {
              const pick = field as Pick
              return (
                <span key={pick} className="roslurk-segments" data-testid={`filter-${pick}`} title={TITLES[pick]}>
                  {CHOICES[pick].map((value) => (
                    <button key={value} type="button" className="roslurk-button" data-value={value} aria-pressed={settings[pick] === value}
                      onClick={() => onChange({ [pick]: value })}>
                      {SHORT[value] ?? value}
                    </button>
                  ))}
                </span>
              )
            }
            const toggle = field as Toggle
            const count = countOf(toggle, counts)
            return (
              <button key={toggle} type="button" className="roslurk-button roslurk-chip" data-testid={`filter-${toggle}`}
                aria-pressed={settings[toggle]} title={TITLES[toggle]} onClick={() => onChange({ [toggle]: !settings[toggle] })}>
                {WORDS[toggle]}
                {count !== null && <span className="roslurk-chip-count">{count}</span>}
              </button>
            )
          })}
        </span>
      ))}
    </div>
  )
}
