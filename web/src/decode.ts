/**
 * Decode a topic's CDR samples in the page, from definitions the server read or from a bundled Jazzy set, and check
 * each definition against the RIHS01 type hash the writers announce before using it.
 *
 * The bundle, `@foxglove/rosmsg-msgs-common`, loads with a dynamic `import()` at the first decode that needs it.
 * Nothing here imports React. Every sequence count a sample holds is checked against the bytes left before the decoder
 * allocates the sequence.
 */
import { CdrReader } from '@foxglove/cdr'
import type { MessageDefinition, MessageDefinitionField } from '@foxglove/message-definition'
import { parse } from '@foxglove/rosmsg'
import { MessageReader } from '@foxglove/rosmsg2-serialization'

/**
 * One parsed type with its nested types, root first, as the decoder reads them.
 *
 * `bytes` names each field declared `byte`, as `pkg/Name.field`: the parser reads `byte` as `uint8`, which decodes the
 * same, but RIHS01 tells the two apart.
 */
export type Definitions = { rosType: string; definitions: MessageDefinition[]; bytes: ReadonlySet<string> }

export type Decoded = { ok: true; value: unknown } | { ok: false; error: string }

/** What `pickDefinition` chose: a definition and its check word, or none, with the hash no candidate had. */
export type Picked = { definitions: Definitions; check: 'checked' | 'unchecked' } | { definitions: null; announced: string }

const SEPARATOR = '\n' + '='.repeat(80) + '\n'
/** `pkg/msg/Name` to the `pkg/Name` the parser and the bundle use. */
export const short = (rosType: string) => rosType.replace('/msg/', '/')
/** `pkg/Name` to the `pkg/msg/Name` of ROS 2. */
export const long = (name: string) => (name.split('/').length === 2 ? name.replace('/', '/msg/') : name)

/** Find the fields a `.msg` text declares `byte`, so the hash can tell them from `uint8`. */
function byteFields(rosType: string, text: string): string[] {
  const out: string[] = []
  for (const line of text.split('\n')) {
    const words = line.split('#', 1)[0].trim().split(/\s+/)
    if (words.length < 2 || words.slice(1).join('').includes('=')) continue // a blank line, a comment or a constant
    if (words[0].split('[', 1)[0].split('<=', 1)[0] === 'byte') out.push(`${short(rosType)}.${words[1]}`)
  }
  return out
}

/**
 * Parse the `.msg` texts the server sent: the type's own text first, then each nested type as `MSG: pkg/Name` and its
 * text, joined by a line of 80 `=`. Returns null when the type's own text is missing or does not parse.
 */
export function definitionsFromTexts(rosType: string, texts: Record<string, string>): Definitions | null {
  const own = texts[rosType]
  if (own === undefined) return null
  const nested = Object.keys(texts).filter((name) => name !== rosType).sort()
  const joined = [own, ...nested.map((name) => `MSG: ${short(name)}\n${texts[name]}`)].join(SEPARATOR)
  try {
    const definitions = parse(joined, { ros2: true })
    definitions[0] = { ...definitions[0], name: short(rosType) }
    const bytes = new Set(Object.entries(texts).flatMap(([name, text]) => byteFields(name, text)))
    return { rosType, definitions, bytes }
  } catch {
    return null
  }
}

/**
 * The fields of `@foxglove/rosmsg-msgs-common`'s Jazzy set that ROS 2 Jazzy declares `byte` and the bundle stores as
 * `uint8`, read from the bench install's `.msg` files. W307 fails when this list and the bundle disagree.
 */
const BUNDLE_BYTE_FIELDS = new Set([
  'diagnostic_msgs/DiagnosticStatus.level',
  'rcl_interfaces/ParameterValue.byte_array_value',
  'std_msgs/Byte.data',
  'std_msgs/ByteMultiArray.data',
])

let bundle: Promise<Record<string, MessageDefinition>> | null = null

