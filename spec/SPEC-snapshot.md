# Spec: roslurk snapshot

The `snapshot` module turns what an observer saw into the graph every reader gets: the data model (`model.py`), the
DDS-to-ROS name rules (`names.py`), assembly (`assemble.py`), numbered snapshots and history (`feed.py`), the change
record (`changes.py`), the JSON messages beside the snapshot (`messages.py`), scenario files (`scenario.py`) and the
shared fixtures (`tests/fixtures/`, written by `tools/write_fixtures.py`).

This page is the canonical wire schema, the contract between the backend and every reader (ADR-005, ADR-007). F22,
F306 and F716 check that it names every wire field in backticks.

## Objective

Every reader (the CLI, the browser page, a user's script) gets one stable form of the graph, the snapshot: sorted,
in ROS terms, byte-equal for equal input, readable back. The Python and web tests (W1 in [SPEC-web.md](SPEC-web.md))
read the same fixtures.

## Tech Stack

Python 3.12, standard library only; pytest; pixi workspace `roslurk` (ADR-006); `hatchling`. The pixi task `goldens`
runs `python -I tools/write_fixtures.py tests/fixtures`.

## Commands

| Command | Expected |
|---|---|
| `pixi run test` (every fast test) | all pass |
| `pixi run goldens` (rewrites the generated fixtures) | no output |
| `pixi run -e bench pytest tests/slow/test_dds_observer.py::test_s6_action_naming` | 1 passed |

## Project Structure

| File | Role |
|---|---|
| `tests/fixtures/scenario_small.json` | Hand-written: 2 frames, 5 then 6 nodes |
| `tests/fixtures/snapshot_small.json`, `scenario_300.json`, `snapshot_300.json` | Generated (R8) |
| `tests/fixtures/scenario_inspect.json` | Hand-written: one frame, 8 nodes, `taps` and `programs` |
| `tests/fixtures/samples/*.cdr` | `chatter-0` to `-2`, `goal_pose-0` to `-2`, `joint_states-0` to `-2` |

S6 lives in `tests/slow/test_dds_observer.py` ([SPEC-observer.md](SPEC-observer.md)).

## Design

### Public interface

| Module | Names |
|---|---|
| `names` | `classify_topic(dds_name)` gives a kind (`TOPIC`, `REQUEST`, `REPLY`, `DDS_ONLY`) and the ROS name or None; `ros_type(dds_type, kind=TOPIC)` (`kind` may be `FEEDBACK`); `dds_type(ros_type_name)` and `dds_topic(ros_name)` go back for plain types and `rt/` names |
| `model` | Frozen dataclasses with tuple fields; `SCHEMA = 2`; `SNAPSHOT_READS = {1, 2}`; `raw_graph(...)`; `to_wire(snapshot)` (no trailing newline); `from_wire(text)` |
| `assemble` | `assemble(raw, source, seq) -> Snapshot`, pure; `participant(raw)` for one participant (the scan uses it: F130, R124, R126 in [SPEC-scan.md](SPEC-scan.md)); `VENDORS` |
| `messages` | `message(kind, **fields)`, the one envelope writer; `SCHEMAS`, `READS`; each message's dataclass and writer below. Also the writers of [SPEC-cli.md](SPEC-cli.md), [SPEC-scan.md](SPEC-scan.md) (and R407) and [SPEC-doctor.md](SPEC-doctor.md). A JSON writer's name ends in `_json` |
| `scenario` | `read_scenario(path)`, `frames(scenario)`, `load_scenario(path)` (R7), `taps(scenario, folder)`, `FAKE_SOURCE = Source("fake", None)` |
| `tools/write_fixtures.py` | `generate_scenario(nodes=300, topics=1000, seed=1)`, `TOP_NAMESPACES`, `write_fixtures(folder)` |

### Raw graph (Python only)

```python
RawParticipant(guid: bytes, properties: tuple[tuple[str, str], ...])  # 16-byte GUID; QoS properties sorted by key
RawEndpoint(guid, participant_guid, direction, dds_topic, dds_type, reliability, durability)  # direction "pub" | "sub"
RawNodeClaim(participant_guid, namespace, name, endpoint_guids: frozenset[bytes])  # a node a participant announces
RawGraph(participants=(), endpoints=(), node_claims=())  # RawGraph() is the empty graph; the constructor does not sort
Source(transport: str, domain: int | None)  # "dds", "fake" or "zenoh"; None for fake; observer.py re-exports it
```

`raw_graph(...)` sorts participants and endpoints by `guid`, claims by `(participant_guid, namespace, name)`. Every
producer uses it. The Zenoh observer writes rmw_zenoh's tokens in DDS spelling, so `assemble` has no Zenoh branch (R1106
in [SPEC-observer.md](SPEC-observer.md)). `assemble` also sorts on its own.

### Wire schema

- `to_wire` writes `{"type": "snapshot", "schema": SCHEMA, **asdict(snapshot)}` with `separators=(",", ":")` and
  `ensure_ascii=False`: compact, UTF-8 names, no trailing newline. A fixture file adds one newline.
- Keys are snake_case in table order. A tuple becomes an array, `None` becomes `null`. Every list is sorted by its rule;
  every id list is distinct.
- `schema` is 2. Schema 1 is schema 2 without `local`. `from_wire` (R922) and the page (R22, R933 in
  [SPEC-web.md](SPEC-web.md)) read 1 and 2.

