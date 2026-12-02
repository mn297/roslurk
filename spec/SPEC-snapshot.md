# Spec: roslurk snapshot — V1

The `snapshot` module turns what an observer saw into the graph that every reader gets. It holds the data model
(`model.py`), the rules that turn DDS names into ROS names (`names.py`), the assembly of a raw graph into a snapshot
(`assemble.py`), the scenario files and the shared test fixtures (`scenario.py`, `tests/fixtures/`, and their writer
`tools/write_fixtures.py`). It also holds the
wire schema: the JSON form of a snapshot, written by `to_wire` and read back by `from_wire`. This page is the canonical
wire schema, version 1. The module is built, and every requirement passes its tests. F22 checks that this page names
every field `to_wire` writes (R44).

The `inspect` slice adds the messages around the snapshot: two that the page sends (`inspect`, `watch`) and three that
the server sends back (`rates`, `definitions`, `sample`), all under `schema: 1` (R306 to R308,
[ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)). It also adds a `taps` section to scenario files
(R309). The snapshot itself does not change. Specified and built 2026-11-22.

The `trace` slice adds the change record: `changes.py` says what differs between two snapshots, `messages.py` writes
it as the `changes` message, and `feed.Follower` hands a command each numbered snapshot of a running observer (R711
to R716). The `timeline` slice adds one schema version per message type, the history of past snapshots and the
recording file (R801 to R806). Both were specified on 2026-11-29; `trace` is built, and `timeline` was built on
2026-11-30. The snapshot itself does not change in either slice.

The `release` slice adds the `local` section: the programs of the processes on roslurk's own host, read from
`/proc` (R921 to R923, [ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md)). The snapshot
moves to schema 2, and every reader takes schema 1 and 2. What roslurk reads and keeps is R924 to R927 of
[SPEC-observer.md](SPEC-observer.md). Specified 2026-11-30.

## Objective

Every reader of roslurk needs one form of the graph that does not change under its feet. A reader is the CLI, the
browser page or a user's script. The snapshot is that form, and it is the product: the CLI prints it and the browser
draws it ([ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)).

Done when:

1. A raw graph becomes a sorted snapshot in ROS terms: participants, nodes, topics, services and actions.
   Tests: F1 to F8, S6.
2. Equal raw graphs give byte-equal wire text, in any input order. Tests: F9.
3. A saved snapshot reads back into the same `Snapshot`, and a bad text fails with one clear error. Tests: F104, F105.
4. Four fixture files exist and regenerate byte-equal. The Python tests and the web tests read the same files.
   Tests: F10, F11, and W1 in [SPEC-web.md](SPEC-web.md).
5. The wire schema is written down on this page, and a test checks that it names every field. Tests: F22.
6. The page's messages read back into one of two shapes or into nothing, and the server's messages have one exact
   form. This page names every field of them. Tests: F304 to F306 (`inspect`).

## Tech Stack

| Part | Version | Note |
|---|---|---|
| Python | `3.12.*` in `pixi.toml`; 3.12.16 installed (2026-11-21) | `requires-python = ">=3.12"` in `pyproject.toml` |
| Standard library | `json`, `dataclasses`, `collections`, `random`, `argparse`, `pathlib` | The only imports of the four modules |
| pytest | `*` in `pixi.toml`; 9.2.0 installed (2026-11-21) | Fast tests |
| pixi | workspace `roslurk`, channels `robostack-jazzy` then `conda-forge` (the order spike 1 measured), platform `linux-64` | [ADR-006](../docs/decisions/ADR-006-native-observers.md) |
| Build backend | `hatchling`, wheel package `src/roslurk` | `pyproject.toml` |

`pixi.toml` and `pyproject.toml` are shared by all modules. `skeleton` step 1 created them with the parts this module
needs:

```toml
# pixi.toml (this module's parts)
[dependencies]
python = "3.12.*"
pytest = "*"

[pypi-dependencies]
roslurk = { path = ".", editable = true }

[activation.env]
PYTHONNOUSERSITE = "1"

[tasks]
test = "pytest tests -m 'not slow'"
goldens = "python -I tools/write_fixtures.py tests/fixtures"
```

```toml
# pyproject.toml
[project]
name = "roslurk"
version = "0.0.1"
requires-python = ">=3.12"
authors = [{ name = "mn297", email = "mn297@users.noreply.github.com" }]
dependencies = ["cyclonedds>=11.1,<12", "aiohttp>=3.9"]

[project.scripts]
roslurk = "roslurk.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/roslurk"]

[tool.pytest.ini_options]
markers = ["slow: needs the bench environment and real ROS nodes"]
```

The `cyclonedds` dependency belongs to [SPEC-observer.md](SPEC-observer.md), `aiohttp` and `nodejs` to
[SPEC-web.md](SPEC-web.md), and the script entry to [SPEC-cli.md](SPEC-cli.md).

## Commands

| Command | What it does | Expected |
|---|---|---|
| `pixi install` | Builds the default environment | exit code 0 |
| `pixi run test` | Runs every fast test, this module's included | 100 passed, 15 deselected (run 2026-11-21) |
| `pixi run pytest -q tests/test_names.py tests/test_assemble.py tests/test_scenario.py tests/test_from_wire.py` | Runs this module's fast tests only | 28 passed (run 2026-11-21) |
| `pixi run goldens` | Rewrites the three generated fixture files | no output |
| `git add tests/fixtures && pixi run goldens && git diff --stat tests/fixtures` | Checks that the committed fixtures equal fresh output | no output (the `skeleton` step 1 gate) |
| `pixi run -e bench pytest tests/slow/test_dds_observer.py::test_s6_action_naming` | Runs S6 on real ROS nodes, domain 73 | 1 passed (not run for this page; the slow suite last passed on 2026-11-21) |

The goldens rows were not run for this page, because they rewrite tracked files. F11 makes the same check in a
temporary folder, and it passed on 2026-11-21.

## Project Structure

| File | Role |
|---|---|
| `src/roslurk/__init__.py` | Empty package marker |
| `src/roslurk/names.py` | DDS topic and type names to ROS names, and back for types |
| `src/roslurk/model.py` | Raw graph and snapshot dataclasses, `SCHEMA`, `raw_graph`, `to_wire`, `from_wire` |
| `src/roslurk/assemble.py` | `assemble`, `participant`, `VENDORS` |
| `src/roslurk/scenario.py` | Scenario loader, `FAKE_SOURCE`; `taps` (`inspect`) |
| `src/roslurk/feed.py` (`groundwork`) | `SnapshotFeed`, `watch_all`, `watch_for`: raw graphs in, numbered snapshots out (Feed, R606) |
| `tests/test_feed.py` (`groundwork`) | F604, F605 |
| `src/roslurk/changes.py` (`trace`) | `OPS`, `KINDS`, `ROLES`, `Change`, `diff`, `listed`, `folded`: what differs between two snapshots (Changes, R711 to R713) |
| `src/roslurk/feed.py` (`trace`) | Also `Follower`: each numbered snapshot of a running observer, one at a time (Follow, R715) |
| `src/roslurk/messages.py` (`trace`) | Also `changes_json` (R714). Its `graph_json` and `paths_json` follow [SPEC-cli.md](SPEC-cli.md) |
| `tests/test_changes.py` (`trace`) | F711 to F714, C703 |
| `tests/test_feed.py` (`trace`) | Also F715 |
| `tests/test_wire_schema_doc.py` (`trace`) | Also F716 |
| `src/roslurk/feed.py`, `messages.py`, `model.py` (`timeline`, built from 2026-11-30) | `History`, `Entry`, `read_recording`; `SCHEMAS`, `READS`, `history_json`, `recording_json`, `frame_json`; `from_wire` reads a set of versions (R801 to R806) |
| `tools/write_fixtures.py` (`groundwork`) | The 300-node generator `generate_scenario`, the fixture writer `write_fixtures`, and the scan fixture of [SPEC-scan.md](SPEC-scan.md) (R407); `pixi run goldens` runs it |
| `src/roslurk/messages.py` (`inspect`, to create) | The page messages `Inspect` and `Watch` and `read_page_message`; the server messages `RateEntry`, `Rates`, `Definitions`, `SampleHeader` and their writers `rates_json`, `definitions_json`, `sample_frame` |
| `tests/fixtures/scenario_inspect.json` (`inspect`) | Hand-written scenario: one frame, eight nodes, and a `taps` section (Design, Scenario taps). Today's loader reads `frames` and `loop_seconds` only, so the file serves the page's panel before the taps exist |
| `tests/fixtures/samples/*.cdr` (`inspect`) | The nine CDR samples the inspect spike saved (`chatter-0` to `-2`, `goal_pose-0` to `-2`, `joint_states-0` to `-2`), copied byte for byte from the branch `spike/inspect` |
| `tests/test_messages.py` (`inspect`, to create) | F304, F305; F409 (`networks`) |
| `src/roslurk/messages.py`, from `networks` | Also `Start`, `Interface`, `Refused` and their writers `start_json`, `refused_json` (Networks messages) |
| `src/roslurk/messages.py`, from `groundwork` | Every JSON document beside the snapshot: `message(kind, **fields)`, the one envelope writer; `summary_json` and `selection_json` ([SPEC-cli.md](SPEC-cli.md)), `scan_json` ([SPEC-scan.md](SPEC-scan.md)) and `doctor_json` ([SPEC-doctor.md](SPEC-doctor.md)); the `typing.Literal` aliases `RateState`, `RefusedReason` and `CheckName`. A writer of JSON ends in `_json` |
| `tests/fixtures/scenario_small.json` | Hand-written scenario: 2 frames, 5 then 6 nodes |
| `tests/fixtures/snapshot_small.json` | Generated: snapshot of the first frame of `scenario_small.json` |
| `tests/fixtures/scenario_300.json` | Generated: one frame, 300 nodes, 1000 topics |
| `tests/fixtures/snapshot_300.json` | Generated: snapshot of `scenario_300.json` |
| `tests/test_names.py` | F1, F2 and one test without an id |
| `tests/test_assemble.py` | F3 to F9 and two tests without an id |
| `tests/test_scenario.py` | F10, F11; F307 (`inspect`) |
| `tests/test_from_wire.py` | F104, F105 |
| `tests/test_programs.py` (`release`) | F921 to F931: the `local` section, the reads of `/proc`, the checks and the cut, the CLI rows and the hub. The requirements live in this page, [SPEC-observer.md](SPEC-observer.md), [SPEC-cli.md](SPEC-cli.md) and [SPEC-web.md](SPEC-web.md) |
| `tests/test_wire_schema_doc.py` | F22: every dataclass field of the wire types, and the envelope keys `type` and `schema`, appear on this page in backticks; F306 (`inspect`) does the same for the message types |

S6 lives in `tests/slow/test_dds_observer.py`, a file of [SPEC-observer.md](SPEC-observer.md).

## Design

### Terms

| Term | Meaning |
|---|---|
| DDS | Data Distribution Service, the middleware under ROS 2 |
| GUID | The 16-byte globally unique id of a DDS participant or endpoint. The first 12 bytes are the participant's prefix |
| participant | One DDS participant. In ROS 2 it is one process context |
| endpoint | One DDS reader (`sub`) or writer (`pub`) |
| node claim | One ROS node name that a participant announces in `ros_discovery_info`, with the GUIDs of the endpoints it owns |
| raw graph | What one observer saw at one moment, in DDS terms: participants, endpoints, node claims |
| snapshot | The whole graph in ROS terms at one moment. The only message on the wire |
| scenario | A JSON file that scripts a fake graph over time |
| fixture | A committed scenario file, or the snapshot built from it |

### Public interface

| Module | Name | Contract |
|---|---|---|
| `names` | `classify_topic(dds_name) -> tuple[str, str \| None]` | Returns a kind (`TOPIC`, `REQUEST`, `REPLY` or `DDS_ONLY`) and the ROS name, or `(DDS_ONLY, None)` |
| `names` | `ros_type(dds_type, kind=TOPIC) -> str` | DDS type name to ROS type name; `kind` may also be `FEEDBACK` |
| `names` | `dds_type(ros_type_name) -> str` | ROS type name to DDS type name, for plain topic types. The scenario loader uses it |
| `names` | `dds_topic(ros_name) -> str` | ROS topic name to DDS topic name: `/chatter` to `rt/chatter`. The scenario loader and the DDS observer's taps use it |
| `model` | the dataclasses below, `SCHEMA = 1` | Frozen dataclasses with tuple fields, so equal values compare equal and hash |
| `model` | `raw_graph(participants, endpoints, node_claims) -> RawGraph` | Sorts the three tuples |
| `model` | `to_wire(snapshot) -> str` | The wire text, no trailing newline (R6) |
| `model` | `from_wire(text) -> Snapshot` | The inverse of `to_wire` (R103) |
| `assemble` | `assemble(raw: RawGraph, source: Source, seq: int) -> Snapshot` | A pure function (R3 to R5) |
| `feed` | `SnapshotFeed(source)`; `push(raw) -> Snapshot \| None`; `seq`, `snapshot` | The next numbered snapshot, or None when the content equals the last one's; it owns `seq` (R606) |
| `feed` | `SnapshotFeed(source, processes=None)` | With `processes`, each snapshot carries the `local` section of that host (R923, `release`) |
| `model` | `Local`, `Program`; `Snapshot.local: Local \| None = None` | The `local` section of schema 2 (R921, `release`) |
| `feed` | `watch_all(observers, seconds) -> list[RawGraph \| None]`; `watch_for(observer, seconds) -> RawGraph \| None` | Runs the observers at once for `seconds`, stops each, and returns each one's last raw graph, None for one that delivered none (R606) |
| `feed` | `Follower(observer, throttle=0.25)`; `next(timeout) -> Snapshot \| None`; `snapshot` | A context manager that runs the observer and gives each changed snapshot, numbered, at most one per `throttle` seconds (R715, `trace`) |
| `changes` | `diff(old, new, processes=True) -> tuple[Change, ...]` | One change per fact that differs, keyed by names (R711, R712, `trace`) |
| `changes` | `listed(changes, show_hidden=False, pattern=None)`; `folded(changes)` | The changes a command shows; the ones a text leaves out (R713, `trace`) |
| `messages` | `changes_json(changes, old, new, time=None, hidden=0) -> str` | The `changes` message (R714, `trace`) |
| `assemble` | `participant(raw: RawParticipant) -> Participant` | Applies the participant rule to one participant |
| `assemble` | `VENDORS` | Maps the first two GUID bytes, as hex, to a vendor name |
| `scenario` | `frames(scenario) -> list[tuple[float, RawGraph]]` | A parsed scenario to one raw graph per frame |
| `scenario` | `read_scenario(path) -> dict` | Parses a scenario file. `load_scenario` and `FakeObserver` read files through it |
| `scenario` | `load_scenario(path)` | `read_scenario`, then `frames` (R7) |
| `tools/write_fixtures.py` | `generate_scenario(nodes=300, topics=1000, seed=1) -> dict` | The 300-node scenario |
| `tools/write_fixtures.py` | `write_fixtures(folder)`; `python tools/write_fixtures.py DIR` | Writes the three generated fixtures (R8), and the scan fixture of R407 |
| `scenario` | `FAKE_SOURCE = Source("fake", None)` | The source of every fake graph |
| `tools/write_fixtures.py` | `TOP_NAMESPACES` | The generator's six top namespaces |

