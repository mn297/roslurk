# Spike results

Both spikes ran on 2026-11-19 on one machine. Spike 1 (discovery without rclpy) passed. Spike 2 (layout) passed for
the engine and left readability open.

The code and full output are on the branch `spike/discovery-and-layout`, in `spikes/discovery/RESULT.md` and
`spikes/layout/RESULT.md`. That code is throwaway and is not part of the product
([ADR-004](../decisions/ADR-004-fresh-code.md)).

## Spike 1: discovery without rclpy. Pass.

- A passive listener on the 233 discovery ports found every active domain. It sent nothing and joined nothing.
- A plain Cyclone DDS participant read a Fast DDS node and a Cyclone node on one domain, with node names, topics, types
  and QoS. The output matched the `ros2` CLI.
- A plain Zenoh client read the rmw_zenoh graph of a domain in under 10 ms.
- The observer did not appear in `ros2 node list`.
- Fast DDS participants were heard within 1.2 s, a Cyclone participant after 7.8 s. A complete scan needs about 10 s.
- The DDS graph stopped changing 3.0 s after the observer started.

What it changes:

- Both DDS vendors send process name or PID and host in their first announcement. The scan screen can show them, and
  no per-host agent is needed for that.
- History depth is not sent by Fast DDS. Show it as unknown for DDS endpoints.
- A service is two DDS topics and one Zenoh entry. The data model needs one service object that both observers fill.
- In localhost-only mode the passive scan and a default observer see nothing. An observer with multicast off and a
  `localhost` peer sees the graph again. The scan needs this active fallback for the local host
  ([ADR-013](../decisions/ADR-013-loopback-systems.md), [ADR-036](../decisions/ADR-036-scan-probes-local-domains.md)).

Not tested: a second host, Discovery Server, shared-memory-only transport, DDS security, Fast DDS 3.x, actions,
composable containers.

Decisions that rest on spike 1: [ADR-006](../decisions/ADR-006-native-observers.md) (native observers, no rclpy) and
[ADR-039](../decisions/ADR-039-scan-uses-stdlib-sockets.md) (the scan listener).

## Spike 2: layout. Pass for the engine, open for readability.

On a synthetic graph of 300 nodes and 1000 topics:

| ELK mode | Layout time | Nodes that jump when one is added | Canvas width |
|---|---|---|---|
| One pass over all groups | 2637 ms | 100% | 59728 px |
| Each group on its own, with model order | 265 ms | 3.3% | 6718 px |

- Pan and zoom held 60 frames per second with 300 nodes and 1775 edges, in headless Chrome.
- One-pass layout with model order crashed inside elkjs 0.12.1 on every run.
- The drawing is a hairball as it stands. Edges cross everything. This is the main UI work ahead.
- Merging all topics between two collapsed groups into one line cut the 25-namespace view from 631 edges to 233. The
  boxes became readable. The edges stayed dense.

Decisions that rest on spike 2: [ADR-015](../decisions/ADR-015-elk-and-react-flow.md) (ELK.js and React Flow) and
[ADR-016](../decisions/ADR-016-per-group-layout.md) (per-group layout with model order).

Open after the spike, for the browser specs. Where each one went is in brackets.

- Start collapsed and open groups on demand. (`clickable-graph`:
  [ADR-018](../decisions/ADR-018-readability-in-first-browser-slices.md).)
- One line per pair of collapsed groups, with a count. (`skeleton`:
  [ADR-019](../decisions/ADR-019-bundle-collapsed-ends.md).)
- A focus mode that fades everything not linked to the selected element. (`clickable-graph`:
  [ADR-018](../decisions/ADR-018-readability-in-first-browser-slices.md).)
- A drawing for hub topics with many subscribers. (`inspect` decision:
  [ADR-020](../decisions/ADR-020-topic-drawing.md).)
- The synthetic graph may be denser than a real robot. Test on a real graph early. (`clickable-graph` check H3.)

