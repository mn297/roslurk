/**
 * The page's half of the wire: every message between the roslurk server and the page as TypeScript types, one guard
 * per message the server sends, the texts the page sends, and the facts the page copies from Python.
 *
 * The server writes its messages in `src/roslurk/messages.py`. A JSON message arrives as WebSocket text, or from
 * `GET /api/start` and `GET /api/scan`, which answers one scan message per line; a sample or the reply to a call arrives as one binary frame. Each copied fact sits in the block below
 * beside the Python constant it copies, and `tests/test_wire_parity.py` fails when a copy differs from its constant.
 */

// The facts the page copies from Python. Each line names the constant it copies, which the parity test reads.
/** List the checks of `roslurk doctor` in the order its report sorts them. */
export const CHECKS = ['reliability', 'durability', 'types', 'duplicate', 'no-server', 'unclaimed', 'near-name', 'dead-end'] as const // copies doctor.CHECKS
/** Name the last part of each service every node serves, which the infrastructure rule hides. */
export const PARAMETER_SERVICES: ReadonlySet<string> = new Set(['describe_parameters', 'get_parameter_types', 'get_parameters', 'list_parameters', 'set_parameters', 'set_parameters_atomically', 'get_type_description']) // copies query.PARAMETER_SERVICES
/** Name the five ROS plumbing topics that the infrastructure rule hides. */
export const TF_TYPE = 'tf2_msgs/msg/TFMessage' // copies tf.TF_TYPE: the type of a TF topic
export const INFRA_TOPICS: ReadonlySet<string> = new Set(['/rosout', '/parameter_events', '/clock', '/tf', '/tf_static']) // copies query.INFRA_TOPICS
/** s with no message after which serve reports a tapped topic `silent`. */
export const QUIET_SECONDS = 5 // s; copies budget.QUIET_SECONDS
/** The topics one `watch` may name: the scale target's topic count. */
export const WATCH_MAX = 1000 // topics; copies messages.WATCH_MAX
/** The largest request one `call` may carry; the server ignores a larger one and sends no reply. */
export const CALL_MAX = 65536 // bytes; copies messages.CALL_MAX
/** The DDS domains a scan listens on: 0 to the highest domain whose ports fit below 65536. */
export const DOMAIN_COUNT = 233 // domains; copies address.MAX_DOMAIN + 1
/** List the versions the page reads of each message type the server sends; each list holds the one Python writes. */
export const READS = { snapshot: [1, 2], rates: [1], definitions: [1, 2], sample: [1, 2], reply: [1], doctor: [1], start: [1], scan: [1, 2], scan_failed: [1], refused: [1], history: [1], changes: [1], stale: [1], recording: [1], tf: [1] } as const // copies messages.SCHEMAS

/** Tell whether the page reads this version of a message type. */
export const reads = (type: keyof typeof READS, schema: unknown) => (READS[type] as readonly unknown[]).includes(schema)

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const isText = (value: unknown) => typeof value === 'string'
const isTexts = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === 'string')
const isList = Array.isArray
const isCount = (value: unknown) => typeof value === 'number' && Number.isFinite(value)

export type Participant = {
  id: string // DDS GUID or Zenoh session id, 32 lowercase hex characters
  vendor: string
  host: string | null
  pid: number | null
  process_name: string | null
}

export type Node = {
  id: string // fully qualified name, for example "/perception/detector"
  namespace: string // "/perception", or "/" for the root
  name: string
  participants: string[] // more than one means a duplicate name
}

export type Endpoint = {
  id: string
  participant: string
  node: string | null // null when no node claims this endpoint
  type: string
  reliability: 'reliable' | 'best_effort'
  durability: 'volatile' | 'transient_local' | 'transient' | 'persistent'
}

