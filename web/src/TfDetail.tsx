/**
 * Draw the inspect panel of a selected TF row: the transform's lines, who is responsible for it, a note per finding on
 * it, and what the wire cannot say about its readers.
 *
 * `tfDetail` writes every text; each name in the chains is a button that selects its card or topic, as the inspect
 * panel's entries do. Before the first `tf` message, and when the row left the tree, the panel says so in one line.
 */
import { useMemo, useSyncExternalStore } from 'react'
import { linkId, nodeCardId } from './ids'
import { tfDetail } from './tf'
import { useStores } from './useSession'
import type { Snapshot } from './wire'

type Props = { id: string; snapshot: Snapshot; infra: boolean; onSelect: (id: string) => void; onClose: () => void }

/** Draw one name as a button that selects `target` and sets the hover while the pointer is on it. */
function Name({ target, text, onSelect }: { target: string; text: string; onSelect: (id: string) => void }) {
  const { lights } = useStores()
  return (
    <button type="button" className="roslurk-tf-link" data-select={target} onClick={() => {
      lights.hover(null)
      onSelect(target)
    }} onMouseEnter={() => lights.hover(target)} onMouseLeave={() => lights.hover(null)}>
      {text}
    </button>
  )
}

/** Show the selected TF row's detail, with a close button that clears the selection. */
export function TfDetail({ id, snapshot, infra, onSelect, onClose }: Props) {
  const { tf } = useStores()
  const message = useSyncExternalStore(tf.subscribe, tf.latest)
  const detail = useMemo(() => (message === null ? null : tfDetail(message, id, { snapshot, infra })), [message, id, snapshot, infra])
  return (
    <section className="roslurk-panel roslurk-inspect roslurk-tf-detail" data-testid="tf-detail" aria-label="Inspect">
      <header className="roslurk-panel-head">
        <strong>Inspect</strong>
        <button type="button" className="roslurk-button" data-testid="close-inspect" onClick={onClose}>close</button>
      </header>
      {detail === null ? (
        <p className="roslurk-muted">{message === null ? 'waiting for /tf' : 'this transform is no longer in the tree'}</p>
      ) : (
        <>
          <div className="roslurk-tf-title" data-testid="tf-title">{detail.title}</div>
          <dl className="roslurk-tf-lines">
            {detail.lines.map(([key, value]) => (
              <div key={key} data-line={key}><dt>{key}</dt><dd>{value}</dd></div>
            ))}
          </dl>
          {detail.chains.length > 0 && (
            <div className="roslurk-tf-who" data-testid="tf-who">
              <div className="roslurk-fact-key">Who is responsible</div>
              {detail.chains.map((chain) => (
                <div key={chain.writer} className="roslurk-tf-chain" data-writer={chain.writer}>
                  {chain.inputs.map((input) => (
                    <div key={input.topic} className="roslurk-tf-input">
                      <Name target={linkId('topic', input.topic)} text={input.topic} onSelect={onSelect} />
                      {'  from '}
                      {input.from.length === 0 ? '—' : input.from.map((node, i) => (
                        <span key={node}>{i > 0 && ', '}<Name target={nodeCardId(node)} text={node} onSelect={onSelect} /></span>
                      ))}
                    </div>
                  ))}
                  <div className="roslurk-tf-writer">
                    {'↓ '}<Name target={nodeCardId(chain.writer)} text={chain.writer} onSelect={onSelect} />
                    {chain.process !== null && <span>{`  (process ${chain.process})`}</span>}
                  </div>
                  <div className="roslurk-tf-writes">
                    {'↓ '}<Name target={linkId('topic', chain.topic)} text={chain.transform} onSelect={onSelect} />
                  </div>
                </div>
              ))}
            </div>
          )}
          {detail.notes.map((note) => (
            <p key={note.check} className={`roslurk-tf-note roslurk-tf-${note.severity}`} data-testid="tf-note" data-check={note.check}>
              {note.text}
            </p>
          ))}
          <p className="roslurk-muted roslurk-tf-readers" data-testid="tf-readers">{detail.readers}</p>
        </>
      )}
    </section>
  )
}
