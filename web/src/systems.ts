/**
 * The systems list's view model: the rows and lines of a scan, the header picker's choices, and the address texts that
 * the list's form writes.
 *
 * The page reads `start` from `GET /api/start` before it opens any socket, and the scan messages of one scan from
 * `GET /api/scan`, each in place of the one before. It writes address texts; it never parses one.
 */
import { DOMAIN_COUNT, type Interface, type Participant, type ScanMessage } from './wire'
import { compare } from './text'

/** The addresses of roslurk's bundled mock robots, in the order the list offers them under the scanned rows. */
export const DEMOS = [
  { address: 'demo', text: 'mock turtlesim, not a live system' },
  { address: 'demo-amr', text: 'mock AMR, not a live system' },
] as const
export const isDemo = (address: string | null) => DEMOS.some((demo) => demo.address === address)

/** One row of the systems table: an address, its five cells, and the process labels under its count. */
export type SystemRow = {
  address: string
  shell: boolean // the address of serve's shell, tagged `this shell`
  processes: string
  hosts: string
  vendors: string
  foundBy: string
  labels: string[]
}

/** Name a process as the CLI does: `talker[1003] on robot`, falling back to its pid or its id prefix. */
export function processLabel(p: Participant): string {
  const label = p.process_name !== null && p.pid !== null ? `${p.process_name}[${p.pid}]` : p.pid !== null ? `pid ${p.pid}` : (p.process_name ?? p.id.slice(0, 8))
  return p.host !== null ? `${label} on ${p.host}` : label
}

function vendorCounts(participants: readonly Participant[]): string {
  const counts = new Map<string, number>()
  for (const p of participants) counts.set(p.vendor, (counts.get(p.vendor) ?? 0) + 1)
  return [...counts].sort(([a], [b]) => compare(a, b)).map(([vendor, n]) => `${vendor} ${n}`).join(', ')
}

/** Build the table's rows: the shell's address first, unless a tranche holds it, then one row per tranche. */
export function systemRows(scan: ScanMessage | null, shell: string): SystemRow[] {
  const rows = (scan?.tranches ?? []).map((t) => ({
    address: t.address,
    shell: t.address === shell,
    processes: String(t.participants.length),
    hosts: String(new Set(t.participants.flatMap((p) => (p.host === null ? [] : [p.host]))).size),
    vendors: vendorCounts(t.participants),
    foundBy: t.found_by.join(', '),
    labels: t.participants.map(processLabel),
  }))
  if (rows.some((r) => r.shell)) return rows
  return [{ address: shell, shell: true, processes: '-', hosts: '-', vendors: '-', foundBy: 'shell', labels: [] }, ...rows]
}

/** Pick the address of the row with the most processes that is not in `tried`, the first of equals; null for none. */
export function nextAddress(rows: readonly SystemRow[], tried: ReadonlySet<string>): string | null {
  let best: { address: string; count: number } | null = null
  for (const { address, processes } of rows) {
    const count = Number(processes) // NaN for the `-` of a shell row that no scan filled
    if (count > (best?.count ?? 0) && !tried.has(address)) best = { address, count }
  }
  return best?.address ?? null
}

/** One choice of the header picker: the address it opens and the text the list shows for it. */
export type PickerOption = { address: string; label: string }

/**
 * List the header picker's choices: the systems table's rows first, then the page's address when no row holds it.
 *
 * While the pop-up's field holds text, only the addresses that contain the trimmed text stay.
 */
export function pickerOptions(rows: readonly SystemRow[], current: string, draft: string): PickerOption[] {
  const options = rows.map((row) => {
    const count = row.processes === '-' ? null : `${row.processes} ${row.processes === '1' ? 'process' : 'processes'}`
    const facts = [row.shell ? 'this shell' : null, count].filter((fact) => fact !== null)
    return { address: row.address, label: facts.length ? `${row.address} · ${facts.join(', ')}` : row.address }
  })
  if (!rows.some((row) => row.address === current)) options.push({ address: current, label: current })
  const text = draft.trim()
  return text === '' ? options : options.filter((option) => option.address.includes(text))
}

/**
 * Say how long and where the scan listens, which interfaces it skipped, and what it probes: the shell's domain on
 * the entries of `quick`, and the local domains on `lo`.
 *
 * A scan that still runs (`done` false) reads `Listening` and `probing`; a finished one reads `Listened` and `probed`.
 */
export function scanSentence(scan: ScanMessage): string {
  const count = scan.interfaces.length
  const [listen, probe] = scan.done === false ? ['Listening', 'probing'] : ['Listened', 'probed']
  let sentence = `${listen} ${String(scan.seconds)} s on ${DOMAIN_COUNT} domains and ${count} interface${count === 1 ? '' : 's'}`
  if (scan.skipped.length) sentence += `; skipped ${scan.skipped.join(', ')}`
  if (scan.quick) sentence += `; ${probe} dds:${scan.quick.domain} on ${scan.quick.interfaces.join(', ')}`
  if (scan.probed.length) sentence += `; ${probe} local domains ${scan.probed.join(', ')} on lo`
  return sentence
}

const MINUTES_FROM = 120 // s; an older scan's age reads in whole minutes

/** Say that the list's rows come from a scan that ended `seconds` ago, and whether a new scan runs. */
export function ageSentence(seconds: number, running: boolean): string {
  const age = seconds < MINUTES_FROM ? `${Math.round(seconds)} s` : `${Math.floor(seconds / 60)} min`
  return `Rows from a scan ${age} ago.` + (running ? ' A new scan is running.' : '')
}

/** Write one `unread:` line per local domain whose port pairs are held but where the probe read nothing. */
export function unreadLines(scan: ScanMessage): string[] {
  return scan.unread.map((u) => {
    const holders = u.processes.map((h) => (h.process_name ? `${h.process_name}[${h.pid}]` : `pid ${h.pid}`)).join(', ')
    return `unread: dds:${u.domain} is held by ${holders}; the lo probe read nothing`
  })
}

/** Write one `discovery server:` line per Discovery Server of the socket table or of `ROS_DISCOVERY_SERVER`. */
export function serverLines(scan: ScanMessage): string[] {
  return scan.servers.map((s) => {
    let where = `${s.address} in ROS_DISCOVERY_SERVER`
    if (s.found_by === 'socket table') {
      where = `${s.process_name}[${s.pid}]` + (s.ports.length ? ` on udp ${s.ports.join(', ')}` : '')
    }
    return `discovery server: ${where}; roslurk cannot read its clients`
  })
}

/** Write the address of a domain and the picked interfaces, in the order given: `dds:77` or `dds:77:eno1,lo`. */
export function formAddress(domain: number, picks: readonly string[]): string {
  return picks.length ? `dds:${domain}:${picks.join(',')}` : `dds:${domain}`
}

/** Pick the interfaces the address form checks at the start: the physical ones and `lo`, in the list's order. */
export function startPicks(interfaces: readonly Interface[]): string[] {
  return interfaces.filter((i) => i.physical || i.name === 'lo').map((i) => i.name)
}