## Spike 3: tiles with a packer and a router. Pass for the router, open for stability.

Ran on 2026-11-22 for `readable-graph` step 5. The code, the SVGs and the full result are on the branch
`spike/tiles`, in `spikes/tiles/RESULT.md`. The summary and the table are in
[readable-graph.md](readable-graph.md) ("Tile spike").

- Tiles packed by ELK `rectpacking` raised the live system's fitted text from 9.6 to 10.7 px.
- A channel router of our own routed 1338 lines around 300 tiles in 27 ms, with no line over a card.
- `libavoid-js` (LGPL-2.1-or-later) took 10.6 s at 300 lines and gave no result at 600 lines in 15 minutes.
- One added node moved 27.7% of the cards on C204's setup: the packing reflows its rows.

Decisions that rest on spike 3: [ADR-049](../decisions/ADR-049-tile-layout.md) (tiles as a setting, our own router)
and [ADR-050](../decisions/ADR-050-names-between-tiles-cover-nothing.md) (names between tiles cover nothing).

## Spike 4: inspect. Pass for subscribe, decode and rates; the design waits for the owner.

Ran on 2026-11-22 on test domain 71, before the `inspect` spec. The code and the full result are in
`spikes/inspect/RESULT.md` on the branch `spike/inspect`.

- A plain Cyclone participant received raw message bytes from Fast DDS and Cyclone writers at their full rates, with
  no ROS install and no node. `ros2 topic info -v` lists it as a best-effort subscription of
  `_CREATED_BY_BARE_DDS_APP_`.
- `@foxglove/rosmsg2-serialization` (MIT) decoded every saved sample exactly, at 0.5 to 0.8 µs per message in Node;
  the parser and reader add 20 KB gzipped to a page.
- No ROS writer announces an XTypes type, so the definitions come from roslurk's side: a ROS install's `.msg` files,
  or `@foxglove/rosmsg-msgs-common` (151 Jazzy types). Each writer announces its RIHS01 type hash, which can check them.
- Counting rates took 0.6% of one core at 1000 msg/s and 6.0% at 20 000 msg/s.

## Spike 5: networks. One config per domain per process; a Discovery Server system is not readable.

Ran on 2026-11-22, before the `networks` spec, on one machine. Two short checks, no branch: the scripts were
throwaway.

- **Cyclone configs.** In one process, `Domain(80, lo config)` and then `Domain(80, eno1 config)` at the same time:
  the second raised `DDS_RETCODE_PRECONDITION_NOT_MET`. After the first `Domain` and its participant were deleted,
  `Domain(80, eno1 config)` worked. `Domain(81, lo config)` beside `Domain(80, eno1 config)` worked. So one process
  holds one config per domain ID at a time, and a domain can change its config once it is closed.
- **Fast DDS Discovery Server.** `fastdds discovery -i 0 -l 127.0.0.1 -p 11811` (Fast DDS of ROS 2 Jazzy, tool
  version 1.0.1), and a Fast DDS talker and listener on domain 74 with `ROS_DISCOVERY_SERVER=127.0.0.1:11811`. The
  listener heard the talker. Then:

| What roslurk tried | What it read |
|---|---|
| `roslurk scan --seconds 6 --json` (listen and probe) | no tranche for domain 74; `probed` held 74 |
| `DdsObserver(74, interface_config(["lo"]))`, 6 s | nothing |
| the same, plus a peer `127.0.0.1:11811`, 8 s | nothing |
| `ss -H -ulnp` | the server process, named `fast-discovery-` (Linux cuts a process name to 15 characters), on UDP 11811, 7411 and ephemeral ports; the talker and listener on the port pairs of domain 74 (25910 and 25911, 25912 and 25913) |

So the socket table finds both the server and the domain of its clients, but a plain Cyclone participant reads
nothing of them: the clients do not answer a probe, and the server does not answer a participant that is not its
client. Reading such a system needs a Fast DDS participant in super-client mode.

