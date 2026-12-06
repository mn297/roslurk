# Spec: roslurk scan

`roslurk scan` lists the DDS and Zenoh systems this machine can reach and names each with an address that every
other command takes. It listens for SPDP announcements (the packets by which DDS participants discover each other) on
all 233 domains and every interface, probes the local domains of the socket table and the shell's domain, and asks
one Zenoh router. It reports its result so far each time it changes.

## Objective

Every other command watches exactly one tranche: one transport, one domain ID and one set of interfaces (ADR-035).
The scan is the step before them. Systems bound to `lo`, such as the owner's b2 simulation, send no multicast, so a
listener alone misses them. User stories: U1 (what runs where: one row per tranche), U2 (why nothing: the listening
and `not checked:` lines), U43 (whose processes: `scan -v`, no user names), U44 (free domains: a domain with no row
may still hold a system the scan cannot hear). Done when a multicast system and a `lo`-only system are each listed
(S101, S102, H101) and the address shows its graph through `--on` or `roslurk env` (S103, H102, H103 in
[SPEC-cli.md](SPEC-cli.md)).

## Tech Stack

Linux (`/sys/class/net`, joins by interface index). macOS runs a part of it (macOS, R1236 to R1239). Standard
library sockets for the listener (ADR-039); `cyclonedds`
through `DdsObserver` for probes; `eclipse-zenoh` for the router look. `ss` and `ip` (iproute2) are optional: the
scan works without them and says so.

## Commands

```sh
pixi run pytest tests/test_scan.py tests/test_address.py
pixi run -e bench python -m tests.slow.bench up --domain 71    # a bench to scan by hand
pixi run roslurk scan -v
```

## Project Structure

| File | What it holds |
|---|---|
| `src/roslurk/address.py` | `Address`, `parse_address`, `format_address`, `is_ipv4`, `zenoh_router`, `MAX_DOMAIN` (232) |
| `src/roslurk/scan.py` | The scan types and functions of Design |
| `src/roslurk/spdp.py` | `parse_spdp`, `GROUP`, `spdp_port`, `unicast_domain`: RTPS 2.5, pure |
| `src/roslurk/host.py` | `loopback_name`, `interface_names`, `physical_interfaces`, `interface_order`, `parse_addresses`, `read_addresses`, `read_socket_table`, `socket_rows` |
| `tools/write_fixtures.py` | `fixture_result` (R407); also the fixtures of [SPEC-snapshot.md](SPEC-snapshot.md) (R8) |
| `text.py`, `messages.py`, `cli.py` | Owned by other specs; this spec owns `scan_text`, `listening_line`, `scan_json` (R129) and the `scan` subcommand (R130) |
| `tests/test_scan.py` | Also `spdp_datagram`, `F133_SIGHTINGS` and `SS_TEXT`, which `tests/test_cli.py` imports |

## Design

### Terms

| Term | Meaning |
|---|---|
| Probe | A read-only observer on one domain and one entry: `lo` with a `localhost` peer (ADR-013), or a physical interface |
| Quick look | The probes of the shell's domain that start with the scan (ADR-122) |
| Port pair | The UDP ports `7400 + 250 * domain + 10 + 2 * index` and the next one. A local DDS participant holds both |
| Physical interface | One for which `/sys/class/net/NAME/device` exists |
| Partial result | The result so far, with `done` false (ADR-121) |
| Router | `rmw_zenohd`, which every rmw_zenoh process connects to (`tcp/localhost:7447` by default). One router serves every domain and holds each node's and endpoint's liveliness token (R1104 of SPEC-observer) |

### Facts the design rests on

- The SPDP multicast group is `239.255.0.1`, port `7400 + 250 * domain`. GUID bytes 0 and 1 are the vendor
  (`assemble.VENDORS`). Cyclone announces `__ProcessName`, `__Pid`, `__Hostname`; Fast DDS
  `fastdds.physical_data.host` and `.process`.
- A socket joins at most 20 groups (`igmp_max_memberships`), by interface index.
- A fresh Cyclone process may be first heard by multicast only after 3 to 8 s; a probe on its interface reads it at
  once. Cyclone answers a new participant by unicast, which the listener does not get (read, not measured).
- Counting single ports gives false local domains; the port-pair rule does not.
- One process holds one Cyclone config per domain id. A domain created under a spare id (233 and up) with
  `<ExternalDomainId>` joins the real domain, so one process runs several probes of one domain.
- Cyclone bound to an interface's name announces only its first IPv4 address. The Unitree B2 at `192.168.123.161`
  answers only when Cyclone is bound to `192.168.123.222`, the laptop's second address on `enp7s0`.
