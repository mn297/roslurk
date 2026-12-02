# Capability Map: roslurk — V1

roslurk shows the graph of a running ROS 2 system: its nodes, topics, services and actions, and who talks to whom.
It only listens. It adds no node, no topic and no subscription, so the system it watches does not change. The one
exception comes with `inspect`: `roslurk serve` subscribes, best effort and with no node, to the topics an open page
names, only while the page names them, inside a rate budget
([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)).

This page is the index of the specs. Each module has one spec in this folder, named by its module id.
The build order and the status of each slice are in [../tasks/plan.md](../tasks/plan.md). The next tasks are in
[../tasks/todo.md](../tasks/todo.md). The reasons behind each choice are in [../docs/decisions/](../docs/decisions/README.md).
The quality bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md).

## Product

- **Core job:** live debugging of one running system. What is alive, what talks to what, at what rate, what is silent.
- **Observe only:** no publish, no service call, no parameter set ([ADR-001](../docs/decisions/ADR-001-observe-only.md)).
  From `inspect`, `serve` subscribes to the topics a page names ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)).
- **Form:** a command line tool first. It prints the graph as text or JSON. The browser page is a second reader of the
  same snapshot ([ADR-002](../docs/decisions/ADR-002-cli-first.md)).
- **Scale target:** about 300 nodes and 1000 topics.
- **Audience:** a private repo now, open source later. Design for contributors and wide use.
- **Name:** `roslurk`, `roseye` until 2026-11-23 ([ADR-076](../docs/decisions/ADR-076-product-named-roslurk.md)).
  The repo folder is still `rosgraph-best`.
- **License:** Apache-2.0, proposed on 2026-11-30 and open for the owner
  ([ADR-100](../docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md)). The wheel also carries the page's npm
  packages and the message texts under their own licences; `THIRD_PARTY_NOTICES.md` names each.

## Terms

| Term | Meaning |
|---|---|
| raw graph | What one observer read at one moment: participants, endpoints and node claims |
| snapshot | The sorted, assembled graph that every reader gets. It is the product: the CLI prints it, the browser draws it |
| wire schema | The JSON form of a snapshot. It is the boundary between the backend and every reader |
| observer | The backend part that reads one transport's graph and hands raw graphs on |
| tranche | One transport, one domain ID and one set of network interfaces. `scan` prints one row per tranche |
| tap | One best-effort reader on one topic, on the observer's own participant, opened only while a page names the topic (`inspect`) |
| address | The text that names a tranche, for example `77`, `77:lo` or `dds:77:lo,eno1` |
| finding | One wiring fault that a `doctor` check found in a snapshot, with a severity: error, warning or info (`doctor`) |
| link | Two nodes joined by one topic, publisher to subscriber, or by one action, client to server (`trace`) |
| change | One fact of a snapshot that was added, removed or has another value against an older snapshot, keyed by names (`trace`) |
| history | The past snapshots that one hub of `serve` keeps, with their times and changes (`timeline`) |

## Modules

