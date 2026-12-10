import { expect, test } from 'vitest'
import { ColourRegistry, VIEW_FIELDS, allFrameIds, buildCards, foldedSet, isDashed, isDotted, processLine, processName, type CardView, type Row } from './cards'
import { nodeFacts, panelFacts } from './facts'
import { parseId } from './ids'
import { cardSelectionText as selectionName } from './selection'
import { legendEntries } from './legend'
import { CHOICES, DEFAULTS, type Settings } from './settings'
import { STATS, build, cardSnapshot, clone, condensed, loadSnapshot, settingsWith, topicIds } from './testFixtures'
import { OrderRegistry } from './order'
import type { Snapshot } from './wire'

const card = (view: CardView, id: string) => {
  const found = view.cards.find((c) => c.id === id)
  if (found === undefined) throw new Error(`no card ${id}`)
  return found
}
const rowsOf = (view: CardView, topic: string) =>
  view.cards.flatMap((c) => c.rows.filter((row) => row.topic === topic).map((row) => ({ card: c.id, ...row })))
const linesOf = (view: CardView, topic: string) => view.lines.filter((l) => l.links.some((link) => link.topic === topic))
const labels = (rows: Row[]) => rows.map((row) => row.label)
const side = (rows: Row[], s: Row['side']) => rows.filter((row) => row.side === s)

/** Add one writer `/viz` and `readers` reader nodes, each in its own process, as topic `name`. */
function withFanOut(snapshot: Snapshot, name: string, readers: number): Snapshot {
  const copy = clone(snapshot)
  const type = 'std_msgs/msg/String'
  copy.topics.push({
    name, types: [type],
    publishers: [{ id: `${name}-w`, participant: 'P2', node: '/viz', type, reliability: 'reliable', durability: 'volatile' }],
    subscribers: [],
  })
  const topic = copy.topics.at(-1)!
  for (let i = 1; i <= readers; i++) {
    const id = `/r${String(i).padStart(2, '0')}`
    if (!copy.nodes.some((n) => n.id === id)) {
      copy.participants.push({ id: `R${i}`, vendor: 'Cyclone DDS', host: 'robot', pid: 1000 + i, process_name: id.slice(1) })
      copy.nodes.push({ id, namespace: '/', name: id.slice(1), participants: [`R${i}`] })
    }
    const participant = copy.nodes.find((n) => n.id === id)!.participants[0]
    topic.subscribers.push({ id: `${name}-${i}`, participant, node: id, type, reliability: 'reliable', durability: 'volatile' })
  }
  return copy
}

test('W202 each visible link is linked, bus or loose', () => {
  const view = build()
  expect(rowsOf(view, '/joint_states').map((r) => [r.card, r.side, r.state])).toEqual([
    ['node:/ctrl/broadcaster', 'out', 'linked'],
    ['node:/ctrl/manager', 'in', 'linked'],
    ['node:/viz', 'in', 'linked'],
  ])
  expect(rowsOf(view, '/lowstate').map((r) => [r.card, r.side, r.state])).toEqual([
    ['node:/viz', 'in', 'linked'],
    ['proc:P3', 'out', 'linked'],
  ])
  expect(rowsOf(view, '/cmd').map((r) => r.state)).toEqual(['loose'])
  expect(rowsOf(view, '/ctrl/manager/activity').map((r) => r.state)).toEqual(['loose'])
  expect(rowsOf(view, '/parameter_events')).toEqual([])
  expect(linesOf(view, '/joint_states')).toHaveLength(2)

  const infra = build({ infra: true })
  const bus = rowsOf(infra, '/parameter_events')
  expect(new Set(bus.map((r) => r.card))).toEqual(new Set(['node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz']))
  expect(bus.every((r) => r.state === 'bus' && r.port === null)).toBe(true)
  expect(linesOf(infra, '/parameter_events')).toEqual([])

  expect(rowsOf(build({ actions: false }), '/move')).toEqual([])
})

test('W202 a link with 12 pairs stays linked and one with 13 is a bus', () => {
  const s = withFanOut(withFanOut(cardSnapshot(), '/wide12', 12), '/wide13', 13)
  const view = build({}, s)
  expect(rowsOf(view, '/wide12').every((r) => r.state === 'linked')).toBe(true)
  expect(rowsOf(view, '/wide12')).toHaveLength(13)
  expect(rowsOf(view, '/wide13').every((r) => r.state === 'bus')).toBe(true)
  expect(linesOf(view, '/wide12')).toHaveLength(12)
  expect(linesOf(view, '/wide13')).toEqual([])
})