| Object | Key | JSON type | Rule |
|---|---|---|---|
| Snapshot | `type` | string | `"snapshot"` |
| Snapshot | `schema` | integer | 2 |
| Snapshot | `seq` | integer | 0 for the empty start snapshot; +1 per changed snapshot (R18 in [SPEC-web.md](SPEC-web.md)); `roslurk dump` 1, or 0 when nothing came; fixtures 1 |
| Snapshot | `source` | Source | What was watched |
| Snapshot | `participants`, `nodes` | arrays | Sorted by `id` |
| Snapshot | `topics`, `services`, `actions` | arrays | Sorted by `name` |
| Snapshot | `local` | Local or null | Own host's programs; null when none was read: plain `assemble`, `watch`, `wait`, fixtures, a schema 1 text |
| Source | `transport` | string | `"dds"`, `"fake"` or `"zenoh"` |
| Source | `domain` | integer or null | DDS domain, or the ROS domain of a Zenoh source; null for fake |
| Participant | `id` | string | GUID as 32 lowercase hex characters |
| Participant | `vendor` | string | `Fast DDS`, `Cyclone DDS`, `RTI Connext`, `Zenoh`, or `unknown 0x` + 4 hex digits |
| Participant | `host`, `pid`, `process_name` | string, integer, string, or null | As announced (Participant rule) |
| Node | `id` | string | Fully qualified name, `/perception/detector`: the identity, so duplicates merge (ADR-009) |
| Node | `namespace`, `name` | string | `/perception` (`/` for root, no trailing `/`); `detector` |
| Node | `participants` | array of string | Sorted ids; more than one means a duplicate node name |
| Topic | `name`, `types` | string, array | ROS name; ROS types of its endpoints, sorted, distinct |
| Topic | `publishers`, `subscribers` | array of Endpoint | Sorted by `id`. Only topics hold endpoints |
| Endpoint | `id` | string | GUID hex, new at every start |
| Endpoint | `participant` | string | May be missing from `participants`: the DDS observer keeps an endpoint whose participant left |
| Endpoint | `node` | string or null | The claiming node's id |
| Endpoint | `type`, `reliability`, `durability` | string | ROS type; `reliable`, `best_effort`; `volatile`, `transient_local`, `transient`, `persistent` |
| Service, Action | `name`, `types`, `servers`, `clients` | string, arrays | Types without `_Request`/`_Response`, or from the feedback topic without `_FeedbackMessage`; node ids sorted |
| Local | `host` | string | `socket.gethostname()`, or `fake-host` |
| Local | `programs` | array of Program | One per kept participant, sorted by `participant`; empty when none runs on `host` or none was read |
| Program | `participant` | string | A participant whose `host` is `local.host` |
| Program | `exe` | string or null | `/proc/PID/exe` target as ASCII; null when unreadable |
| Program | `argv` | array of string | The `cmdline` words that name the program as ASCII: `argv[0]` and a Python program's script (ADR-104); every word only under `show --cmdline`, never written out; empty when unreadable |

A program has an `exe` or a word in `argv`. The fill rules, the 512-character cut and the ASCII escapes are R924 to
R926 in [SPEC-observer.md](SPEC-observer.md). Not in the snapshot: history depth (Fast DDS does not send it), rates,
contents, timestamps, leases, interfaces, DDS-only topics, service and action endpoints, type hashes. Full snapshots,
not deltas (ADR-008). Services are in the snapshot but not drawn (ADR-021).

### `from_wire` (R103, R922)

It rebuilds every dataclass, lists as tuples, so `to_wire(from_wire(text))` equals `text` minus its final newline. It
checks the envelope, then builds the fields in order and stops at the first fault:

| Input | Result |
|---|---|
| Not JSON | `ValueError("not JSON (...)")` |
| Not an object, or `type` not `"snapshot"` | `ValueError("not a snapshot message")` |
| `schema` not in `SNAPSHOT_READS` | `ValueError("schema is 3; roslurk reads schema 1, 2")` |
| A field missing or misshapen; schema 2 without a valid `local`; an unknown or missing key in a Source, Participant, Node or Endpoint; a missing key in a Topic, Service or Action | `ValueError("snapshot field 'KEY' is missing or malformed (...)")`, naming the top-level field |
| Schema 1 | `local` None; a stray `local` is ignored |

Lax by design of the constructors: `seq` passes `int()` (`"3"`, `1.5`), `schema` compares with `==` (`true` passes),
unknown keys elsewhere are ignored, element types are not checked. Known gap: 100000 nested arrays raise
`RecursionError`. `--from` takes snapshots only (ADR-031).

### Message versions (R801)

Every message is `{"type": kind, "schema": SCHEMAS[kind], ...}` in compact JSON, keys in table order, written by
`message` (ADR-089). `message("nosuch")` raises `KeyError`. `READS[kind]` is the set roslurk takes; a page newer than its
server that sends another number is ignored. `READS["snapshot"]` is `model.SNAPSHOT_READS`, since `messages` imports
`model`. The page's `wire.ts` keeps its own `READS`, checked against `SCHEMAS` by
`test_f801_wire_ts_reads_the_version_python_writes_of_each_type` (ADR-080).

| `type` | Writes | Reads | Spec |
|---|---|---|---|
| `snapshot` | 2 | 1, 2 | here |
| `inspect`, `watch`, `define`, `call` | - | 1 | here |
| `rates`, `reply`, `start`, `refused`, `changes`, `history` | 1 | - | here |
| `sample` | 2 (`sent`, `seen`, R1209); page reads 1, 2 | - | here |
| `tf` | 1 | - | here, TF messages |
| `tf_view` | - | 1 | here, TF messages |
| `recording`, `frame` | 1 | 1 | here |
| `definitions` | 2 (`others`, R983); page reads 1, 2 | - | here |
| `summary`, `selection`, `graph`, `paths` | 1 | - | [SPEC-cli.md](SPEC-cli.md) |
| `scan` | 2 (`quick`, `done`, R1025); page reads 1, 2 | - | [SPEC-scan.md](SPEC-scan.md); `age` R1030, R1031 |
| `scan_failed`, `stale`, `doctor` | 1 | - | R1030 in [SPEC-web.md](SPEC-web.md); [SPEC-observer.md](SPEC-observer.md); [SPEC-doctor.md](SPEC-doctor.md) |

