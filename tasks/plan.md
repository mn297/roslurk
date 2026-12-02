# Implementation Plan: roslurk

Source spec: [../spec/capability-map.md](../spec/capability-map.md)

## The slices in order

A slice is one piece of work that ships and gets checked on its own. The slices run in this order. A slice keeps its
name when the order changes.

1. `spikes`: two throwaway spikes test discovery without rclpy and the layout engine. Status: done 2026-11-19.
2. `skeleton`: graph model, DDS observer, server, web view model, layout and drawing; a browser draws a live graph of
   one DDS domain. Status: done 2026-11-19; W14 a known failure.
3. `find-and-look`: the CLI finds systems and prints their graph (`scan`, `env`, summary, `ls`, `show`, `--json`,
   `--from`). Status: steps 1 to 6 built 2026-11-21; step 7, the owner checks, open. <- now
4. `clickable-graph`: the browser graph opens readable and reacts to clicks (fold groups, focus fade, labels, status
   bar, theme), works on real nodes, and the wire schema is written down. Status: built 2026-11-21; owner checks H1 to H4
   open.
5. `readable-graph`: the browser graph shows every topic name and the key facts of each node with no click: port
   cards, a condensed process view, a settings panel, and a layout in tiles that fills the window. Status: idea
   agreed and steps 1 to 3 specified 2026-11-21 ([../docs/research/readable-graph.md](../docs/research/readable-graph.md));
   steps 1 to 3 built 2026-11-21: port cards, then the settings panel, legend, focus, search and start zoom; step 4
   (the topic table and the mini-map) built 2026-11-22; steps 5 to 7 (tile layout, styles B and C, owner check
   H201) open.
6. `inspect`: a click on a node or topic opens a panel with live messages and rates. Status: spike done 2026-11-22;
   spec written 2026-11-22 on the owner's five answers
   ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) to
   [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)); steps `panel` to `owner-checks` open. Moved
   ahead of `doctor` on 2026-11-21; it needs nothing from `trace`
   ([ADR-048](../docs/decisions/ADR-048-inspect-after-readable-graph.md)).
7. `networks`: `roslurk serve` opens on a systems list that lists what `roslurk scan` lists; a row opens its graph;
   two systems on one domain get two rows; the scan names Fast DDS Discovery Servers and the local domains it cannot
   read; port 8767. Status: spec written 2026-11-22; steps `groups`, `hubs` and `systems-list` built 2026-11-22, not
   committed; step `owner-checks` (H401 to H403) open. Moved here and split
   from `networks-and-zenoh` on 2026-11-22; Zenoh was parked
   ([ADR-058](../docs/decisions/ADR-058-networks-next-zenoh-parked.md)) until slice 15, `zenoh`
   ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)).
8. `doctor`: `roslurk doctor` flags wiring mistakes, such as a QoS mismatch or a dead-end topic, with an exit code;
   the page marks and lists the same findings. Status: spike 6 done and spec written 2026-11-23 on the owner's six
   answers ([ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md) to
   [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)); steps `checks`, `command`, `server` and
   `page` built 2026-11-23; step `owner-checks` (H501, H502) open.
9. `groundwork`: the glue code of both sides is split along the two design audits, the dead dot view goes, a crash
   exits 2, and one test checks the facts the page copies from Python. No user-visible feature. Status: decided
   2026-11-25 ([ADR-077](../docs/decisions/ADR-077-groundwork-before-trace.md) to
   [ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md)); steps `tidy`, `prune` and `foundation` built
   2026-11-26 (Tasks 108 to 136). Done: merged to `main` on 2026-11-29
   ([PR #1](https://github.com/mn297/roslurk/pull/1)).
10. `trace`: `roslurk graph` and `path` print who feeds what; `watch`, `diff` and `wait` report changes. Status: spike 7
    done and spec written 2026-11-29 on the owner's six answers
    ([ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) to
    [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)); steps `index` to `bench` built 2026-11-29 on the
    branch `trace` (Tasks 138 to 151). Open: the owner checks H701 and H702 (Task 152)
11. `timeline`: a timeline of graph changes, with a scrubber back to the graph before a node died. Status: spec written
    2026-11-29 on the owner's five answers
    ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) to
    [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)); steps `schema` to `record` built 2026-11-30
    (Tasks 154 to 170, one commit per task). Open: the owner checks H801 and H802 (Task 171), and ADR-094, a proposed
    builder's ruling.
12. `release`: PID and executable of local nodes, a one-command install, a README demo; the first public release.
    Status: the packaging half is specified and built 2026-11-30 (R901 to R910, Tasks 180 to 186): `pip install
    roslurk` gives the tool with its page. Open: PID and executable, the screenshots, the upload (Tasks 187 to 193).
13. `distros`: roslurk is measured on the nodes of Humble, Iron, Jazzy, Kilted, Lyrical and Rolling, and reads all
    six; the built-in message definitions cover four of them. It ran beside `release` on 2026-11-30 and belongs in
    the same first release. Status: specified and built 2026-11-30 (R1001 to R1008, Tasks 220 to 227, six proposed
    rulings, [ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md) to
    [ADR-115](../docs/decisions/ADR-115-fast-dds-3-machine-id-is-this-host.md)). Open: Tasks 228 to 237.
14. `early-rows`: the page's systems list fills while the scan runs. The scan reports its result so far, probes the
    shell's domain on `lo` and on each physical interface from its first moment, and `serve` streams the partial
    results and remembers the last scan. Status: specified and built 2026-11-30 on the branch `streaming-scan`
    (R1020 to R1037, Tasks 246 to 253, three proposed rulings,
    [ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) to
    [ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md)). Open: Tasks 254 to
    257.
15. `zenoh`: roslurk reads an rmw_zenoh system as it runs, the owner's `bev_ws` stack on domain 80 first. `zenoh:`
    addresses, a Zenoh observer that reads the liveliness tokens through a client session that declares nothing,
    processes from the router's admin space, taps through a ring, Zenoh rows in the scan and the page, and the `env`
    lines. Status: specified 2026-12-01 (R1100 to R1129, Tasks 296 to 311, ADR-143 accepted by the owner,
    [ADR-144](../docs/decisions/ADR-144-zenoh-address-names-one-router.md) to
    [ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md) proposed), built 2026-12-02 (Tasks 296
    to 309, with R1130 and R1131), reviewed and fixed 2026-12-02 (Tasks 312 to 320, R1132 to R1135), checkpoint
    passed 2026-12-02 (Task 310: 492 fast, 178 web, 109 e2e and 73 slow tests). Open: the owner checks and the
    owner's word on ADR-144 to ADR-154 (Task 311). Taken off the Parked list by the owner on 2026-12-01
    ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)).


## Overview

roslurk shows the live graph of one running ROS 2 system as text, JSON and a browser page, and it only listens.
`spikes` and `skeleton` are done. `find-and-look` is built and waits on the owner checks. The next tasks are in
[todo.md](todo.md).

## Architecture Decisions

The full index is [../docs/decisions/README.md](../docs/decisions/README.md). These bind the build order most:

