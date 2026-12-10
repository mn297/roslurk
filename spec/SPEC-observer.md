# Spec: roslurk observer

The `observer` module reads one graph source and hands raw graphs (what it saw at one moment, in DDS terms,
[SPEC-snapshot.md](SPEC-snapshot.md)) to the snapshot module. Three observers implement one `Observer` protocol:

- `DdsObserver` joins one DDS domain as a read-only Cyclone DDS participant. It creates no writer.
- `ZenohObserver` reads an rmw_zenoh system through one `eclipse-zenoh` client session on its router: liveliness
  tokens give the graph; the router's admin space and this host's TCP socket table give the processes.
- `FakeObserver` replays a scenario file with no ROS.

All three serve *taps*: one best-effort reader per topic that `roslurk serve` asks for, which keeps each message's
bytes and counts its rate (ADR-052, ADR-147).

## Objective

See a running ROS 2 system without a sourced ROS install and without disturbing it. The observer is the only part of
roslurk that reads the network for the graph. It reads every DDS vendor on a domain and rmw_zenoh, follows arrivals
and departures, and never shows up as a node.

Done when every row of Requirements passes; the core checks are S1 and S1111 (no new node), S2 and S1106 (a full
graph), S8 (a frozen Fast DDS node comes back with its name) and S301 (a tap adds no node).

## Tech Stack

| Part | Version | Note |
|---|---|---|
| Python | `3.12.*` | |
| `cyclonedds` (Cyclone DDS binding) | `>=11.1,<12` | No rclpy (ADR-006) |
| `eclipse-zenoh` (Zenoh binding) | `>=1.10,<2` | ADR-154 |
| pixi env `bench` (and `bench-humble`, `-kilted`, `-lyrical`, `-rolling`) | `robostack-jazzy` | Slow tests. Fast DDS 2.14.7, Cyclone 0.10.5, rmw_zenoh 0.2.11 on Zenoh 1.9.0 |

## Commands

| Command | What it does |
|---|---|
| `env -u CYCLONEDDS_URI pixi run -e bench test-slow` | Every slow test, the `distro` tests on Jazzy included (Open Questions) |
| `pixi run test-distro DISTRO` | The `distro` tests on one distribution; `pixi run bench-iron-image` builds Iron's image |
| `pixi run -e bench python -m tests.slow.bench up --domain 71 [--zenoh]` | Starts the bench until Ctrl-C or SIGTERM |
| `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp\|action_tutorials_cpp)"` | Bench nodes left after a slow run; expect `0` |
| `grep -rnE "import (rclpy\|rosidl\|rcl_)" src/` | Expect no line |

## Project Structure

In `src/roslurk/`: `observer.py` (protocols, tap types and constants); `dds_observer.py`, `dds_taps.py`,
`dds_readers.py`, `dds_calls.py`, `xtypes_msg.py`, `dds_config.py` (the DDS observer); `zenoh_observer.py`;
`fake_observer.py`; `calls.py`;
`sources.py`; `rates.py`; `programs.py`; and the parts of `stale.py` and `host.py` named below. In `tests/`:
`slow/bench.py` starts real nodes; `slow/test_distros.py` holds `FACTS`, what differs per distribution;
`slow/humble_process.py` sends 24-byte Gids; `slow/writers.py` is a plain Cyclone writer;
`fixtures/discovery_info_humble.cdr` and `fixtures/zenoh_tokens.txt` (the Zenoh bench's 64 keys, fixed zids, from
`tools/write_fixtures.py --zenoh-keys`).

## Design

### Terms

| Term | Meaning |
|---|---|
| alive set | The participants and endpoints DDS discovery reports alive |
| node claim | A node name a participant announces, with the ids of its endpoints |
| `ros_discovery_info` | The DDS topic where each ROS 2 DDS process maps its participant to its node names |
| Gid | The id in a `ros_discovery_info` message: a 16-byte GUID, on Humble followed by 8 zero bytes |
| wanted set | ROS topic name to `TapSpec(ros_type, selected=False)`; nothing reads `selected` yet |
| RIHS01 hash | REP 2011 type hash: `RIHS01_` and 64 lowercase hex digits |
| zid | A Zenoh session id, hex with leading zeros cut; one per rmw_zenoh process |
| token key | `@ros2_lv/DOMAIN/ZID/NODE_ID/ENTITY_ID/KIND/ENCLAVE/NAMESPACE/NODE_NAME`, plus `/NAME/TYPE/TYPE_HASH/QOS` for an endpoint; `/` in a field is `%` |
| program words | `argv[0]`, plus `argv[1]` when `argv[0]`'s last path part starts with `python` and `argv[1]` not with `-` |

### Facts the design relies on

DDS (`cyclonedds` 11.1.0; Fast DDS; six distributions, ADR-110):

- `ReadCondition(reader, InstanceState.Alive | SampleState.Any | ViewState.Any)` with `read(N, condition)` gives the alive set.
- The `ros_discovery_info` reader returns an `InvalidSample` with no data when a writer leaves or its lease ends.
- Fast DDS does not resend its `ros_discovery_info` sample after DDS drops and hears it again; Cyclone does (ADR-011).
- The 16-byte Gids equal the endpoints' GUIDs. Humble sends 24 (GUID, 8 zero bytes) under the same type name, which Cyclone passes whole to the 16-byte type.
- `str(policy)` reads `Policy.Reliability.Reliable(...)`, `Policy.Durability.Volatile`: the library mixes classes and instances.
- Cyclone holds one config per domain id in a process (ADR-059) and takes ports and wire id from `ExternalDomainId` (ADR-122).
- Bound to an interface name, Cyclone announces only its first IPv4 address: a peer on its second subnet shows no endpoints (ADR-068).
- `lo` has no multicast: a `lo`-bound system is found only by pings to its participant-index ports, which Cyclone's defaults stop (ADR-013, ADR-041). A taken index fills a slot of the system (ADR-012).
- Cyclone checks each message against the reader type's layout before Python and drops a misfit (`deserialization ... failed`); no field fits all. It also sets the byte-order flag to the host's.
- When reader and writer both announce an XTypes type, Cyclone matches after fetching and checking the writer's; else by names.
- A type fetch (`DCPSTypeLookupRequest`) changes nothing in the writer and took 2.0 s on Lyrical Fast DDS.
- Cyclone announces host, PID and `__ProcessName` (from `argv[0]`); Fast DDS no process name, and on Humble no host or PID.
- Writers put `typehash=RIHS01_...;` in USER_DATA from Iron. XTypes types are announced by Fast DDS from Kilted, Cyclone from Lyrical.
- A host-only system uses `ROS_LOCALHOST_ONLY=1` on Humble, `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` later. A `lo`-bound observer misses its Cyclone DDS 11 nodes (Lyrical, Rolling).

