/**
 * Turn a snapshot and the page settings into port cards: one card per ROS node, one row per topic or action end.
 *
 * Each visible topic and action is a link from the cards that write it to the cards that read it. A linked link gets
 * one line per writer-reader pair, from row to row; a bus link (infrastructure, or over 12 pairs) and a loose link
 * (one end only) are rows with no line. Frames group the cards by OS process or by namespace, and a folded frame is
 * one box that stands for every card inside it. The view also maps each endpoint to its card and each card to what the
 * canvas draws for it. `lights.ts`, `legend.ts`, `topicRows.ts` and `selection.ts` read the view to light, explain,
 * sort and name it. Nothing here imports React, React Flow or elkjs, so it runs in Node tests.
 */
import { boxSize, cardSize, quietSize } from './cardGeometry'
import { lineId, linkId, type LinkKind, namespaceFrameId, nodeCardId, pairLineId, processCardId, processFrameId, quietListId, rowId } from './ids'
import { CHOICES, type Settings } from './settings'
import { hasHiddenSegment, isInfraService, isInfraTopic, prefixes } from './names'
import type { OrderRegistry } from './order'
import { TF_TYPE, type Endpoint, type Node as RosNode, type Participant, type Snapshot } from './wire'
import { compare, lastSegment, plural } from './text'

export type Tag = 'ACT' | 'BE' | 'SRV' | 'TL'

export type Row = {
  topic: string // full topic or action name; '' on a "more" row
  kind: LinkKind // 'topic' on a "more" row, which may stand for loose rows of both kinds
  side: 'in' | 'out'
  state: 'linked' | 'bus' | 'loose' | 'more'
  label: string // the shown name
  type: string // the short type, or ''
  tags: Tag[]
  colour: number | null // palette index of the row's line; null is neutral
  port: string | null // "<card id>|<side>|<topic>" when a line ends on this row
  rate: boolean // the row keeps a rate slot: a topic row while showRate is on
}

export type Card = {
  id: string // "node:/a/b/talker" or "proc:<participant id>"
  kind: 'card'
  frame: string | null // id of the innermost frame around it
  title: string
  sub: string | null // the process line, or null
  counts: string // "3 in · 5 out", "3 in · 5 out · 2 srv" with the service count, or ''
  colour: number | null
  rows: Row[]
  width: number // px
  height: number
}

export type Frame = {
  id: string // "pg:<participant id>" or "ns:/a/b"
  kind: 'frame'
  parent: string | null // the open frame around it; only namespace frames nest
  label: string
  tail: string // "2 ROS nodes"
  colour: number | null
}

export type Box = {
  id: string // the id of the folded frame
  kind: 'box'
  frame: string | null // the open frame around it
  title: string // the frame label
  lines: string[] // with listNodes: the titles of its cards, at most 12, then "+<n> more"; else ["<n> ROS nodes"]
  foot: string[] // "<a> loose out · <b> loose in" unless loose is hide; "<c> topics inside" when c >= 1
  colour: number | null
  width: number // px
  height: number
}

export type QuietList = {
  id: string // "quiet:<frame id>" or "quiet:root"
  kind: 'quiet'
  frame: string | null
  titles: string[] // the titles of the cards with nothing to show
  width: number // px
  height: number
}

export type LinkText = { topic: string; kind: LinkKind; label: string; type: string; tags: Tag[] }

export type Line = {
  id: string // "line:<topic|action>:<name>:<writer>><reader>" or "line:pair:<writer rep>><reader rep>"
  kind: LinkKind | 'pair'
  source: string // the writer's card, or the box that stands for it
  target: string // the reader's card or box
  sourcePort: string | null // the writer's row on a port line; null on a pair line
  targetPort: string | null
  links: LinkText[] // one on a port line; on a pair line every link it carries, sorted by name
  name: 'room' | 'fit' | null // draw the name with room kept for it, only where a straight run has room, or never
  colour: number | null
}

export type Swatch = { colour: number; key: string } // a palette index in use and what it stands for