export type Topic = { name: string; types: string[]; publishers: Endpoint[]; subscribers: Endpoint[] }
export type Service = { name: string; types: string[]; servers: string[]; clients: string[] } // Node ids
export type Action = { name: string; types: string[]; servers: string[]; clients: string[] }

/** What one process on roslurk's host runs, as `/proc` showed it: its program file and the words that name it. */
export type Program = { participant: string; exe: string | null; argv: string[] }
/** The programs roslurk read from the process table of the host it ran on. */
export type Local = { host: string; programs: Program[] } // programs sorted by participant id

export type Snapshot = {
  type: 'snapshot'
  schema: 1 | 2
  seq: number
  source: { transport: 'dds' | 'fake' | 'zenoh'; domain: number | null } // domain null for fake only
  participants: Participant[]
  nodes: Node[]
  topics: Topic[]
  services: Service[]
  actions: Action[]
  local?: Local | null // absent in schema 1; null when roslurk read no process table
}

const LISTS = ['participants', 'nodes', 'topics', 'services', 'actions'] as const

/** Check the envelope of a parsed message: a snapshot of a schema the page reads, with its five lists. */
export function isSnapshot(value: unknown): value is Snapshot {
  if (!isObject(value)) return false
  const v = value
  return (
    v.type === 'snapshot' &&
    reads('snapshot', v.schema) &&
    Number.isInteger(v.seq) &&
    typeof v.source === 'object' &&
    v.source !== null &&
    LISTS.every((key) => Array.isArray(v[key]))
  )
}

export type RateState = 'waiting' | 'counting' | 'silent' | 'unmatched' | 'over_budget' | 'large' | 'no_writer' | 'off'
export type RateEntry = { topic: string; state: RateState; hz: number | null; bytes_per_s: number | null; matched: number | null }
export type Rates = {
  type: 'rates'
  schema: 1
  subscribing: boolean
  subscribed: number // the taps the server holds for every page together
  budget: { msgs: number; bytes: number; readers: number }
  used: { msgs: number; bytes: number }
  topics: RateEntry[] // one per topic this page asks for, sorted by topic
}
export type DefinitionsMessage = {
  type: 'definitions'
  schema: 1 | 2
  ros_type: string
  source: string | null // the share/ folder that held the type, or the writer; null when none did
  texts: Record<string, string> // ROS type name to its .msg text; empty when not found
  announced?: boolean // true when the texts spell the type the topic's writer announces
  others?: DefinitionTexts[] // from schema 2: the further candidates for an announced hash, in the order to try them
}
/** One more candidate of a `definitions` message: the texts of the type and its nested types, and where they came from. */
export type DefinitionTexts = { source: string; texts: Record<string, string> }
export type SampleHeader = {
  type: 'sample'
  schema: 1 | 2
  topic: string
  ros_type: string
  type_hash: string | null
  received: number
  size: number
  sent?: number | null // from schema 2: s since 1970 on the writer's clock when it wrote the sample; null when unknown
  seen?: number // from schema 2: s since 1970 on roslurk's clock when its tap took the sample
}
/** One message of the selected topic: its header and its CDR bytes, a view on the received frame. */
export type Sample = { header: SampleHeader; bytes: Uint8Array }
export type ReplyHeader = {
  type: 'reply'
  schema: 1
  id: number // the id of the `call` it answers
  service: string
  ros_type: string // the type of the bytes, `pkg/srv/Name_Response`
  type_hash: string | null
  error: string | null // what went wrong; then no bytes follow
  matched: boolean // false when the server could not tie the reply to this request
  seconds: number // s from the request to the reply
  size: number
}
/** The answer to one service call: its header and the response as CDR bytes, a view on the received frame. */
export type Reply = { header: ReplyHeader; bytes: Uint8Array }

/** Write the `tf_view` message: whether the page shows its TF tab. */
export const tfViewText = (open: boolean) => JSON.stringify({ type: 'tf_view', schema: 1, open })