test('W203 one card per node and per node-less process, in rows first, ordered by state then name', () => {
  const view = build()
  expect(view.cards.map((c) => c.id).sort()).toEqual([
    'node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz', 'node:/viz_helper_123456789012', 'proc:P3',
  ])
  const manager = card(view, 'node:/ctrl/manager')
  expect(side(manager.rows, 'in').map((r) => [r.topic, r.state])).toEqual([
    ['/joint_states', 'linked'], ['/move', 'linked'], ['/cmd', 'loose'],
  ])
  expect(side(manager.rows, 'out').map((r) => r.state)).toEqual(['loose', 'loose', 'loose', 'loose', 'loose'])
  expect(manager.rows.map((r) => r.side)).toEqual(['in', 'in', 'in', 'out', 'out', 'out', 'out', 'out'])
  expect(manager.counts).toBe('3 in · 5 out')
  expect(card(view, 'proc:P3').title).toBe('sim')
})

test('W204 a row carries its label, type and tags by relNames, showType, showQos and clip', () => {
  const manager = (patch: Partial<Settings> = {}) => card(build(patch), 'node:/ctrl/manager')
  const row = (rows: Row[], topic: string) => rows.find((r) => r.topic === topic)!
  const rows = manager().rows
  expect(row(rows, '/ctrl/manager/activity').label).toBe('~/activity')
  expect(row(manager({ relNames: false }).rows, '/ctrl/manager/activity').label).toBe('/ctrl/manager/activity')
  expect(row(rows, '/joint_states').type).toBe('JointState')
  expect(row(manager({ showType: false }).rows, '/joint_states').type).toBe('')
  expect(row(rows, '/joint_states').tags).toEqual(['BE'])
  expect(row(rows, '/move').tags).toEqual(['ACT'])
  expect(row(rows, '/ctrl/manager/activity').tags).toEqual(['TL'])
  expect(manager({ showQos: false }).rows.every((r) => r.tags.length === 0)).toBe(true)

  const s = cardSnapshot()
  const long = '/a_very_long_topic_name_that_goes_on_and_on_for_50'
  expect(long).toHaveLength(50)
  s.topics.push({ ...structuredClone(s.topics.find((t) => t.name === '/cmd')!), name: long })
  const label = (clip: Settings['clip']) => row(card(build({ clip }, s), 'node:/ctrl/manager').rows, long).label
  expect(label(34)).toHaveLength(34)
  expect(label(34)[16]).toBe('…')
  expect(label(34)).toBe(long.slice(0, 16) + '…' + long.slice(-17))
  expect(label(48)).toHaveLength(48)
  expect(label(0)).toBe(long)
})

test('W204 a card carries its title, process line and counts', () => {
  const noCounts = build({ showCounts: false })
  expect(card(noCounts, 'node:/ctrl/manager').counts).toBe('')
  const ns = build({ frameBy: 'namespace' })
  expect(card(ns, 'node:/ctrl/manager').title).toBe('manager')
  expect(card(build(), 'node:/ctrl/manager').title).toBe('ctrl/manager')
  expect(card(build({ frameBy: 'none' }), 'node:/viz').sub).toBe('viz · pid 200')
  expect(card(build({ frameBy: 'none', showProcess: false }), 'node:/viz').sub).toBeNull()
  const s = cardSnapshot()
  s.participants[1] = { ...s.participants[1], process_name: null, pid: null }
  expect(card(build({ frameBy: 'none' }, s), 'node:/viz').sub).toBe('P2')
})

test('W205 loose rows trim by loose, and counts stay', () => {
  const out = (loose: Settings['loose']) => side(card(build({ loose }), 'node:/ctrl/manager').rows, 'out')
  expect(labels(out('all'))).toEqual(['~/activity', '~/stat1', '~/stat2', '~/stat3', '~/stat4'])
  expect(labels(out('cap3'))).toEqual(['~/activity', '~/stat1', '~/stat2', '+2 more loose out'])
  expect(out('cap3').at(-1)).toMatchObject({ topic: '', state: 'more', port: null })
  expect(labels(out('count'))).toEqual(['5 loose out'])
  expect(out('hide')).toEqual([])
  const hidden = card(build({ loose: 'hide' }), 'node:/ctrl/manager')
  expect(labels(side(hidden.rows, 'in'))).toEqual(['/joint_states', '/move'])
  expect(hidden.counts).toBe('3 in · 5 out')
  expect(labels(side(card(build({ loose: 'cap3' }), 'node:/ctrl/manager').rows, 'in'))).toEqual(['/joint_states', '/move', '/cmd'])
})