- [ADR-001](../docs/decisions/ADR-001-observe-only.md): observe only. No node, no publish, no subscription, no service call, no parameter set.
- [ADR-002](../docs/decisions/ADR-002-cli-first.md): the CLI comes first. The browser is a second reader of the same snapshot. The browser work paused after `skeleton` step 5.
- [ADR-003](../docs/decisions/ADR-003-first-cli-slice.md): the first CLI slice is `find-and-look` (`scan`, `env`, summary, `ls`, `show`, `--json`, `--from`).
- [ADR-048](../docs/decisions/ADR-048-inspect-after-readable-graph.md): `inspect` comes right after `readable-graph`, ahead of `doctor` and `trace`.
- [ADR-058](../docs/decisions/ADR-058-networks-next-zenoh-parked.md): `networks` comes right after `inspect`; Zenoh is parked. Superseded in part by [ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md): `zenoh` is slice 15.
- [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md): in `networks`, the page's URL names the address, and `serve` runs one observer per named address, one config per domain.
- [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) and [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md): in `inspect`, the page names topics on `/ws` and `serve` subscribes to them, best effort, with no node. The CONSTRAINTS.md floor changes first, in its own commit.
- [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md): in `doctor`, the checks live once, in `doctor.py`; `roslurk doctor` ships first, then `serve` sends the findings to the page.
- [ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md): `roslurk doctor` exits 0 when clean, 1 on a finding at or above `--fail-on`, 2 when it could not run; amends ADR-028 for this command.
- [ADR-077](../docs/decisions/ADR-077-groundwork-before-trace.md): `groundwork` runs before `trace`: phases A, B and C of the two design audits now; phase D inside the slice that first uses each item.
- [ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) and [ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md): in `trace`, a link is a topic or an action between two nodes, and a change is one fact keyed by names, never by a DDS id. `watch`, `diff` and the timeline share the one diff function.
- [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md): `roslurk diff` exits 0 with no change and 1 with a change; amends ADR-028 for this command.
- [ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md) and [ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md): in `timeline`, each hub of `serve` keeps packed full snapshots, the snapshot carries no time, and each message type has its own schema version.
- [ADR-005](../docs/decisions/ADR-005-spec-driven-docs.md): the docs follow the spec-driven layout (`spec/`, `tasks/`, `docs/decisions/`, `docs/research/`, `CONSTRAINTS.md`).
- [ADR-006](../docs/decisions/ADR-006-native-observers.md): Python with pixi, and native observers with no rclpy.
- [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md): the wire schema is the boundary between the backend and every reader.
- [ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md): the server sends a full snapshot per change, at most one per 250 ms.
- [ADR-012](../docs/decisions/ADR-012-no-participant-index.md): the observer takes no participant index.
- [ADR-013](../docs/decisions/ADR-013-loopback-systems.md): a system bound to `lo` is read by an observer bound to `lo` with a `localhost` peer.
- [ADR-015](../docs/decisions/ADR-015-elk-and-react-flow.md): ELK.js lays out, React Flow draws.
- [ADR-016](../docs/decisions/ADR-016-per-group-layout.md): each namespace group is laid out on its own, with a fixed model order.
- [ADR-017](../docs/decisions/ADR-017-proxy-edges.md): ELK gets proxy edges between groups. In question: W14 fails at 12% (see Open Questions).
- [ADR-018](../docs/decisions/ADR-018-readability-in-first-browser-slices.md): readability ships in `skeleton` and `clickable-graph`: collapsed start over 30 nodes, bundles, focus fade.
- [ADR-026](../docs/decisions/ADR-026-address-option.md): one option `--on ADDR` picks the system on every command.
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md): no saved context. With no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`.
- [ADR-035](../docs/decisions/ADR-035-tranche.md) and [ADR-036](../docs/decisions/ADR-036-scan-probes-local-domains.md): `scan` prints one row per tranche and probes every local domain by default.

## Task List

One phase per slice, in the order of [The slices in order](#the-slices-in-order). Only the next slice gets full
tasks, in [todo.md](todo.md). A later slice stays one line here until it is promoted. `release` is the first public
release, not the finished product. Work after it comes from the Parked list and from what real users ask for.

The snapshot is the product: the CLI prints it and the browser draws it. The use cases behind the CLI-first order
are in [../docs/research/cli-use-cases.md](../docs/research/cli-use-cases.md).

### Phase 1: `spikes`

Status: done 2026-11-19. Results: [../docs/research/spikes.md](../docs/research/spikes.md). Module specs: none. The
spike code is throwaway and lives on the branch `spike/discovery-and-layout`.

- [x] Spike 1, discovery without rclpy. Gate: a result file with measured numbers and a verdict. Result: pass. A
  plain Cyclone DDS participant read a Fast DDS node and a Cyclone node with names, topics, types and QoS. Fast DDS
  was heard within 1.2 s, Cyclone after 7.8 s. The graph stopped changing 3.0 s after the observer started.
- [x] Spike 2, layout. Gate: the same. Result: pass for the engine, open for readability. Each group on its own
  with model order: 265 ms and 3.3% of nodes moved on a one-node add. One pass: 2637 ms and 100% moved.

#### Checkpoint: `spikes`

- [x] Both spike result files hold measured numbers and a pass or fail verdict.

### Phase 2: `skeleton`

Status: done 2026-11-19, step 5 with W14 a known failure (the owner's option 3). On 2026-11-20 the browser work
paused after step 5, and `find-and-look` went first ([ADR-002](../docs/decisions/ADR-002-cli-first.md)). Module
specs: [SPEC-snapshot.md](../spec/SPEC-snapshot.md), [SPEC-observer.md](../spec/SPEC-observer.md),
[SPEC-web.md](../spec/SPEC-web.md), [SPEC-cli.md](../spec/SPEC-cli.md) (`dump`, `serve`).

| Step | What works after it | Gate in words | Gate result |
|---|---|---|---|
| 1 Graph model | A raw graph becomes a sorted snapshot; fixtures exist | `pixi run test` passes F1 to F11 with no failure. After `git add tests/fixtures`, `pixi run goldens` leaves `git diff --stat tests/fixtures` empty | `pixi run test`: 20 passed (F1 to F11 plus 4 extra checks). `snapshot_300.json`: 734057 bytes |
| 2 DDS observer | `roslurk dump` prints the snapshot of a real domain | `pixi run test` passes. `pixi run -e bench test-slow` passes S1 to S6 and S8 and prints C1 and C2. No bench process is left | `pixi run test`: 25 passed. Slow: S1 to S6, S8, C1, C2 passed (9 tests, 69 s). No bench process left. `Domain(domain_id, config)` applied the localhost XML, so the environment-variable fallback was not needed. S6 confirmed the action naming rule. C1 20.1 s (under 25), C2 1.66 ms mean tick (2 nodes) |
| 3 Server | `roslurk serve` pushes snapshots over a WebSocket | `pixi run test` passes F1 to F21. The Demo commands give the shown counts | `pixi run test`: 34 passed (F1 to F21 plus extras: equal content holds `seq`, an encoded `..` path gets 404). The Demo ran on port 8767, because `foxglove_bridge` holds 8765; its two curls printed `1 5` and `2 6`, twice in a row. The first run after `pixi install` missed the 1 s curl while pixi checked the environment; later runs start in about 0.45 s |
| 4 Web view model | A snapshot becomes boxes, dots and edges | `pixi run web-install` succeeds. `pixi run web-test` passes W1 to W12. `npx tsc --noEmit` in `web/` prints nothing | `pixi run web-test`: 21 passed (W1 to W12 plus extras). `npx tsc --noEmit` prints nothing |
| 5 Layout and drawing | The browser draws a live graph | `pixi run web-test` passes W1 to W17 and prints the W14 percentage. `pixi run e2e` passes B1 and B2 and prints C3. If W14 is at or over 10%: record, stop, report | `pixi run web-test`: 25 passed, 1 expected fail (W14, 12.0%). `pixi run e2e`: B1, B2, C3 passed. C3 496 ms (300 boxes, 31 groups, 296 dots, 2045 edges; threshold 2000). elkjs runs in Node under vitest, so W13 and W14 need no Playwright fallback. `vite build` builds JSX with the `oxc` option |

Between steps 4 and 5 (commit `70d6a73`, 2026-11-19), the owner's b2 system on domain 77 showed that a system
bound to `lo` needs an observer bound to `lo` with a `localhost` peer and no participant index
([ADR-013](../docs/decisions/ADR-013-loopback-systems.md), [ADR-012](../docs/decisions/ADR-012-no-participant-index.md)).
The localhost config changed to that, and `dump` and `serve` gained `--iface` (later replaced by `--on`). All 9
slow tests passed again, S5 included: C1 20.1 s, C2 1.76 ms.

#### Checkpoint: `skeleton`

Done when: A browser shows a live graph of one DDS domain with namespace groups. A node started later appears
without a reload.

- [x] The step 5 gate passed, with W14 recorded as a known failure by the owner's choice.
- [x] The watched system shows no new node and no new subscription while the backend is attached. Tests: S1.
- [x] The W14 layout rule is settled (Open Questions; [todo.md](todo.md) Task 2, [archive/clickable-graph.md](archive/clickable-graph.md)
  Task 3). The owner moved it after
  `clickable-graph` step 1; settled 2026-11-21 by [ADR-042](../docs/decisions/ADR-042-flow-columns.md), W14 3.0%.

The browser items that are still open sit in the `clickable-graph` checkpoint, at the end of Phase 4.

### Phase 3: `find-and-look`

Status: steps 1 to 6 built 2026-11-21. Step 7, the owner checks H101 to H104, is open ([todo.md](todo.md) Task 1).
Module specs: [SPEC-cli.md](../spec/SPEC-cli.md), [SPEC-scan.md](../spec/SPEC-scan.md),
[SPEC-snapshot.md](../spec/SPEC-snapshot.md) (`from_wire`).

| Step | What works after it | Gate in words | Gate result (2026-11-21) |
|---|---|---|---|
| 1 Address and source | `dump` and `serve` take `--on ADDR`. A saved snapshot loads back. Errors exit with 2 | `pixi run test` passes. `pixi run -e bench test-slow` passes, S5 included. No bench process is left | `pixi run test`: 65 passed (36 before, 29 new). Slow: 9 passed, S5 with `--on 72`. No bench process left |
| 2 Select and list | `roslurk ls` filters by name and type, hides infrastructure, prints text or JSON | `pixi run test` passes. The 300-node list takes under 1 s | `pixi run test`: 77 passed. C101: 0.008 s in process (threshold 1.0 s) |
| 3 Summary and show | Bare `roslurk` prints a summary. `roslurk show NAME` prints one node, topic, service or action | `pixi run test` passes | `pixi run test`: 87 passed |
| 4 Passive scan | `roslurk scan` lists the systems that announce by multicast | `pixi run test` passes. The scan finds the bench on domain 71. `pixi run -e bench test-slow` passes. No bench process is left | `pixi run test`: 93 passed. Slow: 11 passed. No bench process left. C102, bench up 5 s before the listen, two runs: Fast DDS first heard after 1.5 s, Cyclone DDS after 3.1 s |
| 5 Local systems and env | `scan` also finds systems that send no multicast. `roslurk env ADDR` prints shell lines | The scan finds a localhost-only bench on domain 72. `ls` after `env` shows its nodes. Fast and slow tests pass. No bench process is left | `pixi run test`: 99 passed. Slow: 14 passed. No bench process left. C103: `roslurk scan --seconds 6 --json` with one probe took 6.2 s and 6.5 s wall time (two runs) |
| 6 README | The commands are written down | `pixi run test` passes. The full measurement table is recorded | `pixi run test`: 100 passed (`pixi run test -k readme`: 1 passed). Slow: 14 passed at the step 5 gate; step 6 changed no code |
| 7 Owner checks | The owner confirms the tool on the real b2 system | The owner reports each check as pass or fail. H104 may be skipped | open: [todo.md](todo.md) Task 1 |

Step 6 verification, 2026-11-21:

| Command | Expected | Result |
|---|---|---|
| `pixi run test` | every fast test passes | 100 passed |
| `pixi run -e bench test-slow` | every slow test passes; no bench process left | 14 passed; none left |
| `pixi run roslurk --from tests/fixtures/snapshot_300.json; echo $?` | at most 20 lines; `0` | 11 lines; `0` |
| `pixi run roslurk ls '/topic_1*' --type PointCloud2 --from tests/fixtures/snapshot_300.json \| head -1` | `TOPICS 25` | `TOPICS 25` |
| `pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json` | a `topic /chatter` block | `topic /chatter` block |
| `pixi run roslurk ls nosuch --from tests/fixtures/snapshot_small.json; echo $?` | `1` | `1` |
| `pixi run roslurk scan --seconds 3 --passive; echo $?` | a table or only the not-checked line; `0` or `1` | only the not-checked line; `1` |
| `git grep -n "\-\-domain\|\-\-iface" -- src` | no line | no line |

Measurements of `find-and-look`:

| ID | What | Threshold | Measured |
|---|---|---|---|
| C101 | seconds for `ls --type PointCloud2` on the 300-node fixture, in process | under 1.0 | 0.008 to 0.009 |
| C102 | seconds until the first sighting of Fast DDS, and of Cyclone, on the bench (bench up 5 s before the listen) | none | Fast DDS 1.5 to 1.6, Cyclone DDS 3.1 (four runs) |
| C103 | wall seconds of `scan --seconds 6` with one probe | none | 6.2 to 6.5 |

#### Checkpoint: `find-and-look`

Done when: `roslurk scan` lists a multicast system and a system bound to `lo`, each with an address. `roslurk`,
`roslurk ls` and `roslurk show` print the graph of one address as text or JSON, live or from a saved snapshot.

- [ ] `roslurk scan` lists a system that announces by multicast and a system that does not, each with an address. Tests: S101, S102 pass; H101 open.
- [ ] The address that `scan` prints, given to `--on` or applied with `roslurk env`, shows the graph of that system. Tests: S103 passes; H102, H103 open.
- [x] One `roslurk ls` call answers "who publishes this type" on the 300-node fixture in under 1 s. Tests: F112, F114, C101.
- [x] Bare `roslurk` fits one screen for 300 nodes, and lists every node and topic for a small graph. Tests: F122, F123.
- [x] Every graph command reads a saved snapshot with no network, and prints one JSON document with `--json`. Tests: F116, F118, F124.
- [x] Every command reports its result by exit code: 0 found, 1 found nothing, 2 could not run. Tests: F107, F117, F127, F128, F135.

### Phase 4: `clickable-graph`

Status: built 2026-11-21, pending the owner checks H1 to H4 (step 3). This slice waited until `find-and-look` was
built, and `find-and-look` is now built. On
2026-11-21 the owner ruled that W14 no longer blocks step 1: step 1 is built first, then the layout rule gets a
bounded effort, two attempts at most (Open Questions). Task 0 committed the page header as the base of R41
(Task 0 in [archive/find-and-look.md](archive/find-and-look.md), Task 9 in [archive/clickable-graph.md](archive/clickable-graph.md)). `find-and-look` created `README.md`, so step 2 edits that file instead of
creating it. Module specs: [SPEC-web.md](../spec/SPEC-web.md), [SPEC-snapshot.md](../spec/SPEC-snapshot.md) (R44,
the wire schema).

- [x] Settle the W14 layout rule: [todo.md](todo.md) Task 2, [archive/clickable-graph.md](archive/clickable-graph.md) Task 3. W14 3.0% ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)).
- [x] Step 1, interaction and look: collapse, focus, infrastructure toggle, status bar, theme. Gate in words: web
  unit tests W1 to W20 and browser tests B1 to B8 pass; C3 and C4 printed; screenshots saved. Tasks 4 to 9 in [archive/clickable-graph.md](archive/clickable-graph.md); [todo.md](todo.md) Task 10.
  Built 2026-11-21: 33 web unit tests and 14 browser tests pass; C3 492 ms, C4 31 ms. The screenshot review left one
  residue for H2: on the dense collapsed 300-node page a count tag can sit under a box or a later line.
- [x] Step 2, real system and docs: the whole path works on real ROS nodes; the wire schema is written down. Gate in
  words: the slow end-to-end test S7 passes, and all four test suites pass. Tasks 11 and 12 in [archive/clickable-graph.md](archive/clickable-graph.md); [todo.md](todo.md) Task 13.
  Built 2026-11-21: S7, F22 and the README pass; the gate numbers are in [archive/clickable-graph.md](archive/clickable-graph.md).
- [ ] Step 3, owner checks H1 to H4. Gate in words: the owner's four verdicts are recorded. [todo.md](todo.md) Task 14.

#### Checkpoint: `clickable-graph`

Done when: A large graph opens collapsed and readable, and the whole path works on real ROS nodes. The wire schema
is written down.

- [ ] A browser shows the nodes and topics of a real DDS domain, grouped by namespace. Tests: S2, B1, S7 pass; H1 open.
- [x] A node that starts later appears without a page reload, and a node that stops disappears. Tests: S3, S4, B2, S7 pass.
- [x] A 300-node graph opens collapsed, lays out inside the time thresholds, and keeps at least 90% of its nodes in place when one node is added. Tests: B3, C3, C4, W14 (3.0%) pass.
- [x] The wire schema is written down, and the backend and the web code are tested against the same fixture files. Tests: F9, F11, W1, F22 pass.
- [x] Selecting one element fades everything that is not linked to it. Tests: W19, B5 pass.

When H2 says "look accepted", `clickable-graph` is done. The owner then picks the next slice (Open Questions).

### Phase 5: `readable-graph`

Status: idea agreed with the owner 2026-11-21; steps 1 to 3 specified the same day (R201 to R219 in
[SPEC-web.md](../spec/SPEC-web.md)); steps 1 to 3 built 2026-11-21; step 4 specified and built 2026-11-22 (R220 to R224). The idea, the owner's default settings and the
measured numbers are in [../docs/research/readable-graph.md](../docs/research/readable-graph.md). The owner's verdict
on the `clickable-graph` look started it: "dont like UI layout, edges too cluttered". Module touched: `web`
([SPEC-web.md](../spec/SPEC-web.md)). Decisions: [ADR-043](../docs/decisions/ADR-043-port-cards.md) (port cards,
supersedes ADR-020), [ADR-044](../docs/decisions/ADR-044-settings-frames-and-views.md) (settings, frames, views;
amends ADR-018), [ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md) (one ELK pass for small views) and
[ADR-046](../docs/decisions/ADR-046-open-with-the-url-settings.md) (the page opens with the URL's settings). The owner
accepted the last two on 2026-11-21.

- [x] Step 1, the card view model: settings, links, cards, rows, frames, fold, lines, colour, legend entries, lit
  set. Gate in words: web unit tests W201 to W210 and W212 to W214 pass beside every older test; nothing on the page
  changes. [archive/readable-graph.md](archive/readable-graph.md) Tasks 15 to 17. Passed 2026-11-21: 59 web tests, `e2e` 14 passed. The builder's
  rules for the gaps in the text are open for the owner (Q7 in [SPEC-web.md](../spec/SPEC-web.md)).
- [x] Step 2, drawing and layout: the page switches to cards. Gate in words: W211 and B201, B202, B207 pass; C201 to C204 printed;
  screenshots looked at; C202 under 2000 ms, or the builder stops and reports (ADR-046). [archive/readable-graph.md](archive/readable-graph.md) Tasks 18 to
  21. Passed 2026-11-21 after one stop: C202 took 30 s in Node under ADR-042, so the owner chose
  [ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md); C202 then took 20 to 25 ms in Chrome. C203:
  one pass moved 100% of the cards on a one-node add, accepted by the owner until step 5; C204: 2.7%. The builder's rules for the gaps are Q8 of the spec.
- [x] Step 3, settings panel, legend, focus highlight, search, start zoom. Gate in words: W215 and B203 to B206
  pass. [archive/readable-graph.md](archive/readable-graph.md) Tasks 22 to 28. Passed 2026-11-21: 63 web tests, `e2e` 28 passed with B5 running again on
  `?focus=fade`. The page opens at 10 px text from the top left when the whole graph would read smaller. The
  builder's rules for the gaps are Q9 of the spec, open for the owner.
- [x] Step 4, the topic table and the mini-map. Gate in words: W219 to W224 and B208 to B212 pass beside every
  older test; C206 to C208 printed; with the table open C3 stays under 2000 ms and C4 under 300 ms, or the builder
  stops and reports; the four new screenshots looked at. [archive/readable-graph.md](archive/readable-graph.md) Tasks 29 to 36. Passed 2026-11-22: 70
  web tests, `e2e` 40 passed; C206 40 ms to show the 1000-row table; with it open C3 17 ms and C4 82 ms. The
  builder's rules for the gaps are Q10 of [SPEC-web.md](../spec/SPEC-web.md), open for the owner. Styles B and C
  (`linked` = `pills`, `pairs`) left this step: each draws and lays out the graph a second way, and step 5 replaces
  the layout, so both wait until after step 5.
- [x] Step 5, spike and build: tiles with a packer and a router, so the layout fills the window and one rule serves
  every size. Gate of the spike: a result file with layout time, text size when fitted to 1568 × 968 px, and the
  share of boxes W14 would count as moved, on the live snapshot and on the 300-node fixture. Spike passed 2026-11-22
  (`spikes/tiles/RESULT.md`, research page "Tile spike"); the owner accepted
  [ADR-049](../docs/decisions/ADR-049-tile-layout.md) the same day: tiles as the value `tiles` of a new setting
  `layout`, beside `flow`, which stays the default; our own channel router, not libavoid. Spec: R225 to R229, the
  builder's rules in Q11. Gate in words: W225 to W229 and B213, B214 pass beside every older test; C209 to C211
  printed; the two screenshots looked at; C211 under 2000 ms, or the builder stops and reports.
  [archive/readable-graph.md](archive/readable-graph.md) Tasks 37 to 43. The spike's code and SVGs are on the branch `spike/tiles`. Passed 2026-11-22: 80 web tests, `e2e` 44 passed. After the owner saw names on top of lines,
  a name between tiles covers nothing and tiles stand 64 px apart
  ([ADR-050](../docs/decisions/ADR-050-names-between-tiles-cover-nothing.md), Task 43): C209 109 ms (defaults) and
  2005 ms (`frameBy=namespace`) in Node; C210 90.3% and 27.7%; C211 157 ms and 1877 ms in Chrome. `tiles` stays off
  by default: it misses R31 (Q11). The owner's check is H202.
- Step 6, styles B and C: parked on 2026-11-22 ([ADR-051](../docs/decisions/ADR-051-park-styles-b-and-c.md)); see
  Parked.
- [ ] Step 7, owner checks H201 and H202. They do not block `inspect` code.

#### Checkpoint: `readable-graph`

- [ ] On a system of 25 to 60 nodes the page shows every topic name and, per node, its process, PID, counts, types
  and QoS tags, with no click.

### Phase 6: `inspect`

Status: the spike passed 2026-11-22 (`spikes/inspect/RESULT.md` on the branch `spike/inspect`; research page
"Spike 4"). The owner answered the five open decisions the same day, each with the builder's recommendation, and the
spec was written on the answers. Step `panel` is built (Tasks 45 to 47 and 65, 2026-11-22): W301, W302, W311, W313,
W314, B301 and B308 pass, W201 and B203 name 44 fields. The owner added R331 on 2026-11-22: the panel and the canvas
light each other. Step `floor` is done: the owner's word put the CONSTRAINTS.md change alone in commit `c6d2c71`. Steps `taps`, `wire`, `messages` and `rates` are built (Tasks 49 to 63, 2026-11-22, not committed): 120 fast tests, 103 web tests, 53 browser tests, every new slow test passing; S6, an older test, fails often on `HEAD` too (SPEC-snapshot, Open Questions). Next: step `owner-checks` (Task 64). Comes
right after `readable-graph`
([ADR-048](../docs/decisions/ADR-048-inspect-after-readable-graph.md)). It is the first slice that subscribes to a
user topic, decodes messages and lets the page send to the server. Modules touched: `observer`
([SPEC-observer.md](../spec/SPEC-observer.md), R301 to R305), `snapshot` ([SPEC-snapshot.md](../spec/SPEC-snapshot.md),
R306 to R309), `web` ([SPEC-web.md](../spec/SPEC-web.md), R310 to R330) and `cli` (the `serve` options,
[SPEC-cli.md](../spec/SPEC-cli.md)).

The owner's answers, one ADR each:

| Decision | Answer | ADR |
|---|---|---|
| May roslurk subscribe? | Yes: in `serve` only, best effort, with no node, only to the topics an open page names and only while it names them | [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md), amends ADR-001 |
| Where are messages decoded? | In the page, with `@foxglove/rosmsg2-serialization`; the server forwards raw bytes, the type name and the announced hash | [ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md) |
| Where do definitions come from? | Named `share/` folders, then a ROS install, then a bundled Jazzy set; a definition whose RIHS01 hash differs is not used | [ADR-054](../docs/decisions/ADR-054-definitions-install-bundle-paths.md) |
| The rate budget | The topics in the canvas window, up to 5000 msg/s and 4 MB/s (a guess) in sum, set by `serve` options; large types on a click | [ADR-055](../docs/decisions/ADR-055-rate-budget.md), amends ADR-034 |
| May the page talk to the server? | Yes, on `/ws`: `inspect` (the selected topic) and `watch` (the window's topics); the server discards every other message | [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md), amends ADR-001 |

Steps, in this order. Each has a stable name; the gates in full are in [SPEC-web.md](../spec/SPEC-web.md), Testing
Strategy, and the tasks in [todo.md](todo.md) and [archive/inspect.md](archive/inspect.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `panel` | A click on a card, row, line, box or table row opens a panel with what discovery knows: process, PID, host, QoS, services. The panel and the canvas light each other (R331). Nothing new is sent or subscribed | W301, W302, W311, W313, W314, B301 and B308 pass beside every older test; W201 and B203 name 44 fields |
| `floor` | CONSTRAINTS.md allows the named-topic subscription | The owner commits the CONSTRAINTS.md change alone, before any code that subscribes |
| `taps` | The observer opens, reads and closes best-effort taps and counts their rates | F301 to F303 and F307 pass; S301 to S303 pass on the bench, C302 printed; no bench process left |
| `wire` | The page's two messages reach the server; the server admits taps inside the budget and sends rates, definitions and samples | F304 to F306 and F308 to F314 pass, F19 unchanged; S304 passes, C301 and C303 printed |
| `messages` | A selected topic shows its live, decoded message, hash-checked | W303, W304, W306 to W310 and B302, B303, B306 pass; S305 passes; C304, C305 printed; three `@foxglove` packages pinned |
| `rates` | Each row in the canvas window shows its rate; the table has a rate column; the status bar says how many topics roslurk subscribes to | W305, W312 and B304, B305, B307 pass; 46 fields; W14 and C204 under 10%, C3 under 2000 ms, C4 under 300 ms with `showRate` on |
| `owner-checks` | The owner confirms the panel, the messages, the rates and the footprint on a live system | The owner's verdicts on H301 and H302 are recorded; H303 optional |

`panel` touches only `web/` and needs no subscription, so it may run before `floor`. Every later step needs `floor`.

#### Checkpoint: `inspect`

- [ ] Clicking a node or topic opens a panel. Tests: B301, B302; H301.
- [ ] A topic shows live messages, decoded and hash-checked. Tests: W306 to W308, B302, B303, S304; H301.
- [ ] The topics in the canvas window show rates inside the budget, and the page says how many topics roslurk
  subscribes to. Tests: F309, B304, S304; H302.
- [ ] With no topic named, the watched system shows no new subscription; while one is named, one best-effort
  subscription and no node. Tests: S1, S301, S304; H302.

### Phase 7: `networks`

Status: spec written 2026-11-22. Steps `groups`, `hubs` and `systems-list` are built (Tasks 68 to 84, 2026-11-22, not
committed): 140 fast tests, 110 web tests, 62 browser tests and 26 slow tests pass; the list is the page's left
panel and both side panels resize (Task 86, ADR-064); C401 10.2 s, C402 3104 ms. The
builder's rules for the gaps are Q13 of [SPEC-web.md](../spec/SPEC-web.md), open for the owner. Next: step
`owner-checks` (Task 85). Moved right after `inspect` on 2026-11-22, and split from
`networks-and-zenoh`; Zenoh was parked ([ADR-058](../docs/decisions/ADR-058-networks-next-zenoh-parked.md)), and is phase 15 from 2026-12-01. Spike 5
measured the two facts the design rests on ([../docs/research/spikes.md](../docs/research/spikes.md)): one process
holds one Cyclone config per domain at a time, and a plain Cyclone participant reads nothing of a Fast DDS Discovery
Server system. Modules touched: `scan` ([SPEC-scan.md](../spec/SPEC-scan.md), R401 to R407), `snapshot`
([SPEC-snapshot.md](../spec/SPEC-snapshot.md), R408 and R409), `web` ([SPEC-web.md](../spec/SPEC-web.md), R410 to
R423) and `cli` ([SPEC-cli.md](../spec/SPEC-cli.md), R424 to R426). The observer does not change.

The owner's answers, one ADR each, all with the builder's recommendation:

| Decision | Answer | ADR |
|---|---|---|
| How does the page pick and hold a system? | The URL names the address; `serve` runs one observer per named address and stops it 10 s after the last page leaves; one address per domain at a time | [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md) |
| What does `serve` with no `--on` do? | It opens the systems list; the shell's address is one row, marked `this shell` | [ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md), amends ADR-027 |
| Two systems on one domain on two networks? | One row per reach group | [ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md), amends ADR-035 |
| An answer for Fast DDS Discovery Server? | Name the server and the local domains the probe read nothing on; read neither | [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md) |
| The default port | 8767 (builder's ruling, proposed) | [ADR-063](../docs/decisions/ADR-063-default-port-8767.md) |

Steps, in this order. Each has a stable name; the tests are in the four specs, and the tasks in [todo.md](todo.md)
and [archive/networks.md](archive/networks.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `groups` | `roslurk scan` prints one row per reach group, an `unread:` line per local domain the probe read nothing on, and a `discovery server:` line per server; it takes `--drop-pid`; `pixi run goldens` writes `scan_networks.json` | F401 to F408 pass; F141 is removed and F402 takes its place; S401 and S402 pass on the bench; no bench process left |
| `hubs` | `serve` holds one hub per named address, refuses a busy domain, runs the page's scan in a child process, and answers `/api/start`, `/api/scan`, `/api/env`; three `serve` modes; port 8767 | F409 to F419 pass; F15 to F21 pass, F21 on 8767; S403 passes; C401 and C402 printed |
| `systems-list` | The page opens on the systems list, opens a row's graph, offers the address form with the env lines and a copy button, shows its address in the header, and shows a refused notice | W401 to W405 and B401 to B406 pass beside every older test; the three screenshots looked at; the README shows the list |
| `owner-checks` | The owner confirms the list, a switch and the env lines on the live system | H401's verdict recorded; H402 and H403 optional |

`groups` touches `scan.py`, `text.py` and the `scan` command only. The web unit tests of `systems-list` (W401 to
W405) need only the fixture of `groups`, so they may run beside `hubs`; the browser tests need `hubs`.

#### Checkpoint: `networks`

- [ ] `roslurk scan` shows two systems on one domain as two rows, and names the local domains and the Discovery Servers
  it cannot read. Tests: F401, F404, F405, S401, S402; H402, H403.
- [ ] `roslurk serve` with no `--on` opens the systems list; the shell's address is a row; a row opens its graph, and
  `Systems` goes back. Tests: B401, B402, B405, S403; H401.
- [ ] Two tabs show two systems on two domains; a second address on an open domain waits for it. Tests: F411, F412,
  B404.
- [ ] The address form shows the env lines of its picks, with a copy button. Tests: B403; H401.

### Phase 8: `doctor`

Status: spike 6 done and spec written 2026-11-23; steps `checks` to `page` built 2026-11-23 (Tasks 97 to 106).
Next: step `owner-checks` (Task 107). Spike 6
([../docs/research/spikes.md](../docs/research/spikes.md)) proved each QoS rule on the bench, on all four mixes of
Fast DDS and Cyclone DDS writers and readers, and counted each candidate rule on the owner's z1 sim. The b2 sim did
not run; the owner chose to go on with z1. Modules touched: `doctor`, new ([SPEC-doctor.md](../spec/SPEC-doctor.md),
R501 to R517), `cli` ([SPEC-cli.md](../spec/SPEC-cli.md): the command row, the exit codes, the README) and `web`
([SPEC-web.md](../spec/SPEC-web.md), R518 to R527). The snapshot and its wire schema do not change.

The owner's answers, one ADR each, all with the builder's recommendation:

| Decision | Answer | ADR |
|---|---|---|
| Which checks ship first, and at which severity? | Errors: `reliability`, `durability`, `types`. Warning: `duplicate`. Info: `unclaimed`, `near-name` (a read-only topic next to a write-only topic). `dead-end` info and off by default | [ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md) |
| Where do findings show, and which first? | Both: `roslurk doctor` first, then the page; the checks live once, in Python; each page look is a setting | [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md) |
| The exit code | 0 clean, 1 a finding at or above `--fail-on` (default `error`), 2 could not run; amends ADR-028 for `doctor` | [ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md) |
| How to silence a known finding | `--skip` and `--ignore`, and the URL's `skip=` and `ignore=`; no file | [ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md) |
| Read more QoS policies (a wire change)? | Not now: deadline, liveliness and ownership are parked | [ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md) |
| May the 0 msg/s check use taps? | Only in the page, on the taps the page already holds; no command but `serve` subscribes | [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md) |

Each rule with its live count (z1 on domain 0, 2026-11-23, 26 nodes and 55 user topics; spike 6):

| Check | Severity | z1 | Bench proof |
|---|---|---|---|
| `reliability` | error | 0 | best_effort to reliable: 0 messages on 4 of 4 mixes |
| `durability` | error | 0 | volatile to transient_local: 0 messages on 4 of 4 mixes |
| `types` | error | 0 | `String` to `Int32`: 0 messages on 4 of 4 mixes, and no ROS warning |
| `duplicate` | warning | 0 | two live talkers flagged; a restart reads as a duplicate for 9 to 20 s in a long-running observer |
| `unclaimed` | info | 0 | a plain DDS writer and another roslurk's tap flagged; ROS tools claim theirs |
| `near-name` | info | 0 (15111 on the 300-node fixture without the write-only and read-only limit; 0 with it) | none needed: a pure name rule |
| `dead-end` | info, off | 41 | none needed |
| `silent` (page) | info | not counted: the spike subscribed to nothing on domain 0. 11 of 39 written topics are latched-only, which the rule skips | the fake observer's silent tap (B504) |

Steps, in this order. Each has a stable name; the tests are in SPEC-doctor and SPEC-web, and the tasks in
[todo.md](todo.md) and [archive/doctor.md](archive/doctor.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `checks` | `doctor.py` runs the seven checks on one snapshot; `diagnose` filters, hides and sorts the findings | F501 to F509 pass; C501 printed, under 50 ms |
| `command` | `roslurk doctor` prints text or the doctor message and exits 0, 1 or 2; the README shows it | F510 to F517 and F150 pass; S501 passes on the bench; no bench process left |
| `server` | `serve` sends the doctor message after each snapshot | F518 and S502 pass; F15 to F21 pass unchanged |
| `page` | The page marks the rows a finding names, lists the findings, counts them, holds a duplicate back and adds silent topics | W501 to W508 and B501 to B504 pass beside every older test; W14 and C204 under 10%; C3 under 2000 ms, C4 under 300 ms; two screenshots looked at |
| `owner-checks` | The owner reads the command's output on a live system and ticks each page setting on live data | The owner's verdicts on H501 and H502 are recorded |

`checks` and `command` touch Python only. The web unit tests of `page` (W501 to W508) need only the message example
of SPEC-doctor, so they may run beside `server`; the browser tests need `server`.

#### Checkpoint: `doctor`

- [ ] `roslurk doctor` flags a best_effort-to-reliable pair, a volatile-to-transient_local pair and two types on one
  topic on the bench, as errors, and exits 1. Tests: S501.
- [ ] It flags a duplicate node name as a warning, an unclaimed endpoint and a near name as info, and dead ends on
  request. Tests: F505 to F508.
- [ ] On a working live system it prints one line and exits 0. Tests: F512; H501.
- [ ] The page marks and lists the same findings, and silent topics too. Tests: B501 to B504; H502.

### Phase 9: `groundwork`

Status: decided 2026-11-25; every step built 2026-11-26, one commit per task; the checkpoint passed. Done: merged to
`main` on 2026-11-29 ([PR #1](https://github.com/mn297/roslurk/pull/1)). The proposal and the two audits are
[../docs/research/groundwork.md](../docs/research/groundwork.md),
[audit-python.md](../docs/research/groundwork/audit-python.md) (items P1 to P25) and
[audit-web.md](../docs/research/groundwork/audit-web.md) (items W1 to W25). An item's W id is the audit's own
label, not a web test id: item W5 is the dead dot view, test W5 is a `buildView` test. Modules touched: all six.
Most steps change no behaviour; they edit the spec text that names a moved file or function, in the same commit.

The owner's answers, one ADR each, all with the builder's recommendation:

| Decision | Answer | ADR |
|---|---|---|
| How much, before `trace`? | Phases A, B and C now; phase D inside the slice that first uses each item | [ADR-077](../docs/decisions/ADR-077-groundwork-before-trace.md) |
| Exit codes | An unexpected error exits 2; Ctrl-C ends a command by SIGINT (130) with no traceback. `serve` keeps 0 on Ctrl-C | [ADR-078](../docs/decisions/ADR-078-crash-exits-2-ctrl-c-130.md) |
| The dot view | Delete it and its tests; the flow-column layout takes its own input; W13 to W15 take a card view | [ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md) |
| Names the page does not know | Show an unknown doctor check, keep unknown URL keys, and one test checks the five copied facts | [ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md) |

Steps, in this order. Each step has a Python track and a web track; the two tracks run in parallel. Each task is one
commit, and every suite stays green after each one.

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, this phase, the tasks and START-HERE hold the slice | Docs only; the fast and web suites pass unchanged |
| `tidy` | Phase A. Python: shared test helpers, injected server intervals, honest exit codes, one module for JSON, one function per command, one check table. Web: unused-code flags, the dev port, `testHook.ts`, `wire.ts`, `url.ts`, `ids.ts`, `cardGeometry.ts`, shared e2e helpers, the parity test | `pixi run test`, `pixi run web-test`, `pixi run web-build` pass after each task; `pixi run e2e` after each task that touches `.tsx` or `e2e/` |
| `prune` | Phase B. The fixture writers live in `tools/`; the dot view is gone | The same suites; the CONSTRAINTS.md Exceptions rows land in their own commit before the deletion |
| `foundation` | Phase C. Python: `feed.py`, `sources.py`, the hub split, `TapSpec`, the DDS observer split, `host.py`. Web: one-scan `buildCards`, the unknown-names rules, `layoutScheduler.ts`, `definitionStore.ts`, `session.ts` | The same suites, plus `env -u CYCLONEDDS_URI pixi run -e bench test-slow` after each observer, hub or scan task; a new hook-free module gets its unit test before code moves into it |

Not in this slice (phase D and the optional items): `GraphIndex` (P17, with `trace`), the silent rule in
`RateCounter` (P13), the hub taking snapshots, the ring, replay and the schema rule for files (P2, P9, P16, with
`timeline`), the sample queue with a time (P6, with the plot), the renames of P18 and W18, a visible layout failure
(W25), a DOM test layer (W14), ESLint (W20), every new wire field (a `seq` on `doctor`, a time on `snapshot` and
`sample`, `quiet_s`, `subject_kind`, a finding id), `fake:PATH` as an address (ADR-026) and one schema version per
message (ADR-007).

#### Checkpoint: `groundwork`

- [x] `pixi run test`, `pixi run web-test`, `pixi run web-build`, `pixi run e2e` and
  `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no bench process is left (186, 129, exit 0, 72, 33).
