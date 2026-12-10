# Capability Map: roslurk

roslurk shows the graph of a running ROS 2 system: nodes, topics, services, actions, and who talks to whom. This page
indexes the specs, one per module. Build order: [../tasks/plan.md](../tasks/plan.md); next tasks:
[../tasks/todo.md](../tasks/todo.md); decisions: [../DECISIONS.md](../DECISIONS.md); quality bar:
[../CONSTRAINTS.md](../CONSTRAINTS.md).

## Product

- **Core job:** live debugging of one running system: what is alive, what talks to what, at what rate, what is silent.
- **Observe by default; a feature may act:** as built, no node and no publish (ADR-001). `serve` subscribes, best
  effort and with no node, to the topics an open page names, while it names them, inside a rate budget (ADR-052); an
  action's status tap is reliable and latched (ADR-160).
  `serve` calls a service when a user presses Call in a page, once per press (ADR-155). No decision limits the
  features roslurk may have: one that needs more edits the decision and its spec.
- **Form:** a command line tool that prints text or JSON; the browser page is a second reader of the same snapshot
  (ADR-002).
- **Scale target:** about 300 nodes and 1000 topics. **Audience:** open source later.
- **Name:** `roslurk` (ADR-076); the repo folder is still `rosgraph-best`. **License:** Apache-2.0, proposed, open for
  the owner (ADR-100); `THIRD_PARTY_NOTICES.md` names the licences of the npm packages and message texts in the wheel.

## Terms

| Term | Meaning |
|---|---|
| raw graph | What one observer read at one moment: participants, endpoints, node claims |
| snapshot | The sorted, assembled graph every reader gets |
| wire schema | The JSON form of a snapshot: the boundary between backend and readers |
| tranche | One transport, one domain ID, one set of interfaces: one `scan` row |
| address | The text of a tranche: `77`, `77:lo`, `dds:77:lo,eno1`, `zenoh:80` |
| tap | One reader on one topic, open only while a page names it: best effort, but reliable and latched for an action's status (ADR-160) |
| finding | One fault a `doctor` check found, with severity error, warning or info |
| link | Two nodes joined by one topic (publisher to subscriber) or one action (client to server) |
| change | One fact added, removed or changed against an older snapshot, keyed by names |
| history | The past snapshots one hub of `serve` keeps, with times and changes |

## Modules

| Module | Responsibility | Code | Depends on | Spec |
|---|---|---|---|---|
| `snapshot` | Model, assembly, wire schema and messages, changes, scenarios, fixtures | `names.py`, `model.py`, `assemble.py`, `feed.py`, `scenario.py`, `messages.py`, `changes.py`, `tf.py`, `tests/fixtures/`, `tools/write_fixtures.py`, `tools/tf_scenario.py`, `tools/tf_cost.py` | none | [SPEC-snapshot.md](SPEC-snapshot.md) |
| `observer` | Reads a DDS domain, a Zenoh domain through a router, or a scenario; taps topics; reads local programs from `/proc` | `observer.py`, `dds_observer.py`, `dds_readers.py`, `dds_taps.py`, `dds_config.py`, `xtypes_msg.py`, `zenoh_observer.py`, `xxh3.py`, `fake_observer.py`, `sources.py`, `rates.py`, `programs.py` | `snapshot` | [SPEC-observer.md](SPEC-observer.md) |
| `scan` | Finds DDS and Zenoh systems in reach and names each by an address; names unread local domains and Discovery Servers | `scan.py`, `address.py`, `spdp.py`, `host.py` | `snapshot`, `observer` | [SPEC-scan.md](SPEC-scan.md) |
| `web` | HTTP and WebSocket server, one hub per address; the page: layout, panel, rates, systems list, timeline | `server.py`, `budget.py`, `definitions.py`, `stale.py`, `web/` | `snapshot`, `observer`, `address` | [SPEC-web.md](SPEC-web.md) |
| `doctor` | Wiring faults in one snapshot: QoS mismatch, two types, duplicate names, unclaimed endpoints, near names, dead ends | `doctor.py` | `snapshot`; `query.py`, `labels.py` | [SPEC-doctor.md](SPEC-doctor.md) |
| `cli` | The `roslurk` command: addresses, queries, links and paths, changes over time, text and JSON, exit codes | `cli.py`, `query.py`, `labels.py`, `text.py`, `trace.py`, `follow.py` | all above | [SPEC-cli.md](SPEC-cli.md) |

