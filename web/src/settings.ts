/**
 * The look choices of the card page as one `Settings` object, read from the URL query and written back to it.
 *
 * Each field has a fixed list of values, and the first value is the default. `parseSettings` takes a field only when
 * the query holds its name with one of those values, so a stale or hand-edited URL still opens the page. Nothing here
 * imports React, React Flow or elkjs.
 */

/** List each field's values, default first, in the order the URL writes them; the settings panel shows them in this order. */
export const CHOICES = {
  view: ['full', 'condensed'],
  frameBy: ['process', 'namespace', 'none'],
  colourBy: ['process', 'namespace', 'package', 'none'],
  linked: ['rows', 'pills', 'pairs'],
  lineName: ['each', 'once', 'fit', 'none'],
  lineShape: ['ortho', 'curved'],
  layout: ['flow', 'tiles'], // by data flow, or tiles packed to the window with lines routed between them
  loose: ['all', 'cap3', 'count', 'hide'],
  quiet: ['card', 'merge', 'hide'],
  clip: [34, 48, 0], // characters; 0 never cuts
  density: ['normal', 'compact'],
  theme: ['system', 'light', 'dark', 'sepia', 'sequoia'], // the browser's light or dark scheme, or one theme forced
  font: ['mono', 'inter', 'plex', 'system'], // the UI text and the table's rows; the cards always keep the mono font
  focus: ['highlight', 'fade'],
  actions: [true, false],
  services: [true, false], // each service as a dotted line from its client to its server
  infra: [false, true],
  legend: [true, false],
  showProcess: [true, false],
  showCounts: [true, false],
  showServices: [false, true], // on each card, how many services its node serves
  showType: [true, false],
  showQos: [true, false],
  showRate: [true, false], // a rate on each row of a topic roslurk counts
  relNames: [true, false],
  shortIds: [false, true],
  listNodes: [true, false],
  hover: [true, false],
  selectColour: [true, false], // the selected card's outline and halo in its own colour, or in the accent
  search: [true, false],
  table: [true, false],
  tableState: [true, false],
  tableType: [true, false],
  tableWriters: [true, false],
  tableReaders: [true, false],
  tableQos: [true, false],
  tableRate: [true, false],
  tableSort: ['name', 'type', 'state', 'writers', 'readers'],
  tableDir: ['natural', 'reverse'], // the order of tableSort, or that order upside down
  bottomTab: ['topics', 'tf'], // the drawer's tab: the topic table, or the TF tree
  tfMode: ['tree', 'writer'], // the TF table as the frame tree, or grouped by writer node
  minimap: [true, false],
  minimapCorner: ['bottom-right', 'bottom-left', 'top-right', 'top-left'],
  minimapSize: ['medium', 'small', 'large'], // 200 × 150, 140 × 105 and 300 × 225 px
  panel: [true, false],
  panelWidth: ['medium', 'narrow', 'wide'], // 380, 300 and 520 px
  panelProcess: [true, false],
  panelQos: [true, false],
  panelServices: [true, false],
  panelRate: [true, false],
  panelMessage: [true, false],
  panelType: [true, false], // the type trees of a topic, an action and a service, down to primitives
  panelCall: [true, false], // under a service's type trees: its request as JSON, a Call button and the reply
  msgView: ['tree', 'json'],
  arrayCap: [20, 100, 0], // items shown per array; 0 shows all
  panelLit: [true, false],
  slowAfter: [5, 10, 30, 60, 0], // s a goal runs before it reads slow (R1204); 0 is never
  doctorMarks: [true, false],
  doctorList: [true, false],
  doctorBar: [true, false],
  doctorMin: ['info', 'warning', 'error'], // the lowest severity the page shows
  timeline: [true, false], // the strip of the history's marks
  timelineSide: ['bottom', 'top'], // where the strip sits over the graph
  pastTint: [true, false], // a tint over the canvas while it shows a past graph
  pastNext: [true, false], // in a past view, light the cards the next change touches
  staleMarks: [true, false], // the stale look of a node whose process ended
} as const

type Choices = typeof CHOICES
export type Settings = { -readonly [K in keyof Choices]: Choices[K][number] }

/**
 * Name the settings panel's groups, top to bottom, each with its fields in the order the panel lists them.
 *
 * Each field of `CHOICES` belongs to exactly one group. The types cannot see a field left out here, and the panel
 * would then never draw it, so a unit test checks the rule.
 */
export const GROUPS: readonly (readonly [string, readonly (keyof Settings)[]])[] = [
  ['View', ['view', 'frameBy', 'colourBy', 'density', 'layout', 'theme', 'font']],
  ['Lines', ['linked', 'lineName', 'lineShape', 'actions', 'services', 'infra']],
  ['Rows', ['loose', 'quiet', 'clip', 'showType', 'showQos', 'showRate', 'relNames']],
  ['Cards', ['showProcess', 'showCounts', 'showServices', 'shortIds', 'listNodes']],
  ['Finding', ['focus', 'hover', 'selectColour', 'search']],
  ['Panels', ['legend', 'table', 'minimap']],
  ['Topic table', ['tableState', 'tableType', 'tableWriters', 'tableReaders', 'tableQos', 'tableRate', 'tableSort', 'tableDir', 'bottomTab']],
  ['Mini-map', ['minimapCorner', 'minimapSize']],
  ['Inspect', ['panel', 'panelWidth', 'panelProcess', 'panelQos', 'panelServices', 'panelRate', 'panelMessage', 'panelType', 'panelCall', 'msgView', 'arrayCap', 'panelLit', 'slowAfter']],
  ['Doctor', ['doctorMarks', 'doctorList', 'doctorBar', 'doctorMin']],
  ['TF', ['tfMode']],
  ['Timeline', ['timeline', 'timelineSide', 'pastTint', 'pastNext', 'staleMarks']],
]

const FIELDS = Object.keys(CHOICES) as (keyof Settings)[]

export const DEFAULTS: Readonly<Settings> = Object.freeze(
  Object.fromEntries(FIELDS.map((field) => [field, CHOICES[field][0]])) as Settings,
)

/**
 * Read the settings from a URL query, falling back to the default for every field it lacks or holds a bad value for.
 *
 * The old `expand` parameter still works: `expand=all` opens the full view and `expand=none` the condensed one, unless
 * the query also holds a valid `view`.
 */
export function parseSettings(query: string): Settings {
  const params = new URLSearchParams(query)
  const settings: Settings = { ...DEFAULTS }
  const fields = settings as Record<keyof Settings, unknown>
  let viewTaken = false
  for (const field of FIELDS) {
    const raw = params.get(field)
    const value = CHOICES[field].find((choice) => String(choice) === raw)
    if (value === undefined) continue
    fields[field] = value
    if (field === 'view') viewTaken = true
  }
  if (!viewTaken) {
    const expand = params.get('expand')
    if (expand === 'all') settings.view = 'full'
    if (expand === 'none') settings.view = 'condensed'
  }
  return settings
}

/** Write the fields that differ from the default as `name=value` pairs, in the field order; `''` for the defaults. */
export function settingsQuery(settings: Settings): string {
  return FIELDS.filter((field) => settings[field] !== DEFAULTS[field])
    .map((field) => `${field}=${settings[field]}`)
    .join('&')
}