/** Write the `inspect` message, keys in the wire schema's order. */
export const inspectText = (topic: string | null) => JSON.stringify({ type: 'inspect', schema: 1, topic })

/** Write the `define` message, which asks for the parts of a service or action type. */
export const defineText = (rosType: string) => JSON.stringify({ type: 'define', schema: 1, ros_type: rosType })

/** Write the `watch` message, keys in the wire schema's order. */
export const watchText = (topics: readonly string[]) => JSON.stringify({ type: 'watch', schema: 1, topics })

/** Write the `call` message of one press: the service type and the request's CDR bytes in standard base64. */
export function callText(id: number, service: string, rosType: string, bytes: Uint8Array): string {
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return JSON.stringify({ type: 'call', schema: 1, id, service, ros_type: rosType, request: btoa(binary) })
}

/** Tell a `rates` message by its envelope and the shape of its top-level fields. */
export function isRates(value: unknown): value is Rates {
  return isObject(value) && value.type === 'rates' && reads('rates', value.schema) && typeof value.subscribing === 'boolean' &&
    isCount(value.subscribed) && isObject(value.budget) && isObject(value.used) && Array.isArray(value.topics)
}

/** Tell a `definitions` message by its envelope and the shape of its fields. */
export function isDefinitions(value: unknown): value is DefinitionsMessage {
  return isObject(value) && value.type === 'definitions' && reads('definitions', value.schema) && typeof value.ros_type === 'string' &&
    (value.source === null || typeof value.source === 'string') && isObject(value.texts) &&
    (value.others === undefined || (Array.isArray(value.others) &&
      value.others.every((other) => isObject(other) && typeof other.source === 'string' && isObject(other.texts))))
}

/**
 * Split one binary frame into its JSON header and its bytes, or return null when the lengths or the header are wrong.
 *
 * A frame holds the header's length as big-endian uint32, the JSON header, then the message's CDR bytes, as many as
 * the header's `size`.
 */
function splitFrame(buffer: ArrayBuffer): { header: Record<string, unknown>; bytes: Uint8Array } | null {
  if (buffer.byteLength < 4) return null
  const length = new DataView(buffer).getUint32(0, false)
  if (4 + length > buffer.byteLength) return null
  let header: unknown
  try {
    header = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, length)))
  } catch {
    return null
  }
  if (!isObject(header) || header.size !== buffer.byteLength - 4 - length) return null
  return { header, bytes: new Uint8Array(buffer, 4 + length) }
}

const isHash = (value: unknown) => value === null || typeof value === 'string'

/** Read one binary frame as a sample, or return null when it holds no valid sample. */
export function parseSampleFrame(buffer: ArrayBuffer): Sample | null {
  const frame = splitFrame(buffer)
  if (frame === null) return null
  const { header, bytes } = frame
  if (header.type !== 'sample' || !reads('sample', header.schema) || typeof header.topic !== 'string' ||
    typeof header.ros_type !== 'string' || !isHash(header.type_hash) || !isCount(header.received)) return null
  if (header.schema === 2 && !((header.sent === null || isCount(header.sent)) && isCount(header.seen))) return null
  return { header: header as SampleHeader, bytes }
}

/** Read one binary frame as the reply to a call, or return null when it holds no valid reply. */
export function parseReplyFrame(buffer: ArrayBuffer): Reply | null {
  const frame = splitFrame(buffer)
  if (frame === null) return null
  const { header, bytes } = frame
  if (header.type !== 'reply' || !reads('reply', header.schema) || !Number.isInteger(header.id) || !isText(header.service) ||
    !isText(header.ros_type) || !isHash(header.type_hash) || !isHash(header.error) || typeof header.matched !== 'boolean' ||
    !isCount(header.seconds)) return null
  return { header: header as ReplyHeader, bytes }
}

export const SEVERITIES = ['error', 'warning', 'info'] as const // most severe first
export type Severity = (typeof SEVERITIES)[number]

