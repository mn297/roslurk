# Done tasks: `clickable-graph`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `clickable-graph` before step 1: the W14 layout rule

### Task 3: Build the rule and make W14 a normal test

**Done 2026-11-21:** W14 9 of 300, 3.0%. The builder's rerun of the 25-namespace diagnostic: median 2.0%, min 0.0%,
max 3.7%, 25 of 25 under 10%. `pixi run web-test` 33 passed, no expected fail; `pixi run e2e` 14 passed, C3 492 ms.
B4 failed once with the new geometry: an edge inside `navigation` lay over the group's header and caught the
toggle's click. Fixed in `GraphCanvas.tsx`, a file outside this task's list: the header is now its own React Flow node
above those edges ([../spec/SPEC-web.md](../../spec/SPEC-web.md), page hooks).

**Description:** Build the rule of Task 2 in `web/src/layout.ts`. W14 goes back from `test.fails` to `test()`, with
the 10% bound and the namespace `/perception/unit0` unchanged. The rules are R30 to R32 in
[../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Acceptance criteria:**
- [x] W14 runs as `test()`, passes, and prints a share under 10%.
- [x] On the page of `scenario_small.json`, the `/camera/driver` to `/perception/detector` edge crosses no other
  group: the top level follows data flow.
- [x] The W14 row under Exceptions in [../CONSTRAINTS.md](../../CONSTRAINTS.md) is removed, in its own commit.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W13 to W15 pass; no expected fail is left)
- [x] Browser tests pass: `pixi run e2e` (B1, B2; C3 stays under 2000 ms)
- [x] Manual check: optional diagnostic: repeat the add in each of the 25 namespaces and compare with the numbers in
  [plan.md](../plan.md#w14-layout-rule-answered) (deepest container: median 3.3%, 20 of 25 under 10%)

**Dependencies:** Task 2

**Files likely touched:**
- `web/src/layout.ts`
- `web/src/layout.test.ts`
- `CONSTRAINTS.md`
- `spec/SPEC-web.md` (measurements)

**Estimated scope:** Medium

## `clickable-graph` step 1: interaction and look

The goal: a large graph opens collapsed and readable, and the user can open groups, focus one element and show the
infrastructure. The rules are R36 to R42 in [../spec/SPEC-web.md](../../spec/SPEC-web.md): the start choice, the focus
set, the element looks, the theme tokens and the status bar layout. W18 to W20 go in `web/src/uiState.test.ts`. B3
to B8 and C4 go in `web/e2e/interaction.spec.ts`. The browser tests use the servers on port 8799
(`scenario_small.json`) and 8798 (`scenario_300.json`).

### Task 4: R36 start state

**Description:** When the first snapshot with a node arrives, the page opens expanded at 30 nodes or fewer and
collapsed above, unless the URL parameter `expand` is `all` or `none`
([ADR-023](../../docs/decisions/ADR-023-expand-url-parameter.md)). Every group, also one that appears later, follows
that choice until the user toggles it. Today `App.tsx` expands every group and does not read `expand`; C3 already
opens `?expand=all`.

**Acceptance criteria:**
- [x] `defaultExpanded` and `expandedSet` in `web/src/uiState.ts` follow R36. W18 passes.
- [x] `App.tsx` holds `defaultExpanded` and the `toggled` set, and passes `expandedSet(...)` to `buildView`.
- [x] B3 passes: on port 8798, 6 elements with `data-kind="group"` are visible and no `data-kind="node"`.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W18)
- [x] Browser tests pass: `pixi run e2e` (B3; C4 printed, threshold 300 ms; C3 printed with `?expand=all`, threshold 2000 ms)

**Dependencies:** Task 3. The owner lifted it on 2026-11-21: step 1 is built before the W14 rule.

**Files likely touched:**
- `web/e2e/servers.ts` (new): the server URLs, shared by both spec files.
- `web/src/uiState.ts` (new), `web/src/uiState.test.ts` (new)
- `web/src/App.tsx`
- `web/e2e/interaction.spec.ts` (new)

**Estimated scope:** Medium

### Task 5: R37 group toggle

**Description:** A click on a group's toggle switches that group between collapsed and expanded and lays out again.
The group header and the collapsed box follow the element table of [../spec/SPEC-web.md](../../spec/SPEC-web.md). The
toggle has `data-testid="group-toggle"`.

