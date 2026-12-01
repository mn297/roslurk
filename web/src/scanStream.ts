/**
 * Read the scan that `GET /api/scan` streams, one JSON line per result, as the events the systems list shows.
 *
 * The server sends the last finished scan first, with its `age`, then the running scan's result so far each time it
 * changes, then the final one, or one `scan_failed` line. The page keeps one scan and replaces it with each line;
 * it merges nothing. The functions here take values, so the tests feed them chunks and lines.
 */
import { isScan, isScanFailed, type ScanMessage } from './wire'

/** The `Accept` value that asks `GET /api/scan` for one JSON line per result. */
export const SCAN_STREAM_TYPE = 'application/x-ndjson'
/** What the list shows when the answer ends with no final result and no failure line. */
export const SCAN_CUT_TEXT = "the scan's answer ended before the scan did"

/** One line of a scan stream: a scan message, or the text of a scan that failed. */
export type ScanEvent = { scan: ScanMessage } | { failed: string }

/**
 * Cut a stream of text chunks into its lines, each whole line once, whatever the chunk borders.
 *
 * `push` returns the lines a chunk completes, and `end` the text after the last newline, which an answer of one JSON
 * document leaves. Empty lines are dropped.
 */
export function scanLines(): { push: (chunk: string) => string[]; end: () => string[] } {
  let rest = ''
  const whole = (lines: string[]) => lines.map((line) => line.trim()).filter((line) => line !== '')
  return {
    push(chunk) {
      const parts = (rest + chunk).split('\n')
      rest = parts.pop() ?? ''
      return whole(parts)
    },
    end() {
      const last = rest
      rest = ''
      return whole([last])
    },
  }
}

/** Read one line as a scan message or a failure, or null for a line that is neither. */
export function scanEvent(line: string): ScanEvent | null {
  let value: unknown
  try {
    value = JSON.parse(line)
  } catch {
    return null
  }
  if (isScan(value)) return { scan: value }
  return isScanFailed(value) ? { failed: value.text } : null
}

/**
 * Tell whether an event ends the scan that the answer follows: a failure, or that scan's final message.
 *
 * A remembered scan is finished too, but it is an older scan: its `age` tells it apart.
 */
export const scanEnded = (event: ScanEvent) => 'failed' in event || (event.scan.done !== false && event.scan.age === undefined)

/**
 * Pick the scan the page holds after a scan message came: the new one, in place of the held one.
 *
 * One case keeps the held scan: it is a remembered one, with an `age`, and the new one is a running scan's result
 * with no row yet. The remembered rows then stay until a fresh row, or the scan's end, replaces them.
 */
export function takeScan(held: ScanMessage | null, next: ScanMessage): ScanMessage {
  const noRowYet = next.done === false && next.tranches.length === 0
  return held !== null && held.age !== undefined && noRowYet ? held : next
}

/**
 * Read a streamed answer to its end and hand each event to `on`, in order.
 *
 * It returns whether an event ended the scan. An answer with no body, as a test's stand-in may give, is read as
 * one text.
 */
export async function readScan(answer: Response, on: (event: ScanEvent) => void): Promise<boolean> {
  const lines = scanLines()
  let ended = false
  const take = (found: string[]) => {
    for (const line of found) {
      const event = scanEvent(line)
      if (event === null) continue
      on(event)
      ended = ended || scanEnded(event)
    }
  }
  if (answer.body === null) {
    take(lines.push(await answer.text()))
  } else {
    const reader = answer.body.getReader()
    const decoder = new TextDecoder()
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      take(lines.push(decoder.decode(value, { stream: true })))
    }
    take(lines.push(decoder.decode()))
  }
  take(lines.end())
  return ended
}
