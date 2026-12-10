/**
 * Pick which of serve's doctor findings the page shows: the check and ignore lists of the URL, the page's own `silent`
 * check on the rates it already receives, the hold on a `duplicate`, and the store that every doctor view reads.
 *
 * The server sends every check's findings, `dead-end` and the infrastructure names included, after each snapshot, and
 * names the checks that ran. The page filters them here, so a change of its URL or settings needs no message, and a
 * check the page does not know shows like any other. Nothing here draws.
 */
import type { CardView } from './cards'
import { linkId, nodeCardId, rowId } from './ids'
import { DEFAULTS, type Settings } from './settings'
import { hasHiddenSegment, isInfraTopic } from './names'
import { CHECKS, QUIET_SECONDS, SEVERITIES, type DoctorMessage, type Endpoint, type Finding, type RateEntry, type Severity, type Snapshot } from './wire'
import { Emitter } from './emitter'
import type { RateStore } from './rates'
import { compare } from './text'
import { tfTarget } from './tf'

/** The check that only the page runs, on the rates it already receives. */
const SILENT = 'silent'
const SLOW = 'slow' // the page's check of the selected action's running goals (R1204), whose subject is the action
/** The checks whose subject kind the page knows: the CLI's and `silent`. */
const KNOWN: ReadonlySet<string> = new Set([...CHECKS, SILENT])
const NO_SERVER = 'no-server' // the check whose subject is a service or an action and whose `related` lists its client nodes
/** The checks of the TF tab, on while it is shown: serve runs them on the frame tree of its TF taps. */
const TF_CHECKS: readonly string[] = ['tf-two-writers', 'tf-two-parents', 'tf-roots', 'tf-stale']
/** The checks the page shows only when the URL's `check` names them, as `roslurk doctor` runs them only on `--check`. */
const OFF_BY_DEFAULT: ReadonlySet<string> = new Set(['dead-end'])

/**
 * ms a `duplicate` must stand in every doctor message before the page shows it: after a hard restart, an observer that
 * ran through it lists the old participant for about 20 s with Fast DDS and about 9 s with Cyclone DDS.
 */
export const DUPLICATE_HOLD_MS = 25000

/** The check, skip and ignore lists of the URL, each name as the URL holds it, known or not. */
export type DoctorFilters = { check: readonly string[]; skip: readonly string[]; ignore: readonly string[] }

/** Read one comma-list parameter, each repeat of it included, and drop the empty items. */
const listParam = (params: URLSearchParams, key: string) =>
  params.getAll(key).flatMap((value) => value.split(',')).filter((item) => item !== '')

/**
 * Read the URL's `check`, `skip` and `ignore` as the CLI reads `--check`, `--skip` and `--ignore`.
 *
 * A check name stays, known or not, so a check the page does not know can still be named. An empty item is dropped:
 * as an ignore pattern it would match every name.
 */
export function doctorFilters(query: string): DoctorFilters {
  const params = new URLSearchParams(query)
  return { check: listParam(params, 'check'), skip: listParam(params, 'skip'), ignore: listParam(params, 'ignore') }
}

/**
 * List the checks on, in the order findings sort by: the checks the message says ran, then `silent` and `slow`, then
 * the four `tf-` checks while `tf` says the TF tab is shown, then the other names of `check`; `dead-end` only when
 * `check` names it, and none that `skip` names, since `skip` wins.
 */
export function checksOn(ran: readonly string[], filters: DoctorFilters, tf = false): string[] {
  const named = new Set(filters.check)
  const skipped = new Set(filters.skip)
  return [...new Set([...ran, SILENT, SLOW, ...(tf ? TF_CHECKS : []), ...filters.check])].filter(
    (check) => (!OFF_BY_DEFAULT.has(check) || named.has(check)) && !skipped.has(check),
  )
}

/** What a finding's subject names on the page: a topic, a node, a TF row, or nothing the page draws, such as a service. */
export type SubjectKind = 'topic' | 'node' | 'transform' | null

/**
 * Tell what a finding's subject names: a node for `duplicate`, a TF row for a `tf-` check, nothing for `no-server`
 * and `slow`, whose subject is a service or an action, and a topic for every other check the page knows; for a check
 * it does not know, a topic of that name in the snapshot, else a node of that name, else nothing.
 */
export function subjectKind(finding: Finding, snapshot: Snapshot | null): SubjectKind {
  if (finding.check === 'duplicate') return 'node'
  if (TF_CHECKS.includes(finding.check)) return 'transform'
  if (finding.check === NO_SERVER || finding.check === SLOW) return null
  if (KNOWN.has(finding.check)) return 'topic'
  if (snapshot?.topics.some((topic) => topic.name === finding.subject)) return 'topic'
  if (snapshot?.nodes.some((node) => node.id === finding.subject)) return 'node'
  return null
}

