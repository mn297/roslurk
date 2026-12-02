# Spec: roslurk scan — V1

`roslurk scan` lists the DDS systems that this machine can reach, and names each one with an address that every
other command takes. It listens for DDS discovery announcements on all 233 domains and every network interface. It
also reads the local socket table and probes the local domains it finds there on `lo`, so it finds local systems that
send no multicast. `address.py` is the only parser and printer of address text. The module is built (`find-and-look`
steps 1, 4 and 5). Its fast and slow tests pass. The owner checks H101 and H104 on a real system are open.
The `networks` slice (specified and built 2026-11-22) splits a domain into one row per reach group, names the
local domains its probe read nothing on, and names Fast DDS Discovery Servers (R401 to R407, Networks below).
The `early-rows` slice (specified 2026-11-30) makes the scan report its result so far each time it changes, and
probe the shell's domain on `lo` and on each physical interface from its first moment (R1020 to R1026, Early rows
below).

## Objective

Every other roslurk command watches exactly one tranche, so the scan is the step before all of them. A tranche is one
transport, one domain ID and one set of network interfaces ([ADR-035](../docs/decisions/ADR-035-tranche.md)). An
address is the text form of a tranche, for example `dds:77:lo`.

The owner asked for this in his words: "show active network tranches". One case shows why. On 2026-11-20 this machine
ran two `ros2` daemons on domains 98 and 99 that no multicast listener could hear. The owner's b2 simulation binds
Cyclone DDS to `lo` and sends no multicast either. Before the `find-and-look` slice, roslurk read such a system only
when the user already knew its domain and interface.

User stories, from the use-case study ([../docs/research/cli-use-cases.md](../docs/research/cli-use-cases.md)):

| ID | The user asks | V1 answer |
|---|---|---|
| U1 | Is anything running, and on which domain, transport and network? | `roslurk scan`: one row per domain, with its address |
| U2 | Why do I see nothing? | The listening line says what the scan tried. The `not checked:` line names what it cannot hear |
| U43 | Is someone else's system on my domain? Whose processes are those? | `roslurk scan -v` lists the process name, PID and host of each participant. User names are not shown |
| U44 | Which domain IDs are free on this network? | `roslurk scan` lists the used ones. A domain with no row may still hold a system that the scan cannot hear |

Done when:

1. `roslurk scan` lists a system that announces by multicast and a system that does not, each with an address.
   Tests: S101, S102, H101.
2. The address that `scan` prints, given to `--on` or applied with `roslurk env`, shows the graph of that system.
   Tests: S103, H102, H103 (in [SPEC-cli.md](SPEC-cli.md)).

## Tech Stack

- Python 3.12 (3.12.16 in the pixi environment, read 2026-11-21).
- Standard library only for the listener: `socket`, `struct`, `selectors`, `subprocess`, `threading`
  ([ADR-039](../docs/decisions/ADR-039-scan-uses-stdlib-sockets.md)).
- `cyclonedds` 11.1.0 (pypi, pinned `>=11.1,<12`), used through `DdsObserver` for the probes.
- `ss` from iproute2, an outside program. The scan works without it and says so.
- Linux only: `IP_PKTINFO`, `/sys/class/net` and `ss`. The pixi platform is `linux-64`.
- pytest 9.2.0. The slow tests use the `bench` environment (ROS 2 Jazzy from robostack).

## Commands

```sh
pixi run test                                              # every fast test, no network
pixi run pytest tests/test_scan.py tests/test_address.py  # this module's pure functions (24 passed, 2026-11-21)
pixi run pytest tests/test_cli.py -k "f135 or f143 or f144"  # the scan command with listen and probe replaced
pixi run -e bench test-slow                                # every slow test; starts ROS test nodes on 71 to 73
pixi run -e bench python -m tests.slow.bench up --domain 71  # a bench to scan by hand; Ctrl-C stops it
pixi run roslurk scan -v                                    # listen 10 s, probe local domains, list processes
pixi run roslurk scan --passive --json                      # only listen; one JSON document
```

## Project Structure

| File | What it holds |
|---|---|
| `src/roslurk/address.py` | `Address`, `parse_address`, `format_address`, `MAX_DOMAIN` (232, the one highest domain id: the scan, `cli.py` and `text.py` read it) |
| `src/roslurk/scan.py` | `Sighting`, `Tranche`, `ScanResult`, `cover`, `tranches`, `listen`, `probe`, `scan`; from `networks`: `Holder`, `Unread`, `Server`, `arrival_entry`, `port_holders`, `discovery_servers` |
| `src/roslurk/spdp.py` (`groundwork`) | `parse_spdp`, the SPDP group `GROUP`, the port formula `spdp_port` and `unicast_domain`: the protocol facts of RTPS 2.5, pure |
| `src/roslurk/host.py` (`groundwork`) | `interface_names`, `physical_interfaces`, `interface_order`, `parse_addresses`, `read_addresses`, `read_socket_table`, `socket_rows`: this host's network facts |
| `tools/write_fixtures.py` | From `groundwork`: `fixture_result`, the scan of R407, and the writer that `pixi run goldens` runs; it also writes the fixtures of [SPEC-snapshot.md](SPEC-snapshot.md) (R8) |
| `src/roslurk/text.py` | Owned by [SPEC-cli.md](SPEC-cli.md). This spec owns the contract of `scan_text` and `listening_line` in it (R129) |
| `src/roslurk/messages.py` | Owned by [SPEC-snapshot.md](SPEC-snapshot.md). This spec owns the contract of `scan_json` in it (R129) |
| `src/roslurk/cli.py` | Owned by [SPEC-cli.md](SPEC-cli.md). This spec owns the contract of the `scan` subcommand and its two callbacks (R130) |
| `tests/test_address.py` | F101 to F103 |
| `tests/test_scan.py` | F130 to F134, F140, F141, `test_scan_drops_its_own_probe_participants`; the datagram builder `spdp_datagram`; `F133_SIGHTINGS` and `SS_TEXT`, which `tests/test_cli.py` imports |
| `tests/test_cli.py` | F135, F143, F144 of this spec. The rest of the file belongs to [SPEC-cli.md](SPEC-cli.md) and [SPEC-observer.md](SPEC-observer.md) |
| `tests/slow/test_scan.py` | S101, C102, S102, C103. S103 in the same file belongs to [SPEC-cli.md](SPEC-cli.md). From `networks`: S401, S402 |
| `tests/fixtures/scan_networks.json` | From `networks`: the scan message of `fixture_result()`, written by `pixi run goldens` with `tools/write_fixtures.py` (R407) |

The scan uses `assemble.participant` from [SPEC-snapshot.md](SPEC-snapshot.md) (public since `find-and-look`; it
was `_participant` before), and `DdsObserver` and `interface_config` from [SPEC-observer.md](SPEC-observer.md).

## Design

### Terms

| Term | Meaning |
|---|---|
| Announcement | The SPDP packet that a DDS participant sends so that others discover it. SPDP is the DDS participant discovery protocol |
| Multicast | A packet sent to the group `239.255.0.1`, which every listener on the network receives |
| Probe | An observer bound to `lo` with a `localhost` peer, which finds local participants that send no multicast ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)). From `early-rows`, also an observer bound to one physical interface, on the shell's domain only (R1022) |
| Quick look | The probes of the shell's domain, `ROS_DOMAIN_ID` or 0, that start with the scan: one on `lo` and one on each physical interface that holds exactly one IPv4 address (`early-rows`, R1022) |
| Partial result | The scan's result so far, with `done` false (`early-rows`, R1020) |
| Port pair | The two UDP ports `7400 + 250 * domain + 10 + 2 * index` and the next one. A local DDS participant holds both |
| Physical interface | A network interface for which `/sys/class/net/NAME/device` exists |
| Sighting | One participant heard on one domain, by a multicast packet on one interface or by a probe on `lo`; from `early-rows`, also by a probe on a physical interface |
| Bench | The test ROS nodes of `tests/slow/bench.py`: a Fast DDS `talker` and a Cyclone `listener` |

### Facts the design rests on

| Fact | Tag |
|---|---|
| The SPDP multicast port is `7400 + 250 * domain`, group `239.255.0.1`. Domain IDs run 0 to 232 | read (RTPS 2.5 spec), and measured on one host |
| The first two bytes of a participant GUID are the vendor ID. `assemble.VENDORS` maps Fast DDS, Cyclone DDS and RTI Connext | read in `src/roslurk/assemble.py` |
| Both vendors send process data as properties in the announcement: Cyclone `__ProcessName`, `__Pid`, `__Hostname`; Fast DDS 2.14 `fastdds.physical_data.host` and `.process` | measured, spike 1, 2026-11-19 |
| The socket option `IP_PKTINFO` gives the arrival interface of each packet | measured 2026-11-20 |
| A socket joins the group on one interface by index, with `struct.pack("4s4si", group, any, index)`. It worked on 15 interfaces. The kernel limit is 20 groups per socket (`igmp_max_memberships`) | measured 2026-11-20 |
| One Fast DDS talker was heard on 6 interfaces (`lo`, `eno1`, three docker bridges, `tun0`) within 0.7 s. One Cyclone listener was heard on `eno1` only, after 5.2 s (7.8 s on 2026-11-19) | measured 2026-11-20 |
| The port-pair rule on `ss -H -ulnp` output found 5 local DDS processes, on domains 0, 98 and 99 and on no other domain. Counting single ports gave false hits on 28 domains | measured 2026-11-20 |
| A Fast DDS talker and a Cyclone listener started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on domain 72 held port pairs (index 1 and 0) and no multicast port | measured 2026-11-20 |
| A system bound to `lo` sends no multicast. An observer with `interface_config(["lo"])` reads it | measured 2026-11-19 and 2026-11-20 |
| Three `DdsObserver` objects on three domains ran at once in one process. Each read its graph within 3.5 s | measured 2026-11-20 |
| `ss` prints `users:((...))` only for processes of the same user, unless it runs as root | assumed, not checked |
| A second host on the network behaves as one host does | assumed, never tested |
| One process holds one Cyclone config per domain ID at a time; a closed domain takes a new config | measured 2026-11-22 (spike 5) |
| Fast DDS Discovery Server clients on domain 74 held port pairs, did not answer the `lo` probe, and a Cyclone observer that also pinged the server's port read nothing. `ss` named the server `fast-discovery-`, on UDP 11811 and 7411 | measured 2026-11-22 (spike 5) |

### Address (R101, R102; R1100, R1101 of `zenoh`)

`src/roslurk/address.py` holds the only parser and printer of addresses. It imports nothing from roslurk.

```python
@dataclass(frozen=True)
class Address:
    transport: str                # "dds"
    domain: int                   # 0 to 232
    interfaces: tuple[str, ...]   # names or IPv4 addresses, in the order given, no duplicates; empty: none named

def parse_address(text: str) -> Address: ...     # raises ValueError("bad address 'TEXT': REASON")
def format_address(address: Address) -> str: ... # always the full form
def is_ipv4(entry: str) -> bool: ...              # an IPv4 address such as 192.168.123.222, not a name
```

Grammar: `[TRANSPORT ":"] DOMAIN [":" ENTRY ("," ENTRY)*]`. An entry is an interface name or one IPv4 address of this
host (R435, [ADR-068](../docs/decisions/ADR-068-address-names-an-ipv4-address.md)). The parser keeps either as text.

| Text | Result |
|---|---|
| `77` | `Address("dds", 77, ())` |
| `77:lo` | `Address("dds", 77, ("lo",))` |
| `dds:77` | `Address("dds", 77, ())` |
| `dds:77:lo,eno1` | `Address("dds", 77, ("lo", "eno1"))` |
| `77:lo,lo` | `Address("dds", 77, ("lo",))` |
| `0:192.168.123.222` | `Address("dds", 0, ("192.168.123.222",))` |
| `zenoh:73` | `Address("zenoh", 73, ())`, the router at `127.0.0.1:7447` (from `zenoh`, R1100) |
| `zenoh:80:robot-pc` | `Address("zenoh", 80, ("robot-pc",))`, port 7447 |
| `zenoh:80:10.0.0.5:7448` | `Address("zenoh", 80, ("10.0.0.5:7448",))` |
| `zenoh:73:127.0.0.1`, `zenoh:73:127.0.0.1:07447`; `zenoh:80:robot-pc:7447`; `zenoh:80:10.0.0.5:0007448` | the address of `zenoh:73`; of `zenoh:80:robot-pc`; of `zenoh:80:10.0.0.5:7448` (R1100) |
| `0077`, and 5000 zeros then `77` | `Address("dds", 77, ())`: a number reads by its value, whatever its leading zeros (R1132) |
| `tcp:1`, `abc`, `233`, `-1`, `77:`, `77:lo,`, `dds:`, the empty text, `dds:77:lo:x` | `ValueError("bad address 'TEXT': REASON")` |
| `zenoh:`, `zenoh:233`, `zenoh:80:`, `zenoh:80:a,b`, `zenoh:80:ro_bot`, `zenoh:80:robot-pc:0`, `zenoh:80:robot-pc:65536`, `zenoh:80:robot-pc:x`, `zenoh:80:robot-pc:7447:1`, `zenoh:80:::1` | `ValueError("bad address 'TEXT': REASON")` (R1100) |