`find-and-look` step 4 renamed `assemble._participant` to `assemble.participant` and changed nothing else in
`assemble.py`. The scan needs it to turn one announcement into a `Participant` (R124 and R126 in
[SPEC-scan.md](SPEC-scan.md), test F130). `find-and-look` step 1 added `from_wire` to `model.py`. The `find-and-look`
slice changed no other part of this module.

Users: the observer builds raw graphs and replays scenarios ([SPEC-observer.md](SPEC-observer.md)). The web server
calls `assemble` and `to_wire` ([SPEC-web.md](SPEC-web.md)). The CLI calls `assemble`, `to_wire` and `from_wire`, and
`query.py` and `text.py` read the dataclasses ([SPEC-cli.md](SPEC-cli.md)). The scan calls `assemble.participant`
([SPEC-scan.md](SPEC-scan.md)).

### Raw graph (Python only, never on the wire)

```python
@dataclass(frozen=True)
class RawParticipant:
    guid: bytes                    # 16 bytes
    properties: tuple[tuple[str, str], ...]   # QoS property pairs, sorted by key

@dataclass(frozen=True)
class RawEndpoint:
    guid: bytes                    # 16 bytes
    participant_guid: bytes
    direction: str                 # "pub" or "sub"
    dds_topic: str                 # for example "rt/chatter"
    dds_type: str                  # for example "std_msgs::msg::dds_::String_"
    reliability: str               # "reliable" or "best_effort"
    durability: str                # "volatile", "transient_local", "transient" or "persistent"

@dataclass(frozen=True)
class RawNodeClaim:
    participant_guid: bytes
    namespace: str                 # "/" or "/perception"
    name: str
    endpoint_guids: frozenset[bytes]

@dataclass(frozen=True)
class RawGraph:
    participants: tuple[RawParticipant, ...] = ()
    endpoints: tuple[RawEndpoint, ...] = ()
    node_claims: tuple[RawNodeClaim, ...] = ()

@dataclass(frozen=True)
class Source:
    transport: str                 # "dds", "fake", or "zenoh" from `zenoh` (R1119)
    domain: int | None             # None for a fake source
```

- `RawGraph()` is the empty graph.
- The `RawGraph` constructor does not sort. `raw_graph(...)` sorts participants by `guid`, endpoints by `guid`, and node
  claims by `(participant_guid, namespace, name)`, so the same content always compares equal. Both producers, the
  scenario loader and the DDS observer, build their graphs with it. From `zenoh` the Zenoh observer is a third
  producer: it writes rmw_zenoh's liveliness tokens in DDS spelling, so `assemble` has no Zenoh branch
  ([SPEC-observer.md](SPEC-observer.md), R1106).
- `assemble` sorts on its own too, so F9 holds for unsorted input.
- `observer.py` re-exports `Source`.

### Wire schema, version 1

The wire schema is the JSON form of a `Snapshot`. It is the boundary between the backend and every reader
([ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)). The server sends it as one WebSocket text frame
([SPEC-web.md](SPEC-web.md)). `roslurk dump` prints it, and `--from FILE` reads it back ([SPEC-cli.md](SPEC-cli.md)).

General rules:

- One snapshot is one JSON object. `to_wire` writes `{"type": "snapshot", "schema": SCHEMA, **asdict(snapshot)}`
  with `json.dumps(obj, separators=(",", ":"), ensure_ascii=False)`: compact, no space, no trailing newline.
- `ensure_ascii=False` keeps names from the watched system as they are, as UTF-8 characters, not `\u` escapes.
- Key names are snake_case. Keys come in the order of the tables below, which is the dataclass field order.
- A Python tuple becomes a JSON array. `None` becomes `null`.
- Every list is sorted by the rule in its row. Every list of ids is distinct.
- `schema` is `model.SCHEMA`, the integer 1. A reader rejects any other value: `from_wire` (R103) and the web
  `isSnapshot` (R22 in [SPEC-web.md](SPEC-web.md)). From `release`, `to_wire` writes 2 and the readers take 1 and 2
  (Wire schema, version 2, below).
- A snapshot fixture file is the wire text plus one newline.

**Snapshot**, the top-level object. Python: `model.Snapshot`, plus two keys that `to_wire` adds.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | Always `"snapshot"`. Not a dataclass field; `to_wire` adds it |
| 2 | `schema` | integer | Always `1`, the wire schema version. Not a dataclass field; `to_wire` adds it |
| 3 | `seq` | integer | The snapshot's sequence number. 0 for the empty start snapshot. The producer sets it: the server raises it by 1 per snapshot whose content changed (R18 in [SPEC-web.md](SPEC-web.md)); `roslurk dump` uses 1, or 0 when nothing arrived; fixtures use 1 |
| 4 | `source` | Source object | What was watched |
| 5 | `participants` | array of Participant | Sorted by `id` |
| 6 | `nodes` | array of Node | Sorted by `id` |
| 7 | `topics` | array of Topic | Sorted by `name` |
| 8 | `services` | array of Service | Sorted by `name` |
| 9 | `actions` | array of Action | Sorted by `name` |

**Source**. Python: `model.Source`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `transport` | string | `"dds"` or `"fake"`; from `zenoh`, also `"zenoh"` (R1119) |
| 2 | `domain` | integer or null | The DDS domain ID, or the ROS domain of a Zenoh source; `null` for a fake source |

**Participant**. Python: `model.Participant`. The participant rule (R3) fills it.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `id` | string | The DDS GUID as 32 lowercase hex characters |
| 2 | `vendor` | string | `"Fast DDS"`, `"Cyclone DDS"`, `"RTI Connext"`, `"Zenoh"` (from `zenoh`, R1118), or `"unknown 0x"` plus the first four hex digits, for example `"unknown 0x0abc"` |
| 3 | `host` | string or null | The host name the participant announces |
| 4 | `pid` | integer or null | The process ID the participant announces |
| 5 | `process_name` | string or null | The process name the participant announces |

**Node**. Python: `model.Node`. Assembly rule 1 fills it.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `id` | string | The fully qualified name, for example `"/perception/detector"`. It is the node's identity ([ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)) |
| 2 | `namespace` | string | `"/perception"`, or `"/"` for the root. No trailing `/` |
| 3 | `name` | string | The last part, for example `"detector"` |
| 4 | `participants` | array of string | Participant ids, sorted, distinct. More than one means a duplicate node name |

**Topic**. Python: `model.Topic`. Assembly rule 3 fills it.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `name` | string | The ROS name, for example `"/chatter"` |
| 2 | `types` | array of string | ROS type names of its endpoints, sorted, distinct. Normally one |
| 3 | `publishers` | array of Endpoint | Writers, sorted by `id` |
| 4 | `subscribers` | array of Endpoint | Readers, sorted by `id` |

**Endpoint**. Python: `model.Endpoint`. Only topics hold endpoints.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `id` | string | The DDS GUID as 32 lowercase hex characters |
| 2 | `participant` | string | The id of its participant. That participant may be missing from `participants`: the DDS observer keeps an endpoint whose participant has left the alive set |
| 3 | `node` | string or null | The id of the node that claims it, or `null` when no node claims it |
| 4 | `type` | string | Its ROS type name |
| 5 | `reliability` | string | `"reliable"` or `"best_effort"` |
| 6 | `durability` | string | `"volatile"`, `"transient_local"`, `"transient"` or `"persistent"` |

**Service**. Python: `model.Service`. Assembly rule 5 fills it.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `name` | string | The ROS service name, for example `"/x/set"` |
| 2 | `types` | array of string | ROS service type names, sorted, distinct, without `_Request` or `_Response` |
| 3 | `servers` | array of string | Node ids, sorted, distinct |
| 4 | `clients` | array of string | Node ids, sorted, distinct |

**Action**. Python: `model.Action`. Assembly rule 6 fills it.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `name` | string | The ROS action name, for example `"/fib"` |
| 2 | `types` | array of string | ROS action type names from its feedback topic, sorted, distinct, without `_FeedbackMessage` |
| 3 | `servers` | array of string | Node ids, sorted, distinct |
| 4 | `clients` | array of string | Node ids, sorted, distinct |

Example. This is the exact `to_wire` text of a talker and a listener from a scenario, with `seq` 1 and the fake source
(made with the real code on 2026-11-21, 1072 characters):

```json
{"type":"snapshot","schema":1,"seq":1,"source":{"transport":"fake","domain":null},"participants":[{"id":"010f00000000000000000000000001c1","vendor":"Fast DDS","host":"fake-host","pid":1000,"process_name":"listener"},{"id":"010f00000000000100000000000001c1","vendor":"Fast DDS","host":"fake-host","pid":1001,"process_name":"talker"}],"nodes":[{"id":"/demo/listener","namespace":"/demo","name":"listener","participants":["010f00000000000000000000000001c1"]},{"id":"/demo/talker","namespace":"/demo","name":"talker","participants":["010f00000000000100000000000001c1"]}],"topics":[{"name":"/chatter","types":["std_msgs/msg/String"],"publishers":[{"id":"010f0000000000010000000000000103","participant":"010f00000000000100000000000001c1","node":"/demo/talker","type":"std_msgs/msg/String","reliability":"reliable","durability":"volatile"}],"subscribers":[{"id":"010f0000000000000000000000000104","participant":"010f00000000000000000000000001c1","node":"/demo/listener","type":"std_msgs/msg/String","reliability":"reliable","durability":"volatile"}]}],"services":[],"actions":[]}
```

Not in schema 1:

- History depth. Fast DDS does not send it in discovery (measured, spike 1).
- Rates, message contents, timestamps, liveliness leases and network interfaces.
- Raw DDS topic names. An endpoint on a topic without the `rt/`, `rq/` or `rr/` form is dropped.
- Endpoints of services and actions. They hold node ids only.

Why:

- A full snapshot per change is simpler than deltas and small enough at the target scale
  ([ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md) has the cost).
- A node id is the name, so a restarted node keeps its place in the picture
  ([ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)).
- Services are in the snapshot but the browser does not draw them
  ([ADR-021](../docs/decisions/ADR-021-default-view.md)).

### Wire schema, version 2: the `local` section (R921, R922, `release`)

Specified 2026-11-30 ([ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md)). Version 2 is
version 1 plus one top-level key, `local`, after `actions`. Every rule of version 1 holds.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 10 | `local` | Local object or null | What roslurk read from the process table of the host it ran on. Null when it read none: a plain `assemble`, the feed of `watch` and `wait`, and a snapshot read from a schema 1 text |

**Local**. Python: `model.Local`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `host` | string | The host name whose `/proc` roslurk read: `socket.gethostname()`, or `fake-host` for a fake source |
| 2 | `programs` | array of Program | One per participant whose program roslurk kept, sorted by `participant`, distinct. Empty when no participant runs on `host` or none could be read |

**Program**. Python: `model.Program`. The rules that fill it are R924 to R926 of
[SPEC-observer.md](SPEC-observer.md).

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `participant` | string | The id of a participant of `participants` whose `host` equals `local.host` |
| 2 | `exe` | string or null | The program file, the target of `/proc/PID/exe`, as ASCII text; null when this user may not read it |
| 3 | `argv` | array of string | The words of `/proc/PID/cmdline` that name the program, as ASCII text: `argv[0]`, and the script of a Python program ([ADR-104](../docs/decisions/ADR-104-program-words-by-default.md)). Every word only in the snapshot of `show --cmdline`, which is never written out. Empty when `cmdline` could not be read |

A program has an `exe` or at least one word in `argv`. The text cut (512 characters) and the ASCII escapes are
R926 of SPEC-observer.

Example, the two-node snapshot of version 1 read on a host named `fake-host` where the talker's program was kept
(`seq` 1; the participants and lists of version 1 are cut here as `...`):

```json
{"type":"snapshot","schema":2,"seq":1,"source":{"transport":"fake","domain":null},"participants":[...],"nodes":[...],"topics":[...],"services":[],"actions":[],"local":{"host":"fake-host","programs":[{"participant":"010f00000000000100000000000001c1","exe":"/opt/ros/jazzy/lib/demo_nodes_cpp/talker","argv":["/opt/ros/jazzy/lib/demo_nodes_cpp/talker"]}]}}
```

Readers (R922):

- `from_wire` takes schema 1 and schema 2. A schema 1 text gives `local` None; a `local` key in it is ignored, as
  any unknown top-level key. A schema 2 text must hold `local`: a missing or malformed one raises
  `ValueError("snapshot field 'local' is missing or malformed (...)")`. Any other schema raises
  `ValueError("schema is 3; roslurk reads schema 1, 2")`.
- `to_wire(from_wire(text))` of a schema 1 text is the schema 2 text of the same snapshot, with `"local":null`.
- The page reads schema 1 and 2 (R933 in [SPEC-web.md](SPEC-web.md)).

Not in schema 2: the full command line of any process outside `show --cmdline`; the program of a process on another
host; the files, CPU or memory of a process.

### Inspect messages (R306 to R308, `inspect`)

Specified and built 2026-11-22. The decisions are [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)
(the page names topics), [ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md) (raw bytes to the page) and
[ADR-055](../docs/decisions/ADR-055-rate-budget.md) (the budget). Which socket gets which message, and when, is in
[SPEC-web.md](SPEC-web.md) (Server, R310 to R315).

