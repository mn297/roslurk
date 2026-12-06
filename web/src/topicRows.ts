/**
 * Order the topic table's rows: the view's topic list sorted by name, type, link state, or most writers or readers,
 * then cut to the rows a filter text matches.
 *
 * The filter text is a list of field terms joined by "and" (`type:Image -topic:raw rate<1`). `parseFilter` reads it,
 * `filterRows` applies it, and `cellTerm` writes the term of one table cell. Nothing here imports React, React Flow
 * or elkjs.
 */
import type { CardView, TopicEntry } from './cards'
import type { Settings } from './settings'
import { compare } from './text'
import type { Severity } from './wire'

const STATE_RANK = { linked: 0, bus: 1, loose: 2 }

/**
 * Order the topic list for the table: by name, by type, by state, or with the most writers or readers first; ties by
 * name. `reverse` turns that whole list upside down, ties included.
 */
export function tableRows(view: CardView, sort: Settings['tableSort'], dir: Settings['tableDir'] = 'natural'): TopicEntry[] {
  const typeText = (t: TopicEntry) => t.types.join(', ')
  const order: Record<Settings['tableSort'], (a: TopicEntry, b: TopicEntry) => number> = {
    name: () => 0,
    type: (a, b) => compare(typeText(a), typeText(b)),
    state: (a, b) => STATE_RANK[a.state] - STATE_RANK[b.state],
    writers: (a, b) => b.writers.length - a.writers.length,
    readers: (a, b) => b.readers.length - a.readers.length,
  }
  // Array sort is stable, so equal keys keep the name order of view.topics.
  const rows = [...view.topics].sort(order[sort])
  return dir === 'reverse' ? rows.reverse() : rows
}

/**
 * Name the row a key selects among the shown rows: the next or previous one, or the first or last for Home and End.
 *
 * With no shown row selected, ArrowDown takes the first row and ArrowUp the last. Null for another key or no rows.
 */
export function stepRow(rows: readonly TopicEntry[], selected: string | null, key: string): string | null {
  if (rows.length === 0) return null
  const at = rows.findIndex((entry) => entry.id === selected)
  const last = rows.length - 1
  const index: Record<string, number> = {
    Home: 0, End: last, ArrowDown: at < 0 ? 0 : Math.min(at + 1, last), ArrowUp: at < 0 ? last : Math.max(at - 1, 0),
  }
  return Object.hasOwn(index, key) ? rows[index[key]].id : null
}

/** The facts a filter term reads that a topic entry does not hold: they come from the page's rate and doctor stores. */
export type RowFacts = {
  rate: (entry: TopicEntry) => number | null // Hz: the counted rate, 0 for a silent topic, null for none
  doctor: (entry: TopicEntry) => readonly Severity[] // the severities of the shown findings that name the topic
}
const NO_FACTS: RowFacts = { rate: () => null, doctor: () => [] }

type Field = 'topic' | 'type' | 'node' | 'writers' | 'readers' | 'state' | 'qos' | 'rate' | 'doctor'
/** The values a field takes from a closed list, as the rows hold them. */
const LISTS: Partial<Record<Field, readonly string[]>> = {
  state: ['linked', 'bus', 'loose'],
  qos: ['ACT', 'BE', 'SRV', 'TL'],
  doctor: ['error', 'warning', 'info'],
}
const FIELDS: readonly Field[] = ['topic', 'type', 'node', 'writers', 'readers', 'state', 'qos', 'rate', 'doctor']
const COUNTED: readonly Field[] = ['writers', 'readers', 'rate'] // the fields that take < and > with a number

/** One term of a filter text: a bare word has the field null; `number` holds the value when it reads as one. */
export type Term = { not: boolean; field: Field | null; op: ':' | '<' | '>'; text: string; number: number | null }
/** The good terms of a filter text, and its first bad term with the reason, or null when every term parses. */
export type Parsed = { terms: Term[]; bad: { term: string; why: string } | null }

const orList = (values: readonly string[]) => `${values.slice(0, -1).join(', ')} or ${values.at(-1)}`

