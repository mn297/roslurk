/**
 * The rates the server counts for the topics this page asks for: the latest `rates` message, kept per topic, and the
 * words a rate slot shows for each state.
 *
 * Each rate slot reads its topic's entry through `useSyncExternalStore`, so a `rates` message, once a second, redraws
 * the slots only.
 */
import { QUIET_SECONDS, type RateEntry, type Rates as RatesMessage } from './wire'
import { Emitter } from './emitter'

/** Characters a topic row keeps for its rate while `showRate` is on, whether a rate is known or not. */
export const RATE_SLOT = 8

const BEST_EFFORT = 'messages per second received by roslurk; best effort, so it may read low on a lossy network'

/** Write messages per second in at most 7 characters: `9.9 Hz`, `50 Hz`, `1.2k Hz`, `12k Hz`. */
export function hzText(hz: number): string {
  if (hz < 9.95) return `${hz.toFixed(1)} Hz`
  if (hz < 999.5) return `${Math.round(hz)} Hz`
  if (hz < 9950) return `${(hz / 1000).toFixed(1)}k Hz`
  return `${Math.round(hz / 1000)}k Hz`
}

/** Write bytes per second as `240 B/s`, `6.0 kB/s` or `1.2 MB/s`. */
export function bytesText(perSecond: number): string {
  if (perSecond < 1000) return `${Math.round(perSecond)} B/s`
  if (perSecond < 1_000_000) return `${(perSecond / 1000).toFixed(1)} kB/s`
  return `${(perSecond / 1_000_000).toFixed(1)} MB/s`
}

const WORDS: Partial<Record<RateEntry['state'], { text: string; title: string }>> = {
  silent: { text: '0 Hz', title: `no message in the last ${QUIET_SECONDS} s` },
  waiting: { text: '…', title: 'counting' },
  over_budget: { text: 'budget', title: 'left out: the rate budget of serve is full' },
  large: { text: 'large', title: 'a large type: click the topic to count it' },
  unmatched: { text: 'no match', title: "roslurk's reader matched no writer: the writer may announce a type roslurk cannot read" },
}

/** Give a rate slot's text and `title` for a topic's latest entry; nothing for `no_writer`, `off` or no entry. */
export function rateText(entry: RateEntry | undefined): { text: string; title: string | null } {
  if (entry === undefined) return { text: '', title: null }
  if (entry.state === 'counting' && entry.hz !== null) return { text: hzText(entry.hz), title: `${entry.hz} ${BEST_EFFORT}` }
  return WORDS[entry.state] ?? { text: '', title: null }
}

/** Keep the entries of the latest `rates` message by topic, and tell each subscriber when a message arrives. */
export class RateStore extends Emitter {
  private message: RatesMessage | null = null
  private entries = new Map<string, RateEntry>()

  set(rates: RatesMessage) {
    const next = new Map<string, RateEntry>()
    for (const entry of rates.topics) {
      const old = this.entries.get(entry.topic)
      const same = old !== undefined && old.state === entry.state && old.hz === entry.hz &&
        old.bytes_per_s === entry.bytes_per_s && old.matched === entry.matched
      next.set(entry.topic, same ? old : entry) // an equal entry keeps its object, so its slot does not redraw
    }
    this.entries = next
    this.message = rates
    this.notify()
  }

  /** Forget every entry and the latest message, as in a past view, which shows no rate. */
  clear() {
    this.entries = new Map()
    this.message = null
    this.notify()
  }

  entry = (topic: string): RateEntry | undefined => this.entries.get(topic)

  latest = (): RatesMessage | null => this.message
}

const WORD_ORDER: RateEntry['state'][] = ['silent', 'waiting', 'over_budget', 'large', 'unmatched']

/** List one legend entry per state word that a slot of `topics` shows now, in a fixed order. */
export function rateWordEntries(store: RateStore, topics: ReadonlySet<string>): { state: string; word: string; text: string }[] {
  const shown = new Set<string>()
  for (const topic of topics) {
    const state = store.entry(topic)?.state
    if (state !== undefined) shown.add(state)
  }
  return WORD_ORDER.filter((state) => shown.has(state)).map((state) => {
    const { text, title } = WORDS[state]!
    return { state, word: text, text: title }
  })
}