test('W205 a quiet card stays as a header, merges into one list, or hides', () => {
  const helper = 'node:/viz_helper_123456789012'
  const kept = card(build(), helper)
  expect(kept.rows).toEqual([])
  expect(kept.height).toBe(kept.sub === null ? 21 : 36)

  expect(kept.frame).toBe('pg:P2')
  const merged = build({ quiet: 'merge' })
  expect(merged.cards.some((c) => c.id === helper)).toBe(false)
  expect(merged.quiet).toHaveLength(1)
  expect(merged.quiet[0]).toMatchObject({ id: 'quiet:pg:P2', frame: 'pg:P2', titles: ['viz_helper_123456789012'] })
  expect(merged.frames.map((f) => f.id)).toContain('pg:P2')
  expect(build({ quiet: 'merge', frameBy: 'none' }).quiet.map((q) => q.id)).toEqual(['quiet:root'])

  const hidden = build({ quiet: 'hide' })
  expect(hidden.cards.some((c) => c.id === helper)).toBe(false)
  expect(hidden.quiet).toEqual([])
  expect(hidden.frames.map((f) => f.id)).toEqual(['pg:P1'])
  expect(card(hidden, 'node:/viz')).toMatchObject({ frame: null, sub: 'viz · pid 200' })

  expect(card(build({ shortIds: true }), helper).title).toBe('viz_helper_…9012')
  expect(card(build({ shortIds: true }), 'node:/ctrl/manager').title).toBe('ctrl/manager')
})

test('W206 frames by process hold two or more nodes, by namespace nest, and none draws no frame', () => {
  const view = build()
  expect(view.frames.map((f) => f.id)).toEqual(['pg:P1', 'pg:P2'])
  expect(view.frames[0]).toMatchObject({ label: 'ctrl · pid 100', tail: '2 ROS nodes', parent: null })
  expect(card(view, 'node:/ctrl/manager')).toMatchObject({ frame: 'pg:P1', sub: null })
  expect(card(view, 'node:/viz').frame).toBe('pg:P2')
  expect(card(view, 'proc:P3').frame).toBeNull()
  expect(build({ showProcess: false }).frames[0].label).toBe('ctrl')

  const ns = build({ frameBy: 'namespace' })
  expect(ns.frames.map((f) => [f.id, f.label, f.tail])).toEqual([['ns:/ctrl', 'ctrl', '2 ROS nodes']])
  expect(ns.cards.filter((c) => c.frame === 'ns:/ctrl').map((c) => c.title)).toEqual(['broadcaster', 'manager'])
  expect(card(ns, 'node:/viz')).toMatchObject({ frame: null, sub: 'viz · pid 200' })

  const none = build({ frameBy: 'none' })
  expect(none.frames).toEqual([])
  expect(none.cards.every((c) => c.frame === null)).toBe(true)
})

test('W206 a node with two participants belongs to the first', () => {
  const s = cardSnapshot()
  s.nodes.find((n) => n.id === '/viz')!.participants = ['P1', 'P2']
  const view = build({}, s)
  expect(view.frames.map((f) => [f.id, f.tail])).toEqual([['pg:P1', '3 ROS nodes']])
  expect(card(view, 'node:/viz').frame).toBe('pg:P1')
})

test('W207 foldedSet folds a frame when the condensed view differs from its toggle', () => {
  expect(foldedSet(['a', 'b'], 'full', new Set(['b']))).toEqual(new Set(['b']))
  expect(foldedSet(['a', 'b'], 'condensed', new Set(['b']))).toEqual(new Set(['a']))
  expect(allFrameIds(cardSnapshot(), settingsWith())).toEqual(['pg:P1', 'pg:P2'])
  expect(allFrameIds(cardSnapshot(), settingsWith({ view: 'condensed' }))).toEqual(['pg:P1', 'pg:P2', 'pg:P3'])
})

test('W207 the condensed view draws one box per process with its node list and foot', () => {
  const view = condensed()
  expect(view.cards).toEqual([])
  expect(view.boxes.map((b) => b.id)).toEqual(['pg:P1', 'pg:P2', 'pg:P3'])
  const box = view.boxes[0]
  expect(box).toMatchObject({ title: 'ctrl · pid 100', frame: null, lines: ['ctrl/broadcaster', 'ctrl/manager'] })
  expect(box.foot).toEqual(['5 loose out · 1 loose in', '1 topic inside'])
  expect(condensed({ listNodes: false }).boxes[0].lines).toEqual(['2 ROS nodes'])
  expect(condensed({ loose: 'hide' }).boxes[0].foot).toEqual(['1 topic inside'])
  expect(condensed({ frameBy: 'none' }).boxes.map((b) => b.id)).toEqual(['pg:P1', 'pg:P2', 'pg:P3'])

  // A toggled process opens again as a frame, also around one card, so its toggle can fold it back.
  const settings = settingsWith({ view: 'condensed' })
  const opened = build(settings, cardSnapshot(), { folded: foldedSet(allFrameIds(cardSnapshot(), settings), 'condensed', new Set(['pg:P3'])) })
  expect(opened.frames.map((f) => f.id)).toEqual(['pg:P3'])
  expect(card(opened, 'proc:P3').frame).toBe('pg:P3')
})