/** Read one term, or give the reason it is bad. */
function parseTerm(token: string): Term | string {
  if ((token.match(/"/g)?.length ?? 0) % 2 === 1) return 'no closing quote'
  const not = token.startsWith('-')
  const body = not ? token.slice(1) : token
  if (body === '') return 'nothing to negate'
  const parts = /^([A-Za-z]+)([:<>])(.*)$/.exec(body)
  const field = parts === null ? null : (parts[1].toLowerCase() as Field)
  const op = parts === null ? ':' : (parts[2] as Term['op'])
  const text = (parts === null ? body : parts[3]).replaceAll('"', '')
  if (field !== null && !FIELDS.includes(field)) return 'unknown field'
  if (text === '') return 'no value'
  const number = text.trim() === '' || !Number.isFinite(Number(text)) ? null : Number(text)
  if (op !== ':' && !COUNTED.includes(field!)) return `${field} takes : only`
  if ((op !== ':' || field === 'rate') && number === null) return 'not a number'
  const list = field === null ? undefined : LISTS[field]
  const value = list?.find((item) => item.toLowerCase() === text.toLowerCase())
  if (list !== undefined && value === undefined) return `${field} takes ${orList(list)}`
  return { not, field, op, text: (value ?? text).toLowerCase(), number }
}

/**
 * Read a filter text as terms parted by spaces, each `WORD`, `FIELD:VALUE`, `FIELD<NUMBER` or `FIELD>NUMBER`, with an
 * optional `-` before it; a value in double quotes may hold spaces.
 *
 * A term that does not parse is left out of `terms`, and the first one is named in `bad` with its reason.
 */
export function parseFilter(text: string): Parsed {
  const terms: Term[] = []
  let bad: Parsed['bad'] = null
  // A token runs to the next space outside double quotes; an open quote runs to the end of the text.
  for (const token of text.match(/(?:[^\s"]+|"[^"]*(?:"|$))+/g) ?? []) {
    const term = parseTerm(token)
    if (typeof term === 'string') bad ??= { term: token, why: term }
    else terms.push(term)
  }
  return { terms, bad }
}

const cellText = (names: readonly string[]) => names.join(', ')

/** Tell whether one row matches one term, before its `-`. */
function matches(entry: TopicEntry, term: Term, facts: RowFacts): boolean {
  const holds = (value: string) => value.toLowerCase().includes(term.text)
  const counts = (n: number) => (term.op === '<' ? n < term.number! : term.op === '>' ? n > term.number! : n === term.number)
  switch (term.field) {
    case null:
      return holds(entry.name) || entry.types.some(holds)
    case 'topic':
      return holds(entry.name)
    case 'type':
      return holds(cellText(entry.types))
    case 'node':
      return holds(cellText(entry.writers)) || holds(cellText(entry.readers))
    case 'writers':
    case 'readers':
      return term.number === null ? holds(cellText(entry[term.field])) : counts(entry[term.field].length)
    case 'state':
      return entry.state === term.text
    case 'qos':
      return entry.tags.some((tag) => tag.toLowerCase() === term.text)
    case 'rate': {
      const hz = facts.rate(entry)
      return hz !== null && counts(hz)
    }
    case 'doctor':
      return facts.doctor(entry).includes(term.text as Severity)
  }
}

/**
 * Keep the rows that match every good term of a filter text, in their order; a bad term filters nothing, and a text
 * with no good term keeps every row.
 *
 * A bare word keeps a row whose name or one of whose types holds it, ignoring case. `facts` gives the rates and the
 * doctor's severities that the `rate` and `doctor` terms read.
 */
export function filterRows(rows: TopicEntry[], text: string, facts: RowFacts = NO_FACTS): TopicEntry[] {
  const { terms } = parseFilter(text)
  if (terms.length === 0) return rows
  return rows.filter((entry) => terms.every((term) => matches(entry, term, facts) !== term.not))
}

/** The table's columns, by their `data-column` names. */
export type ColumnKey = 'state' | 'topic' | 'type' | 'writers' | 'readers' | 'qos' | 'rate'

/**
 * Write the filter term that one table cell's value matches, or null for a cell with no value to filter by.
 *
 * A QoS cell gives the tag under the pointer, else its first tag. A value with a space goes in double quotes; a value
 * that holds a quote, a QoS cell with no tag and a rate cell give null.
 */
export function cellTerm(column: ColumnKey, entry: TopicEntry, tag: string | null = null): string | null {
  const names = (list: readonly string[]) => (list.length === 0 ? '0' : cellText(list))
  const values: Record<ColumnKey, string | undefined> = {
    state: entry.state,
    topic: entry.name,
    type: cellText(entry.types),
    writers: names(entry.writers),
    readers: names(entry.readers),
    qos: tag ?? entry.tags[0],
    rate: undefined,
  }
  const value = values[column]
  if (value === undefined || value === '' || value.includes('"')) return null
  return `${column}:${/\s/.test(value) ? `"${value}"` : value}`
}
