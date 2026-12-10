/**
 * Draw `Who writes what` in the side column while the TF tab is shown: each writer node, by name, as a button that
 * selects its card, over a muted line of the transforms it writes; `writer unknown` last.
 */
import { useMemo, useSyncExternalStore, type CSSProperties } from 'react'
import type { CardView } from './cards'
import { nodeCardId } from './ids'
import { writersOf } from './tf'
import { useStores } from './useSession'
import type { Snapshot } from './wire'

type Props = { snapshot: Snapshot; view: CardView | null; onSelect: (id: string) => void }

export function TfWriters({ snapshot, view, onSelect }: Props) {
  const { tf } = useStores()
  const message = useSyncExternalStore(tf.subscribe, tf.latest)
  const writers = useMemo(() => (message === null ? [] : writersOf(message, snapshot)), [message, snapshot])
  const colours = useMemo(() => new Map((view?.cards ?? []).map((card) => [card.id, card.colour])), [view])
  if (message === null || message.state !== 'counting') return null
  return (
    <section className="roslurk-panel roslurk-tf-writers" data-testid="tf-writers" aria-label="Who writes what">
      <header className="roslurk-panel-head"><strong>Who writes what</strong></header>
      <ul>
        {writers.map((entry) => {
          const colour = entry.node === null ? null : colours.get(nodeCardId(entry.node))
          const dot = { background: colour == null ? 'var(--text-muted)' : `var(--k${colour})` } as CSSProperties
          return (
            <li key={entry.node ?? ''} data-writer={entry.node ?? 'unknown'}>
              {entry.node === null ? (
                <span className="roslurk-muted">writer unknown</span>
              ) : (
                <button type="button" className="roslurk-entry" data-select={nodeCardId(entry.node)} onClick={() => onSelect(nodeCardId(entry.node!))}>
                  <span className="roslurk-tf-dot" style={dot} aria-hidden="true" />{entry.node}
                </button>
              )}
              <div className="roslurk-muted roslurk-tf-writes-line">{entry.transforms.join(', ')}</div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
