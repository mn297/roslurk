/**
 * Turn a `tf` message into what the page shows of it: the TF table's rows, a transform's detail, the writers' list,
 * what a selection lights, and the pills on the writers' cards.
 *
 * `tfRows` lists the rows with their guides and cell texts, `dimRepeats` marks the cells that repeat the cell above,
 * `tfCounts` and `tfStateLine` write the tab strip's text, and `rpyOf` turns a quaternion into roll, pitch and yaw.
 * `tfDetail`, `writersOf`, `tfLit`, `tfBadges` and `tfTarget` serve the detail, the writers' list, the lights, the
 * cards and the doctor list. The snapshot names each writer's node and what it subscribes to. Nothing here imports
 * React, React Flow or elkjs.
 */
import type { CardView } from './cards'
import { processName } from './cards'
import { nodeCardId, processCardId } from './ids'
import { hzText } from './rates'
import { compare, plural } from './text'
import { INFRA_TOPICS, type Finding, type Snapshot, type TfMessage, type TfTransform, type TfTree } from './wire'

export const CLOCK_SKEW_S = 5 // s; a delay past this either way reads `clocks differ`, as under sim time
const MINUS = '−'
const DASH = '—'

/** Give roll, pitch and yaw in degrees of a quaternion `[x, y, z, w]`, by the ZYX rule of tf2's `getRPY`. */
export function rpyOf(q: readonly number[]): [number, number, number] {
  const [x, y, z, w] = q
  const sinPitch = Math.max(-1, Math.min(1, 2 * (w * y - z * x)))
  const deg = (radians: number) => (radians * 180) / Math.PI
  return [
    deg(Math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))),
    deg(Math.asin(sinPitch)),
    deg(Math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))),
  ]
}

/** Write a number with `digits` decimals and a true minus sign; `-0` reads `0`. */
export function signed(value: number, digits: number): string {
  const text = value.toFixed(digits)
  return Number(text) === 0 ? (0).toFixed(digits) : text.replace('-', MINUS)
}

/** The subject a TF finding gives a transform or a frame: `PARENT → CHILD` or `FRAME`, after `TREE: ` off tree `/`. */
export const tfSubject = (tree: string, text: string) => (tree === '/' ? text : `${tree}: ${text}`)
export const transformSubject = (tree: string, t: { parent: string; child: string }) => tfSubject(tree, `${t.parent} → ${t.child}`)
/** The id a TF row selects: `tf:TREE:PARENT>CHILD` for a transform, `tf:TREE:FRAME` for a root. */
export const transformId = (tree: string, t: { parent: string; child: string }) => `tf:${tree}:${t.parent}>${t.child}`
export const rootId = (tree: string, frame: string) => `tf:${tree}:${frame}`

/** What the page knows of one writer endpoint: its node, that node's process, or why it has none. */
export type WriterName = { endpoint: string | null; node: string | null; process: string | null; text: string; title: string | null }

/** Name the writers of a transform by the snapshot: a node name, `gone` when the snapshot lost it, `one of N` for none. */
export function writerNames(snapshot: Snapshot, t: TfTransform): WriterName[] {
  const topic = snapshot.topics.find((entry) => entry.name === t.topic)
  const participants = new Map(snapshot.participants.map((p) => [p.id, p]))
  return t.writers.map(({ endpoint }) => {
    if (endpoint === null) {
      const names = [...new Set((topic?.publishers ?? []).map((e) => e.node ?? e.participant))].sort(compare)
      return { endpoint, node: null, process: null, text: `one of ${topic?.publishers.length ?? 0}`, title: names.join(', ') || null }
    }
    const end = topic?.publishers.find((e) => e.id === endpoint)
    if (end === undefined || end.node === null) return { endpoint, node: null, process: null, text: 'gone', title: endpoint }
    return { endpoint, node: end.node, process: processName(participants.get(end.participant), end.participant), text: end.node, title: null }
  })
}