Parse rule: split the text on `:`. If the first part is all letters, it is the transport. The next part is the
domain. One more part, if present, is the interface list. Any further part is an error. The `find-and-look` spec
said "not all digits" for the transport test; the build uses "all letters", so `-1` and the empty text get the domain
error, not "unknown transport". The results are the same; only the reason text differs (cost if wrong: one error
message reads differently).

`parse_address` writes the whole message `bad address 'TEXT': REASON`. The reasons are
`unknown transport 'NAME'; use dds or zenoh`, `no domain`, `too many ':' parts`, `domain must be a number from 0 to 232` and
`empty interface name`. Before `zenoh` the first reason was `zenoh is not supported yet`; the Zenoh reasons are in
Zenoh below (R1100).

`format_address` prints `dds:77` for no interface and `dds:77:lo,eno1` otherwise; `zenoh:80` and `zenoh:80:ENTRY`
for Zenoh. `parse_address(format_address(a))
== a` holds for every address.

An empty `interfaces` means that the Cyclone library and the environment choose.

Why: a bare number is the common case, so it is the shortest form. The full form is what `scan` prints, so a user
copies it without thought ([ADR-026](../docs/decisions/ADR-026-address-option.md),
[ADR-027](../docs/decisions/ADR-027-no-saved-context.md)).

### Scan result

`src/roslurk/scan.py` holds the scan; `spdp.py` holds the packet parser and the port formula, and `host.py` this
host's interfaces, addresses and socket table. Their pure parts take values and return values. Their readers touch the
network and change nothing in the watched systems.

```python
@dataclass(frozen=True)
class Sighting:
    domain: int
    participant: RawParticipant
    interface: str       # arrival interface of a multicast packet, or "lo" for a probe
    found_by: str        # "multicast" or "probe"; a Zenoh tranche is found by "router" (R1102)

@dataclass(frozen=True)
class Tranche:
    address: Address
    participants: tuple[Participant, ...]   # sorted by id
    found_by: tuple[str, ...]               # sorted, distinct

@dataclass(frozen=True)
class ScanResult:
    seconds: float
    interfaces: tuple[str, ...]    # interfaces the listener joined
    skipped: tuple[str, ...]       # interfaces the listener could not join
    probed: tuple[int, ...]        # domains probed on lo, sorted
    tranches: tuple[Tranche, ...]  # sorted by domain
    not_checked: tuple[str, ...]
```

The JSON form, which `roslurk scan --json` prints:

```ts
type ScanMessage = {
  type: "scan"
  schema: 1
  seconds: number
  interfaces: string[]; skipped: string[]; probed: number[]
  tranches: { address: string; domain: number; interfaces: string[]; found_by: string[]; participants: Participant[] }[]
  not_checked: string[]
}
```

`Participant` is the snapshot's type ([SPEC-snapshot.md](SPEC-snapshot.md)). The JSON has no arrival interface and no
time per participant ([ADR-040](../docs/decisions/ADR-040-scan-json-without-arrival.md)).

`not_checked` always holds `"Fast DDS Discovery Server"`, `"shared-memory-only systems"` and `"Zenoh"`, in this order.
When `ss` is missing, it also ends with `"local sockets (ss not found)"`. From `zenoh` (R1103), a scan that asks the
router names `"Zenoh routers on other hosts or ports"` in place of `"Zenoh"`; a `--passive` scan keeps `"Zenoh"`. The
real outputs in this spec from before `zenoh` print the old entry.

### Announcement layout (R124)

`spdp.parse_spdp(datagram)` reads this layout (RTPS 2.5, sections 8.3 and 9.6). All offsets count from 0.

| Part | Rule |
|---|---|
| Header, 20 bytes | bytes 0 to 3 are `RTPS`; bytes 8 to 19 are the GUID prefix |
| Submessage header, 4 bytes | byte 0 is the kind; byte 1 the flags; bytes 2 to 3 the body length. Flag bit 0 set means little-endian for this submessage. A length of 0 means "to the end of the datagram" |
| DATA submessage | kind `0x15`. Body bytes 2 to 3 are `octetsToInlineQos`. Body bytes 8 to 11 are the writer entity id; an announcement has `000100c2`. The payload starts at body offset `4 + octetsToInlineQos` |
| Inline QoS | present when flag `0x02` is set. It is a parameter list. Skip it up to and including its sentinel |
| Payload | present when flag `0x04` is set. 4 bytes of encapsulation header; bit 0 of its byte 1 set means little-endian. Then a parameter list |
| Parameter | 2 bytes id, 2 bytes length, then the value. Id `0x0001` is the sentinel and ends the list |
| Property list | parameter id `0x0059`. A 4-byte count, then that many key and value strings. A string is a 4-byte length that counts the final zero byte, the bytes, and padding to a 4-byte boundary |

The GUID of the result is the 12-byte prefix plus `000001c1`. The parser is kept in step with RTPS by hand
([ADR-039](../docs/decisions/ADR-039-scan-uses-stdlib-sockets.md)).

### Cover and address rules (R125, R126, R133)

Cover rule. `reach` maps an interface name to the set of participant GUIDs heard on it. Repeat until every GUID is
covered: pick the interface that covers the most GUIDs not yet covered; among equals pick a physical interface first,
then the smaller name. Return the picked names sorted
([ADR-037](../docs/decisions/ADR-037-row-address-fewest-interfaces.md)).

Address rule of `tranches(sightings, physical)`: one tranche per domain. The transport is `dds`. The interfaces are
the cover of the multicast sightings of that domain. When some participant of the domain has no multicast sighting,
`lo` joins the interfaces, which stay sorted by name. A domain found only by probe has the interfaces `("lo",)`.
`found_by` holds the distinct `found_by` values of the domain's sightings. One row per domain, with the vendor as a
column, follows [ADR-035](../docs/decisions/ADR-035-tranche.md).

### Listener (R127)

`listen(seconds, joined)`:

- Each socket sets `SO_REUSEADDR`, because local DDS processes hold the same port, and `IP_PKTINFO`, and binds
  `("", 7400 + 250 * domain)`, for every domain 0 to 232.
- It joins the group by interface index with `struct.pack("4s4si", inet_aton("239.255.0.1"), inet_aton("0.0.0.0"),
  index)` for each interface of `host.interface_names()`, in `host.interface_order`: physical interfaces first, then
  `lo`, then the others by name. A
  join that raises `OSError` puts the name in `skipped`.
- It calls `joined(interfaces, skipped)` once, after the joins and before the first packet. `scan` calls its
  `on_start` from inside it. The `find-and-look` spec left this hand-over to the builder (cost if wrong: none outside
  `scan.py` and the two tests that replace `listen`).
- It reads with `recvmsg`. The `IP_PKTINFO` data starts with the interface index as a native `int`. The sender's
  address is the fourth value `recvmsg` returns.
- It names the arrival with `arrival_entry(interface, sender, addresses)` (R436): the interface name, or the
  interface's address on the sender's subnet when the interface holds two or more IPv4 addresses. `listen(seconds,
  joined, addresses=None)` reads the addresses with `read_addresses()` when the caller passes none.
- It yields one `Sighting` per distinct domain, GUID and arrival entry.
- It skips a domain whose port it cannot bind; a `shortcut:` comment marks this in the code. The listening line still
  says 233 domains. This never happened on this host (cost if wrong: a system on such a domain is missed without a
  word).
- It sends no DDS packet. Joining a multicast group makes the kernel send an IGMP membership report for each join.

`host.physical_interfaces()` returns the names for which `/sys/class/net/NAME/device` exists.

### Addresses of this host (R436, R437, `networks`)

Cyclone bound to an interface's name keeps the interface's first IPv4 address and announces only that one. On the
owner's laptop, `enp7s0` holds `192.168.112.100/24` and then `192.168.123.222/24`, and the Unitree B2 is
`192.168.123.161`. Bound to `enp7s0`, Cyclone saw the robot's 14 processes by multicast and 0 of its endpoints: the
robot sent its unicast replies to `192.168.112.100`. Bound to the address `192.168.123.222`, it saw 142 endpoints.

- `host.parse_addresses(ip_text)` reads `ip -o -4 addr show` text: one line per address, field 2 the interface (cut at
  `@`, as `veth1@if8`), field 3 `inet`, field 4 the address with its prefix. It returns each interface's
  `IPv4Interface` values in the listed order. A line of another shape is skipped.
- `host.read_addresses()` runs `ip -o -4 addr show` (10 s at most) and returns `parse_addresses` of its output, or `{}`
  when `ip` is missing, fails, or exits with a code other than 0.
- `arrival_entry(interface, sender, addresses)`: with fewer than two addresses on the interface, the interface name.
  Else the first address whose network holds the sender, as text. A sender on none of them, or no IPv4 sender,
  keeps the name.
- `scan` reads the addresses once and passes them to `listen`. Before `tranches`, it adds to `physical` every
  address of a physical interface, so the cover still prefers physical (ADR-037).

| Arrival | Sender | Entry |
|---|---|---|
| `enp7s0` with `192.168.112.100/24`, `192.168.123.222/24` | `192.168.123.161` | `192.168.123.222` |
| the same | `192.168.112.7` | `192.168.112.100` |
| the same | `10.0.0.5` | `enp7s0` |
| `wlp0s20f3` with one address | any | `wlp0s20f3` |

### Local systems (R131, R132)

The local domains are the sorted keys of `port_holders(ss_text)` (R402); F140 tests them. The port-pair rule: each
line of `ss -H -ulnp` has the local `ADDRESS:PORT` in field 4, counted from 1,
and may have `users:(("NAME",pid=N,fd=M),...)`. `host.socket_rows(ss_text)` reads one row per line: the port after
the last `:`, the `(NAME, PID)` pairs, and every PID of the line with the pattern `pid=(\d+)`; lines with no `users:`
part are ignored. A PID holds a port pair of domain `d` when it holds both `7400 + 250 * d + 10 + 2 * i` and that port
plus 1, for some `d` from 0 to 232 and some `i` from 0 to 119: `spdp.unicast_domain(port)` names the `d` of the first
port. `port_holders` and `discovery_servers` read the same rows. The
function returns domains only ([ADR-038](../docs/decisions/ADR-038-local-systems-by-port-pairs.md)).

`host.read_socket_table() -> str | None` runs `ss -H -ulnp` with `subprocess.run` and returns its standard output. It
returns `None` when the program is not found, fails, times out (10 s) or exits with a code other than 0. Only this
function reads the socket table.

`probe(domains, seconds)` starts one `DdsObserver` per domain with `interface_config(["lo"])`, the observer of
`sources.open_observer` for `dds:D:lo` ([SPEC-observer.md](SPEC-observer.md), Sources), all at once with
`feed.watch_all` ([SPEC-snapshot.md](SPEC-snapshot.md), R606), waits `seconds`, stops them, and returns one probe sighting per participant of each last raw graph. A probe sends discovery
packets to `localhost` only. Nothing leaves the machine. A probe takes no participant index
([ADR-012](../docs/decisions/ADR-012-no-participant-index.md)).

Changed by `early-rows` (Early rows below): `probe(targets, seconds)` takes one address per observer, yields each
sighting when its observer first delivers it (R1021), and no longer uses `feed.watch_all`. The probes of the
shell's domain on a physical interface do leave the machine (R1022).

### Scan (R128, R134)

`scan(seconds, on_start=None, on_first=None, passive=False, drop_pids=(), environ=os.environ) -> ScanResult`:

1. While `passive` is false, read the socket table once. If it is `None`, probe nothing and append
   `"local sockets (ss not found)"` to `not_checked`. Otherwise `probed` is the sorted domains of
   `port_holders` of the text.
2. Run `listen`. Inside its `joined` callback, call `on_start(interfaces, skipped, probed)` once, then start
   `probe(probed, seconds)` in one thread while `listen` runs in the calling thread. A small `_ScanRun` holds what the
   callback and the probe thread hand back: the joined interfaces, the start time, and the probe's sightings or
   error.
3. Call `on_first(domain, interface, seconds_since_start)` at the first multicast sighting of each domain.
   `on_first` does not fire for a probe sighting.
4. Join the probe thread before building the result. A probe that raised in its thread is raised again here, so a
   probe failure ends the scan with a traceback, not with a silent empty row.
5. Drop every multicast sighting whose `__Pid` and `__Hostname` are this process's. Cyclone announces each probe
   observer by multicast on `lo`, so without this the listener heard roslurk itself: S102 saw 3 participants on domain
   72 with `found_by` `multicast, probe`, and the owner's `dds:0` row became `dds:0:eno1,lo`. Another roslurk process
   still shows, as it should. Test: `test_scan_drops_its_own_probe_participants`.
6. Return `ScanResult` with `tranches(sightings, physical)`, where `physical` is `host.physical_interfaces()` plus every
   address of a physical interface (R436). Its `servers` are `discovery_servers(table, environ)`: `scan` reads
   `ROS_DISCOVERY_SERVER` from `environ`, never from `os.environ` itself.

By default the scan probes every local domain; `--passive` skips the socket table and the probes, and the default
listening time is 10 s ([ADR-036](../docs/decisions/ADR-036-scan-probes-local-domains.md)).

### Text and JSON (R129)