`messages.py` imports the standard library, `model`, and for CLI documents `address`, `query`, `doctor`, `trace` and
`changes`; `scan`, `feed` and `stale` for types only. No `text.py`, `cyclonedds` or `aiohttp`.

### Inspect messages (R306, R307)

The page names topics (ADR-056), raw bytes go to the page (ADR-053), the budget is ADR-055. Which socket gets what, and
when: R310 to R315 in [SPEC-web.md](SPEC-web.md).

**Page to server**, text frames, `read_page_message(text) -> Inspect | Watch | Define | Call | TfView | None`:

| `type` | Key | Rule |
|---|---|---|
| `inspect` | `topic` | The selected topic, or null; an action's status topic `A/_action/status` when the page shows its goals (R1200 of [SPEC-web.md](SPEC-web.md)) |
| `watch` | `topics` | Topics in the canvas window, page order, distinct, at most `WATCH_MAX` = 1000 |
| `define` | `ros_type` | A service or action type whose parts the page shows (R1042), 1 to 1024 characters |
| `tf_view` | `open` | `true` while the page shows its TF tab, `false` when it leaves it (R1250, R1257 of [SPEC-web.md](SPEC-web.md)) |
| `call` | `id`, `service`, `ros_type`, `request` | One service call (R1144): `id` an integer from 0 to 2^31 - 1 that the reply repeats; `service` a name; `ros_type` as in `define`; `request` the request as CDR with its 4-byte header, in base64, at most `CALL_MAX` = 64 KiB decoded |

It returns None, never raising, for: a text over 256 KiB; not JSON or `RecursionError`; not an object; another `type`;
a `schema` not an integer in `READS` (`true` fails); a name not a string starting with `/` or over 1024 characters;
`topics` not an array, with a repeat, or over 1000; an `open` that is not a boolean; a `call` with an `id` that is not such an integer (`true`
fails), a `request` that is not strict base64 or decodes to over 64 KiB. Unknown keys are ignored. Example:
`{"type":"watch","schema":1,"topics":["/joint_states","/chatter"]}`.

**`rates`**, once per second per page (R313), `rates_json(Rates)`, which rounds as it writes:

| Key | Rule |
|---|---|
| `subscribing` | False under `--no-subscribe`, or when the observer cannot tap |
| `subscribed` | Taps held now, all pages together |
| `budget` | `Budget`: `msgs` (msg/s), `bytes` (bytes/s), `readers`; integers |
| `used` | `Use`: `msgs` (rounded to 0.1), `bytes`, over the counted window taps of every page; selected topics do not count |
| `topics` | `RateEntry` per topic this page named, sorted by `topic` |

`RateEntry`: `topic`; `state`, one of `RateState`: `waiting`, `counting`, `silent`, `unmatched`, `over_budget`,
`large`, `no_writer`, `off` (R311); `hz` (0.1, only while `counting`, else null); `bytes_per_s` (rounded to 1, while
`counting` or `silent`, else null); `matched` (writers matched, null with no tap).

**`definitions`**, once per page per type and source after an `inspect` (R315, R340), one per part after a `define`;
`definitions_json(Definitions)`:

| Key | Rule |
|---|---|
| `ros_type` | The type asked for |
| `source` | The `share/` folder; `roslurk's built-in set (DISTROS)` with its distributions, such as `(Jazzy, Kilted, Lyrical)` (R1006); `the type the writer announces`; or null |
| `texts` | Object of type name to `.msg` text, the type and each nested type, sorted; empty when not found. Python: sorted `(type, text)` pairs |
| `announced` | True when the texts spell the writer's announced type (R340); then it is sent again after the folder's texts |
| `others` | Further candidates for an announced type hash, in try order, each `Texts` as `{source, texts}`; at most 3 (R983, ADR-117) |

