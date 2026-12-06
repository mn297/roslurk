/**
 * Format one decoded message for the inspect panel: indented `name: value` lines, or JSON text, with each array cut at
 * the `arrayCap` setting, and raw bytes in hex when no definition decodes them.
 *
 * Pure: nothing here imports React or the decoder.
 */
import type { Settings } from './settings'

type Cap = Pick<Settings, 'arrayCap'>

/** Byte arrays longer than this show as a count and their first bytes in hex. */
const BYTES_INLINE = 16
export const CLOCK_SKEW_S = 5 // s; a message older than this more likely means two clocks apart than a stale message

/**
 * Tell how old a message was when roslurk's tap took it, from its writer's send time and the take time, both in s.
 *
 * The take time is the tap's 20 ms poll, so an age reads up to 20 ms large. A send time after the take time, or more
 * than `CLOCK_SKEW_S` before it, says the two hosts' clocks differ; no send time gives nothing.
 */
export function ageText(sent: number | null | undefined, seen: number | undefined): string {
  if (sent == null || seen === undefined) return ''
  if (sent > seen) return `source clock ahead by ${Math.round((sent - seen) * 1000)} ms`
  if (seen - sent > CLOCK_SKEW_S) return `clocks differ by ${Math.round(seen - sent)} s`
  return `age ${Math.round((seen - sent) * 1000)} ms`
}
/** The bytes the raw view shows: 16 lines of 16. */
const HEX_BYTES = 256
const BIGINT_MARK = '__roslurk_bigint__'

const isBytes = (value: unknown): value is Uint8Array | Int8Array => value instanceof Uint8Array || value instanceof Int8Array
const isList = (value: unknown): value is ArrayLike<unknown> =>
  Array.isArray(value) || (ArrayBuffer.isView(value) && !(value instanceof DataView))
const hex = (bytes: ArrayLike<number>) => Array.from(bytes, (b) => (b & 0xff).toString(16).padStart(2, '0')).join(' ')
const shownOf = (length: number, cap: Cap) => (cap.arrayCap === 0 ? length : Math.min(cap.arrayCap, length))

function scalar(value: unknown): string {
  if (typeof value === 'string') return JSON.stringify(value)
  if (typeof value === 'bigint') return value.toString()
  return String(value)
}

function walk(name: string, value: unknown, depth: number, cap: Cap, out: string[]) {
  const pad = '  '.repeat(depth)
  if (isBytes(value) && value.length > BYTES_INLINE) {
    out.push(`${pad}${name}: ${value.length} bytes`, `${pad}  ${hex(value.subarray(0, BYTES_INLINE))} …`)
  } else if (isList(value)) {
    out.push(`${pad}${name} [${value.length}]`)
    const shown = shownOf(value.length, cap)
    for (let i = 0; i < shown; i++) walk(`[${i}]`, value[i], depth + 1, cap, out)
    if (shown < value.length) out.push(`${pad}  +${value.length - shown} more`)
  } else if (typeof value === 'object' && value !== null) {
    out.push(`${pad}${name}:`)
    for (const [key, field] of Object.entries(value)) walk(key, field, depth + 1, cap, out)
  } else {
    out.push(`${pad}${name}: ${scalar(value)}`)
  }
}

/** List one line per field, 2 spaces deeper per level; an array lists at most `arrayCap` items (0 lists all). */
export function messageLines(value: unknown, cap: Cap): string[] {
  if (typeof value !== 'object' || value === null) return [scalar(value)]
  const out: string[] = []
  for (const [key, field] of Object.entries(value)) walk(key, field, 0, cap, out)
  return out
}

function capped(value: unknown, cap: Cap): unknown {
  if (isBytes(value) && value.length > BYTES_INLINE) return `${value.length} bytes: ${hex(value.subarray(0, BYTES_INLINE))} …`
  if (isList(value)) {
    const shown = shownOf(value.length, cap)
    const items = Array.from({ length: shown }, (_, i) => capped(value[i], cap))
    return shown < value.length ? [...items, `+${value.length - shown} more`] : items
  }
  if (typeof value === 'bigint') return BIGINT_MARK + value.toString()
  if (typeof value === 'object' && value !== null) {
    return Object.fromEntries(Object.entries(value).map(([key, field]) => [key, capped(field, cap)]))
  }
  return value
}

/** Write the message as `JSON.stringify(value, null, 2)` of the same capped value; a 64-bit integer stays whole. */
export function messageJson(value: unknown, cap: Cap): string {
  return JSON.stringify(capped(value, cap), null, 2).replace(new RegExp(`"${BIGINT_MARK}(-?\\d+)"`, 'g'), '$1')
}

/**
 * Split one line of a shown message into its field name and its value, so the two can be drawn in two tones.
 *
 * `  sec: 0` gives `  sec:` and ` 0`; the two parts joined are the line again. A tree line with no value (`header:`,
 * `name [3]`) is all name. A JSON line with no name (an array item, a bracket) is all value.
 */
export function lineParts(line: string, json: boolean): [name: string, value: string] {
  const at = line.indexOf(': ')
  if (at < 0) return json ? ['', line] : [line, '']
  return [line.slice(0, at + 1), line.slice(at + 1)]
}

/** Show raw bytes: the size, then the first 256 bytes in hex, 16 per line. */
export function hexLines(bytes: Uint8Array): string[] {
  const out = [`${bytes.length} bytes`]
  for (let at = 0; at < Math.min(bytes.length, HEX_BYTES); at += 16) out.push(hex(bytes.subarray(at, at + 16)))
  if (bytes.length > HEX_BYTES) out.push(`… ${bytes.length - HEX_BYTES} more bytes`)
  return out
}