`scan_text` and `listening_line` live in `text.py` and follow the table rules of [SPEC-cli.md](SPEC-cli.md) (columns
padded to the longest cell, two spaces between columns, numbers right, no trailing space, ASCII only). `scan_json`
lives in `messages.py`. Both modules import the scan types under `TYPE_CHECKING` only, so text and JSON output do
not load sockets or Cyclone.

- `scan_text(result, verbose)`: the table columns are `TRANCHE` (the address), `PROCESSES` (participant count, right),
  `HOSTS` (distinct known hosts, right), `VENDORS` (`VENDOR COUNT` joined by `, `, sorted by vendor) and `FOUND BY`
  (joined by `, `). A verbose line is two spaces, the process label, two spaces, the vendor. The last line is
  `not checked: ` and the entries joined by `, `. With no tranche, the text is that last line only.
- `listening_line(seconds, interfaces, skipped, probed)`: `roslurk: listening S s on 233 domains and N interfaces`,
  where 233 is `MAX_DOMAIN + 1` and N counts the joined interfaces. When `skipped` is not empty, the line continues with `; skipped NAMES`. When
  `probed` is not empty, it ends with `; probing local domains A, B on lo`. Seconds print with the format `g`: 10.0
  gives `10`, and 0.5 gives `0.5`.
- The `heard` line is `roslurk: heard dds:DOMAIN on INTERFACE after S s`, with S rounded to one decimal.
- `scan_json(result)` writes the scan message above with the shared JSON writer `messages.message`.

The process label is defined in [SPEC-cli.md](SPEC-cli.md): `NAME[PID] on HOST`, with fallbacks.

### Command `roslurk scan` (R130)

| Option | Meaning |
|---|---|
| `--seconds S` | How long to listen. Default 10 |
| `--passive` | Only listen: no socket table, no probe |
| `-v`, `--verbose` | One line per participant under each row |
| `--json` | One scan message on standard output |

The listening line and the `heard` lines go to standard error. The scan text or the scan message goes to standard
output. The exit code is 0 when the scan found a tranche and 1 when it found none
([ADR-028](../docs/decisions/ADR-028-exit-codes.md)).

Option order: `scan --seconds` keeps its own default of 10, so `roslurk --seconds 3 scan` listens 10 s. `--seconds`
works after `scan` only. `scan --json` may come before the command name (cost if wrong: one option order does not work
for `scan`).

Real output, `find-and-look` step 4, bench on domain 71, host name replaced by `robot`. The `dds:0` row is a live system
of the owner:

```text
$ pixi run roslurk scan -v
roslurk: listening 10 s on 233 domains and 15 interfaces
roslurk: heard dds:71 on lo after 0.6 s
roslurk: heard dds:0 on eno1 after 3.6 s
TRANCHE      PROCESSES  HOSTS  VENDORS                    FOUND BY
dds:0:eno1           1      1  Cyclone DDS 1              multicast
  foxglove_bridge[2936654] on robot  Cyclone DDS
dds:71:eno1          2      1  Cyclone DDS 1, Fast DDS 1  multicast
  pid 970375 on robot  Fast DDS
  listener[970376] on robot  Cyclone DDS
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh
```

Domain 71 was first heard on `lo`, but its address names `eno1`: the cover prefers a physical interface that reaches
both processes.

Real output, `find-and-look` step 5, bench on domain 72 with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, host name
replaced:

```text
$ pixi run roslurk scan
roslurk: listening 10 s on 233 domains and 15 interfaces; probing local domains 0, 72 on lo
roslurk: heard dds:0 on eno1 after 0.2 s
TRANCHE     PROCESSES  HOSTS  VENDORS                    FOUND BY
dds:0:eno1          1      1  Cyclone DDS 1              multicast, probe
dds:72:lo           2      1  Cyclone DDS 1, Fast DDS 1  probe
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh
```


### Networks (R401 to R407, `networks`)

Specified and built 2026-11-22. The owner's answers are [ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md)
(reach groups) and [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md) (Discovery Server). The
facts come from spike 5 ([../docs/research/spikes.md](../docs/research/spikes.md)). The page's systems list reads the
same scan message ([SPEC-web.md](SPEC-web.md), Systems list).

New types in `scan.py`:

```python
@dataclass(frozen=True)
class Holder:
    pid: int
    process_name: str            # as `ss` prints it: Linux cuts a process name to 15 characters

@dataclass(frozen=True)
class Unread:
    domain: int
    processes: tuple[Holder, ...]   # sorted by pid

@dataclass(frozen=True)
class Server:
    found_by: str                   # "socket table" or "environment"
    address: str | None             # "HOST:PORT" from ROS_DISCOVERY_SERVER; None from the socket table
    pid: int | None                 # None from the environment
    process_name: str | None        # None from the environment
    ports: tuple[int, ...]          # sorted; empty from the environment
```

`ScanResult` gains two fields at its end, `unread: tuple[Unread, ...] = ()` (sorted by domain) and
`servers: tuple[Server, ...] = ()` (socket-table servers by pid, then environment servers in their order).

**Reach groups (R401).** This rule replaces the address rule of R133. For one domain:

1. A participant's reach is the set of interfaces of its multicast sightings. A participant with no multicast
   sighting, found by the probe only, has the reach `{lo}`. A probe sighting of a participant that also has a
   multicast sighting adds nothing to its reach: every local process answers the probe, whatever it is bound to.
2. Two participants share a group when their reaches share an interface, and so on, transitively.
3. Each group is one tranche. Its interfaces are the cover of its participants' multicast sightings (the cover rule
   above), plus `lo` when one of its participants has no multicast sighting, sorted by name. A group found by the
   probe only has the interfaces `("lo",)`. Its `found_by` holds the distinct `found_by` values of its participants'
   sightings, probe sightings included.
4. Tranches sort by domain, then by address text.

