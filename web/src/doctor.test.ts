import ELK from 'elkjs/lib/elk.bundled.js'
import { afterEach, expect, test, vi } from 'vitest'
import { layoutCards } from './cardLayout'
import { ColourRegistry, buildCards } from './cards'
import { rowId } from './ids'
import {
  DUPLICATE_HOLD_MS, DoctorStore, checksOn, doctorFilters, findingTarget, holdDuplicates, markedIds, nameMatches,
  shownFindings, silentFindings, subjectKind, topicSeverities,
} from './doctor'
import { DEFAULTS, type Settings } from './settings'
import { build, cardSnapshot, clone, loadSnapshot, settingsWith } from './testFixtures'
import { OrderRegistry } from './order'
import { CHECKS, isDoctor, type DoctorMessage, type Endpoint, type Finding, type RateEntry, type Snapshot } from './wire'

// The message of SPEC-doctor's example, as `roslurk doctor --json` prints it for scenario_doctor.json.
const EXAMPLE =
  '{"type":"doctor","schema":1,"source":{"transport":"fake","domain":null},"checks":["reliability","durability","types","duplicate","no-server","unclaimed","near-name"],"counts":{"error":1,"warning":0,"info":1},"hidden":0,"findings":[{"check":"types","severity":"error","subject":"/scan","related":[],"writers":["010f0000000000000000000000000103"],"readers":["010f0000000000020000000000000104","010f0000000000040000000000000104"],"participants":[],"detail":"sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam"},{"check":"near-name","severity":"info","subject":"/joint_state","related":["/joint_states"],"writers":["010f0000000000050000000000000103"],"readers":["010f0000000000060000000000000104"],"participants":[],"detail":"no writer; written: /joint_states (one edit apart)"}]}'

const SEVERITY: Record<string, Finding['severity']> = {
  reliability: 'error', durability: 'error', types: 'error', duplicate: 'warning', unclaimed: 'info', 'near-name': 'info',
  'dead-end': 'info', silent: 'info',
}

const finding = (check: string, subject: string, more: Partial<Finding> = {}): Finding => ({
  check, severity: SEVERITY[check], subject, related: [], writers: [], readers: [], participants: [], detail: '', ...more,
})

const message = (findings: Finding[]): DoctorMessage => ({
  type: 'doctor', schema: 1, source: { transport: 'fake', domain: null },
  checks: ['reliability', 'durability', 'types', 'duplicate', 'unclaimed', 'near-name', 'dead-end'],
  counts: {
    error: findings.filter((f) => f.severity === 'error').length,
    warning: findings.filter((f) => f.severity === 'warning').length,
    info: findings.filter((f) => f.severity === 'info').length,
  },
  hidden: 0,
  findings,
})

const names = (findings: readonly Finding[]) => findings.map((f) => `${f.check} ${f.subject}`)

afterEach(() => {
  vi.useRealTimers()
})

test('W501 isDoctor takes the example message and refuses another schema, a rates message and a broken finding', () => {
  const example = JSON.parse(EXAMPLE)
  expect(isDoctor(example)).toBe(true)
  expect(isDoctor({ ...example, schema: 2 })).toBe(false)
  expect(isDoctor({
    type: 'rates', schema: 1, subscribing: true, subscribed: 0, budget: { msgs: 1, bytes: 1, readers: 1 }, used: { msgs: 0, bytes: 0 }, topics: [],
  })).toBe(false)
  expect(isDoctor({ ...example, findings: [{ ...example.findings[0], writers: null }] })).toBe(false)
  expect(isDoctor({ ...example, findings: [{ ...example.findings[0], severity: 'fatal' }] })).toBe(false)
  expect(isDoctor(null)).toBe(false)
})

test('W501 the store keeps the latest doctor message and tells its readers', () => {
  const store = new DoctorStore()
  let calls = 0
  store.subscribe(() => calls++)
  expect(store.latest()).toBeNull()
  expect(store.view()).toBeNull() // before the first message the page shows no doctor view
  const first = JSON.parse(EXAMPLE) as DoctorMessage
  store.set(first, 0)
  const second = message([])
  store.set(second, 1000)
  expect(store.latest()).toBe(second)
  expect(store.messages).toBe(2)
  expect(calls).toBe(2)
  expect(store.view()?.findings).toEqual([])
  store.stop()
})

