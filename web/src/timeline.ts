/**
 * The timeline's pure rules: which history entries and stale notes get a mark on the strip, the words of each change,
 * the copy of `changes.folded` that decides which changes a mark leaves out, which entry a click, a step or a time
 * opens, and the texts of a past view.
 *
 * `tests/fixtures/changes_fold.json` holds change lists with the keys Python's `folded` names; W823 checks this copy
 * against it, as F823 checks Python. Nothing here imports React, React Flow or elkjs.
 */
import type { CardView } from './cards'
import { panelFacts, type PanelFacts } from './facts'
import { nodeCardId } from './ids'
import { hasHiddenSegment, isInfraTopic, sourceLabel } from './names'
import { cardSelectionText } from './selection'
import type { Settings } from './settings'
import type { Change, HistoryEntry, RecordingMessage, Snapshot, StaleNote } from './wire'

/** One mark on the strip: an entry with a change the page shows, or a stale note, at its time. */
export type Mark = {
  id: string // `change:<seq>` or `stale:<participant>:<time>`
  kind: 'change' | 'stale'
  time: number // s since 1970
  seq: number | null // the entry's number; null for a stale note
  words: string[] // one line per shown change, or the note's line
}

const pad = (n: number) => String(n).padStart(2, '0')

/** Write a time in seconds since 1970 as the local `HH:MM:SS`. */
export function clockText(time: number): string {
  const at = new Date(time * 1000)
  return `${pad(at.getHours())}:${pad(at.getMinutes())}:${pad(at.getSeconds())}`
}

/** Write a time in seconds since 1970 as the local `HH:MM:SS YYYY-MM-DD`. */
export function clockDateText(time: number): string {
  const at = new Date(time * 1000)
  return `${clockText(time)} ${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`
}

/** The words a stale node's card shows in place of its process line. */
export const STALE_TEXT = 'process ended, still announced'

/** Write the status bar's line in a past view: `not live:`, then the entry's clock time and date. */
export const pastText = (time: number) => `not live: ${clockDateText(time)}`

/** Write the status bar's line on a page of `serve --from FILE`: what was recorded, and since when. */
export const replayText = (recording: RecordingMessage) =>
  `replay: ${recording.address ?? sourceLabel(recording.source)} recorded from ${clockDateText(recording.started)}`

/** Write the line the page says once when the history no longer holds the entry a past view showed. */
export const lostText = (time: number) => `the history no longer holds ${clockText(time)}`

/**
 * Give what the inspect panel shows of a selection in a past view: the facts of the past snapshot when it holds the
 * selected element, else the line `not in the graph at TIME`. The selection itself stays, for the live view.
 */
export function pastSelection(view: CardView, snapshot: Snapshot, selected: string, settings: Settings, time: number):
  { facts: PanelFacts | null; missing: string | null } {
  if (cardSelectionText(view, snapshot, selected) === null) return { facts: null, missing: `not in the graph at ${clockText(time)}` }
  return { facts: panelFacts(view, snapshot, selected, settings), missing: null }
}

const SIGNS: Record<Change['op'], string> = { added: '+', removed: '-', changed: '~' }
const ROLE_WORDS: Record<NonNullable<Change['role']>, string> = { publisher: 'pub', subscriber: 'sub', server: 'server', client: 'client' }

/** Tell whether two lists hold the same texts, each any number of times. */
const sameTexts = (a: readonly string[], b: readonly string[]) => {
  const left = new Set(a)
  const right = new Set(b)
  return left.size === right.size && [...left].every((text) => right.has(text))
}

/**
 * Name the changes that another line implies, as `changes.folded` does.
 *
 * The line of a node that came or went implies its links; the links of a topic, service or action that came or went
 * imply it; the line of a node whose processes changed implies its links that only have more or fewer endpoints.
 */
export function folded(changes: readonly Change[]): Set<Change> {
  const moved = new Set(changes.filter((c) => c.kind === 'node' && c.op !== 'changed').map((c) => c.name))
  const withNewProcesses = new Set(changes.filter((c) => c.kind === 'node' && c.op === 'changed').map((c) => c.name))
  const countAlone = (c: Change) => c.op === 'changed' && c.before.length !== c.after.length && sameTexts(c.before, c.after)
  const implied = (c: Change) => {
    if (c.role === null) return c.kind !== 'node' && c.op !== 'changed'
    return c.node !== null && (moved.has(c.node) || (withNewProcesses.has(c.node) && countAlone(c)))
  }
  return new Set(changes.filter(implied))
}

/** Tell whether the infrastructure rule hides a change: on a hidden name or node, or on a ROS plumbing topic. */
function isInfraChange(c: Change): boolean {
  const name = c.kind === 'topic' ? isInfraTopic(c.name) : hasHiddenSegment(c.name)
  return name || (c.node !== null && hasHiddenSegment(c.node))
}

/**
 * Give the changes of one entry that the strip shows: no service change, since the page draws no service; no change
 * the infrastructure rule hides unless `showInfra`; and none that another shown change implies.
 */
export function shownChanges(changes: readonly Change[], showInfra: boolean): Change[] {
  const kept = changes.filter((c) => c.kind !== 'service' && (showInfra || !isInfraChange(c)))
  const skip = folded(kept)
  return kept.filter((c) => !skip.has(c))
}

function nodeChange(c: Change): string {
  const gone = c.before.filter((id) => !c.after.includes(id))
  const came = c.after.filter((id) => !c.before.includes(id))
  if (gone.length > 0 && came.length > 0) return 'restarted'
  if (came.length > 0) return c.after.length === 2 ? 'second process' : 'process added'
  return 'process gone'
}

