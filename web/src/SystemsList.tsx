/**
 * The systems list, the page's left panel: every system the server's scan finds, with the shell's own address as the
 * first row, the scan's unread and Discovery Server lines, and a form that writes an address and its shell lines.
 *
 * A click on an address, or the form's `Open`, shows that address's graph beside the panel without a reload. The page
 * holds the scan (`useScan`), so the list and the header picker show the same rows; a scan takes `start.scan_seconds`
 * on a live `serve`, and its rows come while it runs. Until a new scan has a row, the list shows the rows of the
 * server's last scan and says how old they are.
 */
import { useCallback, useEffect, useRef, useState, type MouseEvent } from 'react'
import { SCAN_CUT_TEXT, SCAN_STREAM_TYPE, readScan, takeScan } from './scanStream'
import { DEMOS, ageSentence, formAddress, scanSentence, serverLines, startPicks, unreadLines, type SystemRow } from './systems'
import { writePage } from './url'
import type { ScanMessage, StartMessage } from './wire'

const ENV_DELAY_MS = 200 // the form asks for the env lines this long after its last change
const COPIED_MS = 2000 // the Copy button reads `Copied` this long

/** Link to the page of an address, with the list shown and every other key of the current URL, for a new tab. */
const pageHref = (address: string) => '/' + writePage(location.search, { on: address, systems: true })

/** Tell a plain left click, which the page handles, from one the browser should handle, as Ctrl+click for a new tab. */
const plainClick = (event: MouseEvent) => event.button === 0 && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey

/** The scan the page holds, when it came, the state of the one that runs, and the calls that start one. */
export type ScanState = {
  scan: ScanMessage | null // the newest result: a running scan's so far, a finished one, or a remembered one
  at: number // ms of `Date.now` when `scan` came, from which a remembered scan's age counts up
  failed: string | null // the text of the last scan that failed
  running: boolean
  run: () => void // start a scan now
  first: () => void // start a scan unless one has started since the page loaded
}

/**
 * Hold the page's scan of `GET /api/scan`, which the systems list and the header picker both show.
 *
 * The answer is a stream of scan messages, and each one replaces the held scan (`takeScan`), so the rows come
 * while the scan still runs.
 */
export function useScan(enabled: boolean): ScanState {
  const [held, setHeld] = useState<{ scan: ScanMessage | null; at: number }>({ scan: null, at: 0 })
  const [failed, setFailed] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const started = useRef(false)
  const run = useCallback(async () => {
    started.current = true
    setRunning(true)
    setFailed(null)
    try {
      const answer = await fetch('/api/scan', { headers: { Accept: SCAN_STREAM_TYPE } })
      if (!answer.ok) {
        // A 502 or 503 answers plain text.
        setFailed((await answer.text()) || `the scan answered ${answer.status}`)
        return
      }
      const ended = await readScan(answer, (event) => {
        if ('failed' in event) {
          setFailed(event.failed)
        } else {
          const next = event.scan
          setHeld((old) => {
            const scan = takeScan(old.scan, next)
            return scan === old.scan ? old : { scan, at: Date.now() }
          })
        }
      })
      if (!ended) setFailed(SCAN_CUT_TEXT)
    } catch (error) {
      setFailed(`cannot reach the roslurk server: ${String(error)}`)
    } finally {
      setRunning(false)
    }
  }, [])
  const first = useCallback(() => {
    if (enabled && !started.current) void run()
  }, [enabled, run])
  return { ...held, failed, running, run: () => void run(), first }
}

/** Count the whole seconds since `since` (ms of `Date.now`), with one more render each second while `on`. */
function useSecondsSince(since: number, on: boolean): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!on) return
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [since, on])
  return Math.max(0, Math.floor((now - since) / 1000))
}

type ListProps = {
  start: StartMessage
  scanning: ScanState
  rows: SystemRow[] // the shell row and the last scan's rows
  width: number // px
  onOpen: (address: string) => void // show this address's graph beside the panel
}