Decisions that rest on spike 5: [ADR-059](../decisions/ADR-059-address-in-the-url.md) (one observer per address, one
config per domain) and [ADR-062](../decisions/ADR-062-discovery-server-named-not-read.md) (name the server, do not
read it).

## Spike 6: doctor. The snapshot shows three pair faults that never deliver; dead ends flood.

Ran on 2026-11-23, before the `doctor` spec, on one machine with ROS 2 Jazzy from the `bench` environment. The
scripts were throwaway and live on no branch. Every writer and reader ran on test domain 71. The live counts are
read-only snapshots of the owner's z1 sim on domain 0: one `roslurk dump` and one participant with the builtin readers
only, as `dump` joins. Nothing subscribed to, published on or started a node on domain 0 or 77.

**Which pairs never deliver.** One `ros2 topic pub -r 5` writer and one `ros2 topic echo --no-daemon` reader per
case, each case on its own topic, every case at once per vendor mix, for 8 s. Both sides set reliability and
durability, since `pub` otherwise picks a profile that fits the endpoints it finds. Messages received:

| Case (writer to reader) | Fast to Fast | Fast to Cyclone | Cyclone to Fast | Cyclone to Cyclone | ROS warning on the reader |
|---|---|---|---|---|---|
| best_effort to reliable | 0 | 0 | 0 | 0 | `RELIABILITY` |
| reliable to best_effort | 58 | 59 | 58 | 59 | none |
| reliable to reliable | 59 | 59 | 58 | 59 | none |
| volatile to transient_local | 0 | 0 | 0 | 0 | `DURABILITY` |
| transient_local to volatile | 58 | 59 | 59 | 59 | none |
| transient_local to transient_local | 59 | 59 | 59 | 59 | none |
| liveliness automatic to manual_by_topic | 0 | 0 | 0 | 0 | `LIVELINESS` |
| lease 10 s to a reader asking 1 s | 0 | 0 | 0 | 0 | `LIVELINESS` |
| `std_msgs/msg/String` to a reader of `std_msgs/msg/Int32` | 0 | 0 | 0 | 0 | none: the reader's log is empty |

The reader's warning, Cyclone writer to Fast DDS reader:

```text
[WARN] [1795456416.847041854] [_ros2cli_462747]: New publisher discovered on topic '/spike_rel_be_to_rel', offering incompatible QoS. No messages will be received from it. Last incompatible policy: RELIABILITY
[WARN] [1795456416.882814174] [_ros2cli_462753]: New publisher discovered on topic '/spike_dur_vol_to_tl', offering incompatible QoS. No messages will be received from it. Last incompatible policy: DURABILITY
```

A second batch used an rclpy writer at 50 Hz and an rclpy reader, 9 s per pair. A deadline of 100 ms offered to a
reader that asks 50 ms delivered 0 messages on all four mixes, with `Last incompatible policy: DEADLINE`. A deadline
of 50 ms to a reader asking 100 ms delivered 400 to 451. A lifespan of 1 s to a default reader delivered 430 to 451:
lifespan never blocks a pair.

**What the snapshot shows.** During each batch `roslurk dump --on 71` saved a snapshot, and one rule script ran on it.
In each of the four snapshots it flagged exactly the best_effort-to-reliable topic, the volatile-to-transient_local
topic and the topic with two types, and no other pair. Fast DDS to Fast DDS:

```text
fast_to_fast.snapshot.json: 18 participants, 18 nodes, 11 topics
qos_reliability            1
    /spike_rel_be_to_rel: /_ros2cli_458992 (?) best_effort -> /_ros2cli_458993 (?) reliable
qos_durability             1
    /spike_dur_vol_to_tl: /_ros2cli_458998 (?) volatile -> /_ros2cli_458999 (?) transient_local
two_types                  1
    /spike_type_string_to_int32: ['std_msgs/msg/Int32', 'std_msgs/msg/String']
```