General rules, beside those of the snapshot:

- Every message carries `type` and `schema`, and `schema` is `model.SCHEMA`, the integer 1. The snapshot keeps its
  form; these are new `type` values, as `selection` and `scan` were ([ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md)).
- A text message is compact JSON, written as `to_wire` writes (`separators=(",", ":")`, `ensure_ascii=False`), keys in
  the order of the tables below. `message(kind, **fields)` writes every one.
- `messages.py` imports the standard library and `roslurk.model`; for the documents of the command line also
  `roslurk.address`, `roslurk.query`, `roslurk.doctor` and, from `trace`, `roslurk.trace` and `roslurk.changes`, and
  `roslurk.scan` for types only, under `TYPE_CHECKING`.
  It imports no `text.py`, no `cyclonedds` and no `aiohttp`.

**Page to server.** Text frames. `read_page_message(text) -> Inspect | Watch | Define | None`.

`inspect`, Python `messages.Inspect`: the selected topic.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"inspect"` |
| 2 | `schema` | integer | 1 |
| 3 | `topic` | string or null | The ROS name of the selected topic, or null when the page selects no topic |

`watch`, Python `messages.Watch`: the topics in the canvas window.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"watch"` |
| 2 | `schema` | integer | 1 |
| 3 | `topics` | array of string | ROS names, in the page's order, distinct, at most `WATCH_MAX` = 1000 |

`define`, Python `messages.Define`: a service or action type whose parts the page shows (R1042 in
[SPEC-web.md](SPEC-web.md)).

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"define"` |
| 2 | `schema` | integer | 1 |
| 3 | `ros_type` | string | The type, for example `"moveit_msgs/action/MoveGroup"`, 1 to 1024 characters |

`read_page_message` returns None, and reads nothing more, when: the text is over 256 KiB; it is not JSON; it is not an
object; `type` is not `inspect`, `watch` or `define`; `schema` is not the integer 1 (`true` and `1.0` fail); a name is not
a string that starts with `/`, or is over 1024 characters; `topics` is not an array, holds a repeat, or holds more than
`WATCH_MAX` names. An unknown key is ignored. Example:

```json
{"type":"watch","schema":1,"topics":["/joint_states","/chatter"]}
```

**Server to page, `rates`.** A text frame, once per second per page (R313). Python `messages.Rates`, written by
`rates_json`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"rates"` |
| 2 | `schema` | integer | 1 |
| 3 | `subscribing` | boolean | false when `serve` runs with `--no-subscribe`, or its observer cannot tap |
| 4 | `subscribed` | integer | The taps the server holds now, for every page together |
| 5 | `budget` | Budget object | The caps |
| 6 | `used` | Use object | What the counted window topics take of the caps |
| 7 | `topics` | array of RateEntry | One per topic this page named, sorted by `topic` |

**Budget**. Python `messages.Budget`: `msgs` (integer, msg/s), `bytes` (integer, bytes/s), `readers` (integer).

**Use**. Python `messages.Use`: `msgs` (number, msg/s, rounded to 0.1), `bytes` (integer, bytes/s), summed over the
counted taps of every page's window. The selected topics, which sit outside the caps, do not count.

**RateEntry**. Python `messages.RateEntry`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `topic` | string | The ROS name |
| 2 | `state` | string | `waiting`, `counting`, `silent`, `unmatched`, `over_budget`, `large`, `no_writer` or `off` ([SPEC-web.md](SPEC-web.md), R311). The `typing.Literal` `messages.RateState` lists them |
| 3 | `hz` | number or null | Messages per second, rounded to 0.1; a number only while `counting` |
| 4 | `bytes_per_s` | number or null | Rounded to 1; a number while `counting` or `silent` |
| 5 | `matched` | integer or null | Writers the tap matched; null when no tap is open |

Example:

```json
{"type":"rates","schema":1,"subscribing":true,"subscribed":2,"budget":{"msgs":5000,"bytes":4000000,"readers":200},"used":{"msgs":51.0,"bytes":6024},"topics":[{"topic":"/chatter","state":"counting","hz":1.0,"bytes_per_s":24,"matched":1},{"topic":"/joint_states","state":"counting","hz":50.0,"bytes_per_s":6000,"matched":1}]}
```

**Server to page, `definitions`.** A text frame, once per page per type and source, after an `inspect` of a topic of
that type (R315, R340), and one per part after a `define` (R1042). Python `messages.Definitions`, written by `definitions_json`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"definitions"` |
| 2 | `schema` | integer | 2 from the release audit, which added `others` (R983 in [SPEC-web.md](SPEC-web.md)); 1 before. The page reads both |
| 3 | `ros_type` | string | The type asked for, for example `"sensor_msgs/msg/JointState"` |
| 4 | `source` | string or null | The `share/` folder that held it, `roslurk's built-in set (DISTROS)` with the distributions the text was picked for, such as `(Humble)` or `(Jazzy, Kilted, Lyrical)` (R1006 in [SPEC-web.md](SPEC-web.md)), or `the type the writer announces`; null when none did |
| 5 | `texts` | object | ROS type name to the text of its `.msg` file: the type and each nested type found, sorted by name. Empty when not found |
| 6 | `announced` | boolean | True when the texts spell the type the topic's writer announces (R340 in [SPEC-web.md](SPEC-web.md)). Then the server sends `definitions` for the type a second time, after the folder's texts |
| 7 | `others` | array | The further candidates for a writer that announces a type hash, in the order the page tries them, each an object with `source` and `texts` as above; empty with no hash. At most 3, so a message holds at most 4 candidates (R983 in [SPEC-web.md](SPEC-web.md), [ADR-117](../docs/decisions/ADR-117-the-announced-hash-picks-among-every-source.md)) |

**Server to page, `sample`.** A binary frame: one message of the selected topic (R314). Python
`messages.SampleHeader`, written with the bytes by `sample_frame(header, data) -> bytes`.

| Bytes | Content |
|---|---|
| 0 to 3 | `L`, the length of the header, unsigned 32-bit big-endian |
| 4 to `4 + L - 1` | The header: compact UTF-8 JSON |
| `4 + L` to the end | The message's bytes as the tap received them: CDR with its 4-byte encapsulation header |

The header:

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"sample"` |
| 2 | `schema` | integer | 1 |
| 3 | `topic` | string | The ROS name |
| 4 | `ros_type` | string | The type the tap reads |
| 5 | `type_hash` | string or null | The RIHS01 hash that most matched writers announce; on a tie, the first in sort order; null when none announces one |
| 6 | `received` | integer | The tap's count of samples at this one |
| 7 | `size` | integer | The length of the message's bytes |

### Networks messages (R408, R409, `networks`)

Specified and built 2026-11-22. The decision is [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md) (the URL
names the address). Which route sends which message, and when, is in [SPEC-web.md](SPEC-web.md) (Server for
`networks`, R410 to R416). The scan message, which `GET /api/scan` returns, is defined in
[SPEC-scan.md](SPEC-scan.md); from `early-rows` it is at schema 2, and the stream of `GET /api/scan` adds `age` to a
remembered one ([SPEC-web.md](SPEC-web.md), R1030 and R1031). The general rules of Inspect messages hold: `type` and `schema` first, `schema` 1,
compact JSON, keys in table order, and the import rule of `messages.py`.

**Server to page, `start`.** The body of `GET /api/start`. Python `messages.Start`, written by `start_json`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"start"` |
| 2 | `schema` | integer | 1 |
| 3 | `address` | string or null | The address a page with no `on` shows: the full form of `serve --on`'s address; the text `"fake"` for a fake source; null when `serve` opens on the systems list |
| 4 | `shell` | string | The full form of the address that `serve`'s shell gives with no `--on` (`resolve_address(None, environ)`), for example `"dds:0"` |
| 5 | `interfaces` | array of Interface | Each network interface of the host, physical ones first, then `lo`, then the others by name: the listener's join order |
| 6 | `scan` | boolean | false when this `serve` has no scanner, so `GET /api/scan` answers 503 |
| 7 | `scan_seconds` | number | The listening time of one scan, in s |

**Interface**. Python `messages.Interface`: `name` (string) and `physical` (boolean: `/sys/class/net/NAME/device`
exists).

```json
{"type":"start","schema":1,"address":null,"shell":"dds:0","interfaces":[{"name":"eno1","physical":true},{"name":"lo","physical":false},{"name":"docker0","physical":false}],"scan":true,"scan_seconds":10}
```

