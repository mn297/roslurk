/**
 * Lay out the card views the canvas receives one at a time, newest first, and keep the last few layouts by their key.
 *
 * When views arrive faster than ELK finishes, only the newest one waiting is laid out once the running layout ends,
 * and only a result whose key is still the newest view's is drawn. A view whose `cardLayoutKey` is among the four keys
 * laid out or drawn last is drawn at once on that layout, with no run. A key whose layout failed is not laid out
 * again: it would fail the same way. Nothing here imports React or elkjs; the caller passes the function that runs ELK.
 */
import { cardLayoutKey, type CardLayout } from './cardLayout'
import type { CardView } from './cards'
import type { Settings } from './settings'

/** One view to draw: the card view, the `seq` of its snapshot, and the two settings the layout reads. */
export type LayoutJob = { view: CardView; seq: number; density: Settings['density']; layout: Settings['layout'] }

/** A view and the layout it is drawn on. */
export type Drawn = { job: LayoutJob; layout: CardLayout }

/** A layout that threw: the key of its view and what it threw. */
export type LayoutFailure = { key: string; error: unknown }

/** Layouts kept by key; a past view comes back on a fold and its undo, or a switch of density or layout and back. */
export const LAYOUT_CACHE_SIZE = 4

export type SchedulerOptions = { size?: number; now?: () => number }

/** Move `key` to the newest end of a map kept in use order, and drop the oldest entries beyond `size`. */
function touch<V>(map: Map<string, V>, key: string, value: V, size: number) {
  map.delete(key)
  map.set(key, value)
  for (const oldest of map.keys()) {
    if (map.size <= size) break
    map.delete(oldest)
  }
}

/**
 * Run one layout at a time for the newest submitted view, and tell each `onDrawn` listener what to draw.
 *
 * `layouts` counts the layouts that finished and `lastMs` holds how long the last of them took, in ms; a reused layout
 * changes neither. `failure()` gives the failure of the newest view's key, or null.
 */
export class LayoutScheduler {
  /** Layouts that ran and finished since the scheduler was made. */
  layouts = 0
  /** ms the last finished layout took, from its start to its result. */
  lastMs = 0
  private latest: LayoutJob | null = null
  private latestKey: string | null = null
  private running = false
  private done = new Map<string, CardLayout>() // in use order, oldest first
  private failed = new Map<string, unknown>()
  private drawnListeners = new Set<(drawn: Drawn) => void>()
  private failedListeners = new Set<(failure: LayoutFailure) => void>()
  private readonly size: number
  private readonly now: () => number

  constructor(private readonly lay: (job: LayoutJob) => Promise<CardLayout>, options: SchedulerOptions = {}) {
    this.size = options.size ?? LAYOUT_CACHE_SIZE
    this.now = options.now ?? (() => performance.now())
  }

  /** Make `job` the newest view: draw it now on a kept layout, or lay it out once no layout runs. */
  submit(job: LayoutJob) {
    this.latest = job
    this.latestKey = null
    this.next()
  }

  /** Call `listener` with each view to draw and its layout; returns the function that removes it. */
  onDrawn(listener: (drawn: Drawn) => void): () => void {
    this.drawnListeners.add(listener)
    return () => {
      this.drawnListeners.delete(listener)
    }
  }

  /** Call `listener` once for each key whose layout throws; returns the function that removes it. */
  onFailed(listener: (failure: LayoutFailure) => void): () => void {
    this.failedListeners.add(listener)
    return () => {
      this.failedListeners.delete(listener)
    }
  }

  /** Give the failure of the newest view's key, or null while that key has not failed. */
  failure(): LayoutFailure | null {
    if (this.latest === null) return null
    const key = this.keyOfLatest()
    return this.failed.has(key) ? { key, error: this.failed.get(key) } : null
  }

  private keyOfLatest(): string {
    const job = this.latest!
    this.latestKey ??= cardLayoutKey(job.view, job.density, job.layout)
    return this.latestKey
  }

  private next() {
    if (this.running || this.latest === null) return
    const job = this.latest
    const key = this.keyOfLatest()
    const kept = this.done.get(key)
    if (kept !== undefined) {
      touch(this.done, key, kept, this.size)
      for (const listener of this.drawnListeners) listener({ job, layout: kept })
      return
    }
    if (this.failed.has(key)) return
    this.running = true
    const started = this.now()
    new Promise<CardLayout>((resolve) => resolve(this.lay(job))) // a throw before the first await rejects too
      .then((layout) => {
        this.lastMs = this.now() - started
        this.layouts += 1
        touch(this.done, key, layout, this.size)
      })
      .catch((error: unknown) => {
        touch(this.failed, key, error, this.size)
        for (const listener of this.failedListeners) listener({ key, error })
      })
      .finally(() => {
        this.running = false
        this.next() // Draws this result, or lays out a newer view that arrived meanwhile.
      })
  }
}
