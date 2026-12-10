/**
 * A tick-list of every look choice on the page: one checkbox per on-off setting, one row of radio buttons per other.
 *
 * The labels are the owner's words from the settings table of the redesign. A choice that draws nothing yet stays in
 * the list, disabled and marked `(not built yet)`, so the list always shows every field and the value the URL holds.
 */
import { CHOICES, GROUPS, type Settings } from './settings'

type Field = keyof Settings
type Value = Settings[Field]
type Label = { text: string; values?: Record<string, string> } // `values` names each choice of a field that is not on-off

const LABELS: Record<Field, Label> = {
  view: { text: 'View', values: { full: 'Full: one card per ROS node', condensed: 'Condensed: one box per process' } },
  frameBy: { text: 'Frame the nodes by', values: { process: 'OS process', namespace: 'Namespace', none: 'No frames' } },
  colourBy: {
    text: 'Colour by',
    values: { process: 'OS process', namespace: 'Namespace', package: 'Message package', none: 'No colour' },
  },
  density: { text: 'Density', values: { normal: 'Normal', compact: 'Compact' } },
  linked: {
    text: 'Draw a linked topic as',
    values: {
      rows: 'A: a row on both cards, joined by a line',
      pills: 'B: its own named pill',
      pairs: 'C: one line per node pair, names on the line',
    },
  },
  lineName: {
    text: 'Topic name on the line (style A)',
    values: { each: 'On every line, room reserved', once: 'Once per topic', fit: 'Where a straight run has room', none: 'Rows only' },
  },
  lineShape: { text: 'Line shape', values: { ortho: 'Right angles, routed around boxes', curved: 'Curves' } },
  layout: { text: 'Layout', values: { flow: 'Follow the data flow', tiles: 'Tiles: fill the window, lines routed between them' } },
  theme: { text: 'Theme', values: { system: 'Follow the system', light: 'Light', dark: 'Dark', sepia: 'Sepia', sequoia: 'Sequoia' } },
  font: {
    text: 'Font',
    values: {
      mono: 'The mono font, the table in Inter', inter: 'Inter', plex: 'IBM Plex Sans', system: 'The system font',
    },
  },
  actions: { text: 'Actions, as dashed lines' },
  services: { text: 'Services, as dotted lines from client to server' },
  infra: { text: 'Infrastructure topics, as rows with no line' },
  loose: {
    text: 'A loose topic',
    values: { all: 'List every one on its node', cap3: '3 per side, then "+N more"', count: 'A count only', hide: 'Hide' },
  },
  quiet: {
    text: 'A node with nothing to show',
    values: { card: 'A small card each', merge: 'One shared list per frame', hide: 'Hide' },
  },
  clip: { text: 'Cut a long topic name at', values: { 34: '34 characters', 48: '48 characters', 0: 'Never' } },
  showType: { text: 'Message type next to each topic' },
  showQos: { text: 'QoS tags: BE (best effort), TL (transient local), ACT (action)' },
  showRate: { text: 'Rate on each topic row in view (roslurk subscribes to those topics)' },
  relNames: { text: "Short ~/ name for a node's own topics" },
  showProcess: { text: 'Process name and PID' },
  showCounts: { text: 'In / out counts on each card' },
  showServices: { text: 'Count of the services a node serves, on each card' },
  shortIds: { text: 'Shorten long number suffixes in node names' },
  listNodes: { text: 'Condensed view lists the ROS nodes of each process' },
  focus: {
    text: 'A selected or hovered topic',
    values: { highlight: 'Lit brightly, the rest unchanged', fade: 'Lit, and the rest fades' },
  },
  hover: { text: 'Hover a topic: light it as a click does' },
  selectColour: { text: "Outline the selected card in its own colour, with a halo" },
  search: { text: 'Search box that lights the matching topics' },
  legend: { text: 'Legend: every mark the view draws' },
  table: { text: 'Topic table under the graph' },
  tableState: { text: 'Column: state (linked, bus, loose)' },
  tableType: { text: 'Column: message type' },
  tableWriters: { text: 'Column: writers (publishers, action clients)' },
  tableReaders: { text: 'Column: readers (subscribers, action servers)' },
  tableQos: { text: 'Column: QoS tags' },
  tableRate: { text: 'Column: rate, for the topics roslurk counts' },
  tableSort: {
    text: 'Sort the table by',
    values: {
      name: 'Topic name', type: 'Message type', state: 'State: linked, bus, loose', writers: 'Most writers first',
      readers: 'Most readers first',
    },
  },
  tableDir: { text: 'Table order', values: { natural: 'As the column sorts', reverse: 'Reversed' } },
  bottomTab: { text: 'Drawer tab', values: { topics: 'Topics', tf: 'TF' } },
  tfMode: { text: 'TF table', values: { tree: 'Tree', writer: 'By writer' } },
  minimap: { text: 'Mini-map in a corner' },
  minimapCorner: {
    text: 'Mini-map corner',
    values: { 'bottom-right': 'Bottom right', 'bottom-left': 'Bottom left', 'top-right': 'Top right', 'top-left': 'Top left' },
  },
  minimapSize: {
    text: 'Mini-map size',
    values: { medium: 'Medium: 200 × 150 px', small: 'Small: 140 × 105 px', large: 'Large: 300 × 225 px' },
  },
  panel: { text: 'A click opens the inspect panel' },
  panelWidth: { text: 'Inspect panel width', values: { medium: 'Medium: 380 px', narrow: 'Narrow: 300 px', wide: 'Wide: 520 px' } },
  panelProcess: { text: 'Process: name, PID, host, vendor, executable of a local process, participant id' },
  panelQos: { text: 'QoS of each writer and reader: reliability, durability' },
  panelServices: { text: "A node's services and actions" },
  panelRate: { text: "A topic's rate, bytes per second and matched writers" },
  panelMessage: { text: "A topic's live message" },
  panelType: { text: "The type of a topic, action or service as a tree, down to primitives" },
  panelCall: { text: 'Call a service by hand' },
  msgView: { text: 'Show a message as', values: { tree: 'Indented fields', json: 'JSON text' } },
  arrayCap: { text: 'Items shown per array', values: { 20: '20', 100: '100', 0: 'All' } },
  panelLit: { text: 'Light a panel entry while the element under the pointer lights it' },
  slowAfter: { text: 'A running goal reads slow after', values: { 5: '5 s', 10: '10 s', 30: '30 s', 60: '60 s', 0: 'Never' } },
  doctorMarks: { text: 'A bar in its colour on each row and card title a finding names' },
  doctorList: { text: 'The findings list in the side column' },
  doctorBar: { text: 'The finding counts in the status bar' },
  doctorMin: {
    text: 'Show findings from',
    values: {
      info: 'Info: may be normal', warning: 'Warning: certain, data may still flow', error: 'Error: this pair never delivers',
    },
  },
  timeline: { text: 'A timeline strip with a mark per change; a click shows the graph of that mark' },
  timelineSide: { text: 'Timeline strip', values: { bottom: 'Under the graph', top: 'Over the graph' } },
  pastTint: { text: 'Tint the canvas while it shows a past graph' },
  pastNext: { text: 'In a past graph, light the cards the next change touches' },
  staleMarks: { text: 'Mark a node whose process on this host ended while it is still announced' },
}