- [x] W14 and C204 stay under 10%; C3 under 2000 ms and C4 under 300 ms; C101 under 1.0 s (2.7%, 2.7%, 23 ms,
  88 ms, 0.009 s).
- [x] The capability map's module table and SPEC-web's file table name every file as it now is.
- [x] `cli.run` holds no `if` chain over commands; `server.py`, `cli.py` and `scan.py` hold no copy of "watch, take
  the last raw graph, assemble": `feed.watch_all` holds the one loop.

### Phase 10: `trace`

Status: spike 7 done and spec written 2026-11-29; steps `index` to `bench` built the same day (Tasks 138 to 151,
branch `trace`). Next: step `owner-checks` (Task 152). Spike 7
([../docs/research/spikes.md](../docs/research/spikes.md)) ran each way a node can start, stop and restart on the
bench, for a Fast DDS and a Cyclone DDS node, and measured the links, the paths and the diff on the 300-node fixture.
Modules touched: `cli` ([SPEC-cli.md](../spec/SPEC-cli.md), R701 to R710 and R717 to R727) and `snapshot`
([SPEC-snapshot.md](../spec/SPEC-snapshot.md), R711 to R716). The snapshot and its wire schema do not change; three
message types are new: `graph`, `paths` and `changes`. The page does not change.

