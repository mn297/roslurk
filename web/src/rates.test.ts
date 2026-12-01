import { expect, test } from 'vitest'
import type { RateEntry, RateState } from './wire'
import { RATE_SLOT, RateStore, rateText } from './rates'

const entry = (state: RateState, hz: number | null = null): RateEntry => ({ topic: '/t', state, hz, bytes_per_s: null, matched: 1 })
const BEST_EFFORT = 'messages per second received by roslurk; best effort, so it may read low on a lossy network'

test('W310 the rate slot text and title for each state', () => {
  const cases: [RateEntry | undefined, string, string | null][] = [
    [entry('counting', 9.94), '9.9 Hz', `9.94 ${BEST_EFFORT}`],
    [entry('counting', 50.2), '50 Hz', `50.2 ${BEST_EFFORT}`],
    [entry('counting', 1234), '1.2k Hz', `1234 ${BEST_EFFORT}`],
    [entry('counting', 12345), '12k Hz', `12345 ${BEST_EFFORT}`],
    [entry('silent'), '0 Hz', 'no message in the last 5 s'],
    [entry('waiting'), '…', 'counting'],
    [entry('over_budget'), 'budget', 'left out: the rate budget of serve is full'],
    [entry('large'), 'large', 'a large type: click the topic to count it'],
    [entry('unmatched'), 'no match', "roslurk's reader matched no writer: the writer may announce a type roslurk cannot read"],
    [entry('no_writer'), '', null],
    [entry('off'), '', null],
    [undefined, '', null],
  ]
  for (const [value, text, title] of cases) {
    expect(rateText(value)).toEqual({ text, title })
    expect(text.length).toBeLessThanOrEqual(RATE_SLOT)
  }
  for (const hz of [0.04, 9.96, 999.6, 9999, 99999, 999999]) expect(rateText(entry('counting', hz)).text.length).toBeLessThanOrEqual(RATE_SLOT)
})

test('W310 the store keeps the latest entry per topic and tells its readers', () => {
  const store = new RateStore()
  let calls = 0
  store.subscribe(() => calls++)
  const message = (hz: number) => ({
    type: 'rates' as const, schema: 1 as const, subscribing: true, subscribed: 2, budget: { msgs: 100, bytes: 1, readers: 200 },
    used: { msgs: hz, bytes: 0 }, topics: [{ topic: '/a', state: 'counting' as const, hz, bytes_per_s: 24, matched: 1 }, entry('waiting')],
  })
  store.set(message(10))
  const first = store.entry('/a')
  store.set(message(10))
  expect(store.entry('/a')).toBe(first) // an equal entry keeps its object, so its slot does not redraw
  store.set(message(11))
  expect(store.entry('/a')?.hz).toBe(11)
  expect(store.entry('/t')?.state).toBe('waiting')
  expect(store.entry('/none')).toBeUndefined()
  expect(store.latest()?.subscribed).toBe(2)
  expect(calls).toBe(3)
})