test('W502 doctorFilters reads check, skip and ignore; an unknown check name stays and skip wins', () => {
  const ran = ['reliability', 'durability', 'types', 'duplicate', 'unclaimed', 'near-name', 'dead-end']
  const defaults = ['reliability', 'durability', 'types', 'duplicate', 'unclaimed', 'near-name', 'silent', 'slow']
  expect(doctorFilters('')).toEqual({ check: [], skip: [], ignore: [] })
  expect(checksOn(ran, doctorFilters(''))).toEqual(defaults)
  expect(checksOn(ran, doctorFilters('?check=dead-end'))).toEqual([...defaults.slice(0, 6), 'dead-end', 'silent', 'slow'])
  expect(checksOn(ran, doctorFilters('?skip=unclaimed,nosuch'))).toEqual(defaults.filter((c) => c !== 'unclaimed'))
  expect(doctorFilters('?check=nosuch&skip=other').check).toEqual(['nosuch'])
  expect(doctorFilters('?check=nosuch&skip=other').skip).toEqual(['other'])
  expect(checksOn(ran, doctorFilters('?check=nosuch'))).toEqual([...defaults, 'nosuch'])
  expect(checksOn(ran, doctorFilters('?check=dead-end&skip=dead-end,silent'))).toEqual([...defaults.slice(0, 6), 'slow'])
  expect(doctorFilters('?ignore=/joint_states,,joint').ignore).toEqual(['/joint_states', 'joint']) // an empty item is dropped
  expect(doctorFilters('?ignore=/a&ignore=/b').ignore).toEqual(['/a', '/b'])
})

test('W502 nameMatches gives the answer of query.name_matches on every pattern form', () => {
  // Each expected value is what `roslurk.query.name_matches` returns for the same name and pattern.
  const cases: [string, string, boolean][] = [
    ['/joint_states', '/joint_states', true], ['/joint_states', 'joint', true], ['/joint_state', '/joint_states', false],
    ['/perception/detector', '/perception', true], ['/perception2/x', '/perception', false], ['/chatter', '/chat', false],
    ['/demo/talker', 'talk', true], ['/robot/scan', '/robot/', true], ['/robot', '/robot//', false], ['/a/b', '/', true],
    ['/scan_raw', '*_raw', true], ['/scan_raw', '/*_raw', true], ['/a/b/c', '/a/*/c', true], ['/topic_1', '/topic_?', true],
    ['/topic_12', '/topic_?', false], ['/topic_a', '/topic_[abc]', true], ['/topic_d', '/topic_[!abc]', true],
    ['/topic_b', '/topic_[a-c]', true], ['/topic_-', '/topic_[a-]', true], ['/topic_x', '/topic_[z-a]', false],
    ['/topic_x', '/topic_[!z-a]', true], ['/topic_[]', '/topic_[]', true], ['/topic_]', '/topic_[]]', true],
    ['/x[y', '/x[y', true], ['/Joint', 'joint', false], ['/a\\b', 'a\\b', true], ['/topic_e', '/topic_[a-c-e]', true],
    ['/topic_-', '/topic_[a-c-e]', true], ['/topic_d', '/topic_[a-c-e]', false], ['/topic_^', '/topic_[^]', true],
    ['/topic_!', '/topic_[!]', false],
  ]
  for (const [name, pattern, expected] of cases) expect(nameMatches(name, pattern), `${name} ${pattern}`).toBe(expected)
})