The owner's answers, one ADR each, all with the builder's recommendation:

| Decision | Answer | ADR |
|---|---|---|
| Which links do `graph` and `path` walk? | Topics and actions. Services wait. Hidden topics stay out unless `--all` | [ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) |
| Which paths does `path` print? | Every shortest path; 20 in the text, 1000 in the JSON | [ADR-082](../docs/decisions/ADR-082-path-prints-every-shortest-path.md) |
| A node restarts under the same name | One change on the node, which stays one node | [ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md) |
| How fine is a change? | One fact per change, keyed by names; the JSON lists all, the text folds a node's own links | [ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md) |
| What does `watch` print first? | Nothing for `--seconds`, then one base line, then each change; `--json` is one document per line | [ADR-085](../docs/decisions/ADR-085-watch-settles-then-prints-changes.md) |
| The exit codes of `diff` and `wait` | `diff` as Unix `diff`: 0 same, 1 differ, 2 could not run. `wait`: 1 on a timeout | [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md) |

What spike 7 measured:

| Fact | Number |
|---|---|
| `kill -9` and a respawn: when the snapshot shows the node gone | never; it has 2 participants after 0.1 s, and 1 again after 20 s (Fast DDS) or 10 s (Cyclone DDS) |
| A hard-killed node leaves the graph | 20.1 s after the kill (Fast DDS), 10.0 s (Cyclone DDS) |
| A Fast DDS node's name after its endpoints, first start of a run | 3.1 s |
| Links on the 300-node fixture | 1749; built in 2.7 ms in the prototype |
| The two furthest nodes of the fixture | 12 hops, 9 shortest paths, found in under 1 ms; every path with no node twice: none found in 5 s |
| One killed node of the fixture | 8 changes; the diff of two 300-node snapshots took 2.5 ms in the prototype |