/** Take a type and its nested types from the bundled Jazzy set, or return null when the set lacks one of them. */
export async function definitionsFromBundle(rosType: string): Promise<Definitions | null> {
  bundle ??= import('@foxglove/rosmsg-msgs-common').then((m) => m.ros2jazzy as Record<string, MessageDefinition>)
  const table = await bundle
  const out: MessageDefinition[] = []
  const seen = new Set<string>()
  const visit = (name: string): boolean => {
    if (seen.has(name)) return true
    seen.add(name)
    const definition = table[name]
    if (definition === undefined) return false
    out.push({ ...definition, name })
    return definition.definitions.every((field) => !field.isComplex || visit(field.type))
  }
  if (!visit(short(rosType))) return null
  const bytes = new Set([...BUNDLE_BYTE_FIELDS].filter((field) => seen.has(field.split('.')[0])))
  return { rosType, definitions: out, bytes }
}

// `MessageReader` reads every sequence count through this method and then allocates the sequence: a count of 10^8
// big-endian floats took an 800 MB array before the first read failed. Each element takes at least one byte, so a
// count larger than the bytes left can only come from a broken or hostile sample.
const readCount = CdrReader.prototype.sequenceLength
CdrReader.prototype.sequenceLength = function (this: CdrReader): number {
  const count = readCount.call(this)
  const left = this.byteLength - this.decodedBytes
  if (count > left) throw new RangeError(`sequence of ${count} elements in ${left} bytes`)
  return count
}

const readers = new WeakMap<Definitions, MessageReader>()

/** Decode one sample's bytes, CDR with its 4-byte encapsulation header, or return the decoder's error text. */
export function decodeSample(definitions: Definitions, bytes: Uint8Array): Decoded {
  try {
    let reader = readers.get(definitions)
    if (reader === undefined) {
      reader = new MessageReader(definitions.definitions)
      readers.set(definitions, reader)
    }
    return { ok: true, value: reader.readMessage(bytes) }
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : String(error) }
  }
}

// The field type ids of `type_description_interfaces/msg/FieldType`. A fixed array adds 48, a bounded sequence 96,
// an unbounded sequence 144.
const TYPE_IDS: Record<string, number> = {
  int8: 2, uint8: 3, int16: 4, uint16: 5, int32: 6, uint32: 7, int64: 8, uint64: 9,
  float32: 10, float64: 11, char: 13, bool: 15, byte: 16, string: 17, wstring: 18,
}
const NESTED = 1
const BOUNDED_STRING = 21
const BOUNDED_WSTRING = 22
// The bundle writes `builtin_interfaces/Time` and `Duration` as the primitives `time` and `duration`; ROS 2 hashes them
// as the nested types they are.
export const TIME_TYPES: Record<string, string> = { time: 'builtin_interfaces/msg/Time', duration: 'builtin_interfaces/msg/Duration' }
const TIME_FIELDS = [
  { name: 'sec', type: { type_id: 6, capacity: 0, string_capacity: 0, nested_type_name: '' } },
  { name: 'nanosec', type: { type_id: 7, capacity: 0, string_capacity: 0, nested_type_name: '' } },
]
// A type with no field gets this one, as rosidl adds it to every empty message.
const EMPTY_FIELD = { name: 'structure_needs_at_least_one_member', type: { type_id: 3, capacity: 0, string_capacity: 0, nested_type_name: '' } }

type FieldDescription = { name: string; type: { type_id: number; capacity: number; string_capacity: number; nested_type_name: string } }
type TypeDescription = { type_name: string; fields: FieldDescription[] }

function describeField(owner: string, field: MessageDefinitionField, bytes: ReadonlySet<string>): FieldDescription {
  let id: number
  let nested = ''
  let stringCapacity = 0
  if (field.isComplex) {
    id = NESTED
    nested = long(field.type)
  } else if (field.type in TIME_TYPES) {
    id = NESTED
    nested = TIME_TYPES[field.type]
  } else if (bytes.has(`${owner}.${field.name}`)) {
    id = TYPE_IDS.byte
  } else if (field.upperBound !== undefined && (field.type === 'string' || field.type === 'wstring')) {
    id = field.type === 'string' ? BOUNDED_STRING : BOUNDED_WSTRING
    stringCapacity = field.upperBound
  } else {
    id = TYPE_IDS[field.type]
    if (id === undefined) throw new Error(`no RIHS01 field type for ${field.type}`)
  }
  let capacity = 0
  if (field.isArray) {
    if (field.arrayLength !== undefined) {
      id += 48
      capacity = field.arrayLength
    } else if (field.arrayUpperBound !== undefined) {
      id += 96
      capacity = field.arrayUpperBound
    } else {
      id += 144
    }
  }
  return { name: field.name, type: { type_id: id, capacity, string_capacity: stringCapacity, nested_type_name: nested } }
}