Build order: `snapshot` → `observer` → `scan`, `doctor` → `web` → `cli`. `doctor.py` uses two pure functions of
`query.py` and the label rules of `labels.py`, and `changes.py` the same two functions. Both files import `model`
only, so `web` loads no other `cli` code. `messages.py` writes every JSON document, so it reads `address.py`, `query.py`, `doctor.py`, `changes.py`,
`trace.py` and `tf.py`, never `text.py`. `tf.py` reads `doctor.py` for `Finding` and `rates.py` for `RateCounter`.

Lazy imports: `cli` imports `server.py` only inside `serve` (others need no `aiohttp`). Only `sources.py` imports
`dds_observer.py`, inside the call that opens an observer (a file needs no `cyclonedds`). Only `sources.py` and
`scan.py` import `zenoh_observer.py`, each inside one call; only `zenoh_observer.py` imports `zenoh`.

Requirements across modules: changes R711 to R716 (snapshot) with `graph`, `path`, `diff`, `watch`, `wait` R701 to
R727 (cli); history R801 to R806 (snapshot) with the timeline R807 to R822 (web); local programs R924 to R927
(observer) with the `local` section R921 to R923 (snapshot); Zenoh R1118, R1119 (snapshot), R1104 to R1117 and R1133
to R1135 (observer), R1100 to R1103 and R1132 (scan), R1120 (doctor), R1121 to R1124 and R1130 (web), R1125 to R1129
and R1131 (cli); goals R1200 to R1205 (web), R1206 to R1208 (observer), R1209 (snapshot). Other tests: F22 (SPEC-snapshot names every wire field, R44), W14 (layout stability: 3.0% of boxes move
when one node is added, against a 10% limit), S7 (the page end to end on the bench).

## Data flow

```mermaid
flowchart LR
  ros["ROS 2 processes"] -->|"discovery; tapped topics"| dds["dds_observer.py"]
  ros -->|"announcements, socket table"| scan["scan.py"]
  ros -->|"tokens, tapped samples"| router["rmw_zenohd router"]
  router -->|"tokens, samples; declares nothing"| zen["zenoh_observer.py"]
  scan -->|"probes"| sources["sources.py"]
  scan -->|"router_graphs"| zen
  srv -->|"addresses pages name"| sources
  sources -->|"open_observer(address)"| dds
  sources -->|"open_observer(zenoh:...)"| zen
  dds & zen -->|"raw graph on change"| feed["feed.py"]
  fake["fake_observer.py"] -->|"raw graph per frame"| feed
  feed -->|"raw graphs"| asm["assemble.py, model.py"]
  asm -->|"snapshot"| doc["doctor.py"] & trc["trace.py"] & query["query.py, text.py"]
  asm -->|"two snapshots"| chg["changes.py"]
  asm -->|"numbered snapshots"| srv["server.py"]
  doc & chg & trc --> query
  doc -->|"doctor message"| srv
  srv -->|"WebSocket: snapshots, rates, samples, scans"| page["browser page"]
  page -->|"/ws?on=ADDR, /api/scan, inspect"| srv
  srv -->|"set_taps"| dds & zen
  srv -->|"roslurk scan --json --stream"| scan
  query & scan -->|"text or JSON"| out["stdout"]
```

## Open

- Owner checks: H1 to H4, H301, H302, H401, H1113, H1114, H1121 (web); H101 to H104, H1127 (cli); H402, H403,
  H1102 (scan); H1020 to H1022 (scan, web); H1117 (observer).
- Risk for the owner: a burst of liveliness-token changes holds its sender at the router while roslurk reads it
  (ADR-143).