rmw_zenoh (0.2.11 bench, 0.2.13 owner's stack, Jazzy) and Zenoh:

- Kinds: `NN` node, `MP` publisher, `MS` subscription, `SS` server, `SC` client. A service is one token whose type lacks `_Request_`; an action is three `SS` and two `MP` tokens under `/NAME/_action/`.
- QoS field `REL:DUR:HISTORY,DEPTH:...`; empty is reliable, volatile, depth 10. Reliability 1 reliable, 2 best_effort; durability 1 transient_local, 2 volatile; 0, 3, 4 default, unknown, best available.
- rmw_zenoh has no incompatible QoS.
- A sample's key is `DOMAIN/NAME/DDS_TYPE/TYPE_HASH`; its payload is CDR with the 4-byte header. A plain subscriber declares no token.
- The router's record `@/ZID/router` lists `sessions` with `peer` (zid), `whatami`, `links` of `dst` (the peer's socket) and `src`. The owner's router writes `tcp/[::ffff:127.0.0.1]:P`.
- The owner's root-owned router refuses a client with shared memory on (`Unexpected SHM acknowledgement`).
- With no router, `zenoh.open` with `connect/timeout_ms=0` raises `ZError` in under 10 ms. A port that speaks no Zenoh holds it for `transport/unicast/open_timeout` (default 10 s).
- When the router stops, every token gets `DELETE`; about 1 s after it returns the tokens and the session's subscribers come back.
- Zenoh refuses a key with an empty chunk. `RingChannel(n)` keeps the newest `n`.

Linux: `/proc/PID/exe` is closed to other users and missing for a zombie; `cmdline` is open to all; `comm` is cut to
15 bytes and names a `#!` script by the script. `ss -H -tnp` names a socket's process only to its owner.

### Observer interface

`Observer` has `source: Source`, `start(on_change: Callable[[RawGraph], None])` and `stop()`. It calls `on_change` from
its own thread for each raw graph that differs from the last delivered one (empty before the first), and never
reports itself. Callers: the server (via `call_soon_threadsafe`); `cli.observe` uses
`feed.watch_for`; `scan.probe` uses `feed.watch_all` (R1021 of [SPEC-scan.md](SPEC-scan.md)) and, for Zenoh,
`router_graphs` (R1112). `assemble(raw, source, seq)` and `feed.SnapshotFeed` (R606 of
[SPEC-snapshot.md](SPEC-snapshot.md)) make snapshots.

### Sources

`sources.open_observer(address, environ, instance=None)` builds every observer of an address and starts nothing:

- `dds`: `DdsObserver(domain, dds_config(interfaces, environ), interfaces)`; with an `instance` (only the scan's
  probes), `external_domain(config, domain)` and that instance (R1027). `ValueError` for an interface or IPv4 address
  this host lacks, or an `instance` with no interface.
- `zenoh`: `ZenohObserver(domain, zenoh_router(address))` (R1109).
- `demo`, `demo-amr`: `FakeObserver` on `roslurk/demo/turtlesim.json` or `amr.json` (R1073 of
  [SPEC-cli.md](SPEC-cli.md)).

A snapshot file needs no `cyclonedds` or `zenoh` (R607 of [SPEC-cli.md](SPEC-cli.md)). `dds_config` gives `pick_config` with no interface, else `interface_config` (R105 of
[SPEC-cli.md](SPEC-cli.md)). `exclusive_key(address)` is what two observers of one process must not share: the DDS
domain, the Zenoh address's full text (ADR-151), or the demo word. The hub registry asks it (R412 of
[SPEC-web.md](SPEC-web.md)).

### `DdsObserver(domain, config=None, interfaces=(), instance=None)`

`address` is `Address("dds", domain, interfaces)`, `source` `Source("dds", domain)`, `guid` its participant GUID once
started. With `instance` (R1027), `start` creates `Domain(instance, config)` and `DomainParticipant(instance)`;
`config` names `domain` as `ExternalDomainId` (`external_domain`; `ValueError` with no `<Discovery>`).

`start` creates (R9): `Domain(id, config)` before the participant when a config is given; one `DomainParticipant`; one
`BuiltinDataReader` each for `BuiltinTopicDcpsParticipant`, `...Publication`, `...Subscription` with a
`ReadCondition` `alive`; a `ros_discovery_info` reader by `name_matched_reader`, `Reliable(1_000_000_000)`,
`TransientLocal`, `KeepAll`; a daemon thread `dds-observer`. `stop` joins it, drops the tap readers, then the rest.

Each tick, `TICK_SECONDS` = 0.2 s (ADR-010):

1. `take(N=1000)` on `ros_discovery_info`; skip `InvalidSample`; `keep_claim` keeps the newest per `sample.gid.data`
   and moves it to the newest place.
2. `read(N=20000, condition=alive)` on the three builtin readers.
3. Keep claims of participants that left or are not yet seen (ADR-011); `prune_claims` drops the oldest of those
   beyond `CLAIMS_MAX` = 4096 (R964, ADR-109).
4. `claims_of(claims, alive)` gives a `RawNodeClaim` per node of an alive participant, `endpoint_guids` its reader and
   writer Gids. Keep endpoints of non-alive participants. Skip the own GUID and its endpoints. `model.raw_graph`
   sorts.
5. Deliver when changed. A tick that raises logs `observer tick failed` (`roslurk.dds_observer`).

Builtin samples: `sample.key.bytes` is the GUID. A participant's `Policy.Property` items become sorted
`properties`, minus keys starting `roslurk.` (`_properties`, R1133). `_qos(qos, direction)` matches `str(policy)`
prefixes `Policy.Reliability.Reliable`/`BestEffort` and `Policy.Durability.TransientLocal` (before `Transient`),
`Persistent`, `Volatile`. Missing reliability: `best_effort` for a reader, `reliable` for a writer; missing durability:
`volatile`.

The code declares `Gid` (`data: array[uint8, 16]`), `NodeEntitiesInfo` (`node_namespace`, `node_name` as
`bounded_str[256]`, `reader_gid_seq`, `writer_gid_seq`) and `ParticipantEntitiesInfo` (`gid`,
`node_entities_info_seq`), typenames `rmw_dds_common::msg::dds_::NAME_`. `ParticipantEntitiesInfo.deserialize` (R609,
ADR-093): when `data` (4-byte CDR header first) has 32 bytes or more and bytes 20 to 27 are zero, the Gids have 24
bytes; it decodes with private 24-byte types and cuts each Gid to 16. Else bytes 20 to 23 are the node count.

