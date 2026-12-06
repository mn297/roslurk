/**
 * The call block under a service's type trees in a node's inspect panel: the request as JSON text, a Call button, a
 * Reset button that puts the default request back, and the last result, the response decoded as a topic's message is.
 *
 * The page encodes the request and decodes the response; serve only passes the bytes on. A call goes out only when
 * the button is pressed, once per press.
 */
import { useEffect, useMemo, useSyncExternalStore } from 'react'
import { callOff, type CallResult } from './calls'
import { checkText, definitionsFromTexts } from './decode'
import { encodeMessage, prototype } from './encode'
import { MessageText } from './MessageBlock'
import { Block } from './PanelBlock'
import type { Settings } from './settings'
import { useStores } from './useSession'
import { CALL_MAX, type Reply } from './wire'

/** Show a reply: its error, or the response decoded with the `TYPE_Response` pick, how long it took and whose it may be. */
function ReplyView({ reply, clients, settings }: { reply: Reply; clients: string[]; settings: Settings }) {
  const { definitions } = useStores()
  const { ros_type: type, type_hash: hash, error, matched, seconds, size } = reply.header
  const key = useSyncExternalStore(definitions.subscribe, () => definitions.keyOf(type, hash))
  const choice = useSyncExternalStore(definitions.subscribe, () => definitions.choice(type, hash))
  // A reply that came while another of its type waited for the pick is decoded once the pick has settled.
  useEffect(() => {
    if (error === null) definitions.prepare(reply)
  }, [definitions, reply, error, key, choice])
  const decoded = useSyncExternalStore(definitions.subscribe, () => definitions.decoded(reply))
  if (error !== null) return <div className="roslurk-warn">{error}</div>
  let failed: string | null = null
  if (choice?.pick.definitions === null) failed = checkText(choice.pick, type, false)
  else if (decoded !== null && !decoded.ok) failed = decoded.error
  return (
    <>
      {failed !== null && <div className="roslurk-warn">the response does not decode: {failed} ({size} bytes)</div>}
      {failed === null && decoded === null && <div className="roslurk-muted">checking the definition</div>}
      {decoded?.ok && <MessageText value={decoded.value} settings={settings} />}
      <div className="roslurk-muted">reply in {Math.round(seconds * 1000)} ms</div>
      {!matched && <div className="roslurk-warn">first reply after the request; a Fast DDS reply names no caller</div>}
      {!matched && clients.length > 0 && <div className="roslurk-muted">other clients: {clients.join(', ')}</div>}
    </>
  )
}

function ResultView({ result, clients, settings }: { result: CallResult; clients: string[]; settings: Settings }) {
  if ('failed' in result) return <div className="roslurk-warn">{result.failed}</div>
  return <ReplyView reply={result.reply} clients={clients} settings={settings} />
}

type CallProps = { service: string; rosType: string; clients: string[]; settings: Settings }

/**
 * Show a service's request as JSON text that starts as its prototype, a Call button that encodes and sends it, and the
 * last result; the button is off, with the reason beside it, while no call can go.
 */
export function CallBlock({ service, rosType, clients, settings }: CallProps) {
  const { calls, call, definitions, timeline } = useStores()
  const entry = useSyncExternalStore(calls.subscribe, () => calls.entry(service))
  const live = useSyncExternalStore(calls.subscribe, calls.isLive)
  const past = useSyncExternalStore(timeline.subscribe, () => timeline.past() !== null || timeline.recording() !== null)
  const requestType = `${rosType}_Request`
  const texts = useSyncExternalStore(definitions.subscribe, () => definitions.texts(requestType)?.texts)
  // Only the server's texts write a request: the bundled set may hold another version of the type than the server's.
  const request = useMemo(
    () => (texts !== undefined && Object.keys(texts).length > 0 ? definitionsFromTexts(requestType, texts) : null),
    [texts, requestType],
  )
  const start = useMemo(() => (request === null ? '' : JSON.stringify(prototype(request, requestType), null, 2)), [request, requestType])
  const text = entry.text ?? start
  const calling = entry.waiting !== null
  const off = calling ? null : callOff({ past, live, request: request !== null, text })

  const press = () => {
    if (request === null) return
    let bytes: Uint8Array
    try {
      bytes = encodeMessage(request, requestType, JSON.parse(text))
    } catch (error) {
      calls.fail(service, error instanceof Error ? error.message : String(error))
      return
    }
    // serve ignores a larger request and would never reply, so the page refuses it here.
    if (bytes.length > CALL_MAX) calls.fail(service, `the request is ${bytes.length} bytes; a call takes at most ${CALL_MAX}`)
    else call(service, rosType, bytes)
  }

  return (
    <Block name="call" wide>
      <div data-testid="call" data-service={service} className="roslurk-call">
        <textarea
          data-testid="call-request"
          className="roslurk-call-request"
          aria-label={`request of ${service}`}
          spellCheck={false}
          rows={Math.min(12, Math.max(2, text.split('\n').length))}
          value={text}
          onChange={(event) => calls.setText(service, event.target.value)}
        />
        <div className="roslurk-call-bar">
          <button type="button" className="roslurk-button" data-testid="call-send" disabled={calling || off !== null} onClick={press}>
            {calling ? 'Calling...' : 'Call'}
          </button>
          <button type="button" className="roslurk-button" data-testid="call-reset" disabled={request === null || text === start} onClick={() => calls.setText(service, start)}>
            Reset
          </button>
          {off !== null && <span className="roslurk-muted" data-testid="call-off">{off}</span>}
        </div>
        <div data-testid="call-result" className="roslurk-call-result">
          {entry.result !== null && <ResultView result={entry.result} clients={clients} settings={settings} />}
        </div>
      </div>
    </Block>
  )
}