/** One visible topic or action as the topic table lists it, with its full name, types and the cards at its ends. */
export type TopicEntry = {
  id: string // "link:topic:/chatter" or "link:action:/move": the link id that a table row selects
  kind: LinkKind
  name: string // the full name, never cut
  types: string[] // every type, in full
  state: 'linked' | 'bus' | 'loose'
  tags: Tag[] // every tag the link earns, whatever showQos says
  writers: string[] // the titles of the writer cards, by rank
  readers: string[]
  ends: string[] // the open cards and the boxes that stand for its writers and readers, by rank, once each
}

export type CardView = {
  frames: Frame[] // a frame comes before the frames inside it
  cards: Card[]
  boxes: Box[]
  quiet: QuietList[]
  lines: Line[]
  swatches: Swatch[] // sorted by palette index
  topics: TopicEntry[] // sorted by name, an action before a topic of the same name
  cardOfEndpoint: ReadonlyMap<string, string> // endpoint id to the id of the card it sits on, for each endpoint of a visible topic
  drawnAs: ReadonlyMap<string, string | null> // card id to the card, the box of its outermost folded frame, or null in a quiet list
}

/** The settings that `buildCards`, `allFrameIds` and `legendEntries` read; a change of any other field leaves the view equal. */
export const VIEW_FIELDS = [
  'view', 'frameBy', 'colourBy', 'lineName', 'loose', 'quiet', 'clip', 'density', 'actions', 'services', 'infra', 'showProcess',
  'showCounts', 'showServices', 'showType', 'showQos', 'showRate', 'relNames', 'shortIds', 'listNodes',
] as const satisfies readonly (keyof Settings)[]

/** The settings a change of which keeps the card view, so the page runs no layout for them. */
export const FIELDS_OUTSIDE_VIEW = (Object.keys(CHOICES) as (keyof Settings)[]).filter(
  (field) => !(VIEW_FIELDS as readonly string[]).includes(field),
)

const BUS_PAIRS = 12 // a link with more writer-reader pairs than this is a bus and loses its lines
export const PALETTE_SIZE = 10 // the page has the colour tokens --k0 to --k9
const TYPE_CLIP = 22 // characters of a message type on a row
const BOX_LIST_MAX = 12 // card titles a box lists before "+<n> more"
const STATE_ORDER = { linked: 0, bus: 1, loose: 2, more: 3 }

type Link = {
  kind: LinkKind
  name: string
  type: string // the first type, or ''
  types: string[]
  writers: Set<string> // card ids
  readers: Set<string>
  pairs: [string, string][] // every (writer, reader) on two different cards
  state: 'linked' | 'bus' | 'loose'
  tags: Tag[] // every tag the link earns, before showQos
}

type Member = {
  id: string // the card id
  nodeId: string | null
  namespace: string | null // the node's namespace; null on a process card
  participant: string | null // the node's first participant, or the process card's own
  title: string
  reads: Link[]
  writes: Link[]
}

type FrameInfo = {
  id: string
  kind: 'process' | 'namespace'
  key: string // the participant id or the namespace path
  chain: string[] // the frames around it, outermost first, then itself
  label: string
  members: Member[] // at any depth
}

/** Give each colour key a palette index from 0 to 9 for the life of the page, one table per `colourBy` scheme. */
export class ColourRegistry {
  private schemes = new Map<string, Map<string, number | null>>()

  /** Give each key this scheme has not seen the next free index, the key with the most cards first; past ten, null. */
  assign(scheme: string, cardsPerKey: ReadonlyMap<string, number>): void {
    const table = this.schemes.get(scheme) ?? new Map<string, number | null>()
    this.schemes.set(scheme, table)
    let next = [...table.values()].filter((index) => index !== null).length
    const fresh = [...cardsPerKey].filter(([key]) => !table.has(key))
    fresh.sort(([a, m], [b, n]) => n - m || compare(a, b))
    for (const [key] of fresh) table.set(key, next < PALETTE_SIZE ? next++ : null)
  }

  /** Return the palette index of a key, or null for a key past the tenth or never assigned. */
  index(scheme: string, key: string | null): number | null {
    return key === null ? null : (this.schemes.get(scheme)?.get(key) ?? null)
  }
}