| Sightings on one domain | Tranches |
|---|---|
| A on `eno1` and `lo`, B on `eno1` | `dds:D:eno1` with A and B (as F133) |
| A on `eno1`, A by probe, B by probe only | `dds:D:eno1` with A (`multicast, probe`); `dds:D:lo` with B (`probe`) |
| A and B by probe only | `dds:D:lo` (as F141's domain 72) |
| A on `eno1`, B on `docker0` | `dds:D:docker0` with B; `dds:D:eno1` with A |
| A on `eno1` and `lo`, B by probe only, C on `eno1` | one tranche: A joins B through `lo` and C through `eno1`; interfaces `eno1, lo` |

**Port holders (R402).** `port_holders(ss_text) -> dict[int, tuple[Holder, ...]]` maps each domain to the processes
that hold one of its port pairs, by the port-pair rule of R131. The name of a PID is the first name `ss` gives it,
read with the pattern `\("([^"]*)",pid=(\d+)`. Its sorted keys are the local domains of R131.

**Unread domains (R403).** `scan` lists in `unread` each probed domain that has no tranche after the drops of step 5,
with its port holders. Such a domain had local processes on its port pairs, and the probe read none of them.
Discovery Server clients are one cause (spike 5); a local system of another user is another.

**Discovery servers (R404).** `discovery_servers(ss_text: str | None, environ) -> tuple[Server, ...]`:

- From the socket table: one `Server("socket table", None, pid, name, ports)` per PID whose name starts with
  `fast-discovery-`. The program is `fast-discovery-server-<version>`, which `ss` prints as `fast-discovery-`. Its
  `ports` are the distinct local ports of its lines below 32768. Linux's ephemeral ports start at 32768, and a
  server's listening port is not ephemeral; spike 5 gave `7411, 11811`.
- From the environment: `ROS_DISCOVERY_SERVER` split on `;`. Each entry is stripped; an empty entry is skipped (an
  empty entry keeps a server id free). An entry with no `:PORT` gets `:11811`. Each gives
  `Server("environment", "HOST:PORT", None, None, ())`.
- `ss_text` None, as with `--passive` or a missing `ss`, gives the environment servers only.

**Drops (R405).** `scan(seconds, on_start=None, on_first=None, passive=False, drop_pids=())` drops every sighting,
multicast or probe, whose `__Pid` is in `drop_pids` and whose `__Hostname` is this host's, beside step 5's drop of its
own multicast sightings. `on_first` does not fire for a dropped sighting. The command takes `--drop-pid PID`,
repeatable, hidden from `--help`. `serve` passes its own PID, so the scan it runs does not list `serve`'s observers
([SPEC-web.md](SPEC-web.md), R415).

**Text and JSON (R406).** `scan_text` prints, after the table and before the `not checked:` line, one line per
unread domain and then one line per server:

```text
unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing
discovery server: fast-discovery-[1009] on udp 7411, 11811; roslurk cannot read its clients
discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients
```

A holder prints as `NAME[PID]`, holders by pid, joined by `, `. Ports join with `, `. With no tranche, the text is
these lines, then the `not checked:` line. The `not_checked` entries stay as they are: `scan` names a server but reads
none of its clients. The exit code stays 0 when the scan found a tranche and 1 when it found none.

The scan message gains two keys after `tranches`, so its order is `type`, `schema`, `seconds`, `interfaces`,
`skipped`, `probed`, `tranches`, `unread`, `servers`, `not_checked`. `schema` stays 1: no old key changes.

```ts
type ScanMessage = {
  // ... the keys above, then:
  unread: { domain: number; processes: { pid: number; process_name: string }[] }[]
  servers: { found_by: "socket table" | "environment"; address: string | null; pid: number | null;
             process_name: string | null; ports: number[] }[]
  not_checked: string[]
}
```

Two tranches may now share a domain. `tranches` keeps the sort of R401.

**Fixture (R407).** `fixture_result() -> ScanResult` in `tools/write_fixtures.py` returns one fixed result, and
`python tools/write_fixtures.py DIR` writes `scan_json(fixture_result())` and a newline to `DIR/scan_networks.json`.
`pixi run goldens` writes `tests/fixtures/scan_networks.json` this way, so the web tests read the same scan as
the Python tests ([ADR-025](../docs/decisions/ADR-025-shared-fixtures.md)). The fixed result:

| Part | Value |
|---|---|
| `seconds`, `interfaces`, `skipped`, `probed` | `10`; `eno1`, `lo`, `docker0`; none; `0`, `74` |
| `dds:0:eno1` | Cyclone `foxglove_bridge`, pid 1001, host `fake-host`; `found_by` `multicast, probe` |
| `dds:0:lo` | Cyclone `sim`, pids 1002, 1003 and 1004, host `fake-host`; `found_by` `probe` |
| `dds:71:eno1` | Fast DDS `talker`, pid 1005, host `fake-host`; Cyclone `listener`, pid 1006, host `fake-robot`; `found_by` `multicast` |
| `unread` | domain 74: `listener` 1007, `talker` 1008 |
| `servers` | socket table: `fast-discovery-`, pid 1009, ports 7411 and 11811; environment: `127.0.0.1:11811` |
| `not_checked` | the three entries |

Participant ids are fixed strings of the builder's choice, in the GUID form of the snapshot fixtures. No real host
name or PID goes into the fixture.

Real output, `networks` step `groups`, 2026-11-22, host name replaced by `robot`. Domain 72 is S401's setup: a
Cyclone `listener` with b2's config (`lo` only, `AllowMulticast spdp`, no peers) and a Cyclone `talker` with the
default config. Domain 73 is S402's: a Discovery Server on `127.0.0.1:11871` and a Fast DDS `talker` and `listener`
as its clients, with the scan run under the same `ROS_DISCOVERY_SERVER`:

```text
$ pixi run roslurk scan --seconds 8
roslurk: listening 8 s on 233 domains and 16 interfaces; probing local domains 72 on lo
roslurk: heard dds:72 on eno1 after 5.0 s
TRANCHE      PROCESSES  HOSTS  VENDORS        FOUND BY
dds:72:eno1          1      1  Cyclone DDS 1  multicast, probe
dds:72:lo            1      1  Cyclone DDS 1  probe
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh

$ ROS_DISCOVERY_SERVER=127.0.0.1:11871 pixi run roslurk scan --seconds 8
roslurk: listening 8 s on 233 domains and 16 interfaces; probing local domains 73 on lo
unread: dds:73 is held by talker[208198], listener[208199]; the lo probe read nothing
discovery server: fast-discovery-[208197] on udp 7411, 11871; roslurk cannot read its clients
discovery server: 127.0.0.1:11871 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh
```

The default-config talker was first heard after 5.0 s of the 8 s that S401 listens. C102 heard a fresh Cyclone
process after 3.1 to 7.8 s, so S401 may fail on a slow start (cost if it bites: one flaky slow test; the fix is a
longer listen).

Builder's rules for `groups`, 2026-11-22, where the text above is silent. Each binds until the owner changes it; Q13
of [SPEC-web.md](SPEC-web.md) lists them too.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| A socket-table server with no port below 32768 | Its line drops ` on udp ...`: `discovery server: fast-discovery-[PID]; roslurk cannot read its clients` | Look only |
| A holder that `ss` gives no name | It prints as `pid N`, as a participant label does; `Holder.process_name` is the empty text | Look only; `ss` names every PID it prints |
| `ROS_DISCOVERY_SERVER` entry with a port | An entry whose text after its last `:` is all digits keeps its port; any other entry gets `:11811` | A `[::1]` IPv6 entry with no port reads as port 1; none is known |
| The fixture's `seconds` | `10.0`, a float, as a real scan with the default prints | None: JSON readers see the number 10 |
| How S402 starts the server | `fast-discovery-server -i 0 -l 127.0.0.1 -p 11871`, the program `fastdds discovery` runs. The `fastdds` wrapper is a shell script that runs Python, so a signal to it may not reach the server | None: the same program and options |
| The `lo` node of S401 | b2's own config: `lo` only, `AllowMulticast spdp`, no peers. `lo` has no MULTICAST flag here, so it sends none | On a host whose `lo` carries multicast, S401 sees the listener by multicast and fails |
| When S401 and S402 scan | 3 s after the nodes start: the scan reads the socket table once at its start | 3 s more per test |

### What the network sends (R962, R963, `release`)

Specified 2026-11-30 on the findings of the security review before the first public release. Every SPDP datagram on
the 233 ports comes from whoever can reach the host; the scan parses it and keeps what it names. The bound is
[ADR-109](../docs/decisions/ADR-109-bounded-claims-and-sightings.md), proposed.

- **Broken datagrams (R962).** `parse_spdp` returns None for any datagram it cannot read: `struct.error`, `ValueError`
  and `IndexError`. An inline-QoS offset past the submessage body gave `IndexError`, which ended `scan` with a
  traceback. No datagram ends the listener.
- **Sightings per domain (R963).** `SIGHTINGS_MAX` = 10 000. `listen` remembers at most that many distinct
  sightings per domain in its `seen` set (`first_sighting`). Once a domain's set is full, `listen` yields every later
  announcement whose sighting the set does not hold, untracked. `scan` keeps at most 10 000 sightings per domain, the
  multicast ones as they come, then the probe ones in the room left, and drops and counts each one past that. So
  `seen` and `sightings` hold at most 10 000 entries per domain. `listen` keeps its signature, so the tests that
  replace it keep theirs. `ScanResult.dropped` holds `(domain, count)` per domain with a drop, sorted by domain; the
  scan message does not change. `roslurk scan` prints one line per entry on standard error, before its result:
  `roslurk: dds:D: kept the first 10000 sightings; dropped N announcements of others`. A count counts announcements,
  not participants: the scan keeps no memory of what it dropped.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R962 | **Broken datagrams** (`release`). `parse_spdp` SHALL return None, and SHALL NOT raise, for any datagram | F960 | built, passing (F960) 2026-11-30 |
| R963 | **Sightings cap** (`release`). The scan SHALL keep at most 10 000 sightings per domain, and `roslurk scan` SHALL print the number of announcements it dropped per domain on standard error | F961 | built, passing (F961) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F960 | the Cyclone announcement of F130; a copy whose `octetsToInlineQos` points past the body, with the inline-QoS flag set | `parse_spdp` of the copy; of every prefix of the announcement; of the announcement with each one byte set to 0x00 and to 0xFF in turn | None for the copy; never an exception | R962 |
| F961 | `listen` replaced by a stub that yields 10 005 distinct sightings on domain 71 and 3 on domain 72; a probe stub with 2 sightings on 71; then `first_sighting` alone with a limit of 2 | `scan.scan`; `cli.main(["scan"])` with the same stubs; `first_sighting` of keys a, b, a, c, c on one domain and a on another | 10 000 participants of domain 71 and 3 of 72 in the tranches; `dropped` is `((71, 7),)`, the 5 past the cap and the 2 probe sightings; one stderr line names `dds:71` and 7. `first_sighting` gives true, true, false, true, true, true: a full domain's untracked keys come back each time | R963 |

The F961 probe stub changed on 2026-11-30 (R1021): it yields its two sightings after the listener's last one, where
it returned them at once. `scan` now adds a probe sighting when the probe yields it, so only the order of arrival
says which sightings the cap keeps.

### Early rows (R1020 to R1026, R1028, `early-rows`)

Specified 2026-11-30. The owner: "too long before first see anything ... everytime i open website i need to wait
full scan before seeing anything." The rulings are
[ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) (partial results) and
[ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md) (the quick look), both proposed. The server
and the page read the partial results by R1030 to R1036 of [SPEC-web.md](SPEC-web.md).

Facts:

| Fact | Tag |
|---|---|
| `roslurk scan --seconds 10 --json` took 10.5 s and printed `heard dds:0 on eno1 after 7.7 s`; a read-only observer bound to `eno1` on domain 0 delivered that participant 0.02 s after `start()` | measured on the owner's desk machine, 2026-11-30 |
| With `<ExternalDomainId>71</ExternalDomainId>` in `<Discovery>`, Cyclone domains created under the ids 229 to 233 joined domain 71. Three observers of domain 71 ran in one process, one on `lo` and two on `eno1`; each read both bench processes in its first tick, and each read the others | measured 2026-11-30, bench on domain 71 |
| Cyclone answers a new participant by unicast (`UnicastResponseToSPDPMessages`, default true), so the listener's sockets on the multicast port do not get the answer | read (Cyclone DDS config reference); not measured |
| With the shell on domain 72 and a Fast DDS talker and a Cyclone listener there, both started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, `roslurk scan --seconds 6` gave one row, `dds:72:lo`, found by `probe`, with both: the `eno1` probe read neither. With a Cyclone listener bound to `lo` and a default Cyclone talker it gave `dds:72:eno1` (the talker, `multicast, probe`) and `dds:72:lo` (the listener, `probe`), the rows of S102 and S401 | measured 2026-11-30, Jazzy bench; the other distributions not measured |

**The result so far (R1020).** `ScanResult` gains two fields, after `dropped`:

```python
    quick: Address | None = None  # the shell's domain and the entries the quick look probed; None when passive
    done: bool = True             # False for a partial result
```

`scan(seconds, on_start=None, on_first=None, passive=False, drop_pids=(), environ=os.environ, on_partial=None,
partial_every=PARTIAL_SECONDS)`:

- `on_partial(result)` gets the result so far, with `done` false. The first call comes from the `joined` callback,
  right after `on_start`: no tranche yet, but the joined interfaces, `probed`, `quick`, `servers` and `not_checked`.
- Each kept sighting, multicast or probe, marks the result as changed. A reporter thread waits `partial_every` s
  after the first change it has not reported, then builds the result and calls `on_partial`. `PARTIAL_SECONDS` =
  0.25. So a burst gives one call. The first call comes from the caller's thread, every later one from the reporter
  thread, and no two calls overlap. A change that leaves every row as it was gives no call.
- A partial result has no `unread`: only the end of the listening time says that a probe read nothing. Its `dropped`
  counts the drops so far.
- After the listener and the probes end, `scan` stops the reporter, joins it, and returns the result with `done`
  true. `on_partial` never gets that one, and never runs after `scan` returns.
- With `on_partial` None, `scan` starts no reporter and builds one result, at the end.

**Probes report early (R1021).** `probe(targets, seconds, stopped=None)` is a generator:

- `targets` are addresses, each of one domain and one interface entry, such as `dds:0:eno1`. Each gets its own
  observer from `sources.open_observer`. The first target of a domain keeps the domain's own Cyclone id. Each later
  target of that domain gets a spare id, counted up from `MAX_DOMAIN + 1` = 233, and a config that names the real
  domain as `ExternalDomainId` ([SPEC-observer.md](SPEC-observer.md), R1027). `scan` lists a domain's `lo` target
  first, so that observer is the one every `lo` probe has been.
- An observer hands each raw graph to a queue. `probe` reads the queue until `seconds` have passed and yields one
  `Sighting(domain, participant, entry, "probe")` the first time a target's observer delivers a participant.
- When the time is up, or the caller closes the generator, `probe` stops every observer it started. With a
  `stopped` event it also ends within `PROBE_POLL` = 0.2 s of the event being set (R1028).
- An observer on `lo` that fails to start raises, as before: the ones already started stop and the error rises. An
  observer on any other entry that fails to start is skipped, with one `logging` warning,
  `roslurk: no probe of ADDR: ERROR`, and `stop` is called on it so that a start that failed half way leaves no DDS
  entity.
- `scan` reads `probe` in its probe thread and adds each sighting when it comes. A participant that a probe saw once
  stays in the result when it leaves before the scan ends, as one heard once by multicast does.

**The quick look (R1022).** While `passive` is false:

- `quick_look(environ, physical, addresses)` returns the address the scan probes from its first moment: the domain
  of `ROS_DOMAIN_ID` (0 when unset or empty), `lo`, and the name of each physical interface that holds exactly one
  IPv4 address. The entries are sorted. It returns None when `ROS_DOMAIN_ID` is not a number from 0 to 232;
  leading zeros do not count, however many.
- An interface with two or more addresses is left out. A row there names the address on the process's subnet
  (R436), which the listener reads from each packet's sender. A probe bound to one address also hears the
  processes of the other subnets and gets no address of what it finds, so its sighting would put a process in the
  row of the wrong address ([ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md)). Deduced
  from R435's fact, not measured. Such an interface's rows come when the scan hears them, as before.
- With no `ip` program `read_addresses` returns `{}`, and the quick look names `lo` only.
- The probe targets are the quick look's, `lo` first, then `dds:D:lo` for each domain of `port_holders`. A domain
  that both name gets one `lo` observer. `probed` stays the domains of `port_holders`.
- The quick look does not need the socket table. With `ss` missing, `probed` is empty and the quick look still runs.
  This changes R134.
- `on_start(interfaces, skipped, probed, quick)` gets the quick look as a fourth argument. This changes R128.
- A domain of the quick look that no local process holds and where the probes read nothing is not `unread`: `unread`
  lists held port pairs.

**Reach of an interface probe (R1023).** In `tranches`, a participant's reach is the interfaces of its multicast
sightings and of its probe sightings whose entry is not `lo`. A participant with neither has the reach `{lo}`, as
before. A row's address is the cover of that reach, plus `lo` when a member has the reach `{lo}`. So a `lo` probe
sighting still says only "this process is local" (ADR-061), and a participant that the `eno1` probe found sits in the
`eno1` row before any multicast is heard.

| Sightings on domain 70, physical `{eno1}` | Tranches |
|---|---|
| A by probe on `eno1` | `dds:70:eno1` (A), found by `probe` |
| A by probe on `eno1` and on `lo`; B by probe on `lo` | `dds:70:eno1` (A); `dds:70:lo` (B) |
| A by probe on `eno1`; B by multicast on `eno1` | `dds:70:eno1` (A, B), found by `multicast, probe` |
| A by probe on `eno1`; B by multicast on `wlan0` | `dds:70:eno1` (A); `dds:70:wlan0` (B) |

**An early end (R1028).** A scan can end before its listening time: Ctrl-C raises `KeyboardInterrupt` in the
listener. Before `early-rows` the probe thread then ran to the end of the listening time, and `scan` waited for it.
With the quick look nearly every scan has probes, so:

- When the listener ends with any error, `scan` sets the probes' `stopped` event, waits for the probe thread, stops
  the reporter, and lets the error rise. No thread of the scan is left.
- An error that `on_partial` raises in the reporter thread, such as `BrokenPipeError` from
  `roslurk scan --json --stream | head -1`, ends the reports. `scan` raises it again when the listening time is
  over, as it raises a probe's error. The listener is not cut short: it sits in `select`, and nothing wakes it.

**The scan's own observers (R1024).** `scan` drops every probe sighting whose `__Pid` and `__Hostname` are its own
process's, as it drops such a multicast sighting. The observers of one domain find each other.

**The message and the lines (R1025).** The scan message moves to schema 2. `quick` comes after `not_checked`, then
`done`, so every older key keeps its place:

```ts
type ScanMessage = {
  type: "scan"
  schema: 2
  seconds: number
  interfaces: string[]; skipped: string[]; probed: number[]
  tranches: { address: string; domain: number; interfaces: string[]; found_by: string[]; participants: Participant[] }[]
  unread: { domain: number; processes: { pid: number; process_name: string }[] }[]
  servers: Server[]
  not_checked: string[]
  quick: { domain: number; interfaces: string[] } | null
  done: boolean
}
```

`listening_line(seconds, interfaces, skipped, probed, quick=None)` names the quick look before the local domains:

```text
roslurk: listening 10 s on 233 domains and 9 interfaces; probing dds:0 on eno1, lo; probing local domains 72 on lo
```

`scan_text` does not change.

**The command (R1026).** `roslurk scan` takes `--stream`:

| Option | Meaning |
|---|---|
| `--stream` | With `--json`: print the result so far as one line each time it changes, then the final message |

Each line is one scan message, flushed when printed; every line but the last has `done` false. Plain `scan --json`
prints exactly one message, with `done` true. `--stream` without `--json` is a `CliError`: exit 2 and
`roslurk: --stream prints JSON lines; give it with --json`. The exit code and the lines on standard error do not
change.

#### Requirements and tests of `early-rows` (scan)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1020 | **Partial results.** With `on_partial`, `scan` SHALL call it with the result so far and `done` false: once when the sockets have joined, then `partial_every` s after each change it has not reported, one call at a time. A partial result SHALL hold no `unread`. The returned result SHALL have `done` true | F1020 | built, passing (F1020) 2026-11-30 |
| R1021 | **Probes report early.** `probe(targets, seconds)` SHALL start one observer per target address, SHALL yield one probe sighting the first time a target's observer delivers a participant, and SHALL stop every observer when `seconds` have passed or the caller closes it. `scan` SHALL add each sighting when it is yielded | F1021, S1020 | built, passing (F1021, S1020) 2026-11-30 |
| R1022 | **Quick look.** While `passive` is false, `scan` SHALL probe the shell's domain from its first moment on `lo` and on each physical interface that holds exactly one IPv4 address, by `quick_look`, also with no port holder and no socket table, SHALL name it in `quick`, and SHALL pass it to `on_start`. While `passive` is true, `quick` SHALL be None | F1022, S1020, S1023 | built, passing (F1022, S1020, S1023) 2026-11-30 |
| R1023 | **Reach of an interface probe.** In `tranches`, a probe sighting on an entry other than `lo` SHALL count as reach on that entry | F1023 | built, passing (F1023) 2026-11-30 |
| R1024 | **Own observers.** `scan` SHALL drop every probe sighting of its own process | F1024 | built, passing (F1024) 2026-11-30 |
| R1025 | **Message and lines.** The scan message SHALL have schema 2 and end with `quick` and `done`. `listening_line` SHALL name the quick look as `; probing dds:D on ENTRIES` before the local domains | F1025 | built, passing (F1025) 2026-11-30 |
| R1026 | **`--stream`.** `scan --json --stream` SHALL print one line per partial result, then the final message, each flushed. `scan --json` SHALL print one message. `scan --stream` without `--json` SHALL exit 2 | F1026 | built, passing (F1026) 2026-11-30 |
| R1028 | **Early end.** If the listener ends with an error, then `scan` SHALL stop its probes within `PROBE_POLL` and its reporter, and SHALL let the error rise. If `on_partial` raises in the reporter thread, then `scan` SHALL make no further report and SHALL raise that error when the listening time is over | F1028, F1021 | built, passing (F1028, F1021) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1020 | `listen` replaced by a stub that joins `eno1`, yields A on domain 72, waits until the caller got a partial result with a row, then yields B; a probe stub with no sighting; the `ss` text of F140, so domain 71 holds port pairs; `partial_every` 0 | `scan(0, on_partial=...)`; then `scan(0, passive=True)` with no `on_partial` | the partial results, in order: no tranche, with the joined interface and `probed` `(71,)`; then A alone; then at most one more, with A and B. Each has `done` false and no `unread`. The returned result has `done` true, A and B, and `unread` with domain 71. No reporter thread is left and no call comes after `scan` returns. The second scan returns the same rows and calls nothing | R1020 |
| F1021 | `sources.open_observer` as `scan` imports it replaced by a factory of stand-in observers; targets `dds:71:lo`, `dds:71:eno1`, `dds:72:lo` | `probe(targets, 30)`: the `eno1` observer delivers a graph with A at its start; take one sighting; deliver the same graph again, and A and B on the `lo` observer of 71; take two more; close the generator. Then with an `eno1` observer that raises `ValueError` at start; with a `stopped` event and 3600 s, set after the first sighting; with a `lo` observer that raises | the three observers started, with the instances None, 233 and None; the sightings are (71, A, `eno1`), then (71, A, `lo`) and (71, B, `lo`), each `probe`; no observer was stopped when the first sighting came; after the close every observer is stopped. The `eno1` observer is skipped with the warning `roslurk: no probe of dds:71:eno1: no eno1` and the others still yield. The probe ends on the event and stops its observers. The `lo` error ends `probe` and the started observer is stopped | R1021, R1028 |
| F1022 | `ROS_DOMAIN_ID` unset, empty, 5000 zeros, 5000 zeros then `71`, `5`, `abc`, `999` and 5000 nines; physical `{enp7s0, wlp0s20f3, eno9}`; F422's addresses, where `enp7s0` holds two, `wlp0s20f3` one and `eno9` none; then no address at all. Then `scan.listen` and `scan.probe` replaced by stubs, the `ss` text of F140 | `quick_look` for each; `scan(0)` with `ROS_DOMAIN_ID` 71, then 72; `scan(0, passive=True)` | `dds:0:lo,wlp0s20f3` three times, with neither `enp7s0` nor `eno9`; domain 71; domain 5; None three times; `dds:5:lo` with no address. The probe got `dds:71:lo` first and once, then `dds:71:wlp0s20f3`; with 72, `dds:72:lo`, `dds:72:wlp0s20f3`, then `dds:71:lo`; `probed` is `(71,)` both times, `quick` is the quick look, and `on_start` got it as its fourth argument. Passive: `quick` None, `probe` not called, `on_start` got None | R1022 |
| F1023 | the four rows of the reach table above | `tranches` | the tranches of the table, with their `found_by` | R1023 |
| F1024 | a probe stub that yields one sighting of this process and one of pid 4243, both on domain 71 | `scan(0)` | one tranche with pid 4243 alone | R1024 |
| F1025 | `fixture_result()`; the same with `quick` `dds:5:eno1,lo` and `done` false | `scan_json` of each; `listening_line(10, ("eno1",), (), (72,), quick)`; and with no `probed` | schema 2; the keys of F407, then `quick` and `done`; `quick` null and `done` true, then `{"domain":5,"interfaces":["eno1","lo"]}` and false; the line of Design; without `probed` it ends with `; probing dds:5 on eno1, lo` | R1025 |
| F1026 | `scan.scan` replaced by a function that calls `on_partial` with two partial results and returns a final one | `main(["scan", "--seconds", "0", "--json", "--stream"])`; `main(["scan", "--seconds", "0", "--json"])`; `main(["scan", "--stream"])` | three lines, each a scan message, `done` false, false, true; one line with `done` true, and `on_partial` was None; exit 2, the text of Design, and `scan.scan` not called | R1026 |
| F1028 | `listen` replaced by a stub that joins and raises `KeyboardInterrupt`; a probe stub that waits for its `stopped` event; 3600 s. Then a `listen` stub that yields A and waits for the reporter; an `on_partial` that raises `BrokenPipeError` at the first result with a row | `scan(3600, on_partial=...)`; `scan(0, on_partial=...)` | `KeyboardInterrupt` rises at once; the probe saw its event set; `on_partial` got the first result only; no probe thread and no reporter thread is left. `BrokenPipeError` rises from `scan`, and no reporter thread is left | R1028 |
| S1020 | the bench on domain 71, up 5 s; `ROS_DOMAIN_ID=71` | run `roslurk scan --json --stream --seconds 8` as a child process and stamp each line when it comes | a line with a tranche of domain 71 comes within 3 s of the child's start, with `done` false and each such row found by `probe`; every line but the last has `done` false; the last line comes 8 s or more after the start, with `done` true and 2 participants on domain 71; `quick` names domain 71 and `lo` | R1021, R1022 |
| S1023 | the bench on domain 71; `ROS_DOMAIN_ID=71` | run `roslurk scan --json --stream --seconds 16` as a child process; 2 s later, while it runs, `ros2 node list` and `ros2 topic info /chatter -v` on domain 71 | the nodes are `/listener` and `/talker` only; `/chatter` has `Subscription count: 1`; the scan was still running, and its last line has a row of domain 71 | R1022, [ADR-001](../docs/decisions/ADR-001-observe-only.md) |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C1020 | seconds from the start of the child of S1020 to its first line with a row of domain 71 | none recorded; S1020 fails above 3 s | 0.44 s and 0.49 s in two runs of S1020, 0.48 s by hand (the bench up 5 s before; 6 or 7 lines in 8.2 s; probed `eno1` and `lo`) | 2026-11-30 |

### Zenoh (R1100 to R1103, R1132, `zenoh`)

Specified 2026-12-01. The owner: "orchestrate full zenoh support for roslurk ... in bev_ws". That stack runs on
`rmw_zenoh_cpp` 0.2.13 (Jazzy), domain 80, with one router `rmw_zenohd` on `tcp/[::]:7447`. This section says how a
`zenoh:` address reads and how the scan lists Zenoh systems. The observer is in [SPEC-observer.md](SPEC-observer.md)
(R1104 to R1117). The rulings are [ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md) (accepted),
[ADR-144](../docs/decisions/ADR-144-zenoh-address-names-one-router.md) and
[ADR-150](../docs/decisions/ADR-150-the-scan-asks-the-local-router.md) (proposed).

Terms:

- **Router**: the `rmw_zenohd` process. Every rmw_zenoh process connects to it, `tcp/localhost:7447` by default, and
  finds the others through it. One router serves every ROS domain.
- **Liveliness token**: a key that a Zenoh session declares while it lives, `@ros2_lv/DOMAIN/ZID/...`. rmw_zenoh
  declares one per node and one per endpoint ([SPEC-observer.md](SPEC-observer.md), R1104).
- **zid**: the Zenoh session id, one per process, hex in the token key.

Facts:

| Fact | Tag |
|---|---|
| A client session of `eclipse-zenoh` 1.10.2 opened in 44 ms; `liveliness().get("@ros2_lv/**")` named every token of every domain behind the router | measured 2026-12-01, bench router on `tcp/127.0.0.1:17447` |
| With no router, `zenoh.open` in client mode with `connect/timeout_ms=0` raised `ZError` in under 10 ms | measured 2026-12-01, bench |
| On the owner's stack a client with shared memory off opened in under 10 ms and read 55 tokens of domain 80: `/foxglove_bridge`, `/tf_relay`, `/tf_static_relay` and their endpoints | measured 2026-12-01, owner's stack, router Zenoh 1.10.1 |

**Address (R1100, R1101).** After the transport `zenoh`, the parser reads one to three more parts:

- `zenoh:D`: domain D behind the router at `127.0.0.1:7447`. `interfaces` is empty.
- `zenoh:D:HOST` and `zenoh:D:HOST:PORT`: one router elsewhere. `interfaces` holds one entry, `HOST` or `HOST:PORT`.
  HOST holds letters, digits, `.` and `-` only. PORT is a number from 1 to 65535; with no PORT the router's port is
  7447.
- One router reads as one address, so the spellings of one router open one hub of `serve` (R1121) and print one
  label. The entry writes PORT without leading zeros and leaves out `:7447`, and the router at `127.0.0.1:7447`
  gives no entry: `zenoh:80:127.0.0.1`, `zenoh:80:127.0.0.1:07447` and `zenoh:80` read as `Address("zenoh", 80, ())`.
  A host name is kept as written: `zenoh:80:localhost` is another address, since `localhost` may resolve to `::1`.
- The domain follows the DDS rule: a number from 0 to 232. A domain or port reads by its value, whatever its
  leading zeros (R1132).
- Reasons, each in `bad address 'TEXT': REASON`: `no domain`, `domain must be a number from 0 to 232`,
  `empty router host`, `one router only`, `router host may hold letters, digits, '.' and '-' only`,
  `port must be a number from 1 to 65535`, `too many ':' parts`. A comma in the router part gives `one router only`;
  an IPv6 literal such as `zenoh:80:::1` gives `too many ':' parts`.
- `format_address` writes back the text: `zenoh:73`, `zenoh:80:robot-pc`, `zenoh:80:10.0.0.5:7448`. It does not add
  `:7447`. `parse_address(format_address(a)) == a` holds for every Zenoh address that `parse_address` gives.
- `zenoh_router(address) -> tuple[str, int]` in `address.py` gives the router: `("127.0.0.1", 7447)` for `zenoh:73`,
  `("robot-pc", 7447)` for `zenoh:80:robot-pc`.

**The router look (R1102).** `scan` asks one router for every Zenoh domain:

- The router is `ROSLURK_ZENOH_ROUTER` of `environ`, or `127.0.0.1:7447` when it is unset or empty. The variable
  is a test seam: the slow tests point it at the bench router on 17447, so no test talks to 7447
  ([../CONSTRAINTS.md](../CONSTRAINTS.md)). The README does not name it.
- `scan_router` reads the variable as the router part of a `zenoh:` address, `HOST` or `HOST:PORT`, by
  `parse_address` (R1100): `robot-pc` names `robot-pc:7447`. A value that names no router (`robot-pc:abc`,
  `[::1]:7447`, `h:99999`, a quote or a comma) gives None: the scan asks no router, keeps `Zenoh` in `not_checked`,
  and logs one warning, `roslurk: ROSLURK_ZENOH_ROUTER names no router: bad address 'zenoh:0:VALUE': REASON; the scan
  asks no Zenoh router`. So a mistyped value never falls back to `127.0.0.1:7447`, the router it exists to avoid; the
  scan's other environment errors, such as a bad `ROS_DOMAIN_ID` for the quick look, also skip their part.
- While `passive` is false, `scan` calls `router_look(router)` once, before `listen` joins its sockets. `router_look`
  imports `roslurk.zenoh_observer` inside the call and returns `zenoh_observer.router_graphs(router, ROUTER_SECONDS)`
  ([SPEC-observer.md](SPEC-observer.md), R1112): one raw graph per domain that holds a token. `ROUTER_SECONDS` = 1.0
  bounds the query.
- `zenoh_tranches(graphs, router) -> tuple[Tranche, ...]` turns them into one tranche per domain: the address
  `zenoh:D` for the default router and `zenoh:D:HOST:PORT` (`zenoh:D:HOST` for port 7447) for another, the one
  address of that router by R1100, `found_by` `("router",)`, and one
  `assemble.participant` per raw participant, sorted by id. A domain whose graph has no participant gives no tranche.
- The result's `tranches` are sorted by domain; within one domain the DDS tranches come first, in their own order,
  then the Zenoh one. Each partial result holds the Zenoh tranches, the first one too, since the look ends before the
  sockets join.
- No router, a router that refuses the session, or a query with no answer gives no Zenoh tranche and no error. A
  `ZError` from the session's opening or from the query also writes one `logging` debug line. With no router the
  look ended in 0.2 to 0.3 ms (C1102). A port that takes connections and speaks no Zenoh ends it within
  about 1 s, the session's open timeout ([SPEC-observer.md](SPEC-observer.md), R1108): 1.04 s, against 10.04 s
  before that entry (C1102).
- While `passive` is true, `scan` calls no `router_look`.
- The scan message keeps schema 2: a Zenoh row has the keys of every row. `interfaces` is the address's entries, `[]`
  for the default router. `found_by` holds `router`. `scan_text` prints it as any row, with the vendor `Zenoh`.

Real output, 2026-12-02, the bench of [SPEC-observer.md](SPEC-observer.md) on domain 71 (the router on 17447 and
five rmw_zenoh processes), with `ROS_DOMAIN_ID=71` and `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`, host name replaced. The
rows of a domain are sorted by participant id, here the zid, and `ss` cuts each process name to 15 characters:

```text
$ pixi run roslurk scan -v
roslurk: listening 10 s on 233 domains and 17 interfaces; probing dds:71 on eno1, lo
TRANCHE                   PROCESSES  HOSTS  VENDORS  FOUND BY
zenoh:71:127.0.0.1:17447          5      1  Zenoh 5  router
  listener[4001157] on robot  Zenoh
  talker[4001160] on robot  Zenoh
  fibonacci_actio[4001159] on robot  Zenoh
  add_two_ints_se[4001158] on robot  Zenoh
  talker[4001156] on robot  Zenoh
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports
$ pixi run roslurk scan --passive --seconds 3
roslurk: listening 3 s on 233 domains and 17 interfaces
roslurk: heard no DDS system in 3 s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh
```

On the owner's stack, whose processes run as root, a verbose line reads the zid's first 8 hex digits and the host:
no PID (R1117 of [SPEC-observer.md](SPEC-observer.md)).

**Not checked (R1103).** `not_checked` names `"Zenoh routers on other hosts or ports"` in place of `"Zenoh"` when the
scan asked the router, and `"Zenoh"` when `passive` is true.

#### Requirements and tests of `zenoh` (scan)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1100 | **Zenoh address.** `parse_address` SHALL read `zenoh:D`, `zenoh:D:HOST` and `zenoh:D:HOST:PORT` as `Address("zenoh", D, ENTRIES)`, where ENTRIES is empty for the router at `127.0.0.1:7447` and otherwise holds `HOST`, for port 7447, or `HOST:PORT` with PORT written without leading zeros, so every spelling of one router gives one address, and SHALL raise `ValueError` with the reason of Design for each invalid Zenoh text of the address table. `zenoh_router` SHALL give `127.0.0.1` and port 7447 for an address with no router part, and port 7447 for one with no PORT. Example: `zenoh:80:robot-pc` gives `Address("zenoh", 80, ("robot-pc",))` and the router `("robot-pc", 7447)`; `zenoh:80:127.0.0.1:07447` gives `Address("zenoh", 80, ())` | F1100 | built, passing (2026-12-01); one address per router, passing (F1100, 2026-12-02) |
| R1101 | **Zenoh format.** `format_address` SHALL write `zenoh:D` or `zenoh:D:ENTRY`, and `parse_address(format_address(a))` SHALL equal `a` for every Zenoh address that `parse_address` gives | F1101 | built, passing (2026-12-01) |
| R1102 | **Zenoh rows.** While `passive` is false, `scan` SHALL ask the router that `ROSLURK_ZENOH_ROUTER` names as the router part of a `zenoh:` address, or `127.0.0.1:7447` when it is unset or empty, once before the listener joins, and SHALL hold one tranche per domain with a token, found by `router`, with one participant per zid, in every partial result and in the final one. If no router answers, then `scan` SHALL add no Zenoh tranche and raise no error. While `passive` is true, or when the variable names no router, `scan` SHALL ask no router; for a variable that names none it SHALL log one warning and keep `Zenoh` in `not_checked`. Example: the bench on domain 71 gives `zenoh:71:127.0.0.1:17447` with 5 processes, vendor `Zenoh 5` | F1102, S1102 | built, passing (2026-12-02); the variable read as an address, passing (F1102, 2026-12-02) |
| R1103 | **Not checked.** A scan that asked the router SHALL name `Zenoh routers on other hosts or ports` in `not_checked` in place of `Zenoh`; a `--passive` scan SHALL keep `Zenoh` | F1103 | built, passing (2026-12-02) |
| R1132 | **Long numbers.** `parse_address` SHALL read a domain or a router port by its value whatever its leading zeros, and SHALL raise its own `bad address` reason, never Python's digit limit, for a number out of range of any length. Example: 5000 zeros then `77` gives domain 77; 5000 zeros then `233` gives `domain must be a number from 0 to 232` | F1132 | built, passing (2026-12-02) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1100 | the Zenoh rows of the address table | `parse_address` of each; `zenoh_router` of each valid one | the addresses of the table; each invalid text raises `ValueError` with its text and the reason of Design (`zenoh:80:a,b`: `one router only`; `zenoh:80:robot-pc:0` and `...:65536`: the port reason; `zenoh:80:::1`: `too many ':' parts`); `("127.0.0.1", 7447)`, `("robot-pc", 7447)`, `("10.0.0.5", 7448)`; each other spelling of a router in the table (`zenoh:73:127.0.0.1:07447`, `zenoh:80:robot-pc:7447`, `zenoh:80:10.0.0.5:0007448`, ...) gives that router's one address | R1100 |
| F1101 | `Address("zenoh", 73, ())`, `Address("zenoh", 80, ("robot-pc",))`, `Address("zenoh", 80, ("10.0.0.5:7448",))` | `format_address`, then `parse_address` of the text | `zenoh:73`, `zenoh:80:robot-pc`, `zenoh:80:10.0.0.5:7448`; each parses back to its address | R1101 |
| F1102 | `scan.listen` and `scan.probe` replaced by stubs that yield nothing; `scan.router_look` replaced by a stub that records its router and returns raw graphs for domains 71 (two zids, one with `__Pid` 4242) and 80 (one zid, no PID); a DDS stub sighting on domain 71; `partial_every` 0 | `scan(0, on_partial=...)` with `environ` `{}`; with `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`; with `passive=True`; then with a `router_look` stub that returns `{}` | the router `127.0.0.1:7447`, then `127.0.0.1:17447`; the first partial result already holds `zenoh:71` (2 processes, `found_by` `["router"]`, vendor `Zenoh`) and `zenoh:80`; in the final result the `dds:71` row comes before `zenoh:71`; with the variable the rows read `zenoh:71:127.0.0.1:17447`; with `passive` the stub was not called and no Zenoh row; with `{}` no Zenoh row and no error; `scan_json` keeps schema 2. Then the variable `robot-pc`, `robot-pc:07448` and empty: the routers `robot-pc:7447`, `robot-pc:7448` and `127.0.0.1:7447`, the rows `zenoh:71:robot-pc`, `zenoh:71:robot-pc:7448`, `zenoh:71`. Then `robot-pc:abc`, `x","tcp/evil:1`, `[::1]:7447`, `h:99999` and `h:0`: no router asked, no Zenoh row, `Zenoh` in `not_checked`, one warning that names the variable | R1102 |
| F1132 | 5000 zeros then `77`; `zenoh:` and 5000 zeros then `80`; `zenoh:80:robot-pc:` and 5000 zeros then `7448`; then the same zeros before `233`, before `65536`, and alone as the port | `parse_address` of each | `Address("dds", 77, ())`, `Address("zenoh", 80, ())`, `Address("zenoh", 80, ("robot-pc:7448",))`; then `ValueError` with the domain reason, the port reason twice, each message starting `bad address '` | R1132 |
| F1103 | F1102's stubs | `scan(0)`; `scan(0, passive=True)` | `not_checked` is `Fast DDS Discovery Server`, `shared-memory-only systems`, `Zenoh routers on other hosts or ports`; with `passive` the third entry is `Zenoh` | R1103 |
| S1102 | the Zenoh bench on domain 71 (router on 17447, five rmw_zenoh processes); `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447` | run `roslurk scan --json --stream --seconds 4` as a child process and stamp each line; then the same with `--passive`; then stop the router and run it again | the first line holds `zenoh:71:127.0.0.1:17447` with 5 processes, each with this host and a PID, found by `router`; with `--passive` no Zenoh row; with no router no Zenoh row, exit code as for an empty scan, and the first line comes no later than with the router | R1102, R1117 |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C1102 | seconds `router_look` takes in S1102, with the router and without it | none recorded; S1102 fails when the first line comes more than 1 s later than with `--passive` | in the test's process, 64.5 to 80.2 ms with the router (open, token query, admin query and `ss`) and 0.2 to 0.3 ms without; the child's first line came after 0.18 to 0.23 s with the router, 0.06 s with `--passive` and 0.13 to 0.15 s with no router, so importing `zenoh` costs about 0.08 s (5 runs). On a loopback port that takes TCP connections and speaks no Zenoh (F1112, in process): 10.04 s with Zenoh's default open timeout, then 1.04 s with `transport/unicast/open_timeout` 1000, for a silent listener and for one that answers `HTTP/1.1 400`, three runs each | 2026-12-02 |

**Builder's rules for `zenoh` (scan)**

| Gap | Ruling | Cost if wrong |
|---|---|---|
| The brief does not say whether `--passive` asks the router | It does not: `--passive` means "only listen" (R134), and a query is a request | A passive scan misses Zenoh rows; the not-checked line says `Zenoh` |
| How tests keep off port 7447 | `tests/conftest.py` replaces `scan.router_look` with a stub that returns `{}` for every fast test; the slow tests' shell fixture sets `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`, and a slow test that calls `scan` in its own process passes an `environ` that holds it | One missed in-process slow call talks to 7447; the router is read-only to roslurk, so it changes nothing there |
| Two tranches of one domain, one DDS and one Zenoh | Both rows, DDS first | none: they are two systems |
| A router other than the default in the scan | Not scanned; `not_checked` names it | A robot's router on another host needs `--on zenoh:D:HOST` |

The real outputs above, from before `zenoh`, end with `not checked: ..., Zenoh`. The real output of the Zenoh bench
is under "The router look".

### Import boundaries

| Module | May import from roslurk |
|---|---|
| `address.py` | nothing |
| `scan.py` | `model`, `assemble`, `address`, `sources`; from `groundwork`, `host` and `spdp`. `feed` until `early-rows`, whose `probe` reads its observers itself (R1021). From `zenoh`, `zenoh_observer` inside `router_look` only, so a scan with `--passive` loads no Zenoh library |
| `spdp.py` | `address`, `model` |
| `host.py` | nothing |

### Risks

| Risk | Cost if it bites | Mitigation |
|---|---|---|
| A host has more than 20 interfaces, so a socket cannot join every one | A system on a skipped interface is not heard | Physical interfaces and `lo` join first. The listening line names the skipped ones |
| A probe runs on a domain where another roslurk process already watches | Two read-only participants on one domain | None needed: each is read-only and takes no participant index |
| `ss` output differs on another iproute2 version | The port-pair rule finds nothing | `port_holders` is one pure function with a test. The not-checked line covers a missing `ss` |
| `ip` is missing or prints another shape | An interface with two subnets keeps its name, and a peer on the second subnet shows processes but no topics | `parse_addresses` is one pure function with a test; `--on` with the address by hand still works |
| A second host behaves differently | Wrong host counts or missed processes | H104. The README says "tested on one host" |
| Two temporary ports of one process form a pair by chance | A probe on an empty domain, which finds nothing | A probe result with no participant adds no row |

## Code Style

- Pure functions (`parse_spdp`, `cover`, `tranches`, `port_holders`, `socket_rows`, `parse_address`, `format_address`)
  take values and return values. Only `listen`, `probe`, `scan` and the readers of `host.py` (`interface_names`,
  `physical_interfaces`, `read_addresses`, `read_socket_table`) touch the system.
- `parse_spdp` never raises: a broken or foreign datagram gives `None`.
- Text is built in `text.py` and JSON in `messages.py`, never in `scan.py`.
- Docstrings and comments state present facts about the code. They cite no spec, step or date.
- The shared quality bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md).