/** List the topics a node subscribes to, by name, with infrastructure topics only when `infra` is on. */
export function fedBy(node: string, snapshot: Snapshot, infra: boolean): string[] {
  return snapshot.topics
    .filter((topic) => topic.subscribers.some((e) => e.node === node) && (infra || !INFRA_TOPICS.has(topic.name)))
    .map((topic) => topic.name)
    .sort(compare)
}

/** A cell of the TF table, keyed as its column. */
export type CellKey = 'kind' | 'topic' | 'rate' | 'age' | 'delay' | 'writer' | 'fedBy' | 'x' | 'y' | 'z' | 'roll' | 'pitch' | 'yaw'
export type Pill = { text: string; severity: 'error' | 'warning' }

/** One row of the TF table: a tree's heading, a writer's group, a frame, or a transform under a writer. */
export type TfRow = {
  kind: 'tree' | 'group' | 'frame'
  id: string // a transform's or a root's selection id; `tree:NAME` or `group:NODE` for a heading
  tree: string
  group: string | null // the writer group in `writer` mode, else null
  frame: string // the frame cell's name: a frame, `parent → child` in `writer` mode, or the heading's text
  guide: string // the tree guide before the name; empty for a root, a heading and in `writer` mode
  depth: number
  fold: 'open' | 'folded' | null // the toggle of a frame with children; null without children
  transform: TfTransform | null // null for a root's row and a heading
  writers: WriterName[]
  cells: Record<CellKey, string>
  pills: Pill[]
  stale: boolean // a `tf-stale` finding names the transform
  severity: 'error' | 'warning' | null // the worst finding on the row
  dim: ReadonlySet<CellKey> // cells equal to the cell above in the same tree or group; set by `dimRepeats`
}

const EMPTY_CELLS: Record<CellKey, string> = {
  kind: '', topic: '', rate: '', age: '', delay: '', writer: '', fedBy: '', x: '', y: '', z: '', roll: '', pitch: '', yaw: '',
}

/** Write the cells of one transform, as the column table of R1258 says. */
function transformCells(t: TfTransform, writers: readonly WriterName[], snapshot: Snapshot, infra: boolean): Record<CellKey, string> {
  const hz = t.writers.map((w) => (w.hz === null ? DASH : hzText(w.hz).replace(' Hz', '')))
  const [roll, pitch, yaw] = rpyOf(t.q)
  const delay = t.delay === null ? DASH : Math.abs(t.delay) > CLOCK_SKEW_S ? 'clocks differ' : signed(Math.round(t.delay * 1000), 0)
  const fed = [...new Set(writers.flatMap((w) => (w.node === null ? [] : fedBy(w.node, snapshot, infra))))].sort(compare)
  return {
    kind: t.static ? 'static' : 'dynamic',
    topic: t.topic,
    rate: t.static || hz.every((text) => text === DASH) ? DASH : hz.join(' + '),
    age: t.static ? 'latched' : Math.round(t.age * 1000).toLocaleString('en-US'),
    delay,
    writer: writers.map((w) => w.text).join(', '),
    fedBy: fed.length === 0 ? DASH : fed.join(', '),
    x: signed(t.xyz[0], 3), y: signed(t.xyz[1], 3), z: signed(t.xyz[2], 3),
    roll: signed(roll, 1), pitch: signed(pitch, 1), yaw: signed(yaw, 1),
  }
}

/** The findings of one message by subject, so a row finds its own in one look. */
function findingsBySubject(findings: readonly Finding[]): Map<string, Finding[]> {
  const out = new Map<string, Finding[]>()
  for (const f of findings) out.set(f.subject, [...(out.get(f.subject) ?? []), f])
  return out
}

/** Give the pills of a transform row, errors first: `2 writers`, `2 parents`, `stale 12.4 s`. */
function transformPills(tree: string, t: TfTransform, found: Map<string, Finding[]>): Pill[] {
  const own = found.get(transformSubject(tree, t)) ?? []
  const child = (found.get(tfSubject(tree, t.child)) ?? []).filter((f) => f.check === 'tf-two-parents')
  const pills: Pill[] = []
  if (own.some((f) => f.check === 'tf-two-writers')) pills.push({ text: '2 writers', severity: 'error' })
  if (child.length > 0) pills.push({ text: '2 parents', severity: 'error' })
  if (own.some((f) => f.check === 'tf-stale')) pills.push({ text: `stale ${t.age.toFixed(1)} s`, severity: 'warning' })
  return pills
}

