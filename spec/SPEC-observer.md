# Spec: roslurk observer — V1

The `observer` module reads one graph source and hands raw graphs to the snapshot module. A raw graph is what the
observer saw at one moment, in DDS terms ([SPEC-snapshot.md](SPEC-snapshot.md)). Two observers exist. `DdsObserver`
joins one DDS domain as a read-only Cyclone DDS participant: it creates no writer, so the watched system does not
change. `FakeObserver` replays a scenario file with no ROS at all. Both are built, and R9 to R13 and R15 pass their
tests. Bound to `lo`, the observer pings every participant-index port each second, so it finds a process that
starts after it within seconds ([ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md)).

The `inspect` slice adds *taps*: one best-effort reader per topic that `roslurk serve` asks for, on the observer's
own participant, that keeps each message's raw bytes and counts its rate (R301 to R305 and R334,
[ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)). Specified and built 2026-11-22. R334 came on
2026-11-23: a tap reads a topic of any message type. R338 and R339 came the same day: a tap reads a writer that
announces its XTypes type, as the Unitree SDK's writers do, with that very type, and the observer spells the type as
`.msg` texts for the page ([ADR-069](../docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)). An
interface entry may also be one IPv4 address ([ADR-068](../docs/decisions/ADR-068-address-names-an-ipv4-address.md)).

The `distros` slice (2026-11-30) measures the observer on the nodes of six ROS 2 distributions: Humble, Iron, Jazzy,
Kilted, Lyrical and Rolling ([ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md)). Three
things changed on what it found. The observer's readers announce no XTypes type, so they match a writer by name
(R1001, [ADR-111](../docs/decisions/ADR-111-readers-announce-no-type.md)). A tap does not fetch the type of a ROS 2
writer (R1002, [ADR-112](../docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md)). A system started with
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` gets a config of its own (R1005,
[ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)). The facts and the rules are
under "Distributions" in Design.

The `zenoh` slice (specified 2026-12-01, not built) adds a third observer, `ZenohObserver`. It reads an rmw_zenoh
system through one plain `eclipse-zenoh` client session: the liveliness tokens give the graph, the router's admin
space and this host's TCP socket table give the processes, and one plain subscriber per named topic, read through a
bounded ring, gives a tap (R1104 to R1117, [ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md)
to [ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md)). The rules are under
"Zenoh observer" in Design.

## Objective

A developer wants to see a running ROS 2 system without a sourced ROS install and without disturbing it. The observer
is the only part of roslurk that reads the network for the graph. It must read every DDS vendor on the domain, follow
arrivals and departures, and never show up as a node itself.

Done when:

1. The watched system shows no new node and no new subscription while the observer is attached. Tests: S1.
2. The observer reads the nodes, topics, types, QoS and process data of a real domain that runs a Fast DDS node and a
   Cyclone node. Tests: S2.
3. A node that starts later appears, and a node that stops disappears. A Fast DDS node frozen past its lease comes back
   with its node name. Tests: S3, S4, S8, S9.
4. A system started with localhost-only discovery is read with no extra setting. Tests: F12, S5.
5. A scenario file plays as a live graph with no ROS. Tests: F14.
6. While a tap is asked for, the watched system shows one more best-effort subscription on that topic and no node;
   after the tap is let go, the subscription is gone. Tests: S301 (`inspect`).
7. A tap reads a topic's rate, its bytes and its writers' type hash on real Fast DDS and Cyclone writers, and reads a
   writer that announces its XTypes type with that type. Tests: S302, S310 (`inspect`).

## Tech Stack

| Part | Version | Note |
|---|---|---|
| Python | `3.12.*`; 3.12.16 installed (2026-11-21) | |
| `cyclonedds` (PyPI, the Cyclone DDS Python binding) | `>=11.1,<12` in `pixi.toml` and `pyproject.toml`; 11.1.0 installed (2026-11-21) | Only `dds_observer.py` imports it. No rclpy ([ADR-006](../docs/decisions/ADR-006-native-observers.md)) |
| `eclipse-zenoh` (PyPI, the Zenoh Python binding; EPL-2.0 OR Apache-2.0) (`zenoh`) | `>=1.10,<2` in `pixi.toml` and `pyproject.toml`; 1.10.2 measured (2026-12-01) | Only `zenoh_observer.py` imports it ([ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md)) |
| Bench environment `bench` | `ros-jazzy-ros-base` 0.11.0, `ros-jazzy-demo-nodes-cpp` 0.33.11, `ros-jazzy-rmw-cyclonedds-cpp` 2.2.4, `ros-jazzy-action-tutorials-cpp` 0.33.11, from `robostack-jazzy`; with Fast DDS 2.14.7 and Cyclone DDS 0.10.5 (installed 2026-11-21) | For slow tests only. RoboStack has `ros-jazzy-action-tutorials-cpp` and `ros-jazzy-demo-nodes-cpp` (measured with `pixi search`) |

The bench parts of `pixi.toml` (`skeleton` step 2):

```toml
[feature.bench.dependencies]
ros-jazzy-ros-base = "*"
ros-jazzy-demo-nodes-cpp = "*"
ros-jazzy-rmw-cyclonedds-cpp = "*"
ros-jazzy-action-tutorials-cpp = "*"
ros-jazzy-rmw-zenoh-cpp = "*"     # from `zenoh`: rmw_zenoh 0.2.11 and its router rmw_zenohd, on Zenoh 1.9.0

[feature.bench.tasks]
test-slow = "pytest tests/slow -m slow"

[environments]
bench = ["bench"]
```

## Commands

| Command | What it does | Expected |
|---|---|---|
| `pixi run pytest -q tests/test_fake_observer.py tests/test_cli.py::test_f12_pick_config tests/test_cli.py::test_interface_config_binds_names_and_pings_localhost_for_lo` | Runs this module's fast tests | 6 passed (run 2026-11-21) |
| `pixi run test` | Runs every fast test; it deselects the slow ones | 100 passed, 15 deselected (run 2026-11-21) |
| `pixi run -e bench pytest -m slow tests/slow/test_dds_observer.py` | Runs this module's slow tests, and S6 of [SPEC-snapshot.md](SPEC-snapshot.md) | 10 passed, inside the full run below (2026-11-21) |
| `pixi run -e bench test-slow` | Runs every slow test, the scan's included | 15 passed in 134 s (2026-11-21), run with `env -u CYCLONEDDS_URI` (Open Questions) |
| `pixi run -e bench python -m tests.slow.bench up --domain 71` | Starts a Fast DDS talker and a Cyclone listener on domain 71 | Runs until Ctrl-C or SIGTERM, which stop both nodes |
| `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp\|action_tutorials_cpp)"` | Counts bench nodes left after a slow run. The bracket keeps `pgrep` from counting its own shell | `0` |
| `grep -rnE "import (rclpy\|rosidl\|rcl_)" src/` | Checks that the backend imports no ROS | no line (run 2026-11-21) |
| `pixi run roslurk dump --on 71 --seconds 4` | Prints the snapshot of domain 71; the CLI wraps the observer ([SPEC-cli.md](SPEC-cli.md)) | one JSON line |

A recorded run of `dump` on the bench is in [SPEC-cli.md](SPEC-cli.md), under `roslurk dump`.

## Project Structure

| File | Role |
|---|---|
| `src/roslurk/observer.py` | The `Observer` protocol; re-exports `Source` |
| `src/roslurk/dds_observer.py` | `DdsObserver`: the participant, the graph thread, `_qos`, `announced_types`, `claims_of`, the `ros_discovery_info` types for both Gid sizes |
| `src/roslurk/dds_taps.py` (`groundwork`) | `_DdsTaps`: the taps' lock and thread, `_Tap`, `plan_taps`, `_raw_type`, `type_hash`. `DdsObserver.set_taps` and `tap_report` forward to it |
| `src/roslurk/xtypes_msg.py` (`groundwork`) | `msg_texts`: a writer's announced XTypes type as `.msg` texts |
| `src/roslurk/dds_readers.py` (`distros`) | `name_matched_reader`: a reader that announces no XTypes type (R1001) |
| `src/roslurk/dds_config.py` (`groundwork`) | `interface_config`, `pick_config`, `LOCALHOST_XML`, `dds_config`: the Cyclone configs, built with no `cyclonedds` |
| `src/roslurk/fake_observer.py` | `FakeObserver` |
| `src/roslurk/zenoh_observer.py` (`zenoh`) | `Token`, `parse_token`, `token_qos`, `token_graph`, `publisher_hashes`, `session_entries`, `session_config`, `ZenohObserver` and its taps, `router_graphs`, `admin_links`, `process_facts`, `router_facts` (R1104 to R1117) |
| `tests/test_zenoh_observer.py` (`zenoh`) | F1104 to F1117, with a stub `zenoh` module: no session opens |
| `tests/slow/test_zenoh.py` (`zenoh`) | S1106 to S1117, C1107, C1110, C1114, on the Zenoh bench |
| `src/roslurk/programs.py` (`release`) | `ascii_text`, `program_words`, `bounded`, `program_of`, `LocalPrograms`, `with_local`: which program of a local participant the snapshot keeps (R924 to R926) |
| `src/roslurk/stale.py`, `src/roslurk/host.py` (`release`) | `ProcFacts`, `Processes.read` and `Processes.local`; `host.read_proc` and `host.processes_of`. Both files belong to other modules (`web` and `scan`); these parts are specified here |
| `tests/test_programs.py` (`release`) | F924 to F927 of this page, and the `release` tests of SPEC-snapshot, SPEC-cli and SPEC-web |
| `src/roslurk/sources.py` (`groundwork`) | `open_observer`, `exclusive_key`, and `dds_config` from `dds_config.py`: the one place that builds an observer for an address (Sources) |
| `src/roslurk/rates.py` (`inspect`, to create) | `RateCounter`: the rate and the bytes of one topic over a sliding window. Standard library only |
| `tests/test_taps.py` (`inspect`) | F301, F302, F316, F323 |
| `tests/test_dds_parts.py` (`groundwork`) | F607 to F612: the pure parts of the DDS observer, with no network |
| `tests/fixtures/discovery_info_humble.cdr` | One `ros_discovery_info` message of a live Humble process, as received on 2026-11-30: 476 bytes, node `/costmap_node` |
| `tests/test_fake_observer.py` | F14; F303 (`inspect`) |
| `tests/test_cli.py` | F12 and `test_interface_config_binds_names_and_pings_localhost_for_lo` only. The rest of the file belongs to [SPEC-cli.md](SPEC-cli.md) |
| `tests/slow/humble_process.py` | A plain Cyclone process that sends its `ros_discovery_info` message with 24-byte Gids (S602) |
| `tests/slow/test_dds_observer.py` | S1 to S5, S8, S9, S602, C1, C2; also S6 of [SPEC-snapshot.md](SPEC-snapshot.md) |
| `tests/slow/test_taps.py` (`inspect`) | S301, S302, S307, S310, C302 |
| `tests/slow/bench.py` | Starts and stops real ROS demo nodes on a test domain |
| `tests/slow/test_distros.py` (`distros`) | S1001 to S1010 and S1012, marked `distro`; the table `FACTS` of what differs between distributions |
| `tests/slow/docker/iron/Dockerfile` (`distros`) | The image `roslurk-bench-iron`: `ros:iron-ros-base` with the demo nodes, the action tutorials and `rmw_cyclonedds_cpp` |
| `tests/__init__.py`, `tests/slow/__init__.py` | Empty. They make `python -m tests.slow.bench` work |

## Design

### Terms

| Term | Meaning |
|---|---|
| participant | One DDS participant. In ROS 2 it is one process context |
| endpoint | One DDS reader (`sub`) or writer (`pub`) |
| alive set | The participants and endpoints that DDS discovery currently reports as alive |
| lease | The time a participant stays in the alive set after its last sign of life |
| node claim | One node name that a participant announces in `ros_discovery_info`, with the GUIDs of the endpoints it owns |
| `ros_discovery_info` | The DDS topic on which every ROS 2 DDS process maps its participant to its node names |
| Gid | The DDS ID inside a `ros_discovery_info` message: a 16-byte GUID, on Humble and older followed by 8 zero bytes |
| bench | The test ROS nodes that the slow tests start on a test domain |

### Observer interface

```python
class Observer(Protocol):
    source: Source
    def start(self, on_change: Callable[[RawGraph], None]) -> None: ...
    def stop(self) -> None: ...
```

- An observer calls `on_change` from its own thread, once for each raw graph that differs from the one it delivered
  before.
- Before the first delivery, the last delivered raw graph counts as empty. So an observer of an empty domain delivers
  nothing.
- An observer never reports itself.
- `RawGraph` and `Source` are defined in `model.py` ([SPEC-snapshot.md](SPEC-snapshot.md)). The caller turns a raw
  graph into a snapshot with the pure function `assemble(raw, source, seq)`, or numbers a stream of them with
  `feed.SnapshotFeed` ([SPEC-snapshot.md](SPEC-snapshot.md), R606).

Callers:

- The web server starts the observer in the app's startup hook and stops it in the cleanup hook. It hands each raw graph
  to its event loop with `loop.call_soon_threadsafe` ([SPEC-web.md](SPEC-web.md)).
- `cli.observe` runs the observer of `sources.open_observer` with `feed.watch_for`, which starts it, sleeps and stops
  it, and assembles the last raw graph ([SPEC-cli.md](SPEC-cli.md)).
- `scan.probe` runs one observer per local domain, `sources.open_observer` of `dds:D:lo`, all at once with
  `feed.watch_all` ([SPEC-scan.md](SPEC-scan.md)). From `early-rows` it runs one observer per target address, the
  shell's domain on each physical interface among them, and reads their raw graphs from a queue as they come
  (R1021 there).
- From `zenoh`, `scan` does not start a `ZenohObserver`: it calls `zenoh_observer.router_graphs` once (R1112).

### Sources (`groundwork`)

`sources.py` builds every observer of an address: `cli.observe`, `serve --on`, the opener of the addresses a page
names, and the scan's probes call it.

- `open_observer(address, environ)` returns `DdsObserver(address.domain, dds_config(address.interfaces, environ),
  address.interfaces)`. It starts nothing. It raises `ValueError` for an interface or IPv4 address this host lacks.
- `dds_config(interfaces, environ)`, in `dds_config.py`, checks the entries and returns the config by the rules of
  R105 in [SPEC-cli.md](SPEC-cli.md), with a `ValueError` where `cli.dds_config` raises its `CliError`.
- From `early-rows` (R1027): `open_observer(address, environ, instance=None)`. With an `instance`, it returns
  `DdsObserver(address.domain, external_domain(config, address.domain), address.interfaces, instance)`: a second
  observer of a domain that this process already watches. Only the scan's probes pass one
  ([SPEC-scan.md](SPEC-scan.md), R1021); it raises `ValueError` for an address with no interface, which has no
  config to change.
- From R1073 of [SPEC-cli.md](SPEC-cli.md) (`release`): for a demo word, `demo` or `demo-amr`, `open_observer`
  returns `FakeObserver` on its bundled scenario, `roslurk/demo/turtlesim.json` or `roslurk/demo/amr.json`. It opens
  no DDS participant and imports no `cyclonedds`. `exclusive_key` of a demo is its word, so it never pairs a demo with
  another address.
- `exclusive_key(address)` returns what two observers of one process must not share: the domain, as Cyclone holds one
  config per domain in a process. The server's hub registry asks it before it calls the opener (R412 in
  [SPEC-web.md](SPEC-web.md)), so the registry holds no Cyclone fact.
- From `zenoh` (R1109): for a `zenoh` address `open_observer` returns `ZenohObserver(address.domain,
  zenoh_router(address))`, and `exclusive_key` returns the address's full text, `zenoh:80` or `zenoh:80:robot-pc`.
  A Zenoh session holds no per-domain state in the process, so only an equal address clashes.
- `open_observer` imports `roslurk.dds_observer` only inside its call, and `dds_config.py` imports no `cyclonedds`, so
  a command that reads a snapshot file runs without `cyclonedds` (R607 in [SPEC-cli.md](SPEC-cli.md)).

### `DdsObserver(domain, config=None, interfaces=())`

Attributes: `address` is `Address("dds", domain, interfaces)`, the address it watches, with the interface entries that
`config` binds; `open_observer` passes the address's own. `source` is `Source("dds", domain)`, taken from `address`.
`guid` is the observer's own participant GUID as bytes; `start` sets it, and S2 reads it to check self-exclusion.

From `early-rows` (R1027) the signature is `DdsObserver(domain, config=None, interfaces=(), instance=None)`.
`instance` is the domain id Cyclone holds the observer under inside this process, when another observer of the
process already holds `domain`. `start` then creates `Domain(instance, config)` and
`DomainParticipant(instance)`, and `config` must name `domain` as its `ExternalDomainId`, which
`dds_config.external_domain(config, domain)` writes as the first element of `<Discovery>`. Cyclone takes the
discovery ports and the domain id on the wire from `ExternalDomainId`, so the observer joins `domain`. `address`
and `source` still name `domain`. With `instance` None nothing changes. Measured 2026-11-30 on the bench, domain
71: three observers of one domain in one process, under the ids 71, 230 and 229, each read both bench processes;
the ids 231 to 233 also start ([ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md)).

Entities that `start` creates (R9):

1. If `config` is given: `Domain(domain_id, config)`, before the participant, so the participant takes that config.
2. One `DomainParticipant(domain_id)`.
3. One `BuiltinDataReader` each for `BuiltinTopicDcpsParticipant`, `BuiltinTopicDcpsPublication` and
   `BuiltinTopicDcpsSubscription`, each with a `ReadCondition(reader, InstanceState.Alive | SampleState.Any |
   ViewState.Any)` named `alive`.
4. One `Topic` named `ros_discovery_info` with type `ParticipantEntitiesInfo`, and one `DataReader` on it. Both use the
   QoS `Policy.Reliability.Reliable(1_000_000_000)` (ns of blocking time), `Policy.Durability.TransientLocal`,
   `Policy.History.KeepAll`.
5. One daemon thread named `dds-observer`.

It creates no writer and no reader on any other topic. `stop` sets the stop event, joins the thread, and drops the last
references, which deletes the DDS entities.

Each tick, every `TICK_SECONDS` = 0.2 s (R10, R11, R12; [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md)):

1. `take(N=1000)` on the `ros_discovery_info` reader. Skip each sample that is an `InvalidSample` (from
   `cyclonedds.internal`): the reader returns one, with no data, when a writer leaves or its lease ends. Keep the
   newest sample per participant GUID (`sample.gid.data`) in a dict `claims`.
2. `read(N=20000, condition=alive)` on the participant, publication and subscription readers.
3. Keep a `claims` entry after its participant leaves the alive set
   ([ADR-011](../docs/decisions/ADR-011-never-drop-node-claims.md)). A Fast DDS process that DDS drops and then hears
   again does not send its sample again, so a dropped entry would lose the node name for good. A sample that arrives
   before its participant is discovered is kept the same way. From `release` the dict holds a bound (R964,
   [ADR-109](../docs/decisions/ADR-109-bounded-claims-and-sightings.md), proposed): `CLAIMS_MAX` = 4096. A sample
   taken in step 1 moves its GUID to the newest place (`keep_claim`). After step 2, `prune_claims(claims, alive)` drops, oldest place
   first, the entries of participants not in the alive set until at most 4096 remain. An alive participant's entry is
   never dropped, so the dict may hold more while more than 4096 participants are alive.
4. Build the raw graph with `model.raw_graph(...)`, which sorts it. Use only the claims of alive participants. Each node
   entry of a claim gives one `RawNodeClaim`; its `endpoint_guids` are the node's reader GIDs and writer GIDs. The
   pure function `claims_of(claims, alive)` builds them. Keep an
   endpoint even if its participant is not in the alive set. Skip the observer's own GUID and every endpoint whose
   `participant_key` is that GUID.
5. If the raw graph differs from the last delivered one, call `on_change`.
6. If a tick raises, the thread logs `observer tick failed` (logger `roslurk.dds_observer`) and goes on to the next tick.

Reading a builtin sample:

- `sample.key` is the GUID, a `uuid.UUID`; the code uses `.bytes`.
- Endpoint samples have `participant_key`, `topic_name`, `type_name` and `qos`.
- Iterate `qos` for policies. A property is an instance of `Policy.Property` with `key` and `value`. The properties of
  a participant become its `RawParticipant.properties`, sorted.
- Classify the other policies by `str(policy)`, because the library mixes classes and instances (`_qos(qos,
  direction)`, a pure function). The text starts with
  `Policy.Reliability.Reliable` or `Policy.Reliability.BestEffort`, or with `Policy.Durability.TransientLocal`,
  `Policy.Durability.Transient`, `Policy.Durability.Persistent` or `Policy.Durability.Volatile`. Test `TransientLocal`
  before `Transient`.
- A missing reliability policy reads as `best_effort` for a reader and `reliable` for a writer (the DDS defaults). A
  missing durability reads as `volatile`.

The `ros_discovery_info` types, as measured in spike 1 on Jazzy. The code declares them, so no rclpy is needed:

```python
@dataclass
class Gid(IdlStruct, typename="rmw_dds_common::msg::dds_::Gid_"):
    data: array[uint8, 16]

@dataclass
class NodeEntitiesInfo(IdlStruct, typename="rmw_dds_common::msg::dds_::NodeEntitiesInfo_"):
    node_namespace: bounded_str[256]
    node_name: bounded_str[256]
    reader_gid_seq: sequence[Gid]
    writer_gid_seq: sequence[Gid]

@dataclass
class ParticipantEntitiesInfo(IdlStruct, typename="rmw_dds_common::msg::dds_::ParticipantEntitiesInfo_"):
    gid: Gid
    node_entities_info_seq: sequence[NodeEntitiesInfo]
```

Both Gid sizes (R609, [ADR-093](../docs/decisions/ADR-093-read-both-gid-sizes.md)). Humble and older send 24-byte Gids
under the same type name, so `ParticipantEntitiesInfo.deserialize` decides per message. `data` starts with the 4-byte
CDR header:

- If `data` has 32 bytes or more and its bytes 20 to 27 are zero, the Gids have 24 bytes. `deserialize` decodes it with
  private types that differ from the ones above only in that size, and cuts each Gid to its first 16 bytes.
- Otherwise the Gids have 16 bytes. Bytes 20 to 23 are then the node count, and a message with no node ends at byte 24.

The reader type stays the 16-byte one. Cyclone's layout check reads a Humble message as one with no node and passes it
whole.

Imports, as spike 1 used them:

- `BuiltinDataReader`, `BuiltinTopicDcpsParticipant`, `BuiltinTopicDcpsPublication`, `BuiltinTopicDcpsSubscription`
  from `cyclonedds.builtin`.
- `InstanceState`, `Policy`, `Qos`, `ReadCondition`, `SampleState`, `ViewState` from `cyclonedds.core`.
- `Domain`, `DomainParticipant` from `cyclonedds.domain`.
- `IdlStruct` from `cyclonedds.idl`; `array`, `bounded_str`, `sequence`, `uint8` from `cyclonedds.idl.types`.
- `InvalidSample` from `cyclonedds.internal`; `DataReader` from `cyclonedds.sub`; `Topic` from `cyclonedds.topic`.

### Configs (R13)

`pick_config(environ) -> str | None`, in `dds_config.py` with `interface_config` and `LOCALHOST_XML`:

| Environment | Result |
|---|---|
| `CYCLONEDDS_URI` set and not empty | `None`. The Cyclone library reads the variable itself, and the observer adds nothing |
| otherwise, `ROS_AUTOMATIC_DISCOVERY_RANGE` is `LOCALHOST` or `ROS_LOCALHOST_ONLY` is `1` | `LOCALHOST_XML` |
| otherwise | `None` |

When `pick_config` returns XML, the observer creates `Domain(domain_id, config)` before the participant.

`interface_config(names: list[str]) -> str` builds a Cyclone config that binds the observer to the named interfaces:

- `<General><Interfaces>` holds one `<NetworkInterface name=.../>` per name, and one `<NetworkInterface
  address=.../>` per IPv4 entry (`address.is_ipv4`, R435 in [SPEC-scan.md](SPEC-scan.md)). The value is quoted with
  `xml.sax.saxutils.quoteattr`, so any text stays valid XML. Cyclone bound to a name keeps the interface's first IPv4
  address and announces only that one. On the owner's laptop `enp7s0` holds `192.168.112.100/24` and then
  `192.168.123.222/24`, and the Unitree B2 is `192.168.123.161`: bound to `enp7s0`, the observer saw the robot's 14
  participants and 0 of its endpoints; bound to the address `192.168.123.222`, 142 endpoints
  ([ADR-068](../docs/decisions/ADR-068-address-names-an-ipv4-address.md)).
- `<Discovery>` holds `<ParticipantIndex>none</ParticipantIndex>` and `<MaxAutoParticipantIndex>32</MaxAutoParticipantIndex>`.
  The observer takes no participant index ([ADR-012](../docs/decisions/ADR-012-no-participant-index.md)).
- With `lo` among the names, `<Discovery>` also holds `<Peers><Peer Address="localhost"/></Peers>`: `lo` carries no
  multicast, so a system bound to it is found only by unicast pings to its participant-index ports
  ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)).
- With `lo` among the names, `<Discovery>` also holds
  `<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval>`. Without an index, a
  process that starts later cannot find the observer, so the observer keeps pinging every index port each second
  ([ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md)).

`LOCALHOST_XML` is `interface_config(["lo"])`. Its value:

```xml
<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces></General><Discovery><ParticipantIndex>none</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex><Peers><Peer Address="localhost"/></Peers><InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval></Discovery></Domain></CycloneDDS>
```

History of the localhost XML:

| When | XML | Note |
|---|---|---|
| `skeleton` spec | `<CycloneDDS><Domain><General><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex><Peers><Peer Address="localhost"/></Peers></Discovery></Domain></CycloneDDS>` | Measured through `CYCLONEDDS_URI` in spike 1. Default interface, takes an index |
| 2026-11-19, committed with the owner's go | `interface_config(["lo"])`: bound to `lo`, `localhost` peer, `ParticipantIndex none`, no `AllowMulticast` element | Cost if wrong: a system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` that is reachable only off `lo` would be missed; none is known |
| 2026-11-21, committed with the owner's go ([ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md)) | adds `InitialLocatorPruneDelay inf` and `SPDPInterval 1 s` | S9 checks it. `roslurk env` and the export line of `dump` print this XML, so their output changes too ([SPEC-cli.md](SPEC-cli.md)) |

The reason, from the code comment: with Cyclone's defaults the pings to silent ports stop, and nodes started 3 s
after the observer were never seen in 90 s. With no pruning but the default interval they took 27 s. With both
settings, 1.2 s. Those three numbers have no run log and were not measured again; S9 checks the end result: both late
nodes seen within 10 s (1 passed in 6.5 s on 2026-11-21).

The callers that pass a config: `cli.dds_config` (R105 in [SPEC-cli.md](SPEC-cli.md)), `serve`, and `scan.probe`
(R132 in [SPEC-scan.md](SPEC-scan.md)).

### Systems bound to `lo` (finding, 2026-11-19)

The owner's b2 simulation binds Cyclone to `lo` (`B2_IFACE=lo`; its `scripts/dds.sh` sets `NetworkInterface name="lo"`,
`AllowMulticast spdp` and no peers). `lo` has no MULTICAST flag. So its participants sit on the participant-index ports
26660 to 26679 (indices 0 to 9), and nothing listens on the multicast port 26650. Measured with `roslurk dump` on domain 77:

| roslurk config | Found |
|---|---|
| none (default interface) | nothing |
| b2's own `CYCLONEDDS_URI` | nothing |
| `skeleton` localhost XML (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) | nothing |
| `lo` interface + localhost peer + `ParticipantIndex auto` | 9 participants, 25 nodes, 48 topics |
| `lo` interface + localhost peer + `ParticipantIndex none` | 9 participants, 25 nodes, 48 topics; roslurk on random port 60922, no index slot used |

The risk in the `skeleton` XML: `ParticipantIndex auto` takes a free index slot. A system on Cyclone's default 10 slots
(b2 had 9 taken) then cannot start one more node while roslurk is attached. The fix, `interface_config(["lo"])`, was
applied with the owner's go. All 9 slow tests passed again, S5 included (C1 20.1 s, C2 1.76 ms).

### Facts the design relies on

| Fact | Tag |
|---|---|
| A Cyclone DDS participant from PyPI `cyclonedds` 11.1.0 on Python 3.12 read Fast DDS 2.14.7 and Cyclone 0.10.5 nodes: node names, topics, types, QoS | measured, spike 1 |
| `ReadCondition(reader, InstanceState.Alive \| SampleState.Any \| ViewState.Any)` with `reader.read(N, condition)` returns the alive set. A node stopped with SIGINT left the set in 0.2 s. A Cyclone node stopped with SIGKILL left it in 6.2 s | measured, 2026-11-19 |
| Two fresh nodes were both in the alive set 0.2 s after the observer started. Node names arrived within 3.0 s | measured |
| With `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` a default observer found nothing. With the `skeleton` localhost XML set through `CYCLONEDDS_URI`, it found both nodes in 3.0 s | measured, spike 1 |
| A Fast DDS talker frozen with SIGSTOP left the alive set after 19.7 s, and the `ros_discovery_info` reader then returned one `InvalidSample`. After SIGCONT the talker was alive again in 0.2 s and did not send its node names again in the next 30 s. A Cyclone listener left after 8.3 s and sent its node names again 1.2 s after SIGCONT | measured once, 2026-11-19 |
| `Domain(domain_id, config)` applies the config. With localhost-range nodes on domain 72, `dump` without the config found `[]`; with `Domain(72, xml)` it found `/listener` and `/talker`. The fallback, setting `os.environ["CYCLONEDDS_URI"]` before the participant, was not needed | read from the signature first; measured, `skeleton` step 2 |
| The observer did not appear in `ros2 node list` | measured, spike 1; S1 checks it |
| The 16-byte gids in `ros_discovery_info` equal the DDS GUIDs of the endpoints, for Fast DDS and for Cyclone | measured on Jazzy, spike 1: every endpoint mapped to its node |
| A Humble process sends 24-byte Gids, a GUID and 8 zero bytes, under the same type name. Iron and later send 16 bytes | measured on 7 live Fast DDS processes, 2026-11-30; the sizes per distro and Cyclone's zero bytes were read in the ROS sources |
| A Jazzy process with no node left sends 24 bytes, CDR header included, with Fast DDS and with Cyclone | measured on domain 72, 2026-11-30 |
| The reader of the 16-byte type hands a Humble message to `deserialize` whole: 428 to 4220 bytes | measured, 2026-11-30 |
| `str(policy)` of a QoS policy reads `Policy.Reliability.Reliable(...)`, `Policy.Durability.Volatile` or `Policy.History.KeepLast(depth=10)` | measured, spike 1 output |
| The `ros_discovery_info` reader works with `Policy.History.KeepAll`, so the fallback `KeepLast(1000)` was not needed. Spike 1 ran with `KeepLast(100)` | measured, `skeleton` step 2 |
| With `CYCLONEDDS_URI` set, `pick_config` returns `None` and the Cyclone library reads the variable itself | read in `dds_observer.py`; the effect was measured in the `skeleton` slice |
| With an `eno1`-only `CYCLONEDDS_URI` in the shell, an observer given the interfaces `lo,eno1` still found all 25 nodes on domain 77 | measured 2026-11-19 |
| A system bound to `lo` sends no multicast. An observer with `interface_config(["lo"])` reads it | measured 2026-11-19 and 2026-11-20 |

The research behind these facts (the DDS graph without ROS, node names in `ros_discovery_info`, frozen processes,
process IDs, the participant index, one participant on several interfaces) is in
[../docs/research/discovery.md](../docs/research/discovery.md). The spike 1 results are in
[../docs/research/spikes.md](../docs/research/spikes.md).

### Hosts and footprint

- The graph covers every participant the observer reaches on the network. DDS nodes carry their process name, PID and
  host name in discovery, so those show for any host. Executable path and files would cover only nodes on the viewer's
  machine. rmw_zenoh nodes carry no PID; from `zenoh` the observer reads it from the router's admin space and this
  host's TCP socket table, when this host's user owns the process (R1117). From `release`, the program of a process on roslurk's own host is read from
  `/proc` (Programs of local processes, below).
- The DDS observer takes no participant index. An index would fill one of the watched system's slots, and that system could
  then fail to start one more node ([ADR-012](../docs/decisions/ADR-012-no-participant-index.md)).

### Programs of local processes (R924 to R927, `release`)

Specified 2026-11-30. The rulings are [ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md)
(the `local` section of the snapshot, schema 2), [ADR-104](../docs/decisions/ADR-104-program-words-by-default.md)
(the program words, the cut and the escapes) and
[ADR-105](../docs/decisions/ADR-105-program-checked-by-process-name.md) (the process-name check), each proposed and
open for the owner. The wire form is in [SPEC-snapshot.md](SPEC-snapshot.md) (R921). Reading `/proc` is local and
read-only: it adds nothing to the watched system ([ADR-001](../docs/decisions/ADR-001-observe-only.md)).

Words:

| Word | Meaning |
|---|---|
| program | What one process runs: its program file (`exe`) and the words of its command line that name it (`argv`) |
| program words | `argv[0]`, and `argv[1]` too when the last path part of `argv[0]` starts with `python` and `argv[1]` does not start with `-` |
| local participant | A participant whose `host` is the observer's host name and whose `pid` is known: ADR-091's own-host rule |

**Who is read.** `stale.Processes` says where an observer's processes run and how to look at one of them:

```python
@dataclass(frozen=True)
class ProcFacts:
    exe: str | None                # the target of /proc/PID/exe
    argv: tuple[str, ...]          # the words of /proc/PID/cmdline
    comm: str | None               # /proc/PID/comm without its newline

@dataclass(frozen=True)
class Processes:
    host: str
    alive: Callable[[int], bool]
    read: Callable[[int], ProcFacts | None] = read_nothing   # gives None for every PID
    def local(self, participant: Participant) -> bool: ...   # host equal, pid not None
```

- `Processes.local` is the one own-host rule. `StaleLook` (R810 of [SPEC-web.md](SPEC-web.md)) and
  `LocalPrograms` both call it.
- `host.local_processes()` gives `Processes(socket.gethostname(), host.pid_alive, host.read_proc)`.
- `host.processes_of(observer)` gives the observer's own `processes` when it has one, else `local_processes()`. The
  CLI (R928) and the server's hub (R931) call it. `FakeObserver` carries `fake-host`, the scenario's `ended` and
  its `programs` (R927).

**Reading one PID (R924).** `host.read_proc(pid) -> ProcFacts | None` reads three files under `host.PROC`
(`/proc`):

- `exe`: `os.readlink` of `PID/exe`, or None on any `OSError`. Linux closes it to other users (`PermissionError`)
  and gives `ENOENT` for a kernel thread or a zombie.
- `argv`: the first 4096 bytes of `PID/cmdline`, split at each NUL byte, with the empty word after the last NUL
  dropped; `()` on any `OSError`. Linux leaves it open to every user. 4096 bytes hold more than the cut keeps.
- `comm`: `PID/comm` without its final newline, or None on any `OSError`.
- It returns None when all three gave nothing, and raises nothing.
- Each text passes `programs.ascii_text(raw: bytes) -> str`: the bytes are decoded as UTF-8 with
  `surrogateescape`; a printable ASCII character stays, but `\` becomes `\\`; a control character or a byte that is
  not UTF-8 becomes `\xNN`; any other character becomes `\uNNNN` or `\UNNNNNNNN`.

**Keeping a program (R925).** `programs.program_of(participant, facts, cmdline=False) -> Program | None`:

1. With `facts` None, it keeps nothing.
2. When the participant announces a process name, it keeps the program only when the last path part of that name
   equals the last path part of `argv[0]`, or the name's first 15 characters equal `comm`. Cyclone takes its name
   from `argv[0]`; the kernel cuts `comm` to 15 bytes, and names a script run by its `#!` line by the script.
3. When the participant announces none (Fast DDS), there is no check.
4. It cuts `exe` and `argv` (R926). When `exe` is None and `argv` is empty, it keeps nothing.

`programs.LocalPrograms(processes, cmdline=False)` holds the answers of one feed:

- `local(snapshot) -> Local` gives `Local(processes.host, programs)`, with the kept program of each local
  participant, sorted by participant id.
- It calls `processes.read` once per participant id and keeps the answer, None included, while the id stays in the
  snapshots it is given. An id that leaves is forgotten.
- `stamp(snapshot) -> Snapshot` gives the snapshot with that section in `local`.

`programs.with_local(snapshot, processes, cmdline=False)` stamps one snapshot with a new `LocalPrograms`: the CLI's
one read.

**Program words and the cut (R926).** `programs.program_words(argv, cmdline=False)` gives the program words, or
every word with `cmdline`. `programs.bounded(words)` then keeps words while the words joined by one space hold at
most `ARGV_MAX` = 512 characters; the first word that does not fit is cut so that the text with `...` added still
fits, and no later word stays. A cut with no room left for one character and `...` drops that word. `exe` is cut by
the same rule, as one word.

What is guaranteed, and what is not:

| Case | The snapshot holds |
|---|---|
| A Cyclone participant whose PID now runs another program | No program: `argv[0]` and `comm` differ from its name |
| A Python node on Cyclone (`__ProcessName` is `python3`, `comm` the script's name) | Its program: the interpreter, and the script as the second word |
| A Fast DDS participant (no process name) | The program that runs its PID now, unchecked. Wrong after a PID reuse inside its lease, or for a node in a container that announces this host's name: not tested |
| A process of another user | Its program words; `exe` null |
| A process that ended, or a zombie | No program |
| A participant on another host, or with no PID | No program, and no read |
| A host with no `/proc` | No program: every read gives None |

### `FakeObserver(path, clock=time.monotonic)` (R15)

- The constructor reads the scenario file. Its `source` is `FAKE_SOURCE`, `Source("fake", None)`, and its `address`
  is None: a scenario file names no domain and no interface. It builds the frames
  with `scenario.frames` ([SPEC-snapshot.md](SPEC-snapshot.md) has the file format).
- `start(on_change, *, thread=True)` stores the start time from `clock`. With `thread=True` it starts a daemon thread
  named `fake-observer` that calls `poll()` every `POLL_SECONDS` = 0.05 s. With `thread=False` the caller drives
  delivery through `poll()`; F14 does this and never sleeps.
- `poll()` computes the seconds since start. If `loop_seconds` is a number other than 0, it takes that time modulo
  `loop_seconds`, so the frames restart. With `loop_seconds` null the last frame holds. The current frame is the last
  one whose `at` has passed; before the first frame it is the empty graph. `poll()` delivers the current frame if it
  differs from the last delivered one.
- `stop()` sets the stop event and joins the thread.
- `roslurk serve --source fake:PATH` uses it ([SPEC-cli.md](SPEC-cli.md), [SPEC-web.md](SPEC-web.md)).
- Its `processes` is `Processes("fake-host", alive, read)`. `alive` follows the scenario's `ended` section;
  `read(pid)` gives the scenario's `programs` entry of that PID as a `ProcFacts`, and None for a PID it lacks (R927,
  `release`). The section's form is in [SPEC-snapshot.md](SPEC-snapshot.md) (Scenario files).
- From R1071 (`release`), for the bundled demo (R1074 of [SPEC-cli.md](SPEC-cli.md)):
  - `processes` names the scenario's `host` (R1070 of [SPEC-snapshot.md](SPEC-snapshot.md)), `fake-host` by default.
  - With `loop_seconds`, `alive` reads the time inside the loop, as `poll()` does: a PID that ends at 40 s runs again
    at the start of each loop.
  - A scripted topic whose writers in the last delivered frame all belong to ended processes reads as a tap that
    gets nothing: `hz` None and no newest sample. `matched` stays, as the writer stays announced, so `serve` reads it
    `silent`. A topic with no writer in that frame, as before the first `poll()`, counts by its script as before.

The `thread` keyword is a ruling of `skeleton` step 3: the spec gave no way to start the clock without the thread.
Cost: one extra keyword argument outside the `Observer` protocol.

### Topic taps (R301 to R305, `inspect`)

Specified and built 2026-11-22. The decision is [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md);
the numbers come from the inspect spike (`spikes/inspect/RESULT.md` on the branch `spike/inspect`). The server decides
which topics to tap ([SPEC-web.md](SPEC-web.md), R311). The observer only opens, reads and closes what it is told.

Words:

| Word | Meaning |
|---|---|
| tap | One best-effort DDS reader on one ROS topic, on the observer's own participant. It keeps each message's received bytes |
| wanted set | The taps the caller asks for: ROS topic name to its tap spec |
| tap spec | `TapSpec(ros_type, selected=False)`: the topic's ROS type, and whether a page selected the topic (`True`) or only shows it in its canvas window (`False`). Nothing reads `selected` yet: it makes room for a selected tap's own durability and samples (audit item P5) |
| tap report | What the taps read so far: per topic its rate, bytes, matched writers and type hashes, and its newest sample |
| RIHS01 hash | The type hash of REP 2011, `RIHS01_` and 64 hex digits. Iron and later writers announce it in USER_DATA |

The interface, in `observer.py` (standard library only), beside the `Observer` protocol. The `Observer` protocol does
not change: `scan` and `cli.observe` never tap.

```python
@dataclass(frozen=True)
class TapSpec:
    ros_type: str                 # the topic's ROS type, the first in the snapshot
    selected: bool = False        # True for a page's selected topic, False for a topic only in a canvas window

@dataclass(frozen=True)
class TapState:
    hz: float | None              # None until two samples with different times lie in the window
    bytes_per_s: float
    mean_size: float              # bytes per sample in the window; 0 with no sample
    received: int                 # samples since the tap opened
    matched: int                  # writers the reader matched
    type_hashes: tuple[str, ...]  # RIHS01 hashes the matched writers announce; sorted, distinct
    opened_at: float              # monotonic seconds

@dataclass(frozen=True)
class TapReport:
    at: float                                   # monotonic seconds
    taps: Mapping[str, TapState]                # by ROS topic name
    newest: Mapping[str, tuple[int, bytes]]     # topic -> (received count at that sample, its bytes)

class TopicTaps(Protocol):
    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None: ...   # the whole wanted set, every time
    def tap_report(self) -> TapReport: ...
```