Steps, in this order. Each has a stable name; the tests are in SPEC-cli and SPEC-snapshot, and the tasks in
[todo.md](todo.md) and [archive/trace.md](archive/trace.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, the specs, this phase, the tasks and START-HERE hold the slice (Task 137) | Docs only; `pixi run test` and `pixi run web-test` pass unchanged |
| `index` | `query.index` gives a `GraphIndex`; `trace.py` gives links, walks and shortest paths (Tasks 138 to 140) | F701 to F703 and F708 pass; C701, C702 and C704 printed |
| `graph-path` | `roslurk graph` prints text, JSON or Mermaid; `roslurk path` prints every shortest path (Tasks 141, 142) | F704 to F707, F709, F710 and F727 pass |
| `changes` | `changes.py` diffs two snapshots; `roslurk diff` prints the changes and exits 0 or 1 (Tasks 143 to 145) | F711 to F714 and F716 to F719 pass; C703 printed, under 50 ms |
| `follow` | `feed.Follower`; `roslurk watch` prints each change; `roslurk wait` blocks until a name is there (Tasks 146 to 148) | F715 and F720 to F724 pass |
| `readers` | `ls`, `show` and `doctor` read the index (Task 149) | F726 passes, and every older fast test passes unchanged; C704's second number printed |
| `bench` | The README shows the five commands; the slow tests pass on real nodes (Tasks 150, 151) | F725 and F150 pass; S701 to S703 pass with every older slow test; no bench process left |
| `owner-checks` | The owner reads `graph`, `path`, `watch` and `diff` on a live system (Task 152) | The owner's verdicts on H701 and H702 are recorded |

Steps `index` to `follow` touch Python only, and no file of `web/`. The `graph-path` track (Tasks 138 to 142) and
the `changes` track (Tasks 143 to 148) share `cli.py`, `text.py` and `messages.py` only, so they may run in either
order, one task at a time. Task 149 changes signatures of built code; it comes after both tracks so that a failure
points at it alone.

Not in this slice: service links, longer paths, a hold-back for a flapping node, a `--baseline` for `doctor`, `wait`
for a message or a rate, latency (U22), `roslurk check` (U27), `hz`, any new tap from the CLI, any change to the
page, the history, the stale mark, and one schema version per message type (`timeline`).

#### Checkpoint: `trace`

- [ ] `roslurk graph` and `roslurk path` print who feeds what, on the bench and on the 300-node fixture. Tests:
  S701, F705, F710, C701, C702; H701.
- [ ] `roslurk watch` prints one line when a node joins, leaves or restarts, and `roslurk diff` lists what differs
  between two snapshots. Tests: S702, F717, F718; H702.
- [x] `diff` exits 0 with no change and 1 with a change; `wait` exits 0 when the names are there and 1 on a
  timeout. Tests: F719, F724, S703.
- [x] `pixi run test`, `pixi run web-test` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` pass; no bench
  process is left; C101 stays under 1.0 s. (2026-11-29: 250 fast, 129 web unit and 36 slow tests; C101 0.012 s)

### Phase 11: `timeline`

Status: spec written 2026-11-29; steps `schema`, `ring`, `strip`, `scrub`, `stale` and `record` built 2026-11-30
(Tasks 154 to 170 in [archive/timeline.md](archive/timeline.md)). Next: step `owner-checks` (Task 171 in [todo.md](todo.md)). Modules touched: `snapshot`
([SPEC-snapshot.md](../spec/SPEC-snapshot.md), R801 to R806), `web` ([SPEC-web.md](../spec/SPEC-web.md), R807 to
R822) and `cli` (three `serve` options). The snapshot does not change. New message types: `history`, `stale`,
`recording` and `frame`; the `changes` message is `trace`'s.

The owner's answers, one ADR each, all with the builder's recommendation:

| Decision | Answer | ADR |
|---|---|---|
| Does the timeline record to disk? | Memory first. A file only when the user names one: `serve --record FILE`, read back with `serve --from FILE`. Built last; may be dropped | [ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) |
| Where does the history live, and what does it hold? | In each hub of `serve`: packed full snapshots, at most 1000 or 128 MB. It ends with its hub | [ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md) |
| One schema version, or one per message type? Does the snapshot get a time? | One per message type. No time in the snapshot; the time travels beside it | [ADR-089](../docs/decisions/ADR-089-one-schema-version-per-message-type.md) |
| What do the live parts do while the page shows a past graph? | They stop: no rate, no live message, taps closed, `not live:` and the time; Esc returns; the URL holds `at=` | [ADR-090](../docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md) |
| How does a node look that is dead but still announced? | Marked stale when its process on roslurk's own host has ended. A node on another host is never marked | [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md) |

What spike 7 measured, for one 300-node snapshot: 734 kB as wire text; 65 kB packed with zlib level 1, in 1.1 ms;
2.0 MB as Python objects; 1.1 MB parsed in the page. One hub flush takes 29.2 ms today. `/proc/PID` was gone 0.5 s
after a `kill -9`, for both vendors.

Steps, in this order:

| Step | What works after it | Requirements |
|---|---|---|
| `schema` | Each message type has its own version; every number is still 1 | R801 |
| `ring` | Each hub keeps a history; a socket gets `history`, then one `changes` per snapshot; a past snapshot and its findings answer by number | R802 to R804, R807 to R809 |
| `strip` | The page holds the history and draws the timeline strip; the settings group `Timeline` | R813, R814, R821 |
| `scrub` | A click on a mark shows the graph before it; the live parts stop; Esc returns; the URL holds `at` | R815 to R819, R822 |
| `stale` | `serve` marks a participant whose local process has ended; the page draws the node as stale | R810, R820 |
| `record` | `serve --record FILE` and `serve --from FILE`. May be dropped | R805, R806, R811, R812 |
| `owner-checks` | The owner kills a node, scrubs back, and ticks each setting on live data | H801, H802 |

What waits on how `trace` turns out (the full table is in SPEC-web, Timeline on the page):

- The keys of the `changes` message, and the owner's verdict on the restart wording and on `?` lines at H702.
- Where a mark's words come from: the server sends each change's line, or the page copies the fold rule.
- The flush budget: what Task 149's index saves in the hub's doctor message (C704), against C802.

How `trace` turned out on these points, 2026-11-29. SPEC-web holds these lines and the rulings of 2026-11-30 (Timeline on
the page, "What waited on `trace`"; the words of a mark are [ADR-094](../docs/decisions/ADR-094-the-page-copies-the-fold-rule.md)):

| Point | How `trace` turned out |
|---|---|
| The keys of the `changes` message | As specified: F714 checks the example byte for byte. H702 is open |
| Where a mark's words come from | `change_lines` takes the listed changes and both snapshots, and folds inside; it gives lines, not a line per change. Still to choose |
| Lines with `?` on a live system | Seen on the bench: 5 of 9 hard restarts of a 20-topic Fast DDS node printed 20 `+ ... ?` lines, and 3 s later 20 `- ... ?` lines. None in one Cyclone DDS run. Open for the owner |
| The restart wording | As ADR-083. S702 saw the second process after 0.4 s and one again after 9.8 s (Cyclone DDS). H702 is open |
| The flush budget | One hub flush on `scenario_300.json` takes 22.1 to 23.5 ms, and took 34.6 and 35.6 before; its doctor message 1.7 to 1.9 ms, before 10.9 and 11.2 |
| One loop or two | Two: `feed.Follower` and the hub's timer. No third user appeared |

Which audit items this slice needs: the hub taking snapshots (P2) only for step `record`; the flush off the event
loop (P16) only if C802 passes 50 ms; a hub's start and stop off the event loop (P16) not at all.

#### Checkpoint: `timeline`

- [ ] Killing a node shows in the timeline. Tests: S801, B801; H801. (S801 and B801 pass; H801 open)
- [ ] The scrubber shows the graph from before the kill, and Esc returns to live. Tests: B801, B802; H801. (B801 and
  B802 pass; H801 open)
- [x] A page that opens after the kill shows the same mark. Tests: F808, W813.
- [ ] On roslurk's own host, a hard-killed node reads stale within 2 s. Tests: S802; H802. (S802: 0.2 s; H802 open)
- [x] `pixi run test`, `pixi run web-test`, `pixi run web-build`, `pixi run e2e` and
  `env -u CYCLONEDDS_URI pixi run -e bench test-slow` pass; no bench process is left. (2026-11-30: 279 fast, 142 web
  unit, 76 browser and 39 slow tests; C801 3.8 to 5.0 ms, C802 32.9 to 36.1 ms)

### Phase 12: `release`

Status: the packaging half is specified and built 2026-11-30 (steps `decisions` to `public-files`, Tasks 180 to
186). The other half, PID and executable of local nodes, is specified and built 2026-11-30 (step `local-processes`,
Tasks 208 to 214); B932 and the manual check beside the bench are open. Modules touched: `cli` ([SPEC-cli.md](../spec/SPEC-cli.md), R901, R903 to R910, R928 to R930), `web`
([SPEC-web.md](../spec/SPEC-web.md), R902, R931 to R933), `snapshot` ([SPEC-snapshot.md](../spec/SPEC-snapshot.md),
R921 to R923) and `observer` ([SPEC-observer.md](../spec/SPEC-observer.md), R924 to R927).

The packaging half makes `pip install roslurk` from PyPI give a working tool: the wheel carries the built page and
every licence file. Three rulings of the builder, each proposed and open for the owner:

| Decision | Ruling | ADR |
|---|---|---|
| The licence and the first version | Apache-2.0; 0.1.0; one generated file names all 74 bundled components. MIT is the named alternative | [ADR-100](../docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md) |
| How the page gets into the wheel | A hatch build hook maps `web/dist` to `roslurk/web`, refuses a standard build without it, and adds nothing to an editable build | [ADR-101](../docs/decisions/ADR-101-a-build-hook-puts-the-page-in-the-wheel.md) |
| How a release is built and uploaded | `pixi run -e release build`; a tag `v*` publishes with PyPI trusted publishing | [ADR-102](../docs/decisions/ADR-102-release-build-from-pixi-and-trusted-publishing.md) |
| Where a local program travels | A `local` section of the snapshot; the snapshot moves to schema 2, and readers take 1 and 2 | [ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md) |
| Which words of a command line | The program words (`argv[0]`, and a Python program's script), cut to 512 characters and escaped to ASCII; every word only on `show --cmdline` | [ADR-104](../docs/decisions/ADR-104-program-words-by-default.md) |
| How a reused PID is caught | The announced process name must match `argv[0]` or `comm`; with no process name (Fast DDS), unchecked | [ADR-105](../docs/decisions/ADR-105-program-checked-by-process-name.md) |

Steps, in this order. The tests are in SPEC-cli (Release) and SPEC-web (Server for `release`), and the tasks in
[todo.md](todo.md) and [archive/release.md](archive/release.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, the spec, this phase and the tasks hold the packaging half (Task 180) | Docs only; `pixi run test` passes unchanged |
| `version` | `roslurk --version`; the version is 0.1.0 (Task 181) | F901 passes |
| `page` | A standard wheel and an sdist carry the built page; `serve` finds it beside `server.py` (Task 182) | F902 and F903 pass; every older fast test passes |
| `licences` | `LICENSE`, `NOTICE`, the generated notices, the licence fields of `pyproject.toml` (Task 183) | F905 and F906 pass; `pixi run -e msgdb notices` writes the same bytes twice |
| `build` | `pixi run -e release build` builds and checks both files (Task 184) | F904 passes; the build check and the install check of SPEC-cli pass |
| `readme` | The README opens with Install and holds no relative link (Task 185) | F907, F150 and F725 pass |
| `public-files` | The changelog, the security and contributing files, the two workflows (Task 186) | F909 and F910 pass; the first run on GitHub is open |
| `local-processes` | Local nodes show PID and executable: `show` prints the program under each process, the page's panel shows it (Tasks 208 to 214, from Task 187) | F921 to F931, W932 and W933 pass; every older test passes; B932 is written; the manual check beside the bench is the owner's |
| `input-checks` | `serve` answers only its own origin; slow pages, network names and broken packets are bounded and escaped (Tasks 194 to 207; R951 to R966, ADR-106 to ADR-109, proposed) | F951 to F964, W951, W952, B951 and B952 pass; every older test passes |
| `publish` | New screenshots, a fresh history, the security findings, the upload (Tasks 188 to 193) | the owner's steps; `pip install roslurk` from PyPI passes the install check |

Not in the packaging half: PID and executable of local nodes, new screenshots, a fresh git history, the upload to
PyPI, making the repository public, and the findings of the security audit. Each is an open task.

#### Checkpoint: `release`

- [ ] Local nodes show PID and executable. (Task 187)
- [ ] One command installs and runs it. Built: the wheel passes the install check from a folder outside the
  checkout (Task 184). Open: the same check on `pip install roslurk` from PyPI (Task 191).
- [ ] The README has a demo. The Install section is written (Task 185); the screenshots wait on Task 188.

### Phase 13: `distros`

Status: specified and built 2026-11-30. Modules touched: `observer` ([SPEC-observer.md](../spec/SPEC-observer.md),
R1001, R1002, R1005, R1007), `snapshot` ([SPEC-snapshot.md](../spec/SPEC-snapshot.md), R1003), `cli`
([SPEC-cli.md](../spec/SPEC-cli.md), R1004, R1008) and `web`, the server half only
([SPEC-web.md](../spec/SPEC-web.md), R1006). The page's code did not change.

The owner asked that roslurk work with every important ROS 2 distribution, as a measured fact per distribution.
Before this slice it was built and tested against Jazzy only. Six rulings of the builder, each proposed and open
for the owner:

| Decision | Ruling | ADR |
|---|---|---|
| How "works with X" is measured | A bench of each distribution's own nodes: one pixi environment each, Docker for Iron, the tests marked `distro` | [ADR-110](../docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md) |
| Kilted's Fast DDS announces a type Cyclone refuses | roslurk's readers announce no type and match by name | [ADR-111](../docs/decisions/ADR-111-readers-announce-no-type.md) |
| A fetch of a ROS writer's type takes 2.0 s on Lyrical | A tap fetches no type from a writer that announces a ROS type hash | [ADR-112](../docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md) |
| Message definitions per distribution | One database of Humble, Jazzy, Kilted and Lyrical; the announced hash picks the text, no hash picks Humble's | [ADR-113](../docs/decisions/ADR-113-one-message-database-for-four-distributions.md) |
| Systems kept on one host, and the env lines | The range variable gets a config on the default interface; the env lines leave out what Cyclone DDS 0.10 refuses | [ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md) |
| Fast DDS 3 announces a machine ID, not a host name | This host's machine ID reads as this host's name | [ADR-115](../docs/decisions/ADR-115-fast-dds-3-machine-id-is-this-host.md) |

Steps, in this order. The tests are in the four specs, and the tasks in [todo.md](todo.md) and [archive/distros.md](archive/distros.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, the specs, this phase and the tasks hold the slice (Task 220) | Docs only |
| `bench` | `pixi run test-distro DISTRO` starts that distribution's nodes beside roslurk (Task 221) | S1005 and S1008 pass on each distribution |
| `readers` | Node names and taps on Kilted's Fast DDS; no type fetched from a ROS writer (Task 222) | S1001 to S1004 and S1009 pass on all six |
| `hosts` | A Fast DDS 3 process of this host has this host's name (Task 223) | F1001; S1001 on Kilted, Lyrical and Rolling |
| `localhost` | The range config and the shell config (Task 224) | F1002, F1006, F12, F142; S1006, S1007 and S1012 on all six |
| `definitions` | The database of four distributions, and the notices from it (Task 225) | F1003 to F1005, F320, F906; S308, S1010, S1011 |
| `words` | The README's table, the changelog, every text that named one distribution's variable (Task 226) | F1008, F150, F907 |
| `checkpoint` | Every suite run and recorded (Task 227) | below |
| `open` | What was not measured or not fixed (Tasks 228 to 237) | each task's own |

#### Checkpoint: `distros`

- [x] `pixi run test`: 302 passed. (Task 227)
- [x] `pixi run test-distro` on `humble`, `iron`, `jazzy`, `kilted`, `lyrical` and `rolling`: 11 passed each;
  S1002 then got one run per vendor, and its two runs passed on each.
  (Task 227)
- [x] `pixi run -e bench test-slow`, the Jazzy slow suite with the `distro` tests in it: 51 passed in 477 s. (Task 227)
- [x] `pixi run -e release build`: 0 problems; the wheel is 907 536 bytes, 888 178 before. (Task 227)
- [ ] The browser tests, `pixi run e2e`: not run, another builder holds their ports. The page's code did not
  change. (Task 237)
- [ ] The owner's word on ADR-110 to ADR-115. (Task 237)

### Phase 14: `early-rows`

Status: specified and built 2026-11-30, on the branch `streaming-scan`. Modules touched: `scan`
([SPEC-scan.md](../spec/SPEC-scan.md), R1020 to R1026 and R1028), `observer` ([SPEC-observer.md](../spec/SPEC-observer.md),
R1027), `web` ([SPEC-web.md](../spec/SPEC-web.md), R1030 to R1036), `cli` ([SPEC-cli.md](../spec/SPEC-cli.md),
R1037) and one line of `snapshot` ([SPEC-snapshot.md](../spec/SPEC-snapshot.md), the versions).

The owner, on 2026-11-30: "too long before first see anything ... everytime i open website i need to wait full scan
before seeing anything." The page showed the shell row alone for the 10 s of each scan. Now the list fills while the
scan runs. Three rulings of the builder, each proposed and open for the owner:

| Decision | Ruling | ADR |
|---|---|---|
| How a caller gets the rows early | The scan reports its whole result so far, 0.25 s after each change; the scan message gets `done` and schema 2; `scan --json --stream` prints one line per result | [ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) |
| Why the shell's rows took up to 30 s, and the fix | A probe of the shell's domain on `lo` and on each physical interface with one IPv4 address, from the scan's first moment, one read-only observer each, by Cyclone's `ExternalDomainId` | [ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md) |
| How the page gets them, and what it shows before | `GET /api/scan` streams JSON lines when asked by `Accept`; `serve` remembers the last finished scan in memory; the list says `Rows from a scan N s ago` | [ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md) |

Steps, in this order. The tests are in the four specs, and the tasks in [todo.md](todo.md) and
[archive/early-rows.md](archive/early-rows.md).

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, the specs, this phase and the tasks hold the slice (Task 246) | Docs only |
| `partial` | `scan` reports its result so far; a probe yields a participant when it first sees it; Ctrl-C ends the probes at once (Task 247) | F1020, F1021, F1023, F1024, F1028 |
| `quick-look` | The scan probes the shell's domain on `lo` and each physical interface; two observers of one domain run in one process (Task 248) | F1022, F1027; S1020, S1021, S1023 |
| `stream` | The scan message at schema 2; `scan --json --stream` (Task 249) | F1025, F1026 |
| `server` | `GET /api/scan` streams, shares one run and remembers the last scan (Task 250) | F1030 to F1035; S1022 |
| `page` | The list replaces its rows per message and says how old remembered rows are (Task 251) | W1020 to W1023; B1020, B1021 |
| `words` | The README and the changelog (Task 252) | F1037 |
| `checkpoint` | Every suite run and recorded (Task 253) | below |
| `open` | The owner's word, the owner's network, and what was left open (Tasks 254 to 257) | each task's own |

Measured on 2026-11-30, bench on domain 71 up for 5 s, the shell on domain 71: the first line with the row
`dds:71:eno1` came 0.44 to 0.49 s after `roslurk scan --json --stream` started (C1020), and 0.38 to 0.53 s after the
page's request through `serve` (C1021). Before, the row came with the one document at the end of the listening time.

#### Checkpoint: `early-rows`

- [x] `pixi run test`: 361 passed, in each of ten runs. One run before them gave 1 failed, 360 passed; its name was
  not kept. Beside twelve busy loops C802 failed in three of six runs: a wall-clock threshold of the history's flush,
  which this slice did not touch. (Task 253)
- [x] `pixi run web-test`: 152 passed. (Task 253)
- [x] `pixi run e2e`: 82 passed in 1.7 min. (Task 253)
- [x] `pixi run -e bench test-slow`: 56 passed in 538 s. A first run, beside other test runs on the machine, gave 55
  passed and 1 failed: in S304 the test's own `ros2 node list` child did not end within 60 s. S304 passed alone
  and in the second run. (Task 253)
- [ ] The owner's word on ADR-121 to ADR-123, and the owner checks H1020 to H1022. (Task 254)

### Phase 15: `zenoh`

Status: specified 2026-12-01, built 2026-12-02 (Tasks 296 to 309), reviewed and fixed 2026-12-02 (Tasks 312 to
320), checkpoint passed 2026-12-02 (Task 310). Open: the owner checks and the owner's word on ADR-144 to ADR-154 (Task
311). Modules touched: `scan` ([SPEC-scan.md](../spec/SPEC-scan.md), R1100 to R1103, R1132), `observer`
([SPEC-observer.md](../spec/SPEC-observer.md), R1104 to R1117, R1133 to R1135), `snapshot`
([SPEC-snapshot.md](../spec/SPEC-snapshot.md), R1118, R1119), `doctor` ([SPEC-doctor.md](../spec/SPEC-doctor.md),
R1120), `web` ([SPEC-web.md](../spec/SPEC-web.md), R1121 to R1124, R1130) and `cli`
([SPEC-cli.md](../spec/SPEC-cli.md), R1125 to R1129, R1131). CONSTRAINTS.md gained a Zenoh floor first, in its own
commit ([ADR-148](../docs/decisions/ADR-148-constraints-a-zenoh-floor.md)).

The owner, on 2026-12-01: "orchestrate full zenoh support for roslurk ... in bev_ws". The `bev_ws` stack runs on
`rmw_zenoh_cpp` 0.2.13 (Jazzy), domain 80, with one router on `tcp/[::]:7447`; roslurk showed none of it. ADR-143,
the owner's decision, takes `zenoh` off the Parked list with the scope of ADR-058. The other rulings are the
builder's, each proposed and open for the owner:

| Decision | Ruling | ADR |
|---|---|---|
| The address | `zenoh:D` (router `127.0.0.1:7447`), `zenoh:D:HOST`, `zenoh:D:HOST:PORT` | [ADR-144](../docs/decisions/ADR-144-zenoh-address-names-one-router.md) |
| The default address | `RMW_IMPLEMENTATION=rmw_zenoh_cpp` makes it `zenoh:<ROS_DOMAIN_ID>` | [ADR-145](../docs/decisions/ADR-145-the-default-address-follows-rmw-implementation.md) |
| The graph | The liveliness tokens become one raw graph in DDS spelling; a client session with shared memory off; `open` retried every 1 s | [ADR-146](../docs/decisions/ADR-146-zenoh-tokens-become-one-raw-graph.md) |
| Taps | One plain subscriber per named topic, read through a `RingChannel` | [ADR-147](../docs/decisions/ADR-147-zenoh-taps-read-through-a-ring.md) |
| The floor | A client that declares nothing; an unchanged token set; no test on port 7447 | [ADR-148](../docs/decisions/ADR-148-constraints-a-zenoh-floor.md) |
| Processes | Host from the router's admin space, PID from `ss -H -tnp`; no PID is a normal outcome | [ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md) |
| The scan | One look at the router at `127.0.0.1:7447`, one row per domain, found by `router` | [ADR-150](../docs/decisions/ADR-150-the-scan-asks-the-local-router.md) |
| Server and page | A Zenoh hub's exclusive key is its full address; the label `zenoh:80` | [ADR-151](../docs/decisions/ADR-151-zenoh-in-the-server-and-the-page.md) |
| Doctor | `reliability` and `durability` are quiet on Zenoh | [ADR-152](../docs/decisions/ADR-152-doctor-qos-checks-are-quiet-on-zenoh.md) |
| `env` | `RMW_IMPLEMENTATION`, `ROS_DOMAIN_ID`, and `ZENOH_CONFIG_OVERRIDE` for a named router | [ADR-153](../docs/decisions/ADR-153-env-lines-for-a-zenoh-address.md) |
| Dependency | `eclipse-zenoh>=1.10,<2`, imported only when a Zenoh session opens | [ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md) |

Steps, in this order. The tests are in the six specs, the open task in [todo.md](todo.md), and the done tasks in
[archive/zenoh.md](archive/zenoh.md). A step marked "bench" needs the Zenoh bench of
[SPEC-observer.md](../spec/SPEC-observer.md): `rmw_zenohd` on 127.0.0.1:17447 and five rmw_zenoh processes on domain
71.

| Step | What works after it | Gate in one line |
|---|---|---|
| `decisions` | The ADRs, the specs, this phase and the tasks hold the slice; CONSTRAINTS.md has its Zenoh floor (Task 296) | Docs only; `pixi run test` passes |
| `address` | `zenoh:` addresses parse and print (Task 297) | F1100, F1101 |
| `graph` | Tokens become a snapshot; `ZenohObserver` on every command; the default address; `env`; the doctor; the bench (Tasks 298 to 303) | F1104 to F1110, F1118, F1119, F1120, F1125 to F1128; bench: S1106, S1108 to S1111, S1120, S1127 |
| `taps` | A page's named topics show messages and rates on Zenoh (Task 304) | F1113, F1114; bench: S1113, S1114 |
| `processes` | Host and PID of a Zenoh process (Task 305) | F1115 to F1117; bench: S1117 |
| `scan` | `roslurk scan` lists `zenoh:D` (Task 306) | F1102, F1103, F1112; bench: S1102, S1112 |
| `page` | `serve` and the page on a Zenoh address (Tasks 307, 308) | F1121, W1122, W1123, B1123, B1124; bench: S1121 |
| `docs` | The README, NOTICE, install section and CHANGELOG (Task 309) | F1129, F971, F1008, F1131 |
| `review` | The review's twelve findings fixed, its two bench questions measured (Tasks 312 to 320) | F1100, F1102, F1104, F1108, F1109, F1110, F1112, F1113, F1115 to F1117, F1121, F1132, F1133; bench: S1134, S1135 |
| `checkpoint` | Every suite run and recorded (Task 310) | below |
| `owner-checks` | The owner's stack in the page, and the owner's word on the rulings (Task 311) | H1102, H1113, H1114, H1117, H1121; H1127 optional |

Measured on 2026-12-01 before the spec, with `eclipse-zenoh` 1.10.2 against the bench (Zenoh 1.9.0) and the
owner's stack (Zenoh 1.10.1): a client session read all 64 bench tokens within 1 s and all 55 of domain 80; the
stack's router refused a client with shared memory on; with no router `open` raised in under 10 ms; after a router
restart the tokens came back in 1.05 s. The numbers left for the builder are C1102, C1107, C1110 (SIGKILL) and C1114.

#### Checkpoint: `zenoh`

- [x] `pixi run test`: 492 passed, 73 deselected in 23.00 s. (Task 310)
- [x] `pixi run web-build`: built in 223 ms. (Task 310)
- [x] `pixi run web-test`: 178 passed, in 31 files. (Task 310)
- [x] `pixi run e2e`: 109 passed in 2.1 min. (Task 310)
- [x] `pixi run -e bench test-slow`, the Zenoh tests included: 73 passed in 704.81 s. A first run gave 72 passed and
  1 failed: S1135, new in the same day, counted the token samples of its first client in its held window; the test
  now names each client's tokens (Task 320). No bench process was left and nothing listened on 17447. (Task 310)
- [ ] The owner's word on ADR-144 to ADR-154, the CONSTRAINTS.md floor, and the owner checks of Task 311

## Risks and Mitigations

| Module | Risk | Impact (cost if it bites) | Mitigation | Status |
|---|---|---|---|---|
| `web` | A real robot keeps every node in the root namespace | Groups do not help; the picture is flat and dense | Focus fade still works. Record what H3 shows. Grouping by process is planned in `readable-graph` | seen 2026-11-21 on the live system `dds:77`: all 24 nodes in the root namespace, in 9 processes. H3 in [todo.md](todo.md) Task 14 still open |
| `web`, `snapshot` | The 300-node fixture is denser or sparser than a real graph | Thresholds pass on the fixture and fail on a robot | H3 on a real system; record its layout time from `window.__roslurk` | open. The generator puts 70% of subscribers in the publisher's namespace, not the planned 75%, so the fixture has slightly more cross-group edges and its layout and bundle numbers read a little pessimistic |
| `observer` | Polling 6000 endpoints every 200 ms is slow in Python | High CPU in the backend | C2 measures the bench. [ADR-010](../docs/decisions/ADR-010-poll-alive-set.md) names the fix: gate the full read on unread samples | measured on 2 nodes only: C2 1.66 ms mean tick, 1.76 ms after the `lo` change. The cost at 300 nodes is not measured |
| `observer` | A hard-killed Fast DDS node stays visible until its lease ends | A dead node shows for up to about 20 s | C1 measures it. `timeline` marks a node stale when its process on roslurk's own host has ended ([ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md), R810); `watch` prints the time roslurk saw the change | measured: C1 20.1 s (threshold under 25); spike 7: 20.1 s Fast DDS, 10.0 s Cyclone DDS; `/proc/PID` gone after 0.5 s |
| `web` | elkjs does not run under vitest | W13 and W14 cannot run in Node | Run them in Playwright instead | resolved 2026-11-19: elkjs runs in Node under vitest |
| `observer`, `scan` | Other DDS traffic on the test domains 71 to 73 | Slow tests see extra nodes | Tests assert on named nodes, not on totals, except S1 | open |
| `scan` | A host has more than 20 interfaces, so a socket cannot join every one | A system on a skipped interface is not heard | Physical interfaces and `lo` join first. The listening line names the skipped ones | open |
| `scan` | A probe runs on a domain where another roslurk process already watches | Two read-only participants on one domain | None needed: each is read-only and takes no participant index | open |
| `cli` | The text layout changes after users write scripts against it | Broken scripts | The README says: scripts use `--json`. The JSON has a schema number | open |
| `scan` | `ss` output differs on another iproute2 version | The port-pair rule finds nothing | `local_domains` is one pure function with a test. The not-checked line covers a missing `ss` | open |
| `scan` | A second host behaves differently | Wrong host counts or missed processes | H104. The README says "tested on one host" | open; H104 in [todo.md](todo.md) Task 1 |
| `scan` | Two temporary ports of one process form a pair by chance | A probe on an empty domain, which finds nothing | A probe result with no participant adds no row | open |
| `observer` | A writer announces its XTypes type, so a tap with the placeholder layout matches nothing; `AllowTypeCoercion` did not help in the spike | A busy topic reads as silent | Closed 2026-11-23: the tap reads with the writer's own type, fetched from the writer (R338, S310, ADR-069); a failed fetch still reads `no match` (B304) | closed (`inspect`) |
| `observer`, `web` | A best-effort tap misses messages on a real network | A rate reads low; a large message may never arrive whole | The page says the rate is what roslurk receives (R326); H303, optional, records the gap on a second host | open (`inspect`) |
| `observer`, `web` | Every spike number is from one host over loopback | The default caps fit the bench, not a robot on Wi-Fi | The caps are `serve` options; C301 records `serve`'s CPU at the cap; H302 records it on the owner's system; the byte cap of 4 MB/s is a guess until then | open (`inspect`) |
| `cli` | A Fast DDS node's endpoints show with no node before its name arrives | `watch` prints a link line with `?`, then the node's line | Spike 7 saw 3.1 s once, at the first start of a run. H702 looks for it on a live system; a claim rule in `diff` is the fix | open (`trace`) |
| `cli` | The 300-node fixture is denser than a real graph: 288 of 300 nodes sit on a cycle | `graph --down all` prints 197 lines on the fixture; the numbers read pessimistic | 20 rows per section, then a count; H701 reads the text on a live system | open (`trace`) |
| `cli` | A restart reads as `second process` for up to 20 s | A user takes a restart for a duplicate launch | The second line, `process gone`, follows when the lease ends; `timeline`'s stale mark shortens it on roslurk's host | open (`trace`) |
| `web`, `snapshot` | The history holds full snapshots | 65 MB for 1000 snapshots of 300 nodes; more for a larger graph | A count cap and a 128 MB byte cap ([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md)); `--history 0` turns it off | open (`timeline`) |
| `web` | A node in a container has a PID of another namespace | It is never marked stale: the 20 s gap stays | A PID is trusted only after `serve` saw it alive ([ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)). Not tested | open (`timeline`) |
| `web` | The page's own RIHS01 code has a bug | Every checked decode is refused | W307 checks it against the 203 hashes of the bench install | open (`inspect`) |

## Open Questions

The questions run in the order of the slices they block, the next slice first. Each heading names that slice.

### W14 layout rule (answered)

**Answered 2026-11-21:** option 2, first attempt. Containers of groups stand in data-flow columns; only containers of
nodes go to ELK ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)). W14 moved 9 of 300 boxes, 3.0%; the
25-namespace diagnostic gave median 2.0%, max 3.7%, 25 of 25 under 10%. W14 is a normal test again. The facts that led
there follow.

W14 adds `/perception/unit0/node_new` to the fully expanded 300-node view and counts the node boxes that moved more
than 180 px. R31 bounds that share under 10% ([../CONSTRAINTS.md](../CONSTRAINTS.md)). Both edge rules miss it:

| Edge input to ELK | Moved | Result |
|---|---|---|
| Proxy edges between the children of the shared container ([ADR-017](../docs/decisions/ADR-017-proxy-edges.md)) | 156 of 300, 52.0% | fail |
| Fallback: each edge in the deepest container that holds both ends, no proxies (the spike 2 input) | 36 of 300, 12.0% | fail |

The bound was not changed. `web/src/layout.ts` holds the fallback rule. W14 runs as `test.fails`, so the suite stays
green and flags W14 the day it passes. It still prints its percentage, and it goes back to `test()` once the rule is
settled.

Diagnostic, not a gate: the same add repeated in each of the 25 namespaces (the script is kept outside the repo).

| Rule | Median moved | Min | Max | Namespaces under 10% |
|---|---|---|---|---|
| Deepest container | 3.3% | 0.0% | 100.0% | 20 of 25 |
| Proxy edges | 32.0% | 1.0% | 100.0% | 10 of 25 |

Every miss over 10% moves whole top-level groups as rigid blocks, 48 or 60 nodes at a time. When one group grows,
the root-level layout shifts or reorders its neighbours. Within a group, movement stays small. `/perception/unit0`,
the first namespace, is one of the five misses; `/perception/unit1`, for example, gives 8.0%. Picking a passing
namespace would game the test, so W14 keeps `/perception/unit0`.

Options put to the owner:

1. Change the stability target: for example, measure moves relative to each node's top-level group, or bound the
   median over all namespaces. This changes R31 and the 10% threshold in [../CONSTRAINTS.md](../CONSTRAINTS.md).
2. Keep R31 and make the root level stable, for example a fixed root arrangement that grows away from its
   neighbours. This is new design work, and it is unmeasured.
3. Finish the rest of `skeleton` step 5 now (connection, canvas, B1, B2, C3) with W14 as a recorded failure, and
   settle the rule before `clickable-graph` step 1.

The owner chose option 3 at the `skeleton` step 5 gate (commit `bf479a6`). On 2026-11-21 the owner ruled again:
W14 no longer blocks `clickable-graph` step 1. After step 1, the builder spends a bounded effort, two attempts at most,
on option 2, and never takes option 1. If W14 still fails, it stays `test.fails` and both new numbers go here and in
[../spec/SPEC-web.md](../spec/SPEC-web.md) Q1. Task 2 ([todo.md](todo.md)) and Task 3
([archive/clickable-graph.md](archive/clickable-graph.md)) keep the 10% bound.

Seen on the `skeleton` step 5 page: with the fallback rule the top-level groups stack in one column with no regard to
data flow, so the `/camera/driver` to `/perception/detector` edge crosses the `demo` group. Any fix for W14 should
also order the top level by data flow.

### Which slice comes after `find-and-look` (blocks slice 4)

The owner decides whether the clickable UI (`clickable-graph`) or `roslurk doctor` (`doctor`) comes next. [ADR-003](../docs/decisions/ADR-003-first-cli-slice.md), which picked
`find-and-look`, calls `doctor` "the strongest reason to install". This plan and [todo.md](todo.md) put
`clickable-graph` first.

### Default port (for `networks`)

roslurk's default port 8765 is also the default of `foxglove_bridge`, which runs on the owner's machine. `serve` then
fails with "address already in use". `skeleton` kept 8765 (R21). The `networks` spec makes 8767 the default, a
builder's ruling for the owner to accept ([ADR-063](../docs/decisions/ADR-063-default-port-8767.md), proposed).
Until it is built, every demo passes `--port 8767`.

### Decided in their slice, not before

| Slice | Open decision | Where it stands |
|---|---|---|
| `skeleton` | Wire schema fields. Snapshot data model, with one service object for both transports. Bind address (default `127.0.0.1`). How the collapsed view draws edges between groups | Decided before `skeleton` started and built in its steps 1 to 4: wire schema version 1 and the data model ([SPEC-snapshot.md](../spec/SPEC-snapshot.md)); bind `127.0.0.1` (R21, [SPEC-web.md](../spec/SPEC-web.md)); bundles between collapsed groups ([ADR-019](../docs/decisions/ADR-019-bundle-collapsed-ends.md)). Only the DDS observer fills the service object so far; a Zenoh fill is untested |
| `inspect` | How to decode messages without rclpy, and where the message definitions come from. How to count a rate without decoding. How the page names the clicked and visible topics to the server (R19 and ADR-001 forbid any page message today). The wire schema for messages and rates. The rate budget numbers. Focus mode and hub drawing | Decided 2026-11-22 by the owner ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) to [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)); the wire is in [SPEC-snapshot.md](../spec/SPEC-snapshot.md) (Inspect messages); a rate counts received bytes, no decode (R303). Focus: R215 of `readable-graph`. Hub drawing: the bus rows of R202. The builder's rules for the gaps are Q12 of [SPEC-web.md](../spec/SPEC-web.md), open for the owner |
| `networks` (was `networks-and-zenoh`) | Scan behaviour under Discovery Server. Systems bound to `lo` have a tested answer: an observer bound to `lo` with a `localhost` peer ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)). Default interface picks: all interfaces, or physical NICs only (docker and tailscale are virtual). One participant on every picked interface, or one per interface to tell apart two systems with the same domain ID. How a pick reaches the backend: in `skeleton` and `clickable-graph` the browser sends nothing. Whether Cyclone accepts a new config for a domain in a running process, or each config needs its own child process | Decided 2026-11-22 by the owner ([ADR-059](../docs/decisions/ADR-059-address-in-the-url.md) to [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md)) and spike 5: name the server, read neither; the form checks physical interfaces and `lo` (Q13 of [SPEC-web.md](../spec/SPEC-web.md)); one row per reach group; one observer per address; the URL names the address; one process holds one config per domain at a time, and a closed domain takes a new one |
| `trace` | Which links count; which paths; what a restart is; how fine a change is; what `watch` prints first; the exit codes of `diff` and `wait` | Decided 2026-11-29 by the owner ([ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) to [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)) and spike 7. The builder's rules for the gaps are in [SPEC-cli.md](../spec/SPEC-cli.md) and [SPEC-snapshot.md](../spec/SPEC-snapshot.md), open for the owner |
| `timeline` | Memory or a file; where the history lives and its limits; one schema version or one per message; what a past view does with the live parts; how a stale node looks | Decided 2026-11-29 by the owner ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) to [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)). Open until `trace` is built: the points under "What waits on `trace`" in [SPEC-web.md](../spec/SPEC-web.md). The builder's rules are Q15 there |
| `release` | Node-to-PID mapping for rmw_zenoh. DDS nodes already carry a PID in discovery | Parked with `zenoh` on 2026-11-30 ([ADR-058](../docs/decisions/ADR-058-networks-next-zenoh-parked.md)): roslurk read no Zenoh graph. Specified in `zenoh` on 2026-12-01: the router's admin space and `ss -H -tnp` ([ADR-149](../docs/decisions/ADR-149-zenoh-processes-from-the-routers-admin-space.md)), proposed |
| `zenoh` | The address, the default address, how tokens become a graph, taps, the floor, processes, the scan, the page, doctor, `env`, the dependency | ADR-143 decided by the owner on 2026-12-01; ADR-144 to ADR-154 proposed by the builder, open for the owner (Task 311) |

## Parallelization Opportunities

Parallel work starts only after `clickable-graph` fixes the wire schema. Until then, work runs one slice at a time.
The wire schema is fixed when F22 checks [../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md) against the
dataclasses ([archive/clickable-graph.md](archive/clickable-graph.md) Task 12). That task changes no product
code, so doing it early would open parallel work sooner.

Work that touches no code may run beside any slice now: the owner checks H101 to H104 (Task 1) and the W14 decision
(Task 2).

After the wire schema is fixed:

- **Safe to parallelize:** backend slices and frontend slices that keep the wire schema as it is. For example,
  `doctor` and `trace` (`cli.py`, `query.py`, `text.py`) beside `clickable-graph` step 1 or `inspect` (`web/`).
  Inside `inspect`, step `panel` (`web/` only) may run beside `taps` (`src/roslurk/`).
  Tests for built features. Docs.
- **Must be sequential:** a change to the wire schema. It lands alone, in SPEC-snapshot.md and the fixtures
  (`pixi run goldens`) first, and the readers follow. The `clickable-graph` step 1 tasks also run one at a time,
  because they share `App.tsx` and `GraphCanvas.tsx`.
- **Needs coordination:** `networks` feeds the scan result to the browser's systems list, so the scan JSON
  contract in [SPEC-scan.md](../spec/SPEC-scan.md) comes first; it is written (R406), and step `groups` writes its
  fixture before the page reads it. `inspect` adds rates and messages; their contract is
  written (Inspect messages in [SPEC-snapshot.md](../spec/SPEC-snapshot.md)), and steps `messages` and `rates` need
  step `wire` built first.

## Parked

These have no design and no date. Promote one by adding a phase.

- A Fast DDS super-client observer that reads a system behind a Discovery Server
  ([ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md)).
- Two systems on one domain open at once in one `serve`, with one child process per address
  ([ADR-059](../docs/decisions/ADR-059-address-in-the-url.md)).
- Styles B and C of [ADR-043](../docs/decisions/ADR-043-port-cards.md): a linked topic as its own named pill, and one
  line per node pair with names on the line ([ADR-051](../docs/decisions/ADR-051-park-styles-b-and-c.md)).
- More QoS policies in the snapshot for `doctor`: deadline, liveliness kind and lease, ownership. Spike 6 showed that
  each blocks a pair, and that z1 sets none ([ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md)).
- More `doctor` checks: a reader whose writer runs on another domain the scan sees (spike 6 saw `/b2_viser_remote`
  read seven b2 topics on domain 0 while b2 was off); a service client with no server; one type name with two
  definitions. A `doctor` line in the bare summary. An ignore file named on the command line
  ([ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md)).
- Expected-versus-actual graph check (`roslurk check`), with a failing exit code for CI.
- Topic rates in the CLI. greenwave_monitor already does this well; roslurk may hand over to it ([ADR-034](../docs/decisions/ADR-034-rates.md)).
- A ROS package and a `ros2 eye` command, next to the standalone program.
- A terminal dashboard.
- Process stats (CPU, memory) for local nodes.
- Services drawn as edges, and service links in `roslurk graph` and `path`
  ([ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md)).
- Longer paths than the shortest in `roslurk path`; a hold-back for a flapping node in `roslurk watch`; `wait` for a
  subscriber.
- A per-host agent for process info on remote machines.
- Bag or trace replay.
- TF tree view.
- Rust backend.
- License choice (needed before the public release). Proposed 2026-11-30: Apache-2.0
  ([ADR-100](../docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md)); the owner's word is open.

## How to build

### Commands

Run every command from the repository root. Set up with pixi only: no conda, no system Python, no pip, no global
npm install.

| Check | Command | Expected |
|---|---|---|
| The environment installs | `pixi install && pixi run web-install` | exit code 0 |
| Fast Python tests pass | `pixi run test` | every test passes (101 on 2026-11-21) |
| Web unit tests pass | `pixi run web-test` | every test passes (56 on 2026-11-21, `readable-graph` step 2, after 11 retired tests); no expected fail is left |
| The page builds | `pixi run web-build` | `web/dist/index.html` exists |
| Browser tests pass | `pixi run e2e` | every test passes; it builds the page first |
| Slow tests pass on real nodes | `pixi run -e bench test-slow` | every test passes (16 on 2026-11-21, run as `env -u CYCLONEDDS_URI pixi run -e bench test-slow`) |
| Fixtures match the generator | `pixi run goldens`, then `git diff --stat tests/fixtures` | no change |
| No bench process is left | `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp\|action_tutorials_cpp)"` | `0` (the bracket keeps `pgrep` from counting its own shell) |
| The backend imports no ROS | `grep -rnE "import (rclpy\|rosidl\|rcl_)" src/` | no line |
| No personal address is committed | `git log --format='%ae %ce' \| sort -u` | only `mn297@users.noreply.github.com` |
| No `--domain` or `--iface` option exists | `git grep -n "\-\-domain\|\-\-iface" -- src` | no line |
| The summary fits a screen | `pixi run roslurk --from tests/fixtures/snapshot_300.json; echo $?` | at most 20 lines; `0` |
| `ls` filters | `pixi run roslurk ls '/topic_1*' --type PointCloud2 --from tests/fixtures/snapshot_300.json \| head -1` | `TOPICS 25` |
| `show` prints one block | `pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json` | a `topic /chatter` block |
| No match exits 1 | `pixi run roslurk ls nosuch --from tests/fixtures/snapshot_small.json; echo $?` | `1` |
| `graph` prints who feeds what | `pixi run roslurk graph /perception --from tests/fixtures/snapshot_small.json` | 3 nodes, 2 links; `0` |
| `path` finds a path | `pixi run roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json` | `2 hops  1 path`; `0` |
| `diff` of equal snapshots exits 0 | `pixi run roslurk diff tests/fixtures/snapshot_small.json tests/fixtures/snapshot_small.json; echo $?` | one header line of zeros; `0` |
| `watch` refuses a file | `pixi run roslurk watch --from x; echo $?` | the `--from does not apply` line; `2` |
| `wait` gives up | `pixi run roslurk wait /nosuch --on 71 --timeout 2; echo $?` | the `still missing` line; `1` |
| The passive scan runs | `pixi run roslurk scan --seconds 3 --passive; echo $?` | a table or only the not-checked line; `0` or `1` |
| `--record` never overwrites | `pixi run roslurk serve --on 71 --record README.md; echo $?` | the `README.md exists; name a new file` line; `2` |
| A past snapshot answers by `seq` | `pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8792`, then after 4 s `curl -s 'http://127.0.0.1:8792/api/snapshot?seq=1'` | the first frame's snapshot, 5 nodes |