| Module id | Responsibility | Code | Depends on | Spec |
|---|---|---|---|---|
| `snapshot` | The data model, assembly of a raw graph into a snapshot, the wire schema and its messages, scenario files and fixtures | `names.py`, `model.py`, `assemble.py`, `feed.py` (`groundwork`), `scenario.py`, `messages.py` (`inspect`), `changes.py` (`trace`), `tests/fixtures/` and their writer `tools/write_fixtures.py` | none | [SPEC-snapshot.md](SPEC-snapshot.md) |
| `observer` | Reads one DDS domain as a read-only participant, or replays a scenario file, and hands raw graphs on; from `inspect`, taps the topics it is asked for; from `zenoh`, reads an rmw_zenoh domain through a client session of a router | `observer.py`, `dds_observer.py`, `fake_observer.py`, `rates.py` (`inspect`); `zenoh_observer.py` (`zenoh`); `sources.py`, `dds_taps.py`, `xtypes_msg.py` and `dds_config.py` (`groundwork`); `programs.py` (`release`): the program of a process on roslurk's host, read from `/proc` | `snapshot` | [SPEC-observer.md](SPEC-observer.md) |
| `scan` | Finds the DDS systems in reach and names each one with an address; from `networks`, one row per reach group, and names the local domains and Discovery Servers it cannot read | `scan.py`, `address.py`; `spdp.py` and `host.py` (`groundwork`) | `snapshot`, `observer` | [SPEC-scan.md](SPEC-scan.md) |
| `web` | Serves snapshots over HTTP and WebSocket, and draws them in a browser: view model, layout, interaction; from `inspect`, the panel, messages and rates; from `networks`, one hub per address and the systems list | `server.py`, `budget.py` and `definitions.py` (`inspect`), `stale.py` (`timeline`), `web/` | `snapshot`, `observer`, and `address` from `networks` | [SPEC-web.md](SPEC-web.md) |
| `doctor` | Checks one snapshot for wiring faults: QoS pairs that never match, two types on one topic, duplicate node names, unclaimed endpoints, near names, dead ends; each finding with a severity (`doctor`, specified 2026-11-23) | `doctor.py` | `snapshot`, `query.py` of `cli` for the infrastructure and name rules, and `labels.py` of `cli` for the words of a finding | [SPEC-doctor.md](SPEC-doctor.md) |
| `cli` | The `roslurk` command: addresses on every command, queries, text and JSON output, exit codes | `cli.py`, `query.py`, `labels.py`, `text.py`, `trace.py` (`trace`) | `snapshot`, `observer`, `scan`, `web` | [SPEC-cli.md](SPEC-cli.md) |

Build order: `snapshot` → `observer` → `scan`, `doctor` → `web` → `cli`. `doctor` reads two pure functions of
`query.py` and the label rules of `labels.py`, which import `model` only, so `web` loads no `cli` code beyond them.
`messages.py` writes every JSON document beside the snapshot, those of the command line too, so it also reads
`address.py`, `query.py` and `doctor.py`; it reads no `text.py`. From `trace`, `changes.py` reads the same two
functions of `query.py` as `doctor.py` does, and `messages.py` also reads `changes.py` and `trace.py`.

`cli` imports `server.py` only inside `roslurk serve`, so the other commands do not need `aiohttp`. Only `sources.py`
imports `dds_observer.py`, inside the call that opens an observer, so a command that reads a snapshot file does not
need `cyclonedds`. From `zenoh`, only `sources.py` and `scan.py` import `zenoh_observer.py`, each inside one call, and
only `zenoh_observer.py` imports `zenoh`.

## Data flow

```mermaid
flowchart LR
  ros["ROS 2 nodes on one DDS domain"]
  dds["observer: dds_observer.py"]
  zen["observer: zenoh_observer.py (zenoh slice)"]
  router["rmw_zenohd router"]
  fake["observer: fake_observer.py"]
  sources["observer: sources.py"]
  feed["snapshot: feed.py"]
  asm["snapshot: assemble.py, model.py"]
  scan["scan: scan.py"]
  query["cli: query.py, text.py"]
  srv["web: server.py"]
  page["web: browser page"]
  ros -->|"discovery traffic, read only"| dds
  ros -->|"multicast announcements, local socket table"| scan
  scan -->|"probe of local domains, dds:D:lo, and of the shell's domain on each physical interface (early-rows slice)"| sources
  srv -->|"each address a page names"| sources
  sources -->|"open_observer(address)"| dds
  ros -.->|"liveliness tokens, samples of tapped topics (zenoh slice)"| router
  router -.->|"tokens, admin record, samples, to a client session that declares nothing"| zen
  sources -.->|"open_observer of a zenoh: address"| zen
  scan -.->|"router_graphs, once per scan (zenoh slice)"| zen
  zen -.->|"raw graph on change"| feed
  srv -.->|"set_taps of a Zenoh hub"| zen
  dds -->|"raw graph on change"| feed
  fake -->|"raw graph per frame"| feed
  feed -->|"last raw graph (watch_for); each changed one, numbered (SnapshotFeed)"| asm
  asm -->|"snapshot"| query
  asm -->|"numbered snapshot, equal content dropped"| srv
  srv -->|"snapshot JSON over WebSocket"| page
  page -.->|"inspect, watch (inspect slice)"| srv
  srv -.->|"set_taps (inspect slice)"| dds
  ros -.->|"raw messages of tapped topics, best effort"| dds
  srv -.->|"rates, definitions, sample frames"| page
  page -.->|"/ws?on=ADDR, GET /api/scan (networks slice)"| srv
  srv -.->|"child process: roslurk scan --json --stream (networks slice; a line per result from early-rows)"| scan
  srv -.->|"start, scan message, refused (networks slice)"| page
  asm -.->|"snapshot (doctor slice)"| doc["doctor: doctor.py"]
  doc -.->|"findings"| query
  doc -.->|"doctor message after each snapshot"| srv
  asm -.->|"two snapshots (trace slice)"| chg["snapshot: changes.py"]
  chg -.->|"changes"| query
  asm -.->|"snapshot"| trc["cli: trace.py"]
  trc -.->|"links, walks, paths"| query
  query -->|"text or JSON"| out["stdout"]
  scan -->|"tranche list"| out
```

