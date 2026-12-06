/**
 * Write a service request in the page: check a value field by field against its parsed type, then write it as
 * little-endian plain CDR with its 4-byte encapsulation header, the bytes `decodeSample` reads back.
 *
 * The check comes first because `MessageWriter` writes 0, `false` or `""` for a field it cannot read, and a request
 * can command a robot: a misspelt key must fail with its field path, never go out as a zero. Nothing here imports React.
 */
import type { MessageDefinition, MessageDefinitionField } from '@foxglove/message-definition'
import { MessageWriter } from '@foxglove/rosmsg2-serialization'
import { short, type Definitions } from './decode'

type Fields = MessageDefinitionField[]

// The bounds of each integer type, both ends included.
const INTEGERS: Record<string, readonly [bigint, bigint]> = {
  int8: [-128n, 127n], uint8: [0n, 255n], int16: [-32768n, 32767n], uint16: [0n, 65535n],
  int32: [-2147483648n, 2147483647n], uint32: [0n, 4294967295n],
  int64: [-9223372036854775808n, 9223372036854775807n], uint64: [0n, 18446744073709551615n],
}
const WIDE = new Set(['int64', 'uint64'])
const FLOAT32_MAX = 3.4028234663852886e38
const SAFE = BigInt(Number.MAX_SAFE_INTEGER)
// The parser reads `builtin_interfaces/Time` and `Duration` as the primitives `time` and `duration`; both hold these.
const TIME_FIELDS: Fields = [
  { name: 'sec', type: 'int32', isComplex: false, isArray: false },
  { name: 'nanosec', type: 'uint32', isComplex: false, isArray: false },
]
const isTime = (type: string) => type === 'time' || type === 'duration'

const at = (path: string, key: string) => (path ? `${path}.${key}` : key)
const kind = (type: string) => `${type.startsWith('int') ? 'an' : 'a'} ${type}`

/** Find the fields of a type and of each type it nests, or throw for a type the definitions lack. */
function lookup(definitions: Definitions) {
  const types = new Map(definitions.definitions.map((d) => [d.name ?? '', d]))
  return (name: string): MessageDefinition => {
    const found = types.get(name)
    if (found === undefined) throw new Error(`no definition of ${name}`)
    return found
  }
}

/** Return a copy of `value` in the form `MessageWriter` writes, or throw an Error that names the first wrong field. */
function checked(definitions: Definitions, rosType: string, value: unknown): Record<string, unknown> {
  const need = lookup(definitions)

  const struct = (fields: Fields, given: unknown, path: string): Record<string, unknown> => {
    if (typeof given !== 'object' || given === null || Array.isArray(given) || ArrayBuffer.isView(given)) {
      throw new Error(`${path || rosType}: not an object`)
    }
    const own = fields.filter((f) => !f.isConstant)
    const names = new Set(own.map((f) => f.name))
    for (const key of Object.keys(given)) if (!names.has(key)) throw new Error(`${at(path, key)}: no such field`)
    const out: Record<string, unknown> = {}
    for (const field of own) {
      if (!Object.hasOwn(given, field.name)) throw new Error(`${at(path, field.name)}: missing`)
      out[field.name] = member(field, (given as Record<string, unknown>)[field.name], at(path, field.name))
    }
    return out
  }

  const member = (field: MessageDefinitionField, given: unknown, path: string): unknown => {
    if (!field.isArray) return one(field, given, path)
    const items = Array.isArray(given) ? given
      : ArrayBuffer.isView(given) && !(given instanceof DataView) ? Array.from(given as unknown as ArrayLike<unknown>) : null
    if (items === null) throw new Error(`${path}: not an array`)
    if (field.arrayLength !== undefined && items.length !== field.arrayLength) {
      throw new Error(`${path}: ${items.length} items, not ${field.arrayLength}`)
    }
    if (field.arrayUpperBound !== undefined && items.length > field.arrayUpperBound) {
      throw new Error(`${path}: ${items.length} items, over the bound ${field.arrayUpperBound}`)
    }
    return items.map((item, i) => one(field, item, `${path}[${i}]`))
  }

  const one = (field: MessageDefinitionField, given: unknown, path: string): unknown => {
    const type = field.type
    if (field.isComplex) return struct(need(type).definitions, given, path)
    if (isTime(type)) return struct(TIME_FIELDS, given, path)
    const wrong = () => new Error(`${path}: not ${kind(type)}`)
    switch (type) {
      case 'bool':
        if (typeof given !== 'boolean') throw wrong()
        return given
      case 'string': {
        if (typeof given !== 'string') throw wrong()
        const size = new TextEncoder().encode(given).length
        if (field.upperBound !== undefined && size > field.upperBound) throw new Error(`${path}: ${size} bytes, over the bound ${field.upperBound}`)
        return given
      }
      case 'float32':
      case 'float64':
        if (typeof given !== 'number') throw wrong()
        if (type === 'float32' && Number.isFinite(given) && Math.abs(given) > FLOAT32_MAX) {
          throw new Error(`${path}: ${given} is out of range for float32`)
        }
        return given
      case 'wstring':
        // The CDR form of a wstring differs between DDS vendors, so neither `MessageWriter` nor `MessageReader` has one.
        throw new Error(`${path}: wstring is not supported`)
    }
    const range = INTEGERS[type]
    if (range === undefined) throw new Error(`${path}: no writer for ${type}`)
    const wide = WIDE.has(type)
    let integer: bigint
    if (typeof given === 'number' && Number.isInteger(given)) {
      // JSON.parse has already rounded such a number: 9007199254740993 arrives as 9007199254740992.
      if (wide && !Number.isSafeInteger(given)) {
        throw new Error(`${path}: ${given} is past 2^53, where a number loses digits; write it as a decimal string`)
      }
      integer = BigInt(given)
    } else if (wide && typeof given === 'bigint') integer = given
    else if (wide && typeof given === 'string' && /^-?\d+$/.test(given)) integer = BigInt(given)
    else throw wrong()
    if (integer < range[0] || integer > range[1]) throw new Error(`${path}: ${integer} is out of range for ${type}`)
    return wide ? integer : Number(integer)
  }

  return struct(need(short(rosType)).definitions, value, '')
}