- Discovery Server clients hold port pairs but answer no `lo` probe; `ss` names the server `fast-discovery-`.
- macOS names its loopback interface `lo0`. It reads the listener's `ip_mreqn` join as a join on the default route's
  interface and refuses every later join of the group on that socket with `EADDRINUSE`. It shares a UDP port only
  among sockets that all set `SO_REUSEPORT`, as Cyclone's do there (measured on an Apple-silicon Mac).

### Address (R101, R102, R435, R1100, R1101, R1132)

```python
@dataclass(frozen=True)
class Address:
    transport: str                # "dds" or "zenoh"
    domain: int                   # 0 to 232
    interfaces: tuple[str, ...]   # dds: names or IPv4 addresses, in order, no duplicates; zenoh: at most one router entry

def parse_address(text: str) -> Address: ...     # raises ValueError("bad address 'TEXT': REASON")
def format_address(address: Address) -> str: ... # the full form; parse_address(format_address(a)) == a
def zenoh_router(address: Address) -> tuple[str, int]: ...  # ("127.0.0.1", 7447) when no entry; port 7447 when none
```

Grammar: `[TRANSPORT ":"] DOMAIN [":" ENTRY ("," ENTRY)*]`. The first part is the transport when it is all letters.
A DDS entry is an interface name or one IPv4 address of this host. A domain or port reads by its value whatever its
leading zeros, and a number out of range of any length gives the reason, never Python's digit limit (R1132).

| Text | Result |
|---|---|
| `77`, `dds:77`, `0077`, 5000 zeros then `77` | `Address("dds", 77, ())` |
| `77:lo`; `dds:77:lo,eno1`; `77:lo,lo` | interfaces `("lo",)`; `("lo", "eno1")`; `("lo",)` |
| `0:192.168.123.222` | `Address("dds", 0, ("192.168.123.222",))` |
| `zenoh:73`, `zenoh:73:127.0.0.1`, `zenoh:73:127.0.0.1:07447` | `Address("zenoh", 73, ())`: the router at `127.0.0.1:7447` |
| `zenoh:80:robot-pc`, `zenoh:80:robot-pc:7447` | `Address("zenoh", 80, ("robot-pc",))` |
| `zenoh:80:10.0.0.5:7448`, `zenoh:80:10.0.0.5:0007448` | `Address("zenoh", 80, ("10.0.0.5:7448",))` |
| `tcp:1`, `abc`, `233`, `-1`, `77:`, `77:lo,`, `dds:`, empty, `dds:77:lo:x` | `ValueError` |
| `zenoh:`, `zenoh:233`, `zenoh:80:`, `zenoh:80:a,b`, `zenoh:80:ro_bot`, `zenoh:80:robot-pc:0`, `...:65536`, `...:x`, `zenoh:80:robot-pc:7447:1`, `zenoh:80:::1` | `ValueError` |

Reasons, each in `bad address 'TEXT': REASON`: `unknown transport 'NAME'; use dds or zenoh`, `no domain`, `too many
':' parts`, `domain must be a number from 0 to 232`, `empty interface name`; for Zenoh also `empty router host`, `one
router only` (a comma), `router host may hold letters, digits, '.' and '-' only`, `port must be a number from 1 to
65535`. An IPv6 literal gives `too many ':' parts`.

A Zenoh entry is `HOST` or `HOST:PORT`, port written without leading zeros and `:7447` left out, so every spelling of
one router gives one address and opens one hub of `serve` (R1121, ADR-144). A host name stays as written:
`zenoh:80:localhost` is another address, since `localhost` may resolve to `::1`. `format_address` prints `dds:77`,
`dds:77:lo,eno1`, `zenoh:73`, `zenoh:80:ENTRY`: the form `scan` prints (ADR-026). An empty DDS `interfaces` lets
Cyclone and the environment choose.

R435: `interface_config` writes `<NetworkInterface address="A"/>` for an IPv4 entry and `name="N"` for any other;
`dds_config` raises `CliError` naming an IPv4 entry no interface of this host holds, with this host's addresses
(ADR-068).

### Scan result

```python
Sighting(domain, participant: RawParticipant, interface, found_by)  # interface: arrival or probe entry; "multicast" or "probe"
Tranche(address, participants, found_by)   # participants sorted by id; found_by sorted, distinct, "router" for Zenoh
Holder(pid, process_name)                  # the name as `ss` prints it, cut to 15 characters; "" when it gives none
Unread(domain, processes: tuple[Holder, ...])          # sorted by pid
Server(found_by, address, pid, process_name, ports)    # "socket table": address None; "environment": "HOST:PORT", the rest None or ()

@dataclass(frozen=True)
class ScanResult:
    seconds: float
    interfaces: tuple[str, ...]   # interfaces the listener joined
    skipped: tuple[str, ...]      # interfaces the listener could not join
    probed: tuple[int, ...]       # domains of port_holders, probed on lo, sorted
    tranches: tuple[Tranche, ...] # sorted by domain, then address text; DDS before Zenoh in one domain
    not_checked: tuple[str, ...]
    unread: tuple[Unread, ...] = ()            # sorted by domain; empty in a partial result
    servers: tuple[Server, ...] = ()           # socket-table servers by pid, then environment servers in order
    dropped: tuple[tuple[int, int], ...] = ()  # (domain, announcements past SIGHTINGS_MAX), sorted
    quick: Address | None = None               # the quick look; None when passive
    done: bool = True                          # False for a partial result
```

