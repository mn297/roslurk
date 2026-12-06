# Constraints

Last reviewed: 2026-11-21 by mn297

This file is the quality bar for every change. Read it before writing code. Do not weaken it to make a change pass.
A change to this file goes in its own commit, never in the commit of the feature that failed against it.

## Floor (always enforced, no setup required)

- **Observe by default; a feature may act.** As built, roslurk adds no node and no topic to the system it watches,
  and publishes on none (ADR-001). It subscribes in `roslurk serve`, to the topics an open page names, while the page
  names them, best effort, with no node and inside the rate budget (ADR-052, ADR-055); the status tap of a selected
  action is reliable and transient local, so it gets the array its writer keeps (ADR-160). It calls a service in
  `roslurk serve` when a user presses Call in an open page, once per press, and its request writer and reply reader
  live only for that call (ADR-155). This is what the slow tests below check, not a limit on features: a feature that
  adds a node, a publisher, a subscription or a call edits this line and the tests that name the old behaviour.
- **No participant index.** Every DDS observer runs with `ParticipantIndex none`, so it never takes one of the watched
  system's slots (ADR-012). A Zenoh session has no participant
  index; the next rule binds it.
- **Zenoh: a client that declares nothing, by default.** A feature may declare what it needs and then edits this
  line. As built, on a Zenoh system every session roslurk opens is a client session
  (`mode` `client`). It declares no liveliness token, no publisher and no queryable, and it makes no `put`. It reads
  only the liveliness tokens under `@ros2_lv/**`, with a liveliness subscriber or a query, and the router's admin
  space (`@/*/router`), with a query. A service call a user asks for is one query on that service's key
  (ADR-155). A selected action's status tap sends one query on `<key>/@adv/**` when it opens, for the sample
  rmw_zenoh keeps (ADR-160). It subscribes to topic data only in `roslurk serve`, only to the topics an open
  page names, only while the page names them, with one plain subscriber per topic whose samples go into a bounded
  ring that drops its oldest sample, inside the rate budget
  (ADR-148).
- **No copied code** from `third_party/ros2graph_explorer/` (ADR-004).
- **Test ids stay stable.** A test name cites its spec id (`test_f150_...`, `'W14 ...'`). Never reuse or renumber an id.
- **No new suppression comments:** `@ts-ignore`, `@ts-expect-error`, `# noqa`, `# type: ignore`.
- **No skipped, `xfail` or deleted tests** without an entry under Exceptions and a reason in the commit message.
- **No secrets and no personal email address** in source, docs or git metadata. Author fields use
  `mn297@users.noreply.github.com`.
- **Test domains are 71 to 73.** Tests never use domain 0 or 77, and never talk to a Zenoh router on port 7447: the
  owner's live systems may run there.
- **This file does not get weakened to make a change pass.**

## Enforced with numbers

| Dimension | Rule | Checked by | Runs at |
|---|---|---|---|
| Python tests | every fast test passes | `pixi run test` | every change |
| Web types | zero type errors | `pixi run web-build` (runs `tsc --noEmit`) | every web change |
| Web unit tests | every test passes; `test.fails` only as listed under Exceptions | `pixi run web-test` | every web change |
| Browser tests | every Playwright test passes | `pixi run e2e` | every web change |
| Read only on a real domain | with no topic asked for, the watched system shows no new node and no new subscription (S1) | `pixi run -e bench test-slow` | every observer or scan change |
| Calls only by hand | with a page open and no Call pressed, the watched system shows no client on any service; one press gives the server one request, and after the reply no client is left (S1140 on DDS, S1141 on Zenoh) | `pixi run -e bench test-slow` | every observer or server change |
| Named topics only | while a page names a topic, the watched system shows no new node and one more subscription on it: best effort, but reliable and transient local on the status topic of a selected action; 10 s after the page lets go, that subscription is gone (S301 on the observer, S304 and S1202 through `serve`) | `pixi run -e bench test-slow` | every observer or server change |
| Read only on a Zenoh system | with no topic named (S1111) and with a topic named (S1114), the liveliness token set of the watched system is the same as before roslurk attached, and `ros2 node list` on `rmw_zenoh_cpp` shows no new node | `pixi run -e bench test-slow` | every Zenoh observer, scan or server change |
| Rate budget | the topics `serve` counts for the canvas window stay under `--rate-msgs` (default 5000 msg/s), `--rate-bytes` (default 4 MB/s) and 200 readers; `--no-subscribe` opens none (F309, F310) | `pixi run test` (`tests/test_budget.py`, `tests/test_server.py`) | every server change |
| Query speed | `ls --type PointCloud2` on the 300-node fixture takes under 1.0 s, in process (C101) | `pixi run test` (`tests/test_cli.py`) | every change |
| Program text | everything roslurk prints is ASCII (ADR-029) | `pixi run test` (`tests/test_cli.py`) | every change |
| Exit codes | 0 found, 1 found nothing, 2 could not run (ADR-028) | `pixi run test` | every change |
| README | names every command, the three address forms and the three exit codes (F150) | `pixi run test` (`tests/test_readme.py`) | every change |

## Measured, not yet enforced

These are the layout thresholds of the `skeleton` and `clickable-graph` slices, approved by the owner. A test records
each number, but no test fails on it yet.

| Metric | Threshold | Today | Recorded by |
|---|---|---|---|
| Layout time, 300 nodes, all groups collapsed | 300 ms | 91 ms on the card page folded by namespace (C4, 2026-11-21) | `pixi run e2e` |
| Layout time, 300 nodes, all groups expanded | 2000 ms | 24 ms on the card page, full view (C3 and C202, 2026-11-21) | `pixi run e2e` |
| Node boxes moved when one node is added to the expanded 300-node view | under 10% | 2.7% (W14, on the card view with namespace frames; 3.0% on the dot view, 2026-11-21); 2.7% with cards (C204); 2026-11-26 | `pixi run web-test` |
| Scale target | about 300 nodes and 1000 topics | the 300-node fixture | fixtures |

## Exceptions

None open. A test deleted for good leaves its id in its spec's `Retired ids (never reuse)` line and needs no row here.

| ID | Rule | Path | Reason | Owner | Expires |
|---|---|---|---|---|---|
