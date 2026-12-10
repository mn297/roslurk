# Start here

roslurk shows the live graph of a ROS 2 system (nodes, topics, who talks to whom) without joining it as a node.
It reads DDS (Fast DDS, Cyclone DDS) and rmw_zenoh systems, and prints text and JSON or draws a browser page.

## Where things live

| What | Where |
|---|---|
| What every change must pass | [CONSTRAINTS.md](CONSTRAINTS.md) |
| Every decision, by id (`ADR-052`) | [DECISIONS.md](DECISIONS.md) |
| The six modules and how data flows through them | [spec/capability-map.md](spec/capability-map.md) |
| The rules of one module | `spec/SPEC-<module>.md`: `snapshot`, `observer`, `scan`, `doctor`, `web`, `cli` |
| The slices in order, parked work, how to build | [tasks/plan.md](tasks/plan.md) |
| The open tasks, with how to verify each | [tasks/todo.md](tasks/todo.md) |
| Fast tests; slow tests on real ROS nodes | `tests/`; `tests/slow/` |
| The Python backend and the CLI | `src/roslurk/` |
| The browser page; its unit tests; its browser tests | `web/src/`; `web/src/*.test.ts`; `web/e2e/` |

## Slices

A slice is one piece of work that ships and gets checked on its own: spec, tasks in `tasks/todo.md`, build
test-first, owner checks, then marked done in `tasks/plan.md` and here. They run in this order:

| Slice | State | What it delivers |
|---|---|---|
| `spikes` | done | discovery without ROS; the layout engine |
| `skeleton` | done | a browser shows a live graph of one DDS domain |
| `find-and-look` | built, owner checks open | `roslurk scan`, `env`, `ls`, `show` in the terminal |
| `clickable-graph` | built, owner checks open | fold groups, fade, labels, theme in the browser |
| `readable-graph` | built, owner checks open | every topic name and node fact with no click; settings; tiles |
| `inspect` | built, owner checks open | click a node or topic: panel, live messages, rates |
| `networks` | built, owner checks open | the systems list in the browser; one row per reach group |
| `doctor` | built, owner checks open | flag wiring mistakes: QoS mismatch, two types, duplicates |
| `groundwork` | done | split glue code, delete the dot view, a crash exits 2 |
| `trace` | built, owner checks open | who feeds what; watch the graph change |
| `timeline` | built, owner checks open | scrub back to the graph before a node died |
| `release` | built, owner checks open | `pip install roslurk`, local programs; the publish steps are open |
| `distros` | built, owner checks open | Humble, Iron, Jazzy, Kilted, Lyrical and Rolling, each measured |
| `early-rows` | built, owner checks open | the systems list fills while the scan runs |
| `zenoh` | built, owner checks open | read an rmw_zenoh system, such as `zenoh:80` |
| `service-call` | built, owner checks open | call a service by hand from the page |
| `goals` | built, owner checks open | click an action: its live goals, their status and duration, and each message's age |
| `tf-tree` | built, owner checks open | a TF tab: every transform, who writes it, what feeds that writer, and its faults |
| `unitree-msgs` | built, owner checks open | a Unitree robot's ROS 2 topics decode with no `--msgs` |

## What comes next

Each item is in [tasks/todo.md](tasks/todo.md):
- The slice `goals`: Tasks 340 to 345.
- The slice `tf-tree`: Task 351.
- The slice `unitree-msgs`: Task 353.
- The owner checks on live systems: H101 to H104 (Task 1), H1 to H3 (Task 14), H301 to H304 (Tasks 64, 88, 95),
  H401 to H404 (Tasks 85, 93), H501 and H502 (Task 107), H701 and H702 (Task 152), H801 and H802 (Task 171), H1020
  to H1022 (Task 254), the `zenoh` checks (Task 311) and H1140 (Task 321). H201 and H202 have no task; SPEC-web holds them.
- The owner's word on each Proposed ADR in DECISIONS.md. A task that holds one has an `(owner)` box.
- `release`'s publish steps: Tasks 188, 189, 191 and 193.
- What the release audit left open: Tasks 239 to 244.
- What `distros` left open: Tasks 228 to 236 and 238.
- What `early-rows` left open: Tasks 255 to 257.
- What the README's GIFs left open: Tasks 263 to 265.
- A `zenoh` risk for the owner: a burst of token changes holds its sender (SPEC-observer, Known risks).

## Ids

Ids are never reused or renumbered. A test's name carries its id: `test_f150_readme_names_every_command`.

| Letter | Kind | Runs with |
|---|---|---|
| R | requirement of a spec | none |
| F | fast test, no network | `pixi run test` |
| S | slow test on real ROS nodes, domains 71 to 73 | `pixi run -e bench test-slow` |
| W | web unit test | `pixi run web-test` |
| B | browser test | `pixi run e2e` |
| C | measurement: a number recorded against a threshold | the test that records it |
| H | owner check: needs the owner's eyes, system or shell | the owner, by hand |
| U | use case of the CLI, cited as the reason for a rule | none |
