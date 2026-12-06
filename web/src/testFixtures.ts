/**
 * Load the shared Python-generated fixtures, edit copies of them, build card views and check their layouts.
 *
 * Only test files import this module, and it ships in no build. A test file that imports another test file runs that
 * file's tests again, so every helper two test files share lives here.
 */
import { readFileSync } from 'node:fs'
import { expect } from 'vitest'
import { rowCentres } from './cardGeometry'
import { type CardLayout, type Rect, pageRects } from './cardLayout'
import { ColourRegistry, type CardView, allFrameIds, buildCards, foldedSet } from './cards'
import type { SocketLike } from './connection'
import { DEFAULTS, type Settings } from './settings'
import { OrderRegistry } from './order'
import type { Endpoint, ScanMessage, Snapshot, StartMessage } from './wire'

export function loadSnapshot(name: 'snapshot_small.json' | 'snapshot_300.json'): Snapshot {
  return JSON.parse(readFileSync(new URL(`../../tests/fixtures/${name}`, import.meta.url), 'utf8'))
}

export const clone = (snapshot: Snapshot): Snapshot => structuredClone(snapshot)

/** Load a scan message that `pixi run goldens` writes from a Python scan fixture, as `GET /api/scan` returns it. */
export function loadScan(name: 'scan_networks.json' | 'scan_zenoh.json' = 'scan_networks.json'): ScanMessage {
  return JSON.parse(readFileSync(new URL(`../../tests/fixtures/${name}`, import.meta.url), 'utf8'))
}

/** A `start` message as `GET /api/start` returns it: no address open, the shell on `dds:0`, three interfaces. */
export const START: StartMessage = JSON.parse(
  '{"type":"start","schema":1,"address":null,"shell":"dds:0","interfaces":[{"name":"eno1","physical":true},' +
    '{"name":"lo","physical":false},{"name":"docker0","physical":false}],"scan":true,"scan_seconds":10,' +
    '"version":"0.4.0"}',
)

/** Read one of the nine CDR samples the inspect spike saved, such as `chatter-0.cdr`, with its encapsulation header. */
export const sampleBytes = (name: string) =>
  new Uint8Array(readFileSync(new URL(`../../tests/fixtures/samples/${name}`, import.meta.url)))

export const chatterBytes = () => sampleBytes('chatter-0.cdr')

/** Build a `sample` frame as the server writes it: the header length as big-endian uint32, the header, the bytes. */
export function sampleFrame(header: object, bytes: Uint8Array, lengthOffset = 0): ArrayBuffer {
  const head = new TextEncoder().encode(JSON.stringify(header))
  const frame = new Uint8Array(4 + head.length + bytes.length)
  new DataView(frame.buffer).setUint32(0, head.length + lengthOffset, false)
  frame.set(head, 4)
  frame.set(bytes, 4 + head.length)
  return frame.buffer
}

/** A socket that the test opens and closes by hand; `made` holds every socket made since the test cleared it. */
export class FakeSocket implements SocketLike {
  static made: FakeSocket[] = []
  onopen: SocketLike['onopen'] = null
  onmessage: SocketLike['onmessage'] = null
  onclose: SocketLike['onclose'] = null
  constructor(public url: string) {
    FakeSocket.made.push(this)
  }
  close() {
    this.onclose?.({})
  }
}

/** A socket that records what the page sends and can be opened and closed by the test. */
export class SendingSocket extends FakeSocket {
  binaryType = 'blob'
  sent: string[] = []
  send(text: string) {
    this.sent.push(text)
  }
}

/**
 * Build the literal snapshot of the card tests: a controller process with two nodes, a viewer process with two, and a
 * simulator with endpoints and no node.
 *
 * Participants `P1` (`ctrl`, pid 100), `P2` (`viz`, pid 200) and `P3` (`sim`, pid 300). `/joint_states` (best effort)
 * runs from `/ctrl/broadcaster` to `/ctrl/manager` and `/viz`; `/lowstate` from `sim` to `/viz`; `/cmd` has a reader
 * only; `/ctrl/manager/activity` (transient local) and `stat1` to `stat4` have a writer only; `/parameter_events` is
 * written and read by the three nodes with topics. Action `/move` runs from client `/viz` to server `/ctrl/manager`.
 * `/viz_helper_123456789012` has no endpoint.
 */
