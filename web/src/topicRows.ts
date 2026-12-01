/**
 * Order the topic table's rows: the view's topic list sorted by name, type, link state, or most writers or readers.
 *
 * Nothing here imports React, React Flow or elkjs.
 */
import type { CardView, TopicEntry } from './cards'
import type { Settings } from './settings'
import { compare } from './text'

const STATE_RANK = { linked: 0, bus: 1, loose: 2 }

/** Order the topic list for the table: by name, by type, by state, or with the most writers or readers first; ties by name. */
export function tableRows(view: CardView, sort: Settings['tableSort']): TopicEntry[] {
  const typeText = (t: TopicEntry) => t.types.join(', ')
  const order: Record<Settings['tableSort'], (a: TopicEntry, b: TopicEntry) => number> = {
    name: () => 0,
    type: (a, b) => compare(typeText(a), typeText(b)),
    state: (a, b) => STATE_RANK[a.state] - STATE_RANK[b.state],
    writers: (a, b) => b.writers.length - a.writers.length,
    readers: (a, b) => b.readers.length - a.readers.length,
  }
  // Array sort is stable, so equal keys keep the name order of view.topics.
  return [...view.topics].sort(order[sort])
}