test('W502 shownFindings keeps a finding by its check, the ignore patterns, the infrastructure rule and doctorMin, in order', () => {
  // One finding per check, out of order, plus an info finding on /rosout and an error on /tf_static.
  const all = message([
    finding('dead-end', '/joint_states'),
    finding('unclaimed', '/lowstate'),
    finding('near-name', '/joint_state', { related: ['/joint_states'] }),
    finding('duplicate', '/talker'),
    finding('unclaimed', '/rosout'),
    finding('types', '/scan'),
    finding('durability', '/tf_static'),
    finding('durability', '/map'),
    finding('reliability', '/cloud'),
  ])
  const silent = [finding('silent', '/odom')]
  const shown = (query: string, patch: Partial<Settings> = {}) =>
    names(shownFindings(all, silent, doctorFilters(query), settingsWith(patch), new Set()))

  expect(shown('')).toEqual([
    'reliability /cloud', 'durability /map', 'durability /tf_static', 'types /scan', 'duplicate /talker',
    'unclaimed /lowstate', 'near-name /joint_state', 'silent /odom',
  ])
  expect(shown('?check=dead-end')).toEqual([
    'reliability /cloud', 'durability /map', 'durability /tf_static', 'types /scan', 'duplicate /talker',
    'unclaimed /lowstate', 'near-name /joint_state', 'dead-end /joint_states', 'silent /odom',
  ])
  expect(shown('?skip=unclaimed,nosuch')).not.toContain('unclaimed /lowstate')
  expect(shown('?skip=unclaimed,nosuch')).toHaveLength(7)
  expect(shown('?check=dead-end&ignore=/joint_states')).not.toContain('near-name /joint_state') // by its related name
  expect(shown('?check=dead-end&ignore=/joint_states')).not.toContain('dead-end /joint_states') // by its subject
  expect(shown('?check=dead-end&ignore=joint').filter((f) => f.includes('joint'))).toEqual([])
  expect(shown('?ignore=/joint')).toContain('near-name /joint_state') // a leading slash matches whole name parts only

  expect(shown('', { infra: true })).toEqual([
    'reliability /cloud', 'durability /map', 'durability /tf_static', 'types /scan', 'duplicate /talker',
    'unclaimed /lowstate', 'unclaimed /rosout', 'near-name /joint_state', 'silent /odom',
  ])
  expect(shown('', { doctorMin: 'warning' })).toEqual([
    'reliability /cloud', 'durability /map', 'durability /tf_static', 'types /scan', 'duplicate /talker',
  ])
  expect(shown('', { doctorMin: 'error' })).toEqual(['reliability /cloud', 'durability /map', 'durability /tf_static', 'types /scan'])
  expect(names(shownFindings(all, silent, doctorFilters(''), settingsWith(), new Set(['/talker'])))).not.toContain('duplicate /talker')
})

test('W502 the infrastructure rule reads a duplicate subject as a node name and the rest as topic names', () => {
  const all = message([finding('duplicate', '/_ros2cli_123'), finding('duplicate', '/rosout'), finding('near-name', '/_hidden/x')])
  // A warning always stays; the info finding on a hidden name goes unless infra is on.
  expect(names(shownFindings(all, [], doctorFilters(''), settingsWith(), new Set()))).toEqual(['duplicate /_ros2cli_123', 'duplicate /rosout'])
  expect(names(shownFindings(all, [], doctorFilters(''), settingsWith({ infra: true }), new Set()))).toHaveLength(3)
})

test('W503 silentFindings gives one finding per silent topic with a volatile writer, naming those writers', () => {
  const snapshot = clone(cardSnapshot())
  const end = (id: string, node: string | null, qos: Partial<Endpoint> = {}): Endpoint => ({
    id, participant: node === null ? 'P3' : 'P2', node, type: 'std_msgs/msg/String', reliability: 'reliable', durability: 'volatile', ...qos,
  })
  const topic = (name: string, publishers: Endpoint[]) => ({ name, types: ['std_msgs/msg/String'], publishers, subscribers: [] })
  snapshot.topics.push(
    topic('/a', [end('a1', '/viz')]),
    topic('/b', [end('b1', '/viz', { durability: 'transient_local' }), end('b2', '/viz', { durability: 'transient_local' })]),
    topic('/c', [end('c1', '/viz')]),
    topic('/d', [end('d1', '/viz', { durability: 'transient_local' }), end('d2', null), end('d3', '/viz')]),
  )
  const entry = (topic: string, state: RateEntry['state']): RateEntry => ({ topic, state, hz: null, bytes_per_s: null, matched: null })
  expect(silentFindings(snapshot, [entry('/a', 'silent'), entry('/b', 'silent'), entry('/c', 'counting')])).toEqual([
    {
      check: 'silent', severity: 'info', subject: '/a', related: [], writers: ['a1'], readers: [], participants: [],
      detail: 'no message for 5 s from /viz',
    },
  ])
  // Only the volatile writers count; an endpoint with no node reads as `?` in the node list.
  const [d] = silentFindings(snapshot, [entry('/d', 'silent')])
  expect([d.writers, d.detail]).toEqual([['d2', 'd3'], 'no message for 5 s from /viz, ?'])
  expect(silentFindings(snapshot, [entry('/nosuch', 'silent')])).toEqual([])
})