The two liveliness pairs and the deadline pair stay invisible: the snapshot holds no liveliness, lease or deadline
(schema 1). Discovery does carry them. A probe with the two builtin endpoint readers read, for each spike endpoint of
both vendors, `Policy.Deadline`, `Policy.Liveliness.<kind>(lease_duration=...)`, `Policy.Lifespan` and
`Policy.Ownership`, for example `Policy.Deadline(deadline=100000000)` and
`Policy.Liveliness.ManualByTopic(lease_duration=3000000000)`.

**What is normal.** One batch on domain 71: a ros2 daemon, a Fast DDS and a Cyclone `talker` with one name, a
Cyclone `listener`, a plain Cyclone writer (`tests/slow/writers.py`) and a second `roslurk serve` that holds one tap
on `/chatter`:

```text
normal.snapshot.json: 6 participants, 3 nodes, 4 topics
duplicate_node             1
    /talker: 2 participants
unclaimed                  2
    /chatter: python3.12[492504] std_msgs/msg/String
    /plain_topic: python[492308] std_msgs/msg/String
```

- The two endpoints that no node claims are the plain DDS writer and the other `serve`'s tap. The daemon's endpoints
  and every `ros2` command's endpoints are claimed, by nodes whose names start with `_`. roslurk never sees its own
  endpoints: its observer drops its own participant (`dds_observer.py`, `_read_graph`).
- A duplicate name after a restart: a Fast DDS and a Cyclone talker were killed with `kill -9` and restarted at once
  under the same names. An observer that ran through the restart listed each name with two participants until the
  dead one's lease ended: from t=10 s to t=18 s for Cyclone, to t=29 s for Fast DDS. A fresh `roslurk dump` after the
  restart listed no duplicate at t=3, 12 and 25 s: a new participant never hears the dead one.

**Live counts.** z1 on domain 0, 2026-11-23, two snapshots: 24 nodes and 48 topics, then 26 nodes and 59 topics after
the owner started `/b2_viser_remote` and `/z1_robotiq`. User topics are the topics the infrastructure rule does not
hide.

| Rule | z1, first | z1, second | 300-node fixture |
|---|---|---|---|
| best_effort writer and reliable reader | 0 | 0 | 0 |
| writer durability below a reader's | 0 | 0 | 0 |
| two types on one topic | 0 | 0 | 0 |
| one node name, two participants | 0 | 0 | 0 |
| endpoint no node claims | 0 | 0 | 0 |
| user topic with writers and no reader | 23 | 23 | 74 |
| user topic with readers and no writer | 9 | 18 | 0 |
| two names one edit apart | 0 | 0 | 15111 |
| the same, one name only written and the other only read | 0 | 0 | 0 |
| two names with the same last part | 13 | 14 | 0 |
| the same, one name only written and the other only read | 0 | 0 | 0 |
| a node whose every user topic it reads has no writer | 5 | 6 | 0 |
| endpoints with a deadline, liveliness or ownership that is not the default | 0 of 157 | not read | not in a fixture |

- The dead ends are normal for z1: state and diagnostic topics no one reads, and command inputs no one writes yet.
  The 9 new no-writer topics of the second snapshot are b2 topics that `/b2_viser_remote` reads while b2 is off.
- Every topic of the 300-node fixture is `/topic_N`, so most names are one edit from another.
- A node whose every read topic has no writer was a candidate rule. Its 5 hits on z1 are controllers and markers that
  wait for a command, and it missed `/b2_viser_remote`, which also reads 6 topics z1 writes.
- A silent topic (writers, 0 msg/s) needs a tap, and the spike opened none on domain 0. 11 of z1's 39 written topics
  have only transient_local writers, which publish once and would read silent.
- The untracked `dds.json` in the repository root is a raw discovery dump of 2026-11-19 on domain 77. Its 48 topics
  carry z1's names, so it is the same stack, not a second system: no blocked pair and no endpoint with a non-default
  deadline, liveliness or ownership among its 159 endpoints. The b2 sim did not run during the spike, and the owner
  chose to go on without it.

