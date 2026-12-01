/**
 * The inspect panel at the top of the side column: what discovery knows about the selected element, block by block.
 *
 * It keeps no state of its own. It draws the facts `panelFacts` lists for the page's selection, so a click on the
 * canvas, in the table or on one of its own entries changes what it shows, and closing it clears the selection. An
 * entry under the pointer sets the light store's hover, as a row on the canvas does, and an entry lights while the
 * hovered element lights what it names.
 */
import { createContext, useContext, useSyncExternalStore, type ReactNode } from 'react'
import type { ActionItem, CardRef, EndFacts, NamedType, PanelFacts, ProcessBlock, Qos, TopicItem } from './facts'
import { MessageBlock } from './MessageBlock'
import { Block } from './PanelBlock'
import { bytesText, rateText } from './rates'
import type { Settings } from './settings'
import { plural } from './text'
import { TypeBlock } from './TypeBlock'
import { useStores } from './useSession'

/** px, the width of the side column while the panel shows, by `panelWidth`. */
export const PANEL_PX: Record<Settings['panelWidth'], number> = { medium: 380, narrow: 300, wide: 520 }

type PanelProps = { facts: PanelFacts; settings: Settings; onSelect: (id: string) => void; onClose: () => void }

const qosText = (qos: Qos) => `${qos.reliability} · ${qos.durability}`

const EntryActions = createContext<{ lit: boolean; onSelect: (id: string) => void }>({ lit: false, onSelect: () => {} })

const LINE_WORDS: Partial<Record<string, string>> = { no_writer: 'no writer', off: 'not subscribing: serve --no-subscribe' }

/** Show the selected topic's rate as a row shows it, then its bytes per second and the writers roslurk matched. */
function RateLine({ topic }: { topic: string }) {
  const { rates } = useStores()
  const entry = useSyncExternalStore(rates.subscribe, () => rates.entry(topic))
  const { text, title } = rateText(entry)
  const parts = [text || (entry ? (LINE_WORDS[entry.state] ?? entry.state) : '…')]
  if (entry?.bytes_per_s != null) parts.push(bytesText(entry.bytes_per_s))
  if (entry?.matched != null) parts.push(`${plural(entry.matched, 'writer')} matched`)
  return (
    <Block name="rate">
      <span data-testid="rate-line" data-rate={entry?.state ?? 'none'} title={title ?? undefined}>{parts.join(' · ')}</span>
    </Block>
  )
}

/** Draw one line that names an element on the canvas as a button; with no target it is plain text. */
function Entry({ target, children }: { target: string | null; children: ReactNode }) {
  const { lit, onSelect } = useContext(EntryActions)
  const { lights } = useStores()
  const on = useSyncExternalStore(lights.subscribe, () => lit && target !== null && lights.hoverLights(target))
  if (target === null) return <div className="roslurk-fact-item">{children}</div>
  return (
    <button
      type="button"
      className={`roslurk-fact-item roslurk-entry${on ? ' roslurk-lit' : ''}`}
      data-select={target}
      onClick={() => {
        lights.hover(null) // The panel redraws for the new selection, and this button may leave without a mouseleave.
        onSelect(target)
      }}
      onMouseEnter={() => lights.hover(target)}
      onMouseLeave={() => lights.hover(null)}
    >
      {children}
    </button>
  )
}

function Head({ kind, name }: { kind: string; name: string }) {
  return (
    <div className="roslurk-inspect-head">
      <span className="roslurk-muted">{kind}</span> <code>{name}</code>
    </div>
  )
}

function Processes({ block }: { block: ProcessBlock | null }) {
  if (block === null) return null
  return (
    <Block name="process">
      {block.duplicate !== null && <div className="roslurk-warn">duplicate name: {block.duplicate} participants</div>}
      {block.processes.map((p) => (
        <div key={p.participant} className="roslurk-fact-item">
          <div>{p.pid === null ? p.name : `${p.name} · pid ${p.pid}`}</div>
          <div className="roslurk-muted">{[p.host ?? 'host unknown', p.vendor].filter(Boolean).join(' · ')}</div>
          {p.exe !== undefined && <div className="roslurk-muted" data-testid="exe">executable <code>{p.exe}</code></div>}
          {p.command !== undefined && <div className="roslurk-muted" data-testid="command">command <code>{p.command}</code></div>}
          <code className="roslurk-muted">{p.participant}</code>
        </div>
      ))}
    </Block>
  )
}

function Topics({ name, items }: { name: string; items: TopicItem[] }) {
  return (
    <Block name={name}>
      {items.length === 0 && <span className="roslurk-muted">none</span>}
      {items.map((item) => (
        <Entry key={item.name} target={item.link}>
          <code>{item.name}</code> <span className="roslurk-muted">{item.type}</span>
          {item.qos !== null && <div className="roslurk-muted">{qosText(item.qos)}</div>}
        </Entry>
      ))}
    </Block>
  )
}

function Actions({ name, items }: { name: string; items: ActionItem[] }) {
  if (items.length === 0) return null
  return (
    <Block name={name}>
      {items.map((item) => (
        <Entry key={item.name} target={item.link}>
          <code>{item.name}</code> <span className="roslurk-muted">{item.type}</span>
        </Entry>
      ))}
    </Block>
  )
}