test('W207 a folded namespace frame hides the frames inside it', () => {
  const s = cardSnapshot()
  s.nodes.push({ id: '/ctrl/sub/deep', namespace: '/ctrl/sub', name: 'deep', participants: ['P1'] })
  const settings = { frameBy: 'namespace' } as const
  expect(allFrameIds(s, settingsWith(settings))).toEqual(['ns:/ctrl', 'ns:/ctrl/sub'])
  const inner = build(settings, s, { folded: new Set(['ns:/ctrl/sub']) })
  expect(inner.frames.map((f) => f.id)).toEqual(['ns:/ctrl'])
  expect(inner.boxes.map((b) => [b.id, b.frame, b.lines])).toEqual([['ns:/ctrl/sub', 'ns:/ctrl', ['deep']]])
  const outer = build(settings, s, { folded: new Set(['ns:/ctrl', 'ns:/ctrl/sub']) })
  expect(outer.frames).toEqual([])
  expect(outer.boxes.map((b) => [b.id, b.lines])).toEqual([['ns:/ctrl', ['broadcaster', 'manager', 'deep']]])
})

test('W208 a linked pair between open cards is one port line, and a pair with a folded end joins a pair line', () => {
  const view = build()
  const fromBroadcaster = view.lines.filter((l) => l.sourcePort === 'node:/ctrl/broadcaster|out|/joint_states')
  expect(fromBroadcaster.map((l) => [l.kind, l.target, l.targetPort])).toEqual([
    ['topic', 'node:/ctrl/manager', 'node:/ctrl/manager|in|/joint_states'],
    ['topic', 'node:/viz', 'node:/viz|in|/joint_states'],
  ])
  expect(linesOf(view, '/move').map((l) => [l.id, l.kind])).toEqual([['line:action:/move:node:/viz>node:/ctrl/manager', 'action']])
  expect(linesOf(view, '/lowstate').map((l) => l.source)).toEqual(['proc:P3'])
  expect(linesOf(view, '/cmd')).toEqual([])
  expect(view.lines).toHaveLength(4)
  expect(rowsOf(view, '/joint_states').every((r) => r.port === `${r.card}|${r.side}|/joint_states`)).toBe(true)

  const folded = build({}, cardSnapshot(), { folded: new Set(['pg:P1']) })
  expect(folded.lines.map((l) => [l.id, l.links.map((link) => link.topic)])).toEqual([
    ['line:pair:node:/viz>pg:P1', ['/move']],
    ['line:pair:pg:P1>node:/viz', ['/joint_states']],
    ['line:topic:/lowstate:proc:P3>node:/viz', ['/lowstate']],
  ])
  expect(rowsOf(folded, '/joint_states')).toMatchObject([{ card: 'node:/viz', state: 'linked', port: null }])

  expect(condensed().lines.map((l) => l.id)).toEqual(['line:pair:pg:P1>pg:P2', 'line:pair:pg:P2>pg:P1', 'line:pair:pg:P3>pg:P2'])
})

test('W208 lineName sets which port lines carry their name; a pair line always lists its links', () => {
  const names = (lineName: Settings['lineName']) => build({ lineName }).lines.map((l) => l.name)
  expect(names('each')).toEqual(['room', 'room', 'room', 'room'])
  expect(build().lines.map((l) => l.id)).toEqual([
    'line:action:/move:node:/viz>node:/ctrl/manager',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/ctrl/manager',
    'line:topic:/joint_states:node:/ctrl/broadcaster>node:/viz',
    'line:topic:/lowstate:proc:P3>node:/viz',
  ])
  expect(names('once')).toEqual(['room', 'room', null, 'room'])
  expect(names('fit')).toEqual(['fit', 'fit', 'fit', 'fit'])
  expect(names('none')).toEqual([null, null, null, null])
  expect(condensed({ lineName: 'none' }).lines.every((l) => l.name === 'room')).toBe(true)
  expect(condensed().lines[0].links).toEqual([{ topic: '/joint_states', kind: 'topic', label: '/joint_states', type: 'JointState', tags: ['BE'] }])
})

