/**
 * The inspect panel's live message: the newest sample of the selected topic, decoded with the definition its type and
 * hash pick, or its bytes in hex.
 *
 * The block reads the topic's samples through a decoding subscription, so the definition store decodes each sample
 * before the block draws it; the pick and its hash check are shared with the type block.
 */
import { Fragment, useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { checkText } from './decode'
import { hexLines, lineParts, messageJson, messageLines } from './messageView'
import { Block } from './PanelBlock'
import type { Settings } from './settings'
import { patchHook } from './testHook'
import { useStores } from './useSession'
import type { Sample } from './wire'

/**
 * Show the newest sample of the selected topic, decoded with the first definition whose hash matches, with its count,
 * the check word and a pause button; with no definition, its bytes in hex.
 */
export function MessageBlock({ topic, rosType, settings }: { topic: string; rosType: string; settings: Settings }) {
  const { samples, definitions } = useStores()
  const subscribe = useCallback((listener: () => void) => samples.subscribeDecoded(topic, listener), [samples, topic])
  const newest = useSyncExternalStore(subscribe, () => samples.latest(topic))
  const [held, setHeld] = useState<Sample | null>(null)
  const shown = held ?? newest
  const type = shown?.header.ros_type ?? rosType
  const hash = shown?.header.type_hash ?? null
  const key = useSyncExternalStore(definitions.subscribe, () => definitions.keyOf(type, hash))
  // A sample shown at mount, a held one, or one whose type got new texts still needs its pick and its decode.
  useEffect(() => {
    if (shown !== undefined) definitions.prepare(shown)
  }, [definitions, shown, key])
  const choice = useSyncExternalStore(definitions.subscribe, () => (shown === undefined ? null : definitions.choice(type, hash)))
  const pick = choice?.pick ?? null
  const decoded = useSyncExternalStore(definitions.subscribe, () => (shown === undefined ? null : definitions.decoded(shown)))
  const stamped = useRef(false)
  useEffect(() => {
    if (decoded?.ok && !stamped.current) {
      stamped.current = true
      patchHook({ decodedAt: performance.now() })
    }
  }, [decoded])

  let lines: string[]
  if (!shown) lines = []
  else if (decoded?.ok) lines = settings.msgView === 'tree' ? messageLines(decoded.value, settings) : messageJson(decoded.value, settings).split('\n')
  else lines = hexLines(shown.bytes)
  let check = 'checking the definition'
  if (pick !== null) check = decoded && !decoded.ok ? `decode failed: ${decoded.error}` : checkText(pick, type, choice!.announced)
  return (
    <Block name="message" wide>
      <div data-testid="message" className="roslurk-message">
        <div className="roslurk-message-head">
          {newest ? <span>received {newest.header.received}</span> : <span className="roslurk-muted">waiting for a message</span>}
          {shown && <span className={pick?.definitions === null ? 'roslurk-warn' : 'roslurk-muted'} data-testid="check">{check}</span>}
          <button type="button" className="roslurk-button" data-testid="pause" onClick={() => setHeld(held ? null : (newest ?? null))}>
            {held ? 'resume' : 'pause'}
          </button>
        </div>
        {lines.length > 0 && (
          <pre className="roslurk-message-body">
            {shown && decoded?.ok
              ? lines.map((line, i) => {
                  const [name, value] = lineParts(line, settings.msgView === 'json')
                  return <Fragment key={i}>{i > 0 && '\n'}<span className="roslurk-message-name">{name}</span>{value}</Fragment>
                })
              : lines.join('\n')}
          </pre>
        )}
      </div>
    </Block>
  )
}