/**
 * Name what a click on a finding selects: its node's card, its topic's table row, its TF row, the card of the first
 * client of a `no-server`, the link of a `slow` finding's action, or nothing for no kind.
 */
export function findingTarget(finding: Finding, kind: SubjectKind): string | null {
  if (kind === 'transform') return tfTarget(finding)
  if (finding.check === SLOW) return linkId('action', finding.subject)
  if (finding.check === NO_SERVER && finding.related.length > 0) return nodeCardId(finding.related[0])
  if (kind === 'node') return nodeCardId(finding.subject)
  return kind === 'topic' ? linkId('topic', finding.subject) : null
}

/** One step of a shell pattern: `*`, or a test of one code point (a plain character, `?` or a bracket set). */
type Token = { star: true } | { star: false; test: (code: number) => boolean }

const STAR: Token = { star: true }
const ANY: Token = { star: false, test: () => true }
const patterns = new Map<string, Token[]>()

/** Read a bracket set's body; a reversed range matches nothing, as in Python's `fnmatch`. */
function bracket(body: string[], negate: boolean): Token {
  const ranges: [number, number][] = []
  for (let k = 0; k < body.length; k++) {
    if (k + 2 < body.length && body[k + 1] === '-') {
      const [low, high] = [body[k].codePointAt(0)!, body[k + 2].codePointAt(0)!]
      if (low <= high) ranges.push([low, high])
      k += 2
    } else {
      const code = body[k].codePointAt(0)!
      ranges.push([code, code])
    }
  }
  const inSet = (code: number) => ranges.some(([low, high]) => low <= code && code <= high)
  return { star: false, test: negate ? (code) => !inSet(code) : inSet }
}

/** Read a shell pattern into tokens by the rules of Python's `fnmatch.translate`, once per pattern. */
function tokens(pattern: string): Token[] {
  const known = patterns.get(pattern)
  if (known !== undefined) return known
  const chars = [...pattern]
  const out: Token[] = []
  let i = 0
  while (i < chars.length) {
    const c = chars[i++]
    if (c === '*') {
      if (out[out.length - 1] !== STAR) out.push(STAR)
    } else if (c === '?') {
      out.push(ANY)
    } else if (c === '[') {
      // A `]` right after `[` or `[!` belongs to the set; with no closing `]`, the `[` is a plain character.
      let j = i
      if (j < chars.length && chars[j] === '!') j++
      if (j < chars.length && chars[j] === ']') j++
      while (j < chars.length && chars[j] !== ']') j++
      if (j >= chars.length) {
        out.push(literal(c))
        continue
      }
      const negate = chars[i] === '!'
      out.push(bracket(chars.slice(negate ? i + 1 : i, j), negate))
      i = j + 1
    } else {
      out.push(literal(c))
    }
  }
  patterns.set(pattern, out)
  return out
}

function literal(char: string): Token {
  const code = char.codePointAt(0)!
  return { star: false, test: (other) => other === code }
}

/**
 * Match a whole name against tokens. On a mismatch it returns to the last `*` only and lets it take one more code
 * point, so it takes at most name length times pattern length steps. A RegExp backtracks into every earlier `*`
 * instead: three many-star patterns on a 200-character name took about 100 s.
 */
function wholeMatch(pattern: Token[], name: string): boolean {
  const codes = [...name].map((c) => c.codePointAt(0)!)
  let t = 0
  let n = 0
  let star = -1 // the token index of the last `*` passed
  let resume = 0 // the name index that `*` takes up to, exclusive
  while (n < codes.length) {
    const token = pattern[t]
    if (token?.star) {
      star = t++
      resume = n
    } else if (token !== undefined && token.test(codes[n])) {
      t++
      n++
    } else if (star >= 0) {
      t = star + 1
      n = ++resume
    } else {
      return false
    }
  }
  while (pattern[t]?.star) t++
  return t === pattern.length
}

/**
 * Match a name by the name rule of `roslurk ls`: a pattern with a leading `/` matches at name-part boundaries, any
 * other pattern anywhere in the name; `*`, `?` and `[...]` work as in Python's `fnmatch.fnmatchcase`.
 */
export function nameMatches(name: string, pattern: string): boolean {
  if (pattern.startsWith('/')) {
    return wholeMatch(tokens(pattern), name) || wholeMatch(tokens(pattern.replace(/\/+$/, '') + '/*'), name)
  }
  return wholeMatch(tokens(`*${pattern}*`), name)
}