export function cardSnapshot(): Snapshot {
  const participant = (id: string, pid: number, process_name: string) => ({ id, vendor: 'Cyclone DDS', host: 'robot', pid, process_name })
  const node = (id: string, participant: string) => {
    const cut = id.lastIndexOf('/')
    return { id, namespace: id.slice(0, cut) || '/', name: id.slice(cut + 1), participants: [participant] }
  }
  let serial = 0
  const end = (participant: string, nodeId: string | null, type: string, qos: Partial<Endpoint> = {}): Endpoint => ({
    id: `e${++serial}`, participant, node: nodeId, type, reliability: 'reliable', durability: 'volatile', ...qos,
  })
  const string = 'std_msgs/msg/String'
  const joint = 'sensor_msgs/msg/JointState'
  const params = 'rcl_interfaces/msg/ParameterEvent'
  const be = { reliability: 'best_effort' } as const
  const withParams = [['P1', '/ctrl/manager'], ['P1', '/ctrl/broadcaster'], ['P2', '/viz']] as const
  const stats = [1, 2, 3, 4].map((i) => ({
    name: `/ctrl/manager/stat${i}`, types: [string], publishers: [end('P1', '/ctrl/manager', string)], subscribers: [],
  }))
  return {
    type: 'snapshot',
    schema: 1,
    seq: 1,
    source: { transport: 'fake', domain: null },
    participants: [participant('P1', 100, 'ctrl'), participant('P2', 200, 'viz'), participant('P3', 300, 'sim')],
    nodes: [
      node('/ctrl/broadcaster', 'P1'),
      node('/ctrl/manager', 'P1'),
      node('/viz', 'P2'),
      node('/viz_helper_123456789012', 'P2'),
    ],
    topics: [
      { name: '/cmd', types: ['geometry_msgs/msg/Twist'], publishers: [], subscribers: [end('P1', '/ctrl/manager', 'geometry_msgs/msg/Twist')] },
      {
        name: '/ctrl/manager/activity', types: [string], subscribers: [],
        publishers: [end('P1', '/ctrl/manager', string, { durability: 'transient_local' })],
      },
      ...stats,
      {
        name: '/joint_states', types: [joint], publishers: [end('P1', '/ctrl/broadcaster', joint, be)],
        subscribers: [end('P1', '/ctrl/manager', joint, be), end('P2', '/viz', joint, be)],
      },
      {
        name: '/lowstate', types: ['unitree_go/msg/LowState'], publishers: [end('P3', null, 'unitree_go/msg/LowState')],
        subscribers: [end('P2', '/viz', 'unitree_go/msg/LowState')],
      },
      {
        name: '/parameter_events', types: [params],
        publishers: withParams.map(([p, n]) => end(p, n, params)),
        subscribers: withParams.map(([p, n]) => end(p, n, params)),
      },
    ],
    services: [],
    actions: [{ name: '/move', types: ['nav2_msgs/action/NavigateToPose'], servers: ['/ctrl/manager'], clients: ['/viz'] }],
  }
}

/** Fill every field that `patch` leaves out with its default. */
export const settingsWith = (patch: Partial<Settings> = {}): Settings => ({ ...DEFAULTS, ...patch })

/** What a test may set beside the settings: its own fold, or the registries a page keeps across snapshots. */
export type BuildOptions = { folded?: ReadonlySet<string>; order?: OrderRegistry; colours?: ColourRegistry }

/**
 * Build the card view of a snapshot, `cardSnapshot()` unless given, under the default settings changed by `patch`.
 *
 * The frames fold as the page folds them with no toggle, so the condensed view draws every process as a box; `folded`
 * names another fold. Each call gets a new `OrderRegistry` and `ColourRegistry` unless `order` and `colours` pass the
 * ones to share.
 */