**Acceptance criteria:**
- [x] Expanded groups show a header with the toggle; collapsed groups show the toggle, the label and the count.
- [x] B4 passes: on port 8798, a click on the toggle of `ns:/navigation` shows the 4 groups `ns:/navigation/unit0`
  to `unit3`, collapsed; a second click removes them.

**Verification:**
- [x] Browser tests pass: `pixi run e2e` (B4)
- [x] Build succeeds: `pixi run web-build`

**Dependencies:** Task 4

**Files likely touched:**
- `web/src/GraphCanvas.tsx`
- `web/src/App.tsx`
- `web/e2e/interaction.spec.ts`

**Estimated scope:** Small

## Checkpoint: After Tasks 4 and 5

- [x] `pixi run web-test` and `pixi run e2e` pass.
- [x] Manual check: the 300-node page opens with 6 collapsed groups, and a group opens and closes on click.

### Task 6: R38 focus

**Description:** While an element is selected, every box, dot and edge outside its focus set gets the class
`faded`. A click on the background clears the selection. An expanded group never fades. The focus set and the
selected and faded looks are in [../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Acceptance criteria:**
- [x] `focusSet` in `web/src/uiState.ts` follows R38. W19 passes: in the view of
  `withLateNode(snapshot_small.json)`, all expanded, with `node:/demo/talker` selected, the set holds the talker,
  `topic:/chatter`, its three edges, the listener and `late_node`, and not `node:/camera/driver`.
- [x] B5 passes: on port 8799, a click on `node:/camera/driver` fades `node:/demo/talker` and not
  `node:/perception/detector`; a click on the background leaves no element with `faded`.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W19)
- [x] Browser tests pass: `pixi run e2e` (B5)

**Dependencies:** Task 4

**Files likely touched:**
- `web/src/uiState.ts`, `web/src/uiState.test.ts`
- `web/src/GraphCanvas.tsx`
- `web/e2e/interaction.spec.ts`

**Estimated scope:** Medium

### Task 7: R39 edge labels

**Description:** The page draws an edge's label if the edge is in the focus set, or if nothing is selected and the
view has 40 edges or fewer. Bundle width, the bundle count label and the hover `title` with the edge's names follow
[../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Acceptance criteria:**
- [x] `showEdgeLabel` in `web/src/uiState.ts` follows R39. W20 passes: 40 edges and nothing selected gives true; 41
  gives false; an edge in the focus set gives true.
- [x] `GraphCanvas.tsx` draws the labels, the bundle width and one SVG `title` per edge.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W20)
- [x] Manual check: on the small page every edge has a label; with a node selected on the 300-node page only the
  focus edges have one

**Dependencies:** Task 6

**Files likely touched:**
- `web/src/uiState.ts`, `web/src/uiState.test.ts`
- `web/src/GraphCanvas.tsx`

**Estimated scope:** Small

## Checkpoint: After Tasks 6 and 7

### Task 8: R40 infrastructure toggle

**Description:** When the user switches "show infrastructure", the page rebuilds the view with that value. The
checkbox sits in the status bar and has `data-testid="toggle-infrastructure"`.

**Acceptance criteria:**
- [x] `web/src/StatusBar.tsx` holds the checkbox, and `App.tsx` rebuilds the view when it changes.
- [x] B6 passes: on port 8799, switching the toggle on makes `topic:/rosout` visible.

**Verification:**
- [x] Browser tests pass: `pixi run e2e` (B6)

**Dependencies:** Task 4

**Files likely touched:**
- `web/src/StatusBar.tsx` (new)
- `web/src/App.tsx`
- `web/e2e/interaction.spec.ts`

**Estimated scope:** Small

### Task 9: R41 status bar

**Description:** The page shows the connection state, the source, the node and topic counts of the snapshot, and
the label and detail of the selected element, in one row above the canvas, with a `fit` button. The layout and the
detail rules are in [../spec/SPEC-web.md](../../spec/SPEC-web.md).

Started, uncommitted, in the working tree on 2026-11-21 (Task 0): `App.tsx` draws a `<header className="roslurk-bar">`
with the source, the connection state and the node, topic and process counts; it sets the page title to
`roslurk - <source>` and shows a message when there is no snapshot or an empty graph. `view.ts` gained `sourceLabel`
and `visibleCounts`. It differs from R41 and its tests:

- Its tests use the ids W15 (`view.test.ts`) and B3 (`live.spec.ts`). W15 is the `layoutKey` test (R32) and B3 is
  the start-state test (R36). Test ids are never reused ([../CONSTRAINTS.md](../../CONSTRAINTS.md)).
