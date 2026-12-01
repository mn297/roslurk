/**
 * The privacy filter of the promo recorder: replace what names the recording machine in a payload, and drop the
 * systems of a scan that are not mock systems.
 *
 * The recorder passes every payload from `roslurk serve` to the page, and every line of captured terminal output,
 * through `redact`. `machineFacts` reads the real values when a recording starts; no real value is written to a
 * file. The filter changes names only: host, user, paths, network interfaces and addresses. `pruneScan` and
 * `pruneScanText` remove whole systems that the scan heard on other domains than the mock ones. Nothing here adds a
 * system, a node or a number.
 */
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { homedir, hostname, networkInterfaces, userInfo } from 'node:os'

/** What a frame could give away about the machine that records, as that machine names it. */
export type Facts = {
  hosts: string[] // the host name, and its first label when it has dots
  user: string
  /** Real path prefixes, each with the path a frame shows in its place. */
  paths: [real: string, shown: string][]
  /** Network interfaces but `lo`, each with its kind. */
  interfaces: { name: string; kind: 'wired' | 'wireless' | 'virtual' }[]
  addresses: string[] // IPv4, IPv6 and MAC addresses of those interfaces
  ids: string[] // the machine ID, which Fast DDS 3 announces in place of a host name
}

/** One replacement: every match of `find` becomes `shown`. */
export type Rule = { kind: string; find: RegExp; shown: string }

const SHOWN_HOST = 'robot-pc'
const SHOWN_USER = 'ros'
const NAME_POOLS = {
  wired: ['eth0', 'eth1', 'eth2', 'eth3'],
  wireless: ['wlan0', 'wlan1'],
  virtual: ['br0', 'br1', 'br2', 'br3'],
} as const

/** Read this machine's host name, user, home, interfaces and addresses, and pair the given paths with shown ones. */
export function machineFacts(paths: [real: string, shown: string][] = []): Facts {
  const host = hostname()
  const names = existsSync('/sys/class/net') ? readdirSync('/sys/class/net') : Object.keys(networkInterfaces())
  const kind = (name: string) =>
    existsSync(`/sys/class/net/${name}/wireless`) ? 'wireless' : existsSync(`/sys/class/net/${name}/device`) ? 'wired' : 'virtual'
  const addresses = Object.entries(networkInterfaces())
    .filter(([name]) => name !== 'lo')
    .flatMap(([, list]) => (list ?? []).flatMap((entry) => [entry.address, entry.mac]))
    .filter((text) => text && text !== '00:00:00:00:00:00')
  const id = existsSync('/etc/machine-id') ? readFileSync('/etc/machine-id', 'utf8').trim() : ''
  return {
    hosts: [...new Set([host, host.split('.')[0]])].filter(Boolean),
    user: userInfo().username,
    paths: [...paths, [homedir(), `/home/${SHOWN_USER}`]],
    interfaces: names.filter((name) => name !== 'lo').sort().map((name) => ({ name, kind: kind(name) })),
    addresses: [...new Set(addresses)],
    ids: id ? [id] : [],
  }
}

const escaped = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** Match `text` only where no letter, digit, `_` or `-` touches it, so a name inside a longer name stays. */
const whole = (text: string) => new RegExp(`(?<![A-Za-z0-9_-])${escaped(text)}(?![A-Za-z0-9_-])`, 'gi')

/**
 * Give each real interface the next free name of its kind's pool, such as `eth0` for the first wired one.
 *
 * A pool name that is also a real interface name is never given out, so no shown name is a real one. Past a pool's
 * end the names go on as `net0`, `net1`.
 */
export function interfaceNames(interfaces: Facts['interfaces']): Map<string, string> {
  const real = new Set(interfaces.map((entry) => entry.name))
  const pools = Object.fromEntries(Object.entries(NAME_POOLS).map(([kind, pool]) => [kind, pool.filter((name) => !real.has(name))]))
  let spare = 0
  const shown = new Map<string, string>()
  for (const { name, kind } of interfaces) {
    let next: string | undefined = pools[kind].shift()
    while (next === undefined || real.has(next)) next = `net${spare++}`
    shown.set(name, next)
  }
  return shown
}

const shownAddress = (address: string, index: number) =>
  /^[0-9a-f]{2}(:[0-9a-f]{2}){5}$/i.test(address) ? `02:00:00:00:00:${(index + 1).toString(16).padStart(2, '0')}`
    : address.includes(':') ? `2001:db8::${index + 1}` // the IPv6 documentation prefix of RFC 3849
      : `192.0.2.${index + 1}` // the IPv4 documentation block of RFC 5737

/** List the replacements for these facts, longest real text first, so a path wins over the user name inside it. */
export function rulesOf(facts: Facts): Rule[] {
  const names = interfaceNames(facts.interfaces)
  const plain = (kind: string, real: string, shown: string): Rule => ({ kind, find: new RegExp(escaped(real), 'g'), shown })
  const rules: [number, Rule][] = [
    ...facts.paths.map(([real, shown]) => [real.length + 1000, plain('path', real, shown)] as [number, Rule]),
    ...facts.addresses.map((real, index) => [real.length, { kind: 'address', find: whole(real), shown: shownAddress(real, index) }] as [number, Rule]),
    ...facts.ids.map((real) => [real.length, plain('machine id', real, '0'.repeat(real.length))] as [number, Rule]),
    ...facts.hosts.map((real) => [real.length, { kind: 'host name', find: whole(real), shown: SHOWN_HOST }] as [number, Rule]),
    ...[...names].map(([real, shown]) => [real.length, { kind: 'interface name', find: whole(real), shown }] as [number, Rule]),
    [facts.user.length, { kind: 'user name', find: whole(facts.user), shown: SHOWN_USER }],
  ]
  return rules.sort((a, b) => b[0] - a[0]).map(([, rule]) => rule)
}