## Status

| Module | Built | Open |
|---|---|---|
| `snapshot` | Model, assembly, wire schema version 1, fixtures | none: R44 passes (F22, 2026-11-21). `trace`: the change record and `feed.Follower`, specified 2026-11-29 (R711 to R716); the Status cells of SPEC-snapshot say what is built. `timeline`: versions per message type, the history and the recording, specified 2026-11-29 (R801 to R806), not built. `zenoh`: the vendor `Zenoh` and the source `zenoh`, specified 2026-12-01 (R1118, R1119), built 2026-12-01 |
| `observer` | DDS observer, fake observer, taps | Zenoh observer, its taps and its process facts: specified 2026-12-01 as `zenoh` (R1104 to R1117, R1133 to R1135), built 2026-12-02, checkpoint passed 2026-12-02; owner check H1117 open; a measured risk open for the owner: a burst of token changes holds its sender while roslurk receives it ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)). `release`: the programs of local processes, specified and built 2026-11-30 (R924 to R927; the snapshot's `local` section, schema 2, is R921 to R923 of SPEC-snapshot) |
| `scan` | Multicast listen, local socket table, probes on `lo`, addresses | Reach groups, unread domains, Discovery Server names (`networks`, built 2026-11-22; owner checks H402, H403 open). The result so far and the quick look at the shell's domain (`early-rows`, built 2026-11-30; three rulings and H1020 to H1022 open). Zenoh addresses and rows: specified 2026-12-01 as `zenoh` (R1100 to R1103, R1132), built 2026-12-02, checkpoint passed 2026-12-02; owner check H1102 open |
| `web` | Server, view model, layout (flow columns, W14 3.0%), live drawing, interaction and look, end-to-end test S7; `inspect`: panel, messages, rates | Owner checks H1 to H4 (`clickable-graph` step 3) and H301, H302 (`inspect`); `networks` built 2026-11-22: one hub per address, the systems list; owner check H401 open. `timeline`: the history in each hub, the timeline strip, the past view and stale marks, specified 2026-11-29 (R807 to R822), not built. `zenoh`: Zenoh hubs, the label `zenoh:80`, Zenoh rows, a process with no PID named by its id, specified 2026-12-01 (R1121 to R1124, R1130), built 2026-12-02, checkpoint passed 2026-12-02; owner checks H1113, H1114, H1121 open |
| `doctor` | nothing | Every part: specified 2026-11-23 ([SPEC-doctor.md](SPEC-doctor.md), spike 6). `zenoh`: the QoS checks are quiet on a Zenoh snapshot, specified 2026-12-01 (R1120), built 2026-12-01 |
| `cli` | `scan`, `env`, summary, `ls`, `show`, `dump`, `serve` | Owner checks H101 to H104 (`find-and-look` step 7). `trace`: `graph`, `path`, `diff`, `watch` and `wait`, specified 2026-11-29 (R701 to R727); the Status cells of SPEC-cli say what is built. `zenoh`: the default address by `RMW_IMPLEMENTATION`, `zenoh:` on every command, the `env` lines, the README, specified 2026-12-01 (R1125 to R1129, R1131), built 2026-12-02, checkpoint passed 2026-12-02; owner check H1127 open |