const RANK: Record<Severity, number> = { error: 0, warning: 1, info: 2 }

/** Tell whether a finding's subject belongs to ROS itself: by the hidden-name rule for a node, else by the topic rule. */
const onInfrastructure = (finding: Finding, snapshot: Snapshot | null) =>
  subjectKind(finding, snapshot) === 'node' ? hasHiddenSegment(finding.subject) : isInfraTopic(finding.subject)

/**
 * List the findings the page shows, most severe first, then by check in `checksOn` order, then by subject.
 *
 * A finding shows when its check is on, neither its subject nor a related name matches an ignore pattern, it is an
 * error or a warning or its subject is not infrastructure or `infra` is on, its severity is at or above `doctorMin`,
 * and it is not a duplicate in `held`. `snapshot` tells the kind of a subject of a check the page does not know.
 */
export function shownFindings(
  message: DoctorMessage, silent: readonly Finding[], filters: DoctorFilters,
  settings: Pick<Settings, 'infra' | 'doctorMin'> & Partial<Pick<Settings, 'table' | 'bottomTab'>>, held: ReadonlySet<string>,
  snapshot: Snapshot | null = null,
): Finding[] {
  const checks = checksOn(message.checks, filters, (settings.table ?? true) && settings.bottomTab === 'tf')
  const on = new Set(checks)
  const ignored = (finding: Finding) =>
    [finding.subject, ...finding.related].some((name) => filters.ignore.some((pattern) => nameMatches(name, pattern)))
  const kept = [...message.findings, ...silent].filter((finding) =>
    on.has(finding.check) &&
    !ignored(finding) &&
    (finding.severity !== 'info' || settings.infra || !onInfrastructure(finding, snapshot)) &&
    RANK[finding.severity] <= RANK[settings.doctorMin] &&
    !(finding.check === 'duplicate' && held.has(finding.subject)))
  const rankOf = new Map(checks.map((check, i) => [check, i]))
  const checkRank = (finding: Finding) => rankOf.get(finding.check) ?? rankOf.size
  return kept.sort((a, b) => RANK[a.severity] - RANK[b.severity] || checkRank(a) - checkRank(b) || compare(a.subject, b.subject))
}

/** Join the distinct node ids of some endpoints as `roslurk doctor` does: sorted, `?` for no node, ` (+N)` after three. */
function nodeList(ends: readonly Endpoint[]): string {
  const ids = [...new Set(ends.map((end) => end.node ?? '?'))].sort(compare)
  if (ids.length === 0) return '-'
  return ids.slice(0, 3).join(', ') + (ids.length > 3 ? ` (+${ids.length - 3})` : '')
}

/**
 * Find each topic whose rate entry reads `silent` and that has a volatile writer, as one info finding that names those
 * writers. A writer that keeps its last message for late readers may have sent its one message before the tap opened,
 * so a topic with only such writers gets none. The entries come from the rates the page already receives; this opens
 * no tap.
 */
export function silentFindings(snapshot: Snapshot, rates: readonly RateEntry[]): Finding[] {
  const silent = new Set(rates.filter((entry) => entry.state === 'silent').map((entry) => entry.topic))
  const found: Finding[] = []
  for (const topic of snapshot.topics) {
    if (!silent.has(topic.name)) continue
    const writers = topic.publishers.filter((end) => end.durability === 'volatile')
    if (writers.length === 0) continue
    found.push({
      check: SILENT, severity: 'info', subject: topic.name, related: [], writers: writers.map((end) => end.id).sort(compare),
      readers: [], participants: [], detail: `no message for ${QUIET_SECONDS} s from ${nodeList(writers)}`,
    })
  }
  return found
}

/** Map each duplicate subject to the ms of the first message of its unbroken run of messages. */
export type HoldClock = ReadonlyMap<string, number>

/**
 * Advance the duplicate clock by one doctor message at `now`, and list the duplicates still held back.
 *
 * A duplicate's clock starts at the first message that holds it and restarts after a message without it. It is held
 * until `DUPLICATE_HOLD_MS` have passed on its clock. Called again with the same message at a later `now`, it releases
 * what that time releases.
 */
export function holdDuplicates(
  clock: HoldClock, message: DoctorMessage, now: number,
): { clock: Map<string, number>; held: Set<string> } {
  const next = new Map<string, number>()
  const held = new Set<string>()
  for (const finding of message.findings) {
    if (finding.check !== 'duplicate') continue
    const since = clock.get(finding.subject) ?? now
    next.set(finding.subject, since)
    if (now - since < DUPLICATE_HOLD_MS) held.add(finding.subject)
  }
  return { clock: next, held }
}