`name_matched_reader(participant, topic, qos)` (R1001, ADR-111) creates the reader while the binding's two type
information sizes (two words before the Python type's first pointer, checked) read zero; else a plain reader and one
warning. A lock serializes it.

### Configs

`pick_config(environ)` (R13, R1005, ADR-114):

| Environment | Result |
|---|---|
| `CYCLONEDDS_URI` set | None (Cyclone reads it), or for a URI `shell_config` wrote (R1004 of [SPEC-cli.md](SPEC-cli.md)) that config with `InitialLocatorPruneDelay` back |
| `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | `RANGE_XML` |
| `ROS_LOCALHOST_ONLY=1` | `LOCALHOST_XML` |
| otherwise | None |

`interface_config(names)`: `<General><Interfaces>` with `<NetworkInterface name=…/>` per name and `address=…` per IPv4
entry (`is_ipv4`, R435 of [SPEC-scan.md](SPEC-scan.md)), quoted by `quoteattr`; `<Discovery>` with
`<ParticipantIndex>none</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex>`; with `lo`, also
`<Peers><Peer Address="localhost"/></Peers><InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval>`.
The entry `lo` is this host's loopback interface, written with `host.loopback_name()`: `lo0` on macOS (R1236,
R1237 of [SPEC-scan.md](SPEC-scan.md)). `LOCALHOST_XML` is `interface_config(["lo"])`. `RANGE_XML` binds no interface, sets `AllowMulticast` `false`, and has
the same `<Discovery>` as `LOCALHOST_XML`. Callers: `cli.dds_config`, `serve`, `scan.probe` (R132 of
[SPEC-scan.md](SPEC-scan.md)).

### `ZenohObserver(domain, router=("127.0.0.1", 7447))`

ADR-146 to ADR-149. `source` is `Source("zenoh", domain)` (R1119 of [SPEC-snapshot.md](SPEC-snapshot.md)).
`parse_token(key)` (R1104) gives `Token(domain, zid, node_id, entity_id, kind, namespace, node_name, name, dds_type,
type_hash, qos)`, the last four None when absent. A node key has 9 parts, an endpoint 13; domain 0 to 232; zid 1 to 32
hex digits; the enclave is dropped. A name must read `/a/b` with no empty segment, as a tap key holds it.

`token_qos(field)` (R1105) splits on `:`: under 6 parts or None gives `("reliable", "volatile")`; reliability `2` is
`best_effort`, durability `1` `transient_local`, anything else the default (R1120 of
[SPEC-doctor.md](SPEC-doctor.md) keeps the QoS checks quiet on Zenoh).

`token_graph(tokens, facts)` (R1106), pure:

- A `RawParticipant` per zid: `guid` `bytes.fromhex(zid.rjust(32, "0"))`, properties `roslurk.vendor` `Zenoh` (R1118
  of [SPEC-snapshot.md](SPEC-snapshot.md)) and the zid's facts.
- A `RawEndpoint` per endpoint token: `guid` the 16-byte BLAKE2b of `ZID/ENTITY_ID`. `MP`/`MS` are `pub`/`sub` on
  `rt` + name with `token_qos`; `SS`/`SC` are `sub`/`pub` on `rq` + name + `Request`, the type's last `_` replaced by
  `_Request_`.
- A `RawNodeClaim` per zid and `NODE_ID` with an `NN` token. Result by `raw_graph`, order-free.

Bound (R1107): `TOKENS_MAX` = 20 000 keys; the first drop logs `roslurk: more than 20000 Zenoh tokens; the graph
leaves out the rest`. `zenoh_scale_keys` spells the 300-node scenario as 6049 keys.

Session (R1108): `session_config(host, port)` starts from `zenoh.Config()` (never the environment or a file) and
inserts `session_entries`: `mode` `"client"`, `connect/endpoints` `["tcp/HOST:PORT"]`, `connect/timeout_ms` 0,
`scouting/multicast/enabled` false, `transport/shared_memory/enabled` false, `transport/unicast/open_timeout` 1000
(C1102 of [SPEC-scan.md](SPEC-scan.md)). It declares one liveliness subscriber and the taps, nothing else.

Observer (R1109, R1110): `start` starts the daemon thread `zenoh-observer` and returns. The thread opens the session,
retrying `RETRY_SECONDS` = 1.0 s on `ZError`; a session that fails once open logs `Zenoh session failed`, closes, and
another opens. It empties the token set, declares a liveliness subscriber on `@ros2_lv/DOMAIN/**` with
`history=True` and a `FifoChannel(TOKENS_MAX)`, and every `TICK_SECONDS` = 0.2 s drains at most `TOKENS_MAX` samples
(`PUT` adds, `DELETE` removes). On a change it reads new zids' facts and delivers; a failed tick (`observer tick
failed`) stays pending. `stop` stops the taps and joins within 2 s; the thread closes its own session. Each run has
its own stop event. `answered` turns true once a session opened (R1128 of
[SPEC-cli.md](SPEC-cli.md)). Not measured: a pulled cable.

`router_graphs(router, seconds)` (R1112): one session, one `liveliness().get("@ros2_lv/**", timeout=seconds)`, one
`token_graph` per domain with `router_facts`; `ZError` gives `{}`.

### Processes and programs

Zenoh zids get PID and host from the router and `ss` (ADR-149); local programs come from `/proc` (ADR-103 to
ADR-105). All reads are local and read-only (ADR-001).

- `admin_links(record)` (R1115) maps each session's `peer` to `(dst, src)` of its first link whose ends are both
  `tcp/A.B.C.D:P` or `tcp/[::ffff:A.B.C.D]:P`, as `(("127.0.0.1", 41432), ("127.0.0.1", 7447))`.
- `host.read_tcp_table()` (R1116) runs `ss -H -tnp`. `host.tcp_owners(text)` keys by (local, peer) and takes the first
  process of `users:((...))`; `[::ffff:A.B.C.D]` reads as `A.B.C.D`.
- `process_facts(links, sockets, router_host, host_name)` (R1117): a link whose `(dst, src)` is a (local, peer)
  socket here gives this host, and its owner `__Pid` and `__ProcessName`. Other loopback `dst`: the router's HOST
  unless that is loopback. Other `dst`: its IP. An address alone says nothing of the host (tunnels, Docker bridges).
- `router_facts(session, router_host)` asks `@/*/router` with `ADMIN_SECONDS` = 1.0 s, keeps only `@/ZID/router` of
  `session.info.routers_zid()`, reads the table once; a failure gives `{}`. The observer asks on each new zid.

`ProcFacts(exe, argv, comm)`; `Processes(host, alive, read=read_nothing)` with `local(participant)`, the one own-host
rule (also for `StaleLook`, R810 of [SPEC-web.md](SPEC-web.md)). `host.local_processes()` is
`Processes(gethostname(), pid_alive, read_proc)`; `host.processes_of(observer)` prefers the observer's own (CLI R928,
hub R931). The wire form is R921 of [SPEC-snapshot.md](SPEC-snapshot.md).

- `read_proc(pid)` (R924) reads under `host.PROC`: `exe` by `readlink`, the first 4096 bytes of `cmdline` split at NUL,
  `comm` without its newline; `OSError` gives None or `()`. `ascii_text` keeps printable ASCII, writes `\` as `\\`,
  a control or non-UTF-8 byte as `\xNN`, others as `\uNNNN` or `\UNNNNNNNN`.
- `program_of(participant, facts, cmdline=False)` (R925): with an announced process name, keep only when its last path
  part equals `argv[0]`'s or its first 15 characters equal `comm`; with none (Fast DDS), unchecked, so a reused PID
  shows the wrong program (not tested). Nothing when `exe` is None and `argv` empty.
- `LocalPrograms(processes, cmdline=False)` reads each local participant once while it stays; `local(snapshot)` gives
  `Local(host, programs)`; `with_local` is the CLI's one read.
- `program_words(argv, cmdline)` then `bounded(words)` (R926): words joined by one space up to `ARGV_MAX` = 512; the
  first that does not fit is cut to end with `...`, or dropped with no room; `exe` is one word.

### `FakeObserver(path, clock=time.monotonic)`

`source` is `Source("fake", None)`, `address` None; frames from `scenario.frames`. `start(on_change, *, thread=True)`
polls every `POLL_SECONDS` = 0.05 s in thread `fake-observer`; `thread=False` lets the caller drive `poll()`. `poll()`
takes the time modulo `loop_seconds` when non-zero (else the last frame holds) and delivers the last frame whose `at`
passed. `processes` (R927, R1071) is `Processes(host, alive, read)`: `host` the scenario's (R1070 of
[SPEC-snapshot.md](SPEC-snapshot.md)), `fake-host` by default; `alive` from `ended` inside the loop; `read` from
`programs`. Used by `serve --source fake:PATH` and the demos (R1074 of [SPEC-cli.md](SPEC-cli.md)).

### Topic taps

The server picks the topics (R311 of [SPEC-web.md](SPEC-web.md)). `TapState(hz, bytes_per_s, mean_size, received,
matched, type_hashes, opened_at)`; `TapReport(at, taps, newest, definitions)`, `newest` a topic's (received count,
bytes, sent, seen) (R1208). `set_taps(wanted)` takes the whole set every time. `TapSpec(ros_type, selected,
latched, every)`: `latched` is true for the status tap of a selected action (R1200 of [SPEC-web.md](SPEC-web.md)) and
for a TF tap whose writers allow it (R1257 of [SPEC-web.md](SPEC-web.md)); `every` is true only for a TF tap.

Shared rules: `set_taps` stores under the taps' lock and returns; before `start` the set waits. The first non-empty
set starts the taps thread. Every `TAP_SECONDS` = 0.02 s it opens a tap per wanted `/msg/` type, drops unwanted ones,
reopens on a change of ROS type or of `latched`, keeps a tap whose `selected` or `every` alone changed (R608, R1242). Each poll counts at most `TAP_DEPTH`
= 1000 samples per tap (`LARGE_DEPTH` = 4 for `LARGE_TYPES`, Q12 of [SPEC-web.md](SPEC-web.md)) into `RateCounter` at
poll time; the newest keeps its encapsulation header. `tap_report` copies under the lock. Taps never enter the raw
graph.

DDS taps (`_DdsTaps`, thread `dds-taps`):

- `plan_taps(wanted, opened, announced) -> (drop, open)`. A reader on `rt` + name, `BestEffort`, `Volatile`,
  `KeepLast(depth)`, by `name_matched_reader`; its default type is an `IdlStruct` named `names.dds_type`, no field
  (R334), whose `deserialize` returns the bytes.
- **Latched (R1206).** A `latched` tap's reader is `Reliable` (max blocking 1 s), `TransientLocal`,
  `KeepLast(TAP_DEPTH)`, by `name_matched_reader` with the type that declares no field (`tap_qos`). It gets the
  writer's stored sample: on the bench it came 0.0 to 5.3 ms after the match, and the match 0.2 to 1.0 ms after the
  open, on Fast DDS and Cyclone Jazzy writers. A best-effort or volatile reader gets none: it waited 14 s for the next
  status change. A frozen latched reader held back no goal of the bench server (12 goals, freezes of 9 to 12 s).
- `announced_types(typed)` keeps per DDS topic the type id of the smallest-GUID writer for which
  `takes_announced_type(type_id, user_data)` holds: a type id and no RIHS01 `typehash` (R1002, ADR-112), as Unitree SDK
  writers. Such a tap reads `get_types_for_typeid(participant, type_id, 2 s)` (ADR-069); a failure logs `no type from
  the writer of TYPE`. A changed type id reopens the tap.
- Each second, `get_matched_publications` and `get_matched_publication_data` give `matched` and, by `type_hash`
  (`key=value;` pairs), `type_hashes`. A poll that raises logs `tap poll failed` (`roslurk.dds_taps`).
- `msg_texts(struct)` (R339) spells final and appendable structs, sorted by ROS type, or None:

| XTypes | `.msg` |
|---|---|
| `int8` to `uint64`, `float32`, `float64`, `byte`, `char`; `bool`, `string` | the same |
| Python `float`, `int`; `bounded_str[N]` | `float64`, `int64`; `string<=N` |
| `array[T, N]`, `sequence[T]`, `sequence[T, N]` | `T[N]`, `T[]`, `T[<=N]` |
| struct `pkg::msg::dds_::Name_`; `typedef` | `pkg/Name` and its own text; its subtype |
| enum, union, optional, array of arrays, mutable struct, name without `::msg::` | None |

Zenoh taps (thread `zenoh-taps`, once a session is open): a plain subscriber on
`DOMAIN/NAME_WITHOUT_FIRST_SLASH/DDS_TYPE/*` with a `RingChannel` of `TAP_DEPTH` or `LARGE_DEPTH`, never a `Callback`.
Each poll drains with `try_recv`.

- **Latched (R1207, ADR-160).** A `latched` tap declares the plain subscriber first, then sends one
  `session.get(f"{key}/@adv/**", FifoChannel(TAP_DEPTH), accept_replies=ReplyKeyExpr.ANY,
  consolidation=ConsolidationMode.NONE)`. A TRANSIENT_LOCAL publisher of rmw_zenoh is a zenoh-ext advanced publisher
  whose cache answers queries on `<key>/@adv/pub/<zid>/<eid>/_`, and it replies under the topic's own key, so only a
  query that accepts any reply key gets the sample: a plain subscriber gets none. Each poll drains the replies before
  the subscriber, into the same tap, until the channel reads closed. A sample arrives twice when a change falls
  between the two; the page keys goals by id. The query takes a FIFO, not a ring: a ring is deleted with its query,
  replies unread. It declares nothing. On the bench the reply came 1 ms after the query. `matched` counts `MP` tokens of that name and type; the observer thread hands over a
new index on each token change. A `declare_subscriber` that raises logs `roslurk: no tap on TOPIC: ERROR` once; an
`undeclare` that raises logs `tap undeclare failed`.

**Send time (R1208, ADR-161).** Beside the newest sample's bytes each poll keeps `sent`, the writer's clock when it
wrote the sample in s since 1970, or None, and `seen`, `time.time()` at the poll. DDS: `sample_info.source_timestamp`
/ 1e9. Zenoh: `attachment_time(attachment)`, bytes 8 to 16 of rmw_zenoh's attachment (sequence number, time in ns as
little-endian int64, gid) / 1e9; None with no attachment or one under 16 bytes. The time survives a stored sample: a
DDS sample read 8 s late carried a time 1 ms before the goal's end, and a Zenoh cache reply read 120 s late the time
of the first write. Fake taps: `sent` None, `seen` the wall clock. The rate stays on the poll time.

**Every sample (R1242, ADR-163).** A tap whose `every` is true also keeps each sample it takes, in take order, as
`TapSample(data, sent, seen, writer)`; `sent` and `seen` follow the Send time rule. `take_every()` returns and clears
them under the taps' lock, as `{topic: Every(samples, dropped)}`. Between two takes a topic keeps at most `EVERY_MAX` =
20000 samples; past that the oldest goes and `dropped` counts it. `newest`, the counters and `tap_report` stay as
they are, so a TF topic selected in the table still shows its newest message.

**Writer (R1243, R1244, ADR-164).** `writer` is the endpoint id of the sample's writer, as the snapshot spells it
(`guid.hex()`), or None:

- DDS (R1243): `sample_info.publication_handle`, looked up once per handle and tap with
  `reader.get_matched_publication_data(handle)`, whose `key` is the writer's GUID. A lookup that raises or returns
  None gives None and is not retried for that handle.
- Zenoh (R1244): the endpoint id of the publisher token whose key hashes to the gid of the sample's attachment.
  rmw_zenoh makes an endpoint's gid as XXH3-128 (seed 0, default secret) of its whole token key, low 64 bits then
  high 64, each little-endian, and writes it after the length byte 16 at byte 17 of every attachment (rmw_zenoh
  0.2.11, `liveliness_utils.cpp` 489-493, `attachment_helpers.cpp` 67-74; the same at 0.1.0 to Rolling).
  `attachment_gid` reads it; `writer_gids` maps the gid of each `MP` token, hashed once when the token comes, to
  its endpoint id `blake2b(f"{zid}/{entity_id}", digest_size=16)` (`endpoint_guid`). `xxh3.py` is a pure-Python
  port of xxHash's portable XXH3-128 (ADR-165). A sample with no attachment, a gid of no token (a token not yet
  seen or already gone, a non-rmw_zenoh writer), or a short attachment names no writer.
- Fake (R1245): `take_every` hands the samples that `received` rose by since the last take (at most `EVERY_MAX`), each
  with `sent` None, `seen` the wall-clock time the script sends it (`(i + 1) / hz` s after the tap opened), and as
  `writer` the pub endpoint id of node `writers[i % n]` of the topic's `taps` entry (R309 of
  [SPEC-snapshot.md](SPEC-snapshot.md)), `i` the sample's number from 0; with no `writers`, None. A writer's sample
  later than its `until` never comes, as from a writer that stopped.

A latched `every` tap gets the stored sample of each transient-local writer of its topic (R1246): tf2's static
broadcaster keeps one `TFMessage` holding all its static transforms, so one sample per writer is the whole static
part of the tree.

`RateCounter(window=5.0)` (R303): `state(now, opened_at)` drops samples with `at <= now - window`, then `hz` =
`(n - 1) / (last - first)`, or `1 / (newest - previous)` when the newest is under 30 s old, else None; `bytes_per_s` =
sizes over `min(window, now - opened_at)` (0 for 0); `mean_size` = sizes over `n`.

Fake taps (R305, R1071) follow the scenario's `taps` (R309 of [SPEC-snapshot.md](SPEC-snapshot.md)) on its clock:
`received` = `floor((now - opened_at) * hz)`, `hz` once `received` is 2, newest = file `(received - 1) % len(files)` or
`size` zero bytes. `matched` 0 gives no sample and no rate (B304, B306 of [SPEC-web.md](SPEC-web.md)). Writers all in
ended processes give `hz` None and no newest, `matched` kept. Unscripted: `matched` 1, `received` 0.

### Service calls (R1140 to R1143, ADR-155)

A call is one request to one service, sent when a user presses Call in a page. `calls.py` (standard library only)
holds the rules; the observers hold the transport.

```python
CALL_SECONDS = 10.0   # s a call waits for its reply; a guess, no service on the bench takes 1 s
MATCH_SECONDS = 2.0   # s a DDS call waits for the server's two endpoints to match; the bench took 0.02 to 0.48 s
FORMS = {"Fast DDS": "plain", "Cyclone DDS": "id", "Zenoh": "query"}  # the server's vendor -> the call form

class CallFailed(Exception): ...            # its text is what the page shows

@dataclass(frozen=True)
class Reply:
    data: bytes     # the response as CDR with its 4-byte encapsulation header
    matched: bool   # True when the reply names this request; False when it is only the first one after it

class ServiceCalls(Protocol):               # in observer.py
    def call(self, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply: ...
```

- **Form (R1142).** `call_form(snapshot, service, ros_type)` gives the form, or raises `CallFailed`: `no service
  named NAME`; `NAME has the type TYPES, not TYPE`; `NAME has no server`; `the server of NAME runs on VENDOR; roslurk
  calls Fast DDS, Cyclone DDS and Zenoh servers`; `the servers of NAME run on A and B; roslurk calls one kind at a
  time`. The vendors are those of every participant of every server node. A request under 4 bytes, or one whose
  byte 1 is not 1 (little-endian plain CDR), is refused by `check_request`: `the request is not little-endian CDR`.
- **DDS (R1140).** `DdsObserver.call` makes, on the observer's own participant, a reliable volatile reader on
  `rr<NAME>Reply` (type `dds_type(TYPE + "_Response")`), then a writer on `rq<NAME>Request` (`_Request`), both
  through `dds_readers.name_matched` so neither announces an XTypes type. It waits up to `MATCH_SECONDS` until both
  have a match (`the server of NAME did not match in 2 s`), writes once, polls the reader every 10 ms up to
  `seconds` (`no reply from NAME in 10 s`) and drops both entities, whatever happened. Form `plain` writes the
  request as it is and takes the first reply, `matched` False: a Fast DDS reply names its caller only in an inline
  QoS parameter that Cyclone hands to no reader. Form `id` writes `with_id(request, guid, 1)`: the 4-byte header, a
  random 64-bit `guid`, the sequence number as int64, then the body; it takes the reply whose `split_id` gives that
  `guid` and number, and returns it without those 16 bytes, `matched` True. The body keeps its 8-byte alignment,
  since 16 is a multiple of 8.
- **Zenoh (R1141).** `ZenohObserver.call` runs one `session.get` on
  `DOMAIN/NAME/dds_type(TYPE)/HASH`, `HASH` from the server's `SS` token (`NAME has no server token`), with the
  request as payload, target `ALL_COMPLETE`, consolidation `NONE`, the timeout `seconds`, and the attachment rmw_zenoh
  0.2.11 reads: sequence number and time in ns as int64, then a byte 16 and a random 16-byte gid (33 bytes). The
  first reply whose attachment starts with that number and ends with that gid is the answer, `matched` True. It
  declares nothing. With no open session: `no Zenoh router answers`.
- **Fake (R1143).** `FakeObserver.call` answers at once with the 4-byte header and 64 zero bytes, `matched` True:
  every field of a response reads zero, false or empty.

Spike on domain 71, `/add_two_ints` with 20 and 22 (bench Jazzy): Fast DDS `plain` gave 42 in 20 ms; Cyclone `id`
gave 42 with the id echoed; Zenoh gave 42 in 2 ms. The wrong form: `id` to Fast DDS, no reply; `plain` to Cyclone, a
reply of 0, since the server read the two numbers as the id and found no body. A Zenoh query with no attachment or
with a gid without its length byte got no reply.
S1140 runs in `test-distro`: it passes on the Humble, Iron, Jazzy, Kilted, Lyrical and Rolling nodes of both DDS
vendors. The Zenoh call (S1141) ran on Jazzy's rmw_zenoh only.

### Bench

`Bench(domain)` (context manager, default 71, `ROSLURK_BENCH_DOMAIN`, `ValueError` for 0): `start(package,
executable, rmw, extra_args=(), env=None)`, `stop(process, sig=SIGINT)` (then SIGCONT, 5 s, kill), `stop_all()`,
`pub`, `writer`, `pid`, `ros2`, `router()`. It stops only its own `Popen` objects. `FAST`, `CYCLONE`, `ZENOH` name the
three rmws.

- `ROSLURK_DISTRO` (R1007): `humble`, `jazzy`, `kilted`, `lyrical`, `rolling` (pixi, via `pixi shell-hook --locked
  --json -e ENV`) or `iron` (`docker run --rm --network host --pid host --ipc host --user UID:GID`, PID from
  `State.Pid`). Unset: the interpreter's own install.
- Zenoh: the router listens, and nodes connect, on `tcp/127.0.0.1:17447` (`ZENOH_PORT`, by `ZENOH_CONFIG_OVERRIDE`).
  `up --zenoh` adds talker, listener, `add_two_ints_server`, `fibonacci_action_server` and `/ns1/deep/talker2`. The slow shell fixture sets
  `ROSLURK_ZENOH_ROUTER` (R1102 of [SPEC-scan.md](SPEC-scan.md)) and unsets `RMW_IMPLEMENTATION`,
  `ZENOH_CONFIG_OVERRIDE`, `ZENOH_SESSION_CONFIG_URI`.

### Import boundaries

Only `dds_observer.py`, `dds_taps.py`, `dds_readers.py`, `dds_calls.py` and `xtypes_msg.py` import `cyclonedds`; only
`zenoh_observer.py` imports `zenoh`, inside its session calls. `sources.py` imports `dds_observer`, `zenoh_observer`
and `fake_observer` only inside `open_observer`; `scan.py` imports `zenoh_observer` only inside `router_look`.
`dds_config.py`, `observer.py`, `fake_observer.py`, `rates.py`, `programs.py` and `xxh3.py` need no vendor library. No module
imports `rclpy` or a ROS Python package.

## Testing Strategy

Fast tests use no network: a fake clock (F14, F303, F1071) or a stub `zenoh`. Slow tests
(`pytest.mark.slow`) use the bench: domain 71 for S1 to S3, C1, C2, S301, S302, S1021 and the Zenoh tests (S1112 adds
72); domain 72 for S4, S5, S8, S602, S307, S310, C302; domain 73 for S6, S9, S1200 to S1202 and `distro`. C tests print and assert
nothing, except C1107 under `budget_scale` (F988 of [SPEC-cli.md](SPEC-cli.md)). Tests assert named nodes, not totals
(except S1, which taps nothing). S5 runs `roslurk.cli dump --on 72` as a child with `CYCLONEDDS_URI` and
`ROS_LOCALHOST_ONLY` removed (also R14 of [SPEC-cli.md](SPEC-cli.md)). S2, S8, C2 and S1135 read private names
(`guid`, `_thread`, `_read_graph`, `_apply`).

## Boundaries

- **Always:** read only but for a call a user asked for (R1140, R1141); test domains 71 to 73; stop only processes a test started; taps best effort and volatile on
  the own participant, but for the latched status tap (R1206) and a latched TF tap (R1246); on Zenoh a client session with shared memory off and every tap through a ring.
- **Ask first:** a new DDS entity; the tick (ADR-010), claim keeping (ADR-011), participant index (ADR-012) or `lo`
  config (ADR-013); the `Observer` protocol.
- **Never:** a DDS writer or reader beyond the builtin topics, `ros_discovery_info`, asked taps (R301) and the two
  of a running call (R1140); a call no user asked for; a second
  participant; `rclpy`; a participant index; domain 0 or 77; `pkill -f`. On Zenoh: a token, publisher, queryable,
  `put` or `delete`; a query beyond tokens, the admin space, a call (R1141) and a latched tap's one query (R1207); a `Callback` handler; port 7447 or the owner's Docker stack in a test.

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R9 | The DDS observer creates one participant, the three builtin readers and a `ros_discovery_info` reader, plus one reader per tap | S1, S301 |
| R10 | It reads the alive set every 200 ms, delivers a changed raw graph, and skips a sample with no data | S2, S8, F608, F611 |
| R11 | It leaves its own participant and endpoints out | S2 |
| R12 | A process that starts or stops appears or goes; one DDS dropped and hears again gets its node claim back | S3, S4, S8, S9, F611 |
| R13 | With `CYCLONEDDS_URI` unset, a system kept on its host is read with no setting, by R1005's config | F12, S5 |
| R15 | The fake observer delivers each frame at its `at` and restarts every numeric `loop_seconds` | F14 |
| R301 | A wanted topic has one best-effort, volatile reader on `rt/<name>` on the own participant, dropped within 1 s of release | S301, F609 |
| R302 | `tap_report` gives each tap's `TapState` and its newest bytes, untouched | S302, S307, S310, S1003 |
| R303 | `RateCounter` gives `hz`, `bytes_per_s`, `mean_size` over 5 s by the Design rule | F301 |
| R304 | `type_hash` returns a RIHS01 `typehash` of USER_DATA, else None | F302 |
| R305 | Fake taps follow the scenario's `taps` on the observer's clock | F303 |
| R334 | A tap reads any message type: its default reader type has no field | F316, S307 |
| R338 | A writer that announces an XTypes type and no RIHS01 hash is read with its fetched type; the tap reopens on a change | S310, F609, F610 |
| R339 | `msg_texts` spells a type by the Design table or gives None; `tap_report` carries the texts by ROS type | F323, S310 |
| R608 | A changed ROS type reopens a tap in the same poll; a change of `selected` alone keeps it and its counts | F607 |
| R609 | 16-byte and 24-byte Gids are read on one domain at once, each as its 16-byte GUID | F612, S602 |
| R924 | `read_proc` gives `exe`, `argv`, `comm` as ASCII, None or empty when unreadable, None for all; never raises | F924 |
| R925 | `LocalPrograms` reads only local participants, once each, and keeps a program only by the name check | F925, F810 |
| R926 | `argv` holds the program words (all with `cmdline`); `argv` and `exe` are cut to 512 characters ending `...` | F926 |
| R927 | The fake `processes.read(pid)` gives the scenario's `programs` entry, else None | F927 |
| R964 | Over 4096 kept claims, the oldest of non-alive participants go; an alive one's never | F962 |
| R1001 | The `ros_discovery_info` reader and no-field tap readers announce no XTypes type, else are plain with one warning | S1001, S1002, S1003, S1009, F1009 |
| R1002 | An announced XTypes type is taken only from a writer with no RIHS01 hash | F1007, S1003, S1009, S310 |
| R1005 | `pick_config` by the Configs table | F12, F1006, S1006, S5 |
| R1007 | `ROSLURK_DISTRO` picks the bench's distribution while roslurk runs from the test environment; a stopped bench leaves no process | S1001 to S1010, S1012 |
| R1027 | With an `instance`, domain and participant use that id, and `external_domain` puts `<ExternalDomainId>` first in `<Discovery>` | F1027, S1021 |
| R1071 | The fake observer names the scenario's host, reads `ended` inside the loop, and silences topics whose writers all ended | F1071, F14, F303 |
| R1104 | `parse_token` reads 9-part node and 13-part endpoint keys, unmangled; anything else, or a name with an empty segment, gives None | F1104 |
| R1105 | `token_qos`: `2` best_effort, `1` transient_local, else the default; under 6 parts the default | F1105 |
| R1106 | `token_graph` as in Design; the bench graph matches the `ros2` CLI on rmw_zenoh | F1106, S1106 |
| R1107 | At most `TOKENS_MAX` keys, one warning; `token_graph` of the 6049-key scale scenario under 50 ms | F1107, C1107 |
| R1108 | Every session comes from `session_config` and declares no token, publisher or queryable; it opens on a router with shared memory on | F1108, S1108 |
| R1109 | One history subscriber per domain; a 200 ms tick that drains at most `TOKENS_MAX` and retries a failed delivery; `open_observer` and `exclusive_key` as in Sources | F1109, S1109 |
| R1110 | `start` never raises with no router; `open` retries every 1 s; a failed session is replaced; a late thread leaves the next run alone; the graph follows the router's stop and return | F1110, S1110, C1110 |
| R1111 | The token set and `ros2 node list` stay as before; the router lists roslurk as `client` | S1111 |
| R1112 | `router_graphs` gives one graph per domain from one query, `{}` with no router, within about 1 s on a port that speaks no Zenoh | F1112, S1112 |
| R1113 | One subscriber per wanted `/msg/` topic while wanted; `matched` and `type_hashes` from `MP` tokens; a failing declare warns once, is not retried on that session, and stops no other tap; a failing undeclare leaves no other tap declared | F1113, S1113 |
| R1114 | Taps use a `RingChannel`, no `Callback`; the token set stays; a publisher keeps its rate while the drain is held. Past about 50 000 msg/s a tap reads about 49 300/s | F1114, S1114, C1114 |
| R1115 | `admin_links` maps each zid to both IPv4 ends of its first `tcp` link; `{}` for non-JSON at any depth | F1115 |
| R1116 | `read_tcp_table` gives `ss -H -tnp` or None; `tcp_owners` maps sockets to name and PID or None | F1116 |
| R1117 | Only the attached router's record counts; this host and a PID only for a socket in this host's table; a failure gives no PID, no error, and the graph | F1117, S1117, H1117 |
| R1133 | The DDS observer drops participant properties starting `roslurk.` | F1133 |
| R1134 | A Zenoh tap reads again after a router restart with no new `set_taps` | S1134 |
| R1135 | With the observer thread held, a publisher on another link keeps its rate, and every token sample is read after release | S1135 |
| R1140 | **DDS call.** `DdsObserver.call` gets the reply of a Fast DDS server (`plain`) and of a Cyclone DDS server (`id`); before and after it the server sees no client; a server that stops gives `no reply` | F1140, S1140 |
| R1141 | **Zenoh call.** `ZenohObserver.call` gets the reply with one query; the token set stays as before | F1141, S1141 |
| R1142 | **Form.** `call_form` picks the form by the servers' vendor and raises each `CallFailed` of Design; `with_id` and `split_id` are inverse; `check_request` refuses a request that is not little-endian CDR | F1142 |
| R1143 | **Fake call.** `FakeObserver.call` answers 68 bytes, the header and zeros | F1143 |
| R1206 | **Latched DDS tap.** A `latched` tap is reliable and transient local and gets the stored sample of a Fast DDS and a Cyclone DDS writer at once; a change of `latched` reopens the tap; every other tap stays best effort and volatile | F1202, S1200, S1202 |
| R1207 | **Latched Zenoh tap.** A `latched` tap declares its subscriber, then sends one query on `<key>/@adv/**` that accepts any reply key, and reads the replies into the tap; the token set stays as before | F1203, S1201 |
| R1208 | **Send time.** The newest sample keeps its writer's send time and roslurk's take time, by the Send time rule | F1203, F1204, S1200, S1201, S1202 |
| R1242 | **Every sample.** An `every` tap hands each sample it takes to `take_every` in take order, keeps at most 20000 per topic between takes and counts the rest in `dropped`; a change of `every` alone keeps the tap | F1240, S1203 |
| R1243 | **DDS writer.** Each sample of a DDS `every` tap names its writer's endpoint id: two writers on one `/tf`, a Fast DDS and a Cyclone DDS one, are both named, and no sample is named wrong | F1241, S1204 |
| R1244 | **Zenoh writer.** A Zenoh sample names the publisher token whose key's XXH3-128 is its attachment's gid; a sample with no attachment or a gid of no token names no writer | F1242, S1206 |
| R1245 | **Fake every.** `FakeObserver.take_every` hands the scenario's samples at its rate, each seen when the script sends it, naming the writers in turn, none past its `until` | F1243 |
| R1246 | **Static TF.** A latched `every` tap opened after three static writers started (two `static_transform_publisher`, one `robot_state_publisher`) gets one sample of each within 1 s, each named by its writer, on Fast DDS, Cyclone DDS and rmw_zenoh writers | S1205, S1206 |

Retired ids (never reuse): S303.

Other tests: S1004, S1005, S1008 (R1007's bench, with S501 of [SPEC-doctor.md](SPEC-doctor.md) and the scan);
S1007 (R1004 of [SPEC-cli.md](SPEC-cli.md)); S1010 (R1006 of [SPEC-web.md](SPEC-web.md)); S6 (R1003 of
[SPEC-snapshot.md](SPEC-snapshot.md)); S7, S304, C301 (taps end to end, [SPEC-web.md](SPEC-web.md)); C1 (seconds
until a killed Fast DDS node goes), C2 (tick ms), C302 (a writer's CPU with a tap);
`test_interface_config_binds_names_and_pings_localhost_for_lo` (`interface_config`).

## Out of Scope (Deferred)

- Zenoh: remote or multiple routers, scouting, routerless peers, TLS, QUIC, access control, another user's PID,
  routers before Zenoh 1.9, distributions other than Jazzy (ADR-143), non-rmw_zenoh systems.
- Process detail beyond `show --cmdline`; remote agents.
- Browser interface picks (R410 to R420, Q13 of [SPEC-web.md](SPEC-web.md)); one observer per reach group (R401,
  ADR-061) and per domain per `serve` (ADR-059). A Discovery Server client (ADR-062; the scan names the server, R403,
  R404 of [SPEC-scan.md](SPEC-scan.md)).
- CLI taps (ADR-034); taps on services, on an action's feedback, on non-`rt/` topics; a latched tap on any topic but
  an action's status (`latched-click` in `tasks/wishlist.md`). Calls: an action goal; a call from the command
  line; Connext servers; servers of two vendors on one service; a reply tied to its request on Fast DDS.
- Distributions: Humble Fast DDS host and PID; `lo` on a Cyclone DDS 11 range system (S1012); Ubuntu builds; Connext;
  a ROS writer's announced type as a definition; Kilted's `invalid type object` lines; a remote Fast DDS 3 host name.
- A claim expiry beyond R964 and gating the read on unread samples (ADR-010). Untested: a second host (H104 of
  [SPEC-scan.md](SPEC-scan.md)), shared memory only, DDS security, composable containers.

## Open Questions

- The bench passes the shell's `CYCLONEDDS_URI` to its nodes, and the owner's `lo`-only value fails most slow tests.
  Drop it in the bench, as S5 does? Until then run with `env -u CYCLONEDDS_URI`.
- Tick CPU at 300 DDS nodes is not measured (C2 has 2).
- Should a tap of another transient-local topic be latched, so `/robot_description` shows at once (`latched-click`)?
- Report the Zenoh token-burst hold upstream, or name a limit in the README?

Known risks:

| Risk | Mitigation |
|---|---|
| A hard-killed Fast DDS node shows until its lease ends, about 20 s (C1) | `timeline` marks stale nodes |
| A Humble message Cyclone passes but Python cannot decode loses that `take` batch | None; not seen |
| A writer type not fetched in 2 s: the tap reads `no match` | The fetch retries on reopen; the log names it |
| A big-endian message reaches the page with the host's byte-order flag (read in source) | None; ROS 2 writes little-endian |
| A later `cyclonedds` refuses a struct with no field | Pinned under 12; F316 and S307 fail on upgrade |
| A best-effort tap misses messages on a lossy link | The page names the received rate; H303 of [SPEC-web.md](SPEC-web.md) checks a second host |
| A Zenoh token burst (100 nodes start: about 2000 tokens) holds its sender at the router until roslurk's session has it, 2 to 5 s for 30 000 (S1135) | None in roslurk: Zenoh's hand-off is slow |
| A zid with two links may get the wrong socket | rmw_zenoh opens one |
| On a Fast DDS server a call takes the first reply after its request, so another client's reply in that window reads as its own | The reply says `matched` false, and the page names the other clients |
| A server whose vendor the snapshot reads wrong gets the wrong form: Cyclone then runs the call with a zero request | The vendor comes from the RTPS vendor id of the server's own participant |
| A call that changes the robot (`set_parameters`, a motor service) runs on one click | None: the owner's ruling (ADR-155). The click is the confirmation |
| rmw_zenoh's attachment layout is read from 0.2.11 only | A layout it does not read gives `no reply`, never a wrong call; a sample's send time reads null when the attachment is under 16 bytes |
| A latched reader that stops reading holds back the status writer's resends | None seen: a frozen reader slowed no goal on the bench. A freeze past the leases (10 s on Zenoh) is not tested |
| A latched tap's query replies wait in a FIFO, which blocks Zenoh's receive path when full | The status cache keeps one sample per publisher and the FIFO holds 1000 |
