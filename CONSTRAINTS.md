# Constraints

Last reviewed: 2026-11-21 by mn297

This file is the quality bar for every change. Read it before writing code. Do not weaken it to make a change pass.
A change to this file goes in its own commit, never in the commit of the feature that failed against it.

## Floor (always enforced, no setup required)

- **Observe only.** roslurk adds no node, no topic, no publish, no service call and no parameter set to the system it
  watches ([ADR-001](docs/decisions/ADR-001-observe-only.md)). It subscribes only in `roslurk serve`, only to the
  topics an open page names, only while the page names them, best effort, with no node and inside the rate budget
  ([ADR-052](docs/decisions/ADR-052-subscribe-to-named-topics.md),
  [ADR-055](docs/decisions/ADR-055-rate-budget.md)). No other command subscribes.
- **No participant index.** Every DDS observer runs with `ParticipantIndex none`, so it never takes one of the watched
  system's slots ([ADR-012](docs/decisions/ADR-012-no-participant-index.md)). A Zenoh session has no participant
  index; the next rule binds it.
- **Zenoh: a client that declares nothing.** On a Zenoh system every session roslurk opens is a client session
  (`mode` `client`). It declares no liveliness token, no publisher and no queryable, and it makes no `put`. It reads
  only the liveliness tokens under `@ros2_lv/**`, with a liveliness subscriber or a query, and the router's admin
  space (`@/*/router`), with a query. It subscribes to topic data only in `roslurk serve`, only to the topics an open
  page names, only while the page names them, with one plain subscriber per topic whose samples go into a bounded
  ring that drops its oldest sample, inside the rate budget
  ([ADR-148](docs/decisions/ADR-148-constraints-a-zenoh-floor.md)).
- **No copied code** from `third_party/ros2graph_explorer/` ([ADR-004](docs/decisions/ADR-004-fresh-code.md)).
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
| Named topics only | while a page names a topic, the watched system shows no new node and one more best-effort subscription on it; 10 s after the page lets go, that subscription is gone (S301 on the observer, S304 through `serve`) | `pixi run -e bench test-slow` | every observer or server change |
| Read only on a Zenoh system | with no topic named (S1111) and with a topic named (S1114), the liveliness token set of the watched system is the same as before roslurk attached, and `ros2 node list` on `rmw_zenoh_cpp` shows no new node | `pixi run -e bench test-slow` | every Zenoh observer, scan or server change |
| Rate budget | the topics `serve` counts for the canvas window stay under `--rate-msgs` (default 5000 msg/s), `--rate-bytes` (default 4 MB/s) and 200 readers; `--no-subscribe` opens none (F309, F310) | `pixi run test` (`tests/test_budget.py`, `tests/test_server.py`) | every server change |
| Query speed | `ls --type PointCloud2` on the 300-node fixture takes under 1.0 s, in process (C101) | `pixi run test` (`tests/test_cli.py`) | every change |
| Program text | everything roslurk prints is ASCII ([ADR-029](docs/decisions/ADR-029-ascii-output.md)) | `pixi run test` (`tests/test_cli.py`) | every change |
| Exit codes | 0 found, 1 found nothing, 2 could not run ([ADR-028](docs/decisions/ADR-028-exit-codes.md)) | `pixi run test` | every change |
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

