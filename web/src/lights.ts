/**
 * Decide what a click, a hover and a search light on the card page, and hold the lit and faded classes in one store.
 *
 * `litSet`, `searchSet`, `lightState` and `lightClass` are the pure rules. The page sets the selection, the search set
 * and the two settings of the store; the rows, lines, table rows and inspect panel entries under the pointer set the
 * hover. Each card, box, line, table row and mini-map rectangle reads its own classes through
 * `useSyncExternalStore` and skips its render when they did not change. On 300 cards and 1000 table rows a context
 * would re-render every one of them on each hover.
 */
import type { Card, CardView } from './cards'
import { parseId, rowId } from './ids'
import type { Settings } from './settings'
import { Emitter } from './emitter'
import { tfLit } from './tf'
import type { Snapshot, TfMessage } from './wire'

/** The `tf` message the TF tab shows and the snapshot that names its writers; null while the tab is hidden. */
export type TfLight = { message: TfMessage; snapshot: Snapshot } | null

/**
 * Collect what a selection lights: row ids, line ids, card ids, box ids and link ids.
 *
 * A row or a line lights every row and line of its topic or topics, and the cards and boxes they sit on. A card or a
 * box lights itself, its lines, the rows at their far ends, and the cards and boxes there. A link id, the selection
 * of a table row, lights what a row of its topic lights, plus itself and the cards and boxes at its ends, so a topic
 * with no row left on the canvas still shows where it lives.
 */
export function litSet(view: CardView, selected: string): Set<string> {
  const parts = parseId(selected)
  if (parts.kind === 'link') {
    const entry = view.topics.find((t) => t.id === selected)
    if (entry === undefined) return new Set()
    const lit = topicsLit(view, new Set([entry.name])).add(entry.id)
    for (const end of entry.ends) lit.add(end)
    return lit
  }
  const line = view.lines.find((l) => l.id === selected)
  if (line !== undefined) return topicsLit(view, new Set(line.links.map((link) => link.topic)))
  if (parts.kind === 'row') return topicsLit(view, new Set([parts.topic]))
  const lit = new Set<string>()
  lit.add(selected)
  for (const l of view.lines) {
    if (l.source === selected) lit.add(l.id).add(l.target)
    else if (l.target === selected) lit.add(l.id).add(l.source)
    else continue
    const far = l.source === selected ? l.targetPort : l.sourcePort
    if (far !== null) lit.add(far)
  }
  return lit
}

/** Collect every row and line of the given topics, with the cards the rows sit on and the cards and boxes the lines join. */
function topicsLit(view: CardView, topics: ReadonlySet<string>): Set<string> {
  const lit = new Set<string>()
  for (const card of view.cards) {
    for (const row of card.rows) {
      if (row.state === 'more' || !topics.has(row.topic)) continue
      lit.add(rowId(card.id, row)).add(card.id)
    }
  }
  for (const l of view.lines) {
    if (l.links.some((link) => topics.has(link.topic))) lit.add(l.id).add(l.source).add(l.target)
  }
  return lit
}

/**
 * Collect what a search lights: every row and line of each topic whose name holds `text`, ignoring case, and the
 * cards and boxes they sit on or join, as a click on one of those rows would; nothing for empty text.
 */
export function searchSet(view: CardView, text: string): Set<string> {
  const needle = text.toLowerCase()
  if (needle === '') return new Set()
  const names = [...view.cards.flatMap((card) => card.rows.map((row) => row.topic)), ...view.lines.flatMap((l) => l.links.map((link) => link.topic))]
  return topicsLit(view, new Set(names.filter((name) => name !== '' && name.toLowerCase().includes(needle))))
}

/** What the card page lights now, whether the rest fades, and which element the user clicked. */
export type Light = { lit: ReadonlySet<string>; fade: boolean; selected: string | null }

/**
 * Light the union of the clicked element's set, the hovered element's set and the search matches.
 *
 * Each id is a card, box, row, line or link id of `view`, or a TF row id; `found` is the search's set, already holding
 * the cards it lights. With `tf`, the TF rules (`tfLit`) add to what the selection and the hover light. Every topic
 * with a lit row, line or link id also lights its link id, so the table follows the canvas. With `focus` = `fade` the
 * rest fades, but only while something is lit, so an empty search dims nothing.
 */