/**
 * Give each row and card title of the view that a finding names the worst severity of the findings that name it.
 *
 * A writer or reader marks its own row: an `out` row for a writer, an `in` row for a reader, on its node's card or, for
 * an endpoint with no node, on its process card. A `duplicate` marks its node's card title, keyed by the card id, and
 * a `no-server` the card title of each client. A
 * `near-name` and a `dead-end` mark every row of the subject and of each related topic. A check the page does not
 * know marks by `subjectKind`: every row of a topic subject, or the card title of a node subject. An id the view does
 * not draw, such as a row inside a folded frame, gets no mark.
 */
export function markedIds(view: CardView, snapshot: Snapshot, findings: readonly Finding[]): Map<string, Severity> {
  const drawn = new Set<string>()
  for (const card of view.cards) {
    drawn.add(card.id)
    for (const row of card.rows) if (row.state !== 'more') drawn.add(rowId(card.id, row))
  }
  const rowOfEnd = new Map<string, string>()
  const rowsOfTopic = new Map<string, string[]>()
  for (const topic of snapshot.topics) {
    const rows: string[] = []
    for (const [ends, side] of [[topic.publishers, 'out'], [topic.subscribers, 'in']] as const) {
      for (const end of ends) {
        const card = view.cardOfEndpoint.get(end.id)
        if (card === undefined) continue // an endpoint of a topic or a node the view leaves out
        const id = rowId(card, { side, topic: topic.name })
        rowOfEnd.set(end.id, id)
        rows.push(id)
      }
    }
    rowsOfTopic.set(topic.name, rows)
  }
  const marks = new Map<string, Severity>()
  const mark = (id: string | undefined, severity: Severity) => {
    if (id === undefined || !drawn.has(id)) return
    const old = marks.get(id)
    if (old === undefined || RANK[severity] < RANK[old]) marks.set(id, severity)
  }
  for (const finding of findings) {
    for (const end of [...finding.writers, ...finding.readers]) mark(rowOfEnd.get(end), finding.severity)
    const kind = subjectKind(finding, snapshot)
    if (kind === 'node') mark(nodeCardId(finding.subject), finding.severity)
    if (finding.check === NO_SERVER) for (const client of finding.related) mark(nodeCardId(client), finding.severity)
    const topics = finding.check === 'near-name' || finding.check === 'dead-end'
      ? [finding.subject, ...finding.related]
      : !KNOWN.has(finding.check) && kind === 'topic' ? [finding.subject] : []
    for (const name of topics) for (const id of rowsOfTopic.get(name) ?? []) mark(id, finding.severity)
  }
  return marks
}

/**
 * Map each topic name the shown findings name to their severities, most severe first, each once.
 *
 * A finding names its subject when that is a topic, and the related topics of a `near-name` and a `dead-end`, as
 * `markedIds` marks rows; a `duplicate` names a node, so no topic. The topic table colours and filters rows by it.
 */
export function topicSeverities(findings: readonly Finding[], kinds: readonly SubjectKind[]): Map<string, Severity[]> {
  const topics = new Map<string, Severity[]>()
  findings.forEach((finding, i) => {
    if (kinds[i] !== 'topic') return
    const related = finding.check === 'near-name' || finding.check === 'dead-end' ? finding.related : []
    for (const name of [finding.subject, ...related]) {
      const severities = topics.get(name) ?? []
      if (!severities.includes(finding.severity)) severities.push(finding.severity)
      topics.set(name, severities.sort((a, b) => RANK[a] - RANK[b]))
    }
  })
  return topics
}

/**
 * What every doctor view draws: the findings shown, in order, the kind of each one's subject, their counts by
 * severity, the mark of each row and card title while `doctorMarks` is on, the severities those marks hold, most
 * severe first, and the severities that name each topic.
 */
export type DoctorView = {
  findings: readonly Finding[]
  kinds: readonly SubjectKind[] // one per finding, in the same order
  counts: Readonly<Record<Severity, number>>
  marks: ReadonlyMap<string, Severity>
  marked: readonly Severity[]
  topics: ReadonlyMap<string, readonly Severity[]> // by topicSeverities, whatever doctorMarks says
}

/** The parts of the page that pick the shown findings and their marks, besides the message and the rates. */
export type DoctorInput = { view: CardView | null; snapshot: Snapshot | null; filters: DoctorFilters; settings: Settings }