const worst = (pills: readonly Pill[]) =>
  pills.some((p) => p.severity === 'error') ? 'error' : pills.length > 0 ? 'warning' : null

/** Context `tfRows` needs beyond the message: the snapshot that names the writers, and whether `infra` is on. */
export type TfContext = { snapshot: Snapshot; infra: boolean }

function frameRow(tree: string, t: TfTransform, guide: string, depth: number, fold: TfRow['fold'], found: Map<string, Finding[]>,
  ctx: TfContext, group: string | null = null, frame = t.child): TfRow {
  const writers = writerNames(ctx.snapshot, t)
  const pills = transformPills(tree, t, found)
  return {
    kind: 'frame', id: transformId(tree, t), tree, group, frame, guide, depth, fold, transform: t, writers,
    cells: transformCells(t, writers, ctx.snapshot, ctx.infra), pills, stale: (found.get(transformSubject(tree, t)) ?? []).some((f) => f.check === 'tf-stale'),
    severity: worst(pills), dim: new Set(),
  }
}

/** List the frames of one tree in tree order: each root, then its children by name, a two-parent frame under each. */
function treeRows(tree: TfTree, folded: ReadonlySet<string>, found: Map<string, Finding[]>, ctx: TfContext): TfRow[] {
  const children = new Map<string, TfTransform[]>()
  for (const t of tree.transforms) children.set(t.parent, [...(children.get(t.parent) ?? []), t])
  for (const list of children.values()) list.sort((a, b) => compare(a.child, b.child))
  const rows: TfRow[] = []
  const fold = (frame: string): TfRow['fold'] => (children.has(frame) ? (folded.has(`${tree.name}:${frame}`) ? 'folded' : 'open') : null)
  const walk = (frame: string, prefix: string, depth: number, path: ReadonlySet<string>) => {
    if (folded.has(`${tree.name}:${frame}`)) return
    const kids = children.get(frame) ?? []
    kids.forEach((t, i) => {
      if (path.has(t.child)) return // a loop in the transforms; its frame is already above
      const last = i === kids.length - 1
      rows.push(frameRow(tree.name, t, prefix + (last ? '└─' : '├─'), depth, fold(t.child), found, ctx))
      walk(t.child, prefix + (last ? '  ' : '│ '), depth + 1, new Set([...path, t.child]))
    })
  }
  for (const root of tree.roots) {
    const pills: Pill[] = (found.get(tfSubject(tree.name, root)) ?? []).some((f) => f.check === 'tf-roots')
      ? [{ text: 'second root', severity: 'warning' }] : []
    rows.push({
      kind: 'frame', id: rootId(tree.name, root), tree: tree.name, group: null, frame: root, guide: '', depth: 0, fold: fold(root),
      transform: null, writers: [], cells: { ...EMPTY_CELLS, kind: 'root' }, pills, stale: false, severity: worst(pills), dim: new Set(),
    })
    walk(root, '', 1, new Set([root]))
  }
  return rows
}

const frameCount = (tree: TfTree) => new Set(tree.transforms.flatMap((t) => [t.parent, t.child])).size

/**
 * List the rows of the TF table.
 *
 * In `tree` mode each tree comes in message order, a tree other than `/` after a heading row; a folded frame's
 * subtree is left out (`folded` holds `TREE:FRAME` keys). In `writer` mode one group row per writer node, by name, then
 * each transform it writes, sorted; the transforms of no named writer come last, under `writer unknown`.
 */