`not_checked` holds `Fast DDS Discovery Server`, `shared-memory-only systems`, then `Zenoh routers on other hosts or
ports` when the scan asked a router, else `Zenoh` (R1103). Without `ss` it ends with `local sockets (ss not found)`.

### Announcement layout (R124, R962)

`spdp.parse_spdp(datagram)` reads RTPS 2.5, sections 8.3 and 9.6, kept in step by hand (ADR-039).

| Part | Rule |
|---|---|
| Header, 20 bytes | bytes 0 to 3 are `RTPS`; bytes 8 to 19 are the GUID prefix |
| Submessage header, 4 bytes | kind, flags, body length. Flag bit 0 set: little-endian. Length 0: to the end of the datagram |
| DATA submessage | kind `0x15`. Body bytes 2 to 3: `octetsToInlineQos`. Body bytes 8 to 11: writer entity id, `000100c2` for an announcement. Payload at body offset `4 + octetsToInlineQos` |
| Inline QoS | when flag `0x02`: a parameter list, skipped through its sentinel |
| Payload | when flag `0x04`: 4 bytes of encapsulation header (bit 0 of byte 1 set: little-endian), then a parameter list |
| Parameter | 2 bytes id, 2 bytes length, the value. Id `0x0001` is the sentinel |
| Property list | id `0x0059`: a 4-byte count, then key and value strings. A string is a 4-byte length counting the final zero, the bytes, padding to 4 |

The GUID is the prefix plus `000001c1`; properties are sorted by key. Any datagram the parser cannot read gives
`None` (`struct.error`, `ValueError`, `IndexError`); no datagram ends the listener.

### Reach groups and cover (R125, R126, R401, R1023)

Cover rule (ADR-037): `reach` maps an interface to the GUIDs heard on it. Until every GUID is covered, pick the
interface that covers the most uncovered GUIDs; among equals a physical interface first, then the smaller name.
Return the picks sorted.

`tranches(sightings, physical)` gives one tranche per reach group of each domain (ADR-061):

1. A participant's reach is the entries of its multicast sightings and of its probe sightings on entries other than
   `lo`. With neither, its reach is `{lo}`. A `lo` probe sighting says only "this process is local".
2. Participants whose reaches share an entry share a group, transitively.
3. A group's interfaces are the cover of its members' reach, plus `lo` when a member has the reach `{lo}`, sorted by
   name. `found_by` holds the distinct `found_by` of its members' sightings, `lo` probes included.
4. Tranches sort by domain, then address text. Each participant is one `assemble.participant`, sorted by id.

| Sightings on domain 70 (multicast unless "probe"), physical `{eno1}` | Tranches |
|---|---|
| A on `eno1` and `lo`, B on `eno1` | `dds:70:eno1` (A, B) |
| A on `eno1`, A by probe, B by probe only | `dds:70:eno1` (A, `multicast, probe`); `dds:70:lo` (B, `probe`) |
| A and B by probe only | `dds:70:lo` |
| A on `eno1`, B on `docker0` | `dds:70:docker0` (B); `dds:70:eno1` (A) |
| A on `eno1` and `lo`, B by probe only, C on `eno1` | one tranche: A joins B through `lo` and C through `eno1`; `eno1, lo` |
| A by probe on `eno1` | `dds:70:eno1` (A), `probe` |
| A by probe on `eno1` and `lo`; B by probe on `lo` | `dds:70:eno1` (A); `dds:70:lo` (B) |
| A by probe on `eno1`; B by multicast on `eno1` | `dds:70:eno1` (A, B), `multicast, probe` |
| A by probe on `eno1`; B by multicast on `wlan0` | `dds:70:eno1` (A); `dds:70:wlan0` (B) |

### Listener (R127, R436, R963)

`listen(seconds, joined, addresses=None)`:

- Binds `("", 7400 + 250 * domain)` for each domain 0 to 232 with `SO_REUSEADDR` (local DDS processes hold the same
  port), on macOS also `SO_REUSEPORT` (R1239), and `IP_PKTINFO`; skips a domain it cannot bind (a `shortcut:`
  comment).
- Joins the group on each of `host.interface_names()` in `host.interface_order` (physical, `lo`, the rest by name);
  a join that raises `OSError` goes to `skipped`. Then calls `joined(interfaces, skipped)` once.
