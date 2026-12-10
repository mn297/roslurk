/**
 * One graph page's live session with the roslurk server: the socket, the stores it feeds, and what the page asks for.
 *
 * `GraphSession` opens the socket on `start`, keeps the connection state, the newest snapshot and the server's refusal
 * as one value, and passes each rates, doctor, definitions, sample, reply, history, changes and stale message to its
 * store. It sends the asked topic at once and the topics in the canvas window 500 ms after the window settles, and both
 * again after each reopen. It sends a `call` only when a call block's button asks, never again on a reopen. It imports
 * no React and touches no DOM: the page passes the WebSocket class and the test hook's writer.
 */
import type { CardLayout, Rect } from './cardLayout'
import { CallStore } from './calls'
import type { CardView } from './cards'
import { connect, type Connection, type ConnectionState, type SocketLike } from './connection'
import { DefinitionStore } from './definitionStore'
import { DoctorStore } from './doctor'
import { Emitter } from './emitter'
import { RateStore } from './rates'
import { PageRequests } from './requests'
import { SampleStore } from './samples'
import type { Settings } from './settings'
import type { RoslurkHook } from './testHook'
import { lostText } from './timeline'
import { TfStore } from './tfStore'
import { TimelineStore } from './timelineStore'
import { visibleTopics } from './watch'
import { callText, isDoctor, isSnapshot, type DoctorMessage, type Refused, type Snapshot } from './wire'

/** What the page draws its body from: the connection state, the newest snapshot, and the refusal while one holds. */
export type SessionView = { state: ConnectionState; snapshot: Snapshot | null; refused: Refused | null }

/** The part of a `fetch` answer the session reads. */
export type Answer = { ok: boolean; status: number; json: () => Promise<unknown> }

export type SessionOptions = {
  socket?: new (url: string) => SocketLike // the WebSocket class; the tests pass a fake
  hook?: (patch: Partial<RoslurkHook>) => void // writes `window.__roslurk` in the page; nothing in the tests
  fetch?: (url: string) => Promise<Answer> // reads a kept snapshot and its findings; the browser's `fetch` by default
}

/** The canvas window in flow coordinates, with the view and layout drawn in it. */
type DrawnWindow = { window: Rect; view: CardView; layout: CardLayout }

/** Keep one page's socket, stores and requests, and tell each subscriber when the state, snapshot or refusal changes. */
export class GraphSession extends Emitter {
  readonly rates = new RateStore()
  readonly definitions = new DefinitionStore()
  readonly samples = new SampleStore(this.definitions)
  readonly doctor = new DoctorStore(this.rates)
  readonly timeline = new TimelineStore()
  readonly calls = new CallStore()
  readonly tf = new TfStore()
  private current: SessionView = { state: 'connecting', snapshot: null, refused: null }
  private connection: Connection | null = null
  private readonly requests: PageRequests
  private readonly hook: (patch: Partial<RoslurkHook>) => void
  private drawn: DrawnWindow | null = null
  private watching = false
  private density: Settings['density'] = 'normal'
  private pastRequest = 0 // counts the past views asked for, so an answer to an older one is dropped
  private asked: string | null = null // the topic the page asks to tap, kept through a past view
  private liveDoctor: DoctorMessage | null = null // the newest doctor message, shown again on the return to live
  private tfOpen = false // the page shows its TF tab

  constructor(private readonly url: string, private readonly options: SessionOptions = {}) {
    super()
    this.hook = options.hook ?? (() => {})
    this.requests = new PageRequests((text) => this.connection?.send(text))
    this.doctor.subscribe(() => {
      const shown = this.doctor.view()
      if (shown === null) return
      this.hook({
        doctor: {
          messages: this.doctor.messages, findings: shown.findings.map((f) => `${f.check} ${f.subject}`), counts: { ...shown.counts },
          marks: shown.marks.size,
        },
      })
    })
  }

  /** Give the state, snapshot and refusal now; the same object until one of them changes. */
  view = (): SessionView => this.current

  /** Give the newest doctor message, or null before the first. */
  doctorMessage = (): DoctorMessage | null => this.doctor.latest()

  /** Open the socket, which reconnects 2 s after each close until `stop` or a refusal. */
  start() {
    if (this.connection !== null) return
    const onState = (state: ConnectionState) => {
      this.update({ state })
      this.calls.setLive(state === 'live')
      const past = this.timeline.past()
      if (state !== 'live' && past !== null) this.lose(past.time) // the history ends with its socket's hub
    }
    this.connection = connect(this.url, (snapshot) => this.update({ snapshot, refused: null }), onState,
      this.options.socket ?? WebSocket, {
        onRefused: (refused) => this.update({ refused }),
        onRates: (message) => {
          if (this.timeline.past() !== null) return // a past view shows no rate
          this.rates.set(message)
          this.hook({ subscribed: message.subscribed })
        },
        onDoctor: (message) => {
          this.liveDoctor = message
          if (this.timeline.past() === null) this.doctor.set(message)
        },
        onDefinitions: (message) => this.definitions.add(message),
        onReply: (reply) => this.calls.reply(reply),
        onSample: (sample) => {
          if (this.timeline.past() !== null) return // a past view shows no live message
          this.samples.addSample(sample)
          this.hook({ samples: this.samples.count })
        },
        onHistory: (message) => this.timeline.setHistory(message),
        onChanges: (message) => this.timeline.addChanges(message),
        onStale: (message) => this.timeline.setStale(message),
        onRecording: (message) => this.timeline.setRecording(message),
        onTf: (message) => {
          if (!this.tfOpen) return
          this.tf.set(message, this.current.snapshot)
          this.doctor.setTf(message.findings)
        },
        onOpen: () => {
          this.timeline.opened()
          this.requests.resend() // a reconnect restores what the page asks for
        },
      })
  }

