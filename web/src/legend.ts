/**
 * List the legend's entries: one per mark the card view draws, in the legend's order.
 *
 * Nothing here imports React, React Flow or elkjs.
 */
import { isDashed, isDotted, type CardView, type Row } from './cards'
import { parseId } from './ids'
import type { Settings } from './settings'

export type LegendMark =
  | 'colour' | 'linked' | 'loose' | 'bus' | 'BE' | 'TL' | 'ACT' | 'SRV' | 'Hz' | 'solid' | 'dashed' | 'dotted' | 'relative' | 'frame' | 'box'
  | 'quiet'
export type LegendEntry = { mark: LegendMark; text: string; colour: number | null }

/** List one legend entry for each mark the view draws, in the legend's order, and none for a mark it does not draw. */
export function legendEntries(view: CardView, settings: Settings): LegendEntry[] {
  const rows = view.cards.flatMap((card) => card.rows)
  const tags = new Set([...rows.flatMap((row) => row.tags), ...view.lines.flatMap((l) => l.links.flatMap((link) => link.tags))])
  const has = (state: Row['state']) => rows.some((row) => row.state === state)
  const processFrames = [...view.frames, ...view.boxes].some((f) => parseId(f.id).kind === 'process-frame')
  const namespaceFrames = [...view.frames, ...view.boxes].some((f) => parseId(f.id).kind === 'namespace-frame')
  const frameText = settings.showProcess ? 'one OS process with its PID' : 'one OS process'
  const candidates: [boolean, LegendMark, string][] = [
    [has('linked'), 'linked', 'a linked topic: it has a line'],
    [has('loose'), 'loose', 'a loose topic: no reader, or no writer'],
    [has('bus'), 'bus', 'a bus topic, such as /rosout: on many nodes, drawn with no line'],
    [tags.has('BE'), 'BE', 'best effort: a message may be dropped'],
    [tags.has('TL'), 'TL', 'transient local: a late reader gets the last messages'],
    [tags.has('ACT'), 'ACT', 'an action'],
    [tags.has('SRV'), 'SRV', 'a service'],
    [rows.some((row) => row.rate), 'Hz', 'messages per second roslurk receives; best effort, so it may read low on a lossy network'],
    [view.lines.some((l) => !isDashed(l) && !isDotted(l)), 'solid', 'a topic, from writer to reader'],
    [view.lines.some(isDashed), 'dashed', 'an action, from client to server'],
    [view.lines.some(isDotted), 'dotted', 'a service, from client to server'],
    [rows.some((row) => row.label.startsWith('~/')), 'relative', 'a topic under the node\'s own name'],
    [view.frames.length > 0, 'frame', processFrames ? frameText : 'one namespace'],
    [view.boxes.length > 0, 'box', `a folded frame: ${namespaceFrames && !processFrames ? 'one namespace' : 'one OS process'}`],
    [view.quiet.length > 0, 'quiet', 'nodes with nothing to show'],
  ]
  return [
    ...view.swatches.map((s): LegendEntry => ({ mark: 'colour', text: s.key, colour: s.colour })),
    ...candidates.filter(([shown]) => shown).map(([, mark, text]): LegendEntry => ({ mark, text, colour: null })),
  ]
}