test('W209 cards, frames, lines and rows take the colour of their key by colourBy', () => {
  const view = build()
  expect(card(view, 'node:/ctrl/manager').colour).toBe(0)
  expect(view.frames.map((f) => f.colour)).toEqual([0, 1])
  expect(card(view, 'proc:P3').colour).toBe(2)
  expect(linesOf(view, '/joint_states').map((l) => l.colour)).toEqual([0, 0])
  expect(rowsOf(view, '/lowstate').map((r) => r.colour)).toEqual([2, 2])
  expect(rowsOf(view, '/cmd').map((r) => r.colour)).toEqual([null])
  expect(view.swatches).toEqual([
    { colour: 0, key: 'ctrl · pid 100' }, { colour: 1, key: 'viz · pid 200' }, { colour: 2, key: 'sim · pid 300' },
  ])

  const colours = new ColourRegistry()
  const pkg = buildCards(cardSnapshot(), settingsWith({ colourBy: 'package' }), new Set(), new OrderRegistry(), colours)
  expect(pkg.cards.every((c) => c.colour === null)).toBe(true)
  expect(pkg.frames.every((f) => f.colour === null)).toBe(true)
  expect(colours.index('package', 'sensor_msgs')).toBe(0)
  expect(linesOf(pkg, '/joint_states').map((l) => l.colour)).toEqual([0, 0])
  expect(rowsOf(pkg, '/joint_states').map((r) => r.colour)).toEqual([0, 0, 0])

  const ns = build({ colourBy: 'namespace', frameBy: 'namespace' })
  expect(ns.frames.map((f) => f.colour)).toEqual([card(ns, 'node:/ctrl/manager').colour])

  const none = build({ colourBy: 'none' })
  const all = [...none.cards, ...none.frames, ...none.lines, ...none.cards.flatMap((c) => c.rows)]
  expect(all.every((e) => e.colour === null)).toBe(true)
  expect(none.swatches).toEqual([])
})

test('W209 a key keeps its index for the life of the page, and a key past the tenth is neutral', () => {
  const s: Snapshot = { ...cardSnapshot(), participants: [], nodes: [], topics: [], actions: [] }
  for (let i = 1; i <= 11; i++) {
    const id = `Q${String(i).padStart(2, '0')}`
    s.participants.push({ id, vendor: 'Cyclone DDS', host: 'robot', pid: i, process_name: id })
    s.nodes.push({ id: `/n${id}`, namespace: '/', name: `n${id}`, participants: [id] })
  }
  const colours = new ColourRegistry()
  buildCards(s, settingsWith(), new Set(), new OrderRegistry(), colours)
  expect(colours.index('process', 'Q10')).toBe(9)
  expect(colours.index('process', 'Q11')).toBeNull()

  const registry = new ColourRegistry()
  const order = new OrderRegistry()
  buildCards(cardSnapshot(), settingsWith(), new Set(), order, registry)
  const later = cardSnapshot()
  later.participants.push({ id: 'P0', vendor: 'Cyclone DDS', host: 'robot', pid: 50, process_name: 'big' })
  for (const name of ['a', 'b', 'c']) later.nodes.push({ id: `/big/${name}`, namespace: '/big', name, participants: ['P0'] })
  buildCards(later, settingsWith(), new Set(), order, registry)
  expect(['P1', 'P2', 'P3', 'P0'].map((key) => registry.index('process', key))).toEqual([0, 1, 2, 3])
})

test('W210 the same snapshot gives the same view, frames come first, and a new card ranks last', () => {
  const order = new OrderRegistry()
  const colours = new ColourRegistry()
  const settings = settingsWith({ frameBy: 'namespace' })
  const s = cardSnapshot()
  s.nodes.push({ id: '/ctrl/sub/deep', namespace: '/ctrl/sub', name: 'deep', participants: ['P1'] })
  const first = buildCards(s, settings, new Set(), order, colours)
  expect(buildCards(s, settings, new Set(), order, colours)).toEqual(first)
  expect(first.frames.map((f) => f.id)).toEqual(['ns:/ctrl', 'ns:/ctrl/sub'])
  const frameIds = first.frames.map((f) => f.id)
  for (const f of first.frames) if (f.parent !== null) expect(frameIds.indexOf(f.parent)).toBeLessThan(frameIds.indexOf(f.id))
  for (const c of first.cards) if (c.frame !== null) expect(frameIds).toContain(c.frame)

  const more = clone(s)
  more.nodes.push({ id: '/a_new', namespace: '/', name: 'a_new', participants: ['P3'] })
  const next = buildCards(more, settings, new Set(), order, colours)
  expect(next.cards.at(-1)!.id).toBe('node:/a_new')
  expect(next.cards.slice(0, -1).map((c) => c.id)).toEqual(first.cards.map((c) => c.id))
})