const LONG_ID = /_(\d{6,}|[0-9a-f]{10,})$/i // a trailing serial number or hash, as a launch file appends

/** Cut a text longer than `max` characters to its head, `…` and its tail, `max` characters in all; 0 never cuts. */
export function clipText(text: string, max: number): string {
  if (max === 0 || text.length <= max) return text
  return text.slice(0, Math.ceil(max / 2) - 1) + '…' + text.slice(text.length - Math.floor(max / 2))
}

/** Tell whether a line is drawn dashed: an action line, or a pair line that carries actions only. */
export const isDashed = (line: Line) =>
  line.kind === 'action' || (line.kind === 'pair' && line.links.every((link) => link.kind === 'action'))

/** Tell whether a line is drawn dotted: a service line, or a pair line that carries services only. */
export const isDotted = (line: Line) =>
  line.kind === 'service' || (line.kind === 'pair' && line.links.every((link) => link.kind === 'service'))

/**
 * Name a process by its process name, else by its host beside a known PID, else by the first 8 hex digits of its id.
 *
 * Without a PID the host tells no two processes apart: on one host every such process would read the same name.
 */
export const processName = (p: Participant | undefined, id: string) =>
  p?.process_name ?? (p?.pid != null ? p.host : null) ?? id.slice(0, 8)
/** Write a process as a card's sub line does: `talker · pid 1002`, or the name alone when the PID is unknown. */
export const processLine = (p: Participant | undefined, id: string) =>
  p?.pid != null ? `${processName(p, id)} · pid ${p.pid}` : processName(p, id)

/**
 * Name a card as its header does: a node by its path without the first `/`, or by its last segment inside namespace
 * frames; an endpoint with no node by its process. With `shortIds`, a long trailing number shrinks to `_…` and its
 * last four characters.
 */
export function cardTitle(
  settings: Pick<Settings, 'frameBy' | 'shortIds'>, node: RosNode | null, participant: Participant | undefined, participantId: string,
): string {
  const title = node === null ? processName(participant, participantId) : settings.frameBy === 'namespace' ? node.name : node.id.slice(1)
  return settings.shortIds && LONG_ID.test(title) ? title.slice(0, title.lastIndexOf('_')) + '_…' + title.slice(-4) : title
}

/**
 * Collect the links, the cards and the frames that a snapshot and the settings make, before any fold. With `tf`, a TF
 * topic the infrastructure rule hides is a bus link of its writers only, so each writer's card shows its row.
 */
