import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { cardLayoutKey, type CardLayout } from './cardLayout'
import type { CardView } from './cards'
import { LayoutScheduler, type Drawn, type LayoutFailure, type LayoutJob } from './layoutScheduler'
import type { Settings } from './settings'
import { build } from './testFixtures'

const RUN_MS = 100 // ms of fake time that each fake layout takes

/** Stand in for ELK: each run takes 100 ms of fake time and gives a new empty layout, or fails for a view in `failing`. */
function fakeLayout(failing: ReadonlySet<CardView> = new Set()) {
  const runs: LayoutJob[] = []
  const made: CardLayout[] = []
  const lay = (job: LayoutJob) => {
    runs.push(job)
    return new Promise<CardLayout>((resolve, reject) => {
      setTimeout(() => {
        if (failing.has(job.view)) return reject(new Error('no room'))
        const layout: CardLayout = { rects: new Map(), routes: new Map() }
        made.push(layout)
        resolve(layout)
      }, RUN_MS)
    })
  }
  return { runs, made, lay }
}

const job = (view: CardView, density: Settings['density'] = 'normal', layout: Settings['layout'] = 'flow', seq = 1): LayoutJob =>
  ({ view, seq, density, layout })

/** Make a scheduler on a fake layout and record what it draws and each failure. */
function scheduler(failing?: ReadonlySet<CardView>) {
  const fake = fakeLayout(failing)
  const s = new LayoutScheduler(fake.lay, { now: () => Date.now() })
  const drawn: Drawn[] = []
  const failures: LayoutFailure[] = []
  s.onDrawn((d) => drawn.push(d))
  s.onFailed((f) => failures.push(f))
  return { s, fake, drawn, failures }
}

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

test('W606 one layout runs at a time; of the views that arrive meanwhile only the newest is laid out and drawn', async () => {
  const { s, fake, drawn } = scheduler()
  const view = build()
  const [a, b, c] = [job(view), job(view, 'compact'), job(view, 'normal', 'tiles')]
  s.submit(a)
  s.submit(b)
  s.submit(c)
  expect(fake.runs).toEqual([a])
  expect(drawn).toEqual([])
  await vi.advanceTimersByTimeAsync(RUN_MS)
  // a is laid out but not drawn, since c is newer; b is never laid out.
  expect(fake.runs).toEqual([a, c])
  expect(drawn).toEqual([])
  await vi.advanceTimersByTimeAsync(RUN_MS)
  expect(drawn).toHaveLength(1)
  expect(drawn[0].job).toBe(c)
  expect(drawn[0].layout).toBe(fake.made[1])
  expect([s.layouts, s.lastMs]).toEqual([2, RUN_MS])
  await vi.advanceTimersByTimeAsync(10 * RUN_MS)
  expect([fake.runs.length, drawn.length]).toEqual([2, 1])
})

test('W607 a view with a known layout key draws at once on its layout and runs none; the last four keys are kept', async () => {
  const { s, fake, drawn } = scheduler()
  const full = build()
  const keys = [job(full), job(full, 'compact'), job(full, 'normal', 'tiles'), job(full, 'compact', 'tiles'), job(build({ view: 'condensed' }))]
  for (const j of keys.slice(0, 4)) {
    s.submit(j)
    await vi.advanceTimersByTimeAsync(RUN_MS)
  }
  expect([s.layouts, drawn.length]).toEqual([4, 4])

  // A new snapshot whose view has the first key: a new view object, drawn on the first layout, with no run.
  const again: LayoutJob = { ...keys[0], view: build(), seq: 2 }
  expect(cardLayoutKey(again.view, 'normal', 'flow')).toBe(cardLayoutKey(full, 'normal', 'flow'))
  s.submit(again)
  expect(drawn).toHaveLength(5)
  expect(drawn[4].job).toBe(again)
  expect(drawn[4].layout).toBe(fake.made[0])
  expect([fake.runs.length, s.layouts, s.lastMs]).toEqual([4, 4, RUN_MS])

  // A fifth key drops the least recently drawn one, the second: the first was just drawn again.
  s.submit(keys[4])
  await vi.advanceTimersByTimeAsync(RUN_MS)
  expect(s.layouts).toBe(5)
  for (const j of [keys[0], keys[2], keys[3], keys[4]]) s.submit(j)
  expect(fake.runs).toHaveLength(5)
  s.submit(keys[1])
  expect(fake.runs).toHaveLength(6)
  await vi.advanceTimersByTimeAsync(RUN_MS)
  expect(drawn.at(-1)!.job).toBe(keys[1])
  expect(drawn.at(-1)!.layout).toBe(fake.made[5])
})

test('W608 a failed key is not laid out again; the failure state names the newest view while its key failed', async () => {
  const broken = build({ view: 'condensed' })
  const { s, fake, drawn, failures } = scheduler(new Set([broken]))
  const full = build()
  s.submit(job(full))
  await vi.advanceTimersByTimeAsync(RUN_MS)
  expect([drawn.length, s.failure()]).toEqual([1, null])

  s.submit(job(broken))
  await vi.advanceTimersByTimeAsync(RUN_MS)
  const key = cardLayoutKey(broken, 'normal', 'flow')
  expect(failures).toEqual([{ key, error: new Error('no room') }])
  expect(s.failure()).toEqual({ key, error: new Error('no room') })
  expect([drawn.length, s.layouts, s.lastMs]).toEqual([1, 1, RUN_MS]) // the last drawing stays

  s.submit(job(broken, 'normal', 'flow', 2))
  await vi.advanceTimersByTimeAsync(10 * RUN_MS)
  expect([fake.runs.length, failures.length, drawn.length]).toEqual([2, 1, 1])

  s.submit(job(full, 'normal', 'flow', 3)) // a known key clears the failure state and draws at once
  expect([drawn.length, s.failure()]).toEqual([2, null])
  s.submit(job(broken, 'normal', 'flow', 4))
  expect(s.failure()).toEqual({ key, error: new Error('no room') })
  expect(fake.runs).toHaveLength(2)
})
