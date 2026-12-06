/**
 * The inspect panel's type trees: the selected topic's type, or each part of a service or action, as folds of its
 * fields, down to the primitives, with where its definition came from and how far it is checked.
 */
import { useCallback, useEffect, useMemo, useSyncExternalStore } from 'react'
import { checkText } from './decode'
import { Block } from './PanelBlock'
import { partTypes, typeTree, type TypeLine } from './typeTree'
import { useStores } from './useSession'

function TypeText({ line }: { line: TypeLine }) {
  return (
    <>
      <code>{line.name}</code> <span className="roslurk-type-name">{line.type}</span>
      {line.value !== null && <span className="roslurk-muted"> = {line.value}</span>}
    </>
  )
}

/** Draw a field with no nested type as one line, and one with a nested type as a fold that holds its fields. */
function TypeLines({ lines, open }: { lines: TypeLine[]; open: boolean }) {
  return (
    <>
      {lines.map((line) =>
        line.children.length > 0 ? (
          <details key={line.path} open={open} data-field={line.path} className="roslurk-type-fold">
            <summary><TypeText line={line} /></summary>
            <div className="roslurk-type-children"><TypeLines lines={line.children} open={open} /></div>
          </details>
        ) : (
          <div key={line.path} data-field={line.path} className={line.constant ? 'roslurk-type-line roslurk-muted' : 'roslurk-type-line'}>
            <TypeText line={line} />
          </div>
        ),
      )}
    </>
  )
}

type DefinitionProps = {
  name: string
  type: string
  hash: string | null
  unread: string | null // why no message checks the definition; null when one does
  open: boolean // whether the nested types start unfolded
  tucked: boolean // whether a found definition names its source in the type line's tooltip, not on a line of its own
}

/** Draw one type's tree under `name`, with where its definition came from. */
function Definition({ name, type, hash, unread, open, tucked }: DefinitionProps) {
  const { definitions: store } = useStores()
  const key = useSyncExternalStore(store.subscribe, () => store.keyOf(type, hash))
  useEffect(() => {
    void store.pick(type, hash)
  }, [store, type, hash, key])
  const choice = useSyncExternalStore(store.subscribe, () => store.choice(type, hash))
  const definitions = choice?.pick.definitions ?? null
  const tree = useMemo(() => (definitions !== null ? typeTree(definitions) : null), [definitions])
  let head = 'checking the definition'
  if (choice !== null && choice.pick.definitions === null) head = checkText(choice.pick, type, false)
  else if (choice !== null) {
    const from = choice.fromServer ? `from ${choice.source ?? 'the server'}` : 'from the bundled Jazzy set'
    // The writer's own type needs no message to check it against.
    const check = unread !== null ? `not checked: ${unread}` : checkText(choice.pick, type, choice.announced)
    head = choice.announced ? from : `${from} · ${check}`
  }
  // A missing definition and a running check stay on a line: a tooltip would hide why the tree is empty.
  const inTitle = tucked && definitions !== null
  return (
    <Block name={name} wide>
      <div data-testid="type-tree" className="roslurk-type-tree">
        <div title={inTitle ? head : undefined}><code>{type}</code></div>
        {!inTitle && <div className={choice !== null && choice.pick.definitions === null ? 'roslurk-warn' : 'roslurk-muted'}>{head}</div>}
        {tree !== null && <TypeLines lines={tree.children} open={open} />}
        {tree?.children.length === 0 && <div className="roslurk-type-line roslurk-muted">no field</div>}
      </div>
    </Block>
  )
}

/**
 * Show the selected topic's type as a tree of its fields, down to the primitives, from the definition the message block
 * uses; before the first message, from the first candidate, unchecked.
 */
export function TypeBlock({ topic, rosType }: { topic: string; rosType: string }) {
  const { samples } = useStores()
  const subscribe = useCallback((listener: () => void) => samples.subscribe(topic, listener), [samples, topic])
  const newest = useSyncExternalStore(subscribe, () => samples.latest(topic))
  return (
    <Definition
      name="definition"
      type={newest?.header.ros_type ?? rosType}
      hash={newest?.header.type_hash ?? null}
      unread={newest === undefined ? 'no message yet' : null}
      open
      tucked={false}
    />
  )
}

/**
 * Ask the server for a service or action type, and show each of its parts as a tree of its fields, the source of each
 * definition in its type line's tooltip.
 *
 * Nested types start folded: the goal of `moveit_msgs/action/MoveGroup` would push its result off the panel.
 */
export function PartBlocks({ rosType }: { rosType: string }) {
  const { define } = useStores()
  useEffect(() => define(rosType), [define, rosType])
  return (
    <>
      {partTypes(rosType).map(({ name, type }) => (
        <Definition key={type} name={name} type={type} hash={null} unread="no message read" open={false} tucked />
      ))}
    </>
  )
}
