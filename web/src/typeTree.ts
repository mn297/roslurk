/**
 * Break a parsed ROS 2 message type into a tree of its fields, every nested type opened down to the primitives, as the
 * inspect panel draws it.
 *
 * It reads the same `Definitions` the decoder reads, from the server's `.msg` texts or from the bundled Jazzy set.
 * Nothing here imports React.
 */
import type { MessageDefinition, MessageDefinitionField } from '@foxglove/message-definition'
import { TIME_TYPES, long, type Definitions } from './decode'

/** One line of the tree: a field or a constant, its type text, its value, and the fields of its nested type. */
export type TypeLine = {
  path: string // the field names from the root, joined by `.`; '' for the root
  name: string
  type: string // in full, with its bound and array suffix: `geometry_msgs/msg/Point[]`, `string<=10`, `float64[9]`
  value: string | null // a constant's value or a field's default value, as text
  constant: boolean
  children: TypeLine[]
}

// The bundle writes `builtin_interfaces/Time` and `Duration` as the primitives `time` and `duration` (`TIME_TYPES`);
// ROS 2 declares both as a type with the fields `int32 sec` and `uint32 nanosec`.
const TIME_FIELDS = [['sec', 'int32'], ['nanosec', 'uint32']] as const

function valueText(value: unknown): string {
  if (typeof value === 'bigint') return value.toString()
  if (Array.isArray(value)) return `[${value.map(valueText).join(', ')}]`
  return typeof value === 'string' ? JSON.stringify(value) : String(value)
}

function arraySuffix(field: MessageDefinitionField): string {
  if (!field.isArray) return ''
  if (field.arrayLength !== undefined) return `[${field.arrayLength}]`
  if (field.arrayUpperBound !== undefined) return `[<=${field.arrayUpperBound}]`
  return '[]'
}

const PARTS: Partial<Record<string, readonly string[]>> = { action: ['Goal', 'Result', 'Feedback'], srv: ['Request', 'Response'] }

/** Name the parts of a service or action type, such as `goal` and `pkg/action/X_Goal`; none for a message type. */
export const partTypes = (rosType: string): { name: string; type: string }[] =>
  (PARTS[rosType.split('/')[1]] ?? []).map((part) => ({ name: part.toLowerCase(), type: `${rosType}_${part}` }))

/** Return the tree of a parsed type: the root names the type, and its children are the fields, then the constants. */
export function typeTree(definitions: Definitions): TypeLine {
  const byName = new Map(definitions.definitions.map((d) => [d.name ?? '', d]))

  const lines = (definition: MessageDefinition, prefix: string, open: ReadonlySet<string>): TypeLine[] => {
    const owner = definition.name ?? ''
    const at = (name: string) => (prefix ? `${prefix}.${name}` : name)
    const fields = definition.definitions.filter((f) => !f.isConstant).map((field): TypeLine => {
      const path = at(field.name)
      let type = field.type
      let children: TypeLine[] = []
      if (field.isComplex) {
        type = long(field.type)
        const nested = byName.get(field.type)
        // A type that holds itself would never end; ROS 2 forbids it, so this guards a broken definition only.
        if (nested !== undefined && !open.has(field.type)) children = lines(nested, path, new Set([...open, field.type]))
      } else if (field.type in TIME_TYPES) {
        type = TIME_TYPES[field.type]
        children = TIME_FIELDS.map(([name, primitive]) => ({
          path: `${path}.${name}`, name, type: primitive, value: null, constant: false, children: [],
        }))
      } else if (definitions.bytes.has(`${owner}.${field.name}`)) {
        type = 'byte'
      } else if (field.upperBound !== undefined && (field.type === 'string' || field.type === 'wstring')) {
        type = `${field.type}<=${field.upperBound}`
      }
      const value = field.defaultValue === undefined ? null : valueText(field.defaultValue)
      return { path, name: field.name, type: type + arraySuffix(field), value, constant: false, children }
    })
    const constants = definition.definitions.filter((f) => f.isConstant).map((field): TypeLine => ({
      path: at(field.name),
      name: field.name,
      type: definitions.bytes.has(`${owner}.${field.name}`) ? 'byte' : field.type,
      value: field.valueText ?? valueText(field.value),
      constant: true,
      children: [],
    }))
    return [...fields, ...constants]
  }

  const root = definitions.definitions[0]
  return {
    path: '', name: '', type: definitions.rosType, value: null, constant: false,
    children: lines(root, '', new Set([root.name ?? ''])),
  }
}