Not tested: transient and persistent durability (`ros2 topic pub` offers neither), ownership, a second host, Fast DDS
3.x, a Discovery Server system.

Decisions that rest on spike 6: [ADR-070](../decisions/ADR-070-doctor-checks-and-severities.md) (the checks and
their severities) and [ADR-074](../decisions/ADR-074-no-more-qos-policies-yet.md) (no more QoS policies yet).

## Spike 7: trace and timeline. A restart never shows as "gone, then back"; a packed ring is cheap.

Ran on 2026-11-29, before the `trace` and `timeline` specs, on one machine with ROS 2 Jazzy from the `bench`
environment. The code and the full output are in `spikes/trace/` on the branch `spike/trace`. Every node ran on test
domains 71 to 73. Nothing joined domain 0 or 77.

**What an observer sees when a node starts, stops and restarts.** One `demo_nodes_cpp talker` under test and one
`listener` of the other vendor, per domain. roslurk's own `DdsObserver` watched, and a script printed each raw graph
change as added and removed facts. Times count from the signal. The observer polls every 200 ms, so each time is up
to 0.2 s late.

| Event | Fast DDS node | Cyclone DDS node |
|---|---|---|
| First start | 0.06 s: the participant and its endpoints, with no node. 3.09 s: the node name | 0.06 s: all at once |
| A later start | 0.21 s and 0.23 s: all at once | 0.02 s and 0.20 s: all at once |
| Clean exit (SIGINT) | 0.15 s: all gone, one change | 0.15 s: the node and its endpoints. 0.35 s: the participant |
| `kill -9` | 20.13 s: all gone, one change | 10.02 s: all gone, one change |
| `kill -9`, then a start at once under the same name | 0.12 s: the node has 2 participants. 20.03 s: it has 1 | 0.09 s: 2 participants. 10.04 s: 1 |
| Clean exit, then a start at once | 0.17 s: one change. The participant is another one; the node never leaves | 0.10 s: the node is gone. 0.30 s: it is back |
| Freeze (SIGSTOP) | 19.60 s: all gone | 8.30 s: all gone |
| Resume (SIGCONT) | 0.10 s: the node and the participant. 0.30 s: its endpoints | 0.09 s: all at once |

The `kill -9` with a restart, Fast DDS, as the script printed it (infrastructure lines cut):

```text
## 4. kill -9, then a restart at once under the same name  (2 raw graph changes in 32 s)
  +  0.12 s  nodes=2 participants=3
      + participant 010fe55b..0000 pid 1385413
      ~ node /spike_fast: ('010fe55b..0000',) -> ('010fe55b..0000', '010fe55b..0000')
  + 20.03 s  nodes=2 participants=2
      - participant 010fe55b..0000 pid 1385118
      ~ node /spike_fast: ('010fe55b..0000', '010fe55b..0000') -> ('010fe55b..0000',)
```

- With the node's full name as its id ([ADR-009](../decisions/ADR-009-node-id-is-full-name.md)), a crash with a restart
  gives no "gone" and no "back". Only the node's participants change. A clean Fast DDS restart inside one poll shows
  the same way. So a change event that knows only node ids misses every restart.
- A node that dies hard leaves late: 20.1 s for Fast DDS (C1 measured the same), 10.0 s for Cyclone. Cyclone's time
  varies: 6.2 s in [ADR-010](../decisions/ADR-010-poll-alive-set.md), under 5.5 s in the PID run below. The time
  roslurk sees is not the time of death.
- A frozen process reads the same as a dead one, and comes back in 0.1 s.
- A Fast DDS node's endpoints had no node for 3 s after the first start of the run. A change event per endpoint
  would print them twice: once with no node, once with the node.
- One start, exit or kill gave 1 to 3 raw graph changes.

**A dead local process shows in `/proc` at once.** A Fast DDS and a Cyclone talker on domain 73, both killed with
`kill -9`:

```text
0.5 s later, the snapshot still lists:
  Fast DDS     pid=1394061 process_name=None host is this host: True; /proc/PID exists: False
  Cyclone DDS  pid=1394062 process_name=talker host is this host: True; /proc/PID exists: False
5 s later, the snapshot still lists:
  Fast DDS     pid=1394061 process_name=None host is this host: True; /proc/PID exists: False
```

Both vendors announce the host name and the PID. So for a process on roslurk's own host, a missing `/proc/PID` marks
a node that is dead but still inside its lease. Not tested: a node in a container, whose PID is from another PID
namespace; a node on a second host.

**What a ring of 300-node snapshots costs.** `tests/fixtures/snapshot_300.json`: 300 nodes, 1000 topics, 2749
endpoints, no service.

| One snapshot kept as | Size | Time |
|---|---|---|
| Wire text | 734 057 bytes | `to_wire` 6.2 ms, `from_wire` 4.8 ms |
| Wire text packed with zlib level 1 | 64 819 bytes (8.8%) | pack 1.1 ms, unpack 0.4 ms |
| Wire text packed with zlib level 6 | 46 089 bytes (6.3%) | pack 3.5 ms |
| Python `Snapshot` objects, nothing shared | 1 950 844 bytes | |
| Parsed in V8 (Node 22, as Chrome's engine) | 1 123 284 bytes | `JSON.parse` 1.3 ms |
| The changes of one killed node, as JSON | 517 bytes (0.07%) | the diff of two snapshots: 2.5 ms |

| Ring | Wire text | Packed, level 1 | Python objects | Parsed in the page |
|---|---|---|---|---|
| 240 snapshots (1 minute at 4 per second, the most ADR-008 allows) | 176 MB | 16 MB | 468 MB | 270 MB |
| 1000 snapshots | 734 MB | 65 MB | 1951 MB | 1123 MB |

One killed node of the 300 gave 9 changed facts: 1 participant, 1 node, 1 publisher and 6 subscribers. A snapshot
held 4349 facts.

**One hub flush today**, on `scenario_300.json`: `assemble` 5.1 ms, `to_wire` 6.8 ms (it runs twice), the doctor
message 10.4 ms; 29.2 ms in sum. The audit measured 25.7 ms at `74e1ca8`. A packed ring entry and one diff add
3.7 ms.

**Links and paths on the 300-node fixture.** A link is one publisher node, one topic and one subscriber node.

```text
tests/fixtures/snapshot_300.json: 300 nodes, 1000 topics, 0 services, 0 actions
  user topics: 1749 node-topic-node links, 1557 ordered node pairs; widest topic /topic_96 with 35
  nodes downstream of one node: 1 hop median 4 max 39; 2 hops median 14 max 170; all hops median 299 max 299
  longest shortest path: 12 hops
  /simulation/unit1/node_210 to /navigation/unit2/node_238: 12 hops, 9 shortest paths (17 ms for the all-pairs scan)
  simple paths (no node twice) between them: over 0 (5.0 s)
  nodes on a cycle: 288 of 300
```

- A breadth-first walk finds every shortest path in milliseconds. A search for every path with no node twice found
  none in 5 s.
- 288 of the 300 nodes sit on a cycle, and "everything downstream" of the median node is 299 nodes. The fixture is
  denser than the owner's z1 sim, so these counts read pessimistic ([../../tasks/plan.md](../../tasks/plan.md),
  Risks).
- The fixtures hold no infrastructure link. On the bench each ROS node writes and reads `/parameter_events` and
  writes `/rosout`: 2 nodes gave 2 writers and 2 readers of `/parameter_events`. So N nodes give N x N links through
  that one topic: 90 000 at 300 nodes (computed, not measured).

Not tested: a second host, a node in a container, Fast DDS 3.x, a real system's link counts (neither z1 nor b2 ran),
the ring's cost inside a running `serve`.