test('W210 a card is sized from its text at 6.82 px per character', () => {
  // Title 16 chars x 1.08 + counts 12 chars + 34 = 234 px beats the row: 13 + 10 + 10 chars + 12 + 2 chars + 30.
  expect(card(build({ showRate: false }), 'node:/ctrl/broadcaster')).toMatchObject({ width: 234, height: 21 + 12 + 16 + 4 })
  // With the rate slot, 8 px and 8 chars, the row beats the title: 25 chars + 52 px + 62.56 px = 285.06 px.
  expect(card(build(), 'node:/ctrl/broadcaster')).toMatchObject({ width: 286, height: 21 + 12 + 16 + 4 })
  expect(card(build({ density: 'compact' }), 'node:/ctrl/broadcaster').height).toBe(21 + 12 + 14 + 4)
  expect(card(build(), 'node:/ctrl/manager').height).toBe(21 + 12 + 8 * 16 + 5 + 4)
})

test('W210 buildCards on the 300-node fixture is stable, and records its time', () => {
  const big = loadSnapshot('snapshot_300.json')
  const order = new OrderRegistry()
  const colours = new ColourRegistry()
  const start = performance.now()
  const first = buildCards(big, settingsWith(), new Set(), order, colours)
  const ms = performance.now() - start
  console.log(`W210: buildCards on snapshot_300.json took ${ms.toFixed(1)} ms: ${first.cards.length} cards, ${first.lines.length} lines`)
  expect(buildCards(big, settingsWith(), new Set(), order, colours)).toEqual(first)
})

const topicEntry = (view: CardView, id: string) => {
  const found = view.topics.find((t) => t.id === id)
  if (found === undefined) throw new Error(`no topic entry ${id}`)
  return found
}

test('W220 the topic list holds one entry per topic and action with an end, whatever the fold and the row settings', () => {
  const view = build()
  expect(topicIds(view)).toEqual([
    'link:topic:/cmd', 'link:topic:/ctrl/manager/activity', ...STATS.map((name) => `link:topic:${name}`),
    'link:topic:/joint_states', 'link:topic:/lowstate', 'link:action:/move', 'link:topic:/parameter_events',
  ])
  expect(topicEntry(view, 'link:topic:/joint_states')).toEqual({
    id: 'link:topic:/joint_states', kind: 'topic', name: '/joint_states', types: ['sensor_msgs/msg/JointState'],
    state: 'linked', tags: ['BE'], writers: ['ctrl/broadcaster'], readers: ['ctrl/manager', 'viz'],
    ends: ['node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz'],
  })
  expect(topicEntry(view, 'link:topic:/cmd')).toMatchObject({ state: 'loose', tags: [], writers: [], readers: ['ctrl/manager'] })
  expect(topicEntry(view, 'link:topic:/ctrl/manager/activity')).toMatchObject({ state: 'loose', tags: ['TL'], writers: ['ctrl/manager'], readers: [] })
  expect(topicEntry(view, 'link:topic:/lowstate')).toMatchObject({ writers: ['sim'], readers: ['viz'], ends: ['node:/viz', 'proc:P3'] })
  expect(topicEntry(view, 'link:action:/move')).toMatchObject({
    kind: 'action', name: '/move', types: ['nav2_msgs/action/NavigateToPose'], state: 'linked', tags: ['ACT'],
    writers: ['viz'], readers: ['ctrl/manager'],
  })

  expect(topicEntry(build({ infra: true }), 'link:topic:/parameter_events')).toMatchObject({ state: 'bus' })
  expect(topicIds(build({ actions: false }))).toContain('link:action:/move') // R1241: the hide settings leave the table whole
  const rowLook = { loose: 'hide', quiet: 'hide', clip: 0, relNames: false, showType: false, showQos: false } as const
  expect(build(rowLook).topics).toEqual(view.topics)

  const folded = build({}, cardSnapshot(), { folded: new Set(['pg:P1']) })
  const withoutEnds = (v: CardView) => v.topics.map((t) => ({ ...t, ends: [] }))
  expect(withoutEnds(folded)).toEqual(withoutEnds(view))
  expect(topicEntry(folded, 'link:topic:/joint_states').ends).toEqual(['pg:P1', 'node:/viz'])
})