- Reads with `recvmsg` (the `IP_PKTINFO` data starts with the interface index as a native `int`; the sender is the
  fourth value) and names the arrival with `arrival_entry(interface, sender, addresses)`: the interface name, or, on
  an interface with two or more IPv4 addresses, the one whose network holds the sender. `addresses` defaults to
  `read_addresses()`.
- Yields one `Sighting` per new domain, GUID and arrival entry. `first_sighting` tracks at most `SIGHTINGS_MAX` =
  10 000 per domain; past that, every announcement not in the set comes back untracked.
- Sends no DDS packet; each join makes the kernel send an IGMP membership report.

| Arrival | Sender | Entry |
|---|---|---|
| `enp7s0` with `192.168.112.100/24`, `192.168.123.222/24` | `192.168.123.161` | `192.168.123.222` |
| the same | `192.168.112.7` | `192.168.112.100` |
| the same | `10.0.0.5` | `enp7s0` |
| `wlp0s20f3` with one address | any | `wlp0s20f3` |

`host.parse_addresses(ip_text)` reads `ip -o -4 addr show` (field 2 the interface, cut at `@`; field 3 `inet`; field 4
the address with prefix) into each interface's `IPv4Interface` values in order, skipping other lines.
`host.read_addresses()` runs it (10 s at most), or gives `{}` when `ip` fails (R437).

### Local systems (R131, R402, R403, R404)

`host.read_socket_table()`, the only reader of the socket table (ADR-038), runs `ss -H -ulnp` (10 s at most), or
gives `None` when it fails. `host.socket_rows(ss_text)` reads each line with a `users:` part: the port after the last
`:` of field 4, the `(NAME, PID)` pairs (`\("([^"]*)",pid=(\d+)`) and every `pid=(\d+)`. A PID holds a port pair of
domain `d` when it holds `7400 + 250 * d + 10 + 2 * i` and the next port (`d` 0 to 232, `i` 0 to 119;
`spdp.unicast_domain`).

- `port_holders(ss_text) -> dict[int, tuple[Holder, ...]]`: each domain to the processes that hold one of its port
  pairs, sorted by pid, each named by the first name `ss` gives it. Its sorted keys are the local domains.