test('W504 holdDuplicates holds a duplicate back until it has stood in every message for 25 s', () => {
  expect(DUPLICATE_HOLD_MS).toBe(25000)
  const withDuplicate = message([finding('duplicate', '/talker'), finding('types', '/scan')])
  const without = message([finding('types', '/scan')])
  let clock: ReadonlyMap<string, number> = new Map()
  const at = (msg: DoctorMessage, now: number) => {
    const result = holdDuplicates(clock, msg, now)
    clock = result.clock
    return [...result.held]
  }
  expect(at(withDuplicate, 0)).toEqual(['/talker'])
  expect(at(withDuplicate, 10_000)).toEqual(['/talker'])
  expect(at(withDuplicate, 24_900)).toEqual(['/talker'])
  expect(at(withDuplicate, 25_000)).toEqual([])
  expect(at(without, 30_000)).toEqual([]) // the gap resets its clock
  expect(clock.size).toBe(0)
  expect(at(withDuplicate, 31_000)).toEqual(['/talker'])
  expect(at(withDuplicate, 55_900)).toEqual(['/talker'])
  expect(at(withDuplicate, 56_000)).toEqual([])
})

test('W504 the store shows a held duplicate 25 s after its first message, with no message in between', () => {
  vi.useFakeTimers()
  vi.setSystemTime(0)
  const store = new DoctorStore()
  store.set(message([finding('duplicate', '/talker')]))
  expect(names(store.view()!.findings)).toEqual([])
  vi.advanceTimersByTime(24_999)
  expect(names(store.view()!.findings)).toEqual([])
  vi.advanceTimersByTime(1)
  expect(names(store.view()!.findings)).toEqual(['duplicate /talker'])
  store.stop()
})

/** Find the id of the endpoint of `node` (null for no node) on one side of a topic. */
function endId(snapshot: Snapshot, topic: string, side: 'publishers' | 'subscribers', node: string | null): string {
  const end = snapshot.topics.find((t) => t.name === topic)![side].find((e) => e.node === node)
  if (end === undefined) throw new Error(`no ${side} endpoint of ${node} on ${topic}`)
  return end.id
}

test('W505 markedIds marks the endpoint rows, the process card row, the duplicate title and both near-name topics, worst first', () => {
  const snapshot = cardSnapshot()
  const view = buildCards(snapshot, DEFAULTS, new Set(), new OrderRegistry(), new ColourRegistry())
  const findings = [
    finding('reliability', '/joint_states', {
      writers: [endId(snapshot, '/joint_states', 'publishers', '/ctrl/broadcaster')],
      readers: [endId(snapshot, '/joint_states', 'subscribers', '/viz')],
    }),
    finding('unclaimed', '/lowstate', { writers: [endId(snapshot, '/lowstate', 'publishers', null)], participants: ['P3'] }),
    finding('duplicate', '/viz', { participants: ['P2', 'P4'] }),
    finding('near-name', '/cmd', { related: ['/ctrl/manager/activity'] }),
    // An info finding on every row of /joint_states: two of them also carry the reliability error.
    finding('dead-end', '/joint_states'),
    // /parameter_events has no row while infra is off, so it marks nothing.
    finding('dead-end', '/parameter_events', { writers: [endId(snapshot, '/parameter_events', 'publishers', '/viz')] }),
  ]
  expect(Object.fromEntries(markedIds(view, snapshot, findings))).toEqual({
    'node:/ctrl/broadcaster|out|/joint_states': 'error',
    'node:/viz|in|/joint_states': 'error',
    'node:/ctrl/manager|in|/joint_states': 'info',
    'proc:P3|out|/lowstate': 'info',
    'node:/viz': 'warning',
    'node:/ctrl/manager|in|/cmd': 'info',
    'node:/ctrl/manager|out|/ctrl/manager/activity': 'info',
  })
  const withInfra = buildCards(snapshot, { ...DEFAULTS, infra: true }, new Set(), new OrderRegistry(), new ColourRegistry())
  expect(markedIds(withInfra, snapshot, findings.slice(-1)).get('node:/viz|out|/parameter_events')).toBe('info')
  // A folded frame draws its cards as one box, so the rows inside it carry no mark.
  const folded = buildCards(snapshot, DEFAULTS, new Set(['pg:P1']), new OrderRegistry(), new ColourRegistry())
  expect(markedIds(folded, snapshot, findings).has('node:/ctrl/broadcaster|out|/joint_states')).toBe(false)
})