| ID | Rule | Path | Reason | Owner | Expires |
|---|---|---|---|---|---|
| W5, W6, W7, W8 | No deleted tests | `web/src/view.test.ts` | R26 is superseded by R202 to R208: the page draws cards, not dots and edges ([ADR-043](docs/decisions/ADR-043-port-cards.md)). `buildView` stays as the input of W13 to W15 | mn297 | none: retired in `readable-graph` step 2 |
| W9 | No deleted tests | `web/src/topicShape.test.ts` | R27 is superseded by R202 ([ADR-043](docs/decisions/ADR-043-port-cards.md)); H4 is not needed | mn297 | none: retired in `readable-graph` step 2 |
| W20 | No deleted tests | `web/src/uiState.test.ts` | R39 is superseded: every row carries its topic name ([ADR-043](docs/decisions/ADR-043-port-cards.md)); `showEdgeLabel` is removed | mn297 | none: retired in `readable-graph` step 2 |
| W18, `defaultExpanded` half | No deleted tests | `web/src/uiState.test.ts` | R36 is superseded: the page opens with the settings of the URL ([ADR-046](docs/decisions/ADR-046-open-with-the-url-settings.md)); `defaultExpanded` is removed. The `expandedSet` half of W18 stays | mn297 | none: retired in `readable-graph` step 2 |
| F141 | No deleted tests | `tests/test_scan.py` | R133 is superseded by R401: one row per reach group ([ADR-061](docs/decisions/ADR-061-split-a-domain-by-reach-groups.md)). F402 checks F141's sightings by the new rule | mn297 | none: retired in `networks` step `groups` |
| S303 | No deleted tests | `tests/slow/test_taps.py` | R302's typed-writer trap is closed: a tap reads a writer that announces its XTypes type with that type ([ADR-069](docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)). S310 checks the same writer by the new rule | mn297 | none: retired in `inspect` step `taps` |
| W2, both tests | No deleted tests | `web/src/view.test.ts` | Both build the dot view only (`buildView`, `allGroupIds`), which [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md) deletes with R23. The cards hide by the same rule, now in `names.ts` | mn297 | none: retired in `groundwork` step `prune` |
| W3 | No deleted tests | `web/src/view.test.ts` | It tests the namespace groups of `buildView` only (R24), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The cards' namespace frames are R206, tested by W206 | mn297 | none: retired in `groundwork` step `prune` |
| W4, both tests | No deleted tests | `web/src/view.test.ts` | Both test the collapsed groups of `buildView` only (R25), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The cards fold frames by R207, tested by W207 | mn297 | none: retired in `groundwork` step `prune` |
| W10, both tests | No deleted tests | `web/src/view.test.ts` | Both test the process boxes of `buildView` only (R28), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The cards' process cards are R203, tested by W203 | mn297 | none: retired in `groundwork` step `prune` |
| W11 | No deleted tests | `web/src/view.test.ts` | It tests the action edge of `buildView` only (R28), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The cards' action lines are R208, tested by W208 | mn297 | none: retired in `groundwork` step `prune` |
| W12, both tests (`W12 order`) | No deleted tests | `web/src/view.test.ts` | Both test the order of `buildView` only (R29), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). R210 orders the cards by the same `OrderRegistry`, tested by W210 | mn297 | none: retired in `groundwork` step `prune` |
| W15 | No deleted tests | `web/src/flowColumns.test.ts` | It tests `layoutKey` only (R32), which no page code calls and [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md) deletes. The page's key is `cardLayoutKey`, tested by W211 by the same rule | mn297 | none: retired in `groundwork` step `prune` |
| W18, `expandedSet` half | No deleted tests | `web/src/uiState.test.ts` | It tests `expandedSet` only, the input of `buildView`, deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The cards fold by `foldedSet` (R207), tested by W207. W18 then has no test | mn297 | none: retired in `groundwork` step `prune` |
| W19, both tests | No deleted tests | `web/src/uiState.test.ts` | Both test `focusSet` on the dot view only (R38), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The card page lights and fades by `lightState` (R215), tested by W218 | mn297 | none: retired in `groundwork` step `prune` |
| W22 | No deleted tests | `web/src/uiState.test.ts` | It tests `selectionText` on the dot view only (R41), deleted by [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md). The status bar names a card-page selection by `cardSelectionText` (R219), tested by W217 | mn297 | none: retired in `groundwork` step `prune` |
| W23 | No deleted tests | `web/src/uiState.test.ts` | It tests `spreadLabels` only, which no page code calls and [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md) deletes: the card page draws no label tags, every row carries its name ([ADR-043](docs/decisions/ADR-043-port-cards.md)) | mn297 | none: retired in `groundwork` step `prune` |
| W214 | No deleted tests | `web/src/cards.test.ts` | Its one test checks `matchTopics` only, which no page code calls and [ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md) deletes. The search lights through `searchSet` (R216), tested by W216 | mn297 | none: retired in `groundwork` step `prune` |
| W815, mark-click half | No deleted tests | `web/src/timeline.test.ts` | R815's mark click is superseded by R1049 ([ADR-133](docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md)): a click opens the mark's own entry, not the one before it. `entryBefore` became `markEntry`, tested by W1049. The step half of W815 stays | mn297 | none: retired in Task 272 |
| B801, click half | No deleted tests | `web/e2e/timeline.spec.ts` | The same ruling: the click shows the graph right after the node left. B1049 clicks the mark by the new rule. The mark half of B801 stays | mn297 | none: retired in Task 272 |
| B1048, stepping half | No deleted tests | `web/e2e/cards.spec.ts` | R1048's button that steps is superseded by R1093: the bar holds a list of the five themes, and one pick sets any of them. B1093 checks the list. The forced-theme half of B1048 stays | mn297 | none: retired in Task 293 |
| B2, offset half | No deleted tests | `web/e2e/live.spec.ts` | R34 kept the whole viewport when the graph changed; R1094 moves the view with the card it holds, so that card stays on the screen ([ADR-142](docs/decisions/ADR-142-a-new-layout-holds-the-read-card.md)). B1094 checks the held card. The zoom half of B2 stays | mn297 | none: retired in Task 294 |