export function tfRows(message: TfMessage, mode: 'tree' | 'writer', folded: ReadonlySet<string>, ctx: TfContext): TfRow[] {
  const found = findingsBySubject(message.findings)
  if (mode === 'tree') {
    return message.trees.flatMap((tree) => [
      ...(tree.name === '/' ? [] : [heading('tree', tree.name, `tree ${tree.name} · ${plural(frameCount(tree), 'frame')}`, tree.name)]),
      ...treeRows(tree, folded, found, ctx),
    ])
  }
  const groups = new Map<string, { process: string | null; rows: TfRow[] }>()
  const unknown: TfRow[] = []
  for (const tree of message.trees) {
    for (const t of tree.transforms) {
      const nodes = [...new Set(writerNames(ctx.snapshot, t).filter((w) => w.node !== null).map((w) => w.node!))]
      const frame = `${t.parent} → ${t.child}`
      if (nodes.length === 0) unknown.push(frameRow(tree.name, t, '', 0, null, found, ctx, '', frame))
      for (const node of nodes) {
        const group = groups.get(node) ?? { process: writerNames(ctx.snapshot, t).find((w) => w.node === node)!.process, rows: [] }
        group.rows.push(frameRow(tree.name, t, '', 0, null, found, ctx, node, frame))
        groups.set(node, group)
      }
    }
  }
  const byFrame = (a: TfRow, b: TfRow) => compare(a.frame, b.frame) || compare(a.tree, b.tree)
  const rows: TfRow[] = []
  for (const node of [...groups.keys()].sort(compare)) {
    const group = groups.get(node)!
    rows.push(heading('group', node, node, '', `process ${group.process ?? '?'} · writes ${group.rows.length}`))
    rows.push(...group.rows.sort(byFrame))
  }
  if (unknown.length > 0) rows.push(heading('group', '', 'writer unknown', ''), ...unknown.sort(byFrame))
  return rows
}

function heading(kind: 'tree' | 'group', key: string, text: string, tree: string, note = ''): TfRow {
  return {
    kind, id: `${kind}:${key}`, tree, group: kind === 'group' ? key : null, frame: text, guide: '', depth: 0, fold: null,
    transform: null, writers: [], cells: { ...EMPTY_CELLS, topic: note }, pills: [], stale: false, severity: null, dim: new Set(),
  }
}

const REPEATED: readonly CellKey[] = ['kind', 'topic', 'writer', 'fedBy']

/** Mark each Kind, Topic, Writer or Fed by cell that equals the cell above in the same tree or writer group. */
export function dimRepeats(rows: readonly TfRow[]): TfRow[] {
  return rows.map((row, i) => {
    const above = rows[i - 1]
    if (row.kind !== 'frame' || above === undefined || above.kind !== 'frame' || above.tree !== row.tree || above.group !== row.group) {
      return row.dim.size === 0 ? row : { ...row, dim: new Set() }
    }
    return { ...row, dim: new Set(REPEATED.filter((key) => row.cells[key] !== '' && row.cells[key] === above.cells[key])) }
  })
}

/** Write the strip's counts: `12 frames · 11 transforms · 4 writers`, writers counted by node. */
export function tfCounts(message: TfMessage, snapshot: Snapshot): string {
  const frames = message.trees.reduce((sum, tree) => sum + frameCount(tree), 0)
  const transforms = message.trees.reduce((sum, tree) => sum + tree.transforms.length, 0)
  const writers = new Set(message.trees.flatMap((tree) => tree.transforms.flatMap((t) =>
    writerNames(snapshot, t).filter((w) => w.endpoint !== null).map((w) => w.node ?? w.endpoint!))))
  return `${plural(frames, 'frame')} · ${plural(transforms, 'transform')} · ${plural(writers.size, 'writer')}`
}

/** Write the one line the TF tab shows instead of the table: before the first message, or while not `counting`. */
export function tfStateLine(message: TfMessage | null): string | null {
  switch (message?.state ?? 'waiting') {
    case 'counting': return null
    case 'no_topic': return 'no TF topic in this system'
    case 'off': return 'off: serve runs with --no-subscribe'
    case 'replay': return 'no taps in a replay'
    default: return 'waiting for /tf'
  }
}

/** Join names as a sentence does: `A`, `A and B`, `A, B and C`. */
function andJoin(names: readonly string[]): string {
  return names.length <= 1 ? (names[0] ?? '') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}