`DdsObserver` taps (R301, R302):

- `DdsObserver.set_taps` and `tap_report` forward to the observer's `_DdsTaps` (`dds_taps.py`). It owns the lock, the
  wanted set, the open taps, the announced type ids, the fetched reader types, the `.msg` texts and the taps thread;
  the graph thread hands it the announced type ids each tick (`announce`), and `start` and `stop` hand it the
  participant and take it back, its readers first.
- `set_taps(wanted)` stores the wanted set under a lock and returns at once. It may be called from any thread. The
  first call with a non-empty set starts one daemon thread named `dds-taps`; `start` and the discovery tick do not
  change.
- Every `TAP_SECONDS` = 0.02 s (the spike's polling period) the taps thread:
  1. opens a reader for each wanted topic that has none, and drops the reader of each topic no longer wanted. A tap
     whose wanted ROS type differs from the one it was opened for is dropped and opened again with the new type in
     the same poll; a change of `selected` alone keeps the tap and its counts (R608). The pure function
     `plan_taps(wanted, opened, announced) -> (drop, open)` decides both lists from the wanted set, each open tap's
     spec and type id, and the announced type ids;
  2. calls `take(N=1000)` on each reader. Each sample that is received bytes counts in that topic's `RateCounter`
     with the take time and its length, and becomes the topic's newest sample. An `InvalidSample` is skipped;
  3. once per second per tap, reads `get_matched_publications()` and, for each handle,
     `get_matched_publication_data(handle)`; `matched` is the count, `type_hashes` the parsed USER_DATA of each.
- A reader reads the DDS topic `rt` plus the ROS name (`/chatter` gives `rt/chatter`), with a reader type made for
  the topic's DDS type name (`names.dds_type`). The reader type is an `IdlStruct` with that `typename`, no field,
  and a `deserialize` that returns the received bytes. One reader type per DDS type name, kept for the life of the
  observer. A topic whose writer announces an XTypes type gets that type instead (R338, "The writer's own type"
  below).
- The reader type has no field because Cyclone checks each received message against the reader type's layout before
  Python sees it, and drops a message that does not fit (R334; the cause is under "The layout check" below). A
  layout with no field reads no byte of the message, so every message fits.
- Reader QoS: `Policy.Reliability.BestEffort`, `Policy.Durability.Volatile`, `Policy.History.KeepLast(1000)`
  (the spike's `rate.py`, exact at 1000 msg/s per topic). For a *large type* (the list in Q12 of
  [SPEC-web.md](SPEC-web.md)) the depth is `KeepLast(4)`, so a stalled thread holds at most four images.
- A tap of a topic whose type name has no `/msg/` part (a service or action type) is ignored.
- `tap_report()` returns a copy under the lock, with `at` from `time.monotonic()`.
- `stop()` stops the taps thread too and drops every reader before the participant.
- The discovery tick never shows a tap: a tap lives on the observer's own participant, and R11 skips every endpoint of
  its GUID. The page learns of the taps from the server's `rates` message, not from the snapshot.
- If one poll raises, the thread logs `tap poll failed` (logger `roslurk.dds_taps`) and goes on.

The layout check (R334, found 2026-11-23). The owner watched the live PAL robot sim with `serve --on 77:lo`,
selected topics and saw no message. The `serve` terminal printed one Cyclone line per dropped message:
`deserialization rt/joint_trajectory_controller/controller_state/control_msgs::msg::dds_::JointTrajectoryControllerState_
failed (for reasons unknown)`.

- The cause, read in the `cyclonedds` 11.1.0 source. For each received message, `serdata_from_common`
  (`clayer/pysertype.c`, line 277) calls `ddspy_serdata_populate_key`, which at line 195 runs `dds_stream_normalize`:
  Cyclone walks the bytes by the reader type's layout, and returns no sample when they do not fit. The core then
  logs the line above (`ddsi_receive.c`, line 2104) and the reader never gets the message. The Python `deserialize`
  of the reader type runs only later, on `take`, so it cannot prevent this.
- The first reader type had one field, `data: sequence[uint8]` (the spike's `raw_type`). Cyclone read the first
  four bytes of each message as that sequence's length. A message that starts with a `std_msgs/Header` starts with
  the stamp's seconds: 1 795 446 452 on a live system, more than the bytes that follow, so the message was dropped.
- The old tests passed by chance. A `std_msgs/String` is a length and that many bytes, the same layout. The
  `ros2 topic pub` of S302 leaves the stamp at 0, a valid empty sequence; bytes after the last field are not
  checked.
- Reproduced on the bench before the fix (domain 72, 8 s, 20 Hz each): a Cyclone `sensor_msgs/msg/Imu` and a Fast
  DDS `geometry_msgs/msg/PoseStamped`, both with the stamp set, gave `matched` 1 and `received` 0, and 279
  `deserialization ... failed` lines; a `JointState` with the stamp at 0 gave 146 messages.
- The check also swaps a big-endian message to the host's byte order by the layout, then sets the header's
  byte-order flag to the host's (`pysertype.c`, lines 198 and 199). With no field nothing is swapped, but the flag
  still changes (Known risks).

The writer's own type (R338, R339, found 2026-11-23). The owner clicked `/lowstate` of a live Unitree B2 and saw no
message. The Unitree SDK is plain Cyclone DDS, and its writers announce their XTypes type in discovery, as no ROS
writer does. Cyclone then checks a typed reader against the writer field by field, and refused the type with no
field: `assignability check failed ... required member match is missing`. Every tap read `matched` 0.

- Each discovery tick, the observer keeps one type id per DDS topic: the `type_id` of the alive writer with the
  smallest GUID that announces one. A writer with no type id adds nothing. The pure function
  `announced_types(typed)` picks them from the `(GUID, DDS topic, type id)` of each writer that announces one.
- When a tap opens on a topic with a type id, its reader type is the writer's own type:
  `cyclonedds.dynamic.get_types_for_typeid(participant, type_id, 2 s)`, with its `deserialize` set to return the
  received bytes. One reader type per type id, kept for the life of the observer. A fetch that raises logs `no type
  from the writer of TYPE` and leaves the tap with the type that has no field.
- A tap whose type id differs from the topic's current one is dropped and opened again in the same poll. So a tap
  opened before its writer was discovered reopens with the writer's type, and its counts start again.
- The fetch sends the writer's process a DDS type lookup request (`DCPSTypeLookupRequest`). Cyclone already sent
  such requests for a tap of the type with no field, to run the check that failed. It changes no state in the
  watched process and adds no node, topic or writer.
- `msg_texts(struct)` spells a fetched type and each struct it nests as ROS `.msg` texts, sorted by ROS type, or
  returns None when one part has no `.msg` spelling. The rules:

  | XTypes part | `.msg` text |
  |---|---|
  | `int8` to `uint64`, `float32`, `float64`, `byte`, `char` | the same word |
  | `bool`, `string`, Python `float`, Python `int` | `bool`, `string`, `float64`, `int64` |
  | `bounded_str[N]` | `string<=N` |
  | `array[T, N]`, `sequence[T]`, `sequence[T, N]` | `T[N]`, `T[]`, `T[<=N]` |
  | a struct named `pkg::msg::dds_::Name_` (or with dots) | `pkg/Name`, and its own text |
  | a `typedef` | its subtype |
  | an enum, a union, an optional, an array of arrays, a mutable struct, a name with no `::msg::` | none: `msg_texts` returns None |

  Final and appendable structs only: XCDR1 lays them out field after field, as the page's decoder reads. Constants do
  not travel in an XTypes type, so the texts have none.
- `tap_report()` carries the texts in `definitions`, by ROS type, for every type fetched so far whose root type is
  the ROS type asked for.

On the B2 (2026-11-23): `/lowstate` read 100 samples of 1180 bytes in 2 s and `/sportmodestate` 516 bytes, both with
the encapsulation header `00010000`. The live `SportModeState` ends with `PathPoint[10] path_point`; the robot's
backup `.msg` said `PathPoint path_point`, and `~/b2_ws/install` had no such field.

The type hash (R304). `type_hash(user_data: bytes) -> str | None` in `dds_taps.py` reads USER_DATA as
`key=value;` pairs, as Jazzy writes it (`typehash=RIHS01_df668c...;`), and returns the `typehash` value when it is
`RIHS01_` and 64 lowercase hex digits; else None.

The rate counter (R303). `RateCounter(window=5.0)` in `rates.py`:

- `add(at, size)` keeps `(at, size)`; `state(now, opened_at)` first drops each sample with `at <= now - window`.
- `hz`: with two or more kept samples and `last > first`, `(n - 1) / (last - first)`. Else, when the counter has seen
  two samples at different times and the newest is under 30 s old, `1 / (newest - the one before)`, so a topic slower
  than one message per window still reads. Else None.
- `bytes_per_s`: the kept sizes summed, over `min(window, now - opened_at)`; 0 when that span is 0.
- `mean_size`: the kept sizes summed over `n`; 0 with no sample.
- Samples of one take share one time. At 1000 Hz and 20 ms polling, that is about 20 samples per time, and the
  window still holds about 250 distinct times.

`FakeObserver` taps (R305) follow the `taps` section of the scenario file ([SPEC-snapshot.md](SPEC-snapshot.md),
R309), on the observer's clock, with no thread of their own:

- `set_taps(wanted)` keeps `opened_at` = the clock for each new topic and forgets a topic no longer wanted.
- `tap_report()` computes from the clock. For a scripted topic, `received` = `floor((now - opened_at) * hz)`;
  `hz` is the scripted `hz` once `received` is 2 or more, else None; `mean_size` is the sample size;
  `bytes_per_s` = `hz * size`; `matched` and `type_hashes` are as scripted. The newest sample is file
  `(received - 1) % len(files)` of the script, or `size` zero bytes when the script names no file.
- A script with `matched` 0 reports `received` 0, `hz` None, no newest sample and `bytes_per_s` 0, as a tap that
  matched no writer reads, so the server marks it `unmatched` (ruling, step `taps`).
- An unscripted topic reports `matched` 1, `received` 0 and `hz` None, so it reads as silent once old enough.
- The clock and `thread=False` of F14 serve F303, which never sleeps.

### Bench (`tests/slow/bench.py`)

- `Bench(domain)` is a context manager. `start(package, executable, rmw, extra_args=(), env=None) -> Popen` starts
  `sys.prefix/lib/<package>/<executable>` with `ROS_DOMAIN_ID` and `RMW_IMPLEMENTATION` set in the child environment.
  `stop(process, sig=SIGINT)` signals one process, then sends SIGCONT so a frozen process acts on the signal, waits 5 s
  and kills it if needed. `stop_all()` stops every process the bench started; leaving the block calls it.
- The bench keeps its `Popen` objects and stops only those.
- It raises `ValueError` for domain 0. The default domain is 71; `ROSLURK_BENCH_DOMAIN` overrides it.
- `python -m tests.slow.bench up --domain N` starts a Fast DDS `demo_nodes_cpp/talker` and a Cyclone
  `demo_nodes_cpp/listener` and waits. Ctrl-C stops both. SIGTERM stops both too (ruling, `skeleton` step 2): a first
  try with `pkill -f` matched pixi as well and left one listener, which was then stopped by PID.
- `FAST` is `rmw_fastrtps_cpp`; `CYCLONE` is `rmw_cyclonedds_cpp`. A bench node runs on Cyclone unless its test row
  names Fast DDS.
- `inspect` adds `Bench.pub(topic, type, values, rate, rmw)`: it starts `ros2 topic pub -r RATE` in the bench
  environment, as the spike's `pubs.py` did, and stops it like every bench process.

### Distributions (R1001, R1002, R1005, R1007, `distros`)

Specified and built 2026-11-30. Every number below is from the distro bench of that day, on one host.

The installs:

| Distribution | Install | Fast DDS | Cyclone DDS | `rmw_fastrtps_cpp` | `rmw_cyclonedds_cpp` | `rclcpp` | `rmw_dds_common` |
|---|---|---|---|---|---|---|---|
| Humble | pixi `bench-humble`, `robostack-humble` | 2.6.12 | 0.10.5 | 6.2.11 | 1.3.6 | 16.0.23 | 1.6.0 |
| Iron | Docker `roslurk-bench-iron`, from `ros:iron-ros-base` and the final Iron apt snapshot | 2.10.6 | 0.10.5 | 7.1.4 | 1.6.0 | 21.0.8 | 2.0.1 |
| Jazzy | pixi `bench`, `robostack-jazzy` | 2.14.7 | 0.10.5 | 8.4.4 | 2.2.4 | 28.1.22 | 3.1.1 |
| Kilted | pixi `bench-kilted`, `robostack-kilted` | 3.2.5 | 0.10.5 | 9.3.5 | 4.0.3 | 29.5.11 | 5.0.0 |
| Lyrical | pixi `bench-lyrical`, `robostack-lyrical` | 3.6.2 | 11.0.1 | 9.4.10 | 4.1.5 | 32.0.3 | 6.0.0 |
| Rolling | pixi `bench-rolling`, `robostack-rolling` | 3.6.2 | 11.0.1 | 9.6.0 | 4.2.1 | 33.1.0 | 6.1.2 |

A demo node started with no `RMW_IMPLEMENTATION` was a Fast DDS participant in all six.

What differs between them, as roslurk sees it. `tests/slow/test_distros.py` holds the same facts as `FACTS`, and each
test asserts both sides of a difference:

| Fact | Humble | Iron | Jazzy | Kilted | Lyrical | Rolling |
|---|---|---|---|---|---|---|
| Gid bytes in `ros_discovery_info` (R609; read in the ROS sources for ADR-093, and the node names read on all six) | 24 | 16 | 16 | 16 | 16 | 16 |
| A writer announces `typehash=RIHS01_...` | no | yes | yes | yes | yes | yes |
| A service writer also announces `sertypehash=` | no | no | no | no | yes | yes |
| Each node serves `get_type_description` | no | yes | yes | yes | yes | yes |
| A Fast DDS writer announces an XTypes type | no | no | no | yes; Cyclone refuses it when it holds a sequence | yes | yes |
| A Cyclone writer announces an XTypes type | no | no | no | no | yes | yes |
| Fast DDS announces host and PID | neither | name, PID | name, PID | machine ID, PID | machine ID, PID | machine ID, PID |
| Cyclone announces host, PID and process name | yes | yes | yes | yes | yes | yes |
| The demo talker's `/chatter` | `std_msgs/msg/String` | the same | the same | the same | `example_interfaces/msg/String` | the same as Lyrical |
| The action tutorial's `/fibonacci` | `action_tutorials_interfaces/action/Fibonacci` | the same | the same | `example_interfaces/action/Fibonacci` | the same as Kilted | the same |
| The variable that keeps a system on its host | `ROS_LOCALHOST_ONLY=1` | `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | the same | the same | the same | the same |
| An observer bound to `lo` reads such a system | both vendors | both | both | both | Fast DDS only | Fast DDS only |

The same on all six: the DDS names of topics, services and actions (`rt/`, `rq/...Request`, `rr/...Reply`,
`.../_action/...`), so `classify_topic` and the action rule of `assemble` did not change; the QoS of `/chatter`,
reliable and volatile on both ends; and the three errors of `doctor` on the pairs that never deliver. No service-event
topic exists by default: service introspection is off. The hide rule of `query.py` kept exactly `/add_two_ints`
and `/fibonacci` of the two demo servers, and hid `/rosout`, `/parameter_events`, the parameter services and
`get_type_description` (S1002).

Readers that announce no type (R1001, [ADR-111](../docs/decisions/ADR-111-readers-announce-no-type.md)):

- XTypes is the DDS standard by which an endpoint announces the layout of its type. When a reader and a writer both
  announce one, Cyclone matches them only after it fetched the writer's type and found the two assignable; when
  either announces none, it compares the type names alone (`ddsi_qos_match_mask_p`).
- Before the change, on Kilted: the `ros_discovery_info` reader matched 1 writer of 3 and no Fast DDS node had a
  name; a tap on a Fast DDS `JointState` or `TFMessage` matched 0 writers.
- `dds_readers.name_matched_reader(participant, topic, qos)` creates a reader while the two sizes of the binding's
  type information read zero, then puts them back. It finds them in the binding's struct by the address of the
  Python type, two words before the first pointer, and checks both sizes and the bytes behind both pointers. With
  no match it returns a plain reader and logs one warning for the process. A lock lets one reader be created at a
  time.
- The `ros_discovery_info` reader and each tap reader of the type with no field are created this way. A tap reader
  of a type fetched from a writer is a plain reader.

A ROS writer's type is not fetched (R1002, [ADR-112](../docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md)):

- `takes_announced_type(type_id, user_data)` in `dds_taps.py` is true when `type_id` is not None and `user_data`
  holds no RIHS01 `typehash`. The discovery tick hands `announced_types` only the writers for which it is true. So
  "The writer's own type" above (R338) applies to a writer that announces no ROS type hash, such as the Unitree
  SDK's.
- Measured before the change on Lyrical with Fast DDS: each fetch took 2.0 s; two taps opened 2.0 s and 4.0 s after
  they were asked for, and a 20 Hz topic read 40.1 Hz, then 29.9 Hz. After: both opened at once and read 20.0 Hz.

The two configs for a system kept on its host (R1005,
[ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)):

- `LOCALHOST_XML` is `interface_config(["lo"])`, as before. `pick_config` returns it for `ROS_LOCALHOST_ONLY=1`.
- `RANGE_XML` binds no interface, sets `AllowMulticast` to `false`, and has the same `Discovery` part:
  `ParticipantIndex` `none`, `MaxAutoParticipantIndex` 32, the `localhost` peer, `InitialLocatorPruneDelay` `inf`
  and `SPDPInterval` `1 s`. `pick_config` returns it for `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, whatever
  `ROS_LOCALHOST_ONLY` says.
- With `CYCLONEDDS_URI` set, `pick_config` returns None, except for a URI that `shell_config` wrote (R1004 in
  [SPEC-cli.md](SPEC-cli.md)): it returns that config with `InitialLocatorPruneDelay` back.
- Measured, nodes started 3 s after the observer: `RANGE_XML` read the Fast DDS talker and the Cyclone listener of a
  range system on Iron, Jazzy, Kilted, Lyrical and Rolling; `LOCALHOST_XML` read both of Humble's
  `ROS_LOCALHOST_ONLY=1` system (S1006).
- Not changed: an address that names `lo`, and the scan's probe. On Lyrical and Rolling they read the Fast DDS
  nodes of a range system and not its Cyclone nodes (S1012 asserts it; Task 229).

The bench per distribution (R1007, [ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md)):

- `ROSLURK_DISTRO` names the install whose nodes `Bench` starts: `humble`, `jazzy`, `kilted`, `lyrical` or `rolling`
  for a pixi environment, `iron` for the Docker image. `bench.ros_install()` returns it once per process. Unset, it
  is the running interpreter's own environment, with `ROS_DISTRO` as its name.
- For a pixi environment, the install's environment is this process's own plus what
  `pixi shell-hook --locked --json -e ENVIRONMENT` prints; pixi installs a missing environment first. A node is
  started as `<prefix>/lib/<package>/<executable>`, `ros2` as `<prefix>/bin/ros2`.
- For Iron, each program is one `docker run --rm --network host --pid host --ipc host --user UID:GID` of the
  image, with only the variables the bench passes and `HOME=/tmp`. The node's PID is the container's
  `State.Pid`; `stop` signals the `docker run` client, which passes SIGINT on, then removes the container.
- `Bench.pid(process)` gives the PID the node announces, and `Bench.ros2(*args, rmw=None, env=None)` runs the
  install's `ros2` to its end.
- `pixi run test-distro DISTRO` is `ROSLURK_DISTRO=DISTRO pytest tests/slow -m distro`, in the default environment.
  `pixi run bench-iron-image` builds the image. `pixi run -e bench test-slow` also runs the `distro` tests, on
  Jazzy.
- The `distro` tests use domain 73.

### Zenoh observer (R1104 to R1117, `zenoh`)

Specified 2026-12-01. The owner: "orchestrate full zenoh support for roslurk ... in bev_ws". The owner's stack runs
on `rmw_zenoh_cpp` 0.2.13 (Jazzy) in Docker with `network_mode: host`, on domain 80, with one router `rmw_zenohd` on
`tcp/[::]:7447`; each process is a peer that connects to `tcp/localhost:7447`. `ZenohObserver` reads such a system
with one plain `eclipse-zenoh` client session: no rclpy, no node. The rulings are
[ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md) (tokens and the observer),
[ADR-147](../docs/decisions/ADR-147-zenoh-taps-read-through-a-ring.md) (taps),
[ADR-148](../docs/decisions/ADR-148-constraints-a-zenoh-floor.md) (the floor) and
[ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md) (processes), all proposed.

Words:

| Word | Meaning |
|---|---|
| router | The `rmw_zenohd` process. Every rmw_zenoh process connects to it and finds the others through it |
| session | One Zenoh connection of one process. A *client* session talks to the router only; a *peer* session may also talk to other peers |
| zid | The Zenoh session id: 16 bytes, written as hex with its leading zeros cut, 31 or 32 characters in practice. rmw_zenoh opens one session per process (one rmw context) |
| liveliness token | A key that a session declares while it lives; a liveliness subscriber gets `PUT` when it appears and `DELETE` when it goes |
| token key | `@ros2_lv/DOMAIN/ZID/NODE_ID/ENTITY_ID/KIND/ENCLAVE/NAMESPACE/NODE_NAME`, and for an endpoint `/NAME/TYPE/TYPE_HASH/QOS` after it |
| mangled field | A field of a token key with each `/` written as `%`: the namespace `/ns1/deep` reads `%ns1%deep`, the root namespace `%` |
| admin space | The keys under `@/` that a Zenoh process answers about itself; the router's record is `@/ROUTER_ZID/router` |

Facts:

| Fact | Tag |
|---|---|
| Five rmw_zenoh processes on domain 71 (a talker, a listener, `add_two_ints_server`, `fibonacci_action_server`, a talker in `/ns1/deep`) declared 64 tokens. A liveliness subscriber on `@ros2_lv/71/**` with `history=True` got all 64 within 1 s, as `PUT` samples | measured 2026-12-01, bench |
| A node token: `@ros2_lv/71/7cd00a2d1f9074376305f69a7771d91/0/0/NN/%/%/listener` (zid of 31 characters) | measured 2026-12-01, bench |
| A publisher token: `@ros2_lv/71/d550b29a1a40f3cd973f8b175f7fb20c/0/11/MP/%/%/talker/%chatter/std_msgs::msg::dds_::String_/RIHS01_df66...1a18/::,7:,:,:,,` | measured 2026-12-01, bench |
| In a namespace: `@ros2_lv/71/9adb...d5b9/0/11/MP/%/%ns1%deep/talker2/%ns1%deep%chat%ter/std_msgs::msg::dds_::String_/RIHS01_df66.../::,7:,:,:,,` | measured 2026-12-01, bench |
| A service is one `SS` token (server) or `SC` token (client), with a type that has no `_Request_` suffix: `@ros2_lv/71/f2e6...1658/0/11/SS/%/%/add_two_ints_server/%add_two_ints/example_interfaces::srv::dds_::AddTwoInts_/RIHS01_e118.../::,10:,:,:,,` | measured 2026-12-01, bench |
| An action is three `SS` tokens (`send_goal`, `cancel_goal`, `get_result`) and two `MP` tokens (`feedback`, `status`) under `/fibonacci/_action/`, the names DDS uses: `.../SS/%/%/fibonacci_action_server/%fibonacci%_action%send_goal/action_tutorials_interfaces::action::dds_::Fibonacci_SendGoal_/...` and `.../MP/%/%/fibonacci_action_server/%fibonacci%_action%feedback/action_tutorials_interfaces::action::dds_::Fibonacci_FeedbackMessage_/...` | measured 2026-12-01, bench |
| The QoS field is `RELIABILITY:DURABILITY:HISTORY,DEPTH:DEADLINE_S,DEADLINE_NS:LIFESPAN_S,LIFESPAN_NS:LIVELINESS,LEASE_S,LEASE_NS`. An empty value is the default profile's: reliable, volatile, keep last, depth 10. A value is the rmw enum number: reliability 1 reliable, 2 best_effort; durability 1 transient_local, 2 volatile; 0 is the system default, 3 unknown, 4 best available. `/rosout` reads `:1:,1000:,:10,0:,,` (reliable, transient_local, depth 1000) | read 2026-12-01 in rmw_zenoh's `liveliness_utils.cpp` (`qos_to_keyexpr`, `keyexpr_to_qos`, branch `jazzy`); the `/rosout` key measured on the bench |
| "In Zenoh, there are essentially no "incompatible" Quality of Service settings." "This means that any publisher can match any subscription." | read 2026-12-01 in rmw_zenoh `docs/design.md`, section "Quality of Service", branch `jazzy` |
| A data sample of `/chatter` has the key `71/chatter/std_msgs::msg::dds_::String_/RIHS01_df66...`, the same CDR payload as on DDS with its 4-byte encapsulation header first (`00010000 0f000000 "Hello World: 7"`), and a 33-byte attachment. A plain subscriber declares no token: the count stayed 64 while one read `/chatter` | measured 2026-12-01, bench |
| `session.get("@/*/router")` returned `{"version": ..., "sessions": [{"peer": "<zid>", "whatami": "peer", "links": [{"src": "tcp/127.0.0.1:17447", "dst": "tcp/127.0.0.1:52714"}]}, ...]}`. The zid text is the one in the tokens; `dst` is the peer process's own socket | measured 2026-12-01, bench |
| On the owner's stack the router writes `"dst": "tcp/[::ffff:127.0.0.1]:41432"` (an IPv4-mapped IPv6 address) and adds `"shm": true` to each session | measured 2026-12-01, owner's stack, router Zenoh 1.10.1 |
| On the owner's stack, `ss -H -tn` lists each process's socket as `127.0.0.1:41432 127.0.0.1:7447` (local, peer) and the router's side as `[::ffff:127.0.0.1]:7447 [::ffff:127.0.0.1]:41432`. The bench router's record writes each link as `{"dst": "tcp/127.0.0.1:41504", "src": "tcp/127.0.0.1:17447"}`, and its key is `@/ZID/router` with the zid that `session.info.routers_zid()` gives a client attached to it | measured 2026-12-02, owner's stack and bench |
| `ss -H -tnp` names the process of a socket only to its owner: `127.0.0.1:52710 127.0.0.1:17447 users:(("talker",pid=3652213,fd=48))` (excerpt) on the bench; no `users:` part for the stack's sockets, whose processes run as root | measured 2026-12-01 |
| A whole bench line reads `ESTAB 0 0 127.0.0.1:53298 127.0.0.1:17447 users:(("add_two_ints_se",pid=3945960,fd=48))`: the local address and port are the fourth field, and the name is the kernel's, cut to 15 characters (`add_two_ints_se`, `fibonacci_actio`). The bench router's record also holds `zid`, `locators`, and per session `region` and `weight`; `get("@/*/router", timeout=1.0)` answered in 0.1 to 0.4 ms | measured 2026-12-02, bench, five processes |
| A default client session (shared memory on) failed on the owner's stack: `Unable to connect to any of [tcp/127.0.0.1:7447]`, debug log `Unexpected SHM acknowledgement`; the stack's segments in `/dev/shm` are `-rw------- root`. With `transport/shared_memory/enabled=false` it opened in under 10 ms and read 55 tokens of domain 80 | measured 2026-12-01, owner's stack |
| With no router, `zenoh.open` in client mode raised `ZError` in under 10 ms with `connect/timeout_ms=0`, after 1.5 s with 1500, and never returned with -1. It never returns a session that connects later | measured 2026-12-01, bench, `eclipse-zenoh` 1.10.2, one run each |
| When the router stopped (SIGINT), a liveliness subscriber got `DELETE` for all 12 tokens at once; 1.05 s after the router started again the 12 tokens were back. `is_closed()` stayed false | measured 2026-12-01, bench, one run |
| A tap reads again after the router comes back. On the bench, a tap on `/zrate` (100 Hz, rmw_zenoh) read its first sample again 1.90 s after the router was started again, the publisher's token came back at 2.05 s, and the tap read 100.2 Hz over the next 5 s: the session declares its subscribers again by itself (S1134) | measured 2026-12-02, bench, two runs |
| A burst of token changes holds its sender while roslurk receives it. A client of the test declared and undeclared 15 000 tokens (30 000 samples) in 2.1 to 2.2 s, then published 1000 messages a second for 3 s to another subscriber. With no roslurk on the router, every message came at 1000/s from the end of the tokens, and `close` took 0.01 s, in both of two runs. With roslurk's observer running, the router handed the token samples to roslurk's session at a falling rate (15 006, 6342, 4814, 3838 a second), every message came, but 2 s late, then 5 s late on a second run, whose `close` took 2.16 s. With the observer thread held after its drain until the client had sent its messages, 1302, 455, 461 (a run with a thread of its own that emptied the FIFO), 515 and 2999 of about 3000 reached the other subscriber; `close` took 2.4 s in the first three, where the hold lasted until the client ended, and timed out after 10.3 s in the last two, where it ended before `close`; after the release about 1500 token samples a second came. In every run the reliable KEEP_ALL `/zfast` at 1000 Hz, on another link, read 993.1 to 1000.1 Hz in `ros2 topic hz`, and the observer read all 30 000 samples after the release (S1135) | measured 2026-12-02, bench, nine runs |
| A held drain slows no publisher. `ros2 topic pub -r 1000` with `--qos-reliability reliable --qos-history keep_all` on rmw_zenoh, read by `ros2 topic hz --window 1000`: 999.997 to 1000.011 Hz before a tap, 999.998 to 1000.061 Hz while a `RingChannel(1000)` tap went undrained for 5 s (S1114; a first run with a bare `RingChannel(1000)` subscriber held 5 s: 998.0 to 1000.0). The ring kept the newest 1000 samples of the 5000 | measured 2026-12-02, bench, two runs |
| A `RingChannel(n)` keeps the newest `n` samples: 10 `put`s into a ring of 4 gave the last 4 to `try_recv`, which gives None when the ring is empty | measured 2026-12-02, `eclipse-zenoh` 1.10.2, one session with no network |

**Token keys (R1104).** In `zenoh_observer.py`, standard library only:

```python
@dataclass(frozen=True)
class Token:
    domain: int
    zid: str                 # as in the key, lower-case hex
    node_id: str             # NODE_ID, as text
    entity_id: str           # ENTITY_ID, as text
    kind: str                # "NN", "MP", "MS", "SS" or "SC"
    namespace: str           # "/" or "/ns1/deep"
    node_name: str           # "talker"
    name: str | None         # "/chatter", "/fibonacci/_action/send_goal"; None for "NN"
    dds_type: str | None     # "std_msgs::msg::dds_::String_"
    type_hash: str | None    # "RIHS01_..."; None when the field is empty
    qos: str | None          # the raw QoS field

def parse_token(key: str) -> Token | None: ...
```

- Split the key on `/`. A node key has 9 parts and the kind `NN`; an endpoint key has 13 parts and a kind of `MP`,
  `MS`, `SS` or `SC`. The first part is `@ros2_lv`, the domain a number from 0 to 232, the zid 1 to 32 hex digits.
  Any other key gives None.
- The namespace, the node name and the name are unmangled: each `%` becomes `/`. The enclave is read and dropped.
- An endpoint's name must unmangle to `/` and one or more segments with no empty one, `/a/b`. A name such as `%%x`
  (`//x`), `%x%` (`/x/`), `%` (`/`) or `chatter` gives None: a tap's key holds the name, and Zenoh refuses a key with
  an empty chunk (`ZError: Invalid Key Expr ... empty chunks are forbidden`, measured 2026-12-02). rmw_zenoh writes no
  such name; another session may.

**QoS (R1105).** `token_qos(field: str | None) -> tuple[str, str]` gives the raw endpoint's reliability and
durability in roslurk's words:

- Split on `:`. With fewer than 6 parts, or None: `("reliable", "volatile")`.
- Reliability `2` gives `best_effort`; any other value, the empty one too, gives `reliable`.
- Durability `1` gives `transient_local`; any other value gives `volatile`.
- Examples: `::,7:,:,:,,` gives `("reliable", "volatile")`; `:1:,1000:,:10,0:,,` gives
  `("reliable", "transient_local")`; `2::,10:,:,:,,` gives `("best_effort", "volatile")`.

**Raw graph (R1106).** `token_graph(tokens, facts) -> RawGraph`, pure, where `tokens` is an iterable of `Token` of one
domain and `facts` maps a zid to the process properties of R1117:

- One `RawParticipant` per zid: `guid` = `bytes.fromhex(zid.rjust(32, "0"))`, so the participant id reads as the zid
  with zeros in front; `properties` = `("roslurk.vendor", "Zenoh")` and the zid's facts, sorted by key.
- One `RawEndpoint` per `MP`, `MS`, `SS` and `SC` token. `guid` = the 16-byte BLAKE2b digest of `ZID/ENTITY_ID`;
  `participant_guid` = its zid's guid; `type_hash` = the token's.
  - `MP` and `MS`: `pub` and `sub` on `rt` + the name (`rt/chatter`), the token's type, and `token_qos` of its field.
  - `SS` and `SC`: `sub` and `pub` on `rq` + the name + `Request` (`rq/add_two_intsRequest`), with the type minus its
    last `_` plus `_Request_` (`example_interfaces::srv::dds_::AddTwoInts_Request_`). That is the DDS request reader
    of a server and the request writer of a client, all `assemble` needs to name both
    ([SPEC-snapshot.md](SPEC-snapshot.md)).
- One `RawNodeClaim` per zid and `NODE_ID` that has an `NN` token: its namespace, its name, and the guids of the
  endpoints whose key holds that zid and node id. An endpoint with no `NN` token of its node gets no claim, as a DDS
  endpoint with no `ros_discovery_info`.
- The result is `raw_graph(...)`, so equal token sets give equal graphs in any order.
- On the bench of the Facts this gives the nodes `/listener`, `/talker`, `/add_two_ints_server`,
  `/fibonacci_action_server` and `/ns1/deep/talker2`, the topic `/chatter` with one publisher and one subscription,
  `/ns1/deep/chat/ter`, the service `/add_two_ints` with its server, and the action `/fibonacci` with its server:
  what `ros2 node list`, `ros2 topic list`, `ros2 service list` and `ros2 action list` on rmw_zenoh show.

**Bound (R1107).** The observer keeps at most `TOKENS_MAX` = 20 000 token keys. A key beyond it is dropped. The first
drop logs one warning, `roslurk: more than 20000 Zenoh tokens; the graph leaves out the rest`. The scale target of
300 nodes and 1000 topics spelled as tokens is 6049 keys: `zenoh_scale_keys` of `tools/write_fixtures.py` gives each
node of the 300-node scenario its node token, the ten endpoint tokens every rclcpp node declares, and one token per
topic it publishes or reads (C1107). The bound leaves about three times that.

**Session (R1108).** Every Zenoh session roslurk opens, the observer's and the scan's, comes from one function:

```python
def session_entries(host: str, port: int) -> tuple[tuple[str, str], ...]:
    return (
        ("mode", '"client"'),
        ("connect/endpoints", f'["tcp/{host}:{port}"]'),
        ("connect/timeout_ms", "0"),                  # open raises at once with no router; the thread retries
        ("scouting/multicast/enabled", "false"),      # no scouting packet
        ("transport/shared_memory/enabled", "false"), # the owner's router refuses a client with it on
        ("transport/unicast/open_timeout", "1000"),   # ms for the handshake once TCP connects; Zenoh's default 10 000
    )

def session_config(host: str, port: int) -> "zenoh.Config": ...  # zenoh.Config(), then insert_json5 of each entry
```

- `session_config` starts from `zenoh.Config()`, never from `Config.from_env()` or a file, so neither `ZENOH_CONFIG`
  nor `ZENOH_CONFIG_OVERRIDE` in roslurk's environment changes it.
- `connect/timeout_ms` bounds the TCP connect only. A port that takes the connection and speaks no Zenoh, a silent
  listener or a web server that answers `HTTP/1.1 400`, held `zenoh.open` for Zenoh's open timeout of 10 s: 10.04 s
  each, measured 2026-12-02. With `transport/unicast/open_timeout` 1000 the open raises after 1.04 s, so the scan's
  look ends within about 1 s (C1102 of [SPEC-scan.md](SPEC-scan.md)) and `stop` ends the thread within its 2 s join.
- The session declares no liveliness token, no publisher and no queryable, and calls no `put` or `delete`
  ([../CONSTRAINTS.md](../CONSTRAINTS.md)). Its declarations are one liveliness subscriber and the taps of R1113.

**`ZenohObserver(domain, router=("127.0.0.1", 7447))` (R1109).** It implements `Observer` and `TopicTaps`:

- `source` is `Source("zenoh", domain)` ([SPEC-snapshot.md](SPEC-snapshot.md), R1119).
- `start(on_change)` starts one daemon thread, `zenoh-observer`, and returns at once.
- The thread opens the session (R1110), empties the token set, so a restarted observer shows no token that left
  while it was stopped, declares one liveliness subscriber on `@ros2_lv/DOMAIN/**` with
  `history=True` and a `FifoChannel` of `TOKENS_MAX` samples, and every `TICK_SECONDS` = 0.2 s
  ([ADR-010](../docs/decisions/ADR-010-poll-alive-set.md)) drains it: a `PUT` adds the key, a `DELETE` removes it.
  One tick drains at most `TOKENS_MAX` samples, one FIFO's worth: a sender that outpaces the drain leaves the rest
  for the next tick, so the tick still ends and delivers. When the key set changed it reads the facts of new zids (R1117), builds `token_graph`, and calls `on_change` when
  the graph differs from the one it delivered last. A failed tick logs `observer tick failed` and the loop goes on;
  the change it was delivering stays pending, so the next tick reads the facts and builds the graph again, though no
  sample came.
- `stop()` sets the stop event and joins the thread within 2 s. The thread undeclares its subscriber and closes its
  session on its way out, so a session that never opened is never closed. The taps stop before it (R1113).
- Each run has its own stop event: `start` makes a new one when the last is set, and hands it to the thread and its
  taps thread. A thread that `stop` gave up waiting for, held in `on_change` or `ss`, so still ends at its next wait
  after a new `start`, delivers nothing more, and closes its own session. `start` takes the taps from that thread's
  session, and that thread's way out leaves the new run's session and taps alone.
- `answered` is true once a session opened. `cli` reads it for the empty warning ([SPEC-cli.md](SPEC-cli.md), R1128).
- `sources.open_observer` returns `ZenohObserver(address.domain, zenoh_router(address))` for a `zenoh`
  address, and imports `roslurk.zenoh_observer` only inside the call. `exclusive_key` of a `zenoh` address is its full
  text, `zenoh:80`, so two Zenoh hubs never clash and a Zenoh hub never clashes with `dds:80`
  ([ADR-151](../docs/decisions/ADR-151-zenoh-in-the-server-and-the-page.md)).

**Router absent or restarting (R1110).**

- `start` never raises for want of a router. The thread calls `zenoh.open(session_config(...))` and, on `ZError`,
  waits `RETRY_SECONDS` = 1.0 s or until `stop`, then calls it again. A session that fails once open, such as one
  whose liveliness subscriber cannot be declared, logs `Zenoh session failed`, is closed, and after `RETRY_SECONDS`
  another opens. With `connect/timeout_ms` 0 each try ends in
  under 10 ms when nothing listens (measured, Facts), so `stop` ends the thread within one retry.
- Until a session opens the observer delivers nothing, as an observer of an empty domain.
- After it opens, the session follows the router by itself. When the router stops, the `DELETE` of every token
  empties the graph, and the observer delivers the empty graph on its next tick. When the router comes back, the
  tokens return (1.05 s after the router started, measured once) and the observer delivers the graph again.
- After a `kill -9` of the bench router the graph emptied 0.2 s later, as after SIGINT: the closed TCP connection
  ends the session's link at once (C1110). Not measured: a pulled cable, where no `DELETE` may come until the link's
  lease runs out.

**Footprint (R1111).** The observer adds nothing a ROS tool lists: the token set of the watched system and the
output of `ros2 node list` on rmw_zenoh stay as they were, and the router's record lists roslurk's session with
`whatami` `client`. This is the CONSTRAINTS row "Read only on a Zenoh system".

**The router look (R1112).** `router_graphs(router: tuple[str, int], seconds: float) -> dict[int, RawGraph]`, for the
scan ([SPEC-scan.md](SPEC-scan.md), R1102):

- Opens one session with `session_config`, calls `liveliness().get("@ros2_lv/**", timeout=seconds)`, and parses
  every reply's key. One `token_graph` per domain that holds a token, with the process facts of R1117 for every zid.
  Closes the session.
- A `ZError` from `open` or `get` gives `{}`.
- One query reads every domain; the scan does not open one session per domain.

**Taps (R1113, R1114).** `ZenohObserver.set_taps(wanted)` and `tap_report()` follow the DDS taps' contract, in Zenoh
terms ([ADR-147](../docs/decisions/ADR-147-zenoh-taps-read-through-a-ring.md)):

- `set_taps` stores the wanted set under the taps' lock and returns at once. The first non-empty set while a session
  is open, or the session's opening while the set is not empty, starts one daemon thread, `zenoh-taps`, on that
  session.
- Every `TAP_SECONDS` = 0.02 s the taps thread declares one plain subscriber for each wanted topic whose ROS type
  holds `/msg/`, on `DOMAIN/NAME_WITHOUT_FIRST_SLASH/DDS_TYPE/*` (`71/chatter/std_msgs::msg::dds_::String_/*`, where
  `DDS_TYPE` is `names.dds_type` of the spec's ROS type), and undeclares each one no longer wanted. A changed ROS type
  undeclares and declares again; a change of `selected` alone keeps the tap and its counts.
- Each subscriber's handler is a `zenoh.handlers.RingChannel` of `TAP_DEPTH` = 1000 samples, or `LARGE_DEPTH` = 4 for
  a type of `LARGE_TYPES`. When the ring is full its oldest sample drops. No `Callback` handler: no Python runs in
  Zenoh's receive path.
- The same poll drains each ring with `try_recv` until it is empty or `TAP_DEPTH` samples came out, as a DDS tap
  takes at most `TAP_DEPTH` per poll. Each sample counts in the topic's `RateCounter` with the drain time and its
  payload length; only the newest sample's payload becomes bytes, the topic's newest sample, with its 4-byte
  encapsulation header, as a DDS tap keeps it.
- `matched` is the count of `MP` tokens of that name and DDS type in the observer's token set; `type_hashes` their
  distinct hashes, sorted. The observer thread hands the taps thread a new index of the `MP` tokens each time the
  token set changes; the subscriber has no matching of its own.
- `tap_report()` returns a copy under the taps' lock, with `at` from `time.monotonic()`. The poll takes the same
  lock, so a test that holds it holds the drain (S1114). `stop()` stops the taps thread, which undeclares every tap,
  before the session closes.
- `TAP_SECONDS`, `TAP_DEPTH` and `LARGE_DEPTH` move from `dds_taps.py` to `observer.py`, beside `LARGE_TYPES`, so
  `zenoh_observer.py` imports no `cyclonedds`. `dds_taps.py` imports them from there.
- One topic's failure stops no other tap. A `declare_subscriber` that raises, as for a key Zenoh refuses, gives that
  topic no tap and one warning, `roslurk: no tap on TOPIC: ERROR`; the topic is not declared again on that session
  while it stays wanted with that ROS type. An `undeclare` that raises logs `tap undeclare failed` and leaves that
  subscriber to the session's close; the other taps are undeclared.
- A tap declares no token, so it shows in no `ros2` tool. A plain subscriber has no reliability setting: the ring is
  what keeps a slow roslurk from pushing back on the router.

**Processes (R1115 to R1117).** A token names a zid; the PID and host come from the router's admin space and this
host's TCP socket table ([ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md)):

- `admin_links(record: str) -> dict[str, Link]` (R1115) reads one router record as JSON and maps each session's
  `peer` to both ends of its first link whose `dst` and `src` are each `tcp/A.B.C.D:P` or `tcp/[::ffff:A.B.C.D]:P`:
  `(dst, src)`, the session's own socket, then the router's end. Other forms (a plain IPv6 address, `udp/`,
  `unixsock-stream/`), a link with no `src`, and a record that is not JSON or nests deeper than Python's parser goes
  give no entry. Example: `"dst": "tcp/[::ffff:127.0.0.1]:41432", "src": "tcp/[::ffff:127.0.0.1]:7447"` gives
  `(("127.0.0.1", 41432), ("127.0.0.1", 7447))`.
- `host.read_tcp_table()` (R1116) runs `ss -H -tnp` and returns its text, or None when `ss` is missing, fails, or
  prints a byte that is not UTF-8 (a process may name itself with any bytes). `host.tcp_owners(text)` maps each
  socket, by its local and peer address and port, to the process name and PID of its `users:((...))` part, or None
  when the line has none; `[::ffff:A.B.C.D]` reads as `A.B.C.D` in both columns. The socket table of the scan,
  `read_socket_table`, does not change.
- `process_facts(links, sockets, router_host, host_name)` (R1117) gives, per zid, the properties `__Hostname`, and
  `__Pid` and `__ProcessName` when known:
  - a link whose `(dst, src)` is a (local, peer) socket of this host's table is on this host. Its owner gives `__Pid`
    and `__ProcessName`; a socket of another user gives `__Hostname` only. On the owner's stack the router writes
    `[::ffff:127.0.0.1]` and the process's socket reads `127.0.0.1:41432 127.0.0.1:7447`: both read as IPv4;
  - an address alone says nothing of the host: 127.0.0.1 may be the far side of a tunnel, and 172.17.0.1 the Docker
    bridge of this host and of a robot. So any other `dst` on loopback is on the router's host, named as the router's
    HOST when that is not loopback and left out when it is; any other `dst` gives its IP as `__Hostname`. Neither gets
    a PID.
- `router_facts(session, router_host)` asks `@/*/router` with a timeout of `ADMIN_SECONDS` = 1.0 s and keeps only the
  reply whose key is `@/ZID/router` for a zid of `session.info.routers_zid()`, the router the session is attached
  to: in a layout of two routers, the robot's router answers too, and its loopback sockets are the robot's. It reads
  the socket table once and gives `process_facts` of that record's links. Any failure (no answer, a record that is
  not UTF-8, a closed session) gives `{}`, logs one debug line and raises nothing, so the graph still comes. The
  observer and `router_graphs` (R1112) share it.
- The observer calls it once per tick whose token set shows a zid that was not in the set at the last call. A zid
  that the record does not name gets no facts and is not asked again while it stays in the token set. A failed query
  or a missing `ss` gives no facts and no error.
- `assemble.participant`, `programs.py` and `stale.py` read these properties as they read Cyclone's, so a Zenoh
  process on this host gets its program row and its stale mark. A killed Zenoh process seldom needs the mark: SIGKILL
  closes its link, and the router drops its tokens at once. On the bench, `serve` on `zenoh:71:127.0.0.1:17447` sent
  a snapshot with no `/listener` 0.4 s after a SIGKILL of the listener, and a `changes` message that named its
  process `listener` with its PID; no `stale` message came, since no snapshot listed the dead PID (2026-12-02).
- On the owner's stack, whose processes run as root, roslurk run as the owner's user gives each process this host's
  name and no PID: a normal outcome, since `ss -H -tn` lists the root processes' sockets with no `users:` part.
  Without `ss` roslurk cannot tell the process is here, and it gets no host either. The PID check runs on the bench,
  where every process is the tester's. Seen by
  hand on 2026-12-02: `roslurk ls --on zenoh:80` listed 15 nodes, each as `08b732f4 on HOST  Zenoh` (the zid's first
  8 hex digits and this host), and `roslurk show /foxglove_bridge --on zenoh:80` printed `executable  not read: no
  PID`.

**The Zenoh bench.** `tests/slow/bench.py` gains:

- `ZENOH` = `rmw_zenoh_cpp` and `ZENOH_PORT` = 17447. `Bench.router()` starts `rmw_zenohd` with
  `ZENOH_CONFIG_OVERRIDE='listen/endpoints=["tcp/127.0.0.1:17447"]'`. A bench node with the rmw `ZENOH` gets
  `ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/127.0.0.1:17447"]'`.
- `python -m tests.slow.bench up --zenoh --domain 71` starts the router and the five processes of the Facts:
  `demo_nodes_cpp/talker`, `demo_nodes_cpp/listener`, `demo_nodes_cpp/add_two_ints_server`,
  `action_tutorials_cpp/fibonacci_action_server`, and a talker with `-r __ns:=/ns1/deep -r __node:=talker2 -r
  chatter:=chat/ter`. It prints `bench: router on 127.0.0.1:17447 and /add_two_ints_server, /fibonacci_action_server,
  /listener, /ns1/deep/talker2, /talker on rmw_zenoh, domain 71; Ctrl-C stops them` (run 2026-12-01). One SIGINT to
  its process group, as a terminal's Ctrl-C sends, stopped all six. `pixi run` forwards that Ctrl-C to the bench as a
  second SIGINT, so the bench ignores SIGINT once it begins to stop its processes.
- The slow tests' shell fixture sets `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447` ([SPEC-scan.md](SPEC-scan.md), R1102)
  and unsets `RMW_IMPLEMENTATION`, `ZENOH_CONFIG_OVERRIDE` and `ZENOH_SESSION_CONFIG_URI` before it sets its own.
- No test talks to port 7447, stops a process it did not start, or touches the owner's Docker container.

#### Requirements and tests of `zenoh` (observer)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1104 | **Token keys.** `parse_token` SHALL return the `Token` of a node key of 9 parts and of an endpoint key of 13 parts with a known kind, with the namespace, node name and name unmangled, and SHALL return None for any other key, an endpoint key whose name does not read `/a/b` with no empty segment included. Example: `.../MP/%/%ns1%deep/talker2/%ns1%deep%chat%ter/...` gives namespace `/ns1/deep`, node `talker2`, name `/ns1/deep/chat/ter` | F1104 | built, passing (2026-12-01); the name rule, passing (F1104, 2026-12-02) |
| R1105 | **QoS.** `token_qos` SHALL give `best_effort` for the reliability value `2` and `reliable` for any other, `transient_local` for the durability value `1` and `volatile` for any other, and `("reliable", "volatile")` for a field of fewer than 6 parts. Example: `:1:,1000:,:10,0:,,` gives `("reliable", "transient_local")` | F1105 | built, passing (2026-12-01) |
| R1106 | **Raw graph.** `token_graph` SHALL give one participant per zid with `roslurk.vendor` `Zenoh`, one endpoint per endpoint token in DDS spelling (`rt` topics; `rq...Request` for services, `sub` for a server, `pub` for a client), and one node claim per zid and node id with an `NN` token. On the Zenoh bench the snapshot of the graph SHALL hold the nodes, topics, services and actions that the `ros2` CLI on rmw_zenoh lists | F1106, S1106 | built, passing (2026-12-01) |
| R1107 | **Bound.** The observer SHALL keep at most `TOKENS_MAX` = 20 000 token keys and SHALL log one warning at the first drop | F1107, C1107 | built, passing (2026-12-01) |
| R1108 | **Session.** Every Zenoh session SHALL be built by `session_config` from `zenoh.Config()` with the entries `mode` `client`, `connect/endpoints` of its router, `connect/timeout_ms` 0, `scouting/multicast/enabled` false, `transport/shared_memory/enabled` false and `transport/unicast/open_timeout` 1000, and SHALL declare no liveliness token, publisher or queryable. Example: the owner's router refused a client with shared memory on (`Unexpected SHM acknowledgement`) and accepted one with it off | F1108, S1108 | built, passing (2026-12-01); the open timeout, passing (F1108, 2026-12-02) |
| R1109 | **Observer.** `ZenohObserver` SHALL have the source `Source("zenoh", D)`, SHALL read the tokens of its domain with one liveliness subscriber with history, and SHALL deliver the raw graph on a 200 ms tick when it changed; a tick that fails after the token set changed SHALL be tried again on the next tick, and one tick SHALL drain at most `TOKENS_MAX` samples. `open_observer` SHALL return it for a `zenoh` address, and `exclusive_key` SHALL be the address's full text | F1109, S1109 | built, passing (2026-12-01); a failed tick and the drain's bound, passing (F1109, 2026-12-02) |
| R1110 | **Router absent or restarting.** `start` SHALL NOT raise when no router answers; the thread SHALL retry `open` every `RETRY_SECONDS` = 1.0 s until one answers or `stop` is called, and SHALL close a session that fails once open and open another after `RETRY_SECONDS`. A thread that `stop` gave up waiting for SHALL end at its next wait after a new `start`, and SHALL leave the new run's session and taps alone. When the router stops, the observer SHALL deliver the empty graph; when it comes back, the graph again. Example: on the bench the tokens were back 1.05 s after the router restarted | F1110, S1110, C1110 | built, passing (2026-12-01); a failed session and a late thread, passing (F1110, 2026-12-02) |
| R1111 | **Footprint.** While the observer runs, the token set of the watched system and `ros2 node list` on rmw_zenoh SHALL be what they were before it started, and the router SHALL list its session as `client` | S1111 | built, passing (2026-12-01) |
| R1112 | **Router look.** `router_graphs` SHALL return one raw graph per domain behind the router from one liveliness query, and `{}` when no router answers, within about 1 s when the port takes connections and speaks no Zenoh | F1112, S1112 | built, passing (2026-12-02); the 1 s bound, passing (F1112, 2026-12-02) |
| R1113 | **Zenoh taps.** `set_taps` SHALL keep one plain subscriber on `D/NAME/DDS_TYPE/*` for each wanted topic whose type holds `/msg/`, only while it is wanted; `tap_report` SHALL give its rate, bytes, received count and newest payload, `matched` as the count of its `MP` tokens and `type_hashes` as their hashes. A topic whose subscriber cannot be declared SHALL get no tap and one warning, SHALL not be declared again while it stays wanted with that type, and SHALL stop no other tap; an undeclare that fails SHALL leave no other tap declared | F1113, S1113 | built, passing (2026-12-02); one tap's failure, passing (F1113, 2026-12-02) |
| R1114 | **A tap never pushes back.** Each tap SHALL hand its samples to a `RingChannel` of `TAP_DEPTH`, or `LARGE_DEPTH` for a large type, drained by roslurk's own thread, with no `Callback` handler. With a tap open, the token set SHALL stay as it was, and a publisher's rate SHALL not drop while roslurk's drain is held. A ring that overflows undercounts the rate: past about 50 000 msg/s a tap reads about 49 300/s (C1114) | F1114, S1114, C1114 | built, passing (2026-12-02) |
| R1115 | **Admin links.** `admin_links` SHALL map each session's zid to the IPv4 address and port of both ends of its first `tcp` link, `dst` then `src`, each in the form `tcp/A.B.C.D:P` or `tcp/[::ffff:A.B.C.D]:P`, SHALL skip any other form, and SHALL give `{}` for a record that is not JSON at any depth | F1115 | built, passing (2026-12-02); both ends, passing (F1115, 2026-12-02) |
| R1116 | **TCP socket table.** `host.read_tcp_table` SHALL return the text of `ss -H -tnp`, or None when `ss` is missing or prints a byte that is not UTF-8; `host.tcp_owners` SHALL map each socket by its local and peer address and port to its process name and PID, or to None when the line has no `users:` part | F1116 | built, passing (2026-12-02); both ends, passing (F1116, 2026-12-02) |
| R1117 | **Process facts.** Only the admin record of the router the session is attached to SHALL count. A zid's participant SHALL carry this host as `__Hostname` only when this host's TCP socket table holds a socket from its link's `dst` to its link's `src`, and then `__Pid` and `__ProcessName` when the table names its owner; otherwise the `dst` IP, or the router's HOST for a loopback `dst` behind a router that is not on loopback, and no PID. If no owner is named, no record answers, the record or the table cannot be read, or `ss` is missing, then the participant SHALL carry no PID and the observer SHALL raise no error and still deliver the graph. Example: on the owner's stack, run as the owner's user, each process reads this host and no PID | F1117, S1117, H1117 | built, passing (2026-12-02); the attached router's record and the socket's two ends, passing (F1117, 2026-12-02) |
| R1133 | **No vendor from the wire.** The DDS observer SHALL drop every participant property whose key starts with `roslurk.`, so a DDS participant that announces `roslurk.vendor` reads the vendor of its GUID | F1133 | built, passing (2026-12-02) |
| R1134 | **A tap after a router restart.** A tap SHALL read its topic again, with no new `set_taps`, after the router stops and comes back. Example: on the bench the first sample came 1.90 s after the router started again | S1134 | built, passing (2026-12-02) |
| R1135 | **A held tick.** While the observer thread is held after its drain, a publisher on another link SHALL keep its rate, and after the release the observer SHALL read every liveliness sample that came meanwhile. Not required: that the sender of a burst of token changes keeps its rate; it does not (Facts) | S1135 | built, passing (2026-12-02) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1104 | the six keys of the Facts; the same with 8 and 14 parts; the kind `XX`; the domain `233` and `abc`; a zid of 33 hex digits and one with `g`; a key that starts `@ros2_lv2/`; the chatter key with the name `%%x`, `%x%`, `%` and `chatter` | `parse_token` of each | the six tokens, with `/ns1/deep`, `talker2`, `/ns1/deep/chat/ter`, `/add_two_ints`, `/fibonacci/_action/send_goal`; None for every other key | R1104 |
| F1105 | `::,7:,:,:,,`; `:1:,1000:,:10,0:,,`; `2::,10:,:,:,,`; `2:1:,5:,:,:,,`; `4:4:,10:,:,:,,`; `0:0:,10:,:,:,,`; `2:1`; the empty text; None | `token_qos` | `(reliable, volatile)`, `(reliable, transient_local)`, `(best_effort, volatile)`, `(best_effort, transient_local)`, `(reliable, volatile)`, `(reliable, volatile)`, then `(reliable, volatile)` three times | R1105 |
| F1106 | `tests/fixtures/zenoh_tokens.txt`: the 64 keys of the bench, written by `tools/write_fixtures.py --zenoh-keys` from a run recorded on 2026-12-01, with the zids replaced by fixed ones of the same length, numbered by node name (`111...` `/add_two_ints_server` to `555...` `/talker`; the zid of `/fibonacci_action_server` has 31 digits); facts for one zid (`__Pid` 4242, `__ProcessName` `talker`, `__Hostname` `fake-host`) | `token_graph`, then `assemble` with `Source("zenoh", 71)`; the same keys reversed | the five nodes, `/chatter` with one publisher and one subscription, both reliable and volatile, `/ns1/deep/chat/ter`, `/rosout` transient_local, the service `/add_two_ints` with the server `/add_two_ints_server`, the action `/fibonacci` with the server `/fibonacci_action_server`; every participant's vendor `Zenoh`; the talker's process `talker[4242] on fake-host`; equal graphs for both orders | R1106 |
| F1107 | `TOKENS_MAX` patched to 3; five `PUT` keys, then one `DELETE` and one more `PUT` | the observer's key set update, as a tick runs it | three keys kept, one warning logged; after the `DELETE`, the new key is kept; no second warning | R1107 |
| F1108 | `ZENOH_CONFIG_OVERRIDE='mode="peer"'` in `os.environ` | `session_entries("127.0.0.1", 17447)`; `session_config("127.0.0.1", 17447).get_json(key)` for each entry's key | the six entries of Design, in order; each `get_json` gives the entry's value (`"client"`, `["tcp/127.0.0.1:17447"]`, 0, false, false, 1000); no session opened | R1108 |
| F1109 | `sys.modules["zenoh"]` replaced by a stub module whose `open` returns a stub session (`zenoh_observer` imports `zenoh` inside the calls that open a session); the stub's liveliness subscriber yields the F1106 keys as `PUT`, then a `DELETE` of the listener's `NN` key; `TICK_SECONDS` patched to 0.01 s | `open_observer(parse_address("zenoh:71:127.0.0.1:17447"), {})`; `start(on_change)`; let the thread tick until each delivery; `exclusive_key` of `zenoh:80`, `zenoh:80:robot-pc` and `dds:80` | a `ZenohObserver` with `Source("zenoh", 71)` and the router `("127.0.0.1", 17447)`; the stub's `open` got the entries of F1108 and its subscriber the key `@ros2_lv/71/**` with `history=True`; two deliveries, the second with no node `/listener`; no token, publisher or queryable declared on the stub; the keys `zenoh:80`, `zenoh:80:robot-pc`, `80`; after `stop` and a second `start`, whose session gives the listener's `NN` key alone, the next delivery holds that one node and one participant. Then a `router_facts` that raises on its first call: the graph comes on the next tick, after a second call. Then a liveliness subscriber that never runs dry: the first graph comes within 2 s, after exactly `TOKENS_MAX` samples | R1109 |
| F1110 | F1109's stub, whose `open` raises `ZError` twice and then returns a session; a fake clock: a stop event whose waits record their timeout and pass at once | `start`; advance the clock; `stop` during the second wait | `start` returns; `open` is called again after each `RETRY_SECONDS`; `answered` turns true at the third call; a `stop` during a wait ends the thread at once and closes no session that never opened. Then the first session refuses its liveliness subscriber: it is closed, a second opens after a `RETRY_SECONDS` wait and delivers the five nodes. Then a tap on `/chatter` and an `on_change` that holds the first thread past `stop`'s 2 s; `start` again, then release it: the first thread delivered once, its session closes and its tap is undeclared; the second session's tap stays declared and is the one `tap_report` shows, until `stop` | R1110 |
| F1112 | F1109's stub, whose `get` replies with the F1106 keys and three keys of domain 80; then a stub whose `open` raises `ZError` | `router_graphs(("127.0.0.1", 17447), 1.0)` | two graphs, domains 71 and 80, each by `token_graph`; the session asked `@ros2_lv/**`, then the router's admin record, declared nothing and was closed; then `{}`, and no session opened. Then, with the real `zenoh`, the look at a loopback port of the test that never writes, and at one that answers `HTTP/1.1 400`: `{}` in under 2 s each (1.04 s, 2026-12-02) | R1112 |
| F1113 | F1109's stub; its subscriber declarations recorded; samples put into each recorded ring | `set_taps({"/chatter": TapSpec("std_msgs/msg/String")})`; poll; three samples of 18 bytes; poll; `tap_report()`; `set_taps({"/add_two_ints": TapSpec("example_interfaces/srv/AddTwoInts_Request")})`; poll; `set_taps({})`; poll | one subscriber on `71/chatter/std_msgs::msg::dds_::String_/*`; `received` 3, `newest` the third payload, `matched` 1, `type_hashes` the talker's hash; no subscriber for the service type; after `{}` the `/chatter` subscriber is undeclared. Then a stub whose `declare_subscriber` raises Zenoh's `ZError` for a key Zenoh refuses: `set_taps` of `//x` and `/zzz`, ten more polls: one subscriber, on `/zzz`, which reads a sample; `//x` tried once, one warning `roslurk: no tap on //x: ...`. Then four taps `/a` to `/d` whose `/a` and `/c` raise in `undeclare`: `set_taps` of `/c`, `/d`, then `stop`: `/b` and `/d` undeclared, the session closed | R1113 |
| F1114 | F1113's stub | `set_taps` of `/chatter` and of a `sensor_msgs/msg/Image` topic | each declaration has a `RingChannel` handler, of 1000 and 4; no declaration has a `Callback` handler | R1114 |
| F1115 | the bench record of the Facts with three sessions; a session whose `dst` and `src` are `tcp/[::ffff:127.0.0.1]:41432` and `tcp/[::ffff:127.0.0.1]:7447`; one with `tcp/[fe80::1]:7447`, one with `udp/`, one with no link, one with a `udp/` link and then an IPv4 `tcp` link, one with a `dst` and no `src`; the text `not json`, `[1]`, and 100 000 `[` then as many `]` | `admin_links` | the three bench zids with both ends; `(("127.0.0.1", 41432), ("127.0.0.1", 7447))` for the mapped one; the `tcp` link of the fifth; no entry for the others; `{}` for each text | R1115 |
| F1116 | an `ss -H -tnp` text of four lines: the excerpt of the Facts; a line with `[::ffff:127.0.0.1]:41432 [::ffff:127.0.0.1]:7447` and a `users:` part; a line with no `users:` part; a line with two processes in `users:` | `tcp_owners`; `read_tcp_table` with `ss` missing from `PATH`, then with an `ss` that prints the byte 0xff | four entries by (local, peer), both mapped ends read as `127.0.0.1`, None for the line with no `users:`, the first process of the two; None; None | R1116 |
| F1117 | links of five zids by (dst, src): a bench socket that the table holds with an owner, a stack socket it holds with no owner, `10.0.0.9:5000`, `172.17.0.1:40001` (an address this host may also have) that it does not hold, and `127.0.0.1:40000` whose local port it holds toward another peer; the routers `127.0.0.1` and `robot-pc`. Then F1109's stub, whose `get` answers a record of the attached router that names the talker's zid with `127.0.0.1:52714` to `127.0.0.1:17447`, and `host.read_tcp_table` that names its owner; then a `get` that raises `ZError`; then `read_tcp_table` None. Then two records, the attached router's (the talker, and a zid on `172.17.0.1:40001`) and another router's (a zid on `127.0.0.1:40000`), with a table whose `firefox` holds local port 40000 toward port 9999. Then a record that is not UTF-8 | `process_facts`; then the observer reads the F1106 keys, then a `DELETE` of one key; `router_graphs` of the record that is not UTF-8 | with the loopback router: this host with `__Pid` and `__ProcessName`; this host only; `10.0.0.9`; `172.17.0.1`; no facts. With `robot-pc` and no table: `robot-pc` for each loopback link, `172.17.0.1` for the fourth. The observer: the talker's process `talker[4242] on` this host, the other four processes no facts; one `get` for the five new zids and none for the `DELETE`; with the failing `get` and with no `ss`, no host, no PID and no error logged. Two records: the talker this host with 4242, the second `172.17.0.1`, the third no facts. The record that is not UTF-8: five processes with no facts and a delivered graph; `router_graphs` gives domain 71 | R1117 |
| F1133 | a `Qos` with the properties `roslurk.vendor` `Zenoh`, `roslurk.x` `1` and `__Pid` `4242` | `dds_observer._properties`; `assemble.participant` of a Cyclone GUID with them | `(("__Pid", "4242"),)`; vendor `Cyclone DDS` | R1133 |
| S1106 | the Zenoh bench on domain 71 | `ZenohObserver(71, ("127.0.0.1", 17447))` for 4 s, assembled; then `ros2 node list`, `ros2 topic list`, `ros2 service list` and `ros2 action list` with `RMW_IMPLEMENTATION=rmw_zenoh_cpp`, the bench's `ZENOH_CONFIG_OVERRIDE` and `ROS_DOMAIN_ID=71` | the snapshot's node ids equal the CLI's node list; every topic, service and action of the CLI's lists is in the snapshot | R1106 |
| S1108 | the Zenoh bench with the router and the nodes started with shared memory on (`transport/shared_memory/enabled=true` in both overrides) | `ZenohObserver` for 4 s | the five nodes; the session opened | R1108 |
| S1109 | the Zenoh bench | `roslurk dump --on zenoh:71:127.0.0.1:17447 --seconds 4` as a child process | a snapshot with `source` `{"transport": "zenoh", "domain": 71}` and the five nodes | R1109 |
| S1110 | the Zenoh bench with its router not started yet | start the observer; 2 s later start the router; wait for the graph; stop the router with SIGINT; start it again; then kill it with SIGKILL | `start` returned at once; the graph came within 3 s of the router's start; it emptied within one tick of the stop and came back within 3 s of the restart; after SIGKILL, record when the graph empties (C1110) | R1110 |
| S1111 | the Zenoh bench | read the token set and `ros2 node list` with no roslurk; start the observer for 4 s and read both again while it runs; read `@/*/router` | the same token set and node list; one router answers, and its record lists one session with `whatami` `client` besides the test's own reading session, and none of another router | R1111, CONSTRAINTS row "Read only on a Zenoh system" |
| S1112 | the Zenoh bench on domain 71; one more `demo_nodes_cpp/talker` on domain 72 on the same router | `router_graphs(("127.0.0.1", 17447), 1.0)` | two graphs: domain 71 with five participants, domain 72 with one | R1112 |
| S1113 | the Zenoh bench; `Bench.pub("/zrate", "std_msgs/msg/String", ..., rate=100, rmw=ZENOH)` | `set_taps` of `/chatter` and `/zrate` for 6 s; `tap_report`; the newest `/chatter` bytes through the page's decoder of [SPEC-web.md](SPEC-web.md) | `/zrate` `hz` within 10 % of 100; `/chatter` `hz` about 1; `matched` 1 each; the decoded text `Hello World: N` | R1113 |
| S1114 | the Zenoh bench; `Bench.pub("/zfast", ..., rate=1000, rmw=ZENOH)` with a reliable KEEP_ALL profile, and a `ros2 topic hz` on `/zfast` | open a tap on `/zfast`; hold the taps thread for 5 s (the test holds the taps' lock); release it; read the token set | the `ros2 topic hz` rate does not drop below 90 % of its rate before the tap while the drain is held; the tap's `received` grows again after the release; the token set is the one before the tap | R1114, CONSTRAINTS row "Read only on a Zenoh system" |
| S1134 | the Zenoh bench's router; `Bench.pub("/zrate", ..., rate=100, rmw=ZENOH)` | open a tap on `/zrate`; read 1 s; stop the router with SIGINT; wait for the empty graph; start the router again; read 5 s | the tap reads again with no new `set_taps`, at 100 Hz within 10 % over the last 5 s; the test prints the seconds from the router's start to the tap's first sample and to the publisher's token | R1134 |
| S1135 | S1114's `/zfast` and `ros2 topic hz`; a client of the test that declares and undeclares 15 000 liveliness tokens on domain 71, then publishes 1000 messages a second for 3 s, and another subscriber of its messages | run the client; wait until the observer read its 30 000 samples; hold the observer thread after its drain (the test wraps the observer's `_apply`); run the client again, and release once it has sent its messages | the `ros2 topic hz` rate does not drop below 90 % of its rate before the hold; the observer reads all 30 000 samples of the second run; the test prints the client's token seconds, the messages that reached the other subscriber, and how its `close` ended | R1135 |
| S1117 | the Zenoh bench | `ZenohObserver` for 4 s, assembled | each of the five participants has this host's name, the PID of its bench `Popen` and its executable name as `ss` prints it, cut to 15 characters | R1117 |
| H1117 | the owner's stack up | `pixi run roslurk ls --on zenoh:80 > /tmp/roslurk-h1117.txt 2>&1` | each node row names this host and no PID: the stack's processes run as root | R1117 |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C1107 | ms for `token_graph` of the 300-node scenario spelled as tokens: 6049 keys, 300 nodes and 1000 topics, made by `zenoh_scale_keys` of `tools/write_fixtures.py` | under 50 ms, a quarter of the 200 ms tick (builder's; every C test of `pixi run test` takes `budget_scale`, F988) | 8.4 to 8.8 ms, mean of 10, three runs of `test_c1107_token_graph_of_the_300_node_scenario` | 2026-12-01 |
| C1110 | seconds from SIGINT of the router to the empty graph; from its restart to the full graph; from SIGKILL to the empty graph | none recorded | S1110, three runs, one talker: `start` 0.000 s; the graph 1.20 to 1.25 s after the router started (the 1 s retry, then the history); empty 0.15 to 0.20 s after SIGINT ended the router; back 1.00 s after it started again; empty 0.20 s after SIGKILL | 2026-12-01 |
| C1114 | the publish rate on `/zfast` above which the tap's `hz` reads more than 5 % low with the drain running | none recorded | between 50 000 and 55 000 msg/s. A plain Zenoh publisher of the test (its own process, congestion control `BLOCK`, 10-byte payloads) on the key rmw_zenoh gives `/zfast`, one run of 7 s per rate: the tap read 40 000/s +0.3 %, 45 000/s +0.3 %, 50 000/s -3.0 %, 55 000/s -10.4 %, 60 000/s -17.7 %, 100 000/s -50.8 %. From about 50 000/s up it reads about 49 300/s: the ring holds `TAP_DEPTH` samples and the poll comes every `TAP_SECONDS`, 1000 per 20 ms. `test_c1114_the_rate_at_which_a_tap_starts_to_read_low` gave 44 996/s read -0.1 % and 59 994/s read -18.1 % | 2026-12-02 |

**Builder's rules for `zenoh` (observer)**

| Gap | Ruling | Cost if wrong |
|---|---|---|
| How a participant names its vendor | A property `roslurk.vendor` that `assemble.participant` reads first ([SPEC-snapshot.md](SPEC-snapshot.md), R1118). The DDS observer drops every participant property whose key starts with `roslurk.` (R1133), so only roslurk's own observers set one | A participant of another transport roslurk adds must carry the property too, or reads by its GUID |
| An endpoint guid | BLAKE2b of `ZID/ENTITY_ID`, 16 bytes: stable while the process lives, distinct per endpoint | An endpoint id says nothing about a vendor; nothing reads it that way |
| The liveliness subscriber's handler | A `FifoChannel` of `TOKENS_MAX` samples; the tick drains it. On the bench a FIFO of 4 under 36 history tokens handed over 5 per drain, one more burst per tick, and held a Zenoh receive thread in between (measured 2026-12-01); a FIFO as large as the bound takes the history in one tick | Up to 20 000 samples wait in memory while a burst waits for the tick. A burst of token changes holds its sender's link at the router while roslurk's session receives it, tick held or not; a thread that emptied the FIFO at once did not change it (Facts, S1135) |
| QoS values 0, 3, 4 | Read as the default: reliable, volatile | A `best available` endpoint reads reliable; the doctor's QoS checks are quiet on Zenoh anyway (R1120) |
| The bytes of the newest sample | The payload as Zenoh gives it, which holds the 4-byte encapsulation header, as a DDS tap's bytes do. S1113 ran the page's own `decodeSample` on the newest `/chatter` bytes and read `Hello World: 7` (2026-12-02), so the header stays | The page shows no message until the two forms agree |
| A zid with two links in the record | The first `tcp` link | A process with two links may get the wrong socket; rmw_zenoh opens one |
| Not measured | A pulled cable, two routers, routers older than Zenoh 1.9, and rmw_zenoh on Humble, Kilted, Lyrical and Rolling (Task 232) | The README names Jazzy only, with rmw_zenoh 0.2.11 (the bench) and 0.2.13 (the owner's stack) |

### Import boundaries

- In `src/`, only `dds_observer.py`, `dds_taps.py`, `dds_readers.py` and `xtypes_msg.py` import `cyclonedds`.
  `dds_observer.py` imports `dds_taps.py` and `dds_readers.py`; `dds_taps.py` imports `dds_readers.py` and
  `xtypes_msg.py`; `xtypes_msg.py` imports `roslurk.definitions` for `PRIMITIVES`, the one
  list of `.msg` primitive type names.
- `dds_config.py` imports the standard library, `roslurk.address` for `is_ipv4` and `roslurk.host` for this host's
  interface names and addresses.
- `observer.py`, `fake_observer.py` and `rates.py` import the standard library and `roslurk.model`, `roslurk.scenario`
  and `roslurk.rates` only.
- `programs.py` imports the standard library, `roslurk.model` and `roslurk.stale`. It reads no file: `host.read_proc`
  does, and imports `programs.ascii_text`.
- `sources.py` imports `roslurk.address` and `roslurk.dds_config` at its top, and `roslurk.dds_observer` only inside
  `open_observer`; from R1073, `roslurk.fake_observer` too, for a demo word. It is the only module that imports `roslurk.dds_observer`.
- From `zenoh`: only `zenoh_observer.py` imports `zenoh`. It imports the standard library, `roslurk.address` (for
  `MAX_DOMAIN` and the default router), `roslurk.model`, `roslurk.observer`, `roslurk.rates`, `roslurk.names` and
  `roslurk.host`. `sources.py` imports it only inside
  `open_observer`, and `scan.py` only inside `router_look`, so a command that reads a snapshot file loads no Zenoh
  library.
- No module imports `rclpy` or any ROS Python package.

## Code Style

The shared bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md). This module adds:

- One daemon thread per observer. `on_change` runs on that thread, so a caller with its own loop must hand the graph
  over, as the server does with `call_soon_threadsafe`.
- A failed tick is logged and the loop goes on. The observer thread does not die on one bad sample.
- QoS policies are classified by their `str()` text, because the library mixes policy classes and instances.

## Testing Strategy

| Level | Tests | How |
|---|---|---|
| Fast unit | F12, F14, `test_interface_config_binds_names_and_pings_localhost_for_lo`; F301 to F303 and F316 (`inspect`); F607 to F611 (`groundwork`); F612; F924 to F927 (`release`) | No network. F14 and F303 use a fake clock and `thread=False`. F316 builds a reader type and opens no participant. F924 reads a temp folder and this test's own `/proc/PID` |
| Slow, real ROS nodes | S1 to S5, S8, S9, S602; S301, S302, S307 and S310 (`inspect`) | The bench on test domains. S602 adds a plain Cyclone process that sends Humble's bytes |
| Measurement | C1, C2; C302 (`inspect`) | Print a number and assert nothing |

Bench domains:

- S1, S2, S3, C1 and C2 use domain 71.
- S4, S5, S8 and S602 use domain 72, one after the other.
- S6 ([SPEC-snapshot.md](SPEC-snapshot.md)) and S9 use domain 73.
- S301 and S302 use domain 71; S307, S310 and C302 use domain 72.
- S1001 to S1010 and S1012 use domain 73, one after the other.
- Tests never start a node or a participant on domain 0, which may run the owner's live sim. The owner's b2 sim runs on
  domain 77 bound to `lo`; tests do not use it.

Rules:

- `tests/slow/test_dds_observer.py` starts with `pytestmark = pytest.mark.slow`, so `pixi run test` deselects it.
- Tests assert on named nodes, not on totals, except S1. Other DDS traffic on domains 71 to 73 may add nodes.
- S5 runs the CLI as a child process, `[sys.executable, "-m", "roslurk.cli", "dump", "--on", "72", "--seconds", "6"]`,
  so the localhost config applies in a fresh process that has no earlier domain object. It removes `CYCLONEDDS_URI`
  and `ROS_LOCALHOST_ONLY` from the child environment.
- S8 freezes and wakes the talker with `process.send_signal`.
- S2 reads `observer.guid`. S8 and C2 read the private `_thread` and `_read_graph` (ruling, `skeleton` step 2; cost:
  tests touch two private names).
- After a slow run, no bench process may be left (the `pgrep` command above).
- Test ids of this module: F12, F14, S1 to S5, S8, C1, C2 (all `skeleton`), S9 (`clickable-graph`, Task 0), and
  F301 to F303, F316, F323, S301, S302, S307, S310, C302 (`inspect`), F607 to F611 (`groundwork`), F612 and S602
  (ADR-093), F924 to F927 (`release`), and F1006, F1007, F1009, S1001 to S1010 and S1012 (`distros`), and F1027 and S1021 (`early-rows`),
  and F1104 to F1110, F1112 to F1117, F1133, S1106, S1108 to S1114, S1117, S1134, S1135, C1107, C1110, C1114 and
  H1117 (`zenoh`).
- The Zenoh slow tests run on the Zenoh bench: its router listens on 127.0.0.1:17447 and its nodes use domain 71,
  with one more node on 72 for S1112. No test talks to port 7447, where the owner's stack runs.
- S1 attaches the observer with no tap. Its code does not change with `inspect`: it still checks that the observer
  alone adds no node and no subscription.

## Boundaries

- **Always:** keep the observer read-only; use test domains 71 to 73; stop only the processes a test started. Keep
  every tap best effort and volatile, on the observer's own participant. On Zenoh: a client session with shared
  memory off, and every tap through a ring.
- **Ask first:** any new DDS entity; a change to the tick period ([ADR-010](../docs/decisions/ADR-010-poll-alive-set.md)),
  to claim keeping ([ADR-011](../docs/decisions/ADR-011-never-drop-node-claims.md)), to the participant index
  ([ADR-012](../docs/decisions/ADR-012-no-participant-index.md)) or to the `lo` config
  ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)); a change to the `Observer` protocol, which the server,
  the CLI and the scan depend on.
- **Never:** create a DDS writer; create a reader on any topic other than the three builtin discovery topics,
  `ros_discovery_info` and the taps the caller asks for (R301); open a tap the caller did not ask for, or a second
  participant for taps; import `rclpy` or any ROS Python package; import `cyclonedds` outside `dds_observer.py`,
  `dds_taps.py` and `xtypes_msg.py`; take a participant index; start a node or a participant on domain 0; stop bench
  nodes by name with `pkill -f`. On Zenoh: declare a liveliness token, a publisher or a queryable; `put` or `delete`;
  give a tap a `Callback` handler; import `zenoh` outside `zenoh_observer.py`; talk to a router on port 7447 in a
  test; stop or restart the owner's Docker stack.

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R9 | Read only. The DDS observer SHALL create one participant, one reader for each of the three builtin discovery topics, and one reader on `ros_discovery_info`, and nothing else, except one reader per tap of R301. | S1, S301 | built, passing. The exception for taps is built ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md); S301, 2026-11-22); S1 attaches no tap |
| R10 | Raw graph. While the DDS observer runs, it SHALL read the alive set every 200 ms and call `on_change` when the raw graph differs from the last one it delivered. It SHALL skip a `ros_discovery_info` sample that carries no data. | S2, S8, F608, F611 | built, passing; F608 and F611 (`groundwork`) 2026-11-26 |
| R11 | Self. The DDS observer SHALL leave its own participant and its own endpoints out of the raw graph. | S2 | built, passing |
| R12 | Arrival and removal. When a process starts or stops on the domain, the DDS observer SHALL deliver a raw graph with or without its records. When DDS drops a process that still runs and then hears it again, the DDS observer SHALL deliver a raw graph with its node claim again. | S3, S4, S8, S9, F611 | built, passing; F611 (`groundwork`) 2026-11-26 |
| R13 | Localhost range. If `CYCLONEDDS_URI` is not set, and `ROS_AUTOMATIC_DISCOVERY_RANGE` is `LOCALHOST` or `ROS_LOCALHOST_ONLY` is `1`, then `pick_config` SHALL return the localhost XML in Design; otherwise it SHALL return None. | F12, S5 | built, passing. S5 and S9 passed on 2026-11-21 with the XML of [ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md). Amended by R1005 (`distros`): the range variable gets `RANGE_XML` |
| R15 | Fake observer. While the fake observer runs, it SHALL deliver the raw graph of each frame when its `at` time passes, and SHALL restart the frames every `loop_seconds` when that value is a number. | F14 | built, passing |
| R301 | Taps. While a topic is in the wanted set, the DDS observer SHALL hold one best-effort, volatile reader on `rt/<name>` with the topic's DDS type name, on its own participant. Within 1 s after the topic leaves the wanted set, it SHALL drop that reader. It SHALL create no writer, no node and no other participant for taps. | S301, F609 | built, passing (S301, 2026-11-22; F609, 2026-11-26) |
| R302 | Tap report. `tap_report` SHALL give, for each open tap, the `TapState` of Design, and the newest sample's received bytes, untouched. | S302, S310 | built, passing (S302, 2026-11-22; S310, 2026-11-23). S303 is retired with R338 |
| R303 | Rate. `RateCounter` SHALL compute `hz`, `bytes_per_s` and `mean_size` over the samples of the last 5 s by the rule in Design. | F301 | built, passing (F301, 2026-11-22) |
| R304 | Type hash. `type_hash` SHALL return the `typehash` value of a USER_DATA text when it is a RIHS01 hash, and None otherwise. | F302 | built, passing (F302, 2026-11-22) |
| R305 | Fake taps. The fake observer SHALL report each wanted topic by the `taps` script of its scenario file, on its own clock, as Design says. | F303 | built, passing (F303, 2026-11-22) |
| R338 | Writer's own type. If an alive writer of a tapped topic announces an XTypes type, then the DDS observer SHALL read the topic with that type, fetched from the writer, SHALL reopen a tap that was opened with another type, and SHALL still keep each message's received bytes. | S310, F609, F610 | built, passing (S310, 2026-11-23; F609, F610, 2026-11-26). Amended by R1002 (`distros`): only for a writer that announces no ROS type hash |
| R339 | `.msg` spelling. `msg_texts` SHALL spell a final or appendable struct and every struct it nests as `.msg` texts by the table in Design, SHALL return None for a type with a part the table does not spell, and `tap_report` SHALL carry the texts of each fetched type by ROS type. | F323, S310 | built, passing (F323, S310, 2026-11-23) |
| R609 | Gid sizes. The DDS observer SHALL read a `ros_discovery_info` message whose Gids have 16 bytes and one whose Gids have 24 bytes, on one domain at once, and SHALL give each Gid as its 16-byte DDS GUID ([ADR-093](../docs/decisions/ADR-093-read-both-gid-sizes.md)). | F612, S602 | built, passing (F612, S602, 2026-11-30). Before the fix S602 saw only `/talker` |
| R334 | Any message type. A tap SHALL receive the messages of a ROS writer of any message type, whatever bytes a message starts with: the layout of the tap's reader type SHALL declare no field, so Cyclone's layout check passes every message. | F316, S307 | built, passing (F316, S307, 2026-11-23). Before the fix S307 read 0 messages and 320 `deserialization` lines in 8 s |
| R924 | **Read a PID** (`release`). `host.read_proc(pid)` SHALL return the target of `/proc/PID/exe`, the words of `/proc/PID/cmdline` and `/proc/PID/comm`, each as ASCII text by `ascii_text`, each None or empty when it cannot be read, and None when none can; it SHALL raise nothing. | F924 | built, passing (F924) 2026-11-30 |
| R925 | **Keep the right program** (`release`). `LocalPrograms` SHALL read only the participants `Processes.local` names, each once while it stays in the graph, and SHALL keep a program only by the check of Design: the announced process name's last path part equals that of `argv[0]`, or its first 15 characters equal `comm`; with no process name, unchecked. | F925, F810 | built, passing (F925, F810) 2026-11-30 |
| R926 | **Program words and the cut** (`release`). A kept program's `argv` SHALL hold the program words, or every word only with `cmdline`, and `argv` and `exe` SHALL each be cut to 512 characters joined by one space, the cut word ending with `...`. | F926 | built, passing (F926) 2026-11-30 |
| R927 | **Fake programs** (`release`). The fake observer's `processes.read(pid)` SHALL answer the scenario's `programs` entry of `pid`, and None for any other PID. | F927 | built, passing (F927) 2026-11-30 |
| R1071 | **Fake host, loop and ended writers** (`release`). The fake observer SHALL name the scenario's host, SHALL read `ended` inside the loop, and SHALL report a scripted topic whose writers all belong to ended processes with no rate and no new sample, as Design says. | F1071, F14, F303 | built, passing (F1071, F14, F303) 2026-12-01 |
| R608 | Tap spec (`groundwork`). If the ROS type of a wanted topic's `TapSpec` differs from the ROS type its open tap was opened for, then the DDS observer SHALL drop that tap and open one of the new type in the same poll. A change of `selected` alone SHALL keep the open tap and its counts. | F607 | built, passing (F607) 2026-11-26 |
| R964 | Kept claims (`release`). If more than 4096 `ros_discovery_info` samples are kept, then the DDS observer SHALL drop the longest-kept samples of participants that are not alive until 4096 remain, and SHALL NOT drop the sample of an alive participant ([ADR-109](../docs/decisions/ADR-109-bounded-claims-and-sightings.md)). | F962 | built, passing (F962) 2026-11-30 |
| R1001 | Readers match by name (`distros`). The reader on `ros_discovery_info` and each tap reader of the type with no field SHALL announce no XTypes type, so that Cyclone matches it with a writer by topic name and type name alone. If the binding keeps its type information where `name_matched_reader` does not find it, then the reader SHALL be a plain one and the process SHALL log one warning ([ADR-111](../docs/decisions/ADR-111-readers-announce-no-type.md)). | S1001, S1002, S1003, S1009, F1009 | built, passing on all six distributions (2026-11-30). Before the change S1001 to S1003 failed on Kilted: no Fast DDS node name, 0 matched writers |
| R1002 | A ROS writer's type (`distros`). The DDS observer SHALL take a topic's announced XTypes type only from a writer that announces one and announces no RIHS01 type hash. Amends R338 ([ADR-112](../docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md)). | F1007, S1003, S1009, S310 | built, passing (F1007; S1003 and S1009 on all six) 2026-11-30 |
| R1005 | Localhost configs (`distros`). If `CYCLONEDDS_URI` is not set and `ROS_AUTOMATIC_DISCOVERY_RANGE` is `LOCALHOST`, then `pick_config` SHALL return `RANGE_XML` of Design; else if `ROS_LOCALHOST_ONLY` is `1`, it SHALL return `LOCALHOST_XML`; else None. Amends R13 ([ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)). | F12, F1006, S1006, S5 | built, passing (F12, F1006; S1006 on all six) 2026-11-30 |
| R1007 | Distro bench (`distros`). Where `ROSLURK_DISTRO` names a distribution, the bench SHALL start that distribution's nodes, from its pixi environment or from the Iron image, while roslurk runs from the environment of the test process; `pixi run test-distro DISTRO` SHALL run the tests marked `distro` on it. A stopped bench SHALL leave no process ([ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md)). | S1001 to S1010, S1012 | built, passing on Humble, Iron, Jazzy, Kilted, Lyrical and Rolling (2026-11-30) |
| R1027 | A second observer of one domain (`early-rows`). With an `instance`, the DDS observer SHALL create its domain and its participant under that id, and `external_domain(config, domain)` SHALL return the config with `<ExternalDomainId>domain</ExternalDomainId>` as the first element of `<Discovery>`. With `instance` None the observer SHALL be as before | F1027, S1021 | built, passing (F1027, S1021) 2026-11-30 |

