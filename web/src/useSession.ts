/**
 * The graph page's session in React: `useGraphSession` makes one `GraphSession` per page and opens and closes its
 * socket, and `Stores` hands the session's stores and the page's light store to every component that reads one.
 */
import { createContext, useContext, useEffect, useState } from 'react'
import type { CallStore } from './calls'
import type { DefinitionStore } from './definitionStore'
import type { DoctorStore } from './doctor'
import type { LightStore } from './lights'
import type { RateStore } from './rates'
import type { SampleStore } from './samples'
import { GraphSession } from './session'
import { patchHook } from './testHook'
import type { TfStore } from './tfStore'
import type { TimelineStore } from './timelineStore'

/**
 * The stores one graph page reads, the session's seven and the page's light store, how a panel asks for a type, and how
 * a call block sends its call.
 */
export type PageStores = {
  rates: RateStore; samples: SampleStore; definitions: DefinitionStore; doctor: DoctorStore; timeline: TimelineStore; lights: LightStore
  calls: CallStore; tf: TfStore
  define: (rosType: string) => void
  call: (service: string, rosType: string, bytes: Uint8Array) => void
}

/** The graph page's stores; each card, row, slot, table row, panel and legend entry reads its own through it. */
export const Stores = createContext<PageStores | null>(null)

/** Give the stores of the graph page that draws this component. */
export function useStores(): PageStores {
  const stores = useContext(Stores)
  if (stores === null) throw new Error('roslurk: a store reader drew outside the graph page')
  return stores
}

const socketUrl = (on: string | null) =>
  `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws${on === null ? '' : '?on=' + encodeURIComponent(on)}`

/**
 * Make the session of address `on` once, open its socket after the first render, and close it when the page goes.
 *
 * The page keys its graph by the address, so `on` stays the same for the life of one session.
 */
export function useGraphSession(on: string | null): GraphSession {
  const [session] = useState(() => new GraphSession(socketUrl(on), { hook: patchHook }))
  useEffect(() => {
    session.start()
    return () => session.stop()
  }, [session])
  return session
}