## Testing Strategy

- **Fast tests** (`pixi run test`) run with no network. They build announcements with the helper
  `spdp_datagram(prefix, properties, little_endian=True, inline_qos=False)` in `tests/test_scan.py`, which writes the
  layout above. Fixtures hold no recorded packet.
- **Command tests** in `tests/test_cli.py` replace `scan.listen`, `scan.probe`, `host.read_socket_table` and
  `host.physical_interfaces` with `monkeypatch`; F424 replaces `host.read_addresses`. F135 passes `--passive`, so it
  never reads the socket table or probes.
- **Slow tests** (`pixi run -e bench test-slow`) start the bench on domains 71 and 72. `tests/slow/test_scan.py` starts
  with `pytestmark = pytest.mark.slow`; without that line, `pixi run test` would run them. S101 passes `--passive`, so a
  probe cannot add `lo` to its address. The scan may observe any domain, since it is read-only, but tests assert on
  domains 71 to 73 only. No test starts a node on domain 0. A slow run leaves no bench process.
- **Owner checks** H101 and H104 run on the owner's real system. The b2 simulation used domain 77 on `lo` with 25 nodes
  and 48 topics on 2026-11-19.
- Test ids: F101 to F103, F130 to F135, F140, F141, F143, F144, S101, S102, C102, C103, H101, H104. From
  `networks`: F401 to F408, S401, S402; the owner checks H402 and H403 are in [SPEC-web.md](SPEC-web.md). From
  `early-rows`: F1020 to F1026, F1028, S1020, S1023, C1020. The ids 1001 to 1012 belong to `distros`. From `zenoh`:
  F1100 to F1103, F1132, S1102, C1102.