Slow-test status comes from the last full slow run: 2026-11-21, 15 passed in 134 s, no bench process left.

Tests:

| ID | Setup | Action | Expected | Requirement |
|---|---|---|---|---|
| S1 | bench talker and listener on domain 71; observer attached for 5 s | `ros2 node list` and `ros2 topic info /chatter -v`, both with `--no-daemon --spin-time 4` | exactly `/listener` and `/talker`; subscription count 1 | R9 |
| S2 | the same bench | observe up to 10 s, assemble | nodes `/talker`, `/listener`; topic `/chatter`, type `std_msgs/msg/String`, one publisher on `/talker`, one subscriber on `/listener`, both `reliable` and `volatile`; vendors `Fast DDS` and `Cyclone DDS`; each `pid` equals the child PID; no participant with the observer's GUID | R10, R11 |
| S3 | the same bench, observer attached | send SIGINT to the talker | within 5 s a raw graph without `/talker` | R12 |
| S4 | observer attached to an empty domain 72 | start a listener | within 10 s a raw graph with `/listener` | R12 |
| S5 | bench talker and listener on domain 72, started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | run `dump --on 72 --seconds 6` as a child process with the same variable set | the printed snapshot has `/talker` and `/listener`, and source `dds` 72 | R13, R14 (R14 in [SPEC-cli.md](SPEC-cli.md)) |
| S9 | an observer with `interface_config(["lo"])` on domain 73; 3 s later a Fast DDS talker and a Cyclone listener start with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | observe up to 10 s | a raw graph with `/talker` and `/listener` | R12, R13 |
| S8 | bench talker on Fast DDS on domain 72; observer attached; a raw graph with a node claim `/talker` was delivered | send SIGSTOP to the talker, wait 30 s, send SIGCONT | during the freeze a raw graph without the talker's participant arrives; within 10 s of SIGCONT a raw graph arrives with that participant and the node claim `/talker`; the observer thread is still alive | R10, R12 |
| S602 | domain 72: a Fast DDS talker, and `humble_process.py`: a `/chatter` writer and one `ros_discovery_info` message with 24-byte Gids that names `/humble_talker` | observe up to 10 s, assemble | nodes `/talker` and `/humble_talker`; the publishers of `/chatter` are exactly these two | R609 |
| C1 | bench talker on Fast DDS, domain 71 | SIGKILL the talker | record seconds until `/talker` is gone; do not assert. Under 25 s is expected from the 20 s lease that spike 1 read | [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md) |
| C2 | the S2 bench | time 50 ticks | record the mean tick time in ms | [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md) |
| F12 | six environments: empty; `LOCALHOST`; `LOCALHOST` with `ROS_LOCALHOST_ONLY=1`; range `SUBNET` with `ROS_LOCALHOST_ONLY=1`; `ROS_LOCALHOST_ONLY=1`; `LOCALHOST` with `CYCLONEDDS_URI` set | `pick_config` | None; `RANGE_XML`; `RANGE_XML`; `LOCALHOST_XML`; `LOCALHOST_XML`; None (changed with R1005: the range variable gave `LOCALHOST_XML` before) | R13, R1005 |
| F14 | `scenario_small.json` and a fake clock | advance to 0, 3.1, 6.1, 9.1 s | raw graphs with 5, 6, 5, 6 nodes | R15 |
| F301 | a `RateCounter`; 51 samples of 120 bytes 0.02 s apart from 0 s; then the same 51 in five takes of 0.2 s; then a fresh counter with one sample, then a second 8 s later; then nothing for 31 s | `state(now, 0)` | `hz` 50.0 within 0.01 and `mean_size` 120; the same from five takes; one sample gives None; two samples 8 s apart give 0.125; 31 s later `hz` None and `bytes_per_s` 0 | R303 |
| F302 | `b"typehash=RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18;"`; the same with another pair first; `b""`; `b"typehash=RIHS01_xyz;"`; `b"typehash=RIHS02_<64 hex>;"` | `type_hash` | the hash; the hash; None; None; None | R304 |
| F303 | `tests/fixtures/scenario_inspect.json` and a fake clock | `set_taps` with `/chatter` and `/typed`; advance 0.15, 1.0 s; drop `/chatter` | at 0.15 s `/chatter` has `received` 1 and `hz` None; at 1.0 s `received` 10, `hz` 10, the newest sample is the file `chatter-0.cdr` again, `type_hashes` the scripted hash; `/typed` has `matched` 0; after the drop the report has no `/chatter` | R305 |
| S301 | bench talker and listener on domain 71; observer attached, then `set_taps({"/chatter": TapSpec("std_msgs/msg/String")})` for 6 s, then `set_taps({})` | `ros2 node list` and `ros2 topic info /chatter -v` (both `--no-daemon --spin-time 4`) during the tap and 10 s after | during: exactly `/listener` and `/talker`; subscription count 2, one of them `BEST_EFFORT` of node `_CREATED_BY_BARE_DDS_APP_`. After: subscription count 1 | R9, R301 |
| S302 | domain 71: the Fast DDS talker (`/chatter`, 1 Hz) and a Cyclone `ros2 topic pub -r 50 /joint_states sensor_msgs/msg/JointState` with names `hip`, `knee`, `ankle` | tap both for 12 s | `/joint_states` `hz` 50 ± 1 and `mean_size` 120; `/chatter` `hz` 1.0 ± 0.1; the newest `/chatter` bytes contain `Hello World: `; `matched` 1 each; `type_hashes` `RIHS01_df668c...` and `RIHS01_a13ee3...` (the spike's values) | R302 |
| F316 | the reader type of `sensor_msgs::msg::dds_::Imu_` | read the type object it announces (`__idl__.get_type_mapping()`); call `deserialize` with the bytes of `tests/fixtures/samples/goal_pose-0.cdr`; ask for the same DDS name again | one struct of that type name with no member; the same bytes; the same class | R334 |
| S307 | domain 72: a Cyclone `ros2 topic pub -r 20 /imu sensor_msgs/msg/Imu` and a Fast DDS `ros2 topic pub -r 20 /pose geometry_msgs/msg/PoseStamped`, each with `header.stamp.sec` 1795446452, so the first four bytes after the encapsulation header are not a valid length | tap both for 8 s | each: `matched` 1, `hz` 20 ± 1, the newest sample has the writer's size (324 and 76 bytes) and bytes 4 to 8 hold the stamp's seconds; the test process's stderr holds no `deserialization` line | R334, R302 |
| S303 | Retired with R338 ([ADR-069](../docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)): it asserted that a writer which announces its type matches no tap. S310 checks the same writer by the new rule | - | - | R302 |
| S310 | domain 72: the S303 writer (`writers.py --layout string --size 8`, 10 Hz), started 0.5 s after the tap is asked for | `set_taps({"/typed": TapSpec("std_msgs/msg/String")})`, wait for 10 messages | within 10 s `matched` 1 and `received` 10 or more; the newest bytes after the encapsulation header start with the length 9 and `xxxxxxxx\0`; `definitions` is `{"std_msgs/msg/String": (("std_msgs/msg/String", "string data\n"),)}`; no `deserialization` line | R302, R338, R339 |
| F323 | final structs `roslurk_test/msg/Point` (`float32`, `bounded_str[8]`) and `roslurk_test/msg/State` (a `uint8[2]`, `uint32`, `bool`, `str`, a nested `Point`, `Point[3]`, `sequence[float64]`, `sequence[int16, 4]`), rebuilt from the type object they announce as `cyclonedds.dynamic` does; a mutable struct, a struct with an enum field, a struct named `Plain::Thing` | `msg_texts` | the two texts of R339's table; the fixture `announced_state-0.cdr` equals the value's own `serialize()`; None for each of the other three | R339 |
| C302 | domain 72: a Cyclone `ros2 topic pub -r 100 /joint_states ...` | 10 s without a tap, then 10 s with a tap | record the publisher's CPU percent of one core in both windows, read from `/proc/<pid>/stat`; no threshold | [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) |
| F607 | open taps of `/a` and `/b`, each opened for `std_msgs/msg/String` with no type id; no announced type id | `plan_taps` with `/a` wanted as `std_msgs/msg/Int32`, and `/b` as `std_msgs/msg/String` with `selected` true | drop `["/a"]`; open `{"/a": TapSpec("std_msgs/msg/Int32")}`: `/b` is neither dropped nor opened | R608 |
| F608 | `Qos()`; `Qos` of `Policy.Reliability.Reliable(1_000_000_000)` and `Policy.Durability.TransientLocal`; of `BestEffort`, `Transient` and `History.KeepLast(10)`; of `Persistent` alone; of `Volatile` and `Reliable(0)`; a plain list of `BestEffort` and `TransientLocal` | `_qos` for `pub` and `sub` | with no policy, `reliable` and `volatile` for a writer, `best_effort` and `volatile` for a reader; then `reliable, transient_local`; `best_effort, transient`; `reliable, persistent`; `reliable, volatile`; `best_effort, transient_local` | R10 |
| F609 | open taps given by spec and type id; type ids announced by DDS topic | `plan_taps` | with nothing open every wanted topic opens; a topic no longer wanted drops; a tap opened with no type id drops and opens again once `rt/a` announces one, stays while that id holds, and reopens when it changes or goes | R301, R338 |
| F610 | three `(GUID, DDS topic, type id)` writers, two of them on `rt/a`; the same in reverse order; none | `announced_types` | `rt/a` takes the type id of the smaller GUID, `rt/b` its only one; the same for the reverse order; `{}` | R338 |
| F611 | kept `ros_discovery_info` samples of two participants: one with nodes `/talker` (one reader GID, two writer GIDs) and `/ns/relay` (none), one with `/listener` | `claims_of` with the first one alive; with both; with none | the first one's two claims with their endpoint GIDs; the second one's claim comes back when it is alive again; no claim | R10, R12 |
| F924 | a temp folder as `host.PROC`: PID 41 with an `exe` link to `/opt/ros/jazzy/lib/demo_nodes_cpp/talker`, `cmdline` `talker\0--ros-args\0`, `comm` `talker\n`; PID 42 with only `cmdline` `a\x1bb\xff\xc3\xa9\\c\xe4\xb8\xad\0`; PID 43, an empty folder; PID 44 missing; PID 45, whose `exe`, `cmdline` and `comm` each raise `PermissionError`, then with a readable `cmdline`; then this test's own PID in the real `/proc` | `read_proc` | 41: the link target, `("talker", "--ros-args")`, `talker`; 42: `exe` None, one word `a\x1bb\xff\u00e9\\c\u4e2d`, `comm` None; 43 and 44: None; 45: None, then its one word; its own PID: `exe` is `os.path.realpath(sys.executable)` and `argv` is not empty. No call raises. Every text is ASCII | R924 |
| F925 | participants on `fake-host` and on `robot`, with and without a PID and a process name; `read` tables of facts | `Processes.local`; `program_of`; a `LocalPrograms` over three snapshots | `local` holds only for `fake-host` with a PID. Kept: name `talker` with `argv[0]` `/opt/x/talker`; name `python3` with `argv` `/usr/bin/python3 /opt/l` and `comm` `l`; name `/opt/x/talker` with `argv[0]` `talker`; name `a_very_long_process` with `comm` `a_very_long_pro`; no name with `argv[0]` `/usr/bin/bash`. Not kept: name `talker` with `argv[0]` `/usr/bin/bash` and `comm` `bash`; facts None; facts with `comm` alone. `read` ran once per local id over two equal snapshots, never for `robot` or a missing PID, and again for an id that left and came back | R925 |
| F926 | `argv` lists: a C++ talker with `--ros-args -r x`; `/usr/bin/python3 /opt/l --ros-args`; `python3 -m x`; `/opt/pythonista/run secret`; empty; long words | `program_words`, plain and with `cmdline`; `bounded` | `("/opt/x/talker",)`; the interpreter and `/opt/l`; `("python3",)`; `("/opt/pythonista/run",)`; `()`; with `cmdline` every word. A 600-character word gives 509 characters and `...`; two 300-character words give the first and 208 of the second with `...`; 510 and 1 characters stay whole (512); 511 and 5 give the first alone | R926 |
| F927 | `tests/fixtures/scenario_inspect.json` | `FakeObserver(...).processes.read` of PIDs 1002, 1001 and 1003; `with_local` of the first frame's snapshot with those processes | the talker's facts; the listener's with `comm` `listener`; None. The section holds the talker (`argv` its path alone) and the listener (`/usr/bin/python3` and the script, not `--ros-args`), and not `/robot/viz`, whose PID runs `bash` | R927, R925, R926 |
| F1071 | a scenario with `host` `demo-host`, `loop_seconds` 10, a writer of `/scan` and of `/diag` in PID 7 that ends at 4 s, a second writer of `/diag` in PID 8, and taps of both at 10 Hz; a fake clock | `poll`; `set_taps`; `tap_report` at 2, 5 and 11 s; `processes` | `host` `demo-host`; at 2 s both counting; at 5 s `/scan` with `hz` None, no newest sample and `matched` 1, `/diag` counting; PID 7 not alive at 5 s and alive at 11 s; at 11 s `/scan` counting again | R1071 |
| F612 | messages with no node, one node with no endpoint, one node and two nodes, each packed with 16-byte and with 24-byte Gids; `tests/fixtures/discovery_info_humble.cdr` | `ParticipantEntitiesInfo.deserialize`, then `claims_of` | the same owner GUID and the same claims from both sizes; from the file the node `/costmap_node` with 17 endpoint GUIDs of 16 bytes that share the participant's first 12 | R609 |
| F962 | 4100 kept samples, GUIDs 0 to 4099 in that order; the alive set {0, 1, 4099} | `keep_claim` of GUID 2 again, then `prune_claims` with the limit 4096; then with the limit 4; then 5 alive samples and the limit 4 | 4096 samples: GUIDs 3 to 6 are gone and 2 is the newest; then 0, 1, 4099 and 2 remain; then all 5 stay | R964 |
| F1006 | `RANGE_XML` | parse it | no `Interfaces` element; `AllowMulticast` `false`; `ParticipantIndex` `none`; one peer, `localhost`; `InitialLocatorPruneDelay` `inf` and `SPDPInterval` `1 s` | R1005 |
| F1009 | a topic object that is no DDS entity; `DataReader` replaced by a recorder | `_size_addresses`; `name_matched_reader` twice | None; both calls create a plain reader with the given QoS; one warning in all | R1001 |
| F1007 | a type id with no USER_DATA, with empty USER_DATA, with `enclave=/;`; with `typehash=<hash>;`; with Lyrical's `typehash=<hash>;sertypehash=<hash>;`; no type id with and without a hash | `takes_announced_type`; `type_hash` of Lyrical's text | true, true, true; false; false; false, false; the first hash | R1002 |
| S1001 | the distro bench on domain 73: a Fast DDS talker and a Cyclone listener | observe up to 15 s, assemble | nodes `/talker` and `/listener`; `/chatter` of the distribution's type, one publisher on `/talker`, one subscriber on `/listener`, both reliable and volatile; the Cyclone participant has this host's name, the listener's PID and the process name `listener`; the Fast DDS participant has this host's name and the talker's PID, and on Humble neither; its process name is None | R1001, R1007, R1003 ([SPEC-snapshot.md](SPEC-snapshot.md)) |
| S1002 | once per vendor: an `add_two_ints_server` and a `fibonacci_action_server`, both on Fast DDS, then both on Cyclone | observe, assemble | service `/add_two_ints` of `example_interfaces/srv/AddTwoInts` served by `/add_two_ints_server`; action `/fibonacci` of the distribution's type served by `/fibonacci_action_server`; of the two nodes' services the hide rule keeps `/add_two_ints` only, and every hidden one is a parameter service or `get_type_description`, which exists from Iron on; their topics are `/parameter_events` and `/rosout`, both hidden | R1001, R1007 |
| S1003 | Fast DDS: the talker, and `ros2 topic pub -r 20` of `/joint_states` (`sensor_msgs/msg/JointState`, three names) and `/tf` (`tf2_msgs/msg/TFMessage`, one transform) | tap the three topics for 8 s | each: `matched` 1 and messages received; the newest bytes hold `Hello World: `, `ankle` and `base_link`; `/joint_states` reads 20 Hz ± 2; `definitions` is empty; from Iron on each tap has one hash, `/joint_states` `RIHS01_a13ee3...` and `/chatter` the distribution's; on Humble no tap has a hash | R1001, R1002, R302 |
| S1009 | Cyclone: the same two publishers, with no Fast DDS publisher beside them | tap both for 8 s | as S1003 without `/chatter` | R1001, R1002 |
| S1004 | the four pairs of S501, from the distribution's `ros2` | `roslurk doctor --on 73 --seconds 6 --json` | exit 1; the three errors of S501 on `/doctor_rel`, `/doctor_dur` and `/doctor_types`, and no other finding on `/doctor_*` | R1007 |
| S1005 | the talker and the listener | `roslurk scan --json --seconds 10 --passive` | one row for domain 73 with a Fast DDS and a Cyclone participant, found by multicast | R1007 |
| S1006 | an observer with `pick_config` of the distribution's localhost variable; 3 s later the talker and the listener start with that variable | observe up to 15 s | a raw graph with `/talker` and `/listener` | R1005 |
| S1012 | the talker and the listener started with the distribution's localhost variable | `roslurk scan --json --seconds 6`, then `roslurk ls --on` the address of the row that names `lo` | one such row; its vendors and the nodes that `ls` lists are both vendors' on Humble, Iron, Jazzy and Kilted, and Fast DDS's only on Lyrical and Rolling | R1007; the gap is Task 229 |
| F1027 | `interface_config(["eno1"])`; a config with no `<Discovery>`; `DdsObserver(71, config, ("eno1",), 233)` and `DdsObserver(71)`, not started; `host.interface_names` with `eno1` | `external_domain(config, 71)`; the same of the second config; the two observers' `address`, `source` and `instance`; `open_observer(dds:71:eno1, {}, 233)`, `open_observer(dds:71:eno1, {})` and `open_observer(dds:71, {}, 233)` | the config with `<Discovery><ExternalDomainId>71</ExternalDomainId><ParticipantIndex>none`, and nothing else changed; `ValueError`; both name domain 71, with the instances 233 and None; an observer with instance 233 and that config; one with no instance and the plain config; `ValueError` | R1027 |
| S1021 | the bench on domain 71 | in one process, start `open_observer(dds:71:lo, {})` and `open_observer(dds:71:lo, {}, 233)`, each with a recorder | each delivers a graph with `/talker` and `/listener` within 15 s; both stop | R1027 |
| S1007 | two Cyclone nodes bound to `lo` by `B2_LO_XML` | `roslurk env 73:lo`; the distribution's own `ros2 node list --no-daemon --spin-time 5` on `rmw_cyclonedds_cpp` with the two exported variables | `ROS_DOMAIN_ID` and `CYCLONEDDS_URI` only; the list holds `/talker` and `/listener` | R1004 ([SPEC-cli.md](SPEC-cli.md)) |
| S1010 | the Fast DDS talker; `serve --on 73` with no `--msgs` and no `AMENT_PREFIX_PATH` | a WebSocket client sends `inspect "/chatter"` | a `definitions` of the distribution's string type whose one field is `string data`, `announced` false, from `roslurk's built-in set (Humble)` on Humble and `roslurk's built-in set (Jazzy, Kilted, Lyrical)` on the five others | R1006 ([SPEC-web.md](SPEC-web.md)) |
| S1008 | a Fast DDS talker | leave the bench block | within 5 s no process has the talker's PID | R1007 |

Tests without an id:

| Test | Checks | Added |
|---|---|---|
| `tests/test_cli.py::test_interface_config_binds_names_and_pings_localhost_for_lo` | both interfaces named; `localhost` peer and `ParticipantIndex none` with `lo`; no peer for `eno1` alone; an odd name stays valid XML; the two `lo` elements of [ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md) with `lo`, and neither for `eno1` alone | `skeleton`, with the `lo` change; extended in `clickable-graph` Task 0 |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C1 | seconds until a hard-killed Fast DDS node is gone | under 25 | 20.1 (at the `skeleton` step 2 gate, and again after the `lo` change); 20.1 in the full slow run of 2026-11-21 | 2026-11-19, 2026-11-21 |
| C2 | mean observer tick in ms on the bench | none | 1.66 with 2 nodes; 1.76 after the `lo` change; 1.67 in the full slow run of 2026-11-21 | 2026-11-19, 2026-11-21 |
| - | slow suite at the `skeleton` step 2 gate | all pass, no bench process left | S1 to S6, S8, C1, C2: 9 passed in 69 s; none left | 2026-11-19 |
| - | full slow suite, with `CYCLONEDDS_URI` unset | all pass, no bench process left | 15 passed in 134 s; `pgrep` printed 0. With S7: 16 passed in 139 s, C1 20.1 s, C2 1.71 ms | 2026-11-21 |
| - | full slow suite, with the owner's `lo`-only `CYCLONEDDS_URI` in the shell | none | 13 failed, 2 passed in 160 s (Open Questions) | 2026-11-21 |
| - | fast suite at the `skeleton` step 2 gate | all pass | 25 passed | 2026-11-19 |
| - | this module's fast tests | all pass | 6 passed | 2026-11-21 |
| C302 | CPU of a Cyclone `ros2 topic pub -r 100 /joint_states` without and with a tap, 10 s each | none | 2.4% and 2.2%; 2.6% and 1.5%; 2.2% and 1.7%; 1.9% and 2.0% (four runs). No rise is visible at this rate | 2026-11-22 |
| - | S302 rates on the bench | `/joint_states` 50 ± 1 Hz, `/chatter` 1.0 ± 0.1 Hz | 49.96, 49.97, 49.98 and 49.85 Hz at 120 B; 1.00 Hz | 2026-11-22 |
| - | full slow suite at the `taps` gate | all pass, no bench process left | 20 passed in 216 s; `pgrep` 0 | 2026-11-22 |
| - | S307 on the bench | each topic 20 ± 1 Hz, no `deserialization` line | before the fix: 0 and 0 received, 320 lines. After: 159 and 160 received in 8 s, 0 lines | 2026-11-23 |
| - | the tap tests after R334 | all pass, no bench process left | `pixi run test` 141 passed; `tests/slow/test_taps.py` 5 passed in 74 s (S302 49.96 Hz, C302 1.4% and 1.5%); S304 and C301 of `test_end_to_end.py` passed (C301 6.4%, 49 of 50 topics counting, 4917 msg/s, 353 506 B/s); no bench process left. The full slow suite was not run | 2026-11-23 |
| - | an XCDR2 message through a tap, by hand, domain 73 | none | a plain Cyclone writer with the no-field type and the encapsulation header `00 07`, 20 Hz: 138 received in 7 s, bytes unchanged. No test holds this | 2026-11-23 |

## Out of Scope (Deferred)

The build order of the slices is in [../tasks/plan.md](../tasks/plan.md).

- Zenoh observer and node-to-PID mapping for rmw_zenoh: specified in `zenoh` (R1104 to R1117), not built
  ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)). Still out: a router on another host in the
  bench, two routers, routers found by multicast scouting, peers with no router, TLS, QUIC or access control, a PID
  of another user's process, rmw_zenoh on other distributions (Task 232), Zenoh systems that are not rmw_zenoh
  (`zenoh-bridge-ros2dds`, `zenoh-plugin-ros2dds`), and a Zenoh tap on a service or action type, so no service
  request or reply payload.