function scan(snapshot: Snapshot, settings: Settings, tf = false) {
  const participants = new Map(snapshot.participants.map((p) => [p.id, p]))
  const nodes = snapshot.nodes.filter((node) => settings.infra || !hasHiddenSegment(node.id))
  const nodeById = new Map<string, RosNode>(nodes.map((node) => [node.id, node]))

  const members = new Map<string, Member>()
  const cardOfEndpoint = new Map<string, string>()
  for (const node of nodes) {
    members.set(nodeCardId(node.id), {
      id: nodeCardId(node.id), nodeId: node.id, namespace: node.namespace, participant: node.participants[0] ?? null,
      title: cardTitle(settings, node, undefined, ''), reads: [], writes: [],
    })
  }
  const cardOfNode = (id: string) => (nodeById.has(id) ? nodeCardId(id) : null)
  const cardOfEnd = (end: Endpoint): string | null => {
    if (end.node !== null) return cardOfNode(end.node)
    const id = processCardId(end.participant)
    if (!members.has(id)) {
      const title = cardTitle(settings, null, participants.get(end.participant), end.participant)
      members.set(id, { id, nodeId: null, namespace: null, participant: end.participant, title, reads: [], writes: [] })
    }
    return id
  }

  const links: Link[] = []
  const addLink = (kind: Link['kind'], name: string, types: string[], writers: Set<string>, readers: Set<string>, tags: Tag[], bus = false) => {
    const pairs: [string, string][] = []
    for (const w of writers) for (const r of readers) if (w !== r) pairs.push([w, r])
    const infra = kind === 'topic' ? isInfraTopic(name) : kind === 'service' ? isInfraService(name) : hasHiddenSegment(name)
    const state = bus ? 'bus' : pairs.length === 0 ? 'loose' : infra || pairs.length > BUS_PAIRS ? 'bus' : 'linked'
    const link: Link = { kind, name, type: types[0] ?? '', types, writers, readers, pairs, state, tags }
    links.push(link)
    for (const w of writers) members.get(w)!.writes.push(link)
    for (const r of readers) members.get(r)!.reads.push(link)
  }
  for (const topic of snapshot.topics) {
    // A TF topic the rule hides shows, while the TF tab does, on its writers' cards alone.
    const writersOnly = !settings.infra && isInfraTopic(topic.name) && tf && topic.types.includes(TF_TYPE)
    if (!settings.infra && isInfraTopic(topic.name) && !writersOnly) continue
    const counted = (ends: Endpoint[]) => ends.filter((end) => {
      const card = cardOfEnd(end)
      if (card !== null) cardOfEndpoint.set(end.id, card)
      return card !== null
    })
    const pubs = counted(topic.publishers)
    if (writersOnly && pubs.length === 0) continue
    const subs = writersOnly ? [] : counted(topic.subscribers)
    const ends = [...pubs, ...subs]
    const tags: Tag[] = []
    if (ends.some((end) => end.reliability === 'best_effort')) tags.push('BE')
    if (ends.some((end) => end.durability === 'transient_local')) tags.push('TL')
    addLink('topic', topic.name, topic.types, new Set(pubs.map(cardOfEnd) as string[]), new Set(subs.map(cardOfEnd) as string[]), tags, writersOnly)
  }
  for (const action of settings.actions ? snapshot.actions : []) {
    if (!settings.infra && hasHiddenSegment(action.name)) continue
    const cards = (ids: string[]) => new Set(ids.map(cardOfNode).filter((id): id is string => id !== null))
    addLink('action', action.name, action.types, cards(action.clients), cards(action.servers), ['ACT'])
  }
  for (const service of settings.services ? snapshot.services : []) {
    if (!settings.infra && isInfraService(service.name)) continue
    const cards = (ids: string[]) => new Set(ids.map(cardOfNode).filter((id): id is string => id !== null))
    addLink('service', service.name, service.types, cards(service.clients), cards(service.servers), ['SRV'])
  }

  const quiet = (m: Member) => m.reads.length === 0 && m.writes.length === 0
  const kept = [...members.values()].filter((m) => settings.quiet !== 'hide' || !quiet(m))

  // The condensed view folds by process when frames are off, so it still has boxes to show.
  const frameBy = settings.frameBy === 'none' && settings.view === 'condensed' ? 'process' : settings.frameBy
  const frames = new Map<string, FrameInfo>()
  const chainOf = new Map<string, string[]>() // card id -> frames around it, outermost first
  if (frameBy === 'process') {
    const byProcess = new Map<string, Member[]>()
    for (const m of kept) if (m.participant !== null) byProcess.set(m.participant, [...(byProcess.get(m.participant) ?? []), m])
    for (const [pid, list] of byProcess) {
      const nodeCount = list.filter((m) => m.nodeId !== null).length
      if (settings.view !== 'condensed' && nodeCount < 2) continue
      const id = processFrameId(pid)
      const p = participants.get(pid)
      const label = settings.showProcess ? processLine(p, pid) : processName(p, pid)
      frames.set(id, { id, kind: 'process', key: pid, chain: [id], label, members: list })
      for (const m of list) chainOf.set(m.id, [id])
    }
  } else if (frameBy === 'namespace') {
    for (const m of kept) {
      if (m.namespace === null) continue
      const namespaces = prefixes(m.namespace)
      const chain = namespaces.map(namespaceFrameId)
      chainOf.set(m.id, chain)
      chain.forEach((id, depth) => {
        const key = namespaces[depth]
        const frame = frames.get(id) ?? { id, kind: 'namespace', key, chain: chain.slice(0, depth + 1), label: lastSegment(key), members: [] }
        frame.members.push(m)
        frames.set(id, frame)
      })
    }
  }
  return { participants, links, members: kept, quiet, frames, chainOf, cardOfEndpoint }
}