- A slow test runs with `ROS_DOMAIN_ID=71` unless it sets its own (`tests/conftest.py`), so the quick look of a
  scan that a test starts never joins domain 0. S1020 sets the bench domain.
- S401 and S402 need two bench additions: a node bound to `lo` with multicast off, and a Discovery Server with
  its clients. S402 uses port 11871, not the default 11811, so it never meets a server the owner runs.

## Boundaries

- **Always:** keep the listener passive: bind, join, read. Name every interface the listener could not join. Put every
  blind spot in `not_checked`. Keep `parse_address` the only address parser.
- **Ask first:** a new dependency for the listener or parser; a change to the `scan` JSON message; a new default
  listening time; probing off `lo` on any domain but the shell's (the quick look of R1022 probes the shell's domain on
  each physical interface, [ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md), proposed).
- **Never:** send a DDS packet from the listener; probe off the machine on a domain that is not the shell's; publish, subscribe to a user topic, call a
  service or set a parameter ([ADR-001](../docs/decisions/ADR-001-observe-only.md)); start a test node on domain 0;
  assert on a live domain other than 71 to 73; keep a real host name, user name or PID in a fixture.

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R101 | **Parse.** The function `parse_address` SHALL return the address of each valid text in the table of the address design, and SHALL raise `ValueError` for each invalid text, with a message that holds the text | F101, F102 | built, passing |
| R102 | **Format.** The function `format_address` SHALL print the full form, and `parse_address(format_address(a))` SHALL equal `a` | F103 | built, passing |
| R124 | **Parse.** The function `parse_spdp(datagram: bytes)` SHALL return the `RawParticipant` that an SPDP announcement names: its GUID is the 12-byte prefix plus `000001c1`, and its properties are the pairs of the property list, sorted by key. If the datagram is not an announcement, or is cut short, then `parse_spdp` SHALL return `None` and SHALL NOT raise | F130, F131 | built, passing |
| R125 | **Cover.** The function `cover(reach, physical)` SHALL return the fewest interfaces that reach every participant, by the cover rule, sorted by name | F132 | built, passing |
| R126 | **Group.** The function `tranches(sightings, physical)` SHALL return one `Tranche` per domain, sorted by domain. Each tranche SHALL hold one `assemble.participant` per distinct GUID, sorted by id, and the address of the address rule | F133 | built, passing |
| R127 | **Listen.** The function `listen(seconds, joined)` SHALL bind one UDP socket per domain 0 to 232 on the SPDP multicast port, join the group on every interface it can, and yield one `Sighting` for each distinct domain, GUID and arrival interface. It SHALL send no packet | S101 | built, passing; owner check H104 open |
| R128 | **Scan.** The function `scan(seconds, on_start=None, on_first=None)` SHALL call `on_start(interfaces, skipped, probed)` once, after the sockets are joined and before it listens. It SHALL then run `listen`, call `on_first(domain, interface, seconds_since_start)` at the first multicast sighting of each domain, and return the `ScanResult` | S101, F135 | built, passing |
| R129 | **Scan text.** The function `scan_text(result, verbose)` SHALL print the table of the scan text design and the not-checked line. Where `verbose` is true, it SHALL print one line per participant under each row | F134 | built, passing |
| R130 | **Command.** When the user runs `roslurk scan`, the command SHALL print the listening line from `on_start` and one `heard` line per `on_first` call on standard error, then the scan text, or with `--json` the scan message. If the scan finds no tranche, then the command SHALL print only the not-checked line, or with `--json` the scan message with no tranche, and return 1 | F135 | built, passing |
| R131 | **Socket table.** The sorted keys of `port_holders(ss_text: str)` SHALL be the domains for which some PID holds a port pair, read from the text that `ss -H -ulnp` prints. A PID that holds only one port of a pair SHALL NOT count | F140 | built, passing |
| R132 | **Probe.** The function `probe(domains, seconds)` SHALL start one `DdsObserver` per domain with `interface_config(["lo"])`, all at once, wait `seconds`, stop them, and return one `Sighting` with interface `lo` and `found_by` `"probe"` for each participant of each last raw graph | S102 | built, passing; owner check H101 open. Changed by R1021 (`early-rows`): `probe` takes addresses and yields each sighting when it first sees it |
| R133 | **Address with probes.** The function `tranches` SHALL add `lo` to the interfaces of a domain when one of its participants has no multicast sighting, and SHALL keep the interfaces sorted by name. A domain found only by probe has the interfaces `("lo",)` | F141 | built, passing; owner check H101 open. Superseded by R401 in `networks` ([ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md)): the rule then holds inside each reach group |
| R134 | **Scan with probes.** While `passive` is false, `scan` SHALL read the socket table once at the start, probe every domain of R131 for the whole listening time, and list those domains in `probed`. Where `--passive` is given, `scan` SHALL NOT read the socket table and SHALL NOT probe. If `read_socket_table` returns `None`, then `scan` SHALL probe nothing and append `"local sockets (ss not found)"` to `not_checked` | F143, F144, S102 | built, passing; owner check H101 open. Changed by R1022 (`early-rows`, [ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md)): with no socket table the scan probes no local domain by its port pairs, and still runs the quick look |