function Named({ name, items }: { name: string; items: NamedType[] }) {
  if (items.length === 0) return null
  return (
    <Block name={name}>
      {items.map((item) => (
        <div key={item.name} className="roslurk-fact-item">
          <code>{item.name}</code> <span className="roslurk-muted">{item.type}</span>
        </div>
      ))}
    </Block>
  )
}

function Ends({ name, ends }: { name: string; ends: EndFacts[] }) {
  return (
    <Block name={name}>
      {ends.length === 0 && <span className="roslurk-muted">none</span>}
      {ends.map((end, i) => (
        <Entry key={i} target={end.target}>
          <div><code>{end.title}</code> <span className="roslurk-muted roslurk-nowrap">{end.process}</span></div>
          {end.qos !== null && <div className="roslurk-muted">{qosText(end.qos)}</div>}
        </Entry>
      ))}
    </Block>
  )
}

function Titles({ name, titles }: { name: string; titles: (string | CardRef)[] }) {
  return (
    <Block name={name}>
      {titles.length === 0 && <span className="roslurk-muted">none</span>}
      {titles.map((item) => {
        const ref = typeof item === 'string' ? { title: item, target: null } : item
        return <Entry key={ref.title} target={ref.target}><code>{ref.title}</code></Entry>
      })}
    </Block>
  )
}

function Body({ facts, settings }: { facts: PanelFacts; settings: Settings }) {
  switch (facts.kind) {
    case 'node':
      return (
        <>
          <Head kind="node" name={facts.id} />
          <Block name="namespace"><code>{facts.namespace}</code></Block>
          <Processes block={facts.process} />
          <Topics name="publishes" items={facts.publishes} />
          <Topics name="subscribes" items={facts.subscribes} />
          {facts.services !== null && (
            <>
              <Named name="serves" items={facts.services.serves} />
              <Named name="calls" items={facts.services.calls} />
              <Actions name="action server" items={facts.services.actionsServed} />
              <Actions name="action client" items={facts.services.actionsCalled} />
            </>
          )}
        </>
      )
    case 'process':
      return (
        <>
          <Head kind="process" name={facts.title} />
          <Processes block={facts.process} />
          <Topics name="publishes" items={facts.publishes} />
          <Topics name="subscribes" items={facts.subscribes} />
        </>
      )
    case 'process-box':
      return (
        <>
          <Head kind="process" name={facts.title} />
          <Processes block={facts.process} />
          <Titles name="nodes" titles={facts.nodes} />
        </>
      )
    case 'namespace':
      return (
        <>
          <Head kind="namespace" name={facts.namespace} />
          <Titles name="nodes" titles={facts.nodes} />
        </>
      )
    case 'topic':
      return (
        <>
          <Head kind="topic" name={facts.name} />
          <Block name="type">
            {facts.types.map((type) => <div key={type}><code>{type}</code></div>)}
            {facts.state !== null && <div className="roslurk-muted">{facts.state}</div>}
          </Block>
          <Ends name="writers" ends={facts.writers} />
          <Ends name="readers" ends={facts.readers} />
          {settings.panelRate && <RateLine topic={facts.name} />}
          {settings.panelMessage && facts.types.length > 0 && <MessageBlock key={facts.name} topic={facts.name} rosType={facts.types[0]} settings={settings} />}
          {settings.panelType && facts.types.length > 0 && <TypeBlock key={`type:${facts.name}`} topic={facts.name} rosType={facts.types[0]} />}
        </>
      )
    case 'action':
      return (
        <>
          <Head kind="action" name={facts.name} />
          <Block name="type">{facts.types.map((type) => <div key={type}><code>{type}</code></div>)}</Block>
          <Titles name="servers" titles={facts.servers} />
          <Titles name="clients" titles={facts.clients} />
        </>
      )
    case 'pair':
      return (
        <>
          <Head kind="links" name={`${facts.source} to ${facts.target}`} />
          <Block name="carries">
            {facts.links.map((link) => (
              <Entry key={link.id} target={link.id}>
                <code>{link.name}</code> <span className="roslurk-muted">{link.kind}</span>
              </Entry>
            ))}
          </Block>
        </>
      )
  }
}

/**
 * Show the facts of the selected element, with a close button that clears the selection; a topic also shows its rate
 * and its live message from the page's stores, while their settings are on.
 */
export function InspectPanel({ facts, settings, onSelect, onClose }: PanelProps) {
  const lit = settings.panelLit
  return (
    <section className="roslurk-panel roslurk-inspect" data-testid="inspect" data-panel={facts.kind} aria-label="Inspect">
      <header className="roslurk-panel-head">
        <strong>Inspect</strong>
        <button type="button" className="roslurk-button" data-testid="close-inspect" onClick={onClose}>close</button>
      </header>
      <EntryActions.Provider value={{ lit, onSelect }}>
        <Body facts={facts} settings={settings} />
      </EntryActions.Provider>
    </section>
  )
}
