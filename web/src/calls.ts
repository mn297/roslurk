/**
 * The service calls of one page: each call block's request text, its call in flight and its last result, by service
 * name, with each reply paired to its call by id.
 *
 * The store numbers the calls and the session sends them; nothing here imports React or touches the socket.
 */
import { Emitter } from './emitter'
import type { Reply } from './wire'

/** What a call block shows under its button: the reply, or why the call gave none. */
export type CallResult = { reply: Reply } | { failed: string }

/** One call block's state: the text the user wrote (null: the prototype), the id of its call in flight, its last result. */
export type CallEntry = { text: string | null; waiting: number | null; result: CallResult | null }

export const CLOSED_TEXT = 'the connection closed before the reply'
export const NO_REQUEST_TEXT = 'no definition of the request; start serve with --msgs DIR'
export const PAST_TEXT = 'calls need the live system'
export const NOT_LIVE_TEXT = 'no connection to serve'

const EMPTY: CallEntry = { text: null, waiting: null, result: null }

/**
 * Keep each call block's entry by service name, number the calls from 1, and tell each subscriber when an entry or
 * the socket's state changes.
 */
export class CallStore extends Emitter {
  private next = 1
  private live = false
  private entries = new Map<string, CallEntry>()

  /** Give a service's entry; the same object until it changes. */
  entry = (service: string): CallEntry => this.entries.get(service) ?? EMPTY

  /** Tell whether the socket is open, so a press can send. */
  isLive = () => this.live

  setText(service: string, text: string) {
    this.set(service, { text })
  }

  /** Take the next id for a call of `service` and mark it in flight. */
  start(service: string): number {
    const id = this.next++
    this.set(service, { waiting: id })
    return id
  }

  /** Show why a press sent nothing, such as a request that does not encode. */
  fail(service: string, text: string) {
    this.set(service, { waiting: null, result: { failed: text } })
  }

  /** Give the reply to the call that waits for its id; false, keeping nothing, when no call waits for it. */
  reply(reply: Reply): boolean {
    for (const [service, entry] of this.entries) {
      if (entry.waiting !== reply.header.id) continue
      this.set(service, { waiting: null, result: { reply } })
      return true
    }
    return false
  }

  /** Follow the socket's state; when it stops being live, each call in flight fails, as its reply can no longer come. */
  setLive(live: boolean) {
    if (live === this.live) return
    this.live = live
    if (!live) {
      for (const [service, entry] of this.entries) {
        if (entry.waiting !== null) this.entries.set(service, { ...entry, waiting: null, result: { failed: CLOSED_TEXT } })
      }
    }
    this.notify()
  }

  private set(service: string, patch: Partial<CallEntry>) {
    this.entries.set(service, { ...this.entry(service), ...patch })
    this.notify()
  }
}

/** What decides whether a call block's button may send: the view, the socket, the request's definition and the text. */
export type CallInputs = { past: boolean; live: boolean; request: boolean; text: string }

/** Say why a call block's button is off, the first reason in this order, or null when a press may send. */
export function callOff({ past, live, request, text }: CallInputs): string | null {
  if (past) return PAST_TEXT
  if (!live) return NOT_LIVE_TEXT
  if (!request) return NO_REQUEST_TEXT
  try {
    JSON.parse(text)
  } catch (error) {
    return `not JSON: ${error instanceof Error ? error.message : String(error)}`
  }
  return null
}