/** Write a quaternion part with at most 6 decimals and no trailing zero: `0`, `0.92388`, `−0.707107`. */
const qText = (value: number) => String(Number(value.toFixed(6))).replace('-', MINUS)

/** Map each publisher endpoint of the snapshot to its node, or null for one with no node. */
function nodeOfEndpoint(snapshot: Snapshot): Map<string, string | null> {
  return new Map(snapshot.topics.flatMap((topic) => topic.publishers.map((e) => [e.id, e.node] as const)))
}

/** One topic a writer node reads, with the nodes that write it. */
export type TfInput = { topic: string; from: string[] }
/** What feeds one writer of a transform: its inputs, the writer, its process, and the transform it writes on its topic. */
export type TfChain = { inputs: TfInput[]; writer: string; process: string | null; transform: string; topic: string }
export type TfNote = { check: string; severity: 'error' | 'warning'; text: string }
/** The detail of one TF row: its title, its lines, each writer's chain, a note per finding on it, and the readers line. */
export type TfDetailView = { title: string; lines: [string, string][]; chains: TfChain[]; notes: TfNote[]; readers: string }

const CHECK_ORDER = ['tf-two-writers', 'tf-two-parents', 'tf-roots', 'tf-stale']
const READERS_TAIL = 'Every tf2 listener reads the whole tree, so which frames a node looks up is not on the wire: roslurk shows who writes each transform, never who uses it.'

/** Write the readers line of a tree: its TF topics and how many distinct nodes read them. */
function readersLine(message: TfMessage, tree: string, snapshot: Snapshot): string {
  const names = message.topics.filter((t) => t.tree === tree).map((t) => t.name)
  const readers = new Set(snapshot.topics.filter((t) => names.includes(t.name))
    .flatMap((t) => t.subscribers.map((e) => e.node).filter((node): node is string => node !== null)))
  return `${andJoin(names)} are read by ${plural(readers.size, 'node')} here. ${READERS_TAIL}`
}

/** Count the frames of the subtree under `root`, the root included. */
function subtreeSize(tree: TfTree, root: string): number {
  const seen = new Set([root])
  const queue = [root]
  while (queue.length > 0) {
    const frame = queue.shift()!
    for (const t of tree.transforms) {
      if (t.parent !== frame || seen.has(t.child)) continue
      seen.add(t.child)
      queue.push(t.child)
    }
  }
  return seen.size
}

/** Write the note of one finding on a TF row, as R1261 words each check. */
function noteText(f: Finding, tree: TfTree, parent: string | null, ctx: TfContext, nodes: Map<string, string | null>): string {
  const writers = [...new Set(f.writers.map((e) => nodes.get(e) ?? e))].sort(compare)
  const [, rest] = splitSubject(f.subject)
  switch (f.check) {
    case 'tf-two-writers':
      return `${andJoin(writers)} both write this transform, so tf2 keeps whichever sample came last and the pose jumps between the two.`
    case 'tf-two-parents':
      return `${rest} is the child of ${f.related.join(' and of ')}; tf2 keeps the newest, so ${rest} jumps between two trees.`
    case 'tf-roots':
      return `${rest} has no parent, so no lookup joins its ${subtreeSize(tree, rest)} frames to ${f.related[0]}.`
    default: {
      const fed = [...new Set(writers.flatMap((node) => fedBy(node, ctx.snapshot, ctx.infra)))].sort(compare)
      const said = f.detail.charAt(0).toUpperCase() + f.detail.slice(1)
      return `${said}. A lookup through ${parent} fails with an extrapolation error. Look first at what feeds ${andJoin(writers)}: ${fed.join(', ') || DASH}.`
    }
  }
}

/** Split a TF finding's subject into its tree and the rest: `/cell: gripper_base` gives `/cell` and `gripper_base`. */
function splitSubject(subject: string): [string, string] {
  const at = subject.indexOf(': ')
  return subject.startsWith('/') && at > 0 ? [subject.slice(0, at), subject.slice(at + 2)] : ['/', subject]
}