| R401 | **Reach groups.** The function `tranches(sightings, physical)` SHALL return one `Tranche` per reach group of each domain, by the rule of Networks, sorted by domain and then by address text | F401, F402, S401; H402 | built, passing (F401, F402, S401) 2026-11-22; H402 open |
| R402 | **Port holders.** The function `port_holders(ss_text)` SHALL map each domain to the processes that hold one of its port pairs, sorted by pid; its sorted keys are the domains of R131 | F403 | built, passing (F403) 2026-11-22 |
| R403 | **Unread.** While `passive` is false, `scan` SHALL list in `unread` each probed domain that has no tranche, with its port holders | F404, S402; H403 | built, passing (F404, S402) 2026-11-22; H403 open |
| R404 | **Discovery servers.** The function `discovery_servers(ss_text, environ)` SHALL return one `Server` per PID of the socket table whose name starts with `fast-discovery-`, with its ports below 32768, and one per non-empty entry of `ROS_DISCOVERY_SERVER`, with `:11811` added where the entry has no port. `scan` SHALL put them in `servers` | F405, S402; H403 | built, passing (F405, S402) 2026-11-22; H403 open |
| R405 | **Drops.** `scan` SHALL drop every multicast or probe sighting whose `__Pid` is in `drop_pids` and whose `__Hostname` is this host's. The command SHALL take `--drop-pid PID`, repeatable and hidden from `--help` | F406 | built, passing (F406) 2026-11-22 |
| R406 | **Text and JSON.** `scan_text` SHALL print one `unread:` line per unread domain and one `discovery server:` line per server, after the table and before the `not checked:` line, in the forms of Networks. The scan message SHALL carry `unread` and `servers` after `tranches` | F407 | built, passing (F407) 2026-11-22 |
| R435 | **Address entry.** An interface entry SHALL be an interface name or an IPv4 address. `interface_config` SHALL write `<NetworkInterface address="A"/>` for an IPv4 entry and `name="N"` for any other, and `dds_config` SHALL raise `CliError` naming an IPv4 entry that no interface of this host holds, with this host's addresses | F101, F424 | built, passing (F101, F424, 2026-11-23) |
| R436 | **Arrival entry.** If the arrival interface of an SPDP packet holds two or more IPv4 addresses and one of their subnets holds the sender, then `listen` SHALL name the arrival by that address; otherwise by the interface name. `scan` SHALL count each address of a physical interface as physical | F423, F425, H404 | built, passing (F423, F425, 2026-11-23); H404 open |
| R437 | **Host addresses.** `parse_addresses` SHALL read the IPv4 addresses of `ip -o -4 addr show` text by interface, in order, and `read_addresses` SHALL return `{}` when `ip` cannot run | F422 | built, passing (F422, 2026-11-23) |
| R407 | **Fixture.** `python tools/write_fixtures.py DIR` SHALL write the scan message of `fixture_result()` to `DIR/scan_networks.json`, and `pixi run goldens` SHALL leave `tests/fixtures/scan_networks.json` unchanged | F408 | built, passing (F408) 2026-11-22 |

Changed by `early-rows` (Early rows above): R128's `on_start` gets a fourth argument (R1022); the stubs of
`scan.probe` in F144, F404 and F406 take a third argument, `stopped` (R1028); R406's scan message
gets two keys and schema 2 (R1025); R963's cap counts multicast and probe sightings in the order they come (R1021).

R127 and R128 name the built signatures; the `find-and-look` spec wrote `listen(seconds)` and
`scan(seconds, on_start=None, on_first=None)`, before R134 added `passive` and the builder added `joined`.

Tests:

| ID | Setup | Action | Expected | Requirement |
|---|---|---|---|---|
| F101 | each valid text of the address table | `parse_address` | the address of the table | R101 |
| F102 | each invalid DDS text of the address table | `parse_address` | `ValueError`; the message holds the text. Until `zenoh` it also checked that `zenoh:73` holds "not supported yet"; from `zenoh` `zenoh:73` is valid (F1100) | R101 |
| F103 | `Address("dds", 77, ())` and `Address("dds", 77, ("lo", "eno1"))` | `format_address`, then `parse_address` | `dds:77` and `dds:77:lo,eno1`; the round trip gives the same address | R102 |
| F130 | a datagram with prefix `0110` plus 10 bytes and properties `__ProcessName=listener`, `__Pid=4243`, `__Hostname=robot` | `parse_spdp`, then `assemble.participant` | GUID is the prefix plus `000001c1`; vendor `Cyclone DDS`, pid 4243, host `robot`, process name `listener` | R124 |
| F131 | the same datagram big-endian; with inline QoS; `b"hello"`; a valid RTPS header with a non-SPDP DATA submessage; the F130 datagram cut at every length from 0 to its full length minus 1 | `parse_spdp` | the first two equal F130's result; the others return `None`; no call raises | R124 |
| F132 | `{eno1: {A, B}, lo: {A}, docker0: {A}}` with physical `{eno1}`; `{docker0: {A}, eno1: {A}}` with physical `{eno1}`; `{eno1: {A}, wlan0: {B}}` with physical `{eno1, wlan0}`; `{docker0: {A}, br-x: {A}}` with no physical interface | `cover` | `("eno1",)`; `("eno1",)`; `("eno1", "wlan0")`; `("br-x",)` | R125 |
| F133 | multicast sightings: A on `eno1` and `lo`, B on `eno1`, both domain 71; C on `eno1`, domain 0 | `tranches(sightings, frozenset({"eno1"}))` | two tranches, domain 0 first; the second has address `dds:71:eno1`, 2 participants sorted by id, `found_by` `("multicast",)` | R126 |
| F134 | a `ScanResult` with the two tranches of F133, one Fast DDS and two Cyclone participants | `scan_text(result, False)`; `scan_text(result, True)`; the scan JSON | a header row and 2 rows; a `VENDORS` cell `Cyclone DDS 1, Fast DDS 1`; the last line starts with `not checked: Fast DDS Discovery Server`; verbose adds 3 lines that start with two spaces; the JSON has `type` `scan` and 2 tranches | R129 |
| F135 | `scan.listen` replaced by a function that yields nothing; then by one that yields the F133 sightings and reports 2 joined interfaces | `main(["scan", "--seconds", "0", "--passive"])` | first: return 1 and standard output is the not-checked line only, and with `--json` a scan message with no tranche; second: return 0, a row `dds:71:eno1`, a `roslurk: listening 0 s on 233 domains` line and a `roslurk: heard dds:71` line on standard error | R128, R130 |
| F140 | an `ss` text with: `talker` pid 11 on ports 25162 and 25163; `listener` pid 12 on 25150, 25160 and 25161; pid 13 on 41641 only; pid 14 on 31920 and pid 15 on 31921; a line for port 7410 with no `users:` part; pid 16 on ports 5353 and 5354 | the sorted keys of `port_holders` | `(71,)`; with the `listener` line removed, still `(71,)`; with both lines removed, `()` | R131 |
| F141 | domain 72: A and B by probe only. Domain 71: A by multicast on `eno1`, B by probe only, A also by probe | `tranches` | `dds:72:lo` with `found_by` `("probe",)`; `dds:71:eno1,lo` with `found_by` `("multicast", "probe")` and 2 participants | R133. Removed 2026-11-22: F402 checks the same sightings by the rule of R401 |
| F143 | `scan.listen` yields nothing; `scan.probe` and `host.read_socket_table` raise if called | `main(["scan", "--seconds", "0", "--passive"])` | return 1; neither function was called | R134 |
| F144 | `scan.listen` yields nothing; `host.read_socket_table` returns `None`; `scan.probe` raises if called. Then `read_socket_table` returns the F140 text and `probe` returns no sighting | `main(["scan", "--seconds", "0", "--json"])` | first: `not_checked` ends with `local sockets (ss not found)` and `probed` is empty; second: `probed` is `[71]`, `not_checked` has 3 entries, and the listening line ends with `; probing local domains 71 on lo` | R134. Changed 2026-11-30 (R1022): in the first case `probe` no longer raises if called; it records its targets, which are the quick look's alone, `dds:0:eno1` and `dds:0:lo` with `eno1` the one physical interface |
| `test_scan_drops_its_own_probe_participants` | `listen` replaced by one that yields a multicast sighting on domain 72 whose `__Pid` and `__Hostname` are this process's | `scan(0, on_first=..., passive=True)` | no tranche; `on_first` is not called | R128 (scan design, item 5) |
| S101 | the bench on domain 71: a Fast DDS talker and a Cyclone listener | run `roslurk scan --seconds 10 --passive --json` as a child process | a tranche with domain 71, 2 participants, both vendors, exactly 1 interface, `multicast` in `found_by` | R127, R128 |
| S102 | the bench on domain 72, both nodes started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | run `roslurk scan --seconds 6 --passive --json`, then `roslurk scan --seconds 6 --json` | the first has no tranche with domain 72; the second has one with address `dds:72:lo`, `found_by` `["probe"]`, 2 participants; `probed` holds 72 | R132, R134 |
| C102 | the bench on domain 71, running 5 s before the listen | read `listen(12)` and time the first sighting of each vendor | record both numbers; no threshold | [ADR-036](../docs/decisions/ADR-036-scan-probes-local-domains.md) |
| C103 | the bench of S102 | time `roslurk scan --seconds 6 --json` as a child process | record the wall time; no threshold | [ADR-036](../docs/decisions/ADR-036-scan-probes-local-domains.md) |
| H101 | the b2 simulation runs | `pixi run roslurk scan -v > /tmp/roslurk-h101.txt 2>&1` | a row for b2's domain whose address ends in `:lo`, found by `probe`, with about 10 processes | R132 to R134 |
| H104 | optional: a second machine on the same network runs a ROS node | `pixi run roslurk scan -v > /tmp/roslurk-h104.txt 2>&1` | a row with 2 hosts, or a row for the other machine's domain | R127 |
| F401 | the five cases of the reach-group table of Networks, each on domain 70, with physical `{eno1}` | `tranches` | the tranches of the table, in its order, each with its participants sorted by id | R401 |
| F402 | F141's sightings | `tranches` | `dds:71:eno1` with A and `found_by` `("multicast", "probe")`; `dds:71:lo` with B and `found_by` `("probe",)`; `dds:72:lo` with A and B; in this order | R401 |
| F403 | F140's `ss` text | `port_holders`; its sorted keys | `{71: (Holder(11, "talker"), Holder(12, "listener"))}`; `(71,)` | R402 |
| F404 | `scan.listen` yields nothing; `read_socket_table` returns F140's text plus a `talker` pid 17 on ports 25910 and 25911 (domain 74); `probe` returns one sighting on 71 | `main(["scan", "--seconds", "0", "--json"])` | `probed` `[71, 74]`; one tranche, `dds:71:lo`; `unread` `[{"domain":74,"processes":[{"pid":17,"process_name":"talker"}]}]` | R403 |
| F405 | an `ss` text with `fast-discovery-` pid 20 on ports 11811, 7411 and 59956, and `talker` pid 21; environments `{}`, `{"ROS_DISCOVERY_SERVER": "127.0.0.1:11811"}`, `{"ROS_DISCOVERY_SERVER": ";10.0.0.5;host:14520"}` | `discovery_servers(text, env)`; then `discovery_servers(None, env)` | one socket-table server, pid 20, ports `(7411, 11811)`, then the environment ones: none; `127.0.0.1:11811`; `10.0.0.5:11811` and `host:14520`. With `None`, the environment ones only | R404 |
| F406 | `listen` yields a multicast sighting on 72 and `probe` a probe sighting on 71, both with `__Pid` 4242 and this host's `__Hostname`, and a multicast sighting on 71 of pid 4243; `read_socket_table` returns a text that holds domain 71 | `scan(0, on_first=..., drop_pids=(4242,))`; then `main(["scan", "--seconds", "0", "--drop-pid", "4242", "--json"])`; then `main(["scan", "--help"])` | one tranche, on 71, with pid 4243 only; `on_first` not called for 72; the same through `main`; `--help` does not name `--drop-pid` | R405 |
| F407 | `fixture_result()` | `scan_text(result, False)`; `scan_json(result)`; then the same result with no tranche | the 3 rows, then `unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing`, the two `discovery server:` lines of Networks, the `not checked:` line; the JSON keys in the order of Networks; with no tranche, the three lines and the `not checked:` line only | R406. Changed 2026-11-30 (R1025): the keys end with `quick` and `done` |
| F422 | the `ip -o -4 addr show` text of the owner's laptop: `lo`, `enp7s0` with two addresses, `wlp0s20f3`, `veth1@if8`; the empty text; a line of garbage and an `inet6` line | `parse_addresses` | four interfaces in that order, `enp7s0` with `192.168.112.100/24` then `192.168.123.222/24`; `{}` twice | R437 |
| F423 | F422's addresses | `arrival_entry` for the rows of the arrival table, plus an interface `ip` does not list and a sender that is no address | the entries of the table; the name twice | R436 |
| F424 | F422's addresses as this host's | `dds_config(("192.168.123.222", "lo"), {})`; `dds_config(("192.168.9.9",), {})` | `address="192.168.123.222"` then `name="lo"`; `CliError` `no address 192.168.9.9 on this host; it has 10.36.21.9, 127.0.0.1, ...` | R435 |
| F425 | domain 0: one process heard on `192.168.123.222`, one on `192.168.112.100`, both addresses physical; then one process heard on `192.168.123.222` and on `docker0` | `tranches` | two rows `dds:0:192.168.112.100` and `dds:0:192.168.123.222`; one row `dds:0:192.168.123.222` | R436 |
| H404 | the owner's laptop on the Unitree B2's wire, `enp7s0` with two subnets | `roslurk scan`; open the row in `serve` | the row reads `dds:0:192.168.123.222`; the graph shows the robot's topics | R436 |
| F408 | `tests/fixtures/scan_networks.json` | `scan_json(fixture_result())` plus a newline | equal, byte for byte | R407 |
| S401 | domain 72: a Cyclone `listener` bound to `lo` with multicast off, as b2 binds it, and a Cyclone `talker` with the default config | `roslurk scan --seconds 8 --json` as a child process | two tranches on domain 72: one with interfaces `["lo"]` and `found_by` `["probe"]` holding the listener; one whose interfaces do not hold `lo`, holding the talker | R401 |
| S402 | domain 73: `fastdds discovery -i 0 -l 127.0.0.1 -p 11871`, and a Fast DDS talker and listener with `ROS_DISCOVERY_SERVER=127.0.0.1:11871` | `roslurk scan --seconds 6 --json` as a child process with the same `ROS_DISCOVERY_SERVER` | no tranche on 73; `unread` holds 73 with 2 processes; `servers` holds one socket-table server whose ports include 11871, and the environment server `127.0.0.1:11871`. No server or client is left | R403, R404 |

C102 waits 5 s after the bench starts, then listens. Without the wait both vendors read 0.0 s, because the startup
burst sat in the socket queues. So the number shows a running system, not a fresh start. H101 and H104 replace 77 with
the domain that H101 prints if it differs. H104 may be skipped.

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C102 | seconds until the first sighting of Fast DDS, and of Cyclone, on the bench (bench up 5 s before the listen) | none | Fast DDS 1.5 to 1.6, Cyclone DDS 3.1 (four runs) | 2026-11-21 |
| C103 | wall seconds of `scan --seconds 6` with one probe | none | 6.2 to 6.5 (two runs) | 2026-11-21 |

The dates are those of the `find-and-look` step commits.

Verification:

| Command | Expected | Result, `find-and-look` step 6 | Result, 2026-11-21 re-run |
|---|---|---|---|
| `pixi run roslurk scan --seconds 3 --passive; echo $?` | a table or only the not-checked line; `0` or `1` | only the not-checked line; `1` | only the not-checked line; `1` (15 interfaces joined) |

## Out of Scope (Deferred)

- Zenoh rows and `zenoh:` addresses: built in `zenoh` (R1100 to R1103). Still out: routers on other
  hosts or ports in the scan, scouting for routers, two routers in one address, TLS or QUIC endpoints, IPv6 router
  literals ([ADR-144](../docs/decisions/ADR-144-zenoh-address-names-one-router.md),
  [ADR-150](../docs/decisions/ADR-150-the-scan-asks-the-local-router.md)).
- Reading a system behind a Fast DDS Discovery Server (the use-case sketch had `--server HOST:PORT`): it needs a
  Fast DDS super-client. Parked. `networks` names the server and the unread domains only (R403, R404).
- Scan in the browser: the systems list of `networks` ([SPEC-web.md](SPEC-web.md), R417 to R420).
- Node and topic counts per row: they need roslurk to join each tranche for about 3 s, so a `--deep` flag or a second
  pass. Out of the `find-and-look` scope; parked.
- Shared-memory-only systems: no plan; they stay in `not_checked`.
- User names per row (U43): not built; parked.
- `roslurk scan -v ADDR` to list the processes of one row only (a use-case sketch): not built; parked.

## Open Questions

| Question | State | Fallback |
|---|---|---|
| Does the scan see a second host? | Open. H104, only if the owner has one | The README says "tested on one host" |
| Does the scan work on a host with more than 20 interfaces? | Answered by design: joins that fail are skipped and named. Untested on such a host | The listening line names the skipped interfaces |
| Is `ss` present on every target machine? | Answered by design | The scan skips the socket table and adds "local sockets (ss not found)" to `not_checked` |
| How long until each vendor is first heard on this machine today? | Answered by C102 | The default of 10 s stays |
| Does `ss` name the process of another user's socket? | Assumed no, unless it runs as root. Not checked | The README lists local systems of another user as unheard |

Answered for `networks` on 2026-11-22:

- Scan behaviour under Fast DDS Discovery Server: name the server and the unread domains, read neither (R403,
  R404, [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md)).
- Default interface picks: the page's address form checks the physical interfaces and `lo` at the start (the
  builder's ruling, Q13 of [SPEC-web.md](SPEC-web.md)). A scan row keeps the interfaces of its address.
- Two systems with the same domain ID on two networks: one row per reach group (R401,
  [ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md)). One process opens one of them at a time
  ([ADR-059](../docs/decisions/ADR-059-address-in-the-url.md)).

## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md) Observe only
- [ADR-012](../docs/decisions/ADR-012-no-participant-index.md) The observer takes no participant index
- [ADR-013](../docs/decisions/ADR-013-loopback-systems.md) Systems bound to `lo` are read by an observer bound to `lo` with a `localhost` peer
- [ADR-026](../docs/decisions/ADR-026-address-option.md) One option `--on ADDR`; a bare number is a domain
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md) No saved context
- [ADR-028](../docs/decisions/ADR-028-exit-codes.md) Exit codes 0, 1, 2
- [ADR-029](../docs/decisions/ADR-029-ascii-output.md) All program text is ASCII
- [ADR-035](../docs/decisions/ADR-035-tranche.md) A tranche; one row per domain with the vendor as a column
- [ADR-036](../docs/decisions/ADR-036-scan-probes-local-domains.md) Probe local domains by default; `--passive`; 10 s
- [ADR-037](../docs/decisions/ADR-037-row-address-fewest-interfaces.md) A row's address names the fewest interfaces, physical first
- [ADR-038](../docs/decisions/ADR-038-local-systems-by-port-pairs.md) Local systems by `ss -H -ulnp` and the port-pair rule
- [ADR-039](../docs/decisions/ADR-039-scan-uses-stdlib-sockets.md) Plain standard-library sockets
- [ADR-040](../docs/decisions/ADR-040-scan-json-without-arrival.md) No arrival interface and no time per participant in the JSON
- [ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md) One row per reach group (`networks`)
- [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md) Name a Discovery Server and the unread local domains; read neither (`networks`)
- [ADR-068](../docs/decisions/ADR-068-address-names-an-ipv4-address.md) An entry may be one IPv4 address; the scan names it on an interface with two subnets (`networks`)
- [ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) The scan reports its result so far; `done`; `--stream` (`early-rows`, proposed)
- [ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md) The quick look at the shell's domain on `lo` and each physical interface (`early-rows`, proposed)
- [ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md) `zenoh` leaves the Parked list (`zenoh`)
- [ADR-144](../docs/decisions/ADR-144-zenoh-address-names-one-router.md) A `zenoh:` address names one domain behind one router (`zenoh`, proposed)
- [ADR-150](../docs/decisions/ADR-150-the-scan-asks-the-local-router.md) The scan asks the router at `127.0.0.1:7447` (`zenoh`, proposed)
