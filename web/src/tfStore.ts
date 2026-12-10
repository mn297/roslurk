/** Keep the newest `tf` message of the page's hub while the TF tab is shown, and forget it when the tab closes. */
import { Emitter } from './emitter'
import { tfBadges } from './tf'
import type { Snapshot, TfMessage } from './wire'

const NO_PILLS: readonly string[] = []

export class TfStore extends Emitter {
  private message: TfMessage | null = null
  private snapshot: Snapshot | null = null
  private badges: ReadonlyMap<string, string[]> = new Map()

  /** Give the newest `tf` message, or null before the first since the tab opened. */
  latest = (): TfMessage | null => this.message

  /** Give the snapshot that names the newest message's writers, or null with no message. */
  names = (): Snapshot | null => this.snapshot

  /** Give the pills of a writer card's head, the same array until the next message (R1267). */
  pills = (card: string): readonly string[] => this.badges.get(card) ?? NO_PILLS

  /** Take the newest message and the snapshot that names its writers; null forgets both. */
  set(message: TfMessage | null, snapshot: Snapshot | null = null) {
    if (message === this.message) return
    this.message = message
    this.snapshot = message === null ? null : snapshot
    this.badges = message !== null && snapshot !== null ? tfBadges(message, snapshot) : new Map()
    this.notify()
  }
}