**Server to page, `refused`.** One text frame on `/ws`, after which the server closes the socket. Python
`messages.Refused`, written by `refused_json`.

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"refused"` |
| 2 | `schema` | integer | 1 |
| 3 | `address` | string | The `on` text as the page sent it, cut to 200 characters; empty when the page sent none |
| 4 | `reason` | string | `busy`, `bad_address`, `no_address` or `one_address`. The `typing.Literal` `messages.RefusedReason` lists them |
| 5 | `held_by` | string or null | For `busy`: the full form of the address that holds the domain; else null |
| 6 | `text` | string | One line for a person, in the words of R416 |

The close codes: 4409 for `busy`, 4400 for `bad_address`, 4404 for `no_address`, 4403 for `one_address`.

```json
{"type":"refused","schema":1,"address":"0:lo","reason":"busy","held_by":"dds:0:eno1","text":"domain 0 is open as dds:0:eno1 in another page"}
```

### Reading the wire back: `from_wire` (R103)

`from_wire(text)` rebuilds every nested dataclass and turns each JSON list into a tuple. Then
`to_wire(from_wire(text))` equals `text` without its final newline. It checks the envelope first, then builds each
top-level field in the order `seq`, `source`, `participants`, `nodes`, `topics`, `services`, `actions`, and stops at
the first fault.

| Input | Result |
|---|---|
| Text that is not JSON | `ValueError("not JSON (...)")` |
| JSON that is not an object, or whose `type` is not `"snapshot"` (a selection message, for example) | `ValueError("not a snapshot message")` |
| `schema` not equal to 1 | `ValueError("schema is 2; roslurk reads schema 1")`. From `release`: `schema` neither 1 nor 2, `ValueError("schema is 3; roslurk reads schema 1, 2")` (R922) |
| A top-level field missing or of the wrong shape | `ValueError("snapshot field 'KEY' is missing or malformed (...)")` |
| An unknown key, or a missing key, in a Source, Participant, Node or Endpoint object | the same `ValueError`, naming the top-level field that holds it |
| A missing key in a Topic, Service or Action object | the same `ValueError` |

`from_wire` checks no element beyond what the dataclass constructors need. The code accepts these texts, probed on
2026-11-21:

- `seq` passes through `int()`: `"3"` reads as 3 and `1.5` as 1. `null` is rejected.
- `schema` compares with `==`: `1.0` and `true` pass.
- An unknown key at the top level, or in a Topic, Service or Action object, is ignored.
- Element types are not checked: a `pid` of `"abc"` passes, and a string where a list belongs becomes a tuple of
  characters.

Known gap: a text of 100000 nested arrays raises `RecursionError` from `json.loads`, not `ValueError` (probed
2026-11-21). R103 says "no other exception". F105 does not cover it.

`--from` accepts snapshots only, so it rejects the selection message of `ls --json`
([ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md)).

### Name rules (R1, R2)

DDS topic names:

| DDS name | Kind | ROS name |
|---|---|---|
| starts with `rt/` | topic | `/` + the rest |
| starts with `rq/` and ends with `Request` | service request | `/` + the rest without `Request` |
| starts with `rr/` and ends with `Reply` | service reply | `/` + the rest without `Reply` |
| anything else | DDS only | none; `assemble` drops the endpoint |

DDS type names: replace `::dds_::` with `::`, remove one trailing `_`, replace `::` with `/`. The topic kind decides one
more cut: a service request type loses `_Request`, a service reply type loses `_Response`, and an action feedback type
loses `_FeedbackMessage`.

| DDS type | ROS type |
|---|---|
| `std_msgs::msg::dds_::String_` | `std_msgs/msg/String` |
| `rcl_interfaces::srv::dds_::GetParameters_Request_` | `rcl_interfaces/srv/GetParameters` (a service also loses `_Request` or `_Response`) |
| `pkg::action::dds_::Fib_FeedbackMessage_` | `pkg/action/Fib` (an action feedback type also loses `_FeedbackMessage`) |

`dds_type` goes the other way for a plain type: `std_msgs/msg/String` gives `std_msgs::msg::dds_::String_`.

### Participant rule (R3)

| Field | Source |
|---|---|
| `id` | the GUID as 32 lowercase hex characters |
| `vendor` | property `roslurk.vendor` (from `zenoh`, R1118); else GUID bytes 0 and 1: `010f` Fast DDS, `0110` Cyclone DDS, `0101` RTI Connext, else `unknown 0x` + the four hex digits |
| `host` | property `__Hostname`; else `fastdds.physical_data.host` up to the first `:`, and this host's name when that text is this host's machine ID (R1003); else null |
| `pid` | property `__Pid`; else `fastdds.physical_data.process`; as an integer; null if absent or not a number |
| `process_name` | property `__ProcessName`; else null |

- The code reads `__Pid` when it exists and falls back to `fastdds.physical_data.process` only when `__Pid` is absent.
  A `__Pid` that is not a number gives null, with no fallback.
- "A number" means a text of decimal digits only (`str.isdecimal`).
- The properties come from the participant's QoS. Cyclone sends `__Hostname`, `__Pid` and `__ProcessName`. Fast DDS
  2.14 sends `fastdds.physical_data.host` (value `host:number`), `.process` (the PID) and `.user` (measured, spike 1,
  2026-11-19). The first two bytes of a GUID are the vendor ID (read in `assemble.py`; see
  [../docs/research/discovery.md](../docs/research/discovery.md)).
- From `zenoh`: the Zenoh observer sets `roslurk.vendor` to `Zenoh` on each participant, whose GUID is its zid
  ([SPEC-observer.md](SPEC-observer.md), R1106). A zid's first bytes are random, so the GUID table would give
  `unknown 0x....`. It also sets `__Hostname`, and `__Pid` and `__ProcessName` when known (R1117 there), so the
  rows above fill `host`, `pid` and `process_name` with no Zenoh rule.

### Zenoh sources (R1118, R1119, `zenoh`)

Specified 2026-12-01 ([ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md), proposed). A
snapshot of a Zenoh system has the shape of a DDS one. Two things change:

- `assemble.participant` reads the property `roslurk.vendor` before the GUID table. Example: a participant with the
  GUID `07cd00a2d1f9074376305f69a7771d91` and `roslurk.vendor` `Zenoh` reads vendor `Zenoh`, id
  `07cd00a2d1f9074376305f69a7771d91`.
- `Source.transport` may be `"zenoh"`; `domain` is then the ROS domain of the tokens. `to_wire` and `from_wire` keep
  it. The snapshot schema stays 2: no key changes.
- The answer to ADR-007's open point: the Zenoh observer fills the same `Service` and `Action` objects, through the
  raw graph. A service server is a `sub` endpoint on `rq<name>Request`, a client a `pub`; an action is its
  `send_goal` service and its `feedback` topic, as on DDS.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1118 | **Zenoh vendor.** `assemble.participant` SHALL take the vendor from the property `roslurk.vendor` when the participant has it, and from the GUID table otherwise. Example: `roslurk.vendor` `Zenoh` gives `Zenoh` | F1118 | built, passing (2026-12-01) |
| R1119 | **Zenoh source.** A snapshot SHALL carry `source` `{"transport": "zenoh", "domain": D}` for a Zenoh observer of domain D, and `from_wire` SHALL read it back equal | F1119 | built, passing (2026-12-01) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1118 | a participant with GUID `07cd00a2...` and `roslurk.vendor` `Zenoh`, `__Hostname` `fake-host`, no `__Pid`; one with a Cyclone GUID and `roslurk.vendor` `Zenoh`; one with a Cyclone GUID and no such property | `assemble.participant` | `Zenoh`, host `fake-host`, pid null; `Zenoh`; `Cyclone DDS` | R1118 |
| F1119 | the raw graph of F1106 in [SPEC-observer.md](SPEC-observer.md) | `assemble(raw, Source("zenoh", 71), 1)`, `to_wire`, `from_wire` | `"source":{"transport":"zenoh","domain":71}` in the text; the snapshot read back equals the one written | R1119 |

### Assembly rules (R4, R5)

1. A node's `id` is the claim's namespace without trailing `/` characters, plus `/`, plus the name. One `Node` exists
   per distinct id. Its `participants` lists every participant that claims it. Its `namespace` is that cut namespace,
   or `/` when the cut leaves nothing.
2. An endpoint's `node` is the id of the claim that lists its GUID. If no claim lists it, `node` is null. If two claims
   list it, the first claim in `(participant_guid, namespace, name)` order wins.
3. One `Topic` exists per distinct ROS name among `rt/` endpoints. `types` holds the distinct ROS types of all its
   endpoints, a null-node endpoint included.
4. Every list is sorted and every id list is distinct, as the wire schema says.
5. One `Service` exists per distinct service name. `servers` holds the nodes of subscribers on the request topic and of
   publishers on the reply topic. `clients` holds the nodes of publishers on the request topic and of subscribers on
   the reply topic. Endpoints with a null node are skipped for `servers` and `clients`, but their types count. `types`
   uses the type rule for services.
6. A topic `A/_action/feedback` or `A/_action/status`, or a service `A/_action/send_goal`, `A/_action/cancel_goal` or
   `A/_action/get_result`, belongs to action `A`. One `Action` exists per distinct `A`. `servers` holds the nodes that
   publish the feedback topic and the servers of `send_goal`. `clients` holds the nodes that subscribe to the feedback
   topic and the clients of `send_goal`. `types` comes from the feedback topic's type. These topics and services do not
   appear in `topics` or `services`. The status topic, `cancel_goal` and `get_result` add nothing else. Any other name
   under `/_action/` stays an ordinary topic or service.

`A` is the part of the name before the last `/_action/`. The action naming rule held on a real
`action_tutorials_cpp/fibonacci_action_server` (S6, `skeleton` step 2): no fix was needed.

### Determinism (R6)

`to_wire` of equal snapshots gives equal text, because every list is sorted, every key comes in schema order, and the
JSON writer is fixed. `assemble` of equal raw graphs gives equal snapshots in any input order.

### Feed (R606, `groundwork`)

`feed.py` holds the one rule that turns a stream of raw graphs into numbered snapshots, so the server and the coming
`watch`, `diff` and `wait` share it. `SnapshotFeed(source)` has no clock and no thread:

- It starts with `seq` 0 and `snapshot` = `assemble(RawGraph(), source, 0)`.
- `push(raw)` assembles `raw` with `seq` 0. The content is `to_wire` of that snapshot. If it equals the last
  content, `push` returns None and nothing changes. Else `seq` rises by 1, and `push` returns the snapshot with that
  `seq`, which is also the new `snapshot`.
- So an empty raw graph before the first change returns None, and a return to the empty graph is a change. Two raw
  graphs that assemble to the same snapshot, such as two that differ only in a participant property that `assemble`
  does not read, are equal content.

The server's hub keeps its 250 ms throttle and calls `push` when the timer fires (R18 in [SPEC-web.md](SPEC-web.md)).

**Programs in the feed (R923, `release`).** `SnapshotFeed(source, processes=None)` takes the `Processes` of its
observer (`stale.Processes`: a host name, an `alive(pid)` check and a `read(pid)` of the process table).

- With `processes`, the feed gives every snapshot it holds, the empty start snapshot included, the `local` section
  of that host, by `programs.LocalPrograms` (R925 in [SPEC-observer.md](SPEC-observer.md)). It adds the section
  before it compares content, so the content is the wire text with `seq` 0 and the section.
- `LocalPrograms` reads a participant once and keeps the answer while the participant stays in the graph, so the
  section of an unchanged raw graph is unchanged, and an empty raw graph still never raises `seq`.
- Without `processes`, `local` stays null, as before. `Follower` builds its feed so: `watch` and `wait` read no
  process table.
- The server's hub passes its processes (R931 in [SPEC-web.md](SPEC-web.md)).

`watch_all(observers, seconds)` starts the observers one by one, in order, sleeps `seconds` once, then stops every
observer it started, also when the sleep is interrupted. It returns each observer's last raw graph, or None for one that
delivered none. If one fails to start, the ones started stop, the error rises, and the rest never start.
`watch_for(observer, seconds)` is `watch_all` of one observer. `cli.observe` calls `watch_for` and `scan.probe` calls
`watch_all` (until `early-rows`: `probe` then reads its observers itself, R1021 in [SPEC-scan.md](SPEC-scan.md)). None and the empty graph differ: `cli.observe` gives `seq` 1 to any raw graph that came, an empty one too,
and `seq` 0 when none came ([SPEC-cli.md](SPEC-cli.md)).

### Follow (R715, `trace`)

Specified and built 2026-11-29. `feed.Follower(observer, throttle=0.25)` hands a command each numbered snapshot of
a running observer, one at a time. `roslurk watch` and `roslurk wait` use it ([SPEC-cli.md](SPEC-cli.md)). The
server's hub keeps its own timer (R18 in [SPEC-web.md](SPEC-web.md)).

```python
class Follower:
    def __init__(self, observer: Observer, throttle: float = 0.25): ...
    def __enter__(self) -> "Follower": ...       # starts the observer
    def __exit__(self, *exc) -> None: ...        # stops it, also after an error or Ctrl-C
    def next(self, timeout: float | None) -> Snapshot | None: ...
    snapshot: Snapshot                           # the newest numbered snapshot
```

- The observer's thread puts each raw graph in a queue. Nothing else runs on that thread.
- `next(timeout)` blocks until a snapshot whose content differs from the last one's, and returns it. It returns None
  when `timeout` seconds pass first. With `timeout` None it waits with no limit, in waits of at most 1 s, so that
  Ctrl-C ends it.
- It returns at most one snapshot per `throttle` seconds, built from the newest raw graph of that time, as the hub
  does. One `SnapshotFeed` numbers them, so equal content is dropped and `seq` rises by 1 per returned snapshot.
- `snapshot` is the snapshot that `next` returned last. Before the first one it is the empty graph with `seq` 0.

### Changes (R711 to R714, R716, `trace`)

Specified 2026-11-29 on the owner's answers ([ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md),
[ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md)) and spike 7
([../docs/research/spikes.md](../docs/research/spikes.md)); built 2026-11-29. `changes.py` holds the one rule that says what
differs between two snapshots. `roslurk watch` and `roslurk diff` print its result ([SPEC-cli.md](SPEC-cli.md)), and
the `timeline` slice sends the same record to the page. It imports `model` and `query` only.

| Term | Meaning |
|---|---|
| Entry | A node, a topic, a service or an action |
| Link | One node's tie to one topic, service or action, in one role: `publisher`, `subscriber`, `server` or `client` |
| Fact | An entry or a link. Each fact has a key and a value |
| Key | The names that identify a fact. It holds no DDS id, so the same fact has the same key in two launches |
| Value | What a fact holds beside its key, as a tuple of texts |
| Change | One fact that was added, removed, or whose value differs |

```python
OPS = ("added", "removed", "changed")
KINDS = ("node", "topic", "service", "action")
ROLES = ("publisher", "subscriber", "server", "client")

@dataclass(frozen=True)
class Change:
    op: str                    # one of OPS
    kind: str                  # one of KINDS: what `name` names
    name: str                  # a node id, or a topic, service or action name
    role: str | None           # None for an entry; one of ROLES for a link
    node: str | None           # a link's node id; None for an entry, and for the endpoints that no node claims
    before: tuple[str, ...]    # the fact's value in the old snapshot; empty when added
    after: tuple[str, ...]     # the fact's value in the new snapshot; empty when removed

    @property
    def key(self) -> str: ...

def diff(old: Snapshot, new: Snapshot, processes: bool = True) -> tuple[Change, ...]: ...
def listed(changes: tuple[Change, ...], show_hidden: bool = False, pattern: str | None = None) -> tuple[Change, ...]: ...
def folded(changes: tuple[Change, ...]) -> frozenset[Change]: ...
```

**Facts (R711).** Each row is one kind of fact, with the fields of its `Change` and its value. A change's `op` says
what happened to the fact: `added`, `removed` or `changed`.

| Fact | `kind` | `name` | `role` | `node` | Value |
|---|---|---|---|---|---|
| A node | `node` | the node id | None | None | its participant ids, sorted. The empty tuple when `processes` is false |
| A topic | `topic` | the topic name | None | None | its types, sorted |
| The writers of one node on one topic | `topic` | the topic name | `publisher` | the node id; None for the writers that no node claims | one text per endpoint, `TYPE RELIABILITY DURABILITY`, sorted |
| The readers of one node on one topic | `topic` | the topic name | `subscriber` | the same | the same |
| A service | `service` | the service name | None | None | its types, sorted |
| One server node of a service | `service` | the service name | `server` | the node id | the empty tuple |
| One client node of a service | `service` | the service name | `client` | the node id | the empty tuple |
| An action, its server nodes and its client nodes | `action` | the action name | as for a service | as for a service | as for a service |

The key is `KIND:NAME` for an entry and `KIND:NAME:ROLE:NODE` for a link, with an empty `NODE` for None:
`node:/demo/late_node`, `topic:/chatter:subscriber:/demo/late_node`, `topic:/plain_topic:publisher:`. A participant
is not a fact: its id is new at every start. A node's value names its participants, so a restart is a `changed` node
([ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md)). `seq` and `source` are not facts.

**Diff (R712).** `diff(old, new, processes)` lists the facts of both snapshots. A key only in `new` gives an `added`
change, with `after` its value. A key only in `old` gives a `removed` change, with `before` its value. A key in both
with two values gives a `changed` change. The result is sorted by kind in `KINDS` order, then name, then role (an
entry first, then `ROLES` order), then node (None first). Two equal snapshots give the empty tuple. With `processes`
false no node is ever `changed`: two launches differ in every participant id, so `roslurk diff` passes false unless
asked ([SPEC-cli.md](SPEC-cli.md)).

**Listed and folded (R713).** `listed` gives the changes a command shows, in the same order:

- While `show_hidden` is false, it leaves out a change whose `name` is infrastructure for its `kind`, or whose `node`
  is an infrastructure node (`query.is_infrastructure`).
- Where `pattern` is given, it keeps a change only if its `name` or its `node` matches by the name rule
  (`query.name_matches`).

`folded(changes)` gives the changes that a text leaves out because another line implies them
([ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md)):

- a link whose `node` has an `added` or `removed` node entry in the same tuple;
- an `added` or `removed` entry of a topic, a service or an action;
- a `changed` publisher or subscriber link whose `node` has a `changed` node entry in the same tuple, and whose
  distinct types, reliabilities and durabilities are the same in `before` and `after` while the number of texts differs
  ([ADR-092](../docs/decisions/ADR-092-a-second-process-folds-its-endpoint-counts.md)).

A `changed` entry is never folded. Any other link of a node that stays is never folded.

**The `changes` message (R714).** `messages.changes_json(changes, old, new, time=None, hidden=0)` writes it with the
shared writer `messages.message`. `roslurk diff --json` prints one; `roslurk watch --json` prints one per line after
its first line. The snapshot does not change; the message is a new `type`
([ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)).

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"changes"` |
| 2 | `schema` | integer | 1 |
| 3 | `source` | Source object | The new snapshot's source |
| 4 | `seq` | integer | The new snapshot's `seq` |
| 5 | `time` | number or null | When roslurk saw the new snapshot: seconds since 1970-01-01 UTC, rounded to 3 decimals. Null when it has no such time: two files ([ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md)) |
| 6 | `counts` | object | `added`, `removed`, `changed`: the number of changes of each op in `changes`, in this key order |
| 7 | `hidden` | integer | The changes that the infrastructure rule left out |
| 8 | `participants` | array of Participant object | Every participant that a node change names in `before` or `after`, taken from the old or the new snapshot, sorted by id. A reader needs it to print a process |
| 9 | `changes` | array of Change object | In the order of `diff` |

A Change object holds the seven fields of `Change` in their order, each tuple as an array, then `key`. Example: the
two frames of `scenario_small.json`, as `seq` 1 and 2, with a given time. F714 checks this text byte for byte.

