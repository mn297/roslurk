/**
 * Collect what the inspect panel lists for the selected card, box, row, line or table row, from what discovery knows.
 *
 * Each part sits behind its panel setting, and topics, services and actions follow `infra` and `actions` as the cards
 * do, so the panel never names a topic the canvas hides. Each entry that names an element on the canvas carries the id
 * a click on it selects. Nothing here imports React, React Flow, elkjs or a decoder.
 */
import { cardTitle, processLine, processName, type CardView, type TopicEntry } from './cards'
import { linkId, nodeCardId, parseId, type LinkKind } from './ids'
import type { Settings } from './settings'
import { hasHiddenSegment, isInfraTopic } from './names'
import { TF_TYPE, type Endpoint, type Node as RosNode, type Service, type Snapshot } from './wire'
import { compare } from './text'

/** The reliability and durability of an endpoint in words, such as `best effort` and `transient local`. */
export type Qos = { reliability: string; durability: string }
/** One process behind a card; `exe` and `command` are present only when the snapshot keeps its program. */
export type ProcessFacts = {
  participant: string
  name: string
  pid: number | null
  host: string | null
  vendor: string
  exe?: string // the program file of a process on roslurk's host
  command?: string // the words that name the program, when they differ from `exe` alone
}
/** The processes behind one node or card; `duplicate` counts them when two or more share the node's name. */
export type ProcessBlock = { processes: ProcessFacts[]; duplicate: number | null }
/** One topic a node or process card writes or reads: its type, its QoS and the link id a click selects. */
export type TopicItem = { name: string; type: string; qos: Qos | null; link: string }
/** One service a node serves or calls, with the node ids of all its servers and clients. */
export type ServiceItem = { name: string; type: string; servers: string[]; clients: string[] }
/** One action a node serves or calls, with the link id a click selects. */
export type ActionItem = { name: string; type: string; link: string }
export type Services = { serves: ServiceItem[]; calls: ServiceItem[]; actionsServed: ActionItem[]; actionsCalled: ActionItem[] }
/** One card named in a panel, with the card or folded box a click selects; null when the canvas draws neither. */
export type CardRef = { title: string; target: string | null }
/** One writer or reader of a topic: the card it sits on, its process line, its QoS and what a click selects. */
export type EndFacts = CardRef & { process: string; qos: Qos | null }

export type NodeFacts = {
  kind: 'node'
  id: string
  namespace: string
  process: ProcessBlock | null
  publishes: TopicItem[]
  subscribes: TopicItem[]
  services: Services | null
  tf: string[] // the TF topics the node publishes, infrastructure names included, sorted (R1263)
}
export type ProcessCardFacts = {
  kind: 'process'
  id: string // the participant id
  title: string
  process: ProcessBlock | null
  publishes: TopicItem[] // the endpoints of the process that no node claims
  subscribes: TopicItem[]
}
export type ProcessBoxFacts = { kind: 'process-box'; id: string; title: string; process: ProcessBlock | null; nodes: string[] }
export type NamespaceFacts = { kind: 'namespace'; namespace: string; nodes: string[] }
export type TopicFacts = {
  kind: 'topic'
  name: string
  types: string[]
  state: TopicEntry['state'] | null // null when the view lists no such topic
  writers: EndFacts[]
  readers: EndFacts[]
}
export type ActionFacts = { kind: 'action'; name: string; types: string[]; servers: CardRef[]; clients: CardRef[] }
/** One service drawn as a link: its cards, and the node ids of its clients, which a call block names. */
export type ServiceFacts = { kind: 'service'; name: string; types: string[]; servers: CardRef[]; clients: CardRef[]; clientIds: string[] }
export type PairFacts = { kind: 'pair'; source: string; target: string; links: { id: string; kind: LinkKind; name: string }[] }
export type PanelFacts =
  | NodeFacts | ProcessCardFacts | ProcessBoxFacts | NamespaceFacts | TopicFacts | ActionFacts | ServiceFacts | PairFacts

const RELIABILITY: Record<Endpoint['reliability'], string> = { reliable: 'reliable', best_effort: 'best effort' }
const DURABILITY: Record<Endpoint['durability'], string> = {
  volatile: 'volatile', transient_local: 'transient local', transient: 'transient', persistent: 'persistent',
}

