/**
 * What the page asks the server for: the topic it inspects, sent at once when it changes, and the topics in its
 * canvas window, sent once the window has held still for 500 ms.
 */
import { WATCH_MAX, inspectText, watchText } from './wire'

/** ms the page waits after the last pan, zoom or view change before it sends `watch`. */
export const WATCH_DELAY_MS = 500

/**
 * Keep what the page asks the server for and send it: the asked topic at once on a change, the window list once it
 * has held still for 500 ms and differs from the last list sent, and both again after each reopen of the socket.
 */
export class PageRequests {
  private asked: string | null = null
  private window: readonly string[] = []
  private sentWindow = '[]'
  private timer: ReturnType<typeof setTimeout> | undefined
  private held = false // a past view names no topic; what the page asks meanwhile waits for the live view

  constructor(private readonly send: (text: string) => void, private readonly delayMs = WATCH_DELAY_MS) {}

  ask(topic: string | null) {
    if (topic === this.asked) return
    this.asked = topic
    if (!this.held) this.send(inspectText(topic))
  }

  watch(topics: readonly string[]) {
    this.window = topics.slice(0, WATCH_MAX)
    clearTimeout(this.timer)
    if (this.held) return
    this.timer = setTimeout(() => {
      const text = JSON.stringify(this.window)
      if (text === this.sentWindow) return
      this.sentWindow = text
      this.send(watchText(this.window))
    }, this.delayMs)
  }

  resend() {
    if (this.held) {
      this.send(inspectText(null))
      this.send(watchText([]))
      return
    }
    this.send(inspectText(this.asked))
    this.sentWindow = JSON.stringify(this.window)
    this.send(watchText(this.window))
  }

  /** Name no topic while `held`, so serve closes this page's taps; on release, name at once what the page asks for. */
  hold(held: boolean) {
    if (held === this.held) return
    this.held = held
    clearTimeout(this.timer)
    this.resend()
  }

  stop() {
    clearTimeout(this.timer)
  }
}
