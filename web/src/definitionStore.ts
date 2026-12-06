/**
 * The definitions the server sent per type, the definition picked for each type and hash, and each sample decoded with
 * its pick, which the inspect panel's message and type blocks read.
 *
 * A pick runs once per type, announced hash, texts source and announced flag, so both blocks share one promise and
 * one hash check. A sample is decoded when it is prepared, or when the pick it waits for settles: in a store
 * callback, never while React renders. Nothing here imports React.
 */
import {
  decodeSample, definitionsFromBundle, definitionsFromTexts, pickDefinition, type Decoded, type Definitions, type Picked,
} from './decode'
import { Emitter } from './emitter'
import type { DefinitionsMessage, Sample } from './wire'

/** What the store decodes: a topic's sample, or a call's reply, which has the same type, hash and bytes. */
export type Decodable = { header: Pick<Sample['header'], 'ros_type' | 'type_hash'>; bytes: Uint8Array }

/**
 * The definition a block uses, whether it came from the server's texts, where they came from, and whether they spell the
 * type the writer announces.
 */
export type Choice = { pick: Picked; fromServer: boolean; source: string | null; announced: boolean }

/**
 * Keep the server's definitions by type, pick a definition once per key, decode each prepared sample once with it, and
 * tell each subscriber when texts arrive or a pick settles.
 *
 * `bundle` loads a type from the bundled Jazzy set; the tests pass one that counts its calls.
 */
export class DefinitionStore extends Emitter {
  private byType = new Map<string, DefinitionsMessage>()
  private picks = new Map<string, Promise<Choice>>()
  private chosen = new Map<string, Choice>()
  private waiting = new Map<string, Decodable>() // the newest sample prepared for a pick that runs, by key
  private decodes = new WeakMap<Decodable, { definitions: Definitions; decoded: Decoded }>()

  constructor(private readonly bundle: (rosType: string) => Promise<Definitions | null> = definitionsFromBundle) {
    super()
  }

  /** Keep a `definitions` message; a later message for the type, such as the writer's own type, picks again. */
  add(message: DefinitionsMessage) {
    this.byType.set(message.ros_type, message)
    this.notify()
  }

  texts = (rosType: string): DefinitionsMessage | undefined => this.byType.get(rosType)

  /** Name the pick that `rosType` and `hash` need now: the type, the hash, and the sources and flag of the type's texts. */
  keyOf = (rosType: string, hash: string | null): string => {
    const texts = this.byType.get(rosType)
    const others = (texts?.others ?? []).map((other) => other.source).join('|')
    return `${rosType}|${hash}|${texts === undefined ? '' : `${texts.source}|${texts.announced === true}|${others}`}`
  }

  /** Pick a type's definition from the server's candidates in order, then the bundle, checked against `hash`; one promise per key. */
  pick(rosType: string, hash: string | null): Promise<Choice> {
    const key = this.keyOf(rosType, hash)
    let running = this.picks.get(key)
    if (running === undefined) {
      running = this.choose(rosType, hash)
      this.picks.set(key, running)
      void running.then((choice) => this.settle(key, choice))
    }
    return running
  }

  /** Give the settled pick for `rosType` and `hash` under the texts held now, or null while it runs or before it starts. */
  choice = (rosType: string, hash: string | null): Choice | null => this.chosen.get(this.keyOf(rosType, hash)) ?? null

  /** Start the pick a sample needs, and decode the sample with it now or once it settles. */
  prepare(sample: Decodable) {
    const { ros_type: rosType, type_hash: hash } = sample.header
    const choice = this.choice(rosType, hash)
    if (choice !== null) {
      this.decode(sample, choice)
      return
    }
    this.waiting.set(this.keyOf(rosType, hash), sample)
    void this.pick(rosType, hash)
  }

  /** Give a sample decoded with its type's settled pick, or null while that pick runs, found nothing, or was not prepared. */
  decoded = (sample: Decodable): Decoded | null => {
    const definitions = this.choice(sample.header.ros_type, sample.header.type_hash)?.pick.definitions
    const done = this.decodes.get(sample)
    return definitions && done?.definitions === definitions ? done.decoded : null
  }

  private async choose(rosType: string, hash: string | null): Promise<Choice> {
    const texts = this.byType.get(rosType)
    const served: { definitions: Definitions; source: string | null }[] = [] // the server's candidates, in order
    for (const { source, texts: found } of texts ? [texts, ...(texts.others ?? [])] : []) {
      const definitions = Object.keys(found).length > 0 ? definitionsFromTexts(rosType, found) : null
      if (definitions) served.push({ definitions, source })
    }
    const bundled = await this.bundle(rosType)
    const pick = await pickDefinition(hash, [...served.map((s) => s.definitions), ...(bundled ? [bundled] : [])])
    const index = served.findIndex((s) => s.definitions === pick.definitions)
    const fromServer = pick.definitions !== null && index >= 0
    return {
      pick, fromServer, source: fromServer ? served[index].source : (texts?.source ?? null),
      announced: index === 0 && texts?.announced === true,
    }
  }

  private settle(key: string, choice: Choice) {
    this.chosen.set(key, choice)
    const sample = this.waiting.get(key)
    if (sample !== undefined) {
      this.waiting.delete(key)
      this.decode(sample, choice)
    }
    this.notify()
  }

  private decode(sample: Decodable, choice: Choice) {
    const definitions = choice.pick.definitions
    if (definitions === null || this.decodes.get(sample)?.definitions === definitions) return
    this.decodes.set(sample, { definitions, decoded: decodeSample(definitions, sample.bytes) })
  }
}