Start the bench by hand (a Fast DDS talker and a Cyclone listener; Ctrl-C or `kill` stops them):

```sh
pixi run -e bench python -m tests.slow.bench up --domain 71
```

Serve the fake source or a bench domain on the demo port:

```sh
pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767
pixi run roslurk serve --on 71 --port 8767
```

### Rules

1. Bench nodes run on domains 71, 72 and 73 only. Never start a node or a participant on domain 0, where the
   owner's live simulation may run, or on 77, where the owner's b2 simulation runs bound to `lo`. `roslurk scan` may
   observe any domain, since it is read-only; tests assert on domains 71 to 73 only. Stop only the processes the
   tests started.
2. Demos use port 8767. The owner's `foxglove_bridge` holds 8765, roslurk's default port. The browser tests start
   their own servers on ports 8799 (`scenario_small.json`) and 8798 (`scenario_300.json`), and from `inspect` 8797
   (`scenario_inspect.json`).
3. Write tests first, see them fail, then write the code. Keep every test id and requirement id
   ([../CONSTRAINTS.md](../CONSTRAINTS.md)).
4. Touch only the files that the task lists under "Files likely touched". If a task needs another file, write the
   reason under the task first. `pixi.lock` and `web/package-lock.json` are always allowed; commit them.
5. If a check fails twice for the same cause, stop and report with the output. Do not weaken a test or a threshold.
6. Write code comments and docstrings as present facts about the code. Do not cite a spec, a task, a step number or
   a date in them.