/**
 * Give what a click on a TF finding selects: the transform of `tf-two-writers` and `tf-stale`, the child's first row of
 * `tf-two-parents` (under its first parent), the root's row of `tf-roots`; null for any other check.
 */
export function tfTarget(f: Finding): string | null {
  const [tree, rest] = splitSubject(f.subject)
  if (f.check === 'tf-two-parents') return f.related.length > 0 ? `tf:${tree}:${f.related[0]}>${rest}` : null
  if (f.check === 'tf-roots') return rootId(tree, rest)
  if (f.check !== 'tf-two-writers' && f.check !== 'tf-stale') return null
  const [parent, child] = rest.split(' → ')
  return child === undefined ? null : transformId(tree, { parent, child })
}

/** Tell whether a finding of the message belongs on a transform's row, or on a root's row when `t` is null. */
function onRow(f: Finding, tree: string, t: TfTransform | null, root: string): boolean {
  if (t === null) return f.check === 'tf-roots' && f.subject === tfSubject(tree, root)
  if (f.check === 'tf-two-parents') return f.subject === tfSubject(tree, t.child)
  return (f.check === 'tf-two-writers' || f.check === 'tf-stale') && f.subject === transformSubject(tree, t)
}

/** Give the detail of the transform or root a TF row id names, or null when the message holds no such row. */
export function tfDetail(message: TfMessage, id: string, ctx: TfContext): TfDetailView | null {
  const nodes = nodeOfEndpoint(ctx.snapshot)
  for (const tree of message.trees) {
    const t = tree.transforms.find((one) => transformId(tree.name, one) === id) ?? null
    const root = t === null ? tree.roots.find((frame) => rootId(tree.name, frame) === id) : undefined
    if (t === null && root === undefined) continue
    const notes = message.findings
      .filter((f) => onRow(f, tree.name, t, root ?? ''))
      .sort((a, b) => CHECK_ORDER.indexOf(a.check) - CHECK_ORDER.indexOf(b.check))
      .map((f) => ({ check: f.check, severity: f.severity === 'error' ? 'error' as const : 'warning' as const, text: noteText(f, tree, t?.parent ?? null, ctx, nodes) }))
    const readers = readersLine(message, tree.name, ctx.snapshot)
    if (t === null) return { title: root!, lines: [['Kind', 'root']], chains: [], notes, readers }
    const names = writerNames(ctx.snapshot, t)
    const cells = transformCells(t, names, ctx.snapshot, ctx.infra)
    const writer = names.map((w, i) => {
      const hz = t.writers[i].hz
      return t.static || hz === null ? w.text : `${w.text} at ${hzText(hz)}`
    }).join(', ')
    const transform = `${t.parent} → ${t.child}`
    const chains = names.filter((w) => w.node !== null).map((w) => ({
      inputs: fedBy(w.node!, ctx.snapshot, ctx.infra).map((topic) => ({
        topic,
        from: [...new Set(ctx.snapshot.topics.find((one) => one.name === topic)!.publishers.map((e) => e.node ?? e.participant))].sort(compare),
      })),
      writer: w.node!, process: w.process, transform: `${transform} on ${t.topic}`, topic: t.topic,
    }))
    return {
      title: transform,
      lines: [
        ['Topic', t.topic], ['Writer', writer], ['Age', t.static ? 'latched' : `${cells.age} ms`],
        ['Delay', cells.delay === DASH || cells.delay === 'clocks differ' ? cells.delay : `${cells.delay} ms`],
        ['xyz', `${cells.x} ${cells.y} ${cells.z} m`], ['rpy', `${cells.roll} ${cells.pitch} ${cells.yaw} deg`],
        ['q', t.q.map(qText).join(' ')],
      ],
      chains, notes, readers,
    }
  }
  return null
}

/** One writer node of the `Who writes what` list with its transforms; `node` null gathers those no named writer writes. */
export type TfWriterEntry = { node: string | null; transforms: string[] }

