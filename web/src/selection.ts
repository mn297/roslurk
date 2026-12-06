/**
 * Name the card page's selection for the status bar: the label and the detail of a card, box, row, line or table row.
 *
 * Nothing here imports React, React Flow or elkjs, so the rule runs in Node tests.
 */
import type { CardView } from './cards'
import { parseId, type LinkKind } from './ids'
import type { Snapshot } from './wire'

/**
 * Name a card-page selection for the status bar, or return null when the view no longer holds it.
 *
 * A card or a box reads as its title. A row or a port line reads as its topic, action or service with its types from the
 * snapshot, joined by `, `. A pair line reads as its two ends and the count of links it carries. A link id, the
 * selection of a table row, reads as its full name and its types.
 */
export function cardSelectionText(view: CardView, snapshot: Snapshot, selected: string): { label: string; detail: string } | null {
  const parts = parseId(selected)
  if (parts.kind === 'link') {
    const entry = view.topics.find((t) => t.id === selected)
    return entry === undefined ? null : { label: entry.name, detail: entry.types.join(', ') }
  }
  const element = (id: string) => view.cards.find((c) => c.id === id) ?? view.boxes.find((b) => b.id === id)
  const typesOf = (name: string, kind: LinkKind | null) => {
    const named = (list: { name: string; types: string[] }[], own: LinkKind) => (kind === null || kind === own ? list.find((item) => item.name === name) : undefined)
    return (named(snapshot.topics, 'topic') ?? named(snapshot.actions, 'action') ?? named(snapshot.services, 'service'))?.types.join(', ') ?? ''
  }
  const picked = element(selected)
  if (picked !== undefined) return { label: picked.title, detail: '' }
  const line = view.lines.find((l) => l.id === selected)
  if (line !== undefined && line.kind === 'pair') {
    const n = line.links.length
    const title = (id: string) => element(id)?.title ?? id
    return { label: `${title(line.source)} to ${title(line.target)}`, detail: `${n} ${n === 1 ? 'link' : 'links'}` }
  }
  if (line !== undefined) return { label: line.links[0].topic, detail: typesOf(line.links[0].topic, line.kind === 'pair' ? null : line.kind) }
  if (parts.kind !== 'row') return null
  const { card: cardId, side, topic } = parts
  const card = view.cards.find((c) => c.id === cardId)
  if (card?.rows.some((row) => row.state !== 'more' && row.side === side && row.topic === topic)) {
    return { label: topic, detail: typesOf(topic, null) }
  }
  return null
}