  /**
   * Show the graph of the kept entry `seq` in place of the live one: read its snapshot and its findings from serve.
   *
   * Meanwhile the page names no topic, so serve closes its taps; the rates and the live message go, and the doctor
   * store shows the past findings with no `silent` check. A snapshot serve no longer holds returns to live, once.
   */
  async showPast(seq: number): Promise<void> {
    const entry = this.timeline.entries().find((e) => e.seq === seq)
    if (entry === undefined) return
    const request = ++this.pastRequest
    this.requests.hold(true)
    const [snapshot, doctor] = await Promise.all([this.read('snapshot', seq), this.read('doctor', seq)])
    if (request !== this.pastRequest) return // a later past view or the live view came first
    if (!isSnapshot(snapshot)) {
      this.lose(entry.time)
      return
    }
    this.rates.clear()
    this.samples.keep(null)
    if (isDoctor(doctor)) this.doctor.set(doctor)
    this.timeline.setPast({ seq, time: entry.time, snapshot, doctor: isDoctor(doctor) ? doctor : null })
  }

  /** Return to the live graph, its findings and its taps, and name the page's topics again. */
  showLive() {
    this.pastRequest += 1
    this.requests.hold(false)
    if (this.timeline.past() === null) return
    this.samples.keep(this.asked)
    if (this.liveDoctor !== null) this.doctor.set(this.liveDoctor)
    this.timeline.setPast(null)
  }

  /** Return to the live view and say once that the history no longer holds the entry of `time`. */
  private lose(time: number) {
    this.showLive()
    this.timeline.setPast(null, lostText(time))
  }

  /** Read `GET /api/KIND?seq=N` of this page's address; null for an answer that is not OK or a failed request. */
  private async read(kind: 'snapshot' | 'doctor', seq: number): Promise<unknown> {
    const url = new URL(this.url)
    url.protocol = url.protocol === 'wss:' ? 'https:' : 'http:'
    url.pathname = `/api/${kind}`
    url.searchParams.set('seq', String(seq))
    try {
      const answer = await (this.options.fetch ?? fetch)(url.toString())
      return answer.ok ? await answer.json() : null
    } catch {
      return null
    }
  }

  /** Close the socket for good and clear the timers of the requests and the doctor store. */
  stop() {
    this.requests.stop()
    this.doctor.stop()
    this.connection?.()
    this.connection = null
  }

  /** Ask the server to tap `topic` for the inspect panel, or none; the samples of any other topic go. */
  ask(topic: string | null) {
    this.asked = topic
    this.samples.keep(this.timeline.past() === null ? topic : null)
    this.requests.ask(topic)
  }

  /** Say whether the page shows its TF tab: serve taps the TF topics and sends `tf` while it does; closing forgets the last and its findings. */
  setTfView(open: boolean) {
    this.tfOpen = open
    if (!open) {
      this.tf.set(null)
      this.doctor.setTf([])
    }
    this.requests.tfView(open)
  }

  /** Ask the server for the definitions of the parts of a service or action type. */
  define = (rosType: string) => this.requests.define(rosType)

  /** Send one `call` of `service` with the next id; its reply goes to the call store. */
  call = (service: string, rosType: string, bytes: Uint8Array) => {
    const id = this.calls.start(service)
    this.connection?.send(callText(id, service, rosType, bytes))
  }

  /** Name the topics in the canvas window from now on, after each drawing, pan and zoom. */
  setWindow(window: Rect, view: CardView, layout: CardLayout) {
    this.drawn = { window, view, layout }
    this.sendWatch()
  }

  /** Name the window's topics only while a row or the table shows rates; `density` places the rows. */
  setWatch(watching: boolean, density: Settings['density']) {
    this.watching = watching
    this.density = density
    this.sendWatch()
  }

  private sendWatch() {
    const drawn = this.drawn
    const snapshot = this.current.snapshot
    const topics = this.watching && drawn !== null && snapshot !== null
      ? visibleTopics(drawn.view, drawn.layout, drawn.window, snapshot, this.density)
      : []
    this.requests.watch(topics)
  }

  private update(patch: Partial<SessionView>) {
    this.current = { ...this.current, ...patch }
    this.notify()
  }
}