export function lightState(
  view: CardView,
  input: { selected: string | null; hovered: string | null; found: ReadonlySet<string>; focus: Settings['focus']; tf?: TfLight },
): Light {
  const lit = new Set(input.found)
  for (const source of [input.selected, input.hovered]) {
    if (source === null) continue
    for (const id of litSet(view, source)) lit.add(id)
    if (input.tf) for (const id of tfLit(source, input.tf.message, input.tf.snapshot, view)) lit.add(id)
  }
  // A topic and an action of one name light together.
  const names = new Set<string>()
  for (const id of lit) {
    const parts = parseId(id)
    if (parts.kind === 'link') names.add(parts.name)
    else if (parts.kind === 'row') names.add(parts.topic)
  }
  for (const line of view.lines) if (lit.has(line.id)) for (const link of line.links) names.add(link.topic)
  for (const topic of view.topics) if (names.has(topic.name)) lit.add(topic.id)
  return { lit, fade: input.focus === 'fade' && lit.size > 0, selected: input.selected }
}

/**
 * Give the classes of one card, box, row or line: `roslurk-selected` on the clicked one, then `roslurk-lit` or `faded`.
 *
 * `card` is the card a row sits on. The rows of the clicked card never fade: a card lights only the rows at the far
 * ends of its lines, and its own rows would otherwise fade under it. Frames and quiet lists take no class.
 */
export function lightClass(light: Light, id: string, card?: string): string {
  const classes: string[] = []
  if (id === light.selected) classes.push('roslurk-selected')
  if (light.lit.has(id)) classes.push('roslurk-lit')
  else if (light.fade && (card === undefined || card !== light.selected)) classes.push('faded')
  return classes.join(' ')
}

/** What the page lights: the clicked element, the search's set, the focus look and whether hover lights. */
export type LightInput = { view: CardView; selected: string | null; found: ReadonlySet<string>; focus: Settings['focus']; hover: boolean }

/** A subscribable holder of the current `Light`, recomputed when the page's input or the hovered element changes. */
export class LightStore extends Emitter {
  private input: LightInput | null = null
  private hovered: string | null = null
  private light: Light = { lit: new Set(), fade: false, selected: null }
  private hoverLit: ReadonlySet<string> = new Set() // what the hovered element alone lights, without the selection
  private tf: TfLight = null

  set(input: LightInput) {
    this.input = input
    this.update()
  }

  /** Take the `tf` message the TF tab shows, for the TF rules; null while the tab is hidden. */
  setTf(tf: TfLight) {
    if (tf?.message === this.tf?.message && tf?.snapshot === this.tf?.snapshot) return
    this.tf = tf
    this.update()
  }

  hover(id: string | null) {
    if (id === this.hovered) return
    this.hovered = id
    if (this.input?.hover) this.update()
  }

  classOf(id: string, card?: string): string {
    return lightClass(this.light, id, card)
  }

  /** Give the id of the clicked element, or null when none is selected. */
  selected(): string | null {
    return this.light.selected
  }

  /** Tell whether an id is lit now, whatever the focus look. */
  isLit(id: string): boolean {
    return this.light.lit.has(id)
  }

  /** Tell whether the element under the pointer lights an id; the selection and the search do not count. */
  hoverLights(id: string): boolean {
    return this.hoverLit.has(id)
  }

  /** Give a card's classes, then each row's, one per line: one string, so an unchanged card compares equal. */
  cardClasses(card: Card): string {
    return [this.classOf(card.id), ...card.rows.map((row) => this.classOf(rowId(card.id, row), card.id))].join('\n')
  }

  private update() {
    const input = this.input
    if (input === null) return
    const hovered = input.hover ? this.hovered : null
    this.light = lightState(input.view, { selected: input.selected, hovered, found: input.found, focus: input.focus, tf: this.tf })
    this.hoverLit = hovered === null ? new Set() : lightState(input.view, { selected: null, hovered, found: new Set(), focus: 'highlight', tf: this.tf }).lit
    this.notify()
  }
}
