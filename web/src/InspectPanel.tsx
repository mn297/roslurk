/**
 * The inspect panel at the top of the side column: what discovery knows about the selected element, block by block.
 *
 * It keeps no state of its own. It draws the facts `panelFacts` lists for the page's selection, so a click on the
 * canvas, in the table or on one of its own entries changes what it shows, and closing it clears the selection. An
 * entry under the pointer sets the light store's hover, as a row on the canvas does, and an entry lights while the
 * hovered element lights what it names.
 */
import { createContext, useContext, useState, useSyncExternalStore, type ReactNode } from 'react'
import { CallBlock } from './CallBlock'
import { GoalsBlock } from './GoalsBlock'
import type { ActionItem, CardRef, EndFacts, PanelFacts, ProcessBlock, Qos, ServiceItem, TopicItem } from './facts'
import { MessageBlock } from './MessageBlock'
import { Block } from './PanelBlock'
import { bytesText, rateText } from './rates'
import type { Settings } from './settings'
import { plural } from './text'
import { nodeTransforms } from './tf'
import { PartBlocks, TypeBlock } from './TypeBlock'
import { useStores } from './useSession'

/** px, the width of the side column while the panel shows, by `panelWidth`. */
export const PANEL_PX: Record<Settings['panelWidth'], number> = { medium: 380, narrow: 300, wide: 520 }

type PanelProps = { facts: PanelFacts; settings: Settings; onSelect: (id: string) => void; onClose: () => void; onOpenTf: () => void }

const qosText = (qos: Qos) => `${qos.reliability} · ${qos.durability}`

const EntryActions = createContext<{ lit: boolean; onSelect: (id: string) => void; onOpenTf: () => void }>(
  { lit: false, onSelect: () => {}, onOpenTf: () => {} },
)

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

/**
 * List the transforms a node writes after its topics, while it publishes a TF topic: one entry per transform from the
 * TF tab's message, or, with none, a button that opens the TF tab (R1263).
 */
function Transforms({ node, topics }: { node: string; topics: string[] }) {
  const { tf } = useStores()
  const { onOpenTf } = useContext(EntryActions)
  const message = useSyncExternalStore(tf.subscribe, tf.latest)
  if (topics.length === 0) return null
  const snapshot = tf.names()
  const list = message === null || snapshot === null || message.state !== 'counting' ? null : nodeTransforms(message, snapshot, node)
  return (
    <div className="roslurk-node-tf" data-testid="node-tf">
      <Block name={list === null ? 'Transforms it writes' : `Transforms it writes · ${list.length}`} wide>
        {list === null ? (
          <button type="button" className="roslurk-fact-item roslurk-entry roslurk-muted" onClick={onOpenTf}>open the TF tab to read them</button>
        ) : list.map((item) => (
          <Entry key={item.id} target={item.id}>
            <code>{item.text}</code> <span className="roslurk-muted">{item.rate}</span>
            {item.pills.map((pill) => <span key={pill.text} className={`roslurk-tf-pill roslurk-tf-${pill.severity}`}>{pill.text}</span>)}
          </Entry>
        ))}
      </Block>
    </div>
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

/** Tell whether a call block can call this service: one service type, and a server to answer. */
const callable = (item: ServiceItem) => item.servers.length > 0 && !item.type.includes(', ') && item.type.split('/')[1] === 'srv'

/**
 * Draw one service as a closed fold; the server is asked for its types only once it opens. With `panelCall`, a service
 * with a server holds a call block under its parts.
 */
function ServiceFold({ item, settings }: { item: ServiceItem; settings: Settings }) {
  const [open, setOpen] = useState(false)
  return (
    <details className="roslurk-fact-item roslurk-type-fold" data-service={item.name} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary><code>{item.name}</code> <span className="roslurk-muted">{item.type}</span></summary>
      {open && item.type.split(', ').map((type) => <PartBlocks key={type} rosType={type} />)}
      {open && settings.panelCall && callable(item) && (
        <CallBlock service={item.name} rosType={item.type} clients={item.clients} settings={settings} />
      )}
    </details>
  )
}

/** Draw the services a node serves or calls under `name` and their count; nothing for a node with none. */
function ServiceList({ name, items, settings }: { name: string; items: ServiceItem[]; settings: Settings }) {
  if (items.length === 0) return null
  return (
    <>
      <div className="roslurk-muted roslurk-fact-sub" data-services={name}>{name} {items.length}</div>
      {items.map((item) =>
        settings.panelType ? (
          <ServiceFold key={item.name} item={item} settings={settings} />
        ) : (
          <div key={item.name} className="roslurk-fact-item">
            <code>{item.name}</code> <span className="roslurk-muted">{item.type}</span>
          </div>
        ),
      )}
    </>
  )
}

function Services({ serves, calls, settings }: { serves: ServiceItem[]; calls: ServiceItem[]; settings: Settings }) {
  if (serves.length + calls.length === 0) return null
  return (
    <Block name="services" wide>
      <ServiceList name="serves" items={serves} settings={settings} />
      <ServiceList name="calls" items={calls} settings={settings} />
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
          <Transforms node={facts.id} topics={facts.tf} />
          <Topics name="subscribes" items={facts.subscribes} />
          {facts.services !== null && (
            <>
              <Services serves={facts.services.serves} calls={facts.services.calls} settings={settings} />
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
          {settings.panelMessage && facts.servers.length > 0 && <GoalsBlock key={facts.name} facts={facts} slowAfter={settings.slowAfter} />}
          {settings.panelType && facts.types.length > 0 && <PartBlocks key={facts.name} rosType={facts.types[0]} />}
        </>
      )
    case 'service':
      return (
        <>
          <Head kind="service" name={facts.name} />
          <Block name="type">{facts.types.map((type) => <div key={type}><code>{type}</code></div>)}</Block>
          <Titles name="servers" titles={facts.servers} />
          <Titles name="clients" titles={facts.clients} />
          {settings.panelType && facts.types.length > 0 && <PartBlocks key={facts.name} rosType={facts.types[0]} />}
          {settings.panelCall && callable({ name: facts.name, type: facts.types.join(', '), servers: facts.servers.map((s) => s.title), clients: facts.clientIds }) && (
            <CallBlock key={`call:${facts.name}`} service={facts.name} rosType={facts.types[0]} clients={facts.clientIds} settings={settings} />
          )}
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
 * Show the facts of the selected element, with a close button that clears the selection; a topic also shows its rate,
 * its live message and its type, and an action its parts, from the page's stores, while their settings are on.
 */
export function InspectPanel({ facts, settings, onSelect, onClose, onOpenTf }: PanelProps) {
  const lit = settings.panelLit
  return (
    <section className="roslurk-panel roslurk-inspect" data-testid="inspect" data-panel={facts.kind} aria-label="Inspect">
      <header className="roslurk-panel-head">
        <strong>Inspect</strong>
        <button type="button" className="roslurk-button" data-testid="close-inspect" onClick={onClose}>close</button>
      </header>
      <EntryActions.Provider value={{ lit, onSelect, onOpenTf }}>
        <Body facts={facts} settings={settings} />
      </EntryActions.Provider>
    </section>
  )
}
