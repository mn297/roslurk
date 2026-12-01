/**
 * The page's copy of its hub's history: the entries of the `history` message, each `changes` message after it, and
 * the latest `stale` message.
 *
 * The session feeds it from the socket. A `changes` message that comes before the socket's `history` message waits for
 * it, since a flush can fall between a new socket's snapshot and its history; a `changes` message that is not newer
 * than the newest entry is dropped. The strip and the cards read it through `useSyncExternalStore`.
 */
import { Emitter } from './emitter'
import type { ChangesMessage, DoctorMessage, HistoryEntry, HistoryMessage, RecordingMessage, Snapshot, StaleMessage } from './wire'

const NO_ENTRIES: readonly HistoryEntry[] = []

/** The graph of one kept entry that the page shows in place of the live one, with that snapshot's findings. */
export type PastView = { seq: number; time: number; snapshot: Snapshot; doctor: DoctorMessage | null }

/** `next`: the next change after the past view touches the card's node; `stale`: every process of its node ended. */
export type CardFlag = 'next' | 'stale'

/** Keep the hub's history entries and the stale message, and tell each subscriber when either changes. */
export class TimelineStore extends Emitter {
  private kept: readonly HistoryEntry[] = NO_ENTRIES
  private keep = 0 // entries the hub keeps; 0 before the first `history` message
  private early: HistoryEntry[] = [] // `changes` that came on this socket before its `history` message
  private awaiting = false // the socket opened and its `history` message has not come yet
  private staleMessage: StaleMessage | null = null
  private pastView: PastView | null = null
  private noticeText: string | null = null
  private flags: ReadonlyMap<string, CardFlag> = new Map()
  private recordingMessage: RecordingMessage | null = null

  /** Give the recording a page of `serve --from FILE` shows, or null for a page of a live system. */
  recording = (): RecordingMessage | null => this.recordingMessage

  setRecording(message: RecordingMessage) {
    this.recordingMessage = message
    this.notify()
  }

  /** Give how a card is drawn beyond the view: lit as touched by the next change, or stale; nothing for most cards. */
  cardFlag = (id: string): CardFlag | undefined => this.flags.get(id)

  /** Set the flag of each card the page marks now; a card left out has none. */
  setCardFlags(flags: ReadonlyMap<string, CardFlag>) {
    const same = flags.size === this.flags.size && [...flags].every(([id, flag]) => this.flags.get(id) === flag)
    if (same) return
    this.flags = flags
    this.notify()
  }

  /** Give the past view the page shows, or null in the live view. */
  past = (): PastView | null => this.pastView

  /** Give the line the status bar says once, such as that the history lost the viewed entry; null for none. */
  notice = (): string | null => this.noticeText

  /** Show a past view, or with null the live view, and set the status bar's notice. */
  setPast(view: PastView | null, notice: string | null = null) {
    this.pastView = view
    this.noticeText = notice
    this.notify()
  }

  /** Give the kept entries, oldest first; the same array until one comes or goes. */
  entries = (): readonly HistoryEntry[] => this.kept

  /** Give how many entries the hub keeps, from its `history` message; 0 before one came. */
  limit = (): number => this.keep

  /** Give the latest `stale` message, or null before one came. */
  stale = (): StaleMessage | null => this.staleMessage

  /** Note that the socket opened: the next `history` message replaces the entries. */
  opened() {
    this.awaiting = true
    this.early = []
  }

  setHistory(message: HistoryMessage) {
    const newest = message.entries.at(-1)?.seq ?? -Infinity
    this.awaiting = false
    this.keep = message.limit
    this.set([...message.entries, ...this.early.filter((e) => e.seq > newest)])
    this.early = []
  }

  addChanges(message: ChangesMessage) {
    const { seq, time, counts, participants, changes } = message
    const entry: HistoryEntry = { seq, time: time ?? 0, counts, participants, changes }
    if (this.awaiting) {
      this.early.push(entry)
      return
    }
    if (seq <= (this.kept.at(-1)?.seq ?? -Infinity)) return
    this.set([...this.kept, entry])
  }

  setStale(message: StaleMessage) {
    this.staleMessage = message
    this.notify()
  }

  private set(entries: HistoryEntry[]) {
    this.kept = this.keep > 0 ? entries.slice(-this.keep) : entries
    this.notify()
  }
}