export function build(patch: Partial<Settings> = {}, snapshot: Snapshot = cardSnapshot(), options: BuildOptions = {}): CardView {
  const settings = settingsWith(patch)
  // buildCards takes the toggles. `foldedSet` is its own inverse, so it turns the fold a test asks for into them.
  const toggled = options.folded === undefined ? new Set<string>() : foldedSet(allFrameIds(snapshot, settings), settings.view, options.folded)
  return buildCards(snapshot, settings, toggled, options.order ?? new OrderRegistry(), options.colours ?? new ColourRegistry())
}

/** Build the condensed card view, in which every frame is folded into a box, with `patch` on top. */
export const condensed = (patch: Partial<Settings> = {}, snapshot: Snapshot = cardSnapshot()) =>
  build({ view: 'condensed', ...patch }, snapshot)

/** Build the default card view of `cardSnapshot()`, with `folded` as the frames drawn as boxes. */
export const cards = (folded: ReadonlySet<string> = new Set()) => build({}, cardSnapshot(), { folded })

/** List the link ids of a view's topic entries, in the view's order. */
export const topicIds = (view: CardView) => view.topics.map((t) => t.id)

/** Name the four topics `/ctrl/manager` writes and nobody reads in `cardSnapshot()`. */
export const STATS = [1, 2, 3, 4].map((i) => `/ctrl/manager/stat${i}`)

/** Add node `/demo/late_node` to a copy of the small snapshot, as one more subscriber of `/chatter`. */
export function withLateNode(snapshot: Snapshot): Snapshot {
  const copy = clone(snapshot)
  const participant = '010f00000000000100000000000001c1'
  copy.participants.push({ id: participant, vendor: 'Fast DDS', host: 'fake-host', pid: 1001, process_name: 'late_node' })
  copy.participants.sort((a, b) => a.id.localeCompare(b.id))
  copy.nodes.push({ id: '/demo/late_node', namespace: '/demo', name: 'late_node', participants: [participant] })
  copy.nodes.sort((a, b) => a.id.localeCompare(b.id))
  const chatter = copy.topics.find((t) => t.name === '/chatter')!
  chatter.subscribers.push({
    id: '010f00000000000100000000' + '000001' + '04',
    participant,
    node: '/demo/late_node',
    type: 'std_msgs/msg/String',
    reliability: 'reliable',
    durability: 'volatile',
  })
  return copy
}

/**
 * Add one node to a namespace of a copy of a snapshot, with a new topic to a neighbour and two subscriptions there.
 *
 * The node `<namespace>/node_new` runs in its own new process. It writes `/topic_new`, read by the first other node of
 * the namespace, and reads the first two topics that a node of the namespace writes: three links in all.
 */
export function withOneMoreNode(snapshot: Snapshot, namespace = '/perception/unit0'): Snapshot {
  const s = clone(snapshot)
  const id = `${namespace}/node_new`
  const participant = '010fffff0000000000000000000001c1'
  const end = (n: number, kind: '03' | '04', type: string) => ({
    id: `010fffff0000000000000000${n.toString(16).padStart(6, '0')}${kind}`,
    participant, node: id, type, reliability: 'reliable' as const, durability: 'volatile' as const,
  })
  s.participants.push({ id: participant, vendor: 'Fast DDS', host: 'fake-host', pid: 2000, process_name: 'node_new' })
  s.nodes.push({ id, namespace, name: 'node_new', participants: [participant] })
  const neighbour = s.nodes.find((n) => n.namespace === namespace && n.id !== id)!
  s.topics.push({
    name: '/topic_new', types: ['std_msgs/msg/String'],
    publishers: [end(1, '03', 'std_msgs/msg/String')],
    subscribers: [{ ...end(2, '04', 'std_msgs/msg/String'), participant: neighbour.participants[0], node: neighbour.id }],
  })
  const local = s.topics.filter((t) => t.publishers.some((p) => p.node?.startsWith(namespace + '/'))).slice(0, 2)
  if (local.length !== 2) throw new Error(`${namespace} has ${local.length} written topics; the add needs 2`)
  local.forEach((t, i) => t.subscribers.push(end(3 + i, '04', t.types[0])))
  return s
}