/** Replace every real name in `text` with its shown one. */
export function redact(text: string, rules: readonly Rule[]): string {
  return rules.reduce((out, rule) => out.replace(rule.find, rule.shown), text)
}

/**
 * Name the kinds of real value that `text` still holds, such as `host name`; the values themselves are not returned.
 *
 * It looks for each real text anywhere, also inside a longer word, so it is stricter than `redact`. A real text of
 * fewer than 4 characters would match inside other words by chance, so it counts only as a whole word.
 */
export function leaks(text: string, facts: Facts): string[] {
  const lower = text.toLowerCase()
  const held = (real: string) => (real.length >= 4 ? lower.includes(real.toLowerCase()) : real.length > 0 && whole(real).test(text))
  const kinds: [string, string[]][] = [
    ['host name', facts.hosts],
    ['user name', [facts.user]],
    ['path', facts.paths.map(([real]) => real)],
    ['interface name', facts.interfaces.map((entry) => entry.name)],
    ['address', facts.addresses],
    ['machine id', facts.ids],
  ]
  return kinds.filter(([, reals]) => reals.some(held)).map(([kind]) => kind)
}

/**
 * Give the shown texts back their real ones in a request of the page, so `serve` gets an address it knows.
 *
 * Only interface names go back: a click on a scan row opens an address that names the shown interface.
 */
export function unredactAddress(text: string, facts: Facts): string {
  let out = text
  for (const [real, shown] of interfaceNames(facts.interfaces)) out = out.replace(whole(shown), real)
  return out
}

type Json = Record<string, unknown>
const isObject = (value: unknown): value is Json => typeof value === 'object' && value !== null && !Array.isArray(value)
const list = (value: unknown): Json[] => (Array.isArray(value) ? value.filter(isObject) : [])

/**
 * Keep the parts of a `scan` message that are about the given domains, and drop the rest.
 *
 * A tranche and an unread domain stay when their domain is listed. A Discovery Server stays when it listens on
 * `serverPort` or its address ends in it. The probed domains are cut to the listed ones, and a quick look at another
 * domain is dropped. Counts that the message states about the whole machine, such as its interface list, stay as
 * they are.
 */
export function pruneScan(message: unknown, domains: ReadonlySet<number>, serverPort: number): unknown {
  if (!isObject(message) || message.type !== 'scan') return message
  const domainOf = (address: unknown) => (isObject(address) ? Number(address.domain) : Number(String(address).split(':')[1]))
  return {
    ...message,
    tranches: list(message.tranches).filter((tranche) => domains.has(domainOf(tranche.address))),
    unread: list(message.unread).filter((entry) => domains.has(Number(entry.domain))),
    servers: list(message.servers).filter((server) =>
      (Array.isArray(server.ports) && server.ports.includes(serverPort)) || String(server.address ?? '').endsWith(`:${serverPort}`)),
    ...(Array.isArray(message.probed) ? { probed: message.probed.filter((domain) => domains.has(Number(domain))) } : {}),
    // The quick look names the shell's domain, which is a mock domain when the recorder starts `serve`.
    ...(isObject(message.quick) && !domains.has(Number(message.quick.domain)) ? { quick: null } : {}),
  }
}

/**
 * Redact the text of `roslurk scan`, keep only the lines about the given domains, and line the table up again.
 *
 * It drops the table row and the process lines of any other domain, its `heard` and `unread:` lines, the quick look
 * at another domain, and a `discovery server:` line that does not name `serverPort`. The scan padded the first column for its widest address,
 * with the real interface names, so the rows that stay are padded again for their shown addresses.
 */
export function scanText(text: string, domains: ReadonlySet<number>, serverPort: number, rules: readonly Rule[]): string {
  const lines = text.split('\n')
  const header = lines.find((line) => line.startsWith('TRANCHE'))
  const first = header ? header.indexOf('PROCESSES') - 2 : 0 // the width of the first column; two spaces part the columns
  const kept: (string | [address: string, rest: string])[] = []
  let keepRow = true
  for (const line of lines) {
    const row = /^dds:(\d+)/.exec(line)
    const named = /^(?:roslurk: heard|unread:) dds:(\d+)/.exec(line)
    if (row) keepRow = domains.has(Number(row[1]))
    else if (!line.startsWith('  ')) keepRow = true
    if (row || line === header) {
      if (keepRow) kept.push([redact(line.slice(0, first).trimEnd(), rules), redact(line.slice(first + 2), rules)])
    } else if (line.startsWith('  ')) {
      if (keepRow) kept.push(redact(line, rules))
    } else if (named) {
      if (domains.has(Number(named[1]))) kept.push(redact(line, rules))
    } else if (line.startsWith('discovery server:')) {
      if (new RegExp(`(?<!\\d)${serverPort}(?!\\d)`).test(line)) kept.push(redact(line, rules))
    } else {
      const probing = line
        .replace(/; probing dds:(\d+) on [^;]+/, (all, domain: string) => (domains.has(Number(domain)) ? all : ''))
        .replace(/(; probing local domains )([\d, ]+)( on lo)/, (_all, head: string, found: string, tail: string) => {
          const mine = found.split(',').map((part) => part.trim()).filter((part) => domains.has(Number(part)))
          return mine.length ? `${head}${mine.join(', ')}${tail}` : ''
        })
      kept.push(redact(probing, rules))
    }
  }
  const width = Math.max(0, ...kept.map((line) => (typeof line === 'string' ? 0 : line[0].length)))
  return kept.map((line) => (typeof line === 'string' ? line : `${line[0].padEnd(width)}  ${line[1]}`)).join('\n')
}