test('W505 the store marks only while doctorMarks is on, from the shown findings', () => {
  const snapshot = cardSnapshot()
  const view = buildCards(snapshot, DEFAULTS, new Set(), new OrderRegistry(), new ColourRegistry())
  const store = new DoctorStore()
  const reliability = finding('reliability', '/joint_states', { writers: [endId(snapshot, '/joint_states', 'publishers', '/ctrl/broadcaster')] })
  store.set(message([reliability, finding('dead-end', '/cmd')]), 0)
  store.setInput({ view, snapshot, filters: doctorFilters(''), settings: DEFAULTS })
  expect(store.mark('node:/ctrl/broadcaster|out|/joint_states')).toBe('error')
  expect(store.mark('node:/ctrl/manager|in|/cmd')).toBeUndefined() // dead-end is off by default
  expect(store.view()!.marked).toEqual(['error'])
  store.setInput({ view, snapshot, filters: doctorFilters('?check=dead-end'), settings: DEFAULTS })
  expect(store.mark('node:/ctrl/manager|in|/cmd')).toBe('info')
  expect(store.view()!.marked).toEqual(['error', 'info'])
  store.setInput({ view, snapshot, filters: doctorFilters(''), settings: { ...DEFAULTS, doctorMarks: false } })
  expect(store.mark('node:/ctrl/broadcaster|out|/joint_states')).toBeUndefined()
  expect(store.view()!.marked).toEqual([])
  expect(names(store.view()!.findings)).toEqual(['reliability /joint_states']) // the list still holds it
  store.stop()
})

test('W508 every doctor setting on, with a message that names 50 topics, keeps the cards, the rows and the layout', async () => {
  const elk = new ELK()
  const off: Settings = { ...DEFAULTS, doctorMarks: false, doctorList: false, doctorBar: false, doctorMin: 'error' }
  const on: Settings = { ...DEFAULTS, doctorMarks: true, doctorList: true, doctorBar: true, doctorMin: 'info' }
  for (const snapshot of [loadSnapshot('snapshot_300.json'), cardSnapshot()]) {
    const named = snapshot.topics.filter((t) => t.publishers.length + t.subscribers.length > 0).slice(0, 50)
    const findings: Finding[] = named.map((t) => ({
      check: 'types', severity: 'error', subject: t.name, related: [], writers: t.publishers.map((e) => e.id),
      readers: t.subscribers.map((e) => e.id), participants: [], detail: '',
    }))
    const message: DoctorMessage = {
      type: 'doctor', schema: 1, source: snapshot.source, checks: ['types'], counts: { error: findings.length, warning: 0, info: 0 },
      hidden: 0, findings,
    }
    const before = buildCards(snapshot, off, new Set(), new OrderRegistry(), new ColourRegistry())
    const after = buildCards(snapshot, on, new Set(), new OrderRegistry(), new ColourRegistry())
    expect(after).toEqual(before)

    // The message does mark rows of this view, so the equal layout below is not an empty claim.
    const store = new DoctorStore()
    store.set(message, 0)
    store.setInput({ view: after, snapshot, filters: doctorFilters(''), settings: on })
    const rows = after.cards.flatMap((c) => c.rows.map((row) => ({ id: rowId(c.id, row), topic: row.topic })))
    const markedTopics = new Set(rows.filter((row) => store.mark(row.id) === 'error').map((row) => row.topic))
    const drawnTopics = new Set(rows.map((row) => row.topic).filter((topic) => named.some((t) => t.name === topic)))
    expect(markedTopics).toEqual(drawnTopics)
    expect(markedTopics.size).toBeGreaterThan(snapshot.topics.length > 50 ? 40 : 5)
    store.stop()

    const [a, b] = [await layoutCards(before, elk, 'normal'), await layoutCards(after, elk, 'normal')]
    expect([...b.rects]).toEqual([...a.rects])
    expect([...b.routes]).toEqual([...a.routes])
  }
}, 120_000)