/** Write one change as one line: its sign, its kind or role, its name, then its node or what changed. */
export function changeWords(c: Change): string {
  const sign = SIGNS[c.op]
  if (c.role !== null) {
    const head = `${sign} ${ROLE_WORDS[c.role]} ${c.name} ${c.node ?? '?'}`
    if (c.op !== 'changed') return head
    return c.before.length === c.after.length ? `${head} type or QoS` : `${head} ${c.before.length} -> ${c.after.length} endpoints`
  }
  if (c.op !== 'changed') return `${sign} ${c.kind} ${c.name}`
  if (c.kind === 'node') return `${sign} node ${c.name} ${nodeChange(c)}`
  return `${sign} ${c.kind} ${c.name} types: ${c.before.join(', ')} -> ${c.after.join(', ')}`
}

/** Write a stale note as the line its mark shows. */
export const noteWords = (note: StaleNote) => `process ended: ${note.label} (${note.nodes.join(', ') || 'no node'})`

/** Give the newest entry whose time is not after `at`; of two with one time, the newer. Null when none is. */
export function entryAt(entries: readonly HistoryEntry[], at: number): HistoryEntry | null {
  for (let i = entries.length - 1; i >= 0; i--) if (entries[i].time <= at) return entries[i]
  return null
}

/**
 * Give the entry a click on a mark opens: for a change, the entry before it, the graph just before that change; for a
 * stale note, the newest entry at or before the note, the graph when the process ended. Null when there is none.
 */
export function entryBefore(entries: readonly HistoryEntry[], mark: Mark): HistoryEntry | null {
  if (mark.seq === null) return entryAt(entries, mark.time)
  const i = entries.findIndex((e) => e.seq === mark.seq)
  return i > 0 ? entries[i - 1] : null
}

/**
 * Step one entry back or forward from the entry `viewed` shows, or from the live view when it is null.
 *
 * The newest entry is the live graph, so a step back from live gives the entry before it, and a step forward from the
 * newest entry gives `live`. The oldest entry steps back to itself.
 */
export function step(entries: readonly HistoryEntry[], viewed: number | null, direction: -1 | 1): HistoryEntry | 'live' {
  const newest = entries.length - 1
  const i = viewed === null ? newest : entries.findIndex((e) => e.seq === viewed)
  if (i < 0) return 'live'
  const next = Math.max(0, i + direction)
  if (next >= newest && (direction === 1 || viewed === null)) return 'live'
  return entries[next]
}

/**
 * Name the cards of the nodes whose every participant is in `stale`, while `staleMarks` is on. A node with one
 * participant that still runs is not stale; a card of a process with no node is never marked.
 */
export function staleCards(view: CardView, snapshot: Snapshot, stale: ReadonlySet<string>, settings: Settings): Set<string> {
  if (!settings.staleMarks || stale.size === 0) return new Set()
  const ended = new Set(snapshot.nodes
    .filter((n) => n.participants.length > 0 && n.participants.every((p) => stale.has(p)))
    .map((n) => nodeCardId(n.id)))
  return new Set(view.cards.map((card) => card.id).filter((id) => ended.has(id)))
}

/**
 * Name the cards of the nodes that the entry after `seq` touches: a node that came, went or changed its processes,
 * and the node of each link that changed. These are what `pastNext` lights in a past view.
 */
export function nextCards(entries: readonly HistoryEntry[], seq: number): Set<string> {
  const i = entries.findIndex((e) => e.seq === seq)
  const next = i < 0 ? undefined : entries[i + 1]
  const nodes = (next?.changes ?? []).map((c) => (c.kind === 'node' ? c.name : c.node)).filter((n) => n !== null)
  return new Set(nodes.map(nodeCardId))
}

/** Place a time on the strip's axis as a percentage of its width, from `start` at 0 to `end` at 100, clamped. */
export const place = (time: number, start: number, end: number) =>
  end > start ? Math.min(100, Math.max(0, ((time - start) / (end - start)) * 100)) : 100

/**
 * Give the time at the right end of the strip's axis, in s since 1970: on a live page the latest of now, the last
 * mark and the viewed entry; on a replay the latest of the newest entry, the last mark and the viewed entry, since a
 * recording of last week would put every mark on the axis's first pixel. With no entry yet a replay takes the live rule.
 */
export function axisEnd(now: number, newest: number | null, shown: readonly Mark[], viewed: number | null, replay: boolean): number {
  const latest = Math.max(newest ?? -Infinity, shown.at(-1)?.time ?? -Infinity, viewed ?? -Infinity)
  return replay && newest !== null ? latest : Math.max(now, latest)
}

/**
 * Give the strip's marks in time order: one per entry after the first that holds a change the page shows, one per
 * stale note. The first entry is the start of the history, not a change.
 */
export function marks(entries: readonly HistoryEntry[], notes: readonly StaleNote[], showInfra: boolean): Mark[] {
  const found: Mark[] = []
  entries.forEach((entry, i) => {
    if (i === 0) return
    const shown = shownChanges(entry.changes, showInfra)
    if (shown.length > 0) found.push({ id: `change:${entry.seq}`, kind: 'change', time: entry.time, seq: entry.seq, words: shown.map(changeWords) })
  })
  for (const note of notes) {
    found.push({ id: `stale:${note.participant}:${note.time}`, kind: 'stale', time: note.time, seq: null, words: [noteWords(note)] })
  }
  return found.sort((a, b) => a.time - b.time || (a.seq ?? Infinity) - (b.seq ?? Infinity))
}