test('W224 a setting outside VIEW_FIELDS leaves the view and the legend equal, so the page keeps the view', () => {
  const fields = Object.keys(CHOICES) as (keyof Settings)[]
  const others = fields.filter((field) => !(VIEW_FIELDS as readonly string[]).includes(field))
  expect(others).toEqual([
    'linked', 'lineShape', 'layout', 'theme', 'font', 'focus', 'legend', 'hover', 'selectColour', 'search', 'table', 'tableState', 'tableType', 'tableWriters',
    'tableReaders', 'tableQos', 'tableRate', 'tableSort', 'tableDir', 'bottomTab', 'tfMode', 'minimap', 'minimapCorner', 'minimapSize', 'panel', 'panelWidth',
    'panelProcess', 'panelQos', 'panelServices', 'panelRate', 'panelMessage', 'panelType', 'panelCall', 'msgView', 'arrayCap', 'panelLit', 'slowAfter',
    'doctorMarks', 'doctorList', 'doctorBar', 'doctorMin', 'timeline', 'timelineSide', 'pastTint', 'pastNext', 'staleMarks',
  ])
  const base = build()
  const legend = legendEntries(base, DEFAULTS)
  for (const field of others) {
    for (const value of CHOICES[field]) {
      const patch = { [field]: value } as Partial<Settings>
      const view = build(patch)
      expect(view, `${field}=${value}`).toEqual(base)
      expect(legendEntries(view, settingsWith(patch)), `${field}=${value}`).toEqual(legend)
    }
  }
})

test('W1130 a process with no PID reads its id prefix, and its host only beside a PID', () => {
  const zid = 'b'.repeat(32)
  const zenoh = { id: zid, vendor: 'Zenoh', host: 'fake-host', pid: null, process_name: null }
  const withPid = { ...zenoh, pid: 1201 }
  const named = { ...withPid, process_name: 'talker' }
  expect([zenoh, withPid, named].map((p) => [processName(p, p.id), processLine(p, p.id)])).toEqual([
    ['bbbbbbbb', 'bbbbbbbb'], ['fake-host', 'fake-host · pid 1201'], ['talker', 'talker · pid 1201'],
  ])
  // `/viz` runs in the Zenoh process: every reference to its participant `P2` becomes the zid.
  const s: Snapshot = JSON.parse(JSON.stringify(cardSnapshot()).replaceAll('"P2"', `"${zid}"`))
  s.participants[1] = zenoh
  expect(card(build({ frameBy: 'none' }, s), 'node:/viz').sub).toBe('bbbbbbbb')
  expect(nodeFacts(s, '/viz', DEFAULTS)!.process).toEqual({
    processes: [{ participant: zid, name: 'bbbbbbbb', pid: null, host: 'fake-host', vendor: 'Zenoh' }], duplicate: null,
  })
})

/** `cardSnapshot()` with `/viz` calling `/plan` of `/ctrl/manager`, an unused `/reset`, and two parameter services. */
function withServices(): Snapshot {
  const copy = cardSnapshot()
  copy.services = [
    { name: '/ctrl/manager/get_parameters', types: ['rcl_interfaces/srv/GetParameters'], servers: ['/ctrl/manager'], clients: ['/viz'] },
    { name: '/plan', types: ['nav_msgs/srv/GetPlan'], servers: ['/ctrl/manager'], clients: ['/viz'] },
    { name: '/reset', types: ['std_srvs/srv/Trigger'], servers: ['/ctrl/broadcaster'], clients: [] },
  ]
  return copy
}

test('W1152 with services on, a service is a dotted link from its client to its server; off, the canvas is as before', () => {
  const snapshot = withServices()
  const { topics: _withTopics, ...off } = build({ services: false }, snapshot)
  const { topics: _plainTopics, ...plain } = build({ services: false })
  expect(off).toEqual(plain)
  expect(DEFAULTS.services).toBe(true)
  expect(VIEW_FIELDS).toContain('services')

  const view = build({ services: true }, snapshot)
  expect(rowsOf(view, '/plan').map((r) => [r.card, r.side, r.state, r.kind, r.tags])).toEqual([
    ['node:/ctrl/manager', 'in', 'linked', 'service', ['SRV']],
    ['node:/viz', 'out', 'linked', 'service', ['SRV']],
  ])
  expect(rowsOf(view, '/reset').map((r) => [r.card, r.side, r.state])).toEqual([['node:/ctrl/broadcaster', 'in', 'loose']])
  // A parameter service is infrastructure, as `roslurk ls` hides it.
  expect(rowsOf(view, '/ctrl/manager/get_parameters')).toEqual([])
  expect(rowsOf(build({ services: true, infra: true }, snapshot), '/ctrl/manager/get_parameters')).toHaveLength(2)

  const [line] = linesOf(view, '/plan')
  expect([line.id, line.kind, line.source, line.target]).toEqual([
    'line:service:/plan:node:/viz>node:/ctrl/manager', 'service', 'node:/viz', 'node:/ctrl/manager'])
  expect([isDotted(line), isDashed(line)]).toEqual([true, false])
  expect(linesOf(view, '/move').map((l) => [isDotted(l), isDashed(l)])).toEqual([[false, true]])
  // The table lists the parameter service too, though the canvas hides it (R1241).
  expect(view.topics.filter((t) => t.kind === 'service').map((t) => [t.id, t.state, t.types])).toEqual([
    ['link:service:/ctrl/manager/get_parameters', 'bus', ['rcl_interfaces/srv/GetParameters']],
    ['link:service:/plan', 'linked', ['nav_msgs/srv/GetPlan']], ['link:service:/reset', 'loose', ['std_srvs/srv/Trigger']]])
  const marks = legendEntries(view, settingsWith({ services: true })).map((entry) => entry.mark)
  expect(marks).toContain('SRV')
  expect(marks).toContain('dotted')
  expect(legendEntries(build({ services: false }), settingsWith({ services: false })).map((entry) => entry.mark)).not.toContain('dotted')
})