const distinct = (values: string[]) => [...new Set(values)].join(', ')
const byName = <T extends { name: string }>(items: T[]) => items.sort((a, b) => compare(a.name, b.name))

/** Put several endpoints' QoS in words; values the endpoints disagree on are each named once, joined by `, `. */
function qosOf(ends: Endpoint[], settings: Settings): Qos | null {
  if (!settings.panelQos) return null
  return { reliability: distinct(ends.map((e) => RELIABILITY[e.reliability])), durability: distinct(ends.map((e) => DURABILITY[e.durability])) }
}

// A word of these characters needs no quotes, as in Python's `shlex.quote`.
const PLAIN_WORD = /^[A-Za-z0-9_@%+=:,./-]+$/

/** Join command words as Python's `shlex.join` does, so the panel and `roslurk show` print the same text. */
export const commandText = (words: readonly string[]) =>
  words.map((word) => (PLAIN_WORD.test(word) ? word : `'${word.replaceAll("'", `'"'"'`)}'`)).join(' ')

/** Give the program facts of one participant: none unless the snapshot's `local` section keeps its program. */
function programFacts(snapshot: Snapshot, id: string): Pick<ProcessFacts, 'exe' | 'command'> {
  const program = snapshot.local?.programs.find((p) => p.participant === id)
  if (program === undefined) return {}
  const facts: Pick<ProcessFacts, 'exe' | 'command'> = {}
  if (program.exe !== null) facts.exe = program.exe
  const exeAlone = program.argv.length === 1 && program.argv[0] === program.exe
  if (program.argv.length > 0 && !exeAlone) facts.command = commandText(program.argv)
  return facts
}

function processBlock(snapshot: Snapshot, ids: readonly string[], settings: Settings): ProcessBlock | null {
  if (!settings.panelProcess) return null
  const processes = ids.map((id): ProcessFacts => {
    const p = snapshot.participants.find((q) => q.id === id)
    return {
      participant: id, name: processName(p, id), pid: p?.pid ?? null, host: p?.host ?? null, vendor: p?.vendor ?? '',
      ...programFacts(snapshot, id),
    }
  })
  return { processes, duplicate: ids.length >= 2 ? ids.length : null }
}

/** Group endpoints by topic into one entry each, keeping only the topics the cards show. */
function topicItems(snapshot: Snapshot, settings: Settings, side: 'publishers' | 'subscribers', owns: (end: Endpoint) => boolean): TopicItem[] {
  const items: TopicItem[] = []
  for (const topic of snapshot.topics) {
    if (!settings.infra && isInfraTopic(topic.name)) continue
    const ends = topic[side].filter(owns)
    if (ends.length === 0) continue
    items.push({ name: topic.name, type: distinct(ends.map((e) => e.type)), qos: qosOf(ends, settings), link: linkId('topic', topic.name) })
  }
  return byName(items)
}

/**
 * Find what stands for a card on the canvas: the card while it is open, else the box of its outermost folded frame;
 * null when the canvas draws neither, as for a card in a quiet list or no card at all.
 */
const standIn = (view: CardView, card: string | undefined): string | null =>
  card === undefined ? null : (view.drawnAs.get(card) ?? null)

const shownNode = (snapshot: Snapshot, settings: Settings, id: string) => {
  const node = snapshot.nodes.find((n) => n.id === id)
  return node !== undefined && (settings.infra || !hasHiddenSegment(node.id)) ? node : null
}

/**
 * List what a node panel shows: the node's processes, the topics it writes and reads with type, QoS and link id, and
 * the services and actions it serves and calls; null for a node the snapshot lacks.
 */
export function nodeFacts(snapshot: Snapshot, nodeId: string, settings: Settings): NodeFacts | null {
  const node = snapshot.nodes.find((n) => n.id === nodeId)
  if (node === undefined) return null
  const own = (end: Endpoint) => end.node === nodeId
  let services: Services | null = null
  if (settings.panelServices) {
    const shown = <T extends { name: string }>(list: T[]) => list.filter((item) => settings.infra || !hasHiddenSegment(item.name))
    const named = (list: { name: string; types: string[] }[]) => byName(list.map((item) => ({ name: item.name, type: item.types.join(', ') })))
    const linked = (list: { name: string; types: string[] }[]) => named(list).map((item) => ({ ...item, link: linkId('action', item.name) }))
    const servicesOf = shown(snapshot.services)
    const serviceItems = (list: Service[]) =>
      byName(list.map((s) => ({ name: s.name, type: s.types.join(', '), servers: s.servers, clients: s.clients })))
    const actionsOf = settings.actions ? shown(snapshot.actions) : []
    services = {
      serves: serviceItems(servicesOf.filter((s) => s.servers.includes(nodeId))),
      calls: serviceItems(servicesOf.filter((s) => s.clients.includes(nodeId))),
      actionsServed: linked(actionsOf.filter((a) => a.servers.includes(nodeId))),
      actionsCalled: linked(actionsOf.filter((a) => a.clients.includes(nodeId))),
    }
  }
  return {
    kind: 'node', id: node.id, namespace: node.namespace, process: processBlock(snapshot, node.participants, settings),
    publishes: topicItems(snapshot, settings, 'publishers', own), subscribes: topicItems(snapshot, settings, 'subscribers', own),
    services,
    tf: snapshot.topics.filter((t) => t.types.includes(TF_TYPE) && t.publishers.some(own)).map((t) => t.name).sort(compare),
  }
}

/**
 * List what a topic panel shows: every type, the link state of the view's entry, and each writer and reader with its
 * card title, process line and QoS; null for a topic the snapshot lacks.
 *
 * An endpoint of a node the cards hide (a hidden name while `infra` is off) is left out, as the cards leave it out.
 */
export function topicFacts(snapshot: Snapshot, name: string, settings: Settings, view: CardView): TopicFacts | null {
  const topic = snapshot.topics.find((t) => t.name === name)
  if (topic === undefined) return null
  const participants = new Map(snapshot.participants.map((p) => [p.id, p]))
  const ends = (list: Endpoint[]) => {
    const out: EndFacts[] = []
    for (const end of list) {
      let node: RosNode | null = null
      if (end.node !== null) {
        node = shownNode(snapshot, settings, end.node)
        if (node === null) continue
      }
      const p = participants.get(end.participant)
      out.push({
        title: cardTitle(settings, node, p, end.participant), target: standIn(view, view.cardOfEndpoint.get(end.id)),
        process: processLine(p, end.participant), qos: qosOf([end], settings),
      })
    }
    return out.sort((a, b) => compare(a.title, b.title))
  }
  const entry = view.topics.find((t) => t.id === linkId('topic', name))
  return {
    kind: 'topic', name: topic.name, types: topic.types, state: entry?.state ?? null,
    writers: ends(topic.publishers), readers: ends(topic.subscribers),
  }
}

function actionFacts(snapshot: Snapshot, kind: 'action' | 'service', name: string, settings: Settings, view: CardView): ActionFacts | ServiceFacts | null {
  const found = (kind === 'action' ? snapshot.actions : snapshot.services).find((a) => a.name === name)
  if (found === undefined) return null
  const refs = (ids: string[]) =>
    ids
      .map((id) => shownNode(snapshot, settings, id))
      .filter((n): n is RosNode => n !== null)
      .map((n): CardRef => ({ title: cardTitle(settings, n, undefined, ''), target: standIn(view, nodeCardId(n.id)) }))
      .sort((a, b) => compare(a.title, b.title))
  const facts = { name: found.name, types: found.types, servers: refs(found.servers), clients: refs(found.clients) }
  return kind === 'action' ? { kind, ...facts } : { kind, ...facts, clientIds: found.clients }
}

/** Name the nodes the cards show that match, as the cards title them, in name order. */
function nodeTitles(snapshot: Snapshot, settings: Settings, keep: (node: RosNode) => boolean): string[] {
  return snapshot.nodes
    .filter((n) => (settings.infra || !hasHiddenSegment(n.id)) && keep(n))
    .map((n) => cardTitle(settings, n, undefined, ''))
    .sort(compare)
}

/**
 * Name the topic the server taps for this page: the selected topic, or the status topic of a selected action.
 *
 * A topic is asked while `panelRate` or `panelMessage` is on. An action's status topic is asked while `panelMessage`
 * is on, as the goals block shows under it, and only when the action has a server to write the topic.
 */
export function askedTopic(facts: PanelFacts | null, settings: Settings): string | null {
  if (facts?.kind === 'topic') return settings.panelMessage || settings.panelRate ? facts.name : null
  if (facts?.kind === 'action') return settings.panelMessage && facts.servers.length > 0 ? `${facts.name}/_action/status` : null
  return null
}

/**
 * Read a selected id and list what the inspect panel shows for it: a node, a process card or box, a namespace box, a
 * topic, an action, a service, or the links of a pair line; null for an id the view does not hold.
 *
 * A row names the topic, else the action, else the service of its name whose entry in the view ends on the row's card.
 */
export function panelFacts(view: CardView, snapshot: Snapshot, selected: string, settings: Settings): PanelFacts | null {
  const topicOrAction = (kind: LinkKind, name: string) =>
    kind === 'topic' ? topicFacts(snapshot, name, settings, view) : actionFacts(snapshot, kind, name, settings, view)
  const parts = parseId(selected)
  if (parts.kind === 'link') {
    const entry = view.topics.find((t) => t.id === selected)
    return entry === undefined ? null : topicOrAction(entry.kind, entry.name)
  }
  if (parts.kind === 'row') {
    const { card: cardId, side, topic: name } = parts
    const card = view.cards.find((c) => c.id === cardId)
    if (!card?.rows.some((row) => row.state !== 'more' && row.side === side && row.topic === name)) return null
    const ends = (kind: LinkKind) => view.topics.some((t) => t.id === linkId(kind, name) && t.ends.includes(cardId))
    return topicOrAction(ends('topic') ? 'topic' : ends('service') && !ends('action') ? 'service' : 'action', name)
  }
  if (parts.kind === 'line') {
    const line = view.lines.find((l) => l.id === selected)
    if (line === undefined) return null
    if (line.kind !== 'pair') return topicOrAction(line.kind, line.links[0].topic)
    const title = (id: string) => view.cards.find((c) => c.id === id)?.title ?? view.boxes.find((b) => b.id === id)?.title ?? id
    const titleOfEnd = (id: string) => {
      const end = parseId(id)
      return end.kind === 'process-frame' ? processTitle(snapshot, end.participant) : title(id)
    }
    return {
      kind: 'pair', source: titleOfEnd(line.source), target: titleOfEnd(line.target),
      links: line.links.map((link) => ({ id: linkId(link.kind, link.topic), kind: link.kind, name: link.topic })),
    }
  }
  if (parts.kind === 'node-card' || parts.kind === 'process-card') {
    const card = view.cards.find((c) => c.id === selected)
    if (card === undefined) return null
    if (parts.kind === 'node-card') return nodeFacts(snapshot, parts.node, settings)
    const participant = parts.participant
    const own = (end: Endpoint) => end.node === null && end.participant === participant
    return {
      kind: 'process', id: participant, title: card.title, process: processBlock(snapshot, [participant], settings),
      publishes: topicItems(snapshot, settings, 'publishers', own), subscribes: topicItems(snapshot, settings, 'subscribers', own),
    }
  }
  const box = view.boxes.find((b) => b.id === selected)
  if (box === undefined) return null
  if (parts.kind === 'process-frame') {
    const participant = parts.participant
    return {
      kind: 'process-box', id: participant, title: processTitle(snapshot, participant), process: processBlock(snapshot, [participant], settings),
      nodes: nodeTitles(snapshot, settings, (n) => n.participants.includes(participant)),
    }
  }
  if (parts.kind !== 'namespace-frame') return null
  const namespace = parts.namespace
  return { kind: 'namespace', namespace, nodes: nodeTitles(snapshot, settings, (n) => n.namespace === namespace || n.namespace.startsWith(namespace + '/')) }
}

const processTitle = (snapshot: Snapshot, id: string) => processName(snapshot.participants.find((p) => p.id === id), id)