/** Cut a copy of a snapshot to its first `count` nodes, with the endpoints and actions of those nodes only. */
export function firstNodes(snapshot: Snapshot, count: number): Snapshot {
  const s = clone(snapshot)
  s.nodes = s.nodes.slice(0, count)
  const kept = new Set(s.nodes.map((n) => n.id))
  const participants = new Set(s.nodes.flatMap((n) => n.participants))
  s.participants = s.participants.filter((p) => participants.has(p.id))
  const keep = (end: { node: string | null }) => end.node !== null && kept.has(end.node)
  s.topics = s.topics
    .map((t) => ({ ...t, publishers: t.publishers.filter(keep), subscribers: t.subscribers.filter(keep) }))
    .filter((t) => t.publishers.length + t.subscribers.length > 0)
  s.actions = s.actions
    .map((a) => ({ ...a, servers: a.servers.filter((n) => kept.has(n)), clients: a.clients.filter((n) => kept.has(n)) }))
    .filter((a) => a.servers.length + a.clients.length > 0)
  return s
}

/** Turn the layout's rectangles, each relative to its frame, into page rectangles. */
export function absolute(view: CardView, layout: CardLayout): Map<string, Rect> {
  return pageRects(view, layout)
}

const near = (p: { x: number; y: number }, q: { x: number; y: number }) => Math.hypot(p.x - q.x, p.y - q.y) <= 1

/** Check what W211 asks of any layout: every element boxed in its frame, no overlap, lines from row to row. */
export function checkLayout(view: CardView, layout: CardLayout) {
  const elements = [...view.cards, ...view.boxes, ...view.quiet]
  expect([...layout.rects.keys()].sort()).toEqual([...view.frames.map((f) => f.id), ...elements.map((e) => e.id)].sort())
  for (const e of elements) {
    const rect = layout.rects.get(e.id)!
    expect([rect.width, rect.height]).toEqual([e.width, e.height])
    if (e.frame === null) continue
    const frame = layout.rects.get(e.frame)!
    expect(rect.x).toBeGreaterThanOrEqual(0)
    expect(rect.y).toBeGreaterThanOrEqual(0)
    expect(rect.x + rect.width).toBeLessThanOrEqual(frame.width)
    expect(rect.y + rect.height).toBeLessThanOrEqual(frame.height)
  }
  const byFrame = new Map<string | null, Rect[]>()
  for (const e of elements) byFrame.set(e.frame, [...(byFrame.get(e.frame) ?? []), layout.rects.get(e.id)!])
  for (const rects of byFrame.values()) {
    for (const [i, a] of rects.entries()) {
      for (const b of rects.slice(i + 1)) {
        const apart = a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y
        expect(apart).toBe(true)
      }
    }
  }
  const abs = absolute(view, layout)
  const cards = new Map(view.cards.map((c) => [c.id, c]))
  const endOf = (id: string, port: string | null, side: 'in' | 'out') => {
    const r = abs.get(id)!
    const x = side === 'out' ? r.x + r.width : r.x
    if (port === null) return { x, y: r.y + r.height / 2 }
    const card = cards.get(id)!
    return { x, y: r.y + rowCentres(card, 'normal')[card.rows.findIndex((row) => row.port === port)] }
  }
  expect([...layout.routes.keys()].sort()).toEqual(view.lines.map((l) => l.id).sort())
  for (const line of view.lines) {
    const points = layout.routes.get(line.id)!.points
    expect(near(points[0], endOf(line.source, line.sourcePort, 'out'))).toBe(true)
    expect(near(points.at(-1)!, endOf(line.target, line.targetPort, 'in'))).toBe(true)
  }
  return abs
}