test('W1241 the topic list holds every topic, action and service, whatever services, actions and infra hide; its ends are drawn cards only', () => {
  const snapshot = withServices()
  // A ros2 CLI node behind a hidden segment calls /plan: the canvas draws no card for it while infra is off.
  snapshot.nodes.push({ id: '/_ros2cli_9', namespace: '/', name: '_ros2cli_9', participants: ['P2'] })
  snapshot.services.find((service) => service.name === '/plan')!.clients.push('/_ros2cli_9')
  const order = new OrderRegistry()
  const hidden = build({ services: false, actions: false, infra: false }, snapshot, { order })
  expect(topicIds(hidden)).toEqual(topicIds(build({ services: true, actions: true, infra: true }, snapshot)))
  expect(hidden.lines.filter((line) => line.kind === 'service' || line.kind === 'action')).toEqual([])
  expect(topicEntry(hidden, 'link:service:/plan')).toMatchObject({
    writers: ['viz', '_ros2cli_9'], readers: ['ctrl/manager'], ends: ['node:/ctrl/manager', 'node:/viz'],
  })
  expect(topicEntry(hidden, 'link:topic:/parameter_events').ends).toEqual(['node:/ctrl/broadcaster', 'node:/ctrl/manager', 'node:/viz'])
  // The table ranked no card the canvas does not draw: the hidden card's first rank comes after a new probe's.
  const next = order.rank('probe')
  expect(order.rank('node:/_ros2cli_9')).toBe(next + 1)
})

test('W1152 a click on a service line, row or table entry opens the service: types, servers and clients', () => {
  const snapshot = withServices()
  const settings = settingsWith({ services: true })
  const view = build({ services: true }, snapshot)
  const plan = {
    kind: 'service', name: '/plan', types: ['nav_msgs/srv/GetPlan'], clientIds: ['/viz'],
    servers: [{ title: 'ctrl/manager', target: 'node:/ctrl/manager' }], clients: [{ title: 'viz', target: 'node:/viz' }],
  }
  for (const id of ['link:service:/plan', 'node:/viz|out|/plan', 'line:service:/plan:node:/viz>node:/ctrl/manager']) {
    expect(panelFacts(view, snapshot, id, settings), id).toEqual(plan)
    expect(selectionName(view, snapshot, id), id).toEqual({ label: '/plan', detail: 'nav_msgs/srv/GetPlan' })
  }
  expect(parseId('link:service:/plan')).toEqual({ kind: 'link', link: 'service', name: '/plan' })
  expect(panelFacts(build(), snapshot, 'link:service:/plan', DEFAULTS)).toBeNull()
})

test('W1153 with showServices on, a card counts the services its node serves, and a folded box sums them', () => {
  const snapshot = withServices()
  const plain = build({}, snapshot)
  const view = build({ showServices: true }, snapshot)
  expect(DEFAULTS.showServices).toBe(false)
  expect(VIEW_FIELDS).toContain('showServices')
  // /plan; the parameter service counts only with infra on.
  expect(card(view, 'node:/ctrl/manager').counts).toBe(card(plain, 'node:/ctrl/manager').counts + ' · 1 srv')
  expect(card(view, 'node:/ctrl/broadcaster').counts).toBe(card(plain, 'node:/ctrl/broadcaster').counts + ' · 1 srv')
  expect(card(view, 'node:/viz').counts).toBe(card(plain, 'node:/viz').counts) // a client only
  expect(card(build({ showServices: true, infra: true }, snapshot), 'node:/ctrl/manager').counts).toMatch(/ · 2 srv$/)
  expect(card(build({ showServices: true, showCounts: false }, snapshot), 'node:/ctrl/manager').counts).toBe('1 srv')

  const folded = { folded: new Set(['pg:P1']) }
  const box = build({ showServices: true }, snapshot, folded).boxes.find((b) => b.id === 'pg:P1')!
  expect(box.foot).toEqual([...build({}, snapshot, folded).boxes.find((b) => b.id === 'pg:P1')!.foot, '2 services'])
})