export function SystemsList({ start, scanning, rows, width, onOpen }: ListProps) {
  const { scan, at, failed, running, run: runScan, first } = scanning
  useEffect(first, [first]) // the first time the list shows, it scans
  const remembered = scan?.age !== undefined
  const waited = useSecondsSince(at, remembered)

  return (
    <div className="roslurk-systems" data-testid="systems" style={{ width }}>
      <div className="roslurk-systems-head">
        <strong>roslurk systems</strong>
        <span className="roslurk-muted" data-testid="version">v{start.version}</span>
        {start.scan ? (
          <button type="button" className="roslurk-button" data-testid="scan-button" disabled={running} onClick={runScan}>
            {scan === null && failed === null ? 'Scan' : 'Scan again'}
          </button>
        ) : (
          <span className="roslurk-muted">scan is off for this serve</span>
        )}
        {running && (
          <span className="roslurk-scan-bar" data-testid="scan-bar" title={`a scan listens ${start.scan_seconds} s`}>
            <span style={{ animationDuration: `${start.scan_seconds}s` }} />
          </span>
        )}
      </div>
      {failed !== null && <pre className="roslurk-scan-failed" data-testid="scan-sentence">{failed}</pre>}
      {failed === null && scan !== null && <p data-testid="scan-sentence">{scanSentence(scan)}</p>}
      {scan?.age !== undefined && (
        <p className="roslurk-scan-age" data-testid="scan-age">{ageSentence(scan.age + waited, running)}</p>
      )}
      <table className="roslurk-systems-table" data-testid="systems-table">
        <thead>
          <tr><th>Address</th><th>Processes</th><th>Hosts</th><th>Vendors</th><th>Found by</th></tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.address} data-address={row.address}>
              <td>
                <a
                  href={pageHref(row.address)}
                  onClick={(event) => {
                    if (!plainClick(event)) return
                    event.preventDefault()
                    onOpen(row.address)
                  }}
                >
                  {row.address}
                </a>
                {row.shell && <span className="roslurk-tag">this shell</span>}
              </td>
              <td className="roslurk-number">
                {row.labels.length ? (
                  <details>
                    <summary>{row.processes}</summary>
                    <ul>{row.labels.map((label, i) => <li key={i}>{label}</li>)}</ul>
                  </details>
                ) : row.processes}
              </td>
              <td className="roslurk-number">{row.hosts}</td>
              <td>{row.vendors}</td>
              <td>{row.foundBy}</td>
            </tr>
          ))}
          {/* Not scan rows: no `data-address`, so the scan never fills or drops them and no fresh page moves to one. */}
          {DEMOS.map(({ address, text }) => (
            <tr key={address} data-testid="demo-row" data-demo={address}>
              <td>
                <a
                  href={pageHref(address)}
                  onClick={(event) => {
                    if (!plainClick(event)) return
                    event.preventDefault()
                    onOpen(address)
                  }}
                >
                  {address}
                </a>
              </td>
              <td colSpan={4} className="roslurk-muted">{text}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {scan !== null && (
        <div className="roslurk-scan-lines">
          {unreadLines(scan).map((line) => <p key={line} data-testid="unread-line">{line}</p>)}
          {serverLines(scan).map((line) => <p key={line} data-testid="server-line">{line}</p>)}
          <p className="roslurk-muted" data-testid="not-checked">not checked: {scan.not_checked.join(', ')}</p>
        </div>
      )}
      <AddressForm start={start} onOpen={onOpen} />
    </div>
  )
}

/** Read the domain of the server's own shell address, which `start.shell` always writes in full: `dds:D` or `zenoh:D`. */
const shellDomain = (shell: string) => Number(shell.split(':')[1] ?? 0)

/** Write an address from a domain and checked interfaces, show its shell lines from the server, copy them, open it. */
function AddressForm({ start, onOpen }: { start: StartMessage; onOpen: (address: string) => void }) {
  const [domain, setDomain] = useState(() => String(shellDomain(start.shell)))
  const [picks, setPicks] = useState<ReadonlySet<string>>(() => new Set(startPicks(start.interfaces)))
  const [env, setEnv] = useState<{ ok: boolean; text: string } | null>(null)
  const [copied, setCopied] = useState<'no' | 'yes' | 'failed'>('no')
  const address = formAddress(Number(domain), start.interfaces.filter((i) => picks.has(i.name)).map((i) => i.name))
  useEffect(() => {
    let current = true
    const timer = setTimeout(async () => {
      try {
        const answer = await fetch('/api/env?on=' + encodeURIComponent(address))
        const text = await answer.text()
        if (current) setEnv({ ok: answer.ok, text })
      } catch (error) {
        if (current) setEnv({ ok: false, text: `cannot reach the roslurk server: ${String(error)}` })
      }
    }, ENV_DELAY_MS)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [address])
  useEffect(() => {
    if (copied === 'no') return
    const timer = setTimeout(() => setCopied('no'), COPIED_MS)
    return () => clearTimeout(timer)
  }, [copied])
  const toggle = (name: string, on: boolean) =>
    setPicks((old) => {
      const next = new Set(old)
      if (on) next.add(name)
      else next.delete(name)
      return next
    })
  const copy = () => {
    if (env === null) return
    navigator.clipboard.writeText(env.text).then(() => setCopied('yes'), () => setCopied('failed'))
  }
  return (
    <form className="roslurk-address-form" data-testid="address-form" onSubmit={(event) => event.preventDefault()}>
      <strong>Open an address</strong>
      <label className="roslurk-domain">
        Domain <input type="number" min={0} max={232} value={domain} onChange={(event) => setDomain(event.target.value)} />
      </label>
      <div className="roslurk-picks">
        {start.interfaces.map((i) => (
          <label key={i.name}>
            <input type="checkbox" checked={picks.has(i.name)} onChange={(event) => toggle(i.name, event.target.checked)} />
            {i.name}
            {!i.physical && i.name !== 'lo' ? ' (virtual)' : ''}
          </label>
        ))}
      </div>
      <code className="roslurk-form-address" data-testid="form-address">{address}</code>
      <pre className={env?.ok === false ? 'roslurk-env roslurk-env-bad' : 'roslurk-env'} data-testid="env-block">{env?.text ?? ''}</pre>
      <div className="roslurk-form-buttons">
        <button type="button" className="roslurk-button" disabled={env === null} onClick={copy}>
          {copied === 'yes' ? 'Copied' : copied === 'failed' ? 'Copy failed' : 'Copy'}
        </button>
        <button type="button" className="roslurk-button" disabled={env?.ok !== true} onClick={() => onOpen(address)}>
          Open
        </button>
      </div>
    </form>
  )
}
