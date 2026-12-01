/**
 * The graph page's timeline in React: the history's marks, the past view and its URL key, the keys that step through
 * it, and the cards it flags.
 *
 * `useTimeline` reads the session's timeline store, opens a past view on a click, a step or a loaded `at`, writes `at`
 * while a past view shows, and sets the flag of each card the next change touches. Esc returns to live; the left and
 * right arrows step while the strip shows and no text field has the focus.
 */
import { useCallback, useEffect, useLayoutEffect, useMemo, useState, useSyncExternalStore } from 'react'
import type { CardView } from './cards'
import type { GraphSession } from './session'
import type { Settings } from './settings'
import { entryAt, entryBefore, marks, nextCards, staleCards, step, type Mark } from './timeline'
import type { CardFlag } from './timelineStore'
import type { Snapshot } from './wire'
import { readPage, replaceQuery, writePage } from './url'

const TYPING = new Set(['INPUT', 'TEXTAREA', 'SELECT'])

/** Read and drive one graph page's timeline; `view` is the card view the page draws now, of `snapshot` when live. */
export function useTimeline(session: GraphSession, settings: Settings, view: CardView | null, snapshot: Snapshot | null) {
  const { timeline } = session
  const entries = useSyncExternalStore(timeline.subscribe, timeline.entries)
  const stale = useSyncExternalStore(timeline.subscribe, timeline.stale)
  const past = useSyncExternalStore(timeline.subscribe, timeline.past)
  const notice = useSyncExternalStore(timeline.subscribe, timeline.notice)
  const recording = useSyncExternalStore(timeline.subscribe, timeline.recording)
  // The URL's `at` until the history arrives to name its entry; null once it is settled.
  const [pendingAt, setPendingAt] = useState(() => readPage(location.search).at)

  const shown = useMemo(
    () => (settings.timeline ? marks(entries, stale?.notes ?? [], settings.infra) : []),
    [settings.timeline, entries, stale, settings.infra],
  )
  const onMark = useCallback((mark: Mark) => {
    const entry = entryBefore(entries, mark)
    if (entry !== null) void session.showPast(entry.seq)
  }, [entries, session])
  const onStep = useCallback((direction: -1 | 1) => {
    const next = step(entries, past?.seq ?? null, direction)
    if (next === 'live') session.showLive()
    else void session.showPast(next.seq)
  }, [entries, past, session])
  const onLive = useCallback(() => session.showLive(), [session])

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (event.target instanceof Element && TYPING.has(event.target.tagName)) return
      if (event.key === 'Escape' && past !== null) onLive()
      else if (settings.timeline && event.key === 'ArrowLeft') onStep(-1)
      else if (settings.timeline && event.key === 'ArrowRight' && past !== null) onStep(1)
      else return
      event.preventDefault()
    }
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [past, settings.timeline, onLive, onStep])

  // A loaded `at` opens the newest entry not after it once the history arrives; with none, the live view.
  useEffect(() => {
    if (pendingAt === null || entries.length === 0) return
    const entry = entryAt(entries, pendingAt)
    setPendingAt(null)
    if (entry !== null) void session.showPast(entry.seq)
  }, [pendingAt, entries, session])
  useEffect(() => {
    if (pendingAt !== null) return // The URL keeps its `at` until the history names it.
    replaceQuery(writePage(location.search, { at: past?.time ?? null }))
  }, [past, pendingAt])

  // The cards read their flag before the paint, so no card shows the flag of the last view. Stale is about now, so
  // only the live view draws it; a past view lights the cards the next change touches.
  useLayoutEffect(() => {
    const flags = new Map<string, CardFlag>()
    if (past !== null && settings.pastNext && view !== null) {
      const drawn = new Set(view.cards.map((card) => card.id))
      for (const id of nextCards(entries, past.seq)) if (drawn.has(id)) flags.set(id, 'next')
    }
    if (past === null && view !== null && snapshot !== null && stale !== null) {
      for (const id of staleCards(view, snapshot, new Set(stale.participants), settings)) flags.set(id, 'stale')
    }
    timeline.setCardFlags(flags)
  }, [timeline, past, settings, view, snapshot, stale, entries])

  return { entries, past, notice, recording, marks: shown, onMark, onStep, onLive }
}