**`sample`**, a binary frame of one message of the selected topic (R314), `sample_frame(header, data)`: bytes 0 to 3
hold `L`, the header length, unsigned 32-bit big-endian; then the `SampleHeader` as compact UTF-8 JSON; then the bytes
as the tap got them, CDR with its 4-byte encapsulation header. Header keys: `topic`; `ros_type` (the type the tap
reads); `type_hash` (the RIHS01 hash most matched writers announce, first in sort order on a tie, else null);
`received` (the tap's sample count); `size` (byte length); `sent` (the writer's clock when it wrote the sample, s since
1970, or null when the transport gives none) and `seen` (roslurk's clock when its tap took the sample), both rounded
to 0.000001 (R1209, R1208 of [SPEC-observer.md](SPEC-observer.md)). Schema 1 had no `sent` and `seen`.

**`reply`**, a binary frame, the answer to one `call` (R1144), `reply_frame(header, data)`, laid out as a `sample`
frame. `ReplyHeader` keys: `id` and `service` as asked; `ros_type`, the type of the bytes (`TYPE_Response`);
`type_hash`, the RIHS01 hash the service's endpoints announce for that type, or null; `error`, null or the text of
what went wrong, and then no bytes follow; `matched` (R1142 of [SPEC-observer.md](SPEC-observer.md)); `seconds`, from
the request to the reply, rounded to 0.001; `size`. Example header:
`{"type":"reply","schema":1,"id":7,"service":"/add_two_ints","ros_type":"example_interfaces/srv/AddTwoInts_Response","type_hash":null,"error":null,"matched":true,"seconds":0.021,"size":12}`.

### TF messages (R1247 to R1250, ADR-163)

`tf.py` is pure: it imports the standard library, `doctor` (for `Finding`), `rates` (for `RateCounter`) and, for types
only, `observer` (for `TapSample`). The server folds the samples
of `take_every` (R1242 of [SPEC-observer.md](SPEC-observer.md)) into one `FrameTree` per hub, every 0.1 s, and sends
`tf` to each page that shows its TF tab (R1257 of [SPEC-web.md](SPEC-web.md)).

**Decode (R1247).** `decode(data) -> tuple[Transform, ...] | None` reads one `tf2_msgs/msg/TFMessage` in CDR, little or
big endian (encapsulation `00 01` or `00 00`), with alignment counted from the byte after the 4-byte header: a
`uint32` count, then per transform `int32 sec`, `uint32 nanosec`, the `frame_id` string, the `child_frame_id` string
(each a `uint32` length that counts the closing NUL, then the bytes), padding to 8, then seven `float64`: translation
x, y, z and rotation x, y, z, w. `Transform(parent, child, stamp, xyz, q)`, `stamp` = `sec + nanosec / 1e9`. It
returns None, never raising, for another encapsulation (XCDR2 among them), a count or a string that runs past the end,
a length of 0, a string with no NUL at its end, or a name that is not UTF-8. Trailing bytes are ignored.

**Tree (R1248).** `FrameTree.fold(topic, sample, writers)` decodes one `TapSample`; `writers` is the topic's
publisher endpoint ids in the snapshot. It needs no clock: the counters and gaps run on each sample's `seen`. A sample
with no `writer` takes the only one when there is exactly one. A sample that does not decode adds 1 to `undecoded`.
Rules:

- A topic belongs to a tree by its name: `/tf` and `/tf_static` to tree `/`; `/NS/tf` and `/NS/tf_static` to tree
  `/NS`; any other topic to a tree of its own name. A transform is static when its topic's last part is `tf_static`.
- A transform is keyed by (tree, parent, child), names kept as they come. A later sample of the key replaces its
  values (`stamp`, `xyz`, `q`, `topic`, `static`) and its `seen` and `sent`.
- Per key and writer (None is one writer): a `RateCounter(5.0)` (R303 of [SPEC-observer.md](SPEC-observer.md)) on
  `seen`; per key: the gaps between its last 20 `seen` times.
- At most `TF_MAX` = 4000 keys per hub; a sample of a new key past that adds 1 to `refused`.
- `clear()` empties the tree and its counts; the server calls it when the hub's TF taps close (R1257 of SPEC-web).
- Cost (C1115): `fold` takes 8.8 µs per sample of 5 transforms on the bench machine, the best of 5 rounds of 50000;
  a `/tf` at 50000 samples/s would take 44% of one core.

**`tf`**, about once a second to each page whose TF tab is open (R1249), `tf_json(tree, now, topics, findings, idle)`,
keys in table order, times rounded to 0.000001, `xyz` and `q` to 0.000001, `hz` to 0.1. `findings` pairs each
`Finding` with its detail text; `idle` is the state before a sample, `waiting`, `off` or `replay`, as the hub knows it:

| Key | Rule |
|---|---|
| `at` | `now`, the server's clock, s since 1970 |
| `state` | `counting` once a sample has come since the tree was cleared; else `idle`, where `no_topic` (no TF topic in the snapshot) replaces `waiting`; `off` is `--no-subscribe` or an observer that cannot tap, `replay` is `--from` |
| `topics` | Per TF topic, sorted by name: `name`, `tree`, `state` (a `RateState`), `latched` |
| `trees` | Per tree, `/` first, then by name: `name`, `roots` (each frame that is no transform's child, largest subtree first, then by name), `transforms` |
| `transforms` | Per key, sorted by (parent, child): `parent`, `child`, `topic`, `static`, `stamp`, `seen`, `sent` (or null), `age` (`now - seen`), `delay` (`sent - stamp`, null with no `sent` or for a static transform), `xyz`, `q`, `writers` |
| `writers` | Per writer, sorted by endpoint id, null last: `endpoint` (or null), `hz` (null under two samples), `last` (its newest `seen`) |
| `findings` | The TF findings (R1251 to R1254 of [SPEC-doctor.md](SPEC-doctor.md)), each as the `doctor` message writes a finding |
| `undecoded`, `refused`, `dropped` | Counts since the tree was last cleared; `dropped` sums `Every.dropped` |

Example, one transform:
`{"type":"tf","schema":1,"at":1765263372.1,"state":"counting","topics":[{"name":"/tf","tree":"/","state":"counting","latched":false}],"trees":[{"name":"/","roots":["odom"],"transforms":[{"parent":"odom","child":"base_footprint","topic":"/tf","static":false,"stamp":1765263372.08,"seen":1765263372.09,"sent":1765263372.081,"age":0.01,"delay":0.001,"xyz":[1.2,0.4,0.0],"q":[0.0,0.0,0.382683,0.92388],"writers":[{"endpoint":"010f0000000000040000000000000103","hz":50.0,"last":1765263372.09}]}]}],"findings":[],"undecoded":0,"refused":0,"dropped":0}`.

**`tf_view` (R1250).** `read_page_message` returns `TfView(open)` for `{"type":"tf_view","schema":1,"open":true}`.

### Networks messages (R408, R409)

The URL names the address (ADR-059). Routes: R410 to R416 in [SPEC-web.md](SPEC-web.md).

**`start`**, the body of `GET /api/start`, `start_json(Start)`: `address` (the full `serve --on` address, `"fake"`, or
null when `serve` opens on the systems list); `shell` (the full address with no `--on`, `resolve_address(None,
environ)`, such as `"dds:0"`); `interfaces` (`Interface` objects, `name` and `physical` = `/sys/class/net/NAME/device`
exists, physical first, then `lo`, then by name); `scan` (false when no scanner, so `GET /api/scan` answers 503);
`scan_seconds` (one scan's listening time, s); `version` (the installed roslurk, such as `"0.4.0"`, or `"unknown"`
from a source tree with no installed distribution).

**`refused`**, one text frame on `/ws` before the server closes it, `refused_json(Refused)`: `address` (the page's
`on` text cut to 200 characters, empty if none); `reason` (`RefusedReason`: `busy` 4409, `bad_address` 4400,
`no_address` 4404, `one_address` 4403, with the close code); `held_by` (for `busy`, the full address holding the
domain, else null); `text` (one line for a person, R416, cut to 400 characters).

### Name rules (R1, R2)

| DDS topic | ROS name |
|---|---|
| `rt/X` | topic `/X` |
| `rq/XRequest` | service request `/X` |
| `rr/XReply` | service reply `/X` |
| other | DDS only: `assemble` drops the endpoint |

Types: `::dds_::` to `::`, drop one trailing `_`, `::` to `/`; a request type also drops `_Request`, a reply
`_Response`, an action feedback type `_FeedbackMessage`. `std_msgs::msg::dds_::String_` is `std_msgs/msg/String`.

### Participant rule (R3, R1003, R1118)

- `vendor`: property `roslurk.vendor`; else GUID bytes 0 and 1: `010f` Fast DDS, `0110` Cyclone DDS, `0101` RTI
  Connext, else `unknown 0x` + four hex digits.
- `host`: `__Hostname`; else `fastdds.physical_data.host` up to the first `:`, replaced by this host's name when it
  equals this host's `/etc/machine-id` (Fast DDS 3 announces the machine ID; ADR-115); else null.
- `pid`: `__Pid`; only when absent, `fastdds.physical_data.process`; decimal digits only (`str.isdecimal`), else null
  with no fallback.
- `process_name`: `__ProcessName`, else null.

Cyclone sends the three `__` properties; Fast DDS sends `fastdds.physical_data.*`. The Zenoh observer sets
`roslurk.vendor` `Zenoh` (a zid's first bytes are random), `__Hostname`, and `__Pid`, `__ProcessName` when known (R1117).

### Zenoh sources (R1118, R1119)

A Zenoh snapshot has the DDS shape (ADR-146): `transport` `"zenoh"`, `domain` the tokens' ROS domain, schema 2. Its
`Service` and `Action` come through the raw graph: a server is a `sub` on `rq<name>Request`, a client a `pub`; an
action is its `send_goal` service and `feedback` topic.

### Assembly rules (R4, R5)

1. Node `id` = claim namespace without trailing `/`, plus `/`, plus name. One `Node` per id, listing every claiming
   participant; `namespace` is the cut namespace or `/`.
2. An endpoint's `node` is the claim listing its GUID, else null; of two, the first in `(participant_guid, namespace,
   name)` order.
3. One `Topic` per ROS name of `rt/` endpoints; `types` from all its endpoints, null-node ones included.
4. Lists sorted, id lists distinct.
5. One `Service` per name. `servers`: subscribers on request, publishers on reply. `clients`: the reverse. Null-node
   endpoints add types only.
6. `A/_action/feedback`, `A/_action/status`, `A/_action/send_goal`, `A/_action/cancel_goal`, `A/_action/get_result`
   belong to action `A` (the name before the last `/_action/`). `servers`: feedback publishers and `send_goal` servers;
   `clients`: feedback subscribers and `send_goal` clients; `types` from feedback. None of these appear in `topics` or
   `services`. Other names under `/_action/` stay ordinary.

### Determinism (R6)

Sorted lists, schema key order and a fixed writer: equal snapshots give equal text, and equal raw graphs in any order
give equal snapshots.

### Feed (R606, R923)

`SnapshotFeed(source, processes=None)`, no clock, no thread. It starts at `seq` 0 with the empty graph's snapshot.
`push(raw)` compares `to_wire` of `assemble(raw, source, 0)` with the last content: equal returns None; else `seq` rises by 1 and
`push` returns the new `snapshot`. An empty graph before the first change is no change; a return to empty is one.

With `processes` (`stale.Processes`: host name, `alive(pid)`, `read(pid)`), every snapshot, the start one included,
gets `local` from `programs.LocalPrograms` (R925) before the compare. It reads a participant once while it stays, so an
unchanged or empty graph never raises `seq`. Without it `local` is None, as in `Follower`. The hub passes its processes
(R931) and keeps its 250 ms throttle (R18).

`watch_all(observers, seconds)` starts them in order, sleeps once, stops every started one (also on interrupt), and
returns each one's last raw graph or None. A failed start stops the started ones and re-raises; the rest never start.
`watch_for` is `watch_all` of one; `cli.observe` gives `seq` 1 to any graph that came, 0 when none came. `scan.probe`
reads its observers itself (R1021).

### Follow (R715)

`Follower(observer, throttle=0.25)`, a context manager for `roslurk watch` and `wait`: enter starts the observer, exit
stops it, also on error, Ctrl-C or a failed start. The observer's thread only queues raw graphs. `next(timeout)` returns
the next changed snapshot, or None after `timeout` (None waits forever in 1 s steps so Ctrl-C works; an open throttle
window survives the timeout). At most one snapshot per `throttle`, from the window's newest graph, numbered by one
`SnapshotFeed`. `snapshot` is the last one returned, at first the empty graph.

### Changes (R711 to R714, R716)

`changes.py` (imports `model` and `query` only) says what differs between two snapshots (ADR-083, ADR-084). A fact is an
entry (node, topic, service, action) or a link (one node's tie to one, in one role); it has a key of names only and a
value, a tuple of texts.

`Change(op, kind, name, role, node, before, after)` and the property `key`: `op` in `OPS` (`added`, `removed`,
`changed`); `kind` in `KINDS` (`node`, `topic`, `service`, `action`); `name`; `role` None for an entry, else in `ROLES`
(`publisher`, `subscriber`, `server`, `client`); `node` the link's node id, None for an entry or unclaimed endpoints;
`before` and `after`, the values, empty when added or removed.

| Fact | Value |
|---|---|
| node | its participant ids, sorted; empty when `processes` is false |
| topic, service, action | its types, sorted |
| publisher or subscriber link (one per node, topic and role; one with `node` None for unclaimed endpoints) | `TYPE RELIABILITY DURABILITY` per endpoint, sorted |
| server or client link | empty |

`key` is `KIND:NAME` or `KIND:NAME:ROLE:NODE`: `topic:/plain_topic:publisher:`. A participant is not a fact: its id is
new at every start, and a node restarted at once never leaves the snapshot, so a restart is a `changed` node.

`diff(old, new, processes=True)` gives `added` (value in `after`), `removed` (`before`), `changed`, sorted by `KINDS`,
name, role (entry first, then `ROLES`), node (None first). Equal snapshots give `()`. With `processes` false no node is
`changed`. `listed(changes, show_hidden=False, pattern=None)` drops changes on infrastructure names or nodes
(`query.is_infrastructure`) unless `show_hidden`, and keeps only a `name` or `node` the pattern matches
(`query.name_matches`). `folded(changes)` gives what a text leaves out: links of an added or removed node; added or
removed topic, service or action entries; `changed` publisher or subscriber links of a `changed` node whose distinct
QoS texts match and only the count differs (ADR-092). A `changed` entry is never folded.

**`changes` message**, `changes_json(changes, old, new, time=None, hidden=0)`; `roslurk diff --json` prints one,
`watch --json` one per line:

| Key | Rule |
|---|---|
| `source`, `seq` | The new snapshot's |
| `time` | When it was seen, s since 1970 UTC, 3 decimals; null for two files |
| `counts` | `added`, `removed`, `changed`, in that order |
| `hidden` | Changes the infrastructure rule left out |
| `participants` | Participants a node change names, from either snapshot, sorted by id (`named_participants`) |
| `changes` | In `diff` order: the seven fields, tuples as arrays, then `key` |

### History and recordings (R802 to R806)

The page side is R807 to R822 in [SPEC-web.md](SPEC-web.md).

`History(max_count=1000, max_bytes=128 MiB)` (ADR-088): `add(snapshot, text, time) -> Entry | None` stores
`Entry(seq, time, packed, changes, participants)`: the wire text packed with zlib level 1, the `diff` against the
previous add (processes true, nothing hidden; empty for the first) and the participants it names. It keeps only the
newest snapshot unpacked. It then drops the oldest while over `max_count` entries or `max_bytes` packed bytes, never
the newest; `max_count` 0 keeps nothing and returns None. `text(seq)` unpacks a kept entry, else None. `entries` is
oldest first. A 300-node snapshot packs to about 65 kB.

`history_json(history, source)` writes `source`, `limit` (`max_count`) and `entries`, each with `seq`, `time`,
`counts`, `participants`, `changes` by the `changes` rules; the first entry's `changes` is empty.
`entry_json(entry, source)` writes one entry as a `changes` message, `hidden` 0.

A recording (ADR-087) is plain text, one JSON line each, full snapshots: line 1 `recording` with `source`, `address`
(full form or null), `started`; then one `frame` per change with `time` and `snapshot` (the wire text in place, by
`frame_json(text, time)`). `recording_json(source, address, started)` writes line 1. `read_recording(path)` gives
`(time, Snapshot)` pairs, skips a cut-off last line, and raises `ValueError` naming the line for any other bad line or a
first line that is not `recording`. Times are s since 1970 UTC, 3 decimals.

### Scenario files (R7, R309, R1070)

```json
{ "host": "demo-host", "loop_seconds": 6, "frames": [ { "at": 0, "nodes": [
  { "name": "/demo/talker", "pid": 1001, "process": "talker", "subs": {},
    "pubs": { "/chatter": "std_msgs/msg/String", "/scan": { "type": "sensor_msgs/msg/LaserScan", "reliability": "best_effort" } } } ] } ] }
```

- `at`: s since the fake observer started; frames sorted; each lists every node alive. `loop_seconds`: number or null
  (R15).
- A `pubs`/`subs` key is a ROS topic (`rt` + name); a value is a type, written with `names.dds_type`, or an object
  with `type`, `reliability` (`reliable`), `durability` (`volatile`). Topics only: no services or actions.
- One participant and claim per node; namespace = name up to its last `/`. Optional (fixtures keep their bytes):
  `host` (`__Hostname`, default `fake-host`); `pid` (nodes of one frame with one `pid` share a participant, `__Pid`
  `pid`, counter over its nodes in frame order); `process` (its `__ProcessName`, from the first node; default the node
  name without namespace). The bundled demos use them (R1074 in [SPEC-cli.md](SPEC-cli.md)).

| Synthetic identity | Rule |
|---|---|
| node index `i` | position in the sorted list of every node name in the file |
| participant GUID | `010f0000` + `i` (8 hex) + `00000000000001c1`; with `pid`, `010f0001` + `pid` (8 hex) + the same |
| endpoint GUID | first 24 hex of the participant + counter (6 hex, from 1, `pubs` then `subs`, each by topic) + `03` pub, `04` sub |
| properties | `__Hostname` `host`, `__Pid` `1000 + i`, `__ProcessName` the bare node name |

Every fake GUID starts `010f`, so it reads as `Fast DDS`.

**`taps`** (R309, read by the fake observer, R305; `frames` ignores it): per topic, `hz` (above 0); `files` (sample
files relative to the scenario), else `size` zero bytes; `split` (with `files`, samples of that many bytes back to
back); `type_hash` (default null); `matched` (default 1); `writers` (node names, each publishing the topic in the
frames; sample `i` comes from `writers[i % n]`, R1245 of [SPEC-observer.md](SPEC-observer.md); default empty);
`until` (per writer node, the s after the tap opens past which that writer's samples never come; default empty).
`taps()` returns `TapScript(hz, samples, type_hash, matched, writers, until)`.

**`programs`** (R927; `FakeObserver.read(pid)`, `frames` ignores it): per decimal PID, `exe` (null), `argv` (empty),
`comm` (null).

`scenario_inspect.json`: 8 nodes; taps on `/chatter`, `/joint_states`, `/goal_pose` (CDR files, Jazzy RIHS01 hashes),
`/camera/image_raw` (921 652 zero bytes), `/lowstate` (`RIHS01_` + 64 zeros, no definition holds it) and `/typed`
(`matched` 0); programs for the talker, the Python listener and `/robot/viz`, whose `bash` PID R925 drops.

`scenario_tf.json`, written with its samples under `tests/fixtures/tf/` by `python -m tools.tf_scenario`, holds the TF
of two systems, with one fault of each `tf-` check (R1251 to R1254 of [SPEC-doctor.md](SPEC-doctor.md)). Tree `/` is
the `amr` system: 12 frames, 11 transforms, 4 writers, 8 nodes reading `/tf`; `odom → base_footprint` comes from
`/ekf_filter_node` at 30 Hz and `/diff_drive_controller` at 50 Hz, and `map → odom` from `/amcl` at 20 Hz stops 1 s
after the tap opens. Tree `/cell` is the `cell` system under namespace `/cell`, 4 nodes reading `/cell/tf`: the
camera's 5 frames are a second root, and `gripper_base` is the child of `tool0` (`/cell/robot_state_publisher`) and of
`flange` (`/cell/static_transform_publisher_7c1e`). `jazzy_tf.cdr` and `jazzy_tf_static.cdr` there are samples a
Jazzy `ros2 topic pub` and `robot_state_publisher` wrote on the bench. The generator then writes what the page tests
read: `tf/snapshot_tf.json`, the scenario's snapshot, and `tf/tf_amr.json` and `tf/tf_cell.json`, each system's `tf`
message after 2.5 s of the fake observer at a fixed wall clock.

### Fixtures (R8)

One generator writes them; Python and web tests read the same files (ADR-025). `scenario_small.json` is hand-written
(5 nodes at 0 s; at 3 s `/demo/late_node` joins, reading `/chatter`; `loop_seconds` 6) and never rewritten.
`snapshot_small.json` and `snapshot_300.json` are `to_wire` of the first frame, `seq` 1, source `("fake", None)`,
`"local":null`, plus a newline. `scenario_300.json` is `generate_scenario()` as `json.dumps(obj, indent=1)` plus a
newline. Fixtures hold no real host, user or PID.

`generate_scenario` is seeded by `random.Random(seed)`: one frame at 0 s, `loop_seconds` null. Node `j` is `node_<j>`
in namespace `j % 25`; namespace `k` is `/<top[k % 6]>/unit<k // 6>` over `TOP_NAMESPACES` (`perception`,
`navigation`, `manipulation`, `base`, `simulation`, `diagnostics`). Topic `t` is `/topic_<t>`, one publisher, a type
from `std_msgs/msg/String`, `sensor_msgs/msg/Image`, `sensor_msgs/msg/PointCloud2`, `geometry_msgs/msg/Twist`,
`nav_msgs/msg/Odometry`; 0, 1, 2 to 4 or 15 to 40 subscribers (about 8, 70, 20, 2%), drawn from the publisher's
namespace (0.75), its top namespace (0.15) or anywhere. Exact draws are free; determinism is not.

### Import boundaries

`names`, `model`, `assemble`, `scenario`: standard library and each other. `feed`: also `changes`, `programs`, `stale`
(which import the standard library, `model`, `labels`), and `observer` for types only. `changes`: `model`, `query`
(which imports `model`, `labels`). None imports `cyclonedds`, `aiohttp`, `rclpy` or a ROS Python package.

## Code Style

Beyond [../CONSTRAINTS.md](../CONSTRAINTS.md): frozen dataclasses, tuples or frozensets, never lists; `assemble`,
`to_wire`, `from_wire`, `frames` and the name functions are pure; lists are sorted where built; a wire text change
regenerates the fixtures in the same change.

## Testing Strategy

Fast tests use hand-built graphs, the fixtures, temporary files and a `ManualObserver`: no network, no sleep over 0.1
s. F11 regenerates the fixtures in a temporary folder. C703 and C801 time a mean of 10 in process. S6 runs
`action_tutorials_cpp/fibonacci_action_server` on Cyclone, domain 73; slow tests use domains 71 to 73, never 0. A
fixture change can break the web tests.

## Boundaries

- **Ask first:** a version in `SCHEMAS`, or a field, key, order or sort rule of the wire schema; the assembly, name or
  synthetic identity rules; any edit of `scenario_small.json`.
- **Never:** `rclpy`, ROS Python packages, `cyclonedds` or `aiohttp` here; a real host, user or PID in a fixture.

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R1 | `names` classifies DDS topic names by the name table | F1 |
| R2 | `names` turns DDS type names into ROS type names by the type rule | F2 |
| R3 | `assemble` fills each `Participant` by the participant rule | F3, F130 |
| R1003 | A `fastdds.physical_data.host` equal to this host's `/etc/machine-id` gives this host's name; any other text stays, also when the file is unreadable | F1001, S1001 |
| R1118 | `assemble.participant` takes `roslurk.vendor` when present, else the GUID table | F1118 |
| R1119 | A Zenoh observer of domain D gives `source` `{"transport":"zenoh","domain":D}`; `from_wire` reads it back equal | F1119 |
| R4 | `assemble` builds `nodes` and `topics` by assembly rules 1 to 4 | F4, F5, F6 |
| R5 | `assemble` builds `services` and `actions` by assembly rules 5 and 6 | F7, F8, S6 |
| R6 | `to_wire` gives equal text for equal snapshots | F9 |
| R7 | `load_scenario` gives `(at, RawGraph)` per frame by the scenario rules | F10 |
| R8 | `pixi run goldens` writes the three generated fixtures, equal to the committed ones, and never rewrites `scenario_small.json` | F11 |
| R44 | This page names every field `to_wire` writes, and `type` and `schema` | F22 |
| R103 | `to_wire(from_wire(text))` equals the text minus its newline; a bad text raises `ValueError` naming the fault, and no other exception | F104, F105 |
| R921 | `to_wire` writes schema 2 with `local` after `actions`, null or a Local with programs sorted by `participant` | F921, F22 |
| R922 | `from_wire` reads schema 1 (`local` None) and 2 (`local` required); any other raises `schema is N; roslurk reads schema 1, 2` | F922, F105 |
| R306 | `read_page_message` returns `Inspect`, `Watch` or `Define` for a valid text, else None, never raising | F304 |
| R307 | `rates_json`, `definitions_json` write the tables' JSON in key order; `sample_frame` writes length, header, untouched bytes | F305 |
| R1209 | `sample_frame` writes schema 2 with `sent` and `seen`; the page reads schema 1, with no times, and 2 | F1204, W1207, F801 |
| R1247 | `tf.decode` reads little- and big-endian `TFMessage` CDR and returns None, never raising, for each bad input of TF messages | F1244, F1245 |
| R1248 | `FrameTree.fold` keys transforms by tree, parent and child, names a sample with no writer by its topic's only writer, counts `undecoded` and `refused`, and `clear` empties it | F1246, C1115 |
| R1249 | `tf_json` writes the `tf` message in key order, with `age`, `delay`, the writers' rates and the findings | F1247, F801 |
| R1250 | `read_page_message` returns `TfView` for a valid `tf_view` and None for an `open` that is not a boolean | F1248 |
| R1144 | `read_page_message` returns `Call` for a valid `call` and None for each bad field of Design; `reply_frame` writes length, `ReplyHeader` in key order, untouched bytes | F1144, F801 |
| R308 | This page names every message dataclass field | F306 |
| R408 | `start_json` writes the `start` JSON in key order | F409 |
| R409 | `refused_json` writes the `refused` JSON in key order, `address` cut to 200 | F409 |
| R309 | `taps` reads the `taps` section; `frames` ignores it | F307 |
| R1070 | `frames` applies `host`, `pid`, `process` and endpoint QoS; `taps` cuts `split` files; a scenario without them loads as before | F1070, F10, F11, F307 |
| R606 | `push` returns the next-`seq` snapshot when content differs, else None; `watch_all` runs, stops and returns each last graph or None | F604, F605 |
| R923 | With `processes`, every feed snapshot, the start one included, gets `local` before the compare; without, None | F923, F604 |
| R711 | Each fact has a names-only key and a value by the facts table | F711 |
| R712 | `diff` gives one change per differing fact in the stated order, no `changed` node without `processes`; 300 nodes, one apart, under 50 ms | F712, C703 |
| R713 | `listed` hides infrastructure unless `show_hidden` and applies the pattern; `folded` by the fold rules | F713 |
| R714 | `changes_json` writes the `changes` message in key order | F714 |
| R715 | `Follower.next` returns the next changed snapshot, at most one per `throttle`, or None at `timeout`; exit stops the observer | F715 |
| R716 | This page names every `Change` field and `changes` key | F716 |
| R801 | `message` writes `SCHEMAS[type]`; readers take `READS[type]` only | F801 |
| R802 | `History.add` keeps packed text, `seq`, time and changes, then trims to `max_count` and `max_bytes`; a 300-node add under 20 ms | F802, C801 |
| R803 | `History.text(seq)` returns the kept text byte for byte, else None | F803 |
| R804 | `history_json` writes `history`, entries oldest first | F804 |
| R805 | `recording_json` and `frame_json` write the two lines; a frame holds the wire text unchanged | F805 |
| R806 | `read_recording` gives pairs in order, skips a cut-off last line, else raises `ValueError` with the line number | F806 |

Other tests: F921 to F931 in `tests/test_programs.py` (`/proc` reads and the CLI and hub rows of other specs);
`test_dds_type_inverts_ros_type`, `test_pid_not_a_number_is_null`, `test_empty_graph_snapshot` (no id).

## Out of Scope (Deferred)

Deltas or base-plus-changes instead of full snapshots (ADR-008, ADR-088); history depth; telling duplicate nodes apart
(ADR-009); change records for `doctor` findings; a time inside the snapshot (ADR-089); diagnostics (`roslurk doctor`);
services and actions in scenarios.

## Open Questions

- Should `from_wire` be stricter (non-integer `seq`, `schema` `true`, unknown keys, element types) and turn
  `RecursionError` into `ValueError`? Owner call; untested.
- `assemble.participant` is public but has no docstring.
- S6 fails often: it stops at the first graph naming the action, which may lack the server claim or the feedback type.
  Proposed: wait for the name, one server and a type. Owner call.
- Should `rates` carry the rate of a topic no page named?
- A 300-node recording grows about 734 kB per change (2.6 GB per hour at one change a second); gzip cuts it to about
  9%. Not packed today.
