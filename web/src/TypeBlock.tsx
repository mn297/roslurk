/**
 * The inspect panel's type tree: the selected topic's type as folds of its fields, down to the primitives, with where
 * its definition came from and how far it is checked.
 */
import { useCallback, useEffect, useMemo, useSyncExternalStore } from 'react'
import { checkText } from './decode'
import { Block } from './PanelBlock'
import { typeTree, type TypeLine } from './typeTree'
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
function TypeLines({ lines }: { lines: TypeLine[] }) {
  return (
    <>
      {lines.map((line) =>
        line.children.length > 0 ? (
          <details key={line.path} open data-field={line.path} className="roslurk-type-fold">
            <summary><TypeText line={line} /></summary>
            <div className="roslurk-type-children"><TypeLines lines={line.children} /></div>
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

/**
 * Show the selected topic's type as a tree of its fields, down to the primitives, from the definition the message block
 * uses; before the first message, from the first candidate, unchecked.
 */
export function TypeBlock({ topic, rosType }: { topic: string; rosType: string }) {
  const { samples, definitions: store } = useStores()
  const subscribe = useCallback((listener: () => void) => samples.subscribe(topic, listener), [samples, topic])
  const newest = useSyncExternalStore(subscribe, () => samples.latest(topic))
  const type = newest?.header.ros_type ?? rosType
  const hash = newest?.header.type_hash ?? null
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
    const check = newest === undefined ? 'not checked: no message yet' : checkText(choice.pick, type, choice.announced)
    head = choice.announced ? from : `${from} · ${check}`
  }
  return (
    <Block name="definition">
      <div data-testid="type-tree" className="roslurk-type-tree">
        <div><code>{type}</code></div>
        <div className={choice !== null && choice.pick.definitions === null ? 'roslurk-warn' : 'roslurk-muted'}>{head}</div>
        {tree !== null && <TypeLines lines={tree.children} />}
      </div>
    </Block>
  )
}