/** One finding of one check about one topic or node, as the doctor message carries it. */
export type Finding = {
  check: string
  severity: Severity
  subject: string // a topic name, or a node id for `duplicate`
  related: string[] // near-name: the write-only topics with a near name, sorted
  writers: string[] // endpoint ids, sorted
  readers: string[]
  participants: string[] // duplicate and unclaimed: participant ids, sorted
  detail: string // the facts after the subject, as `roslurk doctor` prints them
}

/** The message serve sends after each snapshot: every check's findings for that snapshot, sorted. */
export type DoctorMessage = {
  type: 'doctor'
  schema: 1
  source: Snapshot['source']
  checks: string[]
  counts: Record<Severity, number>
  hidden: number
  findings: Finding[]
}

function isFinding(value: unknown): boolean {
  return isObject(value) && typeof value.check === 'string' && SEVERITIES.includes(value.severity as Severity) &&
    typeof value.subject === 'string' && isTexts(value.related) && isTexts(value.writers) && isTexts(value.readers) &&
    isTexts(value.participants) && typeof value.detail === 'string'
}

/**
 * Tell a doctor message by its envelope and the fields of each finding.
 *
 * Each finding is checked too, since the marks index into its lists; a message holds a few hundred findings at most.
 */
export function isDoctor(value: unknown): value is DoctorMessage {
  return isObject(value) && value.type === 'doctor' && reads('doctor', value.schema) && isObject(value.source) && isTexts(value.checks) &&
    isObject(value.counts) && Number.isInteger(value.hidden) && Array.isArray(value.findings) && value.findings.every(isFinding)
}

export type Interface = { name: string; physical: boolean }
export type StartMessage = {
  type: 'start'
  schema: 1
  address: string | null // what a page with no `on` shows; null when serve opens on the systems list
  shell: string // the address of serve's shell with no --on
  interfaces: Interface[] // physical ones first, then lo, then the others by name
  scan: boolean // false when GET /api/scan answers 503
  scan_seconds: number
  version: string // the roslurk that serves the page, such as 0.4.0
}
export type Tranche = { address: string; domain: number; interfaces: string[]; found_by: string[]; participants: Participant[] }
export type Holder = { pid: number; process_name: string }
export type Unread = { domain: number; processes: Holder[] }
export type Server = {
  found_by: 'socket table' | 'environment'
  address: string | null
  pid: number | null
  process_name: string | null
  ports: number[]
}
/** The shell's domain and the entries the scan probed from its first moment. */
export type Quick = { domain: number; interfaces: string[] }
export type ScanMessage = {
  type: 'scan'
  schema: 1 | 2
  seconds: number
  interfaces: string[]
  skipped: string[]
  probed: number[]
  tranches: Tranche[]
  unread: Unread[]
  servers: Server[]
  not_checked: string[]
  quick?: Quick | null // from schema 2; null for a scan that probed no domain at its start
  done?: boolean // from schema 2; false for the result so far of a scan that still runs
  age?: number // s since this scan ended; only on the remembered scan that opens a stream of `GET /api/scan`
}
/** The last line of a scan stream whose scan failed, with the scan's error. */
export type ScanFailed = { type: 'scan_failed'; schema: 1; text: string }
export type RefusedReason = 'busy' | 'bad_address' | 'no_address' | 'one_address'
export type Refused = {
  type: 'refused'
  schema: 1
  address: string
  reason: RefusedReason
  held_by: string | null
  text: string
}

/** Tell a `start` message by its envelope and the shape of its fields. */
export function isStart(value: unknown): value is StartMessage {
  return isObject(value) && value.type === 'start' && reads('start', value.schema) && (value.address === null || isText(value.address)) &&
    isText(value.shell) && isList(value.interfaces) && typeof value.scan === 'boolean' && typeof value.scan_seconds === 'number' &&
    isText(value.version)
}

