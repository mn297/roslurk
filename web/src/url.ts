/**
 * The page's URL query: what the page reads from it, the texts that change one part of it, and the history entries
 * that hold it.
 *
 * The query holds the address (`on`), the systems flag (`systems=1`), the settings of `CHOICES`, the doctor's
 * `check`, `skip` and `ignore` lists, each a comma list of free text outside `CHOICES`, and the topic table's filter
 * text (`tableFilter`), also outside `CHOICES`. `settings.ts` and `doctor.ts`
 * read their own keys; this module joins them into one `Page`, and every write of the page's URL goes through it. A
 * write changes only the keys it owns, so a key the page does not know stays.
 */
import { doctorFilters, type DoctorFilters } from './doctor'
import { CHOICES, parseSettings, settingsQuery, type Settings } from './settings'

const SETTING_KEYS: ReadonlySet<string> = new Set(Object.keys(CHOICES))

/** The page's state as its query holds it: the address, the systems flag, the settings, the doctor's lists and more. */
export type Page = {
  on: string | null // the address the page shows; null names none
  systems: boolean | null // the systems list shows in the left panel; null leaves it to the server: shown when it scans
  settings: Settings
  doctor: DoctorFilters
  at: number | null // s since 1970: the time of the history entry a past view shows; null in the live view
  filter: string // the topic table's filter text; '' for none
}

/** One write of the query: each field given replaces its part, and `ignore` adds one subject to the ignore list. */
export type PagePatch = {
  on?: string | null; systems?: boolean; settings?: Settings; ignore?: string; at?: number | null; filter?: string
}

/** Read `at` as a finite number of seconds, or null for none or for a text that is no number. */
function readAt(params: URLSearchParams): number | null {
  const text = params.get('at')
  const value = text === null || text.trim() === '' ? NaN : Number(text)
  return Number.isFinite(value) ? value : null
}

const queryText = (params: URLSearchParams) => {
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** Read the address, the systems flag, the settings and the doctor's lists from a query. */
export function readPage(query: string): Page {
  const params = new URLSearchParams(query)
  return {
    on: params.get('on'),
    systems: params.get('systems') === '1' ? true : params.get('systems') === '0' ? false : null,
    settings: parseSettings(query),
    doctor: doctorFilters(query),
    at: readAt(params),
    filter: params.get('tableFilter') ?? '',
  }
}

/**
 * Write a patch into a query: the address first, then the systems flag, the settings and the ignore subject.
 *
 * Each part keeps the rule of its own writer below, so a settings change rewrites the keys of the settings table and
 * keeps every other key.
 */
export function writePage(query: string, patch: PagePatch): string {
  let next = query
  if (patch.on !== undefined) next = withAddress(next, patch.on)
  if (patch.systems !== undefined) next = withPanel(next, patch.systems)
  if (patch.settings !== undefined) next = withSettings(next, patch.settings)
  if (patch.ignore !== undefined) next = withIgnore(next, patch.ignore)
  if (patch.at !== undefined) next = withAt(next, patch.at)
  if (patch.filter !== undefined) next = withFilter(next, patch.filter)
  return next
}

/** Write the topic table's filter text into a query, with `''` as no key, and keep every other key it holds. */
export function withFilter(query: string, text: string): string {
  const params = new URLSearchParams(query)
  params.delete('tableFilter')
  if (text !== '') params.set('tableFilter', text)
  return queryText(params)
}

/** Point a query at the time of a past view, or with `null` at the live view, and keep every other key it holds. */
export function withAt(query: string, at: number | null): string {
  const params = new URLSearchParams(query)
  params.delete('at')
  if (at !== null) params.set('at', String(at))
  return queryText(params)
}

/** Point a query at an address, or with `null` at none, and keep every other key it holds, `systems` included. */
export function withAddress(query: string, address: string | null): string {
  const params = new URLSearchParams(query)
  params.delete('on')
  if (address !== null) params.set('on', address)
  return queryText(params)
}

/** Show or hide the systems list in a query with `systems=1` or `systems=0`, and keep every other key it holds. */
export function withPanel(query: string, show: boolean): string {
  const params = new URLSearchParams(query)
  params.delete('systems')
  params.set('systems', show ? '1' : '0')
  return queryText(params)
}

/**
 * Write the settings that differ from the defaults into a query, and keep every key outside the settings table as it
 * is, in its order, a repeated key included.
 *
 * A kept `expand`, the old form of `view` that `parseSettings` reads when no `view` is given, gets `view` written
 * before the other settings, so the query reads back as the view the page shows.
 */
export function withSettings(query: string, settings: Settings): string {
  const old = new URLSearchParams(query)
  const written = settingsQuery(settings)
  const viewFirst = old.has('expand') && !new URLSearchParams(written).has('view')
  const params = new URLSearchParams(viewFirst ? [`view=${settings.view}`, written].filter(Boolean).join('&') : written)
  for (const [key, value] of old) if (!SETTING_KEYS.has(key)) params.append(key, value)
  return queryText(params)
}

/** Add a subject to the `ignore` list of a query, as one comma list, and keep every other key; a listed subject changes nothing. */
export function withIgnore(query: string, subject: string): string {
  const ignore = doctorFilters(query).ignore
  if (ignore.includes(subject)) return query
  const params = new URLSearchParams(query)
  params.set('ignore', [...ignore, subject].join(','))
  return queryText(params)
}

const urlOf = (query: string) => `${location.pathname}${query}${location.hash}`

/** Add a history entry with this query, so Back returns to the URL before it. */
export function pushQuery(query: string): void {
  history.pushState(history.state, '', urlOf(query))
}

/** Replace the URL of the current history entry with this query, and add no entry. */
export function replaceQuery(query: string): void {
  history.replaceState(history.state, '', urlOf(query))
}