7. Do not run an owner check (an H id) yourself, and never check its box. Prepare the commands and hand over.
8. Git identity and every author field: `mn297` and `mn297@users.noreply.github.com`. Before each commit, check that
   the staged diff holds no other address, no real host name and no user name. In output pasted into a doc,
   replace the host name with `robot`.

### Resume and record

[todo.md](todo.md) carries the build state:

- A fresh session reads [todo.md](todo.md) and starts at the first unchecked box.
- Check a box only after you saw the output that proves it.
- Write each measured number, with its date, into the measurements table of the module spec.
- Write a ruling (a call the spec did not make) under its task, with its cost if wrong. A ruling that binds later
  work becomes an ADR in [../docs/decisions/](../docs/decisions/README.md).
- Commit after each task passes its verification.
- At a checkpoint, report the test counts, the measurements, every ruling with its cost if wrong, and the owner
  commands with the result you expect for each.

## Wish list map

The owner's original wish list, line by line:

| Wish, in the owner's words | Delivered by | Status |
|---|---|---|
| best ros graph viewer | Every slice. `skeleton` and `clickable-graph` (browser) and `find-and-look` (CLI) give the first usable version | `find-and-look` built; `skeleton` done, `clickable-graph` next |
| god eye view | `skeleton`: one live graph of a whole domain, grouped by namespace. `networks`: every DDS system in reach in the browser's systems list | specified 2026-11-22 |
| inspire from ros2graph_explorer | Used as a feature checklist only, no copied code ([ADR-004](../docs/decisions/ADR-004-fresh-code.md)) | applies to every slice |
| rewrite everything cleanly | Fresh code from `skeleton` step 1 on ([ADR-004](../docs/decisions/ADR-004-fresh-code.md)) | applies to every slice |
| clean data model, modules, principal engineering level | `skeleton`: the snapshot model and the wire schema ([SPEC-snapshot.md](../spec/SPEC-snapshot.md), [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)); five modules ([../spec/capability-map.md](../spec/capability-map.md)) | built; the wire schema document is `clickable-graph` step 2 |
| find what libraries, technologies out there best for visualization... | `spikes`, spike 2: ELK.js and React Flow ([ADR-015](../docs/decisions/ADR-015-elk-and-react-flow.md), [../docs/research/spikes.md](../docs/research/spikes.md), [../docs/research/discovery.md](../docs/research/discovery.md)) | done |
| see all nodes, topics, types, rates dynamically | Nodes, topics and types live: `skeleton` (browser) and `find-and-look` (CLI). Rates: `inspect`, for the topics in the canvas window inside a budget ([ADR-055](../docs/decisions/ADR-055-rate-budget.md)). Rates in the CLI are parked ([ADR-034](../docs/decisions/ADR-034-rates.md)) | nodes, topics, types built; rates specified 2026-11-22 |
| observability/awareness across all modality of dds, zenoh, cyclone, fast dds | Fast DDS and Cyclone DDS: `skeleton` observer and `find-and-look` scan. Fast DDS Discovery Server: `networks` names it and the domains it hides. Zenoh: `zenoh` (phase 15) | DDS built; Discovery Server specified; Zenoh specified 2026-12-01 |
| we can see/know which domain and modality has things going on and choose that | `find-and-look`: `roslurk scan` and `--on ADDR`. `networks`: the browser's systems list. Zenoh rows: `zenoh` (R1102, R1123) | CLI built; browser specified 2026-11-22; Zenoh rows specified 2026-12-01 |
| god eye view | `networks`: scan and networks in one systems list. Zenoh: `zenoh` | specified 2026-11-22; Zenoh specified 2026-12-01 |
| click inspect nodes, it will show files, process, any other information | `inspect`: clicking a node opens a panel with its process, PID, host, topics, QoS and services. `release`: executable and files of local nodes. Remote process info and process stats are parked | specified 2026-11-22 |
| click on edges and panel appear with live data | `inspect`: a click on a line or a row shows the topic's live messages | specified 2026-11-22 |