/** Tell a scan message by its envelope and the lists that the systems list reads. */
export function isScan(value: unknown): value is ScanMessage {
  return isObject(value) && value.type === 'scan' && reads('scan', value.schema) && typeof value.seconds === 'number' &&
    ['interfaces', 'skipped', 'probed', 'tranches', 'unread', 'servers', 'not_checked'].every((key) => isList(value[key]))
}

/** Tell a `scan_failed` line by its envelope and its text. */
export function isScanFailed(value: unknown): value is ScanFailed {
  return isObject(value) && value.type === 'scan_failed' && reads('scan_failed', value.schema) && isText(value.text)
}

/** Tell a `refused` message by its envelope, its reason and its text. */
export function isRefused(value: unknown): value is Refused {
  return isObject(value) && value.type === 'refused' && reads('refused', value.schema) && isText(value.text) &&
    ['busy', 'bad_address', 'no_address', 'one_address'].includes(value.reason as string)
}

/** One fact of the graph that was added, removed or has another value, keyed by names, as `changes.Change` writes it. */
export type Change = {
  op: 'added' | 'removed' | 'changed'
  kind: 'node' | 'topic' | 'service' | 'action'
  name: string // a node id, or a topic, service or action name
  role: 'publisher' | 'subscriber' | 'server' | 'client' | null // null for an entry, a role for a link
  node: string | null // a link's node id; null for an entry, and for endpoints that no node claims
  before: string[]
  after: string[]
  key: string // `kind:name`, or `kind:name:role:node` for a link
}
export type ChangeCounts = { added: number; removed: number; changed: number }

/** One kept snapshot of the hub's history: its number, when serve saw it, and its changes against the one before. */
export type HistoryEntry = { seq: number; time: number; counts: ChangeCounts; participants: Participant[]; changes: Change[] }

/** The history a new socket gets after its first snapshot: the hub's entries, oldest first, and how many it keeps. */
export type HistoryMessage = { type: 'history'; schema: 1; source: Snapshot['source']; limit: number; entries: HistoryEntry[] }

/** What changed with the snapshot just sent: every change, nothing hidden, with the time serve saw it. */
export type ChangesMessage = {
  type: 'changes'
  schema: 1
  source: Snapshot['source']
  seq: number
  time: number | null // s since 1970; null only between two files, which serve never sends
  counts: ChangeCounts
  hidden: number
  participants: Participant[]
  changes: Change[]
}

/** When a participant on serve's own host was first seen stale, with the nodes it claims and its process label. */
export type StaleNote = { time: number; participant: string; nodes: string[]; label: string }

/** The participants on serve's host whose process has ended while discovery still lists them, and the notes. */
export type StaleMessage = { type: 'stale'; schema: 1; source: Snapshot['source']; participants: string[]; notes: StaleNote[] }

const isChange = (value: unknown) => isObject(value) && isText(value.op) && isText(value.kind) && isText(value.name) &&
  isText(value.key) && isTexts(value.before) && isTexts(value.after)
const isChanges = (value: unknown) => Array.isArray(value) && value.every(isChange)
const isEntry = (value: unknown) => isObject(value) && Number.isInteger(value.seq) && isCount(value.time) &&
  isObject(value.counts) && isList(value.participants) && isChanges(value.changes)

/** Tell a `history` message by its envelope, its limit and the shape of each entry. */
export function isHistory(value: unknown): value is HistoryMessage {
  return isObject(value) && value.type === 'history' && reads('history', value.schema) && Number.isInteger(value.limit) &&
    Array.isArray(value.entries) && value.entries.every(isEntry)
}

/** Tell a `changes` message by its envelope, its number, its time and the shape of each change. */
export function isChangesMessage(value: unknown): value is ChangesMessage {
  return isObject(value) && value.type === 'changes' && reads('changes', value.schema) && Number.isInteger(value.seq) &&
    (value.time === null || isCount(value.time)) && isObject(value.counts) && isList(value.participants) && isChanges(value.changes)
}