/** List each writer node, by name, with the transforms it writes in message order; `writer unknown` (null) last. */
export function writersOf(message: TfMessage, snapshot: Snapshot): TfWriterEntry[] {
  const byNode = new Map<string | null, string[]>()
  for (const tree of message.trees) {
    for (const t of tree.transforms) {
      const named = [...new Set(writerNames(snapshot, t).map((w) => w.node).filter((node): node is string => node !== null))]
      for (const node of named.length > 0 ? named : [null]) {
        const list = byNode.get(node) ?? []
        list.push(`${t.parent} → ${t.child}`)
        byNode.set(node, list)
      }
    }
  }
  const nodes = [...byNode.keys()].filter((node): node is string => node !== null).sort(compare)
  return [...nodes, ...(byNode.has(null) ? [null] : [])].map((node) => ({ node, transforms: byNode.get(node)! }))
}

/** Give the row ids of every transform a node writes, in any tree. */
function transformsOf(message: TfMessage, snapshot: Snapshot, node: string): string[] {
  return message.trees.flatMap((tree) => tree.transforms
    .filter((t) => writerNames(snapshot, t).some((w) => w.node === node))
    .map((t) => transformId(tree.name, t)))
}

/**
 * Collect what a selection lights by the TF rules: a transform lights its writers' cards, or the boxes that stand for
 * them, and the rows of every transform those writers write; a card lights the rows of the transforms its node writes.
 */
export function tfLit(selected: string, message: TfMessage, snapshot: Snapshot, view: CardView): Set<string> {
  const lit = new Set<string>()
  if (selected.startsWith('node:')) {
    for (const id of transformsOf(message, snapshot, selected.slice('node:'.length))) lit.add(id)
    return lit
  }
  for (const tree of message.trees) {
    const t = tree.transforms.find((one) => transformId(tree.name, one) === selected)
    if (t === undefined) continue
    for (const node of new Set(writerNames(snapshot, t).map((w) => w.node).filter((n): n is string => n !== null))) {
      const drawn = view.drawnAs.get(nodeCardId(node))
      if (drawn != null) lit.add(drawn)
      for (const id of transformsOf(message, snapshot, node)) lit.add(id)
    }
  }
  return lit
}

const BADGES: readonly [string, string][] = [['tf-two-writers', '2 writers'], ['tf-two-parents', '2 parents'], ['tf-stale', 'stale']]

/** Map each writer card a `tf-` finding names to its pills, one per check, errors first: `2 writers`, `2 parents`, `stale`. */
export function tfBadges(message: TfMessage, snapshot: Snapshot): Map<string, string[]> {
  const cardOf = new Map(snapshot.topics.flatMap((topic) => topic.publishers.map((e) =>
    [e.id, e.node !== null ? nodeCardId(e.node) : processCardId(e.participant)] as const)))
  const named = new Map<string, Set<string>>()
  for (const f of message.findings) {
    for (const end of f.writers) {
      const card = cardOf.get(end)
      if (card !== undefined) named.set(card, (named.get(card) ?? new Set()).add(f.check))
    }
  }
  const badges = new Map<string, string[]>()
  for (const [card, checks] of named) {
    const pills = BADGES.filter(([check]) => checks.has(check)).map(([, text]) => text)
    if (pills.length > 0) badges.set(card, pills)
  }
  return badges
}

/** One transform a node writes, as its node panel lists it: the row id, `parent → child`, `static` or its rate, its pills. */
export type NodeTransform = { id: string; text: string; rate: string; pills: Pill[] }

/** List the transforms a node writes, in message order, for its node panel (R1263). */
export function nodeTransforms(message: TfMessage, snapshot: Snapshot, node: string): NodeTransform[] {
  const found = findingsBySubject(message.findings)
  return message.trees.flatMap((tree) => tree.transforms.flatMap((t) => {
    const at = writerNames(snapshot, t).findIndex((w) => w.node === node)
    if (at < 0) return []
    const hz = t.writers[at].hz
    return [{
      id: transformId(tree.name, t), text: `${t.parent} → ${t.child}`,
      rate: t.static ? 'static' : hz === null ? DASH : hzText(hz), pills: transformPills(tree.name, t, found),
    }]
  }))
}