/** Write a value as Python's `json.dumps` does with `ensure_ascii` and the separators `, ` and `: `. */
function pythonJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(pythonJson).join(', ')}]`
  if (typeof value === 'object' && value !== null) {
    return `{${Object.entries(value).map(([k, v]) => `${pythonJson(k)}: ${pythonJson(v)}`).join(', ')}}`
  }
  if (typeof value === 'string') {
    return JSON.stringify(value).replace(/[\u007f-￿]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`)
  }
  return JSON.stringify(value)
}

/**
 * Compute the RIHS01 type hash of REP 2011 for a parsed type and its nested types.
 *
 * The type description is the type and every type it nests, sorted by name, each field with its type id, capacities
 * and nested type name; default values and constants do not count. It is written as Python's `json.dumps` writes it
 * and hashed with SHA-256. This rule gave all 203 hashes of the bench install's `.json` files.
 */
export async function typeHash(definitions: Definitions): Promise<string> {
  const byName = new Map(definitions.definitions.slice(1).map((d) => [long(d.name ?? ''), d]))
  const described = new Map<string, TypeDescription>()
  const describe = (name: string, definition: MessageDefinition | undefined) => {
    if (described.has(name)) return
    if (name in TIME_NAMES) {
      described.set(name, { type_name: name, fields: TIME_FIELDS })
      return
    }
    if (definition === undefined) throw new Error(`no definition for ${name}`)
    const owner = short(name)
    const fields = definition.definitions.filter((f) => !f.isConstant).map((f) => describeField(owner, f, definitions.bytes))
    described.set(name, { type_name: name, fields: fields.length > 0 ? fields : [EMPTY_FIELD] })
    for (const field of fields) if (field.type.nested_type_name) describe(field.type.nested_type_name, byName.get(field.type.nested_type_name))
  }
  describe(definitions.rosType, definitions.definitions[0])
  const root = described.get(definitions.rosType)!
  const referenced = [...described.values()].filter((d) => d !== root).sort((a, b) => (a.type_name < b.type_name ? -1 : 1))
  const text = pythonJson({ type_description: root, referenced_type_descriptions: referenced })
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return 'RIHS01_' + [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

/**
 * Say how far a picked definition can be trusted: its hash matched the writer's, it is the type the writer announces, or
 * nothing checked it; with none picked, what to add to `serve`.
 */
export function checkText(picked: Picked, rosType: string, announced: boolean): string {
  if (picked.definitions !== null) {
    if (picked.check === 'checked') return 'RIHS01 checked'
    return announced ? 'exact: the type the writer announces' : 'unchecked: the writers announce no hash'
  }
  const hash = picked.announced ? ` with hash ${picked.announced}` : ''
  return `no definition for ${rosType}${hash}; add its share/ folder with serve --msgs DIR`
}

const TIME_NAMES: Record<string, true> = { 'builtin_interfaces/msg/Time': true, 'builtin_interfaces/msg/Duration': true }

/**
 * Take the first candidate whose type hash equals the announced one. With no announced hash, take the first candidate
 * unchecked; when none matches, take none.
 */
export async function pickDefinition(announced: string | null, candidates: Definitions[]): Promise<Picked> {
  if (announced === null) {
    return candidates.length > 0 ? { definitions: candidates[0], check: 'unchecked' } : { definitions: null, announced: '' }
  }
  for (const candidate of candidates) {
    try {
      if ((await typeHash(candidate)) === announced) return { definitions: candidate, check: 'checked' }
    } catch {
      // A definition the hash cannot describe is not used.
    }
  }
  return { definitions: null, announced }
}