// A check `doctor.py` may add before the page knows its name; the message lists it among the checks that ran.
const NOVEL = 'stale-qos'
const novel = (subject: string, more: Partial<Finding> = {}) => finding(NOVEL, subject, { severity: 'warning', ...more })
const withNovel = (findings: Finding[]): DoctorMessage => ({
  ...message(findings),
  checks: ['reliability', 'durability', NOVEL, 'types', 'duplicate', 'unclaimed', 'near-name', 'dead-end'],
})

test('W602 a finding of a check the page does not know is listed, counted and sorted by the message checks; skip drops it', () => {
  const all = withNovel([
    finding('types', '/scan'), novel('/lowstate'), finding('reliability', '/cloud'), novel('/cmd', { severity: 'error' }),
    finding('unclaimed', '/odom'), finding('other', '/x', { severity: 'error' }),
  ])
  const shown = (query: string) => names(shownFindings(all, [], doctorFilters(query), settingsWith(), new Set(), cardSnapshot()))
  expect(shown('')).toEqual([`reliability /cloud`, `${NOVEL} /cmd`, 'types /scan', `${NOVEL} /lowstate`, 'unclaimed /odom'])
  expect(shown(`?skip=${NOVEL}`)).toEqual(['reliability /cloud', 'types /scan', 'unclaimed /odom'])
  // A check the message does not list shows only when the URL names it.
  expect(shown('?check=other')).toContain('other /x')

  const store = new DoctorStore()
  store.set(all, 0)
  store.setInput({ view: build(), snapshot: cardSnapshot(), filters: doctorFilters(''), settings: DEFAULTS })
  expect(store.view()!.counts).toEqual({ error: 3, warning: 1, info: 1 })
  expect(store.view()!.kinds).toEqual(['topic', 'topic', 'topic', 'topic', 'topic'])
  store.stop()

  // An info finding of the new check follows the infrastructure rule of the name its subject has in the snapshot.
  const info = withNovel([novel('/parameter_events', { severity: 'info' }), novel('/viz', { severity: 'info' })])
  const infoShown = (patch: Partial<Settings>) => names(shownFindings(info, [], doctorFilters(''), settingsWith(patch), new Set(), cardSnapshot()))
  expect(infoShown({})).toEqual([`${NOVEL} /viz`])
  expect(infoShown({ infra: true })).toEqual([`${NOVEL} /parameter_events`, `${NOVEL} /viz`])
})

test('W603 subjectKind reads duplicate as a node and the other checks the page knows as topics; a new check names what the snapshot holds', () => {
  const s = cardSnapshot()
  expect(subjectKind(finding('duplicate', '/viz'), s)).toBe('node')
  expect(subjectKind(finding('duplicate', '/joint_states'), s)).toBe('node') // a known check keeps its kind
  expect(subjectKind(finding('near-name', '/viz'), s)).toBe('topic')
  expect(subjectKind(finding('silent', '/nowhere'), null)).toBe('topic')
  expect(subjectKind(finding('slow', '/move_action'), s)).toBeNull() // its subject is an action
  expect(subjectKind(novel('/joint_states'), s)).toBe('topic')
  expect(subjectKind(novel('/viz'), s)).toBe('node')
  expect(subjectKind(novel('/nowhere'), s)).toBeNull()
  expect(subjectKind(novel('/joint_states'), null)).toBeNull()
  const both = clone(s)
  both.nodes.push({ id: '/cmd', namespace: '/', name: 'cmd', participants: ['P2'] })
  expect(subjectKind(novel('/cmd'), both)).toBe('topic') // a topic wins over a node of the same name

  // A click on an entry selects what the kind names, as a click on that card or table row does.
  expect(findingTarget(finding('duplicate', '/viz'), 'node')).toBe('node:/viz')
  expect(findingTarget(finding('types', '/scan'), 'topic')).toBe('link:topic:/scan')
  expect(findingTarget(novel('/viz'), 'node')).toBe('node:/viz')
  expect(findingTarget(novel('/nowhere'), null)).toBeNull()
  expect(findingTarget(finding('slow', '/move_action'), null)).toBe('link:action:/move_action')
})

