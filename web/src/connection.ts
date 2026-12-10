/** Keep one WebSocket to the roslurk server open, reconnecting 2 s after each close until the server refuses it. */
import {
  isChangesMessage, isDefinitions, isDoctor, isHistory, isRates, isRecording, isRefused, isSnapshot, isStale, isTf, parseReplyFrame,
  parseSampleFrame, type ChangesMessage, type DefinitionsMessage, type DoctorMessage, type HistoryMessage, type Rates,
  type RecordingMessage, type Refused, type Reply, type Sample,
  type Snapshot, type StaleMessage, type TfMessage,
} from './wire'

/**
 * `refused`: the server closed the socket for good with a reason other than `busy`, so the page stops reconnecting.
 * `waiting`: another page holds this address's domain; the page retries every 2 s until a snapshot arrives.
 */
export type ConnectionState = 'connecting' | 'live' | 'disconnected' | 'refused' | 'waiting'

/** The part of the browser WebSocket that `connect` uses, so tests can pass a fake. */
export type SocketLike = {
  onopen: ((event: any) => void) | null
  onmessage: ((event: any) => void) | null
  onclose: ((event: any) => void) | null
  close(): void
  binaryType?: string
  send?(text: string): void
}

/** What the page does with the inspect and doctor messages, and on each open of the socket. */
export type MoreHandlers = {
  onRates?: (rates: Rates) => void
  onDefinitions?: (definitions: DefinitionsMessage) => void
  onSample?: (sample: Sample) => void
  onReply?: (reply: Reply) => void
  onDoctor?: (doctor: DoctorMessage) => void
  onHistory?: (history: HistoryMessage) => void
  onChanges?: (changes: ChangesMessage) => void
  onStale?: (stale: StaleMessage) => void
  onRecording?: (recording: RecordingMessage) => void
  onTf?: (tf: TfMessage) => void
  onOpen?: () => void
  /** The server's reason for closing this socket; after any reason but `busy`, the socket does not reopen. */
  onRefused?: (refused: Refused) => void
}

/** The stop function of a connection, with `send`, which drops the text while the socket is not open. */
export type Connection = (() => void) & { send: (text: string) => void }

export const RECONNECT_MS = 2000

/**
 * Report `live` on each open and `disconnected` on each close; pass each valid message on. Returns a stop function.
 *
 * A text frame goes to the snapshot, rates, definitions, doctor, history, changes, stale or refused guard; a binary frame
 * is one sample or the reply to one call.
 */
export function connect(
  url: string,
  onSnapshot: (snapshot: Snapshot) => void,
  onState: (state: ConnectionState) => void,
  WebSocketImpl: new (url: string) => SocketLike = WebSocket,
  more: MoreHandlers = {},
): Connection {
  let socket: SocketLike
  let timer: ReturnType<typeof setTimeout> | undefined
  let stopped = false
  let isOpen = false
  let refused = false // the server refused this address for good: reopening would get the same answer
  let waiting = false // the server answered `busy`: an open socket is not live until a snapshot comes
  const open = () => {
    socket = new WebSocketImpl(url)
    socket.binaryType = 'arraybuffer'
    socket.onopen = () => {
      isOpen = true
      if (!waiting) onState('live')
      more.onOpen?.()
    }
    socket.onmessage = (event) => {
      if (event.data instanceof ArrayBuffer) {
        const sample = parseSampleFrame(event.data)
        if (sample !== null) more.onSample?.(sample)
        else {
          const reply = parseReplyFrame(event.data)
          if (reply !== null) more.onReply?.(reply)
        }
        return
      }
      let value: unknown
      try {
        value = JSON.parse(String(event.data))
      } catch {
        return // Not JSON: ignore it and keep the connection.
      }
      if (isSnapshot(value)) {
        if (waiting) {
          waiting = false
          onState('live')
        }
        onSnapshot(value)
      }
      else if (isRates(value)) more.onRates?.(value)
      else if (isDefinitions(value)) more.onDefinitions?.(value)
      else if (isDoctor(value)) more.onDoctor?.(value)
      else if (isHistory(value)) more.onHistory?.(value)
      else if (isChangesMessage(value)) more.onChanges?.(value)
      else if (isStale(value)) more.onStale?.(value)
      else if (isRecording(value)) more.onRecording?.(value)
      else if (isTf(value)) more.onTf?.(value)
      else if (isRefused(value)) {
        refused = value.reason !== 'busy'
        if (!refused && !waiting) {
          waiting = true
          onState('waiting')
        }
        more.onRefused?.(value)
      }
    }
    socket.onclose = () => {
      isOpen = false
      if (stopped) return
      if (refused) {
        onState('refused')
        return
      }
      if (!waiting) onState('disconnected')
      timer = setTimeout(open, RECONNECT_MS)
    }
  }
  open()
  const stop = () => {
    stopped = true
    clearTimeout(timer)
    socket.close()
  }
  return Object.assign(stop, { send: (text: string) => (isOpen ? socket.send?.(text) : undefined) })
}