- Process info for local nodes (PID and executable): specified in `release` (R924 to R927). Open files, the
  environment and the full command line beyond `show --cmdline`: not in `release`. A per-host agent for process info
  on remote machines: parked. Process stats (CPU, memory) for local nodes: parked.
- Interface picks from the browser and how a pick reaches the backend: specified for `networks` in
  [SPEC-web.md](SPEC-web.md) (R410 to R420). The observer does not change: `serve` builds one `DdsObserver` per
  named address, with the config its interfaces give.
- A Fast DDS super-client observer that reads a system behind a Discovery Server: parked
  ([ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md)).
- Marking stale nodes, such as a hard-killed Fast DDS node inside its lease: `timeline`.
- Taps for a CLI command (`roslurk hz`, `roslurk echo`): parked ([ADR-034](../docs/decisions/ADR-034-rates.md)). Only
  `serve` taps ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)).
- Taps on services, actions, or a topic with no `rt/` name. Not in `inspect`.
- Open from `distros`, each a task in [../tasks/todo.md](../tasks/todo.md): host and PID of a Humble Fast DDS
  process (Task 228); the scan's probe and the `lo` address on a range system with Cyclone DDS 11 (Task 229); the
  distributions as Ubuntu builds them (Task 231); `rmw_zenoh_cpp`, Connext and a Discovery Server per
  distribution (Task 232); the announced type of a ROS writer as a definition (Task 233); Cyclone's `invalid type
  object` lines on Kilted (Task 235); the name of a remote Fast DDS 3 host (Task 236).
- An expiry for kept node claims: only if a long session shows memory growth; parked
  ([ADR-011](../docs/decisions/ADR-011-never-drop-node-claims.md)).
- Gating the full read on unread samples: only if C2 shows high CPU at scale; parked
  ([ADR-010](../docs/decisions/ADR-010-poll-alive-set.md)).
- Environments that spike 1 did not test: a second host, Fast DDS Discovery Server, shared-memory-only transport, DDS
  security, Fast DDS 3.x and composable containers. V1 claims nothing for them. Actions were on that list too; S6 now
  covers one Cyclone action server. Discovery Server gets a scan answer in `networks`: the scan names the server and
  the domains it cannot read (R403, R404 of [SPEC-scan.md](SPEC-scan.md)). A second
  host is the optional owner check H104 in [SPEC-scan.md](SPEC-scan.md).

## Open Questions

Answered for `networks` on 2026-11-22:

- Default interface picks: the page's address form checks the physical interfaces and `lo` at the start (Q13 of
  [SPEC-web.md](SPEC-web.md)). A scan row keeps the interfaces of its address.
- One participant on every picked interface, or one per interface: one observer per address. The scan splits a
  domain into reach groups, so two systems that share a domain ID get two addresses (R401 of
  [SPEC-scan.md](SPEC-scan.md), [ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md)).
- Whether Cyclone accepts a new config for a domain in a running process: yes, once the domain's last entity is
  deleted; two configs for one open domain fail with `DDS_RETCODE_PRECONDITION_NOT_MET` (spike 5, measured). So one
  `serve` opens one address per domain at a time ([ADR-059](../docs/decisions/ADR-059-address-in-the-url.md)).
- Systems bound to `lo` already have a tested answer: an observer bound to `lo` with a `localhost` peer
  ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)).

Decided in the `release` slice:

- Node-to-PID mapping for rmw_zenoh. DDS nodes already carry a PID in discovery. Parked with `zenoh` on 2026-11-30:
  roslurk read no Zenoh graph, so it had no node to map. Answered for `zenoh` on 2026-12-01: the router's admin space
  and this host's TCP socket table (R1115 to R1117,
  [ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md)).

From the build:

- The slow tests inherit `CYCLONEDDS_URI` from the shell, and the bench passes it on to its nodes. The owner's shell
  sets a `lo`-only value with multicast off. With it, 13 of 15 slow tests failed on 2026-11-21: the observer and the
  scan saw only the Fast DDS talker, or nothing. With `env -u CYCLONEDDS_URI`, all 15 passed. Proposed: the bench and
  the observer tests drop `CYCLONEDDS_URI` from the child environment, as S5 already does. Not built; it needs a task.
- The CPU cost of a 200 ms tick at 300 nodes is not measured. C2 measured 2 nodes.

Builder's rules for `inspect` (applied in this spec on 2026-11-22; open for the owner). Each binds until the owner
changes it. The page and server rules are Q12 of [SPEC-web.md](SPEC-web.md).

| Gap | Rule applied |
|---|---|
| One participant or two for taps | The observer's own participant. A second one would cost one more discovery announcement and a second set of builtin readers. ADR-012's `ParticipantIndex none` holds for it either way |
| Which thread reads the taps | A second daemon thread, `dds-taps`, at 20 ms. The discovery tick keeps its 200 ms (ADR-010). The taps thread starts only when a caller first asks for a tap, so `scan` and `dump` never start it |
| How the server gets samples | It pulls: `tap_report` every 100 ms gives the rates and the newest sample per topic. A call per sample would wake the server loop up to 5000 times a second |
| Where the type hash comes from | The matched writers' USER_DATA, through `get_matched_publication_data`. Those two calls were read in the `cyclonedds` 11.1.0 source, not run; the spike read USER_DATA from the builtin publication reader instead, which is the fallback |
| The reader's history depth | `KeepLast(1000)`, the spike's measured value. A large type gets `KeepLast(4)`: at 921 600 bytes a sample, 1000 would hold about 0.9 GB if the thread stalled |
| A topic with several types | One tap, on the topic's first type in sort order. The rest are not read |
| Durability | Volatile, always. A volatile reader gets no history from a transient-local writer, so `/robot_description` shows only its next publish. Whether a best-effort transient-local reader would get the history is untested |
| Rate times | The take time, `time.monotonic()`. The sample's source timestamp would undo the 20 ms batching, but the spike did not read it |
| A fake script with `matched` 0 (step `taps`) | It reports no sample and no rate, as a real tap that matched no writer. Read literally, R305 would count it at its `hz`, and B304 and B306 could not show `no match`. Cost if wrong: one condition in `fake_observer.py` |
| How S301 holds the tap (step `taps`) | From the first sample until both `ros2` commands of "during" return, about 10 s, not a fixed 6 s: each command spins 4 s. Cost if wrong: none; the check is the same |

Applied by the builder in step `taps` (2026-11-22), beside the two rows above:

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| Where the list of large types lives | `observer.LARGE_TYPES`, beside the protocol, so `dds_observer.py` (the history depth) and `budget.py` (rule 4) share one list | None |
| `set_taps` before `start` | The wanted set is kept, and `start` opens it | None |
| What `RateCounter.state` returns | A small `Rate(hz, bytes_per_s, mean_size)` that `TapState` copies | None |
| A writer process for S303, S310 and C301 | `tests/slow/writers.py`, a plain Cyclone writer in a child process, started by `Bench.writer`. A writer in the test process would match the tap inside one Cyclone domain, not over the wire | None |
| Where `msg_texts` lives | In `xtypes_msg.py` from `groundwork` (in `dds_observer.py` before): it reads the binding's annotation classes, so it imports `cyclonedds` | None |
| Which writer names a topic's type when two announce different ones | The one with the smallest GUID; the tap matches it, and a writer of another type does not match | A topic with two writer types reads one of them |
| The C301 writers after R334 (2026-11-23) | `writers.py --layout bytes` announces a type with no field, the tap's own layout since R334, so the taps of C301 still match it. It sends the same bytes as before: a `sequence<uint8>` of `--size` bytes | None; C301 measures the same load |

`get_matched_publications` and `get_matched_publication_data` worked on `cyclonedds` 11.1.0 (S302 read both hashes),
so the fallback above is not used.

Questions for the owner, not blocking:

- Should a tap of a transient-local topic be transient local too, so a click on `/robot_description` shows it at once?
- Should a tap read the sample's source timestamp for its rate?
- Zenoh: a burst of token changes holds its sender while roslurk's session receives it (Known risks). Is that worth
  an upstream report to Zenoh, or a limit in the README?

Known risks:

| Risk | Cost if it bites | Mitigation |
|---|---|---|
| Polling 6000 endpoints every 200 ms is slow in Python | High CPU in the backend | C2 measures the bench; [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md) names the fix: gate the full read on unread samples |
| A hard-killed Fast DDS node stays visible until its lease ends | A dead node shows for up to about 20 s | C1 measures it (20.1 s); the `timeline` slice marks stale nodes |
| Other DDS traffic on the test domains 71 to 73 | Slow tests see extra nodes | Tests assert on named nodes, not on totals, except S1 |
| A Humble message that Cyclone's check passes and Python cannot decode: the check reads only its first 24 bytes (ADR-093) | It raises inside `take`: that batch of messages is lost and the log says `observer tick failed` | None; not seen |
| The `claims` dict grows by one entry per process ever seen | Memory grows over a long session | Add an expiry if a long session shows growth; not measured |
| A writer that announces its XTypes type, and whose type the fetch cannot get in 2 s | The tap matches none of its writers and the row reads `no match` | The fetch is retried each time the tap opens again; the log names the type |
| A big-endian writer's message reaches the page with the byte-order flag of the host, and its content still big-endian (the layout check, Design). Read in the `cyclonedds` 11.1.0 source, not run: the bench has no big-endian writer. The `sequence<uint8>` type had the same fault and also swapped the first four bytes | The page decodes such a message wrongly | None today. ROS 2 on x86 and ARM writes little-endian |
| A later `cyclonedds` refuses a struct with no field | No tap opens | `pixi.toml` pins `cyclonedds` under 12; F316 and S307 fail on the upgrade |
| A best-effort tap misses messages on a lossy network | A rate reads lower than the writer sends | The page says the rate is the rate roslurk receives. Every spike number is from one host over loopback; H303 in [SPEC-web.md](SPEC-web.md) is the optional check on a second host |
| A burst of rmw_zenoh token changes, as when many nodes start or stop at once, while roslurk watches | The router holds the sender's link until roslurk's session has the burst: on the bench 30 000 samples delayed the sender's next messages 2 to 5 s, and with roslurk's tick held most were lost and its `close` timed out (Facts, S1135). A launch of 100 nodes is about 2000 tokens | None in roslurk: the slow part is Zenoh's hand-off of token samples to roslurk's session, and a thread that emptied the FIFO at once did not help. Open for the owner |
| A reliable writer sends each message to the tap | The watched writer does more work | Best effort means the writer keeps nothing for the tap and waits for no acknowledgement. C302 records the writer's CPU with and without a tap |

## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md): observe only.
- [ADR-068](../docs/decisions/ADR-068-address-names-an-ipv4-address.md): an interface entry may be one IPv4 address.
- [ADR-069](../docs/decisions/ADR-069-taps-take-the-writers-announced-type.md): a tap reads a typed writer with its
  own type.
- [ADR-004](../docs/decisions/ADR-004-fresh-code.md): fresh code, nothing copied from `ros2graph_explorer`.
- [ADR-006](../docs/decisions/ADR-006-native-observers.md): native observers, a plain Cyclone participant, no rclpy.
- [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md): poll the alive set every 200 ms.
- [ADR-011](../docs/decisions/ADR-011-never-drop-node-claims.md): never drop a node claim.
- [ADR-012](../docs/decisions/ADR-012-no-participant-index.md): take no participant index.
- [ADR-013](../docs/decisions/ADR-013-loopback-systems.md): read systems bound to `lo` with an observer bound to `lo` and a `localhost` peer.
- [ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md): bound to `lo`, the observer never prunes its initial peers and pings them every second.
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md): with no address, follow `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`, which `pick_config` respects.
- [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md): in `inspect`, taps on the topics the page names, best effort, with no node.
- [ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md): a bench of each distribution's own nodes.
- [ADR-111](../docs/decisions/ADR-111-readers-announce-no-type.md): the readers announce no XTypes type.
- [ADR-112](../docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md): a ROS writer's type is not fetched.
- [ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md): two configs for a system kept on its host.
- [ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md): the Zenoh tokens become one raw graph in DDS spelling (`zenoh`, proposed).
- [ADR-147](../docs/decisions/ADR-147-zenoh-taps-read-through-a-ring.md): a Zenoh tap reads through a bounded ring (`zenoh`, proposed).
- [ADR-148](../docs/decisions/ADR-148-constraints-a-zenoh-floor.md): the Zenoh floor of CONSTRAINTS.md (`zenoh`, proposed).
- [ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md): Zenoh processes from the router's admin space (`zenoh`, proposed).
- [ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md): `eclipse-zenoh` is a dependency (`zenoh`, proposed).