/** The first line of a recording, which a page of `serve --from FILE` gets: it shows a recorded system, never a live one. */
export type RecordingMessage = { type: 'recording'; schema: 1; source: Snapshot['source']; address: string | null; started: number }

/** Tell a `recording` message by its envelope, its address and its start time. */
export function isRecording(value: unknown): value is RecordingMessage {
  return isObject(value) && value.type === 'recording' && reads('recording', value.schema) && isObject(value.source) &&
    (value.address === null || isText(value.address)) && isCount(value.started)
}

/** Tell a `stale` message by its envelope, its participant ids and the shape of each note. */
export function isStale(value: unknown): value is StaleMessage {
  return isObject(value) && value.type === 'stale' && reads('stale', value.schema) && isTexts(value.participants) &&
    Array.isArray(value.notes) && value.notes.every((note) => isObject(note) && isCount(note.time) && isText(note.participant) &&
      isTexts(note.nodes) && isText(note.label))
}

/** One writer of one transform: its endpoint id, null when the sample named none, its rate and its newest sample. */
export type TfWriter = { endpoint: string | null; hz: number | null; last: number }

/** One transform of a frame tree, as the hub kept its newest sample. Times are s since 1970, on roslurk's clock. */
export type TfTransform = {
  parent: string
  child: string
  topic: string
  static: boolean
  stamp: number // the writer's `header.stamp`
  seen: number
  sent: number | null
  age: number // s since `seen`
  delay: number | null // `sent - stamp`; null for a static transform or with no `sent`
  xyz: [number, number, number] // m
  q: [number, number, number, number] // x, y, z, w
  writers: TfWriter[]
}

/** One frame tree: `/`, or the tree of a namespace's TF topics. */
export type TfTree = { name: string; roots: string[]; transforms: TfTransform[] }
export type TfState = 'counting' | 'waiting' | 'no_topic' | 'off' | 'replay'
export type TfTopicEntry = { name: string; tree: string; state: RateState; latched: boolean }

/** What serve sends each second to a page that shows its TF tab: every transform it holds, and the TF findings. */
export type TfMessage = {
  type: 'tf'
  schema: 1
  at: number
  state: TfState
  topics: TfTopicEntry[]
  trees: TfTree[]
  findings: Finding[]
  undecoded: number
  refused: number
  dropped: number
}

const isNumbers = (value: unknown, length: number) =>
  Array.isArray(value) && value.length === length && value.every((v) => typeof v === 'number')
const isTfWriter = (value: unknown) =>
  isObject(value) && (value.endpoint === null || isText(value.endpoint)) && (value.hz === null || typeof value.hz === 'number') &&
  typeof value.last === 'number'
const isTransform = (value: unknown) =>
  isObject(value) && isText(value.parent) && isText(value.child) && isText(value.topic) && typeof value.static === 'boolean' &&
  typeof value.age === 'number' && (value.delay === null || typeof value.delay === 'number') && isNumbers(value.xyz, 3) &&
  isNumbers(value.q, 4) && Array.isArray(value.writers) && value.writers.every(isTfWriter)
const isTfTree = (value: unknown) =>
  isObject(value) && isText(value.name) && isTexts(value.roots) && Array.isArray(value.transforms) && value.transforms.every(isTransform)

/** Tell a `tf` message by its envelope, its state and the shape of each tree, transform and finding. */
export function isTf(value: unknown): value is TfMessage {
  return isObject(value) && value.type === 'tf' && reads('tf', value.schema) && typeof value.at === 'number' &&
    ['counting', 'waiting', 'no_topic', 'off', 'replay'].includes(value.state as string) && Array.isArray(value.topics) &&
    Array.isArray(value.trees) && value.trees.every(isTfTree) && Array.isArray(value.findings) && value.findings.every(isFinding)
}
