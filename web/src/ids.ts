/**
 * The ids of the card page's elements: one constructor per kind, and `parseId`, which tells an id's kind and parts.
 *
 * The canvas, the lights, the doctor marks, the topic table and the selection all key on these texts, and the browser
 * tests read them from the page, so the constructors write them exactly as they are. Every other module builds an id
 * here and reads one through `parseId`. Nothing here imports React, React Flow or elkjs.
 */

/** Name a node's card: `node:/a/b/talker`. */
export const nodeCardId = (node: string) => `node:${node}`

/** Name the card of a process's endpoints that belong to no node: `proc:<participant id>`. */
export const processCardId = (participant: string) => `proc:${participant}`

/** Name the frame of one OS process, and the box it folds to: `pg:<participant id>`. */
export const processFrameId = (participant: string) => `pg:${participant}`

/** Name the frame of one namespace, and the box it folds to: `ns:/a/b`. */
export const namespaceFrameId = (namespace: string) => `ns:${namespace}`

/** Name the quiet list inside a frame, or at the top level with `null`: `quiet:<frame id>` or `quiet:root`. */
export const quietListId = (frame: string | null) => `quiet:${frame ?? 'root'}`

/** Name a row, as the page's `data-row` and a port do: `<card id>|<side>|<topic>`. */
export const rowId = (cardId: string, row: { side: 'in' | 'out'; topic: string }) => `${cardId}|${row.side}|${row.topic}`

/** The kinds of link the page draws: a topic, an action, or a service while the `services` setting is on. */
export type LinkKind = 'topic' | 'action' | 'service'

/** Name the line of one link from a writer's row to a reader's row: `line:<topic|action|service>:<name>:<writer>><reader>`. */
export const lineId = (kind: LinkKind, name: string, writer: string, reader: string) =>
  `line:${kind}:${name}:${writer}>${reader}`

/**
 * Name the line from a writer's end to a reader's end, at least one of them a box, that carries every link between
 * them in that direction: `line:pair:<writer end>><reader end>`.
 */
export const pairLineId = (source: string, target: string) => `line:pair:${source}>${target}`

/** Name a topic, action or service as a table row and its selection do: `link:<kind>:<name>`. */
export const linkId = (kind: LinkKind, name: string) => `link:${kind}:${name}`

/** What `parseId` reads from an id: its kind, and the parts the page's readers need. */
export type ParsedId =
  | { kind: 'link'; link: LinkKind; name: string }
  | { kind: 'row'; card: string; side: 'in' | 'out'; topic: string }
  | { kind: 'line' } // a reader finds the line in the view by its whole id
  | { kind: 'node-card'; node: string }
  | { kind: 'process-card'; participant: string }
  | { kind: 'process-frame'; participant: string }
  | { kind: 'namespace-frame'; namespace: string }
  | { kind: 'quiet'; frame: string | null }
  | { kind: 'unknown' }

/**
 * Tell an id's kind by its form, and take it apart.
 *
 * A link id is read first and a row id, the one form with `|`, second, so a row of a node's card reads as a row. A
 * text of no known form, or a link or row id with a bad kind or side, is `unknown`.
 */
export function parseId(id: string): ParsedId {
  if (id.startsWith('link:')) {
    const colon = id.indexOf(':', 5)
    const link = id.slice(5, colon)
    if (colon < 0 || (link !== 'topic' && link !== 'action' && link !== 'service')) return { kind: 'unknown' }
    return { kind: 'link', link, name: id.slice(colon + 1) }
  }
  if (id.includes('|')) {
    const [card, side, topic, ...rest] = id.split('|')
    if (rest.length > 0 || topic === undefined || (side !== 'in' && side !== 'out')) return { kind: 'unknown' }
    return { kind: 'row', card, side, topic }
  }
  if (id.startsWith('line:')) return { kind: 'line' }
  if (id.startsWith('node:')) return { kind: 'node-card', node: id.slice(5) }
  if (id.startsWith('proc:')) return { kind: 'process-card', participant: id.slice(5) }
  if (id.startsWith('pg:')) return { kind: 'process-frame', participant: id.slice(3) }
  if (id.startsWith('ns:')) return { kind: 'namespace-frame', namespace: id.slice(3) }
  if (id.startsWith('quiet:')) {
    const frame = id.slice(6)
    return { kind: 'quiet', frame: frame === 'root' ? null : frame }
  }
  return { kind: 'unknown' }
}