```json
{"type":"changes","schema":1,"source":{"transport":"fake","domain":null},"seq":2,"time":1795456416.847,"counts":{"added":2,"removed":0,"changed":0},"hidden":0,"participants":[{"id":"010f00000000000100000000000001c1","vendor":"Fast DDS","host":"fake-host","pid":1001,"process_name":"late_node"}],"changes":[{"op":"added","kind":"node","name":"/demo/late_node","role":null,"node":null,"before":[],"after":["010f00000000000100000000000001c1"],"key":"node:/demo/late_node"},{"op":"added","kind":"topic","name":"/chatter","role":"subscriber","node":"/demo/late_node","before":[],"after":["std_msgs/msg/String reliable volatile"],"key":"topic:/chatter:subscriber:/demo/late_node"}]}
```

Facts the design rests on:

| Fact | Tag |
|---|---|
| A node killed with `kill -9` and started again at once never leaves the snapshot: it has 2 participants after 0.1 s, and 1 again after 20 s (Fast DDS) or 10 s (Cyclone DDS) | measured 2026-11-29 (spike 7) |
| A clean Fast DDS exit and a start at once gave one raw graph change: another participant, the same node | measured 2026-11-29 (spike 7) |
| One killed node of the 300-node fixture changes 9 facts: 1 participant, 1 node, 1 publisher link, 6 subscriber links | measured 2026-11-29 (spike 7); a participant is not a fact here, so `diff` gives 8 changes |
| A snapshot of the 300-node fixture holds 4349 facts with participants, and a diff of two such snapshots took 2.5 ms in a prototype | measured 2026-11-29 (spike 7) |
| A Fast DDS node's endpoints had no node for 3 s after the first start of a run | measured 2026-11-29 (spike 7), one run |
| An endpoint's id is its DDS GUID as hex, new at every start | read in `src/roslurk/assemble.py:59-62` |

### History, versions and recordings (R801 to R806, `timeline`)

Specified 2026-11-29 on the owner's answers ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md)
to [ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md)); built 2026-11-30 (Tasks 155 to 157 and 168).
The page and the server's part are in [SPEC-web.md](SPEC-web.md) (R807 to R822). What waits on `trace` is listed
there (Timeline, "What waits on `trace`").

**Versions (R801).** Each message type has its own version
([ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md)).

- `messages.SCHEMAS` maps each message type to the version roslurk writes. Every value is 1, but the snapshot's,
  which is 2 from `release` (R921). `message(kind, ...)` writes `SCHEMAS[kind]`.
- `messages.READS` maps each message type that roslurk reads to the set of versions it takes: `snapshot`, `inspect`,
  `watch`, `frame` and `recording`, each `{1}`, but `snapshot`, which is `{1, 2}` from `release` (R922).
  `from_wire` and `read_page_message` take a version in the set and refuse any other, with today's texts.
- `model.SCHEMA` stays the version `to_wire` writes for a snapshot. `model.SNAPSHOT_READS` holds the snapshot's set,
  and `READS["snapshot"]` is that set: `messages` imports `model`, so `from_wire` cannot read `messages` (built
  2026-11-30).
- The page's `wire.ts` holds the versions it reads per type, `READS`, and the parity test of
  [ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md) checks that each list holds `SCHEMAS[type]`
  (`test_f801_wire_ts_reads_the_version_python_writes_of_each_type`).
- No message changes its number in this slice.
- From `early-rows` (2026-11-30): the scan message is at schema 2, with `quick` and `done`
  ([SPEC-scan.md](SPEC-scan.md), R1025), and `SCHEMAS` holds one more type, `scan_failed`, at 1: the line that ends a
  failed scan's stream ([SPEC-web.md](SPEC-web.md), R1030). The page reads the scan message at 1 and 2.

**History (R802, R803).** `feed.History` keeps the past snapshots of one feed
([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md)).

```python
@dataclass(frozen=True)
class Entry:
    seq: int
    time: float                    # when roslurk saw the snapshot, seconds since 1970-01-01 UTC
    packed: bytes                  # the wire text, packed with zlib level 1
    changes: tuple[Change, ...]    # `diff` against the snapshot added before it; empty for the first one added
    participants: tuple[Participant, ...]  # those the node changes name, from either snapshot, sorted by id

class History:
    def __init__(self, max_count: int = 1000, max_bytes: int = 128 * 1024 * 1024): ...
    def add(self, snapshot: Snapshot, text: str, time: float) -> Entry | None: ...
    def text(self, seq: int) -> str | None: ...
    entries: tuple[Entry, ...]     # oldest first
```

- `add` packs `text`, the snapshot's wire text, and diffs the snapshot against the one added before it, with
  `processes` true and nothing hidden. It keeps the newest snapshot as an object for the next diff, and no other.