/** Return the id of every frame `buildCards` can make for these settings and `tf`, sorted; the input of `foldedSet`. */
export function allFrameIds(snapshot: Snapshot, settings: Settings, tf = false): string[] {
  return [...scan(snapshot, settings, tf).frames.keys()].sort()
}

/** Return the frames to fold: each one whose membership in `toggled` differs from the view being condensed. */
export function foldedSet(frameIds: readonly string[], view: Settings['view'], toggled: ReadonlySet<string>): Set<string> {
  return new Set(frameIds.filter((id) => (view === 'condensed') !== toggled.has(id)))
}

/**
 * Build the cards, frames, boxes, quiet lists and lines of one snapshot, each list in a stable order.
 *
 * `toggled` holds the frames the user toggled; `foldedSet` turns them into the frames drawn as boxes, from the same
 * scan of the snapshot. `order` and `colours` live as long as the page, so an element keeps its place in the input of
 * the layout and a key keeps its colour from one snapshot to the next. Only the `rows` style of a linked topic is
 * built; `pills` and `pairs` draw as `rows`. `tf`, true while the TF tab is shown, gives each writer of a hidden TF
 * topic its row (R1266).
 */
export function buildCards(
  snapshot: Snapshot,
  settings: Settings,
  toggled: ReadonlySet<string>,
  order: OrderRegistry,
  colours: ColourRegistry,
  tf = false,
): CardView {
  const { participants, links, members, quiet, frames, chainOf, cardOfEndpoint } = scan(snapshot, settings, tf)
  const folded = foldedSet([...frames.keys()], settings.view, toggled)
  const memberById = new Map(members.map((m) => [m.id, m]))

  // Colour keys: what a card, a frame and a line stand for under the chosen scheme.
  const scheme = settings.colourBy
  const keyOfMember = (m: Member) => (scheme === 'process' ? m.participant : scheme === 'namespace' ? (m.namespace ?? '/') : null)
  const packageOf = (link: Link) => (link.type ? link.type.split('/')[0] : null)
  const keyOfLink = (link: Link, writer: Member) => (scheme === 'package' ? packageOf(link) : keyOfMember(writer))
  const keyOfFrame = (f: FrameInfo) => ((f.kind === 'process' ? 'process' : 'namespace') === scheme ? f.key : null)
  const cardsPerKey = new Map<string, Set<string>>()
  const count = (key: string | null, cardId: string) => {
    if (key !== null) cardsPerKey.set(key, (cardsPerKey.get(key) ?? new Set()).add(cardId))
  }
  if (scheme === 'package') {
    for (const link of links) if (link.state === 'linked') for (const id of [...link.writers, ...link.readers]) count(packageOf(link), id)
  } else {
    for (const m of members) count(keyOfMember(m), m.id)
  }
  if (scheme !== 'none') colours.assign(scheme, new Map([...cardsPerKey].map(([key, ids]) => [key, ids.size])))
  const colourOf = (key: string | null) => (scheme === 'none' ? null : colours.index(scheme, key))

  // New ids rank kind by kind: frames (a box shares its frame's id), cards, quiet lists, then lines.
  for (const id of [...frames.keys()].sort()) order.rank(id)
  for (const id of members.map((m) => m.id).sort()) order.rank(id)
  const byRank = (a: string, b: string) => order.rank(a) - order.rank(b)

  // A card's rep is the card, or the outermost folded frame around it.
  const repOf = (m: Member) => (chainOf.get(m.id) ?? []).find((id) => folded.has(id)) ?? m.id
  const isOpen = (f: FrameInfo) => !f.chain.some((id) => folded.has(id))
  const isBox = (f: FrameInfo) => folded.has(f.id) && f.chain.slice(0, -1).every((id) => !folded.has(id))
  const parentOf = (f: FrameInfo) => f.chain[f.chain.length - 2] ?? null
  const open = members.filter((m) => repOf(m) === m.id)
  const frameOfCard = (m: Member) => (chainOf.get(m.id) ?? []).at(-1) ?? null

  const quietLists = new Map<string, QuietList>()
  if (settings.quiet === 'merge') {
    for (const m of [...open].sort((a, b) => byRank(a.id, b.id))) {
      if (!quiet(m)) continue
      const frame = frameOfCard(m)
      const id = quietListId(frame)
      const list = quietLists.get(id) ?? { id, kind: 'quiet', frame, titles: [], width: 0, height: 0 }
      list.titles.push(m.title)
      quietLists.set(id, list)
    }
  }
  for (const id of [...quietLists.keys()].sort()) order.rank(id)

  // Lines: a port line for each pair between two open cards, a pair line for each pair with a folded end.
  const text = (link: Link): LinkText => ({
    topic: link.name,
    kind: link.kind,
    label: clipText(link.name, settings.clip),
    type: settings.showType ? clipText(lastSegment(link.type), TYPE_CLIP) : '',
    tags: settings.showQos ? link.tags : [],
  })
  const lines = new Map<string, Line>()
  const pairLinks = new Map<string, { source: string; target: string; carried: Link[] }>()
  const inside = new Map<string, Set<Link>>() // box id -> links with a pair wholly inside it
  const ports = new Set<string>()
  for (const link of links) {
    if (link.state !== 'linked') continue
    for (const [w, r] of link.pairs) {
      const writer = memberById.get(w)!
      const repW = repOf(writer)
      const repR = repOf(memberById.get(r)!)
      if (repW === w && repR === r) {
        const sourcePort = rowId(w, { side: 'out', topic: link.name })
        const targetPort = rowId(r, { side: 'in', topic: link.name })
        ports.add(sourcePort).add(targetPort)
        const id = lineId(link.kind, link.name, w, r)
        lines.set(id, {
          id, kind: link.kind, source: w, target: r, sourcePort, targetPort, links: [text(link)], name: null,
          colour: colourOf(keyOfLink(link, writer)),
        })
      } else if (repW === repR) {
        inside.set(repW, (inside.get(repW) ?? new Set()).add(link))
      } else {
        const id = pairLineId(repW, repR)
        const pair = pairLinks.get(id) ?? { source: repW, target: repR, carried: [] }
        if (!pair.carried.includes(link)) pair.carried.push(link)
        pairLinks.set(id, pair)
      }
    }
  }
  const repColour = (rep: string) => {
    const m = memberById.get(rep)
    return m !== undefined ? colourOf(keyOfMember(m)) : colourOf(keyOfFrame(frames.get(rep)!))
  }
  for (const [id, { source, target, carried }] of pairLinks) {
    carried.sort((a, b) => compare(a.name, b.name))
    lines.set(id, {
      id, kind: 'pair', source, target, sourcePort: null, targetPort: null, links: carried.map(text), name: 'room',
      colour: repColour(source),
    })
  }
  for (const id of [...lines.keys()].sort()) order.rank(id)
  const sortedLines = [...lines.values()].sort((a, b) => byRank(a.id, b.id))
  const named = new Set<string>() // links whose name a line already carries, for lineName "once"
  for (const line of sortedLines) {
    if (line.kind === 'pair' || settings.lineName === 'none') continue
    if (settings.lineName === 'fit') line.name = 'fit'
    else if (settings.lineName === 'each') line.name = 'room'
    else if (!named.has(line.kind + line.links[0].topic)) {
      named.add(line.kind + line.links[0].topic)
      line.name = 'room'
    }
  }

  // Cards: rows by side, linked before bus before loose, then by name; loose rows trimmed by `loose`.
  const rowFor = (m: Member, side: Row['side'], link: Link): Row => {
    let label = link.name
    if (settings.relNames && m.nodeId !== null && label.startsWith(m.nodeId + '/')) label = '~' + label.slice(m.nodeId.length)
    let colour: number | null = null
    if (link.state === 'linked') {
      const writers = side === 'out' ? [m.id] : [...link.writers].filter((w) => w !== m.id).sort(byRank)
      if (writers.length > 0) colour = colourOf(keyOfLink(link, memberById.get(writers[0])!))
    }
    const port = rowId(m.id, { side, topic: link.name })
    return {
      topic: link.name, kind: link.kind, side, state: link.state, label: clipText(label, settings.clip),
      type: settings.showType ? clipText(lastSegment(link.type), TYPE_CLIP) : '',
      tags: settings.showQos ? link.tags : [], colour, port: ports.has(port) ? port : null,
      rate: settings.showRate && link.kind === 'topic',
    }
  }
  const more = (side: Row['side'], label: string): Row =>
    ({ topic: '', kind: 'topic', side, state: 'more', label, type: '', tags: [], colour: null, port: null, rate: false })
  const sideRows = (m: Member, side: Row['side']) => {
    const rows = (side === 'in' ? m.reads : m.writes).map((link) => rowFor(m, side, link))
    rows.sort((a, b) => STATE_ORDER[a.state] - STATE_ORDER[b.state] || compare(a.topic, b.topic))
    const kept = rows.filter((row) => row.state !== 'loose')
    const loose = rows.filter((row) => row.state === 'loose')
    const n = loose.length
    if (settings.loose === 'all' || (settings.loose === 'cap3' && n <= 4)) return [...kept, ...loose]
    if (settings.loose === 'cap3') return [...kept, ...loose.slice(0, 3), more(side, `+${n - 3} more loose ${side}`)]
    if (settings.loose === 'count' && n >= 1) return [...kept, more(side, `${n} loose ${side}`)]
    return kept
  }
  const cards: Card[] = []
  const served = new Map<string, number>() // node id -> the services it serves that the infrastructure rule shows
  for (const service of settings.showServices ? snapshot.services : []) {
    if (!settings.infra && isInfraService(service.name)) continue
    for (const node of service.servers) served.set(node, (served.get(node) ?? 0) + 1)
  }
  for (const m of open) {
    if (settings.quiet === 'merge' && quiet(m)) continue
    const frame = frameOfCard(m)
    const inRows = sideRows(m, 'in')
    const outRows = sideRows(m, 'out')
    const rows = [...inRows, ...outRows]
    const inFrame = frame !== null && frames.get(frame)!.kind === 'process'
    const p = m.participant === null ? undefined : participants.get(m.participant)
    const sub = settings.showProcess && !inFrame && m.participant !== null ? processLine(p, m.participant) : null
    const srv = m.nodeId === null ? 0 : served.get(m.nodeId) ?? 0
    const counts = [
      ...(settings.showCounts ? [`${m.reads.length} in · ${m.writes.length} out`] : []),
      ...(srv > 0 ? [`${srv} srv`] : []),
    ].join(' · ')
    cards.push({
      id: m.id, kind: 'card', frame, title: m.title, sub, counts, colour: colourOf(keyOfMember(m)), rows,
      ...cardSize({ title: m.title, counts, sub, rows }, settings.density),
    })
  }
  cards.sort((a, b) => byRank(a.id, b.id))

  const boxes: Box[] = []
  const openFrames: Frame[] = []
  for (const f of frames.values()) {
    const colour = colourOf(keyOfFrame(f))
    const nodeCount = f.members.filter((m) => m.nodeId !== null).length
    if (isOpen(f)) {
      openFrames.push({ id: f.id, kind: 'frame', parent: parentOf(f), label: f.label, tail: plural(nodeCount, 'ROS node'), colour })
      continue
    }
    if (!isBox(f)) continue
    const titles = [...f.members].sort((a, b) => byRank(a.id, b.id)).map((m) => m.title)
    const listed = titles.length > BOX_LIST_MAX ? [...titles.slice(0, BOX_LIST_MAX), `+${titles.length - BOX_LIST_MAX} more`] : titles
    const looseNames = (pick: (m: Member) => Link[]) =>
      new Set(f.members.flatMap((m) => pick(m).filter((link) => link.state === 'loose').map((link) => link.kind + link.name))).size
    const foot: string[] = []
    if (settings.loose !== 'hide') foot.push(`${looseNames((m) => m.writes)} loose out · ${looseNames((m) => m.reads)} loose in`)
    const c = inside.get(f.id)?.size ?? 0
    if (c >= 1) foot.push(`${plural(c, 'topic')} inside`)
    const srv = f.members.reduce((sum, m) => sum + (m.nodeId === null ? 0 : served.get(m.nodeId) ?? 0), 0)
    if (srv >= 1) foot.push(plural(srv, 'service'))
    const boxLines = settings.listNodes ? listed : [plural(nodeCount, 'ROS node')]
    boxes.push({
      id: f.id, kind: 'box', frame: parentOf(f), title: f.label, lines: boxLines, foot, colour,
      ...boxSize({ title: f.label, lines: boxLines, foot }, settings.density),
    })
  }
  boxes.sort((a, b) => byRank(a.id, b.id))

  // Frames in tree order, so a frame comes before the frames inside it.
  const children = new Map<string | null, Frame[]>()
  for (const f of openFrames) children.set(f.parent, [...(children.get(f.parent) ?? []), f])
  const orderedFrames: Frame[] = []
  const visit = (parent: string | null) => {
    for (const f of (children.get(parent) ?? []).sort((a, b) => byRank(a.id, b.id))) {
      orderedFrames.push(f)
      visit(f.id)
    }
  }
  visit(null)

  const quietOut = [...quietLists.values()].sort((a, b) => byRank(a.id, b.id))
  for (const list of quietOut) Object.assign(list, quietSize(list, settings.density))

  const used = new Set<number>()
  const use = (colour: number | null) => colour !== null && used.add(colour)
  for (const card of cards) [card.colour, ...card.rows.map((row) => row.colour)].forEach(use)
  for (const element of [...boxes, ...orderedFrames, ...sortedLines]) use(element.colour)
  const swatchKey = (key: string) => (scheme === 'process' ? processLine(participants.get(key), key) : key)
  const swatches = [...cardsPerKey.keys()]
    .map((key) => ({ colour: colourOf(key), key: swatchKey(key) }))
    .filter((s): s is Swatch => s.colour !== null && used.has(s.colour))
    .sort((a, b) => a.colour - b.colour)

  // The table lists every link with an end, folded or trimmed off the cards or not, and hidden by services, actions
  // or infra or not. A card the canvas does not draw sorts after the drawn ones by id: byRank would rank it, and the
  // rank fixes where a card lands when it shows.
  const all = scan(snapshot, { ...settings, services: true, actions: true, infra: true })
  const allById = new Map(all.members.map((m) => [m.id, m]))
  const titles = (ids: ReadonlySet<string>) => {
    const drawn = [...ids].filter((id) => memberById.has(id)).sort(byRank)
    const hidden = [...ids].filter((id) => !memberById.has(id)).sort()
    return [...drawn, ...hidden].map((id) => allById.get(id)!.title)
  }
  const topics = all.links
    .filter((link) => link.writers.size + link.readers.size > 0)
    .map((link): TopicEntry => {
      const drawn = [...link.writers, ...link.readers].filter((id) => memberById.has(id))
      return {
        id: linkId(link.kind, link.name), kind: link.kind, name: link.name, types: link.types, state: link.state,
        tags: link.tags, writers: titles(link.writers), readers: titles(link.readers),
        ends: [...new Set(drawn.map((id) => repOf(memberById.get(id)!)))].sort(byRank),
      }
    })
    .sort((a, b) => compare(a.name, b.name) || compare(a.kind, b.kind))

  // What stands for each card on the canvas, so a reader of the view needs no fold rule of its own.
  const drawnAs = new Map<string, string | null>()
  for (const m of members) drawnAs.set(m.id, repOf(m) !== m.id ? repOf(m) : settings.quiet === 'merge' && quiet(m) ? null : m.id)

  return { frames: orderedFrames, cards, boxes, quiet: quietOut, lines: sortedLines, swatches, topics, cardOfEndpoint, drawnAs }
}