test('W604 markedIds marks the endpoint rows of a new check and the rows or the card title its subject names', () => {
  const snapshot = cardSnapshot()
  const view = buildCards(snapshot, DEFAULTS, new Set(), new OrderRegistry(), new ColourRegistry())
  const marks = (findings: Finding[]) => Object.fromEntries(markedIds(view, snapshot, findings))
  expect(marks([novel('/lowstate')])).toEqual({ 'proc:P3|out|/lowstate': 'warning', 'node:/viz|in|/lowstate': 'warning' })
  expect(marks([novel('/viz')])).toEqual({ 'node:/viz': 'warning' })
  const writer = endId(snapshot, '/joint_states', 'publishers', '/ctrl/broadcaster')
  expect(marks([novel('/nowhere', { writers: [writer] })])).toEqual({ 'node:/ctrl/broadcaster|out|/joint_states': 'warning' })
  // A known check marks as before: a reliability finding with no endpoint marks no row of its topic.
  expect(marks([finding('reliability', '/lowstate')])).toEqual({})
})

test('W952 nameMatches answers a long name against a many-star pattern in under 50 ms', () => {
  const name = '/' + 'a'.repeat(199)
  for (const pattern of ['*a'.repeat(11) + '*b', '/' + '*a'.repeat(30) + 'b', 'a?'.repeat(40) + '[!a]']) {
    const start = performance.now()
    expect(nameMatches(name, pattern), pattern).toBe(false)
    expect(performance.now() - start, pattern).toBeLessThan(50)
  }
  expect(nameMatches(name, '*a'.repeat(11))).toBe(true)
  expect(nameMatches(name, '/' + '*a'.repeat(30))).toBe(true)
  expect(nameMatches('/\u{1F600}x', '/?x')).toBe(true) // one `?` takes one code point, as Python reads one character
})

test('W1059 topicSeverities maps each topic a shown finding names to its severities, most severe first', () => {
  const findings = [
    finding('near-name', '/joint_state', { related: ['/joint_states'] }),
    finding('types', '/scan'),
    finding('unclaimed', '/scan'),
    finding('types', '/scan', { related: ['/elsewhere'] }), // a second error: once in the list; only near-name and dead-end relate
    finding('duplicate', '/talker'),
    finding('novel', '/odom', { severity: 'warning' }),
  ]
  const kinds = ['topic', 'topic', 'topic', 'topic', 'node', 'topic'] as const
  expect(topicSeverities(findings, kinds)).toEqual(new Map([
    ['/joint_state', ['info']], ['/joint_states', ['info']], ['/scan', ['error', 'info']], ['/odom', ['warning']],
  ]))

  const store = new DoctorStore()
  store.set(message(findings.slice(0, 2)), 0)
  store.setInput({ view: build(), snapshot: cardSnapshot(), filters: doctorFilters(''), settings: settingsWith({ doctorMarks: false }) })
  expect(store.view()!.topics.get('/scan')).toEqual(['error']) // the map holds while the marks are off
  store.stop()
})

test('W1151 a no-server finding marks the card of each client and selects the first; its subject is no topic and no node', () => {
  const snapshot = cardSnapshot()
  const view = buildCards(snapshot, DEFAULTS, new Set(), new OrderRegistry(), new ColourRegistry())
  const unserved: Finding = {
    check: 'no-server', severity: 'warning', subject: '/markers/get', related: ['/ctrl/broadcaster', '/viz'],
    writers: [], readers: [], participants: [], detail: 'service with no server; clients: /ctrl/broadcaster, /viz',
  }
  // A service may share its name with a topic; the check still names no topic row.
  expect(subjectKind({ ...unserved, subject: '/joint_states' }, snapshot)).toBeNull()
  expect(subjectKind(unserved, snapshot)).toBeNull()
  expect(findingTarget(unserved, null)).toBe('node:/ctrl/broadcaster')
  expect(Object.fromEntries(markedIds(view, snapshot, [unserved]))).toEqual({
    'node:/ctrl/broadcaster': 'warning', 'node:/viz': 'warning',
  })
  const shown = shownFindings(
    { ...message([unserved]), checks: [...CHECKS] }, [], doctorFilters(''), settingsWith(), new Set(), snapshot)
  expect(shown).toEqual([unserved])
  expect(shownFindings(
    { ...message([unserved]), checks: [...CHECKS] }, [], doctorFilters('?ignore=/viz'), settingsWith(), new Set(), snapshot,
  )).toEqual([])
})