- `add` also keeps the `participants` of the entry's `changes` message (R714's rule): the `history` message lists each
  entry's participants, and only the entry's add has both snapshots unpacked. Unpacking 1000 entries per new socket
  would cost seconds (the builder's ruling, 2026-11-30).
- After `add`, the history drops its oldest entries while it holds more than `max_count` entries or more than
  `max_bytes` of packed bytes. It never drops the newest entry.
- With `max_count` 0 it keeps nothing, and `add` returns None.
- `text(seq)` unpacks the wire text of a kept entry, or returns None.

**The `history` message (R804).** `messages.history_json(history, source)`: `type` `history`, `schema` 1, `source`,
`limit` (the history's `max_count`), then `entries`, oldest first. Each entry holds `seq`, `time`, `counts`,
`participants` and `changes`, by the rules of the same keys of the `changes` message. The first entry's `changes` is
empty: the page shows it as the start of the history, not as a change. `messages.entry_json(entry, source)` writes one
entry as the `changes` message the hub sends after a snapshot: `hidden` 0, every change listed (built 2026-11-30).
`changes.named_participants` gives the participants of both writers and of `Entry`.

**Recording (R805, R806).** A recording is a text file, one JSON document per line
([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md)).

| Line | Message | Keys after `type` and `schema` |
|---|---|---|
| 1 | `recording` | `source` (Source object), `address` (the address in full form, or null), `started` (a time) |
| each later line | `frame` | `time` (when roslurk saw the snapshot), `snapshot` (the snapshot message, as an object) |

- `messages.recording_json(source, address, started)` and `messages.frame_json(text, time)` write the lines.
  `frame_json` puts the snapshot's wire text in place, so the snapshot's bytes are the ones `to_wire` wrote.
- `feed.read_recording(path)` gives `(time, Snapshot)` pairs in file order. It skips a last line that is cut off: one
  that is not JSON, or not a whole `frame`. It raises `ValueError` that names the line number for any other bad line,
  and for a first line that is not a `recording`.
- A time is a number: seconds since 1970-01-01 UTC, rounded to 3 decimals.

Facts the design rests on:

| Fact | Tag |
|---|---|
| One 300-node snapshot: 734 057 bytes as wire text; 64 819 bytes packed with zlib level 1, in 1.1 ms; 0.4 ms to unpack; 1 950 844 bytes as Python objects | measured 2026-11-29 (spike 7) |
| 1000 packed snapshots of 300 nodes take 65 MB | computed from the row above |
| One hub flush on `scenario_300.json` takes 29.2 ms: `assemble` 5.1 ms, `to_wire` 6.8 ms twice, the doctor message 10.4 ms | measured 2026-11-29 (spike 7), each part apart, not inside a running `serve` |
| One constant covers every message type, and each reader takes that one value | read in `src/roslurk/model.py:6`, `:151` and `src/roslurk/messages.py:159`, `:177` |
| A hub takes raw graphs only: `_Hub.on_raw` and `SnapshotFeed.push` take a `RawGraph` | read in `src/roslurk/server.py:354-363` and `src/roslurk/feed.py:34` |

### Scenario files (R7)

```json
{
  "loop_seconds": 6,
  "frames": [
    { "at": 0, "nodes": [ { "name": "/demo/talker", "pubs": { "/chatter": "std_msgs/msg/String" }, "subs": {} } ] }
  ]
}
```

- `at` is seconds since the fake observer started. Frames are sorted by `at`. Each frame lists every node alive from
  that moment.
- `loop_seconds` is a number or null. The fake observer uses it ([SPEC-observer.md](SPEC-observer.md), R15).
- A key of `pubs` or `subs` is a ROS topic name. The loader writes it as `rt` plus the name. The value is a ROS type
  name. The loader writes it in DDS form with `names.dds_type`.
- The loader makes one participant and one node claim per node. The claim lists every endpoint GUID of the node. The
  namespace is the name up to its last `/`, or `/` for a name such as `/x`.
- A scenario scripts topics only. It cannot script a service or an action.

Scenario taps (R309, `inspect`). A scenario file may hold a top-level `taps` object. The fake observer reads it
([SPEC-observer.md](SPEC-observer.md), R305); `frames` ignores it, so no fixture changes. `scenario_small.json` and
`scenario_300.json` hold none.

```json
"taps": {
  "/chatter": { "hz": 10, "files": ["samples/chatter-0.cdr", "samples/chatter-1.cdr"], "type_hash": "RIHS01_df66..." },
  "/typed": { "hz": 10, "size": 24, "matched": 0 }
}
```

- A key is a ROS topic name. `hz` is a number above 0. `files` lists sample files, relative to the scenario file;
  without it, `size` (an integer, 0 or more) gives zero bytes of that length. `type_hash` is a string or null, null
  by default. `matched` is an integer, 1 by default.
- `scenario.taps(scenario, folder) -> dict[str, TapScript]` reads the files.
  `TapScript(hz: float, samples: tuple[bytes, ...], type_hash: str | None, matched: int)`.

Scenario programs (R927 of [SPEC-observer.md](SPEC-observer.md), `release`). A scenario file may hold a top-level
`programs` object: what the fake host's process table says about a PID. `FakeObserver` answers `read(pid)` from it;
`frames` ignores it, so no fixture changes.

```json
"programs": {
  "1002": { "exe": "/opt/ros/jazzy/lib/demo_nodes_cpp/talker", "argv": ["/opt/ros/jazzy/lib/demo_nodes_cpp/talker", "--ros-args"] },
  "1001": { "exe": "/usr/bin/python3.12", "argv": ["/usr/bin/python3", "/opt/ros/jazzy/lib/demo_nodes_py/listener"], "comm": "listener" }
}
```

- A key is a PID as decimal text. `exe` is a string or null, null by default; `argv` a list of strings, empty by
  default; `comm` a string or null, null by default.
- `scenario_inspect.json` holds three: the talker (a C++ program), the listener (a Python script, with arguments the
  default cut drops) and `/robot/viz`, whose PID runs `bash`, so the process-name check of R925 drops it.

`scenario_inspect.json`, hand-written for `inspect` (one frame at 0 s, `loop_seconds` null):

| Node | Publishes | Subscribes |
|---|---|---|
| `/demo/talker` | `/chatter` (`std_msgs/msg/String`) | none |
| `/demo/listener` | none | `/chatter` |
| `/robot/state_publisher` | `/joint_states` (`sensor_msgs/msg/JointState`) | none |
| `/robot/planner` | `/goal_pose` (`geometry_msgs/msg/PoseStamped`) | none |
| `/camera/driver` | `/camera/image_raw` (`sensor_msgs/msg/Image`) | none |
| `/robot/sim` | `/lowstate` (`unitree_go/msg/LowState`) | none |
| `/robot/typed_writer` | `/typed` (`std_msgs/msg/String`) | none |
| `/robot/viz` | none | `/joint_states`, `/goal_pose`, `/camera/image_raw`, `/lowstate`, `/typed` |

| Tap | `hz` | Samples | `type_hash` | `matched` |
|---|---|---|---|---|
| `/chatter` | 10 | `chatter-0` to `-2` | `RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18` | 1 |
| `/joint_states` | 50 | `joint_states-0` to `-2` | `RIHS01_a13ee3a330e346c9d87b5aa18d24e11690752bd33a0350f11c5882bc9179260e` | 1 |
| `/goal_pose` | 10 | `goal_pose-0` to `-2` | `RIHS01_10f3786d7d40fd2b54367835614bff85d4ad3b5dab62bf8bca0cc232d73b4cd8` | 1 |
| `/camera/image_raw` | 30 | 921 652 zero bytes | null | 1 |
| `/lowstate` | 500 | 1000 zero bytes | `RIHS01_` and 64 zeros: no definition holds it | 1 |
| `/typed` | 10 | 24 zero bytes | null | 0 |

The three hashes are the ones the spike read from the Jazzy writers (`typehash.py`).

Synthetic identity, so that fixtures stay byte-stable:

| Item | Rule |
|---|---|
| node index `i` | position of the node name in the sorted list of every node name in the file |
| participant GUID | hex `010f0000` + `i` as 8 hex digits + `00000000` + `000001c1` |
| endpoint GUID | first 24 hex digits of the participant GUID + counter as 6 hex digits + `03` for a publisher, `04` for a subscriber. The counter starts at 1 and runs over the node's `pubs` sorted by topic, then its `subs` sorted by topic |
| properties | `__Hostname` = `fake-host`, `__Pid` = `1000 + i`, `__ProcessName` = the node name without its namespace |
| QoS | `reliable`, `volatile` |

Every fake GUID starts with `010f`, so every fake participant reads as vendor `Fast DDS`.

Scenario host, processes and QoS (R1070, `release`). The bundled demos (R1074 of [SPEC-cli.md](SPEC-cli.md)) need
four facts a scenario could not say: its host, nodes that share one process, the QoS of an endpoint, and many samples
in one file. Each is optional, so every fixture keeps its bytes.

```json
{ "host": "demo-host", "loop_seconds": 90, "frames": [ { "at": 0, "nodes": [
  { "name": "/sick_scan", "pid": 1001, "process": "sick_scan_xd",
    "pubs": { "/scan": { "type": "sensor_msgs/msg/LaserScan", "reliability": "best_effort" } }, "subs": {} } ] } ] }
```

- `host`, top level: the `__Hostname` of every participant; `fake-host` by default.
- `pid`, on a node: the nodes of one frame with one `pid` share one participant. Its GUID is hex `010f0001` + `pid`
  as 8 hex digits + `00000000` + `000001c1`, so it never equals a GUID of the node-index rule; its `__Pid` is `pid`.
  The endpoint counter runs over the participant's nodes in frame order. Without `pid`, the node-index rule above holds.
- `process`, on a node: the participant's `__ProcessName`; the node name without its namespace by default. The first
  node of a participant names it.
- A value of `pubs` or `subs` is a type name, or an object with `type`, `reliability` (`reliable` by default) and
  `durability` (`volatile` by default).
- `split`, on a tap script with `files`: an integer above 0. Each file then holds samples of that many bytes back to
  back, and `taps` cuts it into them, in order: turtlesim's 218 poses travel as one file, not 218.

### Fixtures (R8)

Fixtures come from one Python generator, `tools/write_fixtures.py`, and the Python and web tests read the same files
([ADR-025](../docs/decisions/ADR-025-shared-fixtures.md)).

| File | Made by | Content |
|---|---|---|
| `scenario_small.json` | hand, verbatim below | 2 frames: 5 nodes at 0 s, 6 nodes at 3 s; `loop_seconds` 6 |
| `snapshot_small.json` | `write_fixtures` | `assemble` of the first frame, `seq` 1, source `("fake", None)` |
| `scenario_300.json` | `write_fixtures` | `generate_scenario()` |
| `snapshot_300.json` | `write_fixtures` | `assemble` of its one frame, `seq` 1, source `("fake", None)` |

File formats:

- A snapshot fixture is `to_wire(...)` plus one newline. From `release` it is schema 2 with `"local":null`: a fixture
  comes from `assemble`, which reads no process table.
- A generated scenario file is `json.dumps(obj, indent=1)` plus one newline.
- `write_fixtures` reads `scenario_small.json` from the folder and never rewrites it.

`scenario_small.json`:

```json
{
  "loop_seconds": 6,
  "frames": [
    { "at": 0, "nodes": [
      { "name": "/demo/talker", "pubs": { "/chatter": "std_msgs/msg/String", "/rosout": "rcl_interfaces/msg/Log" }, "subs": {} },
      { "name": "/demo/listener", "pubs": { "/rosout": "rcl_interfaces/msg/Log" }, "subs": { "/chatter": "std_msgs/msg/String" } },
      { "name": "/camera/driver", "pubs": { "/camera/image_raw": "sensor_msgs/msg/Image" }, "subs": {} },
      { "name": "/perception/detector", "pubs": { "/detections": "vision_msgs/msg/Detection2DArray" }, "subs": { "/camera/image_raw": "sensor_msgs/msg/Image" } },
      { "name": "/perception/tracker", "pubs": {}, "subs": { "/detections": "vision_msgs/msg/Detection2DArray" } }
    ] },
    { "at": 3, "nodes": [
      { "name": "/demo/talker", "pubs": { "/chatter": "std_msgs/msg/String", "/rosout": "rcl_interfaces/msg/Log" }, "subs": {} },
      { "name": "/demo/listener", "pubs": { "/rosout": "rcl_interfaces/msg/Log" }, "subs": { "/chatter": "std_msgs/msg/String" } },
      { "name": "/demo/late_node", "pubs": {}, "subs": { "/chatter": "std_msgs/msg/String" } },
      { "name": "/camera/driver", "pubs": { "/camera/image_raw": "sensor_msgs/msg/Image" }, "subs": {} },
      { "name": "/perception/detector", "pubs": { "/detections": "vision_msgs/msg/Detection2DArray" }, "subs": { "/camera/image_raw": "sensor_msgs/msg/Image" } },
      { "name": "/perception/tracker", "pubs": {}, "subs": { "/detections": "vision_msgs/msg/Detection2DArray" } }
    ] }
  ]
}
```

The 300-node generator, `generate_scenario(nodes=300, topics=1000, seed=1)`:

- It uses `random.Random(seed)` and returns one frame at 0 s with `loop_seconds` null.
- The top namespaces are, in this order: `perception`, `navigation`, `manipulation`, `base`, `simulation`,
  `diagnostics`.
- Namespace `k` (0 to 24) is `/<top[k % 6]>/unit<k // 6>`. So `/perception` holds 5 namespaces and each other top
  namespace holds 4.
- Node `j` (0 to 299) is `node_<j>` in namespace `j % 25`. So each namespace holds 12 nodes.
- Topic `t` (0 to 999) is `/topic_<t>`, with one publisher and a type drawn from `std_msgs/msg/String`,
  `sensor_msgs/msg/Image`, `sensor_msgs/msg/PointCloud2`, `geometry_msgs/msg/Twist` and `nav_msgs/msg/Odometry`.
- Subscribers per topic: none for about 8%, one for about 70%, 2 to 4 for about 20%, 15 to 40 for about 2%.
- Each subscriber is drawn from the publisher's namespace with chance 0.75, from its top namespace with chance 0.15,
  and from anywhere otherwise. When the pool has no free node, the draw falls back to anywhere.
- Exact draws are a builder call. Determinism is not.

The fallback means a 15-to-40-subscriber hub overflows its 12-node namespace. So the fixture holds about 70% of
subscribers in the publisher's namespace, not 75% (ruling, `skeleton` step 1). Cost if wrong: the 300-node fixture has
slightly more cross-group edges than planned, so layout and bundle numbers read a little pessimistic. The measured
shares are in the measurements table below.

Fixtures MUST NOT hold a real host name, user name or PID of this machine.

### Import boundaries

- `names.py`, `model.py`, `assemble.py` and `scenario.py` import the standard library and each other only.
- `feed.py` imports `assemble.py` and `model.py`, and `observer.py` for its types only, under `TYPE_CHECKING`.
  From `release` it also imports `programs.py` and `stale.py` ([SPEC-observer.md](SPEC-observer.md)), which import
  the standard library, `model.py` and `labels.py` only.
- `changes.py` imports `model.py` and `query.py` ([SPEC-cli.md](SPEC-cli.md)), which imports `model.py` and, from
  `trace`, `labels.py`; neither imports `changes.py`. From
  `timeline`, `feed.py` also imports `changes.py`.
- They import no `cyclonedds`, no `aiohttp`, no `rclpy` and no other ROS Python package.

## Code Style

The shared bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md). This module adds:

- Data types are frozen dataclasses. Collections are tuples or frozensets, never lists, so equal values compare equal.
- `assemble`, `to_wire`, `from_wire`, `frames` and the name functions are pure. Only `read_scenario`, which
  `load_scenario` calls, touches files; `write_fixtures` in `tools/write_fixtures.py` writes them.
- Every output list is sorted where it is built, not by the caller.
- A change to the wire text changes the fixtures. Regenerate them with `pixi run goldens` in the same change.

## Testing Strategy

| Level | Tests | How |
|---|---|---|
| Fast unit | F1 to F11, F104, F105, and three tests without an id; F304, F305, F307 (`inspect`); F604, F605 (`groundwork`) | Hand-built raw graphs and the committed fixtures. No network |
| Fixture equality | F11 | Regenerates the fixtures in a temporary folder and compares bytes |
| Slow, real ROS nodes | S6 | `action_tutorials_cpp/fibonacci_action_server` on domain 73, through the DDS observer. The bench is described in [SPEC-observer.md](SPEC-observer.md) |
| Document check | F22; F306 (`inspect`) | `pixi run test -k wire_schema`; it reads this page as text |
| Fast unit, `trace` | F711 to F715, C703 | Hand-built snapshots, the two frames of `scenario_small.json`, and a `ManualObserver` for `Follower`. No network and no sleep over 0.1 s |
| Document check, `trace` | F716 | As F22, for `Change` and the `changes` message |
| Fast unit, `timeline` (built 2026-11-30) | F801 to F806, C801 | The fixtures and temporary files |

- The web tests read `tests/fixtures/snapshot_small.json` and `snapshot_300.json` (W tests in
  [SPEC-web.md](SPEC-web.md)). A fixture change can therefore break web tests.
- Test ids of this module: F1 to F11 (`skeleton`), F22 (`clickable-graph`), F104 and F105 (`find-and-look`), S6
  (`skeleton`), F304 to F307 (`inspect`), F604 and F605 (`groundwork`), F1118 and F1119 (`zenoh`).
- `trace`: F711 to F716 and C703. Not built yet: F801 to F806 and C801 (`timeline`).
- `release`: F921 to F923.
- Slow tests never start a node on domain 0, which may run the owner's live sim. They use domains 71 to 73.

## Boundaries

- **Always:** keep every list sorted and every id list distinct; regenerate and commit the fixtures in the change that
  alters them; keep the four modules on the standard library.
- **Ask first:** any change to `SCHEMA` or to a field, key, order or sort rule of the wire schema (the `find-and-look`
  slice held it fixed; the `inspect` messages are specified above); a change to the assembly rules, the name rules or the synthetic identity rules (it changes
  every fixture); any edit of `scenario_small.json`.
- **Never:** import `rclpy`, any ROS Python package, `cyclonedds` or `aiohttp` in these modules; let `scenario` rewrite
  `scenario_small.json`; put a real host name, user name or PID of this machine in a fixture.

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1 | Topic names. The `names` module SHALL classify a DDS topic name and return its ROS name by the topic name table in Design. | F1 | built, passing |
| R2 | Type names. The `names` module SHALL turn a DDS type name into a ROS type name by the type name rule in Design. | F2 | built, passing |
| R3 | Participants. The `assemble` function SHALL fill each `Participant` by the participant rule in Design. | F3 (F130 in [SPEC-scan.md](SPEC-scan.md) calls `assemble.participant`) | built, passing |
| R1003 | **Fast DDS 3 host** (`distros`). Where a participant's `fastdds.physical_data.host` equals the content of this host's `/etc/machine-id`, `assemble` SHALL give this host's name as its `host`; it SHALL leave every other text as it is, also when the file cannot be read ([ADR-115](../docs/decisions/ADR-115-fast-dds-3-machine-id-is-this-host.md)). Fast DDS 3.2.5 and 3.6.2 announce the machine ID, 2.10.6 and 2.14.7 the host's name, 2.6.12 neither (measured 2026-11-30) | F1001, S1001 | built, passing (F1001; S1001 on Kilted, Lyrical and Rolling) 2026-11-30. Before, S1001 read 32 hex digits as the host |
| R4 | Nodes and topics. The `assemble` function SHALL build `nodes` and `topics` by assembly rules 1 to 4. | F4, F5, F6 | built, passing |
| R5 | Services and actions. The `assemble` function SHALL build `services` and `actions` by assembly rules 5 and 6. | F7, F8, S6 | built, passing |
| R6 | Determinism. The `to_wire` function SHALL return the same JSON text for equal snapshots, with every list sorted as the wire schema says and keys in the order of the wire schema. | F9 | built, passing |
| R7 | Scenario. The `load_scenario` function SHALL turn a scenario file into a list of `(at, RawGraph)` by the scenario rules in Design. | F10 | built, passing |
| R8 | Fixtures. When `pixi run goldens` runs, `tools/write_fixtures.py` SHALL write the three generated fixture files (`snapshot_small.json`, `scenario_300.json`, `snapshot_300.json`), and the committed files SHALL equal that output. The file `scenario_small.json` is hand-written input, and the tool never rewrites it. | F11 | built, passing |
| R44 | Schema document. The file `spec/SPEC-snapshot.md` SHALL name every field of every dataclass that `to_wire` writes. | F22 | built, passing (2026-11-21) |
| R306 | Page messages. `read_page_message` SHALL return an `Inspect` or a `Watch` for a text of the form in Design (Inspect messages), and None for every other text, with no exception. | F304 | built, passing (F304, 2026-11-22) |
| R307 | Server messages. `rates_json` and `definitions_json` SHALL write the compact JSON of Design with keys in table order, and `sample_frame` SHALL write the 4-byte header length, the header and the bytes untouched. | F305 | built, passing (F305, 2026-11-22) |
| R308 | Message document. The file `spec/SPEC-snapshot.md` SHALL name every field of every dataclass in `messages.py`. | F306 | built, passing (F306, 2026-11-22) |
| R408 | Start message. `start_json` SHALL write the compact JSON of Design (Networks messages) with keys in table order. | F409 | built, passing (F409) 2026-11-22 |
| R409 | Refused message. `refused_json` SHALL write the compact JSON of Design (Networks messages) with keys in table order, and SHALL cut `address` to 200 characters. | F409 | built, passing (F409) 2026-11-22 |
| R309 | Scenario taps. `scenario.taps` SHALL read the `taps` section of a scenario file by the rules in Design, and `frames` SHALL ignore it. | F307 | built, passing (F307, 2026-11-22) |
| R1070 | **Scenario host, processes and QoS** (`release`). `scenario.frames` SHALL give each participant the scenario's `host`, SHALL join the nodes of one frame with one `pid` in one participant named by `process`, and SHALL give each endpoint the QoS its value names, and `scenario.taps` SHALL cut a `split` file into its samples, by the rules of Design; a scenario without these keys SHALL load as before. | F1070, F10, F11, F307 | built, passing (F1070, F10, F11, F307) 2026-12-01 |
| R103 | Read back. The function `model.from_wire(text)` SHALL return the `Snapshot` that `to_wire` wrote, so that `to_wire(from_wire(text))` equals the text without its final newline. If the text is not a JSON object with `type` `"snapshot"` and a `schema` of `SNAPSHOT_READS` (R922), or if a field is missing or has the wrong shape, then `from_wire` SHALL raise `ValueError` that names what is wrong, and no other exception. | F104, F105 | built, passing. Untested gap: `RecursionError` on very deep nesting (Design) |
| R606 | Feed (`groundwork`). `SnapshotFeed.push(raw)` SHALL return the snapshot of `raw` with the next `seq` when its content, `to_wire` with `seq` 0, differs from the last one's, and None otherwise; before the first change the last content SHALL be the empty graph's. `watch_all(observers, seconds)` SHALL run the observers at once for `seconds`, stop every one it started, and return each one's last raw graph, or None for one that delivered none. | F604, F605 | built, passing (F604, F605) 2026-11-26 |
| R711 | **Facts** (`trace`). `changes.py` SHALL give each node, topic, service and action, and each node's link to one of them, one key made of names only and one value, by the facts table in Design | F711 | built, passing (F711) 2026-11-29 |
| R712 | **Diff** (`trace`). `diff(old, new, processes)` SHALL return one `added`, `removed` or `changed` change per fact whose presence or value differs, in the order of Design, and SHALL report no node as `changed` when `processes` is false | F712, C703 | built, passing (F712, C703) 2026-11-29 |
| R713 | **Listed and folded** (`trace`). `listed` SHALL leave out the changes on infrastructure names unless `show_hidden` and keep only the changes a given pattern matches, and `folded` SHALL name the links of a node that came or went, the topics, services and actions that came or went, and the links of a `changed` node whose endpoint count alone changed | F713 | built, passing (F713) 2026-11-29 |
| R714 | **Changes message** (`trace`). `changes_json` SHALL write the `changes` message with the keys of Design in table order | F714 | built, passing (F714) 2026-11-29 |
| R715 | **Follow** (`trace`). `Follower.next(timeout)` SHALL return the next snapshot whose content changed, numbered by one `SnapshotFeed`, at most one per `throttle` seconds, or None when `timeout` seconds pass first; leaving the `Follower` SHALL stop its observer | F715 | built, passing (F715) 2026-11-29 |
| R716 | **Field document** (`trace`). This page SHALL name every field of `Change` and every key of the `changes` message | F716 | built, passing (F716) 2026-11-29 |
| R801 | **Versions** (`timeline`). `message` SHALL write the version of `SCHEMAS` for its type, and `from_wire` and `read_page_message` SHALL take each version in `READS` for the type and refuse any other | F801 | built, passing (F801) 2026-11-30 |
| R802 | **History** (`timeline`). `History.add` SHALL keep the snapshot's wire text packed, with its `seq`, its time and its changes against the snapshot before it, and SHALL then drop the oldest entries while it holds more than `max_count` entries or more than `max_bytes` packed bytes | F802, C801 | built, passing (F802, C801) 2026-11-30 |
| R803 | **Read back** (`timeline`). `History.text(seq)` SHALL return the wire text of a kept entry, byte for byte, and None for any other `seq` | F803 | built, passing (F803) 2026-11-30 |
| R804 | **History message** (`timeline`). `history_json` SHALL write the `history` message of Design, its entries oldest first | F804 | built, passing (F804) 2026-11-30 |
| R805 | **Recording lines** (`timeline`). `recording_json` and `frame_json` SHALL write the two lines of Design, and a frame SHALL hold the snapshot's wire text unchanged | F805 | built, passing (F805) 2026-11-30 |
| R806 | **Read a recording** (`timeline`). `read_recording` SHALL give each frame's time and snapshot in file order, SHALL skip a cut-off last line, and SHALL raise `ValueError` with the line number for any other bad line | F806 | built, passing (F806) 2026-11-30 |
| R921 | **Local section** (`release`). `to_wire` SHALL write schema 2 with the key `local` after `actions`: null, or the Local object of Design with its programs sorted by `participant` | F921, F22 | built, passing (F921, F22) 2026-11-30 |
| R922 | **Old snapshots** (`release`). `from_wire` SHALL read schema 1, with `local` None, and schema 2, which SHALL hold `local`; it SHALL refuse any other schema with `schema is N; roslurk reads schema 1, 2` | F922, F105 | built, passing (F922, F105) 2026-11-30 |
| R923 | **Programs in the feed** (`release`). Given `processes`, `SnapshotFeed` SHALL give every snapshot it holds, the start snapshot included, the `local` section of `LocalPrograms`, before it compares content; without `processes`, `local` SHALL stay None | F923, F604 | built, passing (F923, F604) 2026-11-30 |


Tests:

| ID | Setup | Action | Expected | Requirement |
|---|---|---|---|---|
| F1 | `rt/chatter`, `rq/talker/get_parametersRequest`, `rr/talker/get_parametersReply`, `ros_discovery_info` | classify | topic `/chatter`; request and reply of `/talker/get_parameters`; DDS only | R1 |
| F2 | the three DDS types in the type table | convert | the three ROS types in the table | R2 |
| F3 | a participant with Cyclone properties, one with Fast DDS properties `host` = `pc9:123`, one with GUID `0abc...` and none | assemble | host, pid, process_name and vendor as the table says; the third has nulls and `unknown 0x0abc` | R3 |
| F1001 | a temp machine-ID file and a patched host name; two Fast DDS participants, one with that machine ID as its host and one with another 32-digit text; then the file removed | assemble; `host.host_name` | the first has the patched host name and its PID, the second keeps its text; with no file `machine_id()` is None and the text stays | R1003 |
| F4 | a talker and a listener on `rt/chatter`, each with a claim | assemble | two nodes; one topic `/chatter` with one publisher and one subscriber, each with its node id | R4 |
| F5 | two participants that both claim `/a/cam` | assemble | one node `/a/cam` with two participant ids | R4 |
| F6 | a writer on `rt/lowstate` with no claim | assemble | topic `/lowstate`; its publisher has `node` null and its participant id | R4 |
| F7 | a server and a client on `rq/x/setRequest` and `rr/x/setReply` | assemble | service `/x/set` with one server, one client, type without `_Request` | R5 |
| F8 | feedback and status topics and three services of action `/fib` | assemble | one action `/fib` with server, client and type; no `_action` name in `topics` or `services` | R5 |
| F9 | one raw graph with its tuples in two different orders | `to_wire(assemble(...))` twice | equal text; every list sorted | R6 |
| F10 | `scenario_small.json` | load | 2 frames; the GUIDs follow the synthetic identity rules; frame 2 has one more node | R7 |
| F11 | the three generated fixtures, as committed | regenerate in a temp folder | byte-equal files; `snapshot_300.json` has 300 nodes and 1000 topics | R8 |
| F22 | `spec/SPEC-snapshot.md` | walk the dataclass fields of `Snapshot`, `Source`, `Participant`, `Node`, `Topic`, `Endpoint`, `Service` and `Action`, and from `release` `Local` and `Program`, and scan for each field name in backticks; also the envelope keys `type` and `schema` | every field is found. A check with `durability` unquoted reported `Endpoint.durability` | R44 |
| F104 | the text of `snapshot_small.json` and of `snapshot_300.json` | `to_wire(from_wire(text))` | equals `text.rstrip("\n")`; `from_wire` returns a `Snapshot` whose `nodes` is a tuple of `Node` | R103 |
| F105 | `"[]"`, `"not json"`, a snapshot text with `schema` 3 (2 until `release`), a text with `type` `"selection"`, `{"type":"snapshot","schema":1}`, a snapshot text whose `nodes` is the number 3 | `from_wire` | `ValueError` each time | R103 |
| F304 | the two examples of Design; `{"type":"inspect","schema":1,"topic":null}`; then `"x"`, `[]`, `{"type":"hello"}`, `schema` 2, `schema` `true`, a name without `/`, a repeated name, 1001 names, a 300 KiB text | `read_page_message` | `Watch(("/joint_states", "/chatter"))`; `Inspect("/chatter")`; `Inspect(None)`; then None every time, and no exception | R306 |
| F305 | the `rates` example of Design as dataclasses; a `Definitions` of `std_msgs/msg/String`; a `SampleHeader` of `/chatter` and the bytes of `chatter-0.cdr` | `rates_json`, `definitions_json`, `sample_frame` | the example text exactly; keys in table order; a frame whose first 4 bytes give `L`, whose header parses to the dataclass, and whose tail equals the file | R307 |
| F306 | `spec/SPEC-snapshot.md` | walk the dataclass fields of `Inspect`, `Watch`, `Rates`, `Budget`, `Use`, `RateEntry`, `Definitions` and `SampleHeader`, and scan for each in backticks | every field is found | R308 |
| F409 | the `start` and `refused` examples of Design as dataclasses; a `Refused` whose `address` is 300 characters long | `start_json`, `refused_json` | the example texts, byte for byte; the long address cut to its first 200 characters. F306 also walks `Start`, `Interface` and `Refused` | R408, R409 |
| F1070 | a scenario with `host` `demo-host`, two nodes with `pid` 7 and `process` `container`, one node with no `pid`, a `best_effort` writer and a `transient_local` reader; a tap whose 6-byte file has `split` 2 | `frames`; `taps` | one participant for the two nodes, GUID `010f000100000007...`, `__Pid` 7, `__ProcessName` `container`, endpoint counters 1 to 3 across both nodes; the third node by the node-index rule; every `__Hostname` `demo-host`; the two endpoints with their QoS, every other one `reliable`, `volatile`; three samples of 2 bytes, in file order | R1070 |
| F307 | `scenario_inspect.json`; `scenario_small.json` | `taps`; `frames` | six scripts: `/chatter` with 3 samples of the files' bytes and its hash, `/typed` with `matched` 0 and one 24-byte zero sample; `scenario_small.json` gives `{}`; `frames` of `scenario_inspect.json` gives one raw graph with 8 nodes | R309 |
| F604 | a `SnapshotFeed` of the fake source; the two frames of `scenario_small.json`; the first frame with one participant property that `assemble` does not read | `push` the empty graph, frame 1, frame 1 again, the changed frame 1, frame 2, the empty graph twice | `seq` 0 and None; the snapshot of frame 1 with `seq` 1; None; None; `seq` 2 with 6 nodes; the empty snapshot with `seq` 3, then None | R606 |
| F605 | observers that deliver given raw graphs as they start; one that raises on start | `watch_for` with 0 s; `watch_all` of three for 0.1 s; `watch_all` of a good, a failing and a third | the last graph, None for none, the empty graph when it came last; the three last graphs or None in order, within 0.25 s, all stopped; `RuntimeError`, the good one stopped, the third never started | R606 |
| F711 | a hand-built snapshot: node `/a` with two participants and node `/b`; topic `/t` with two writers of `/a` (one reliable, one best_effort), one writer with no node and one reader of `/b`; service `/s` with server `/a` and client `/b`; action `/act` with server `/b` and client `/a` | `diff` of the empty snapshot and it; read each `key` and `after` | 12 `added` changes in this order: `node:/a` (both ids, sorted), `node:/b`, `topic:/t`, `topic:/t:publisher:` (one text), `topic:/t:publisher:/a` (two texts, sorted), `topic:/t:subscriber:/b`, `service:/s`, `service:/s:server:/a`, `service:/s:client:/b`, `action:/act`, `action:/act:server:/b`, `action:/act:client:/a`; no key holds a participant or endpoint id | R711 |
| F712 | the two frames of `scenario_small.json` as `seq` 1 and 2; `snapshot_small.json`, and the same with `/perception/detector` on another participant; the same with the writer of `/camera/image_raw` best_effort and the reader of `/detections` moved to a new topic `/detections_raw` | `diff` forward and back; `diff(s, s)`; the restart with `processes` true, then false; the rewire with `processes` false | 2 `added` (the node, its subscriber link) and back 2 `removed`; the empty tuple; one `changed` node with the old id in `before` and the new one in `after`, then the empty tuple; for the rewire 4 changes in this order: `changed` `topic:/camera/image_raw:publisher:/camera/driver`, `removed` `topic:/detections:subscriber:/perception/tracker`, `added` `topic:/detections_raw`, `added` `topic:/detections_raw:subscriber:/perception/tracker` | R712 |
| C703 | `snapshot_300.json`, and the same with `/navigation/unit0/node_226`, its participant and its endpoints taken out | time `diff` in the test process, mean of 10 | 8 `removed` changes: the node, 1 publisher link and 6 subscriber links; under 50 ms; record the number | R712 |
| F713 | the changes of a hand-built pair: node `/x` added with a publisher link on `/t` and one on `/rosout`; node `/_ros2cli_1` added with a subscriber link on `/t`; a subscriber link of the staying node `/y` on `/t`; topic `/u` added; topic `/t` with `changed` types | `listed` with the defaults, with `show_hidden`, with `pattern="/x"`; `folded` of the default list | the defaults drop the `/rosout` link, the `/_ros2cli_1` node and its link; `show_hidden` keeps all; `/x` keeps the node `/x` and its links; `folded` holds the link of `/x` on `/t` and the `added` topic `/u`, and holds neither the link of `/y` nor the `changed` topic. A node whose participants go from one to two folds its link that goes from one endpoint to two alike; it does not fold its link whose second endpoint has another reliability, nor, without its node change (`processes` false), the first | R713 |
| F714 | the changes of the two frames of `scenario_small.json`, time 1795456416.847; the same with `time=None` and `hidden=3` | `changes_json` | the example of Design byte for byte; then `"time":null` and `"hidden":3`; `participants` holds only the participant of `/demo/late_node` | R714 |
| F715 | a `ManualObserver`; the two frames of `scenario_small.json` | `Follower` with `throttle=0`: `next(0)`; `report` frame 1, `next(0)`; `report` frame 1, `next(0)`; `report` frame 2, `next(0)`. Then `throttle=0.05`: `report` frame 1 and frame 2, `next(1)`. Leave each `with` block, once by an exception | None; `seq` 1 with 5 nodes; None; `seq` 2 with 6 nodes, and `snapshot` is that one. With the throttle: one snapshot of frame 2 with `seq` 1. The observer is stopped each time | R715 |
| F716 | this page | walk the fields of `Change` and the keys that `changes_json` writes; scan for each name in backticks | every name is found | R716 |
| F801 | the constants; a snapshot text with `"schema":3` | read `SCHEMAS` and `READS`; `message("nosuch")`; `from_wire` | every type roslurk writes has the value 1 but `snapshot`, 2; `READS` is `{1}` for each type but `snapshot`, `{1, 2}`; `KeyError`; `ValueError` with the text of R922 (before `release`: all 1, `"schema":2`) | R801. Changed 2026-11-30 (`early-rows`): the types hold `scan_failed`, and `scan` is 2 beside `snapshot` and `definitions` |
| F802 | the two frames of `scenario_small.json`, added in turn five times with rising `seq` | a `History` with `max_count` 3; one with `max_bytes` just under two packed entries; one with `max_count` 0 | the last 3 entries, oldest first, the first added one with no changes and each later one with the changes of F712; one entry, the newest; no entry, and `add` returns None | R802 |
| C801 | `snapshot_300.json` and the same with one node taken out | time `History.add` of the second after the first, mean of 10 | under 20 ms; record the number (spike 7: pack 1.1 ms and diff 2.5 ms, measured apart) | R802 |
| F803 | the history of F802 | `text(seq)` of a kept and of a dropped `seq` | the wire text that was added, byte for byte; None | R803 |
| F804 | a history of the two frames, with given times | `history_json` | one message: `type` `history`, `limit` 1000, two entries; the second entry's `counts`, `participants` and `changes` equal those of F714's message | R804 |
| F805 | `snapshot_small.json` | `recording_json` and `frame_json` with given times; parse each line | the keys of Design; `to_wire(from_wire(...))` of the frame's `snapshot` equals the fixture text | R805 |
| F806 | a file of one `recording` line and three `frame` lines; the same cut in the middle of the last line; the same with line 3 replaced by `{}`; a file whose first line is a frame | `read_recording` | three pairs in order; two pairs; `ValueError` that holds `line 3`; `ValueError` that holds `line 1` | R806 |
| F921 | `snapshot_small.json` with `local` = `Local("fake-host", (Program(<talker's id>, "/opt/ros/jazzy/lib/demo_nodes_cpp/talker", ("/opt/ros/jazzy/lib/demo_nodes_cpp/talker",)),))`; the same with `local` None | `to_wire` | the first text starts `{"type":"snapshot","schema":2,` and ends with the `local` object of Design; the second ends `"actions":[],"local":null}` | R921 |
| F922 | the fixture text with `"schema":1` and no `local`; the same with a stray `local` object; the schema 2 fixture; it without `local`; with `local` 3; with `"schema":3` | `from_wire` | `local` None twice, and `to_wire` writes schema 2 with `"local":null`; the fixture's snapshot; `ValueError` naming `local` twice; `ValueError("schema is 3; roslurk reads schema 1, 2")` | R922 |
| F923 | a `SnapshotFeed` of the fake source with `Processes("fake-host", alive, read)`, `read` a table that counts its calls and holds the talker's PID; one without processes | the start snapshot; `push` frame 1, frame 1 again, the empty graph, the empty graph again | the start snapshot's `local` is `Local("fake-host", ())`; frame 1 gives `seq` 1 with the talker's program; None; `seq` 2 with no program; None. `read` ran once per PID of frame 1. Without processes every `local` is None | R923 |
| S6 | `action_tutorials_cpp/fibonacci_action_server` on domain 73, on Cyclone | observe up to 10 s, assemble | one action whose name ends in `fibonacci`, with one server and a type that ends in `/action/Fibonacci`; no `_action` name in topics | R5 |

Tests without an id (`skeleton` step 1 extras):

| Test | Checks |
|---|---|
| `tests/test_names.py::test_dds_type_inverts_ros_type` | `dds_type` gives the DDS spelling, and `ros_type(dds_type(x))` gives `x` back |
| `tests/test_assemble.py::test_pid_not_a_number_is_null` | `__Pid` = `abc` gives `pid` null |
| `tests/test_assemble.py::test_empty_graph_snapshot` | the empty raw graph gives `seq` 0, the fake source and five empty lists |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| - | size of `snapshot_300.json` | none | 734057 bytes | 2026-11-19 (`skeleton` step 1); the same on 2026-11-21 |
| - | fast tests at the `skeleton` step 1 gate | 11 or more pass | 20 passed (F1 to F11 plus extras; F1 and F2 run 4 cases each) | 2026-11-19 |
| - | content of `snapshot_small.json` | none | 5 nodes, 4 topics (one is `/rosout`), 0 services, 0 actions, 5 participants on `fake-host` | 2026-11-20; the same on 2026-11-21 |
| - | content of `snapshot_300.json` | none | 300 nodes, 1000 topics, 204 topics of type `sensor_msgs/msg/PointCloud2`, every topic named `/topic_N`, 6 first-level namespaces of nodes, 60 nodes under `/perception`, no infrastructure name, 300 participants, all `Fast DDS` | 2026-11-20; counts and vendors rechecked 2026-11-21 |
| - | both snapshot fixtures end with one newline | - | yes | 2026-11-20 |
| - | subscribers in `scenario_300.json` by place, of 1749 subscriptions | about 75% / 15% / rest | 69.9% in the publisher's namespace, 15.0% in its top namespace, 15.1% elsewhere | 2026-11-21 (70% was recorded when the generator was built) |
| - | subscribers per topic in `scenario_300.json`, of 1000 topics | about 8% / 70% / 20% / 2% | none 74, one 704, 2 to 4 207, 15 to 40 15 | 2026-11-21 |
| C703 | ms for `diff` of two 300-node snapshots, one node apart, in process | under 50 | 8 changes in 2.5 to 4.6 (four runs). 2.5 in the prototype of spike 7 | 2026-11-29 |
| - | lines `watch` prints for one `kill -9` and a start at once of a node with 10 publishers and 10 subscribers, bench, domain 71 | none | Cyclone DDS: 42 before ADR-092, 2 after (one run each). Fast DDS: 42 before (one run); after, 2 in four of nine runs and 42 in five, 40 of them `?` lines and none an endpoint count | 2026-11-29 |
| C801 | ms for `History.add` of one 300-node snapshot, in process | under 20 | 3.8 to 5.0 (four runs), 8 changes, 64 668 bytes packed. Spike 7: pack 1.1 and diff 2.5, measured apart | 2026-11-30 |

## Out of Scope (Deferred)

The build order of the slices is in [../tasks/plan.md](../tasks/plan.md).

- One service object that both the DDS and the Zenoh observer fill: specified in `zenoh` (R1118, R1119), not built
  ([ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md)).
- Delta messages instead of full snapshots: only if large graphs that change often cost too much bandwidth; parked
  ([ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md)).
- History depth per endpoint: Fast DDS does not send it; parked.
- Process details beyond discovery (executable path, files) for local nodes: `release`.
- Telling duplicate nodes apart in the drawing: `timeline` ([ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)).
- A change timeline built from successive snapshots: `timeline`.
  Specified 2026-11-29: the history and the recording file are R801 to R806 here; the page is R807 to R822 in
  [SPEC-web.md](SPEC-web.md).
- A change record for a `doctor` finding that is new or resolved (idea 6 of
  [../docs/research/landscape.md](../docs/research/landscape.md)): no reader yet. Parked.
- A base snapshot plus changes in place of full snapshots, in the history or in a recording: rejected
  ([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md)).
- A time inside the snapshot: rejected ([ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md)).
- Diagnostics over the snapshot (QoS mismatch, two types on one topic, dead ends, duplicate names): `doctor`
  (`roslurk doctor`).
- Packaging for install outside this repository: `release`.
- Services and actions in scenario files: not planned.

## Open Questions

- Decided in the `clickable-graph` slice: "Wire schema fields. Snapshot data model, with one service object
  for both transports." Schema 1 settles the fields for DDS. Whether the Zenoh observer can fill the same `Service` and
  `Action` objects stayed open until `zenoh` left the Parked list. Answered for `zenoh` on 2026-12-01: yes, through
  the raw graph (R1118, R1119, [ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md)).
- Backend and frontend work may run in parallel once the `clickable-graph` slice fixes the wire
  schema. F22 passes since 2026-11-21, so the schema counts as fixed, and parallel work may start.
- Should `from_wire` be stricter (reject a non-integer `seq`, a `schema` of `true`, unknown keys, wrong element types),
  and should it turn `RecursionError` into `ValueError` as R103 says? Owner call. None of these cases is tested.
- `assemble.participant` is public but has no docstring.
- From the `inspect` build, 2026-11-22: S6 fails often. It stops at the first raw graph that names the action, and
  that graph may still lack the server's node claim (`servers=()`) or the feedback topic's type (`types=()`). On
  `HEAD`'s code, with no tap code in it, it failed 4 of 5 runs in a worktree; in the full slow run of step `wire` it
  failed once of one. Not changed: an older test. Proposed fix: wait for a graph with the name, one server and a
  type, then assert as now. Owner call.

Builder's rules for `inspect` (applied in this spec on 2026-11-22; open for the owner). Each binds until the owner
changes it. The page and server rules are Q12 of [SPEC-web.md](SPEC-web.md).

| Gap | Rule applied |
|---|---|
| A new `schema` number for the new messages? | No. They are new `type` values under `schema: 1`; the snapshot does not change, so no reader of it breaks |
| How the bytes travel | A binary WebSocket frame with a JSON header, not base64 in a text frame. Base64 adds a third to the size and an encode and a decode; a 921 652-byte image would be about 1.2 MB of text |
| Does the snapshot carry the type hash? | No. The `sample` header carries it. Putting it on each endpoint would change the snapshot's fields (Ask first) |
| The `watch` cap | 1000 names, the scale target's topic count. The server caps readers at 200 anyway |
| A strict `read_page_message` | Strict on every field it reads, lax on unknown keys: a newer page may add a key, and an older server still reads the rest. Stricter than `from_wire` (`schema` `true` fails), because a page message steers subscriptions |
| Where the message types live | `messages.py` in this module: they are wire schema ([ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)), and F306 checks this page names their fields as F22 does for the snapshot |
| The fake fixture for the page tests | A new hand-written `scenario_inspect.json`, so `scenario_small.json` stays untouched (Ask first) and no generated fixture changes |

Applied by the builder in step `wire` (2026-11-22):

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| Who rounds the numbers of `rates` | `rates_json` rounds `hz` and `used.msgs` to 0.1 and the byte rates to 1 as it writes, so no caller can send another form | None |
| The Python form of `Definitions.texts` | A sorted tuple of `(type, text)` pairs, as this module keeps tuples; it goes out as an object | None |
| A page text nested 100 000 deep | `read_page_message` returns None for the `RecursionError` too (F304), which `from_wire` does not (R103's known gap) | None |

Questions for the owner, not blocking:

- Should `rates` also carry the rate of a topic no page named, for a later CLI or a second reader?

Builder's rules for `trace` (the spec writer's, 2026-11-29; open for the owner). Each binds until the owner changes it.
The command rules are in [SPEC-cli.md](SPEC-cli.md) (Builder's rules for `trace`). The builder adds each rule of its
own here, in this form.

| Gap | Rule | Cost if wrong |
|---|---|---|
| Is a participant a fact? | No. Its id is new at every start; a node's value names its participants | A process with no node, such as a plain DDS program, that starts or ends shows only through the links of its endpoints |
| The value of a publisher or subscriber link | One text per endpoint: type, reliability, durability | A QoS policy the snapshot does not hold, such as a deadline, changes with no change record ([ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md)) |
| Two writers of one node on one topic | One fact; its value lists both, so one that leaves is a `changed` link | The text says `2 endpoints -> 1 endpoint`, not which one left |
| Endpoints that no node claims | One link per topic and role with `node` None, for every such endpoint of any process | Two plain DDS programs on one topic are one fact. A Fast DDS start can print one `?` link line before its node line: its endpoints had no node for 3 s, measured once in spike 7 |
| What `listed` hides | A change on an infrastructure topic, service, action or node, by name; nothing else | A user's reader on `/tf` that comes or goes shows only with `--all` |
| What a pattern matches | A change's `name` or its `node`, as `doctor`'s pattern matches a subject or a related name | `watch /perception` also prints a link of a `/perception` node to a topic outside it |
| What `participants` holds | The Participant objects that node changes name, and no other | A reader that wants the process of a link's node joins through the base snapshot and the node changes |
| `key` in the JSON | Written with each change, though the fields give it | 30 to 80 bytes per change |
| `Follower` delays the first snapshot of a burst by `throttle` | Yes, as the hub does: it takes the newest raw graph of the window | `roslurk wait` answers up to 0.25 s later than it could |
| A throttle window still open when `next`'s timeout passes (Task 146) | `next` returns None and the window stays open for the next call | None: no raw graph is lost |
| An observer that fails to start inside a `Follower` (Task 146) | The `Follower` stops it and the error rises; `watch_all` does not stop the one that failed | None: `stop` on an observer that did not start is safe for every observer of roslurk |
| The order of a diff | By key, not by op | The `-` and `+` lines of one rewire stand next to each other only when their names sort together |

Builder's rules for `timeline` (the spec writer's, 2026-11-29; open for the owner):

| Gap | Rule | Cost if wrong |
|---|---|---|
| What the history stores | The wire text the hub already built, packed with zlib level 1; one unpacked snapshot for the next diff | None at the measured sizes |
| What the byte cap counts | Packed bytes only | Python's own cost per entry is not counted; small beside 65 kB |
| `max_count` 0 | No history: `add` returns None | None |
| A recording holds full snapshots, one frame per change | Yes, for the reason of [ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md): no merge code | A 300-node recording grows 734 kB per change, so 2.6 GB per hour at one change a second. `gzip` cuts it to about 9% (zlib level 1, measured) |
| A recording is plain text | Not packed, so `jq` and `head -1` read it | The size above |
| A cut-off last line | Skipped with no error | A file cut inside its only frame loads as an empty recording |
| `READS` for a page message | The server takes the versions it knows; a newer page that sends another number is ignored, as today | A page newer than its server loses its taps until the server is updated |

## Decisions
## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md): observe only.
- [ADR-004](../docs/decisions/ADR-004-fresh-code.md): fresh code, nothing copied from `ros2graph_explorer`.
- [ADR-005](../docs/decisions/ADR-005-spec-driven-docs.md): this page holds the wire schema (R44).
- [ADR-006](../docs/decisions/ADR-006-native-observers.md): Python backend with pixi, no rclpy.
- [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md): the wire schema is the boundary between backend and readers.
- [ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md): a full snapshot per change.
- [ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md): a node id is its fully qualified name; duplicates merge.
- [ADR-021](../docs/decisions/ADR-021-default-view.md): services are in the snapshot, not drawn.
- [ADR-025](../docs/decisions/ADR-025-shared-fixtures.md): one Python generator for fixtures that both sides test against.
- [ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md): `--from` accepts snapshots only.
- [ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md): the server forwards raw bytes; the page decodes.
- [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md): the page names topics on `/ws`; the message shapes live here.
- [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md): the page's URL names the address; the `start` and `refused` shapes live here.
- [ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md): a restart is a `changed` node; a node's value is its participants (R711).
- [ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md): a change is one fact keyed by names; the text folds (R711 to R713).
- [ADR-092](../docs/decisions/ADR-092-a-second-process-folds-its-endpoint-counts.md): a node whose processes changed folds its endpoint counts (R713).
- [ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md): the history is in memory; a recording is a file the user names (R805, R806).
- [ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md): the history holds packed full snapshots, at most 1000 or 128 MB (R802 to R804).
- [ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md): one schema version per message type; the time travels beside the snapshot (R714, R801).
- [ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md): the Zenoh observer writes a raw graph in DDS spelling; a vendor property (`zenoh`, proposed).