const countOf = (findings: readonly Finding[]) => ({
  error: findings.filter((f) => f.severity === 'error').length,
  warning: findings.filter((f) => f.severity === 'warning').length,
  info: findings.filter((f) => f.severity === 'info').length,
})
const viewKey = (findings: readonly Finding[], kinds: readonly SubjectKind[], marks: ReadonlyMap<string, Severity>) =>
  JSON.stringify([findings, kinds, [...marks]])
const NO_MARKS: ReadonlyMap<string, Severity> = new Map()

/**
 * Keep the latest doctor message, pick the findings the page shows from it, and tell each subscriber when they change.
 *
 * The page sets its card view, snapshot, URL filters and settings through `setInput`; the store reads each `rates`
 * message from the rate store it is given. Each row and card title reads its `mark`, and the status bar, the list and the legend read `view`,
 * through `useSyncExternalStore`, as a rate slot reads `RateStore`, so a doctor message redraws them only. A timer
 * releases a held duplicate, since serve sends a message only when the graph changes; `stop` clears that timer.
 */
export class DoctorStore extends Emitter {
  /** Doctor messages received since the page opened. */
  messages = 0
  private message: DoctorMessage | null = null
  private clock: HoldClock = new Map()
  private input: DoctorInput = { view: null, snapshot: null, filters: doctorFilters(''), settings: DEFAULTS }
  private rates: readonly RateEntry[] = []
  private goals: readonly Finding[] = [] // the `slow` findings of the goals block
  private tf: readonly Finding[] = [] // the findings of the newest `tf` message, while the TF tab is shown
  private shown: DoctorView | null = null
  private timer: ReturnType<typeof setTimeout> | undefined

  constructor(rates: RateStore | null = null) {
    super()
    rates?.subscribe(() => this.setRates(rates.latest()?.topics ?? []))
  }

  set(message: DoctorMessage, now = Date.now()) {
    this.message = message
    this.messages += 1
    this.clock = holdDuplicates(this.clock, message, now).clock
    this.update(now, true)
  }

  setInput(input: DoctorInput) {
    this.input = input
    this.update(Date.now())
  }

  /** Take the `slow` findings of the selected action's goals; none once its goals block is gone. */
  setGoals(findings: readonly Finding[]) {
    if (JSON.stringify(findings) === JSON.stringify(this.goals)) return
    this.goals = findings
    this.update(Date.now())
  }

  /** Take the findings of the newest `tf` message; none while the TF tab is hidden. */
  setTf(findings: readonly Finding[]) {
    if (JSON.stringify(findings) === JSON.stringify(this.tf)) return
    this.tf = findings
    this.update(Date.now())
  }

  private setRates(rates: readonly RateEntry[]) {
    this.rates = rates
    this.update(Date.now())
  }

  latest = (): DoctorMessage | null => this.message

  /** Give the findings the page shows now; null before the first doctor message. */
  view = (): DoctorView | null => this.shown

  /** Give the severity a row or card title is marked with now, by its row id or card id; none while unmarked. */
  mark = (id: string): Severity | undefined => this.shown?.marks.get(id)

  stop() {
    clearTimeout(this.timer)
    this.timer = undefined
  }

  private update(now: number, arrived = false) {
    this.stop()
    const message = this.message
    if (message === null) return
    const { held } = holdDuplicates(this.clock, message, now)
    const { view, snapshot, filters, settings } = this.input
    const silent = [...(snapshot === null ? [] : silentFindings(snapshot, this.rates)), ...this.goals, ...this.tf]
    const findings = shownFindings(message, silent, filters, settings, held, snapshot)
    const kinds = findings.map((finding) => subjectKind(finding, snapshot))
    const marks = settings.doctorMarks && view !== null && snapshot !== null ? markedIds(view, snapshot, findings) : NO_MARKS
    const release = Math.min(...[...held].map((subject) => this.clock.get(subject)! + DUPLICATE_HOLD_MS))
    if (Number.isFinite(release)) this.timer = setTimeout(() => this.update(Date.now()), Math.max(0, release - now))
    // An equal view keeps its object, so a rates message that changes nothing redraws nothing.
    if (!arrived && this.shown !== null && viewKey(this.shown.findings, this.shown.kinds, this.shown.marks) === viewKey(findings, kinds, marks)) return
    const values = new Set(marks.values())
    this.shown = {
      findings, kinds, counts: countOf(findings), marks, marked: SEVERITIES.filter((severity) => values.has(severity)),
      topics: topicSeverities(findings, kinds),
    }
    this.notify()
  }
}
