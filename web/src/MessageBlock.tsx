/**
 * The inspect panel's live message: the newest sample of the selected topic, decoded with the definition its type and
 * hash pick, or its bytes in hex.
 *
 * The block reads the topic's samples through a decoding subscription, so the definition store decodes each sample
 * before the block draws it; the pick and its hash check are shared with the type block.
 */
import { Fragment, useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { checkText } from './decode'
import { ageText, hexLines, lineParts, messageJson, messageLines } from './messageView'
import { Block } from './PanelBlock'
import { PANELS } from './panels'
import { ResizeHandle } from './ResizeHandle'
import type { Settings } from './settings'
import { patchHook } from './testHook'
import { useStores } from './useSession'
import type { Sample } from './wire'

/**
 * Draw a decoded message as the panel shows one, indented fields or JSON text by `msgView`, each array cut at
 * `arrayCap`, with the field names muted.
 */
export function MessageText({ value, settings }: { value: unknown; settings: Settings }) {
  const json = settings.msgView === 'json'
  const lines = json ? messageJson(value, settings).split('\n') : messageLines(value, settings)
  if (lines.length === 0) return null
  return (
    <pre className="roslurk-message-body">
      {lines.map((line, i) => {
        const [name, rest] = lineParts(line, json)
        return <Fragment key={i}>{i > 0 && '\n'}<span className="roslurk-message-name">{name}</span>{rest}</Fragment>
      })}
    </pre>
  )
}

/**
 * Show the newest sample of the selected topic, decoded with the first definition whose hash matches, with its count,
 * the check word and a pause button; with no definition, its bytes in hex.
 *
 * The text sits in a grey box, as tall as the text up to 420 px until the handle on its bottom border sets its height.
 * The head's `wrap`, on at the start, breaks long lines, and `copy` puts the box's text on the clipboard. The wrap and
 * the height hold until the panel shows another topic.
 */
export function MessageBlock({ topic, rosType, settings }: { topic: string; rosType: string; settings: Settings }) {
  const { samples, definitions } = useStores()
  const subscribe = useCallback((listener: () => void) => samples.subscribeDecoded(topic, listener), [samples, topic])
  const newest = useSyncExternalStore(subscribe, () => samples.latest(topic))
  const [held, setHeld] = useState<Sample | null>(null)
  const [wrap, setWrap] = useState(true)
  const [copied, setCopied] = useState(false)
  const [height, setHeight] = useState<number | null>(null) // px; null fits the text, up to PANELS.message.start
  const box = useRef<HTMLDivElement>(null)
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

  const lines = shown && !decoded?.ok ? hexLines(shown.bytes) : []
  const copy = () => {
    if (box.current === null) return
    // A page served over plain http from another host has no clipboard API: select the text for Ctrl+C instead.
    if (!navigator.clipboard) {
      getSelection()?.selectAllChildren(box.current)
      return
    }
    void navigator.clipboard.writeText(box.current.textContent ?? '').then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1000)
    })
  }
  let check = 'checking the definition'
  if (pick !== null) check = decoded && !decoded.ok ? `decode failed: ${decoded.error}` : checkText(pick, type, choice!.announced)
  return (
    <Block name="message" wide>
      <div data-testid="message" className="roslurk-message" data-wrap={wrap || undefined}>
        <div className="roslurk-message-head">
          {newest ? <span>received {newest.header.received}</span> : <span className="roslurk-muted">waiting for a message</span>}
          {shown && ageText(shown.header.sent, shown.header.seen) && (
            <span className="roslurk-muted" data-testid="age">{ageText(shown.header.sent, shown.header.seen)}</span>
          )}
          {shown && <span className={pick?.definitions === null ? 'roslurk-warn' : 'roslurk-muted'} data-testid="check">{check}</span>}
          <span className="roslurk-message-tools">
            <button type="button" className="roslurk-button" data-testid="wrap" aria-pressed={wrap} onClick={() => setWrap(!wrap)}>wrap</button>
            <button type="button" className="roslurk-button" data-testid="copy" disabled={!shown} onClick={copy}>
              {copied ? 'copied' : 'copy'}
            </button>
            <button type="button" className="roslurk-button" data-testid="reset-size" disabled={height === null} onClick={() => setHeight(null)}>
              reset size
            </button>
            <button type="button" className="roslurk-button" data-testid="pause" onClick={() => setHeld(held ? null : (newest ?? null))}>
              {held ? 'resume' : 'pause'}
            </button>
          </span>
        </div>
        {shown && (
          <>
            <div ref={box} className="roslurk-message-box" style={height === null ? { maxHeight: PANELS.message.start } : { height }}>
              {decoded?.ok && <MessageText value={decoded.value} settings={settings} />}
              {lines.length > 0 && <pre className="roslurk-message-body">{lines.join('\n')}</pre>}
            </div>
            {/* A drag starts from the height the box shows, so a box shorter than its cap follows the pointer at once. */}
            <ResizeHandle side="message" width={height ?? box.current?.offsetHeight ?? PANELS.message.start} onWidth={setHeight} onReset={() => setHeight(null)} />
          </>
        )}
      </div>
    </Block>
  )
}