/**
 * Write `value` as a `rosType` message: CDR, little-endian, after the header `00 01 00 00`.
 *
 * A 64-bit integer takes a number up to 2^53, a bigint or a decimal string; a primitive sequence takes an array or a
 * typed array. Throws an Error naming the field path for a missing field, an unknown key, a value of the wrong kind,
 * a number outside its type's range, a fixed array of the wrong length, and a sequence or string over its bound.
 */
export function encodeMessage(definitions: Definitions, rosType: string, value: unknown): Uint8Array {
  const message = checked(definitions, rosType, value)
  const root = lookup(definitions)(short(rosType))
  // `MessageWriter` skips a type that holds only constants when it looks for the root, and writes no constant, so it
  // gets none: such a type then writes the one uint8 of an empty type.
  const types = [root, ...definitions.definitions.filter((d) => d !== root)]
  return new MessageWriter(types.map((d) => ({ ...d, definitions: d.definitions.filter((f) => !f.isConstant) }))).writeMessage(message)
}

/** Give a parsed `.msg` default in a form JSON can hold: a 64-bit integer as a number, or past 2^53 as a decimal string. */
function plain(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(plain)
  if (typeof value === 'bigint') return value >= -SAFE && value <= SAFE ? Number(value) : value.toString()
  return value
}

/**
 * Build the value a new `rosType` request starts as: each field's `.msg` default, else 0, `false`, `""`, an empty
 * sequence, a fixed array of zeros of its length, or a nested prototype. `JSON.stringify` writes it, and
 * `encodeMessage` takes it.
 */
export function prototype(definitions: Definitions, rosType: string): Record<string, unknown> {
  const need = lookup(definitions)
  const struct = (fields: Fields): Record<string, unknown> =>
    Object.fromEntries(fields.filter((f) => !f.isConstant).map((field) => [field.name, start(field)]))
  const one = (field: MessageDefinitionField): unknown => {
    if (field.isComplex) return struct(need(field.type).definitions)
    if (isTime(field.type)) return struct(TIME_FIELDS)
    if (field.type === 'bool') return false
    return field.type === 'string' || field.type === 'wstring' ? '' : 0
  }
  const start = (field: MessageDefinitionField): unknown => {
    if (field.defaultValue !== undefined) return plain(field.defaultValue)
    return field.isArray ? Array.from({ length: field.arrayLength ?? 0 }, () => one(field)) : one(field)
  }
  return struct(need(short(rosType)).definitions)
}
