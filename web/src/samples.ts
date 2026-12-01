/**
 * The newest sample of the topic the page asks the server for, with listeners per topic, which the inspect panel reads.
 *
 * A sample wakes only its own topic's listeners. When the page asks for another topic, or for none, the store drops the
 * old topic's sample and ignores the frames of it still on the way. Nothing here imports React.
 */
import type { Sample } from './wire'

/** What decodes a sample before a decoding listener wakes; the page passes its `DefinitionStore`. */
export type SampleDecoder = { prepare(sample: Sample): void }

type Listeners = { plain: Set<() => void>; decoding: Set<() => void> }

/** Keep the newest sample of the asked topic, and tell each listener of that topic when one arrives or the topic goes. */
export class SampleStore {
  /** Samples received since the page loaded, kept or not. */
  count = 0
  private kept: string | null = null
  private newest = new Map<string, Sample>()
  private listeners = new Map<string, Listeners>()

  constructor(private readonly decoder: SampleDecoder | null = null) {}

  /** Keep the samples of `topic` only, the one the page asks for; null keeps none. */
  keep(topic: string | null) {
    this.kept = topic
    for (const name of [...this.newest.keys()]) {
      if (name === topic) continue
      this.newest.delete(name)
      this.wake(name)
    }
  }

  addSample(sample: Sample) {
    this.count += 1
    const topic = sample.header.topic
    if (topic !== this.kept) return
    this.newest.set(topic, sample)
    if ((this.listeners.get(topic)?.decoding.size ?? 0) > 0) this.decoder?.prepare(sample)
    this.wake(topic)
  }

  latest = (topic: string): Sample | undefined => this.newest.get(topic)

  /** Add a listener of one topic and return the function that removes it. */
  subscribe(topic: string, listener: () => void): () => void {
    return this.add(topic, listener, 'plain')
  }

  /** Add a listener of one topic that reads each sample decoded: the decoder prepares the sample before any listener wakes. */
  subscribeDecoded(topic: string, listener: () => void): () => void {
    return this.add(topic, listener, 'decoding')
  }

  private add(topic: string, listener: () => void, kind: keyof Listeners): () => void {
    let entry = this.listeners.get(topic)
    if (entry === undefined) {
      entry = { plain: new Set(), decoding: new Set() }
      this.listeners.set(topic, entry)
    }
    const set = entry[kind]
    set.add(listener)
    return () => {
      set.delete(listener)
      if (entry.plain.size === 0 && entry.decoding.size === 0 && this.listeners.get(topic) === entry) this.listeners.delete(topic)
    }
  }

  private wake(topic: string) {
    const entry = this.listeners.get(topic)
    if (entry === undefined) return
    for (const listener of [...entry.plain, ...entry.decoding]) listener()
  }
}