- It names the source `fake` and `dds:77`. [../spec/SPEC-web.md](../../spec/SPEC-web.md) names it `fake source` and
  `DDS domain 71`, and B7 expects `fake source`.
- It joins the counts with `·`, which is not ASCII. [ADR-029](../../docs/decisions/ADR-029-ascii-output.md) binds the
  CLI's text; whether it binds the page is not decided.
- It has no `data-testid="status-bar"`, no selected label, no `fit` button and no infrastructure checkbox. It lives
  in `App.tsx`, not in `StatusBar.tsx`. Its colours are fixed values, not the theme tokens of R42.
- Its `disconnected` text reads `server lost, retrying every 2 s`.

**Acceptance criteria:**
- [x] The status bar follows R41 and has `data-testid="status-bar"`. If the owner prefers the header's source
  label, [../spec/SPEC-web.md](../../spec/SPEC-web.md) and B7 change first.
- [x] B7 passes: on port 8799, with `node:/demo/talker` selected, the status bar contains `live`, `fake source`,
  `5 nodes` or `6 nodes`, and `talker`.
- [x] The header tests from the working tree carry new, unused ids, listed in [../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Browser tests pass: `pixi run e2e` (B7)

**Dependencies:** Task 0, Task 8

**Files likely touched:**
- `web/src/StatusBar.tsx`
- `web/src/App.tsx`, `web/src/view.ts`, `web/src/view.test.ts`
- `web/e2e/interaction.spec.ts`, `web/e2e/live.spec.ts`

**Estimated scope:** Medium

## `clickable-graph` step 2: real system and docs

### Task 11: R43 end to end

**Description:** When `roslurk serve --on N` runs against the bench, the server sends a snapshot with the bench nodes
within 10 s, and a snapshot with a node that starts later within 10 s of its start. The rule is R43 in [../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Acceptance criteria:**
- [x] S7 in `tests/slow/test_end_to_end.py` starts `serve` as a child process on a free port with `--on 71`,
  connects with `aiohttp.ClientSession().ws_connect`, and reads frames until the condition holds or the time is up.
- [x] S7 sees a snapshot with `/talker` and `/listener` within 10 s. It then starts a second listener with
  `--ros-args -r __node:=late_listener` and sees a later snapshot with `/late_listener` within 10 s. `seq` rises.

**Verification:**
- [x] Slow test passes: `pixi run -e bench test-slow -k end_to_end` prints `1 passed`
- [x] No bench process is left: `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0

**Dependencies:** Task 0. It touches no web file, so it may run beside the `clickable-graph` step 1 tasks.

**Files likely touched:**
- `tests/slow/test_end_to_end.py` (new)

**Estimated scope:** Small

### Task 12: R44 wire schema document

**Description:** R44 now means: [../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) names every field of every
dataclass that `to_wire` writes. When F22 passes, `clickable-graph` has fixed the wire schema, and parallel work may start
([plan.md](../plan.md#parallelization-opportunities)).

**Acceptance criteria:**
- [x] F22 in `tests/test_wire_schema_doc.py` walks the dataclass fields of `Snapshot`, `Source`, `Participant`,
  `Node`, `Topic`, `Endpoint`, `Service` and `Action`, and asserts that each field name appears in
  `spec/SPEC-snapshot.md` in backticks.
- [x] F22 passes. A missing field gets added to the spec; the test is not weakened.

**Verification:**
- [x] Tests pass: `pixi run test -k wire_schema` prints `1 passed`, and `pixi run test` passes

**Dependencies:** None. It changes no product code, so it may run first.

**Files likely touched:**
- `tests/test_wire_schema_doc.py` (new)
- `spec/SPEC-snapshot.md`

**Estimated scope:** Small

## Checkpoint: `clickable-graph` step 2

Passed 2026-11-21: `pixi run test` 101 passed; `pixi run web-test` 33 passed; `pixi run web-build` exit 0;
`pixi run e2e` 14 passed (C3 503 ms, C4 34 ms); `env -u CYCLONEDDS_URI pixi run -e bench test-slow` 16 passed in
139 s, `pgrep` printed 0. Every row of the command table gave its expected result.

- [x] `pixi run test`, `pixi run web-test`, `pixi run e2e` and `pixi run -e bench test-slow` all pass.
- [x] No bench process is left.
- [x] The measurements C1 to C4 and W14 are in their module specs with real numbers and dates.
- [x] The full command table in [plan.md, How to build](../plan.md#how-to-build) gives the expected results.