- `unread`: each domain of `port_holders` with no tranche at the end, with its holders (Discovery Server clients, or
  another user's system). A quick-look domain that no process holds is never `unread`.
- `discovery_servers(ss_text, environ)`: one `Server("socket table", None, pid, name, ports)` per PID whose name starts
  with `fast-discovery-`, with its distinct local ports below 32768 (Linux's first ephemeral port); then one
  `Server("environment", "HOST:PORT", None, None, ())` per entry of `ROS_DISCOVERY_SERVER` split on `;`, stripped,
  empty entries skipped. An entry whose text after its last `:` is all digits keeps its port; any other gets `:11811`.
  `ss_text` None gives the environment servers only.

### Probes and the quick look (R132, R1021, R1022, R1024, R1028)

`quick_look(environ, physical, addresses)` gives the address the scan probes from its first moment: the domain of
`ROS_DOMAIN_ID` (0 when unset or empty), `lo`, and each physical interface with exactly one IPv4 address, entries
sorted. It gives None when `ROS_DOMAIN_ID` is not a number from 0 to 232. An interface with two or more addresses is
left out: a probe bound to one address also hears the other subnets and cannot tell which address a process is on
(deduced, not measured). With no `ip`, the quick look is `lo` only.

`probe_targets(quick, domains)`: the quick look's targets, `lo` first, then `dds:D:lo` for each domain of
`port_holders`; a domain both name gets one `lo` observer.

`probe(targets, seconds, stopped=None)` is a generator:

- Each target gets its own observer from `sources.open_observer`. A domain's first target keeps the domain's own
  Cyclone id; each later one gets a spare id from `MAX_DOMAIN + 1` = 233 and `ExternalDomainId` set to the real
  domain ([SPEC-observer.md](SPEC-observer.md), R1027).
- Observers hand each raw graph to a queue. `probe` yields `Sighting(domain, participant, entry, "probe")` the first
  time a target's observer delivers a participant, until `seconds` pass, the caller closes it, or within
  `PROBE_POLL` = 0.2 s of `stopped` being set. Then it stops every observer it started.
- A `lo` observer that fails to start stops the others and raises. Any other is stopped, skipped and logged once:
  `roslurk: no probe of ADDR: ERROR`.
- Only the quick look's probes on physical interfaces send packets off the machine. A probe takes no participant
  index (ADR-012).

### Scan (R128, R134, R405, R1020, R1028, R1102)

`scan(seconds, on_start=None, on_first=None, passive=False, drop_pids=(), environ=os.environ, on_partial=None,
partial_every=PARTIAL_SECONDS) -> ScanResult`. It reads `ROS_DOMAIN_ID`, `ROS_DISCOVERY_SERVER` and
`ROSLURK_ZENOH_ROUTER` from `environ`, never from `os.environ` itself.

1. While `passive` is false: read the socket table once (`None`: `probed` empty, `local sockets (ss not found)` in
   `not_checked`); compute the quick look; ask the router (Zenoh below). `--passive` does none of these (ADR-036).
2. Run `listen` in the calling thread. In its `joined` callback, call `on_start(interfaces, skipped, probed, quick)`,
   then the first `on_partial`, then start the probe thread over `probe_targets`.
3. Call `on_first(domain, interface, seconds_since_start)` at the first kept multicast sighting of each domain.
4. Drop every sighting of this host whose `__Pid` is this process's or in `drop_pids`: Cyclone announces each probe
   observer by multicast on `lo`. Another roslurk process still shows. `on_first` skips dropped sightings.
5. Keep at most `SIGHTINGS_MAX` sightings per domain, in arrival order, multicast and probe alike, and count each
   later one in `dropped`.
6. Partial results: each kept sighting marks a change. A reporter thread waits `partial_every` (`PARTIAL_SECONDS` =
   0.25 s) after the first unreported change, builds the result with `done` false and no `unread`, and calls
   `on_partial` unless every row is as last reported. Calls never overlap. With `on_partial` None there is no
   reporter.
7. Join the probe thread and stop the reporter. A probe error rises here. Return the result with `done` true,
   `tranches(sightings, physical)`, where `physical` is `physical_interfaces()` plus every address of a physical
   interface, then the Zenoh tranches. `on_partial` never gets the final result and never runs after `scan` returns.

Early end: a listener error (Ctrl-C's `KeyboardInterrupt`) sets `stopped`, waits for the probe thread, stops the
reporter and rises. An error from `on_partial` (`BrokenPipeError` from `scan --json --stream | head -1`) ends the
reports and rises when the listening time is over: nothing wakes the listener in `select`.

### Zenoh router look (R1102, R1103)

- `scan_router(environ)`: `ROSLURK_ZENOH_ROUTER` read as the router part of a `zenoh:` address, or `127.0.0.1:7447`
  when unset or empty (ADR-150). A value that names no router (`robot-pc:abc`, `[::1]:7447`, `h:99999`) gives None and one warning: `roslurk: ROSLURK_ZENOH_ROUTER names no router: bad address 'zenoh:0:VALUE':
  REASON; the scan asks no Zenoh router`. It never falls back to 7447. The variable is a test seam, not in the README.
- `router_look(router)` imports `zenoh_observer` inside the call and returns `router_graphs(router, ROUTER_SECONDS)`
  ([SPEC-observer.md](SPEC-observer.md), R1112): one raw graph per domain with a token. `ROUTER_SECONDS` = 1.0. The
  scan calls it once, before `listen` joins, so every partial result holds the Zenoh rows.
- `zenoh_tranches(graphs, router)`: one tranche per domain with a participant, address `zenoh:D` for the default
  router, else `zenoh:D:ENTRY`; `found_by` `("router",)`; one participant per zid, sorted by id.
- No router, a refused session or a query with no answer gives no Zenoh tranche and no error; a `ZError` logs one
  debug line. A port that speaks no Zenoh costs about 1 s, the session's open timeout
  ([SPEC-observer.md](SPEC-observer.md), R1108).
- A Zenoh row's `interfaces` is the address's entries; `scan_text` shows the vendor `Zenoh`. Without a PID (processes
  run as root) a verbose line names the zid's first 8 hex digits and the host (R1117 of SPEC-observer).

### Text and JSON (R129, R406, R1025)

`scan_text` and `listening_line` live in `text.py` (table rules of [SPEC-cli.md](SPEC-cli.md)); `scan_json` in
`messages.py`. Both import the scan types under `TYPE_CHECKING` only.

- `scan_text(result, verbose)`: columns `TRANCHE`, `PROCESSES` (right), `HOSTS` (distinct known hosts, right),
  `VENDORS` (`VENDOR COUNT` sorted by vendor, joined by `, `), `FOUND BY` (joined by `, `). Verbose adds a line per
  participant: two spaces, the process label (`NAME[PID] on HOST` with fallbacks), two spaces, the vendor. Then one
  `unread:` line per unread domain, one `discovery server:` line per server (` on udp ...` left out when it has no
  port; a holder with no name prints `pid N`), then `not checked: ` and the entries joined by `, `.
- `listening_line(seconds, interfaces, skipped, probed, quick=None)`: `roslurk: listening S s on 233 domains and N
  interfaces`, then `; skipped NAMES` when any, `; probing dds:D on ENTRIES` for the quick look, `; probing local
  domains A, B on lo` when `probed`. Seconds print with format `g`.
- The `heard` line: `roslurk: heard dds:DOMAIN on INTERFACE after S s`, S to one decimal.

`scan_text(fixture_result(), False)` and its listening line:

```text
TRANCHE      PROCESSES  HOSTS  VENDORS                    FOUND BY
dds:0:eno1           1      1  Cyclone DDS 1              multicast, probe
dds:0:lo             3      1  Cyclone DDS 3              probe
dds:71:eno1          2      2  Cyclone DDS 1, Fast DDS 1  multicast
unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing
discovery server: fast-discovery-[1009] on udp 7411, 11811; roslurk cannot read its clients
discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports
roslurk: listening 10 s on 233 domains and 3 interfaces; probing local domains 0, 74 on lo
```

The scan message, schema 2 (no arrival interface and no time per participant, ADR-040):

```ts
type ScanMessage = {
  type: "scan"; schema: 2; seconds: number
  interfaces: string[]; skipped: string[]; probed: number[]
  tranches: { address: string; domain: number; interfaces: string[]; found_by: string[]; participants: Participant[] }[]
  unread: { domain: number; processes: { pid: number; process_name: string }[] }[]
  servers: { found_by: "socket table" | "environment"; address: string | null; pid: number | null;
             process_name: string | null; ports: number[] }[]
  not_checked: string[]
  quick: { domain: number; interfaces: string[] } | null
  done: boolean
}
```

`Participant` is the snapshot's type. The server and the page read partial results by R1030 to R1036 of
[SPEC-web.md](SPEC-web.md).

### Command `roslurk scan` (R130, R405, R963, R1026)

| Option | Meaning |
|---|---|
| `--seconds S` | How long to listen. Default 10; works after `scan` only, so `roslurk --seconds 3 scan` listens 10 s |
| `--passive` | Only listen: no socket table, no probe, no router |
| `-v`, `--verbose` | One line per participant |
| `--json` | One scan message on standard output; may come before the command name |
| `--stream` | With `--json`: one message line per partial result, each flushed, then the final one. Without `--json`: exit 2, `roslurk: --stream prints JSON lines; give it with --json` |
| `--drop-pid PID` | Repeatable, hidden from `--help`. `serve` passes its own PID so its scan does not list its observers ([SPEC-web.md](SPEC-web.md), R415) |

The listening line, the `heard` lines and one line per `dropped` entry, `roslurk: dds:D: kept the first 10000
sightings; dropped N announcements of others`, go to standard error. The text or message goes to standard output.
Exit 0 when the scan found a tranche, 1 when none (ADR-028); with no tranche the text is the `unread:`, `discovery
server:` and `not checked:` lines only.

### Fixture (R407)

`fixture_result()` returns one fixed result; `python tools/write_fixtures.py DIR` writes `scan_json` of it and a
newline to `DIR/scan_networks.json`, so the web tests read the same scan as the Python tests (ADR-025). Seconds
`10.0`; interfaces `eno1`, `lo`, `docker0`; probed `0`, `74`; the rows, unread and servers of the text above;
`not_checked` with three entries. Participant ids are fixed GUID strings; no real host name or PID.

### macOS (R1236 to R1239)

`lo` is roslurk's name for this host's loopback interface on every host. `host.loopback_name()` gives the kernel's
name: `lo0` when `sys.platform` is `darwin`, else `lo`.

- `host.interface_names()` names the loopback interface `lo` and every other one by its kernel name, so the
  listener, `interface_order`, the quick look and the page's form see `lo` on a Mac as on Linux.
- `interface_config` writes the kernel's name for the entry `lo`, with the `localhost` peer and the ping elements
  ([SPEC-observer.md](SPEC-observer.md), Configs). `dds_config` reads the kernel's own name as `lo`, so
  `dds:0:lo0` binds on a Mac as `dds:0:lo` does.
- The listener's sockets also set `SO_REUSEPORT` on macOS, so the scan's own `lo` probe and a Cyclone process
  started during the scan bind the port the listener holds.
- pixi locks `osx-arm64` for the default and `release` environments. Each feature that installs a RoboStack package
  lists `platforms = ["linux-64"]`.

What macOS lacks: `/sys/class/net`, so `physical_interfaces()` names none and the quick look is `lo` only; `ip` and
`ss`, so no addresses and no port holders; a join per interface, so the listener hears the default route's
interface only and the listening line names `lo` as joined and the rest as skipped; `/proc`, so no local programs.

### Import boundaries

| Module | May import from roslurk |
|---|---|
| `address.py`, `host.py` | nothing |
| `spdp.py` | `address`, `model` |
| `scan.py` | `model`, `assemble`, `address`, `sources`, `host`, `spdp`; `zenoh_observer` inside `router_look` only, so `--passive` loads no Zenoh library. No `feed`: `probe` reads its observers itself (not `feed.watch_all`, R606) |

### Risks

- More than 20 interfaces: a socket cannot join every one. Physical and `lo` join first; the line names the skipped.
- Another `ss` or `ip` output shape: no local domains, or a two-subnet interface keeps its name. Both parsers are pure
  functions with tests; `--on` by hand still works.
- Two temporary ports of one process form a pair by chance: a probe that finds nothing adds no row.

## Code Style

- Pure: `parse_spdp`, `cover`, `tranches`, `port_holders`, `socket_rows`, `parse_address`, `format_address`. Only
  `listen`, `probe`, `router_look`, `scan` and the readers of `host.py` touch the system.
- Text is built in `text.py` and JSON in `messages.py`, never in `scan.py`.

## Testing Strategy

- Fast tests run with no network; `spdp_datagram(prefix, properties, little_endian=True, inline_qos=False)` builds
  announcements. Command tests replace `scan.listen`, `scan.probe` and the readers of `host.py`. `tests/conftest.py`
  stubs `scan.router_look` to `{}`.
- Slow tests (`pytestmark = pytest.mark.slow`) run with `ROS_DOMAIN_ID=71` unless they set their own; their shell
  fixture sets `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`, and an in-process `scan` passes an `environ` that holds it. So
  no test joins domain 0 or talks to port 7447. They use domains 71 to 73 and leave no
  bench process. S101 passes `--passive`; S401 binds a node to `lo` with multicast off, as b2 does; S402 runs a
  Discovery Server on 11871. Both scan 3 s after their nodes start.
- The owner runs H101, H104 (needs a second machine; optional) and H404.

## Boundaries

- **Always:** keep the listener passive (bind, join, read); name every interface it could not join; put every blind
  spot in `not_checked`; keep `parse_address` the only address parser.
- **Ask first:** a new dependency for the listener or parser; a change to the scan message; a new default listening
  time; probing off `lo` on any domain but the shell's.
- **Never:** send a DDS packet from the listener; probe off the machine on a domain that is not the shell's; publish,
  subscribe to a user topic, call a service or set a parameter (ADR-001); start a test node on domain 0; assert on a
  live domain other than 71 to 73; keep a real host name, user name or PID in a fixture.

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R101 | **Parse.** `parse_address` gives the address table's results; an invalid text raises `ValueError` holding the text | F101, F102 |
| R102 | **Format.** `format_address` prints the full form; `parse_address(format_address(a)) == a` | F103 |
| R124 | **Parse SPDP.** `parse_spdp` returns the announced `RawParticipant` by the layout table, else `None` | F130, F131 |
| R125 | **Cover.** `cover(reach, physical)` follows the cover rule | F132 |
| R126 | **Group.** Each tranche holds one `assemble.participant` per distinct GUID, sorted by id | F133 |
| R127 | **Listen.** `listen` binds every domain's port, joins every interface it can, yields each new domain, GUID and arrival entry, sends no packet | S101; H104 |
| R128 | **Scan callbacks.** `on_start` once after the joins, before listening; `on_first` at each domain's first kept multicast sighting | S101, F135, `test_scan_drops_its_own_probe_participants` |
| R129 | **Scan text.** `scan_text` prints the table, verbose lines and the `not checked:` line | F134 |
| R130 | **Command.** Lines on standard error, text or message on standard output; no tranche: exit 1 | F135 |
| R131 | **Socket table.** The local domains are those where one PID holds both ports of a pair | F140 |
| R132 | **Probe on lo.** Each port-holder domain gets a `dds:D:lo` probe; each participant gives a `lo` sighting found by `probe` | S102; H101 |
| R134 | **Scan with probes.** Unless `passive`, one socket-table read, probes for the whole listening time, `probed` listed; with no table, `local sockets (ss not found)` and the quick look only | F143, F144, S102; H101 |
| R401 | **Reach groups.** One tranche per reach group of each domain, sorted by domain, then address text | F401, F402, S401; H402 |
| R402 | **Port holders.** `port_holders` maps each domain to its holders, sorted by pid | F403 |
| R403 | **Unread.** Unless `passive`, each port-holder domain with no tranche is in `unread` with its holders | F404, S402; H403 |
| R404 | **Discovery servers.** `discovery_servers` gives the socket-table and environment servers of Design; `scan` puts them in `servers` | F405, S402; H403 |
| R405 | **Drops.** Sightings of this host with a `__Pid` in `drop_pids` are dropped; `--drop-pid` is hidden from `--help` | F406 |
| R406 | **Unread and server lines.** In the text after the table; in the message after `tranches` | F407 |
| R407 | **Fixture.** `pixi run goldens` leaves `tests/fixtures/scan_networks.json` unchanged | F408 |
| R435 | **Address entry.** An interface name or an IPv4 address, written to the Cyclone config as Design says | F101, F424 |
| R436 | **Arrival entry.** An address on the sender's subnet names a two-address interface's arrival; each address of a physical interface counts as physical | F423, F425; H404 |
| R437 | **Host addresses.** `parse_addresses` reads `ip` text per interface in order; `read_addresses` gives `{}` when `ip` cannot run | F422 |
| R962 | **Broken datagrams.** `parse_spdp` never raises | F960 |
| R963 | **Sightings cap.** At most 10 000 sightings per domain; the drops are printed per domain | F961 |
| R1020 | **Partial results.** `on_partial` gets `done` false results as Design says; the returned result has `done` true | F1020 |
| R1021 | **Probes report early.** `probe` yields each target's first delivery of a participant and stops its observers at the end or on close | F1021, S1020 |
| R1022 | **Quick look.** Unless `passive`, the shell's domain is probed from the first moment, also with no socket table, and named in `quick` and `on_start`; passive: `quick` None | F1022, S1020, S1023 |
| R1023 | **Reach of an interface probe.** A probe sighting on an entry other than `lo` is reach on that entry | F1023 |
| R1024 | **Own observers.** Probe sightings of this process are dropped | F1024 |
| R1025 | **Message and lines.** Schema 2, ending with `quick` and `done`; the listening line names the quick look before the local domains | F1025 |
| R1026 | **`--stream`.** One flushed line per partial result, then the final; without `--json`, exit 2 | F1026 |
| R1028 | **Early end.** A listener error stops probes (within `PROBE_POLL`) and reporter, then rises; an `on_partial` error ends reports and rises at the end | F1028, F1021 |
| R1100 | **Zenoh address.** Every spelling of one router gives one address; each invalid Zenoh text gives its reason; `zenoh_router` defaults to `127.0.0.1` and 7447 | F1100 |
| R1101 | **Zenoh format.** `zenoh:D` or `zenoh:D:ENTRY`, round-tripping | F1101 |
| R1102 | **Zenoh rows.** Unless `passive`, the router look of Design, its rows in every result; no router gives no row and no error. The first line comes at most 1 s later than with `--passive` | F1102, S1102 |
| R1103 | **Not checked.** `Zenoh routers on other hosts or ports` after a router look, else `Zenoh` | F1103 |
| R1236 | **Loopback name.** `loopback_name()` is `lo0` on `darwin`, else `lo`; `interface_names()` names that interface `lo` and every other one by its kernel name | F1236 |
| R1237 | **Loopback in a config.** `interface_config` writes `lo` as `loopback_name()` and adds the `localhost` peer and the ping elements for `lo` or that name; `dds_config` reads that name as `lo` | F1237 |
| R1238 | **pixi on a Mac.** `osx-arm64` is a workspace platform and every RoboStack feature lists `linux-64` alone; on an osx-arm64 Mac `pixi install` runs and `pixi run test` passes but for the tests that read `/proc` (F810, F924, F928) | H1238 |
| R1239 | **Shared port on macOS.** On `darwin` each listener socket sets `SO_REUSEPORT` before it binds, so a socket with `SO_REUSEADDR` and `SO_REUSEPORT` binds the same port while the listener holds it | F1239 |
| R1132 | **Long numbers.** A domain or port reads by value whatever its leading zeros; any out-of-range length gives the reason | F1132 |

Retired ids (never reuse): R133, F141.

Other tests: C102 (time to the first sighting of each vendor), C103 (wall time of `scan --seconds 6` with one
probe), C1020 (time to S1020's first row), C1102 (`router_look` time with and without a router; F1112 of
SPEC-observer checks a non-Zenoh port). None has a threshold of its own.

## Out of Scope

- Zenoh: routers on other hosts or ports in the scan, scouting for routers, two routers in one address, TLS or QUIC
  endpoints, IPv6 router literals (ADR-144, ADR-150).
- Reading a system behind a Fast DDS Discovery Server: it needs a super-client. The scan names the server and the
  unread domains only (ADR-062).
- Node and topic counts per row (a `--deep` pass), user names per row (U43), `scan -v ADDR` for one row: parked.
- Shared-memory-only systems: no plan; they stay in `not_checked`.
- Scan in the browser: the systems list of [SPEC-web.md](SPEC-web.md) (R417 to R420).

## Open Questions

- Does the scan see a second host? H104, if the owner has one; the README says "tested on one host".
- Does `ss` name another user's process? Assumed no unless root; the README lists such systems as unheard.
- The macOS rulings (R1236 to R1239) and H1238 on the owner's Mac: `pixi install`, `pixi run test`, `pixi run roslurk
  scan --seconds 5` (exit 0 or 1, no `no interface lo`) and `pixi run roslurk serve` (the systems list fills). Next on
  macOS, if wanted: physical interfaces, addresses and port holders without `/sys`, `ip` and `ss`, and a join per
  interface by address.
- The owner's word on ADR-121 and ADR-122 (proposed) and checks H1020 to H1022 ([SPEC-web.md](SPEC-web.md)); H1102,
  a Zenoh row on the owner's stack.
