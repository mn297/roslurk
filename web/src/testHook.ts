/**
 * The browser tests' window into the page: `window.__roslurk` and the counts the page writes into it.
 *
 * The canvas writes its drawing counts after each drawing; the page, the inspect panel and the doctor store patch
 * their own fields. Playwright reads the object with `page.waitForFunction`; no product code reads it.
 */
import type { Severity } from './wire'

/** Counts the browser tests read after each snapshot is drawn. */
export type RoslurkHook = {
  seq: number
  layoutMs: number
  layouts: number // layouts run since the page loaded; a click, a hover or a panel adds none
  cards: number
  frames: number // open frames
  boxes: number // folded frames
  quiet: number // quiet lists
  lines: number
  loadedAt: number // ms since epoch, set once at page load
  samples?: number // `sample` frames received since the page loaded
  subscribed?: number // the taps the server holds, from the latest `rates` message
  decodedAt?: number // `performance.now()` when the message block last showed its first decoded message
  doctor?: DoctorHook
}

/** What the page's doctor store shows now, for the browser tests. */
export type DoctorHook = {
  messages: number // doctor messages received since the page loaded
  findings: string[] // `<check> <subject>` of each shown finding, in the list's order
  counts: Record<Severity, number> // the shown findings by severity
  marks: number // rows and card titles that carry `data-doctor`
}

/** ms since epoch when the page's script loaded. */
export const loadedAt = Date.now()

/** Set some fields of `window.__roslurk` and keep the others. */
export function patchHook(patch: Partial<RoslurkHook>) {
  window.__roslurk = { ...(window.__roslurk as RoslurkHook), ...patch }
}

declare global {
  interface Window {
    __roslurk?: RoslurkHook
  }
}