// The choices the page cannot draw yet; every other value of these fields works.
const NOT_BUILT: Partial<Record<Field, readonly string[]>> = {
  linked: ['pills', 'pairs'],
}
const LATER = ' (not built yet)'

const notBuilt = (field: Field, value: Value) => NOT_BUILT[field]?.includes(String(value)) ?? false

type PanelProps = {
  settings: Settings
  onChange: (patch: Partial<Settings>) => void
  onClose: () => void
}

function Choice({ field, settings, onChange }: { field: Field } & Omit<PanelProps, 'onClose'>) {
  const label = LABELS[field]
  const values = CHOICES[field] as readonly Value[]
  const set = (value: Value) => onChange({ [field]: value } as Partial<Settings>)
  if (typeof values[0] === 'boolean') {
    const later = notBuilt(field, true)
    return (
      <label className={`roslurk-choice${later ? ' roslurk-later' : ''}`}>
        <input
          type="checkbox"
          data-setting={field}
          data-testid={field === 'infra' ? 'toggle-infrastructure' : undefined}
          checked={settings[field] === true}
          disabled={later}
          onChange={(event) => set(event.target.checked)}
        />
        <span>{label.text}{later && LATER}</span>
      </label>
    )
  }
  return (
    <div className="roslurk-field" role="radiogroup" aria-label={label.text}>
      <span className="roslurk-field-name">{label.text}</span>
      {values.map((value) => {
        const later = notBuilt(field, value)
        return (
          <label key={String(value)} className={`roslurk-choice${later ? ' roslurk-later' : ''}`}>
            <input
              type="radio"
              name={`setting-${field}`}
              data-setting={field}
              value={String(value)}
              checked={settings[field] === value}
              disabled={later}
              onChange={() => set(value)}
            />
            <span>{label.values?.[String(value)] ?? String(value)}{later && LATER}</span>
          </label>
        )
      })}
    </div>
  )
}

/** Show every setting of the page by group; a change goes to `onChange` at once, and the page redraws with it. */
export function SettingsPanel({ settings, onChange, onClose }: PanelProps) {
  return (
    <section className="roslurk-panel" data-testid="settings" aria-label="Settings">
      <header className="roslurk-panel-head">
        <strong>Settings</strong>
        <button type="button" className="roslurk-button" onClick={onClose}>close</button>
      </header>
      {GROUPS.map(([group, fields]) => (
        <fieldset key={group} className="roslurk-group">
          <legend>{group}</legend>
          {fields.map((field) => <Choice key={field} field={field} settings={settings} onChange={onChange} />)}
        </fieldset>
      ))}
    </section>
  )
}
