# Todo: roslurk

The next tasks only, in order. The slices in order, the risks and the open questions are in [plan.md](plan.md). How to
build, test and record is in [plan.md, How to build](plan.md#how-to-build).

Each task names the module spec that holds its rules. Read the rules there; this file does not copy them. Check a
box only after you saw the output. Never check an owner box (an H id) yourself: the owner runs those checks.

Done tasks are in [archive/](archive/), one file per slice. The next free task number is 321. Tasks 172 to 179, 215 to 219, 245, 258 to 259 and 289 are not used. ripgrep skips the
archive; search it by path: `rg PATTERN tasks/archive/`. A slice with no open box has no section here.

| Slice | Tasks | Done tasks | Open tasks, below |
|---|---|---|---|
| `find-and-look` | 0, 1 | [archive/find-and-look.md](archive/find-and-look.md) | 1 |
| `clickable-graph` | 2 to 14 | [archive/clickable-graph.md](archive/clickable-graph.md) | 2, 10, 13, 14 |
| `readable-graph` | 15 to 43 | [archive/readable-graph.md](archive/readable-graph.md) | none; the owner checks H201 and H202 are in [plan.md](plan.md), Phase 5 |
| `inspect` | 44 to 66 | [archive/inspect.md](archive/inspect.md) | 44, 64 |
| `networks` | 67 to 95 | [archive/networks.md](archive/networks.md) | 67, 85, 88, 90, 93 to 95 |
| `doctor` | 96 to 107 | [archive/doctor.md](archive/doctor.md) | 96, 107 |
| `groundwork` | 108 to 136 | [archive/groundwork.md](archive/groundwork.md) | 130 (an optional owner check) |
| `trace` | 137 to 153 | [archive/trace.md](archive/trace.md) | 137 and 152, the owner checks; the checkpoint |
| `timeline` | 154 to 171 | [archive/timeline.md](archive/timeline.md) | 171, the owner checks H801 and H802 |
| `release` | 180 to 214, 239 to 244 | [archive/release.md](archive/release.md) | 180, 186 to 193, 208, 212 and 214: the owner's boxes, the first CI and publish runs, the upload; 239 to 244, what the release audit left open |
| `distros` | 220 to 238 | [archive/distros.md](archive/distros.md) | 227 (one `e2e` box, moved to 237) and 228 to 238 |
| `early-rows` | 246 to 257 | [archive/early-rows.md](archive/early-rows.md) | 254 to 257: the owner's word and network, and what the slice left open. 258 and 259 are reserved for it and not used |
| `zenoh` | 296 to 320 | [archive/zenoh.md](archive/zenoh.md) | 311: the owner checks and the owner's word |

## `find-and-look`: owner checks

### Task 1: Owner checks H101 to H104 (`find-and-look` step 7)

**Description:** The owner confirms that roslurk finds and shows the real b2 system. The owner's b2 simulation runs
on domain 77, bound to `lo`. On 2026-11-19 it had 25 nodes and 48 topics. The checks cover R127 to R135 and R119
to R123 on a real system; the rules are in [../spec/SPEC-scan.md](../spec/SPEC-scan.md) and
[../spec/SPEC-cli.md](../spec/SPEC-cli.md). The builder prepares and stops. Each command writes a file under `/tmp`
that the next session reads. The b2 simulation must be running. Replace 77 with the domain that H101 prints if it
differs. Run from the repository root.

Expected shape of H101 (not measured):

```text
$ pixi run roslurk scan -v > /tmp/roslurk-h101.txt 2>&1; cat /tmp/roslurk-h101.txt
roslurk: listening 10 s on 233 domains and 15 interfaces; probing local domains 77 on lo
TRANCHE    PROCESSES  HOSTS  VENDORS         FOUND BY
dds:77:lo         10      1  Cyclone DDS 10  probe
  ros2_control_node[...] on ...  Cyclone DDS
  ...
```

**Acceptance criteria:**
- [ ] H101 (R132 to R134). Command:
  ```sh
  pixi run roslurk scan -v > /tmp/roslurk-h101.txt 2>&1
  ```
  Expected: a row for b2's domain whose address ends in `:lo`, found by `probe`, with about 10 processes.
- [ ] H102 (R114, R119 to R122). Command:
  ```sh
  (pixi run roslurk --on 77:lo; pixi run roslurk ls --on 77:lo; pixi run roslurk show /joint_states --on 77:lo) > /tmp/roslurk-h102.txt 2>&1
  ```
  Expected: about 25 nodes and 48 topics; a hidden line with about 190 services; "who talks to whom" readable from
  the topic rows.
- [ ] H103 (R135). In a b2 workspace shell that uses `rmw_cyclonedds_cpp`, with no `CYCLONEDDS_URI` set, where
  `REPO` is the folder of this repository:
  ```sh
  eval "$(pixi run --manifest-path REPO/pixi.toml roslurk env 77:lo)"; ros2 node list > /tmp/roslurk-h103.txt 2>&1
  ```
  Expected: the node names of b2, the same set as H102.
- [ ] H104 (R127), optional, with a second machine on the network running a ROS node:
  ```sh
  pixi run roslurk scan -v > /tmp/roslurk-h104.txt 2>&1
  ```
  Expected: a row with 2 hosts, or a row for the other machine's domain.

**Verification:**
- [ ] Manual check: the next session reads the four files and writes "pass" or "fail", with the reason, under each
  H line above. H104 may be skipped.
- [ ] Manual check: the owner confirms each verdict.

**Dependencies:** Task 0, so the checks run on a known tree.

**Files likely touched:**
- `tasks/todo.md`
- `tasks/plan.md` (the `find-and-look` status)
- `spec/capability-map.md` (Status row of `cli`)

**Estimated scope:** Small

## Checkpoint: After Task 1

- [ ] H101, H102 and H103 pass. H104 passes or is skipped.
- [ ] [plan.md](plan.md) marks `find-and-look` done, with the date. The `cli` row of
  [../spec/capability-map.md](../spec/capability-map.md) no longer lists H101 to H104.
- [ ] A failed check becomes a new task here, ahead of the `clickable-graph` tasks.

## `clickable-graph` before step 1: the W14 layout rule

### Task 2: Decide the layout rule

**Done 2026-11-21:** the owner ruled option 2 with a bounded effort; the first attempt passed. The rule is
[ADR-042](../docs/decisions/ADR-042-flow-columns.md): containers of groups stand in data-flow columns. On the 300-node
fixture all six top-level groups feed each other, so view order places them; data flow orders a container only where
its graph has a direction (the small page: `camera` left of `perception`). The owner has not approved the ADR text yet.

**Description:** W14 (R31) fails: 12.0% of node boxes move more than 180 px when one node is added, against a 10%
bound. The owner chose to finish `skeleton` step 5 with W14 as a known failure and to settle the rule before
`clickable-graph` step 1. The facts, the options and the column-stacking observation are in
[plan.md, Open Questions](plan.md#w14-layout-rule-answered).
This task turns the owner's pick into an ADR.

**Acceptance criteria:**
- [x] The owner picks a rule that keeps R31 and its 10% bound (option 2 or another rule). If the owner picks
  option 1 instead, stop: it changes R31 in [../spec/SPEC-web.md](../spec/SPEC-web.md) and the threshold in
  [../CONSTRAINTS.md](../CONSTRAINTS.md), and this task and Task 3 need a rewrite first.
- [x] The rule also orders the top-level groups by data flow.
- [x] A new ADR in `docs/decisions/` records the rule, the rejected options and the cost if wrong.
  [ADR-017](../docs/decisions/ADR-017-proxy-edges.md) points to it, and
  [../docs/decisions/README.md](../docs/decisions/README.md) lists it.

**Verification:**
- [ ] Manual check: the owner approves the ADR.

**Dependencies:** None. It may run beside Task 1.

**Files likely touched:**
- `docs/decisions/ADR-0NN-*.md` (new)
- `docs/decisions/ADR-017-proxy-edges.md`, `docs/decisions/README.md`
- `spec/SPEC-web.md`

**Estimated scope:** Small

## Checkpoint: After Tasks 2 and 3

- [x] `pixi run web-test`: every test passes, with no expected fail.
- [x] `pixi run e2e`: every test passes.
- [ ] The owner looks at the new layout before `clickable-graph` step 1 starts.

## Checkpoint: After Tasks 6 and 7

- [x] `pixi run web-test` passes W1 to W20.
- [x] `pixi run e2e` passes.

### Task 10: R42 theme and screenshots

**Description:** The page uses the theme tokens of [../spec/SPEC-web.md](../spec/SPEC-web.md), with the dark
values when the browser prefers a dark scheme. B8 takes four screenshots: both servers, light and dark. The builder
looks at them, fixes overlapping or unreadable labels, and then picks the edge path style (bezier or `smoothstep`),
which the spec leaves to a look at these screenshots.

**Acceptance criteria:**
- [x] `web/src/styles.css` defines the tokens for light and dark, and every element style uses them.
- [x] B8 passes: four PNG files exist in `docs/shots/clickable-graph/`, and the page background equals `--bg` of the scheme
  (file names in [../spec/SPEC-web.md](../spec/SPEC-web.md)).
- [x] The edge path style chosen is written in [../spec/SPEC-web.md](../spec/SPEC-web.md).

**Verification:**
- [x] Browser tests pass: `pixi run e2e` (B8)
- [ ] Manual check: the four screenshots show no overlapping or unreadable label. 2026-11-21: fixed labels hidden
  under boxes and the overlap of opposite bundle labels. Still open: on the 300-node page some count tags land on group
  names, because the root layout scatters the six groups. Recheck after the W14 rule (Tasks 2 and 3).

**Dependencies:** Tasks 4 to 9

**Files likely touched:**
- `web/src/styles.css`
- `web/src/GraphCanvas.tsx`
- `web/e2e/interaction.spec.ts`
- the four PNG files

**Estimated scope:** Medium

## Checkpoint: `clickable-graph` step 1

- [x] `pixi run web-test` passes W1 to W20, W14 as a normal test.
- [x] `pixi run e2e` passes B1 to B8 and prints C3 (opened with `?expand=all`) and C4.
- [ ] The builder looked at the four screenshots and fixed overlapping or unreadable labels.
- [x] [../spec/SPEC-web.md](../spec/SPEC-web.md) records C4 with its date, and the edge style chosen.

## `clickable-graph` step 2: real system and docs

The goal: the whole path works on real ROS nodes, and the wire schema and the run commands are written down.

### Task 13: R45 README edits

**Description:** `README.md` gives the commands for install, serve, the fake source and the tests. `find-and-look`
created the file and gave `serve` one line only, so this task edits it and adds the web page part. It states
plainly that roslurk only listens, that it joins the domain as a DDS participant, and what `clickable-graph` does not do.
It follows the owner's writing rules: short sentences, answer first, each term defined at its first use.

**Acceptance criteria:**
- [x] The README gives `pixi install`, `pixi run web-install`, `pixi run web-build`, the bench
  (`pixi run -e bench python -m tests.slow.bench up --domain 71`), `pixi run roslurk serve --on 71`, the fake source
  (`pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json`), and `pixi run test`,
  `pixi run web-test`, `pixi run e2e`, `pixi run -e bench test-slow`.
- [x] It names the default port 8765 and shows `--port`, since `foxglove_bridge` also defaults to 8765.
- [x] [plan.md](plan.md) marks `clickable-graph` built, pending the owner checks.

**Verification:**
- [x] Tests pass: `pixi run test -k readme` (F150 still passes)
- [ ] Manual check: H1 in Task 14 follows the README from a fresh clone

**Dependencies:** Tasks 10 and 11, so the README describes the finished page and a tested `serve --on`.

**Files likely touched:**
- `README.md`
- `tasks/plan.md`

**Estimated scope:** Small

## `clickable-graph` step 3: owner checks

### Task 14: Owner checks H1 to H4

**Description:** The owner runs the tool, judges the look, and decides the topic shape rule. The checks cover R27,
R36 to R43 and R45 by hand; the rules are in [../spec/SPEC-web.md](../spec/SPEC-web.md). The builder prepares the
commands and stops, and never marks H1 to H4 as passed. `foxglove_bridge` holds port 8765 on the owner's machine,
so every `serve` here passes `--port 8767`.

Expected (not measured):

```text
$ pixi run roslurk serve --source fake:tests/fixtures/scenario_300.json --port 8767
roslurk: fake source, http://127.0.0.1:8767
```

The owner opens the URL, opens two groups, selects a node, and writes one line per check here.

**Acceptance criteria:**
- [ ] H1 (R45). From a fresh clone state, the owner follows the README to run the bench and `serve --on 71`:
  ```sh
  pixi install && pixi run web-install && pixi run web-build
  pixi run -e bench python -m tests.slow.bench up --domain 71   # shell 1; Ctrl-C stops the nodes
  pixi run roslurk serve --on 71 --port 8767                     # shell 2; open http://127.0.0.1:8767
  ```
  Expected: the owner sees `/talker` and `/listener` linked by `/chatter`.
- [ ] H2 (R36 to R42). The owner opens groups, selects elements and switches the scheme:
  ```sh
  pixi run roslurk serve --source fake:tests/fixtures/scenario_300.json --port 8767
  ```
  Expected: the owner writes "look accepted" or a list of what is ugly.
- [ ] H3 (R43). On the owner's own running system, the b2 simulation on domain 77 bound to `lo`:
  ```sh
  pixi run roslurk serve --on 77:lo --port 8767
  ```
  Expected: the owner compares the picture with `ros2 node list`; the tool joins that domain as a silent
  participant, so this is the owner's call. Also record the layout time from `window.__roslurk` and whether the
  namespace groups help (the risks in [plan.md](plan.md#risks-and-mitigations)).
- [ ] H4 (R27). The owner writes the rule for no subscriber, two publishers and a 40-subscriber hub in
  `web/src/topicShape.ts`, then runs:
  ```sh
  pixi run web-test > /tmp/roslurk-h4.txt 2>&1
  ```
  Expected: W9 is updated to the owner's rule and passes.
  Not needed any more: R27 and W9 were retired in `readable-graph` step 2 ([ADR-043](../docs/decisions/ADR-043-port-cards.md)).
  The owner closes this box.

**Verification:**
- [ ] Manual check: this file holds one line per H check with the owner's verdict.

**Dependencies:** Tasks 10, 11 and 13

**Files likely touched:**
- `web/src/topicShape.ts` (the owner only), `web/src/topicShape.test.ts` (W9)
- `tasks/todo.md`, `tasks/plan.md`

**Estimated scope:** Small

## Checkpoint: `clickable-graph` step 3

- [ ] One verdict line per H check.
- [ ] If H2 says "look accepted": [plan.md](plan.md) marks `clickable-graph` done, with the date, and the owner picks
  the next slice ([plan.md, Open Questions](plan.md#which-slice-comes-after-find-and-look-blocks-slice-4)).
- [ ] Otherwise: the look fixes become the next tasks here.

## `inspect`: panel, live messages, rates

The goal: a click on a node or a topic opens a panel; a topic shows its live messages, decoded and hash-checked; the
topics in the canvas window show their rates inside the budget; the page says how many topics roslurk subscribes to.
The rules are R301 to R305 in [../spec/SPEC-observer.md](../spec/SPEC-observer.md) (Topic taps), R306 to R309 in
[../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md) (Inspect messages, Scenario taps) and R310 to R330 in
[../spec/SPEC-web.md](../spec/SPEC-web.md) (Server for `inspect`; Inspect panel, messages and rates). The owner's five
answers are [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) to
[ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md). The steps and their gates are in
[plan.md](plan.md), Phase 6. Where the spec is silent, the builder applies a rule and records it in Q12 of SPEC-web
(or the builder's rules of SPEC-observer and SPEC-snapshot). The spike's code (branch `spike/inspect`) is not copied
blind: each part comes over with its test. Not in this slice: rates in the CLI, parameters, rates on lines, messages
of services and actions, styles B and C.

### Task 44: The `inspect` spec, the five ADRs and the CONSTRAINTS.md draft

**Description:** Before any code, the owner answers the five open decisions, one ADR each, and the specs hold the
slice: R301 to R330, the test rows, the gates, the builder's rules (Q12) and START-HERE's lines. The CONSTRAINTS.md
change is drafted in the working tree, for a commit of its own.

Written 2026-11-22. The owner chose the builder's recommendation on all five questions. ADR-052 to ADR-056 read
Accepted; ADR-001 and ADR-034 name them in their status. No product code changed.

**Acceptance criteria:**
- [x] ADR-052 to ADR-056 record the owner's answers; the index lists them.
- [x] The three specs, the capability map, SPEC-cli's `serve` row, plan.md Phase 6 and START-HERE hold the slice.
- [x] Q12 lists every rule the builder applied, in the form of Q10 and Q11, and the questions left for the owner.
- [ ] The owner commits the CONSTRAINTS.md change alone (Task 48), then the rest.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test`, `pixi run web-test`, `pixi run e2e`
- [x] Manual check: `git diff --stat` touches docs, specs, tasks and CONSTRAINTS.md only

**Dependencies:** none

**Files likely touched:**
- `spec/`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`, `START-HERE.md`, `CONSTRAINTS.md`

**Estimated scope:** Medium

### Task 64: Owner checks H301 to H303 (step `owner-checks`)

**Description:** The owner runs the panel, the messages, the rates and the footprint on a live system. The commands
and the expected results are in SPEC-web, Owner checks (`inspect`). H303 may be skipped.

**Acceptance criteria:**
- [ ] (owner) H301: the panel and the messages match `ros2 node info` and `ros2 topic echo --once`; look verdict.
- [ ] (owner) H302: rates within 5% of `ros2 topic hz`; one best-effort subscription while open, none 10 s after.
- [ ] (owner, optional) H303: two rates on a second host recorded.

**Verification:**
- [ ] The owner's verdicts are written in the Status cells of R317 to R328

**Dependencies:** Task 63

**Files likely touched:**
- `spec/SPEC-web.md`

**Estimated scope:** XS

## Checkpoint: `inspect`

- [x] `pixi run test`, `pixi run web-test`, `cd web && pixi run npx tsc --noEmit`, `pixi run web-build`,
  `pixi run e2e` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no bench process is left.
  (2026-11-22: 120, 103, no output, built, 53, 23 passed; S6 fails often, SPEC-snapshot Open Questions.)
- [x] C301 to C305 are printed and recorded; W14 and C204 stay under 10%.
- [x] Q12 and the builder's rules of SPEC-observer and SPEC-snapshot are up to date, open for the owner.
- [ ] H301 and H302 have the owner's verdicts.

## `networks`: the systems list, reach groups, Discovery Server names

The goal: `roslurk serve` opens on a systems list that lists what `roslurk scan` lists; a row opens its graph, and the
page's URL names the address; two systems that share a domain ID get two rows; the scan names Fast DDS Discovery
Servers and the local domains it cannot read; the address form gives the env lines of its picks. The rules are R401
to R407 in [../spec/SPEC-scan.md](../spec/SPEC-scan.md) (Networks), R408 and R409 in
[../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md) (Networks messages), R410 to R423 in
[../spec/SPEC-web.md](../spec/SPEC-web.md) (Server for `networks`; Systems list) and R424 to R426 in
[../spec/SPEC-cli.md](../spec/SPEC-cli.md) (serve, env). The owner's answers are
[ADR-058](../docs/decisions/ADR-058-networks-next-zenoh-parked.md) to
[ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md); the port is
[ADR-063](../docs/decisions/ADR-063-default-port-8767.md), proposed. The steps and their gates are in
[plan.md](plan.md), Phase 7. Where the spec is silent, the builder applies a rule and records it in Q13 of SPEC-web,
in the form of its rows. Not in this slice: Zenoh, reading a Discovery Server system, two systems on one domain open
at once, a scan on a timer.

Before Task 68: the `inspect` steps `taps` to `rates` are built but not committed (Phase 6). Commit them, with the
owner's word, so this slice starts on a clean tree. The owner checks H301 and H302 may run beside this slice.

### Task 67: The `networks` spec, its ADRs and spike 5

**Description:** Before any code, the owner answers the open decisions, one ADR each, and the specs hold the slice:
R401 to R426, the test rows, the gates, the spec writer's rules (Q13) and START-HERE's lines. Spike 5 measures what
the design rests on.

Written 2026-11-22. The owner chose the builder's recommendation on all four questions (page model, `serve` with no
`--on`, reach groups, Discovery Server). The port is a builder's ruling, proposed. No product code changed.

**Acceptance criteria:**
- [x] ADR-058 to ADR-062 record the owner's answers and ADR-063 the port ruling; the index lists them; ADR-027,
  ADR-035 and ADR-048 name them in their status.
- [x] The four specs, SPEC-observer's deferred list, the capability map, plan.md Phase 7 and START-HERE hold the
  slice; spike 5 is in [../docs/research/spikes.md](../docs/research/spikes.md).
- [x] Q13 lists the spec writer's rules and the questions left for the owner.
- [ ] (owner) ADR-063 accepted or changed.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` 120 passed, `pixi run web-test` 104 passed (2026-11-22)
- [x] Manual check: this task's edits touch docs, specs and tasks only. The same files also hold the uncommitted
  `inspect` edits, so a separate `inspect` commit needs `git add -p`

**Dependencies:** none

**Files likely touched:**
- `spec/`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`, `docs/research/spikes.md`, `START-HERE.md`

**Estimated scope:** Medium

## Checkpoint: `networks` step `hubs`

- [x] `pixi run test` and the slow suite pass; `pixi run e2e` passes unchanged (the page still opens `/ws` with no
  `on`). (2026-11-22: 139 fast, 26 slow, 54 browser tests passed. In the e2e run one fake server printed a
  `KeyboardInterrupt` traceback at its shutdown; 11 SIGINT runs by hand, single and double, ended with exit 0 and no
  traceback.)
- [x] Every rule the builder applied is in Q13 of SPEC-web.

### Task 88: R334 a tap reads a topic of any message type (step `taps`, fix)

**Description:** The owner watched the live PAL sim with `serve --on 77:lo` on 2026-11-23, clicked topics and saw
no message. The terminal printed `deserialization rt/.../JointTrajectoryControllerState_ failed (for reasons
unknown)` for each message. Cyclone checks every received message against the reader type's layout before Python
sees it (`clayer/pysertype.c` line 195, `dds_stream_normalize`). The tap's reader type had one field,
`sequence<uint8>`, so a message that starts with a set Header stamp failed the check. The reader type now declares
no field, so every message passes (R334 in [SPEC-observer.md](../spec/SPEC-observer.md), "The layout check").
`tests/slow/writers.py --layout bytes` announces the same no-field type, so the taps of C301 still match it.

**Acceptance criteria:**
- [x] F316 passes; it was written first and failed (the type object had the member `data`).
- [x] S307 passes; it was written first and failed (0 received, 320 `deserialization` lines in 8 s). After the fix:
  159 and 160 received, 0 lines.
- [x] S301 to S303, C302, S304 and C301 still pass (C301: 49 of 50 topics counting).
- [x] The C301 rows of `spec/SPEC-web.md` say the writers announce the tap's no-field type.
- [ ] (owner) On the live sim, a clicked topic with a Header shows its message, and the terminal prints no
  `deserialization` line.

**Verification:**
- [x] Tests pass: `pixi run test` (141 passed)
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_taps.py -m slow` (5 passed)
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_end_to_end.py -m slow -k "c301 or s304"`
  (2 passed)
- [ ] The full slow suite passes: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`; no bench process is left
  (2026-11-23: 22 passed in 234 s with S101, S102, S401, S402 and S403 left out, since a live system ran on domain 0
  and those five scan every local domain; no bench process left. The five wait for a quiet domain 0.)

**Dependencies:** Task 50 (the taps)

**Files likely touched:**
- `spec/SPEC-observer.md`, `src/roslurk/dds_observer.py`, `tests/test_taps.py`, `tests/slow/test_taps.py`,
  `tests/slow/writers.py`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 93: R435 to R437 an address may name one IPv4 address; the scan names it on a two-subnet port (step `groups`, fix, ADR-068)

**Description:** On 2026-11-23 the owner opened `?on=dds:0:enp7s0` on a Unitree B2. The systems list showed the
domain and its processes, and the graph said `Nothing seen on dds:0 yet`. `enp7s0` holds `192.168.112.100/24` and
then `192.168.123.222/24`. The robot is `192.168.123.161`. Cyclone bound to the name keeps the first address and
announces only that one. So the robot's unicast replies never came back: 14 participants, 0 of the robot's endpoints.
Bound to the address `192.168.123.222`, the observer saw 142 endpoints. The fix has three parts:
  - An interface entry can be an IPv4 address (R435).
  - If the arrival port has two or more addresses, then the scan names the address on the sender's subnet (R436).
  - This host's addresses come from `ip -o -4 addr show` (R437).

**Acceptance criteria:**
- [x] F422 to F425 pass, and F101 holds the row `0:192.168.123.222`.
- [x] `roslurk env 0:192.168.123.222` prints `<NetworkInterface address="192.168.123.222"/>`.
- [x] `roslurk env 0:192.168.9.9` exits 2 with `no address 192.168.9.9 on this host; it has ...`.
- [x] On the owner's laptop, `roslurk scan --seconds 5` names the serve process on `enp7s0` `dds:0:192.168.123.222`
  (the robot itself was off the wire at the time).
- [ ] (owner) H404: on the B2's wire, the scan row reads `dds:0:192.168.123.222`. Its graph shows the robot's
  topics.

**Verification:**
- [x] Tests pass: `pixi run test` (156 passed, 2026-11-23)
- [ ] (owner) H404

**Dependencies:** Task 68

**Files likely touched:**
- `src/roslurk/address.py`, `src/roslurk/dds_observer.py`, `src/roslurk/scan.py`, `src/roslurk/cli.py`,
  `tests/test_address.py`, `tests/test_scan.py`, `tests/test_cli.py`, `spec/SPEC-scan.md`, `spec/SPEC-cli.md`,
  `spec/SPEC-observer.md`, `docs/decisions/ADR-068-address-names-an-ipv4-address.md`, `README.md`

**Estimated scope:** S

### Task 94: R338 and R339 a tap reads a writer that announces its XTypes type (step `taps`, fix, ADR-069)

**Description:** With the B2's topics in view, the owner clicked `/lowstate` and saw no message. The Unitree SDK's
writers announce their XTypes type. Cyclone checks a typed reader against them field by field. It refused the tap's
type with no field (`assignability check failed`). Every topic read `matched` 0. S303 asserted this trap. The fix:
  - A tap reads with the writer's own type, fetched with `cyclonedds.dynamic.get_types_for_typeid` (R338).
  - If a tap opened before the type was known, then it opens again with the type (R338).
  - `msg_texts` spells the fetched type as `.msg` texts. The tap report carries them (R339).
On the B2 a tap run by hand read `/lowstate` (100 samples of 1180 bytes in 2 s) and `/sportmodestate` (516 bytes).
Both had the header `00010000`. S303 is retired. S310 checks the same writer by the new rule (CONSTRAINTS
Exceptions).

**Acceptance criteria:**
- [x] S310 and F323 pass. The old S303 failed on the new code with `(1, 60) == (0, 0)`. The tap matched and read 60
  messages.
- [x] `msg_texts` of Unitree's `SportModeState_` (rebuilt from `unitree_sdk2py`'s type object, by hand) ends with
  `unitree_go/PathPoint[10] path_point`.
- [ ] (owner) H304 (Task 95) on the live robot.

**Verification:**
- [x] Tests pass: `pixi run test`; `env -u CYCLONEDDS_URI pixi run -e bench test-slow` (30 passed in 300 s,
  2026-11-23; no bench process and no `writers.py` left)
- [x] End to end, by hand: `serve --on 72` with a `writers.py --layout string` writer of `/typed` at 10 Hz. An
  `inspect /typed` socket got the built-in set's `definitions`, then the writer's own (`announced` true), 59 samples
  in 6 s, and the row `counting`, 10.0 Hz, 1 writer matched.

**Dependencies:** Task 88

**Files likely touched:**
- `src/roslurk/dds_observer.py`, `src/roslurk/observer.py`, `tests/test_taps.py`, `tests/slow/test_taps.py`,
  `tests/fixtures/samples/announced_state-0.cdr`, `spec/SPEC-observer.md`, `CONSTRAINTS.md`,
  `docs/decisions/ADR-069-taps-take-the-writers-announced-type.md`

**Estimated scope:** S

### Task 95: R340 and R341 the page decodes with the type the writer announces (step `messages`, ADR-069)

**Description:** The `.msg` files on the owner's disk were not the robot's type: the live `SportModeState` ends with
`PathPoint[10] path_point`. The robot's backup copy says `PathPoint path_point`. `~/b2_ws/install` has no such
field. The fix:
  - The server sends the texts of the writer's own type as `definitions`, before any folder (R340). Their `source`
    is `the type the writer announces`, and the new key `announced` is true.
  - If the server sent a folder's texts first, then it sends the writer's texts again (R340).
  - The page reads `exact: the type the writer announces` for them (R341).
  - If a later `definitions` message comes from another source, then the page picks again (R341).

**Acceptance criteria:**
- [x] F324 and W317 pass; F305 and F306 hold the key `announced`.
- [ ] (owner) H304: on the live B2, `/lowstate` and `/sportmodestate` show live decoded messages. Each reads
  `exact: the type the writer announces`. `path_point` has 10 entries.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run web-test` (156 and 115 passed, 2026-11-23)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`
- [x] Browser tests pass: 68 passed, 2026-11-23. `pixi run e2e` itself could not start Chrome: it is gone from
  `/opt/google/chrome`. The run used a one-off config with `executablePath: '/snap/bin/chromium'`, not committed.

**Dependencies:** Task 97

**Files likely touched:**
- `src/roslurk/messages.py`, `src/roslurk/server.py`, `tests/test_server.py`, `tests/test_messages.py`,
  `web/src/messages.ts`, `web/src/decode.ts`, `web/src/InspectPanel.tsx`, `web/src/decode.test.ts`,
  `spec/SPEC-web.md`, `spec/SPEC-snapshot.md`, `README.md`

**Estimated scope:** S

### Task 90: R335 to R337 a built-in message database; `--msgs` takes an install folder (step `messages`, owner's ask)

**Description:** The owner approved on 2026-11-23 ([ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)):
roslurk's own environment has no ROS, so the server found no definition and `control_msgs`, `moveit_msgs` and
`pal_statistics_msgs` topics showed hex. roslurk now ships `src/roslurk/jazzy_msgs.json.gz`: the whole `.msg` text and
the RIHS01 hash of 418 types in 40 RoboStack Jazzy packages, 300 091 bytes of JSON, 87 989 bytes gzipped.
`pixi run -e msgdb msgdb` writes it from 39 pinned packages. `find_definitions` searches it after every folder, reads
it once per process, and names it `roslurk's built-in Jazzy set`. `--msgs DIR` also takes a whole colcon `install/`
folder, merged or isolated, or an install prefix.

Built 2026-11-23. F317 to F322 were written first and failed against a stub that returned no database (6 failed, F313
passed). S309 was written first and failed against the old module (`source` null for `--msgs <bench prefix>`). S308
was written after the generator; it checks that a second run gives the same bytes. Checked by hand beyond the suite:
375 types of the owner's `b2_ws` environment are in the database with equal hashes and equal texts, 0 differ; 56 types
of that environment are not in it (`marine_acoustic_msgs`, `pendulum_msgs`, `realsense2_camera_msgs`,
`ros_gz_interfaces`, `simulation_interfaces`, `turtlesim`). A wheel built with hatchling carries the file.

**Acceptance criteria:**
- [x] F317 to F322 pass; each was written first and failed.
- [x] S308 and S309 pass on the bench; no bench process is left.
- [x] F313, S304 and S305 still pass.
- [ ] (owner) On the live system, the types of its topics are found with no `--msgs` and no ROS install (Owner check
  below).
- [ ] The browser tests still pass: the fake server of port 8797 now sends database texts for `/chatter` and
  `/joint_states`, so a panel reads `from roslurk's built-in Jazzy set` (B302, B303, B306, B307, B310; the B307
  screenshots change).

**Verification:**
- [x] Tests pass: `pixi run test` (147 passed: 141 before, plus F317 to F322)
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_msgdb.py -m slow` (2 passed)
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_end_to_end.py
  tests/slow/test_type_hashes.py -m slow -k "s304 or s305"` (2 passed)
- [ ] Browser tests pass: `pixi run e2e` (not run: another task held the fixed ports)

**Owner check:** from `~/b2_ws`, with the live system on domain 0 (use `--on 0:lo` if it binds `lo`):

```
cd ~/b2_ws && pixi run --manifest-path ~/rosgraph-best/pixi.toml roslurk ls --on 0 --all --json | pixi run --manifest-path ~/rosgraph-best/pixi.toml python -c 'import json, sys, pathlib; from roslurk.definitions import builtin_types, find_definitions; sel = json.load(sys.stdin); db = builtin_types(); robot = pathlib.Path.home() / "b2_ws/.pixi/envs/default/share"; types = sorted({t for topic in sel["topics"] for t in topic["types"] if "/msg/" in t}); found = [t for t in types if find_definitions(t, [], {}).source]; hashes = [json.loads(p.read_text()) for t in found if (p := robot / t.split("/")[0] / "msg" / (t.split("/")[2] + ".json")).exists()]; same = sum(next(x["hash_string"] for x in d["type_hashes"] if x["type_name"] == d["type_description_msg"]["type_description"]["type_name"]) == db[d["type_description_msg"]["type_description"]["type_name"]]["hash"] for d in hashes); print(f"{len(types)} message types on the live system; {len(found)} found with no --msgs and no ROS install"); print(f"hash cross-check against b2_ws env: {same} equal, {len(hashes) - same} differ"); print("not found:", *[t for t in types if t not in found], sep="\n  ")' > /tmp/roslurk-msgdb-check.txt 2>&1
```

Expected in `/tmp/roslurk-msgdb-check.txt`: every `control_msgs`, `controller_manager_msgs`, `pal_statistics_msgs`,
`moveit_msgs`, `std_msgs`, `sensor_msgs` and `tf2_msgs` type found; `0 differ`; under `not found` only vendor or
simulator types such as `unitree_go/...` or `ros_gz_interfaces/...`.

**Dependencies:** Task 54 (`find_definitions`), Task 89 (the type tree shows the source)

**Files likely touched:**
- `docs/decisions/ADR-065-built-in-message-database.md`, `docs/decisions/ADR-054-definitions-install-bundle-paths.md`,
  `docs/decisions/README.md`, `spec/SPEC-web.md`, `spec/SPEC-cli.md`, `pixi.toml`, `pixi.lock`,
  `tools/build_msgdb.py`, `src/roslurk/jazzy_msgs.json.gz`, `src/roslurk/definitions.py`, `src/roslurk/cli.py`,
  `tests/test_definitions.py`, `tests/slow/test_msgdb.py`, `README.md`

**Estimated scope:** Small

### Task 85: Owner checks H401 to H403 (step `owner-checks`)

**Description:** The owner runs the systems list, a switch and the env lines on the live system. The commands and
the expected results are in SPEC-web, Owner checks (`networks`). H402 and H403 may be skipped.

**Acceptance criteria:**
- [ ] (owner) H401: the list, the `dds:77:lo` row, its graph, `Systems`, and `ros2 node list` from the copied lines;
  look verdict.
- [ ] (owner, optional) H402: two rows on domain 77.
- [ ] (owner, optional) H403: the unread line and two server lines.

**Verification:**
- [ ] The owner's verdicts are written in the Status cells of R401, R403, R404 and R417 to R421

**Dependencies:** Tasks 84, 86 and 87

**Files likely touched:**
- `spec/SPEC-web.md`, `spec/SPEC-scan.md`

**Estimated scope:** XS

## Checkpoint: `networks`

- [x] `pixi run test`, `pixi run web-test`, `cd web && pixi run npx tsc --noEmit`, `pixi run web-build`,
  `pixi run e2e` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no bench process is left.
  (2026-11-22: 139, 109, no output, built, 60, 26 passed; no bench process, no Discovery Server. After the last fix
  to the hub registry: 140 fast tests, and S403, S7 and S304 again.)
- [x] C401 and C402 are printed and recorded; W14 and C204 stay under 10% (C401 10.2 s, C402 3104 and 3115 ms; W14
  3.0%, C204 2.7%).
- [x] Q13 is up to date, open for the owner.
- [ ] H401 has the owner's verdict.

## `doctor`: flag wiring mistakes in the CLI, then on the page

The goal: `roslurk doctor` flags a writer and a reader whose QoS never lets them match, a topic with two types, one
node name in two processes, endpoints no node claims and a topic name that looks like a typo, each with a severity,
and exits 1 on a finding at or above `--fail-on`; then `serve` sends the same findings to the page, which marks the
rows they name, lists them and counts them. The rules are R501 to R517 in [../spec/SPEC-doctor.md](../spec/SPEC-doctor.md)
and R518 to R527 in [../spec/SPEC-web.md](../spec/SPEC-web.md) (Server for `doctor`; Doctor on the page); the command
row and the exit codes are in [../spec/SPEC-cli.md](../spec/SPEC-cli.md). The owner's answers are
[ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md) to
[ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md). The steps and their gates are in
[plan.md](plan.md), Phase 8. Where the spec is silent, the builder applies a rule and records it in the Builder's
rules of SPEC-doctor (checks and command) or in Q14 of SPEC-web (page), in the form of their rows. Not in this slice:
deadline, liveliness and ownership; a silent check in the CLI; an ignore file; a `doctor` line in the bare summary.

Renumbered 2026-11-23: the B2 fixes reached `main` first and took ADR-068, ADR-069 and Tasks 93 to 95, so the
`doctor` ADRs are 070 to 075 and its tasks 96 to 107. No R, F, S, W, B, C or H id changed.

### Task 96: The `doctor` spec, its ADRs and spike 6

**Description:** Before any code, the owner answers the open decisions, one ADR each, and the specs hold the slice:
R501 to R527, the test rows, the gates, the spec writer's rules and START-HERE's lines. Spike 6 proves each QoS rule
on the bench and counts each candidate rule on a live system.

Written 2026-11-23. The owner chose the builder's recommendation on all six questions (checks and severities, where
findings show, exit codes, silencing, more QoS policies, the silent check). The b2 sim did not run; the owner chose
to go on with z1. No product code changed.

**Acceptance criteria:**
- [x] Spike 6 in [../docs/research/spikes.md](../docs/research/spikes.md) holds the real bench output of 9 cases on
  4 vendor mixes, the snapshot rules' output, the deadline and lifespan batch, the "what is normal" batch and the live
  counts on z1.
- [x] ADR-070 to ADR-075 record the owner's answers; the index lists them; ADR-028 names ADR-072 in its status.
- [x] SPEC-doctor is new; SPEC-cli, SPEC-web, the capability map, plan.md Phase 8 and START-HERE hold the slice.
  SPEC-snapshot does not change: the wire schema stays as it is.
- [x] The spec writer's rules are in SPEC-doctor (Builder's rules) and in Q14 of SPEC-web, open for the owner.
- [ ] (owner) The docs are reviewed and committed.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` 149 passed, `pixi run web-test` 114 passed (2026-11-23)
- [x] Manual check: this task's edits touch docs, specs and tasks only; `dds.json` stays untracked

**Dependencies:** none

**Files likely touched:**
- `spec/`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`, `docs/research/spikes.md`, `START-HERE.md`

**Estimated scope:** Medium

## Checkpoint: `doctor` step `command`

- [x] `pixi run test` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` pass; no bench process is left.
- [ ] The builder runs `pixi run roslurk doctor --on 0` and, while b2 runs, `--on 77:lo`, read-only, and pastes the
  output for H501 (Task 107).
  Ran 2026-11-23: `--on 0` and `--on 77:lo` each printed `nothing seen ... in 4 s` and exit 2; neither
  system was up.

### Task 107: Owner checks H501 and H502 (step `owner-checks`)

**Description:** The builder runs `roslurk doctor` on the owner's live systems, read-only, and hands the output over;
the owner reads it (H501). The owner ticks each page setting on the bench pair and on a live system (H502). The
commands and the expected results are in SPEC-doctor (H501) and SPEC-web, Owner checks (`doctor`) (H502).

**Acceptance criteria:**
- [ ] (owner) H501: each line reads clearly; no finding is wrong or missing.
- [ ] (owner) H502: keep or drop per field, and the default of `doctorMin`.

**Verification:**
- [ ] The owner's verdicts are written in the Status cells of R512 and R523 to R526

**Dependencies:** Tasks 102 and 106

**Files likely touched:**
- `spec/SPEC-doctor.md`, `spec/SPEC-web.md`

**Estimated scope:** XS

## Checkpoint: `doctor`

- [x] `pixi run test`, `pixi run web-test`, `cd web && pixi run npx tsc --noEmit`, `pixi run web-build`,
  `pixi run e2e` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no bench process is left.
- [x] C501 is recorded; W14 and C204 stay under 10%; C3 under 2000 ms and C4 under 300 ms.
- [x] The Builder's rules of SPEC-doctor and Q14 of SPEC-web are up to date, open for the owner.
- [ ] H501 and H502 have the owner's verdicts.

## Checkpoint: `groundwork` step `prune`

- [x] The same suites pass; the CONSTRAINTS.md change is its own commit (`1f00d07` changes `CONSTRAINTS.md` only).

### Task 130: Split `dds_observer.py` in four (step `foundation`, item P12)

**Description:** `dds_observer.py` keeps the participant, the graph thread, `_qos` and the discovery types.
`dds_taps.py` holds `_DdsTaps`: the lock, the taps thread, `_Tap`, `_raw_type`, `type_hash` and `plan_taps`.
`xtypes_msg.py` holds `msg_texts`. `dds_config.py` holds `interface_config`, `pick_config`, `LOCALHOST_XML` and
`dds_config`. `_raw_type` and `interface_config` move with their comments, not tidied. This code broke on the B2
twice, so the slow suite is the gate.

Built 2026-11-26. A script moved each block by its text, so every moved block is byte-equal to the old one: `_raw_type`
and `interface_config` with their comments and `LOCALHOST_XML`, `pick_config`, `msg_texts` and its helpers, the five
tap methods, `type_hash`, `plan_taps`, `_Tap`, `_matched_writers` and the tap constants. `_DdsTaps` keeps the names
`_run_taps`, `_poll_taps` and `_taps_thread`, so the moved bodies did not change. It has its own lock and stop event;
`start` hands it the participant, the graph thread hands it each tick's type ids (`announce`), and `stop` stops it after
the graph thread joins, then drops its readers before the participant, as before. `DdsObserver` holds it as
`_dds_taps`. The loop variable that shadowed `ros_type` went with Task 128 (`spec`), so none was left to rename.
`dds_config` has one home, `dds_config.py`; `sources.py` imports it, so `cli.dds_config` still calls
`sources.dds_config`, and `dds_config.py` imports `scan` inside the call, as `sources.py` did. With no `cyclonedds` in
`dds_config.py`, `roslurk env` and the export lines no longer load it. The taps log as `roslurk.dds_taps`; nothing sets
a handler by logger name, so no output changes. The tests import the moved names from their new modules (F12, F302,
F316, F323, F607, the `interface_config` test, two slow files); no test name or body changed. On domain 73 the reopen
check of Task 128 reads the same through `_DdsTaps`: `matched` 1 and `received` 40 after the type change.

**Acceptance criteria:**
- [x] F12, F302, F316, F323, the Task 129 tests and every slow test pass: 21 passed for the named fast tests with
  F106, F424 and F606; the slow suite below.
- [ ] (owner, optional) H304 and H404 on the B2 after this task: topics and messages show as before.

**Verification:**
- [x] Tests pass: `pixi run test` 186 passed in 6.49 s, the ids of Task 129; slow: `env -u CYCLONEDDS_URI pixi run -e
  bench test-slow` 33 passed in 332.73 s; no bench process left
- [x] Manual check: the 88 command lines, the page frames and the rates of three hubs equal `884f91c`; `pixi run
  goldens` leaves `tests/fixtures` unchanged; `import roslurk.cli` loads no `cyclonedds`, `dds_observer` or `dds_taps`;
  pyright on src: the same 18 errors, those of the tap code now in `dds_taps.py`

**Dependencies:** Task 129

**Files likely touched:**
- `src/roslurk/dds_observer.py`, `src/roslurk/dds_taps.py`, `src/roslurk/xtypes_msg.py`, `src/roslurk/dds_config.py`, `src/roslurk/sources.py`, `spec/SPEC-observer.md`, `spec/capability-map.md`

**Estimated scope:** Medium

## `trace`: who feeds what, and what changed

The goal: `roslurk graph` and `roslurk path` print who feeds what, as text, JSON or a Mermaid diagram; `roslurk diff`
lists what differs between two snapshots and exits 1 when something does; `roslurk watch` prints one line per change
of a live graph; `roslurk wait` blocks until a name is there. The rules are R701 to R710 and R717 to R727 in
[../spec/SPEC-cli.md](../spec/SPEC-cli.md) (Design, Trace) and R711 to R716 in
[../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md) (Follow; Changes). The owner's answers are
[ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) to
[ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md). The steps and their gates are in
[plan.md](plan.md), Phase 10.

How to work in this slice:

- Read the task's requirements in the spec first. This file does not copy them.
- Write the task's tests first, from the test rows of the spec, and see them fail. A test's name carries its id:
  `test_f705_graph_text`.
- An example marked "expected" in SPEC-cli is the output of the spec writer's prototype. Match it line for line. If
  product code cannot, stop and report; do not edit the example. The prototype is `spikes/trace/proto.py` on the
  branch `spike/trace`: read it for the rules, and copy no code from it.
- Where the spec is silent, apply a rule and record it in the Builder's rules for `trace` of SPEC-cli or of
  SPEC-snapshot, with its cost if wrong.
- No command of this slice opens a tap or subscribes to a topic. No file of `web/` changes.
- F150 checks that the README names every command of the parser. So a task that adds a command (Tasks 141, 142,
  145, 147 and 148) also adds one line for it to the README's command list, and `README.md` is among its files.
  Task 150 writes the full sections.
- Write each measured number into the Measurements table of its spec, with the date.
- After a task passes, set the Status cell of each of its requirements in the spec, check its boxes here, and
  commit: one commit per task.

Not in this slice: service links, longer paths, a hold-back for a flapping node, the history, the stale mark, one
schema version per message type (`timeline`), latency (U22), `roslurk check` (U27) and `hz`.

### Task 137: The `trace` and `timeline` specs, their ADRs and spike 7 (step `decisions`)

**Description:** Before any code, the owner answers the open decisions, one ADR each, and the specs hold both
slices. Spike 7 measures what reading could not settle: what an observer sees when a Fast DDS and a Cyclone DDS node
starts, exits, is killed and restarts; what a ring of 300-node snapshots costs; how many links and paths the
300-node fixture holds.

Written 2026-11-29 on the branch `trace-spec`. The owner chose the builder's recommendation on all eleven questions.
No product code changed. The spike's code and a prototype of the `trace` rules are on the branch `spike/trace`.

**Acceptance criteria:**
- [x] Spike 7 in [../docs/research/spikes.md](../docs/research/spikes.md) holds the real output: the eight
  lifecycle events for both vendors with their delays, the `/proc` check, the ring's sizes, one hub flush part by
  part, and the links and paths of the 300-node fixture.
- [x] ADR-081 to ADR-091 record the owner's answers; the index lists them; ADR-028 names ADR-085 and ADR-086 in its
  status.
- [x] `trace`: SPEC-cli (R701 to R710, R717 to R727) and SPEC-snapshot (R711 to R716) hold the slice, with test
  rows, measurements and builder's rules; plan.md Phase 10 and Tasks 138 to 152 hold the steps.
- [x] `timeline`: SPEC-snapshot (R801 to R806) and SPEC-web (R807 to R822, Q15) hold the slice; plan.md Phase 11
  holds its steps and what waits on `trace`. It has no task here.
- [x] The audit items P2, P9, P16 and P17 were checked against the code as it is now; the specs cite today's lines.
- [ ] (owner) The docs are reviewed.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` 186 passed, `pixi run web-test` 129 passed (2026-11-29)
- [x] Manual check: this task's commits touch docs, specs and tasks only; `dds.json` stays untracked

**Dependencies:** none

**Files likely touched:**
- `spec/`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`, `docs/research/spikes.md`, `START-HERE.md`

**Estimated scope:** Medium

## Checkpoint: `trace`

- [x] `pixi run test`, `pixi run web-test` and `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no
  bench process is left.
- [x] C701, C702, C703 and C704 are recorded and under their thresholds; C101 stays under 1.0 s.
- [x] The Builder's rules for `trace` of SPEC-cli and SPEC-snapshot are up to date, open for the owner.
- [x] The points under "What waits on `trace`" in SPEC-web each have a line that says how `trace` turned out.
  (2026-11-30, Task 154: the table "What waited on `trace`")
- [ ] H701 and H702 have the owner's verdicts.

### Task 152: Owner checks H701 and H702 (step `owner-checks`)

**Description:** The builder runs `graph`, `path`, `watch` and `diff` on the owner's live system, read-only, and
hands the output over; the owner reads it. The commands and the expected results are in SPEC-cli (H701, H702).

**Acceptance criteria:**
- [ ] (owner) H701: each link is true, none is missing, and the text reads clearly at this size.
- [ ] (owner) H702: one line per thing the owner did; the restart wording reads right; `diff` exits 1 on the
  owner's change.

**Verification:**
- [ ] The owner's verdicts are written in the Status cells of R704, R709, R718 and R720

**Dependencies:** Task 151

**Files likely touched:**
- `spec/SPEC-cli.md`

**Estimated scope:** XS

## `timeline`: scrub back to the graph before a node died

The goal: each hub of `roslurk serve` keeps a history of its snapshots; the page draws their changes on a timeline
strip and scrubs back to a past graph; `serve` marks a node whose process on its own host has ended. The rules are
R801 to R806 in [../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md) (History, versions and recordings) and R807 to
R822 in [../spec/SPEC-web.md](../spec/SPEC-web.md) (Server for `timeline`; Timeline on the page). The owner's answers
are [ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) to
[ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md). The steps and their gates are in
[plan.md](plan.md), Phase 11.

How to work in this slice:

- Read the task's requirements in the spec first. This file does not copy them.
- Write the task's tests first, from the test rows of the spec, and see them fail. A test's name carries its id:
  `test_f808_...`, `'W813 ...'`.
- Where the spec is silent, apply a rule and record it in Q15 of SPEC-web or in the Builder's rules for `timeline` of
  SPEC-snapshot, with its cost if wrong.
- Nothing in this slice publishes, calls a service, or opens a tap outside the existing tap rules. A past view names
  no topic, so `serve` closes the page's taps.
- Write each measured number into the Measurements table of its spec, with the date.
- After a task passes, set the Status cell of each of its requirements in the spec, check its boxes here, and
  commit: one commit per task.

### Task 171: Owner checks H801 and H802 (step `owner-checks`)

**Description:** The owner kills a node on the bench, scrubs back, and ticks each field of the group `Timeline` on
live data; then reads the stale look. The commands and the expected results are in SPEC-web (Owner checks,
`timeline`).

**Acceptance criteria:**
- [ ] (owner) H801: a mark when the talker leaves; a click shows the graph after it left, the left arrow the graph with
  the talker (R1049); Esc returns to live; keep or drop per field of the group `Timeline`, and each default.
- [ ] (owner) H802: within 2 s of the `kill -9` the talker's card reads `process ended, still announced`; the verdict
  on the stale look.

**Verification:**
- [ ] The owner's verdicts are written in the Status cells of R814, R815, R820 and R821

**Dependencies:** Task 170

**Files likely touched:**
- `spec/SPEC-web.md`

**Estimated scope:** XS

## `release`: one command installs it

The goal of the packaging half: `pip install roslurk` from PyPI gives a working tool, the page included, with every
licence file, and the repository is ready to be made public. The rules are R901 and R903 to R910 in
[../spec/SPEC-cli.md](../spec/SPEC-cli.md) (Design, Release) and R902 in [../spec/SPEC-web.md](../spec/SPEC-web.md)
(Server for `release`). The rulings are
[ADR-100](../docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md) to
[ADR-102](../docs/decisions/ADR-102-release-build-from-pixi-and-trusted-publishing.md), proposed and open for the
owner. The steps are in [plan.md](plan.md), Phase 12.

Tasks 180 to 193 belong to this section. Tasks 180 to 186 are built on a branch off `release`,
one commit per task, beside the `timeline` work (Tasks 154 to 179). Tasks 187
to 193 are open: each needs the owner, a spec or a result that does not exist yet. The next free task number after
this section is 194. The table at the top of this file has no `release` row yet.

How to work in this section:

- The tests of Tasks 181 to 186 are in `tests/test_release.py`, so they share no test file with another slice.
- No task here starts a DDS participant. The install check serves the fake source on port 8791.
- A task that changes what the wheel holds runs `pixi run -e release build` again: `tools/check_dist.py` is the
  gate.
- After `npm install` changes `web/package-lock.json`, or the `msgdb` feature of `pixi.toml` changes, run
  `pixi run web-install` and `pixi run -e msgdb notices`, and commit `THIRD_PARTY_NOTICES.md`. F906 fails until then.

### Task 180: The packaging spec of `release`, its ADRs, Phase 12 and these tasks (step `decisions`)

**Description:** Before any code, the specs hold the packaging requirements and their tests, three ADRs record the
builder's rulings, and plan.md Phase 12 holds the steps.

**Acceptance criteria:**
- [x] SPEC-cli holds R901 and R903 to R910 with F901, F903 to F907, F909 and F910, the two checks a fast test cannot
  make, and the builder's rules; SPEC-web holds R902 with F902.
- [x] ADR-100 to ADR-102 are written as "Proposed: a builder's ruling, open for the owner", and the index lists
  them. ADR-100 names MIT as the alternative.
- [x] plan.md Phase 12 holds the steps; Tasks 180 to 193 are here; the capability map names the proposed licence.
- [ ] (owner) ADR-100, ADR-101 and ADR-102 are accepted or changed (Task 192).

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` (257 passed, 2026-11-30)
- [x] Manual check: this task's commit touches docs, specs and tasks only

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-cli.md`, `spec/SPEC-web.md`, `spec/capability-map.md`, `tasks/plan.md`, `tasks/todo.md`,
  `docs/decisions/`

**Estimated scope:** Medium

### Task 186: R909 and R910 the public files and the two workflows (step `public-files`)

**Description:** `CHANGELOG.md`, `SECURITY.md` and `CONTRIBUTING.md`; `.github/workflows/ci.yml` and
`.github/workflows/publish.yml`. The builder cannot run a workflow: the repository is private and this work is on a
branch. The files are written against each action's tag list of 2026-11-30 and checked as text only.

**Acceptance criteria:**
- [x] F909 and F910 pass.
- [x] `publish.yml` holds `id-token: write` and reads no secret; it refuses a tag that differs from the version.
- [x] No release file but the notices holds an e-mail address other than the noreply one.
- [x] The first CI run on GitHub is green. The first run, on `mn297/roslurk-dev`, failed on the time budget of C802
  alone (50.7 ms against 50 ms); the next two, one on each repository, were green on 2026-11-30. R988 and
  [ADR-120](../docs/decisions/ADR-120-time-budgets-scale-on-a-ci-runner.md) give the budgets room on a runner.
- [ ] The first publish run uploads to PyPI. Not run: open until Task 191.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: each command a workflow runs was run by hand on this checkout: `pixi run test`,
  `pixi run web-test`, `pixi run web-build`, `pixi run -e release build`

**Dependencies:** Task 184

**Files likely touched:**
- `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, `.github/workflows/ci.yml`, `.github/workflows/publish.yml`,
  `tests/test_release.py`, `spec/SPEC-cli.md`, `START-HERE.md`, `tasks/plan.md`

**Estimated scope:** Small

### Task 187: PID and executable of local nodes (step `local-processes`)

**Description:** The other half of the `release` checkpoint. Expanded on 2026-11-30 into Tasks 208 to 214 at the end
of this section; this task is their pointer. The spec is R921 to R923 in SPEC-snapshot, R924 to R927 in
SPEC-observer, R928 to R930 in SPEC-cli and R931 to R933 in SPEC-web; the rulings are ADR-103 to ADR-105.

**Acceptance criteria:**
- [x] Tasks 208 to 214 are done, the owner's boxes and the two runs another builder's ports blocked aside: B932 in
  `pixi run e2e` (Task 213) and `show /talker --on 71` beside the bench (Task 212).
- [x] The open question of plan.md is parked: the PID of an rmw_zenoh node waits with `zenoh` (Task 208).

**Verification:**
- [ ] The boxes of Tasks 208 to 214, the open ones included

**Dependencies:** none of this section; `timeline` reads `/proc` first (R810)

**Files likely touched:**
- see Tasks 208 to 214

**Estimated scope:** Medium

### Task 188: New screenshots without this machine's interface names (step `publish`, open)

**Description:** `docs/shots/networks/systems-dark.png`, `systems-light.png` and `refused-light.png` show the build
machine's real network interface names in the address form: the fake server lists the host's own interfaces (Q13 of
SPEC-web, "The interfaces of the fake server's form"). A public repository should not show them.

**Acceptance criteria:**
- [x] The three files show no interface name of this host in the address form: the systems server of the browser
  tests runs `web/e2e/serve.py`, which gives the form `lo`, `eth0`, `wlan0` and `docker0` (Q13 of SPEC-web changed
  first). What a user's `serve` lists does not change. The scan rows still name `eno1`: it comes from the fixture
  `tests/fixtures/scan_networks.json`, not from the host, and a generic onboard name; changing it would rewrite the
  fixture and every B40x test that names it.
- [x] B406 still passes, and `SHOTS=1` with B406 writes the three files again (only B406 ran with `SHOTS=1`, so no other screenshot changed).
- [x] No other file under `docs/shots/` shows a host name, a user name or an interface name; each of the 18 was looked at: they show the fake source, `fake-host` and the scenarios' names only.

**Verification:**
- [x] Tests pass: `pixi run e2e` (78 passed)
- [ ] Manual check: the owner looks at the three new files

**Dependencies:** none; it must be done before Task 189

**Files likely touched:**
- `docs/shots/networks/`, `web/e2e/systems.spec.ts`, and for the first way `src/roslurk/cli.py`,
  `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 189: Publish from a new repository with one commit (step `publish`, open)

**Description:** The history before the release holds machine paths, the old screenshots of Task 188, a home path,
the build machine's host name and the other branches of the builders (the release audit of 2026-11-30 counted nine).
A forced push of an orphan branch to `mn297/roslurk` does not remove that history: GitHub keeps the refs of each
pull request (`refs/pull/N/head`) in the repository, and PR #1 and the later ones point at the old commits, which
anyone can then fetch. So the public release goes to a NEW repository whose only history is one commit of the tree
as it is on the day of the release, and the push names only `main` and the version tag. The orphan push is not an
option.

**Acceptance criteria:**
- [x] (owner) The owner creates the new, empty public repository. If it must be named `mn297/roslurk`, the old one is
  renamed first and stays private, since the ADRs and task files cite its commit ids. Done on 2026-11-30 in another
  order: the owner made `mn297/roslurk-dev`, private, which now holds every branch; deleted the old
  `mn297/roslurk`; and made a new, empty `mn297/roslurk`. It is private until the owner opens it (Task 191).
- [x] The new repository holds one commit: `git log --oneline | wc -l` prints 1 in a fresh clone on the day of the
  push. `tools/publish_snapshot.py` made it (R987,
  [ADR-119](../docs/decisions/ADR-119-one-public-commit-per-release.md)). Each later run with a changed tree adds
  one commit.
- [ ] The push names `main` and the tag only, never `--all` or `--mirror`: `git ls-remote NEW_URL` lists
  `refs/heads/main` and `refs/tags/vX.Y.Z` and nothing else, no `refs/pull/*`. On 2026-11-30 it listed `HEAD` and
  `refs/heads/main` only; the tag is open until Task 191.
- [x] `git log --format='%ae %ce' | sort -u` prints only `mn297@users.noreply.github.com`.
- [x] `git grep -n "/home/"` over the public tree prints no machine path, the build machine's host name is in no
  file, and `dds.json` is not in it. The one match is the placeholder `/home/USER`.

**Verification:**
- [x] Manual check: a fresh clone of the public repository passes `pixi install && pixi run web-install &&
  pixi run test && pixi run -e release build` (345 passed; `check_dist: 0 problems`; 2026-11-30)

**Dependencies:** Tasks 188 and 190

**Files likely touched:**
- none; this is a git operation by the owner

**Estimated scope:** Small

### Task 190: The findings of the security audit (step `publish`, see Tasks 194 to 207)

**Description:** The review before the first public release listed 15 missing or weak input checks of `serve`, the
scan, the observer, the text output and the page. Each has its own task, Tasks 194 to 207 (step `input-checks`),
with the requirements R951 to R966 and [ADR-106](../docs/decisions/ADR-106-serve-answers-only-its-own-origin.md) to
[ADR-109](../docs/decisions/ADR-109-bounded-claims-and-sightings.md). `serve` binds `127.0.0.1` by default and has
no login; `--host` opens it to a network.

**Acceptance criteria:**
- [x] Each finding of the review has a task in 194 to 207 with its own acceptance criteria, or a line that says why
  it is not fixed. All 15 are fixed: 1 in 195, 2 in 196, 3 and 10 in 204, 4 and 15 in 206, 5 in 198, 6 in 202, 7 in
  203, 8 in 197, 9 in 205, 11 and 12 in 199, 13 in 200, 14 in 201.
- [ ] `SECURITY.md` names the versions that get fixes.
- [ ] Private vulnerability reporting is on in the repository settings (Task 191), so the link of `SECURITY.md`
  works.

**Verification:**
- [x] Tests pass: `pixi run test`, with one new test per fixed finding (F951 to F964, W951, W952, B951, B952)

**Dependencies:** Tasks 194 to 207

**Files likely touched:**
- named by Tasks 194 to 207

**Estimated scope:** see Tasks 194 to 207

### Task 191: Upload to PyPI and make the repository public (step `publish`, open)

**Description:** The owner's steps. Nothing here was run: the builder has no PyPI account and must not push.

**Acceptance criteria:**
- [ ] (owner) The name `roslurk` is free on PyPI on the day, or the owner picks another and
  [ADR-076](../docs/decisions/ADR-076-product-named-roslurk.md) is superseded.
- [ ] (owner) PyPI has a trusted publisher for the project: owner `mn297`, repository `roslurk`, workflow
  `publish.yml`, environment `pypi`. The repository has an environment `pypi`.
- [ ] (owner) Private vulnerability reporting is on in the repository settings.
- [ ] The repository is public, after Tasks 188 to 190.
- [ ] The tag `v0.1.0` is pushed; the publish workflow is green; `https://pypi.org/project/roslurk/0.1.0/` shows
  the README with working links.
- [ ] On a machine with no checkout: `pipx run roslurk --version` prints `roslurk 0.1.0`, and the install check of
  SPEC-cli passes on the wheel from PyPI.
- [ ] On Linux aarch64, `pip install roslurk` is tried once and the README's note is corrected to what happened.

**Verification:**
- [ ] Manual check: the install check, with its real output written into SPEC-cli

**Dependencies:** Tasks 186, 188, 189, 190 and 192

**Files likely touched:**
- `spec/SPEC-cli.md`, `README.md`, `CHANGELOG.md` (the release date)

**Estimated scope:** Small

### Task 192: The owner's word on the three rulings (step `decisions`, open)

**Description:** ADR-100 to ADR-102 are builder's rulings. The owner was told Apache-2.0 and has not confirmed it in
words.

**Acceptance criteria:**
- [ ] (owner) ADR-100: Apache-2.0 or MIT; the version 0.1.0; the holder line "The roslurk authors".
- [ ] (owner) ADR-101: the build hook.
- [ ] (owner) ADR-102: the build task and trusted publishing.
- [ ] (owner) The Builder's rules for `release` of SPEC-cli, each kept or changed.

**Verification:**
- [ ] Each ADR's Status reads Accepted, or a new ADR supersedes it

**Dependencies:** none

**Files likely touched:**
- `docs/decisions/`, and for MIT: `LICENSE`, `NOTICE`, `pyproject.toml`, `README.md`, `tools/build_notices.py`,
  `THIRD_PARTY_NOTICES.md`

**Estimated scope:** XS

### Task 193: The licence texts and holders of the 40 message packages (step `licences`, open)

**Description:** The RoboStack install holds no licence file for a message package, so the notices give the licence
each `package.xml` declares and no holder. Eleven packages declare a plain `BSD`: `ackermann_msgs`,
`controller_manager_msgs`, `geographic_msgs`, `gps_msgs`, `map_msgs`, `moveit_msgs`, `object_recognition_msgs`,
`octomap_msgs`, `pcl_msgs`, `tf2_msgs` and `unique_identifier_msgs`.

**Acceptance criteria:**
- [ ] For each of the 40 packages, the upstream repository and its `LICENSE` file at the packaged version are read,
  and written into a data file that `tools/build_notices.py` reads.
- [ ] Each of the eleven `BSD` packages has its exact SPDX id; the expression in `pyproject.toml` follows.
- [ ] The notices hold each holder line that an upstream file states, and every distinct text.
- [ ] F906 checks the new rows.

**Verification:**
- [ ] Tests pass: `pixi run test`; `pixi run -e msgdb notices` writes the same bytes twice

**Dependencies:** none

**Files likely touched:**
- `tools/build_notices.py`, a new data file under `tools/`, `THIRD_PARTY_NOTICES.md`, `pyproject.toml`,
  `tests/test_release.py`

**Estimated scope:** Medium

### Task 208: The spec of `local-processes`, ADR-103 to ADR-105 and these tasks (step `local-processes`)

**Description:** Before any code, the four specs hold the requirements and tests of local programs, three ADRs
record the builder's rulings, and plan.md Phase 12 names the step.

**Acceptance criteria:**
- [x] SPEC-snapshot holds R921 to R923 with F921 to F923, the `local` section of schema 2, and the scenario's
  `programs` section; SPEC-observer R924 to R927 with F924 to F927 and what is and is not guaranteed; SPEC-cli R928
  to R930 with F928 to F930 and the `show` rows; SPEC-web R931 to R933 with F931, W932, W933 and B932.
- [x] ADR-103 to ADR-105 are written as "Proposed: a builder's ruling, open for the owner", and the index lists them.
- [x] plan.md Phase 12 names the step and the three rulings; the rmw_zenoh question is parked with `zenoh`.
- [ ] (owner) ADR-103, ADR-104 and ADR-105 are accepted or changed.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` (291 passed, 2026-11-30)
- [x] Manual check: this task's commit touches docs, specs and tasks only

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-snapshot.md`, `spec/SPEC-observer.md`, `spec/SPEC-cli.md`, `spec/SPEC-web.md`,
  `spec/capability-map.md`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`

**Estimated scope:** Medium

### Task 212: R929 and R930 the program rows of `show` and `show --cmdline` (step `local-processes`)

**Description:** `programs.program_rows`; `text.detail_text` prints them under each `process` line; `show` takes
`--cmdline`, and `read_source` passes it to `observe` for `show` only.

**Acceptance criteria:**
- [x] F929 and F930 pass; F126 and F127 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` (302 passed)
- [ ] Manual check: `pixi run roslurk show /talker --on 71` beside the bench names the bench's `talker` binary.
  Not run: domain 71 belonged to another builder's slow tests that day; it is the owner's or a later builder's.

**Dependencies:** Task 211

**Files likely touched:**
- `src/roslurk/programs.py`, `src/roslurk/text.py`, `src/roslurk/cli.py`, `tests/test_programs.py`

**Estimated scope:** Small

### Task 214: README, changelog and the status of `local-processes` (step `local-processes`)

**Description:** The README says what `show` and the panel show of a local process; the 0.1.0 entry of the
changelog names it; the specs' Status cells and START-HERE say what is built.

**Acceptance criteria:**
- [x] F150, F907 and F910 pass.
- [x] Each requirement R921 to R933 has a Status cell that names its tests' result.
- [ ] (owner) The Checkpoint of `release` in plan.md: "Local nodes show PID and executable", after the manual check
  of Task 212 and a look at the panel.

**Verification:**
- [x] Tests pass: `pixi run test` (302 passed), `pixi run web-test` (144 passed), `pixi run web-build` (exit 0)

**Dependencies:** Tasks 212 and 213

**Files likely touched:**
- `README.md`, `CHANGELOG.md`, `START-HERE.md`, `spec/*.md`, `tasks/plan.md`, `tasks/todo.md`
## `distros`: six ROS 2 distributions, each measured

The slice is Phase 13 of [plan.md](plan.md). Its rules are R1001, R1002, R1005 and R1007 in
[../spec/SPEC-observer.md](../spec/SPEC-observer.md), R1003 in [../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md),
R1004 and R1008 in [../spec/SPEC-cli.md](../spec/SPEC-cli.md), and R1006 in [../spec/SPEC-web.md](../spec/SPEC-web.md).
Tasks 220 to 227 are built (2026-11-30); Tasks 228 to 237 are open. Tasks 215 to 219 are not used.

Every command that starts ROS or DDS processes runs with `CYCLONEDDS_URI` unset: `env -u CYCLONEDDS_URI pixi run
test-distro humble`. The distro tests use domain 73.

### Task 227: Checkpoint (step `checkpoint`)

**Acceptance criteria:**
- [x] `pixi run test`: 302 passed.
- [x] The six `test-distro` runs: 11 passed each. S1002 then got one run per vendor, 12 tests in all, and its two
  runs passed on each distribution.
- [x] `env -u CYCLONEDDS_URI pixi run -e bench test-slow`: 51 passed in 477 s, the 11 `distro` tests among them; no bench process and no container left.
- [x] `pixi run -e release build`: 0 problems.
- [ ] `pixi run e2e`: not run. Another builder holds its ports; the page's code did not change. Moved to Task 237.

### Task 228: Host and PID of a Humble Fast DDS process (step `open`)

**Description:** Fast DDS 2.6.12, Humble's, announces no `fastdds.physical_data.*` property (measured on the
Humble bench, 2026-11-30), so a Humble Fast DDS node shows no host and no PID, and can never read stale. On
roslurk's own host the participant's unicast port, which Cyclone gives as `__NetworkAddresses`, is in the socket
table of `ss -H -ulnp` with the PID and the process name. Task 187 reads the executable from the PID.

**Acceptance criteria:**
- [ ] A spec says where the PID of a participant with no announced PID comes from, and what another host shows.
- [ ] On the Humble bench the Fast DDS talker shows this host's name and its PID; `FACTS` of
  `tests/slow/test_distros.py` no longer has `fast_dds_process` false for Humble.
- [ ] A process of another user or another host shows neither, and nothing is guessed.

**Verification:**
- [ ] `pixi run test`; `env -u CYCLONEDDS_URI pixi run test-distro humble`

**Dependencies:** best after Task 187, which reads `/proc` for the executable

**Files likely touched:** `src/roslurk/assemble.py`, `src/roslurk/host.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Medium

### Task 229: The scan's probe and the `lo` address on a localhost-range system with Cyclone DDS 11 (step `open`)

**Description:** On Lyrical and Rolling, `roslurk scan` and `--on D:lo` show the Fast DDS nodes of a system started
with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` and not its Cyclone DDS 11.0.1 nodes (S1012 asserts it). Such a
node sits on the default interface with multicast off and pings `localhost`; it does not answer an observer bound
to `lo`. An observer with `RANGE_XML` reads both (S1006). Measured: `lo` plus the physical interface, multicast
on, reads only the Fast DDS node; the same with multicast off was not tried.

**Acceptance criteria:**
- [ ] A ruling says what the address of such a system is: `D:lo` with another config, or a new form.
- [ ] `roslurk scan` lists both vendors of a range system on Lyrical and Rolling, and its row's address reads both.
- [ ] A system bound to `lo` (S401, S1007) and Humble's `ROS_LOCALHOST_ONLY=1` system still read.
- [ ] `FACTS` no longer has `FAST_ONLY`, and S1012 asserts both vendors on all six.

**Verification:**
- [ ] The six `test-distro` runs; S9, S102, S103, S401 in the Jazzy slow suite

**Dependencies:** none

**Files likely touched:** `src/roslurk/dds_config.py`, `src/roslurk/scan.py`, `spec/SPEC-scan.md`,
`spec/SPEC-observer.md`, a new ADR

**Estimated scope:** Medium

### Task 230: `roslurk env` for a system started with the range variable (step `open`)

**Description:** Under the env lines of `roslurk env D:lo`, `ros2 node list` on `rmw_cyclonedds_cpp` listed no node
of a `LOCALHOST`-range system on Iron, Jazzy and Kilted, and the Fast DDS node only on Lyrical. With
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in the shell and no `CYCLONEDDS_URI` it listed both on Jazzy, Kilted and
Lyrical (2026-11-30). `env` cannot tell such a system from one bound to `lo`. The README names the limit.

**Acceptance criteria:**
- [ ] A ruling says which lines `env` prints for which system, and how it tells them apart, or that the user says.
- [ ] A test like S1007 passes on a range system on Iron, Jazzy, Kilted, Lyrical and Rolling.
- [ ] H103, the owner's check on the b2 workspace, is run with the new lines.

**Verification:**
- [ ] The six `test-distro` runs

**Dependencies:** Task 229 decides the address

**Files likely touched:** `src/roslurk/cli.py`, `src/roslurk/dds_config.py`, `spec/SPEC-cli.md`, `README.md`

**Estimated scope:** Small

### Task 231: The distributions as Ubuntu packages them (step `open`)

**Description:** Five of the six benches are RoboStack builds. Kilted's Fast DDS there announces a type that
Cyclone refuses; whether the Ubuntu build of Kilted does is not known. The images `ros:jazzy-ros-base` and
`osrf/ros:humble-desktop` are local; `DockerInstall` of `tests/slow/bench.py` already runs an image.

**Acceptance criteria:**
- [ ] A Dockerfile and an image per distribution that Ubuntu packages (Humble, Jazzy, Kilted, Lyrical), each with
  the demo nodes, the action tutorials and `rmw_cyclonedds_cpp`.
- [ ] The `distro` tests pass on each image, or each difference from the RoboStack build is a row of `FACTS` and a
  line of the README.

**Verification:**
- [ ] `env -u CYCLONEDDS_URI pixi run test-distro NAME` for each image, under the bench lock

**Dependencies:** none

**Files likely touched:** `tests/slow/docker/`, `tests/slow/bench.py`, `tests/slow/test_distros.py`, `README.md`

**Estimated scope:** Medium

### Task 232: `rmw_zenoh_cpp`, Connext and a Discovery Server on each distribution (step `open`)

**Description:** Not measured in `distros`. Every RoboStack channel holds `rmw_zenoh_cpp` (0.1.11 on Humble to
0.14.0 on Rolling), and the Kilted, Lyrical and Rolling environments install it with `ros-base`; the default RMW of
all six was Fast DDS. The scan's Discovery Server rows (S402) ran on Jazzy only. No Connext was installed.

**Acceptance criteria:**
- [ ] On each distribution a talker on `rmw_zenoh_cpp` is started beside roslurk: what `scan`, the summary and the
  page say is recorded, and the README states it. Amended 2026-12-01: `zenoh` (Phase 15, Tasks 296 to 311) builds
  the reading of rmw_zenoh, measured on Jazzy only: `rmw_zenoh_cpp` 0.2.11 on the bench, 0.2.13 on the owner's
  stack. On each other distribution, record whether `roslurk scan` lists the talker's `zenoh:D` row and
  `roslurk ls --on zenoh:D` lists it; the README claims a distribution only after its run. Run this after Task 306.
- [ ] S402 runs on each distribution's `fast-discovery-server`; Fast DDS 3's server may differ.
- [ ] Connext stays "untested" in the README unless a licence and an install exist.

**Verification:**
- [ ] The runs above, under the bench lock

**Dependencies:** none

**Files likely touched:** `tests/slow/test_distros.py`, `README.md`

**Estimated scope:** Small

### Task 233: The announced type of a ROS writer as a definition, off the taps thread (step `open`)

**Description:** From Kilted on (Fast DDS) and Lyrical on (Cyclone) a ROS 2 writer announces its XTypes type.
Fetched, it decodes a message type that no folder and no built-in set holds, with no `--msgs`. ADR-112 dropped the
fetch for ROS writers: it took 2.0 s per type on the taps thread on Lyrical, and Kilted's types fail.

**Acceptance criteria:**
- [ ] The fetch runs on a thread of its own; a tap opens at once and is never reopened for it.
- [ ] The server uses the fetched texts only when no folder and no built-in text has the announced hash.
- [ ] On Lyrical a custom message type decodes with no `--msgs`; the taps of 20 types open within 1 s.
- [ ] No type lookup request is sent for a type whose definition roslurk already holds.

**Verification:**
- [ ] `pixi run test`; the `test-distro` runs of `kilted`, `lyrical` and `rolling`; S310

**Dependencies:** none

**Files likely touched:** `src/roslurk/dds_taps.py`, `src/roslurk/dds_observer.py`, `src/roslurk/server.py`,
`spec/SPEC-observer.md`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 234: Iron's definitions and the page's own set (step `open`)

**Description:** RoboStack has no Iron channel, so the database holds no Iron text. Of the 189 message types of the
Iron image, 187 have a hash the database holds; `rosbag2_interfaces/msg/ReadSplitEvent` and `WriteSplitEvent` do
not. The page's own fallback set is `ros2jazzy` of `@foxglove/rosmsg-msgs-common`; the package may hold sets of
other distributions (not checked).

**Acceptance criteria:**
- [ ] The Iron image's `.msg` files and hashes are a fifth part of the database, or the README says which Iron
  types show as hex.
- [ ] The page's fallback set is one that fits a system with no announced hash, or the spec says why Jazzy's stays.

**Verification:**
- [ ] `pixi run test`, `pixi run web-test`, `pixi run test-distro iron`

**Dependencies:** none

**Files likely touched:** `tools/build_msgdb.py`, `pixi.toml`, `web/src/decode.ts`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 235: Cyclone's `invalid type object` lines on Kilted (step `open`)

**Description:** Beside two or more Fast DDS processes of Kilted, roslurk's standard error shows pairs of Cyclone
lines: `ddsi_xt_type_init_impl with invalid type object` and `ddsi_xt_type_add_typeobj with invalid type object`
(42 lines in one test with three Fast DDS processes). The Fast DDS processes ask each other for their types,
and Cyclone hears the answers. roslurk reads the system all the same. The lines come from the Cyclone C library.

**Acceptance criteria:**
- [ ] The lines no longer reach the user's terminal, and a real Cyclone error, such as a refused config, still does.
- [ ] The way does not call Python from a Cyclone thread.

**Verification:**
- [ ] `env -u CYCLONEDDS_URI pixi run test-distro kilted` with a test that reads the standard error of
  `roslurk ls`

**Dependencies:** none

**Files likely touched:** `src/roslurk/dds_observer.py` or `src/roslurk/dds_readers.py`, `spec/SPEC-observer.md`

**Estimated scope:** Small

### Task 236: The name of another host whose Fast DDS 3 processes announce a machine ID (step `open`)

**Description:** For a Fast DDS 3 process of another machine roslurk shows 32 hex digits as the host (ADR-115). A
Cyclone process of the same machine announces the host's name, and both announce their addresses. No second host
was measured.

**Acceptance criteria:**
- [ ] A ruling says how such a host is named, and what a machine with only Fast DDS 3 processes shows.
- [ ] A fast test with two participants of one address, one of each vendor.

**Verification:**
- [ ] `pixi run test`

**Dependencies:** a second host for the owner's check

**Files likely touched:** `src/roslurk/assemble.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 237: The owner's word, the owner's systems, and the browser tests (step `open`)

**Description:** What needs the owner or another builder's ports.

**Acceptance criteria:**
- [ ] The owner accepts or changes ADR-110 to ADR-115.
- [ ] H1001: on the owner's Humble sim (`dds:0:br-...`, 8 Fast DDS processes),
  `pixi run roslurk ls --on ADDR > /tmp/roslurk-h1001.txt 2>&1` lists its nodes, and a click on a topic in
  `pixi run roslurk serve --on ADDR` shows a decoded message `from roslurk's built-in set (Humble)`. Expected: the
  node names of ADR-093's run; the panel says `unchecked: the writers announce no hash`.
- [ ] `pixi run e2e` passes on this branch. Not run in `distros`: another builder held its ports. The page's code
  did not change.

**Verification:**
- [ ] The owner's two commands; `pixi run e2e`

**Dependencies:** none

**Estimated scope:** XS

### Task 238: The Kilted suite failed 2 of 12 tests in one run of five (step `open`)

**Description:** On the merged branch `pixi run test-distro kilted` gave `2 failed, 10 passed` once and `12 passed`
in the four runs after it (2026-11-30). The failing run did not keep the names of the two tests. It ran while the
browser tests and a package build loaded the machine. The five other distributions passed 12 of 12 in the same pass.
Kilted's own Cyclone `ros2 topic pub` is known to end with a segmentation fault beside Fast DDS publishers.

**Acceptance criteria:**
- [ ] The two tests are named, with the cause: the machine's load, Kilted's own crash, or a fault in roslurk.
- [ ] If the cause is in roslurk, then a test that fails every time shows it, and the fault is fixed.

**Verification:**
- [ ] `env -u CYCLONEDDS_URI pixi run test-distro kilted` passes 20 runs in a row, with the output of each run kept

**Dependencies:** none

**Files likely touched:** `tests/slow/test_distros.py`, `tests/slow/bench.py`

**Estimated scope:** Small

## `release`: what the release audit of 2026-11-30 left open

The audit's other findings are fixed: R971 to R986 in [../spec/SPEC-cli.md](../spec/SPEC-cli.md) and
[../spec/SPEC-web.md](../spec/SPEC-web.md), with [ADR-116](../docs/decisions/ADR-116-a-newline-in-a-name-prints-escaped.md)
to [ADR-118](../docs/decisions/ADR-118-python-3-12-to-3-13-and-cyclonedds-11-1.md).

### Task 239: A topic whose writers announce no hash reads as Humble's type (step `open`)

**Description:** With no announced hash, `builtin_choice` picks the oldest distribution that holds the type, Humble
([ADR-113](../docs/decisions/ADR-113-one-message-database-for-four-distributions.md), R1006 in
[../spec/SPEC-web.md](../spec/SPEC-web.md)). That is right for a Humble writer. It is wrong for a later system whose
writer announces no hash, and for every topic when no hash reaches the server at all: `serve --no-subscribe` opens no
tap, and a replay of `serve --from FILE` has none. Then the panel's type tree shows Humble's definition of a type
that Jazzy or later changed, such as `sensor_msgs/msg/Range` (`float32 variance`) or `builtin_interfaces/msg/Time`,
and says nothing of it.

**Acceptance criteria:**
- [ ] With no hash, the type tree's head names the distribution whose text it shows, such as `as Humble defines it`.
- [ ] (owner) The owner rules whether a hash that any writer of the same system announces picks the distribution for
  the topics with none, and the spec says so before it is built.
- [ ] A test shows a `--no-subscribe` page of a Jazzy system and the text it reads.

**Verification:**
- [ ] Tests pass: `pixi run test`, `pixi run web-test`

**Dependencies:** none

**Files likely touched:** `src/roslurk/definitions.py`, `web/src/TypeBlock.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 240: A killed 1 Hz topic reads `1.0 Hz` for up to 30 s (step `open`)

**Description:** `RateCounter.state` in `src/roslurk/rates.py` reads a topic slower than one sample per 5 s window
from the gap between its last two samples, until `STALE_SECONDS`, 30 s, after the last one. When the writer of a 1 Hz
topic is killed, its row keeps `1.0 Hz` for up to 30 s, beside a card that reads `process ended, still announced`
within a second (R810).

**Acceptance criteria:**
- [ ] A slow topic stops reading its rate once its silence is longer than a set number of its own gaps (for example
  3), and never later than 30 s; the spec gives the number.
- [ ] A test with a 1 Hz scripted tap that stops shows the rate gone within that time.

**Verification:**
- [ ] Tests pass: `pixi run test`

**Dependencies:** none

**Files likely touched:** `src/roslurk/rates.py`, `tests/test_taps.py`, `spec/SPEC-observer.md`

**Estimated scope:** XS

### Task 241: One fixture for both wildcard matchers (step `open`)

**Description:** The page matches the `ignore` patterns of the URL with its own matcher (`nameMatches` in
`web/src/doctor.ts`), a copy of Python's `query.name_matches`. No shared fixture checks that the two agree. A scratch comparison by
the release audit of 96,338 cases found 0 differences; nothing keeps it so.

**Acceptance criteria:**
- [ ] A fixture under `tests/fixtures/` holds the cases, such as `changes_fold.json` does for the fold rule, and a
  Python test and a web test each check their matcher against it.

**Verification:**
- [ ] Tests pass: `pixi run test`, `pixi run web-test`

**Dependencies:** none

**Files likely touched:** `tools/write_fixtures.py`, `tests/test_doctor.py`, `web/src/doctor.test.ts`

**Estimated scope:** XS

### Task 242: Split `server.py` and `feed.py` (step `open`)

**Description:** `src/roslurk/server.py` is over 1,000 lines: the hubs, the tap desk, the outbox, the recorder, the
request guard and the routes. `src/roslurk/feed.py` does five jobs: number snapshots, keep the history, read
recordings, follow an observer, and watch observers for a time. Design debt the release audit named; no behaviour is
wrong.

**Acceptance criteria:**
- [ ] (owner) The owner says whether the split comes before or after the first upload.
- [ ] Each new module has one job and its own test file; no test changes but its imports.

**Verification:**
- [ ] Tests pass: `pixi run test`, `pixi run -e bench test-slow`, `pixi run e2e`

**Dependencies:** none

**Files likely touched:** `src/roslurk/server.py`, `src/roslurk/feed.py`, `spec/SPEC-web.md`, `spec/SPEC-snapshot.md`

**Estimated scope:** Medium

### Task 243: The browser tests and the slow tests are not in CI (step `open`)

**Description:** `.github/workflows/ci.yml` runs the fast tests, the web unit tests and the two builds. The browser
tests need Chrome and the slow tests real ROS nodes and multicast, so a browser or DDS regression shows only on the
owner's machine (the builder's rule "Tests in CI" of SPEC-cli). Task 191 covers the first CI run and Task 238 the
Kilted flake.

**Acceptance criteria:**
- [ ] CI runs `pixi run e2e` on a runner with Chrome.
- [ ] CI runs `pixi run -e bench test-slow` on a runner that allows multicast on `lo`, or the spec says why it cannot.

**Verification:**
- [ ] Both jobs pass on GitHub

**Dependencies:** Task 191

**Files likely touched:** `.github/workflows/ci.yml`, `tests/test_release.py` (F909)

**Estimated scope:** Small

### Task 244: Marks within about 25 s of each other overlap on an hour-long live strip (step `open`)

**Description:** A live page's axis runs from the oldest kept entry to now (R814, R982). A mark is 7 px wide, so after
an hour two changes less than about 25 s apart share one place on a usual strip; the topmost takes the click. The
arrow keys still reach every entry. A replay's axis ends at its newest entry since R982.

**Acceptance criteria:**
- [ ] (owner) The owner picks the rule on real data, one tick box per option: a window of the last N minutes that
  scrolls, marks that stack, or a zoom on the strip.
- [ ] A web test shows two changes 5 s apart in an hour-long history at two places, or the chosen rule's equivalent.

**Verification:**
- [ ] Tests pass: `pixi run web-test`, `pixi run e2e`

**Dependencies:** none

**Files likely touched:** `web/src/timeline.ts`, `web/src/TimelineStrip.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Small

## `early-rows`: the systems list fills as the scan finds things

Built on 2026-11-30 on the branch `streaming-scan`: Tasks 246 to 253 are in
[archive/early-rows.md](archive/early-rows.md). The spec is R1020 to R1026 in [../spec/SPEC-scan.md](../spec/SPEC-scan.md),
R1027 in [../spec/SPEC-observer.md](../spec/SPEC-observer.md), R1030 to R1036 in
[../spec/SPEC-web.md](../spec/SPEC-web.md) and R1037 in [../spec/SPEC-cli.md](../spec/SPEC-cli.md); the steps are in
[plan.md](plan.md), Phase 14. The tasks below are what the slice left open. Tasks 258 and 259 are not used.

### Task 254: The owner's word and the owner's network (step `open`)

**Description:** Three rulings of the builder wait for the owner:
[ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) (the scan reports its result so far; `done`;
schema 2; `--stream`), [ADR-122](../docs/decisions/ADR-122-quick-look-at-the-shells-domain.md) (the scan probes the
shell's domain on each physical interface) and
[ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md) (the stream on
`GET /api/scan`, the remembered scan, the words of the list). The builder measured on the bench only: one machine,
domain 71. The owner's case is a robot on a wired interface, another machine. The builder prepares and stops.

**Acceptance criteria:**
- [ ] (owner) The owner accepts or changes ADR-121, ADR-122 and ADR-123.
- [ ] (owner) H1020: with a robot on the wired interface, `pixi run roslurk serve --port 8767`, then open
  http://127.0.0.1:8767. The row of the robot, such as `dds:0:eno1`, shows about one second after the page, while the
  scan bar still runs. Before, it came with the whole scan, after 10 s.
- [ ] (owner) H1021: reload the page within a minute. The rows of the last scan show at once, under
  `Rows from a scan N s ago. A new scan is running.`, and the fresh rows replace them.
- [ ] (owner) H1022, optional, on the laptop with two subnets on the B2's cable: the listening line of
  `pixi run roslurk scan` names no entry of `enp7s0`, and the robot's row still reads `dds:0:192.168.123.222` when
  the scan hears it. The quick look leaves out an interface with two addresses (Task 257).

**Verification:**
- [ ] The owner's words, or `pixi run roslurk scan --json --stream > /tmp/roslurk-h1020.ndjson 2> /tmp/roslurk-h1020.txt`:
  the builder expects a line with the robot's row in the first second, `"done":false`, and a last line with
  `"done":true` after 10 s.

**Dependencies:** none

**Files likely touched:** `docs/decisions/`, `spec/SPEC-scan.md`, `spec/SPEC-web.md`

**Estimated scope:** XS

### Task 255: How long and how often the quick look joins the robot's network (step `open`)

**Description:** Each scan joins the shell's domain on each physical interface for the whole listening time, 10 s by
default: every page load with the list shown, and every `Scan again`. Each participant on that network sends the
probe its endpoint lists once per scan, as it does for `ros2 topic list`. The rows come in the first second
(C1020: 0.44 s), so the probes off `lo` could leave after about 3 s; a participant that starts later is still heard
by multicast. `serve` has no flag that makes the list's scan passive. ADR-122 names both options and chose
neither.

**Acceptance criteria:**
- [ ] (owner) The owner says whether the probes off `lo` end after a set time, and which.
- [ ] (owner) The owner says whether `serve` gets a flag such as `--scan-passive`, for a network where roslurk must
  send nothing.
- [ ] Each "yes" is a requirement in [../spec/SPEC-scan.md](../spec/SPEC-scan.md) or
  [../spec/SPEC-cli.md](../spec/SPEC-cli.md), with a fast test, and S1020 still passes.
- [ ] A number says what one quick look costs a system of the scale target: the packets and bytes that 300 nodes
  send one probe, counted on the bench with `tcpdump` or Cyclone's own counters.

**Verification:**
- [ ] Tests pass: `pixi run test`, `pixi run -e bench test-slow`

**Dependencies:** Task 254

**Files likely touched:** `src/roslurk/scan.py`, `src/roslurk/cli.py`, `spec/SPEC-scan.md`, `tests/test_scan.py`

**Estimated scope:** Small

### Task 256: Remembered rows leave the list when the first fresh row comes (step `open`)

**Description:** The page replaces the scan it holds with each message and merges nothing (ADR-123). So when a page
shows three remembered rows and the new scan's first partial result holds one row, the other two leave the list
until the scan hears their systems again, up to the listening time later. B1021 shows it: four rows, then two, then
four. A row that leaves under the pointer is a bad target.

**Acceptance criteria:**
- [ ] (owner) The owner picks the rule on real data, one tick box per option: as built; the remembered rows stay,
  marked old, until the new scan ends; the remembered rows stay until the new scan has as many rows.
- [ ] The chosen rule is in [../spec/SPEC-web.md](../spec/SPEC-web.md) (R1033), and W1021 and B1021 show it.

**Verification:**
- [ ] Tests pass: `pixi run web-test`, `pixi run e2e`

**Dependencies:** Task 254

**Files likely touched:** `web/src/scanStream.ts`, `web/src/SystemsList.tsx`, `web/e2e/early.spec.ts`

**Estimated scope:** Small

### Task 257: What the slice did not measure (step `open`)

**Description:** Four facts of `early-rows` rest on one machine or on a reading of Cyclone's documentation, and one
case is left out: an interface with two subnets.

**Acceptance criteria:**
- [ ] The quick look probes an interface with two or more IPv4 addresses, as the owner's laptop on the B2's cable
  has, and a process found there gets the row of the address on its own subnet. Today such an interface is not
  probed, so the robot's row comes when the scan hears it. A probe needs an address of what it finds: Cyclone
  participants announce theirs in the property `__NetworkAddresses`; Fast DDS's property is not known. A test with
  two sightings of one participant, one per address, shows the row.
- [ ] A scan with the shell on the domain of a system kept on localhost (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`,
  and `ROS_LOCALHOST_ONLY=1` on Humble) is measured on each distribution of the bench: the probe on a physical
  interface reads none of its processes, or the spec says which row they get. On Jazzy it read none, by hand on
  2026-11-30: one row, `dds:72:lo`, as S102 gives. No test holds it: the slow suite runs with the shell on domain 71,
  where no such system runs. Humble, Iron, Kilted, Lyrical and Rolling are not measured.
- [ ] The quick look is measured on a second machine: a participant on another host gets the row of the interface
  that reaches it. H1020 of Task 254 may answer this.
- [ ] `tools/` or a test shows that Cyclone answers a new participant by unicast, which is why one observer on
  several interfaces cannot name the arrival (ADR-122, read, not measured).
- [ ] A `serve` that stops while its scan child runs: the child ends at once, or the spec says that it runs to the
  end of its listening time. Today it runs on, up to `--scan-seconds`, as it did before this slice.

**Verification:**
- [ ] `pixi run test-distro NAME` for each distribution, under the bench lock; `pixi run -e bench test-slow`

**Dependencies:** none

**Files likely touched:** `src/roslurk/scan.py`, `tests/test_scan.py`, `tests/slow/test_scan.py`,
`tests/slow/test_distros.py`, `src/roslurk/server.py`

**Estimated scope:** Medium

## `release`: the README's GIFs

The README shows seven GIFs, each recorded by `pixi run -e demo promo` on the mock systems (R989 and R990 in
[../spec/SPEC-cli.md](../spec/SPEC-cli.md),
[ADR-126](../docs/decisions/ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md)). Tasks 260 and 261 are
the builder's; Tasks 262 to 265 are what they left open.

### Task 260: The promo recorder, its privacy filter, the mock network and the seven GIFs (step `publish`)

**Description:** A script records the README's GIFs from the real page and the real command line on mock systems,
with a caption per step, a visible pointer and a filter that keeps this machine's names out of every frame.

**Acceptance criteria:**
- [x] `pixi run -e demo promo [SCENE ...]` starts the systems and `serve`, runs the scene, stops what it started and
  writes `docs/media/SCENE.gif`; the scenes are `graph`, `inspect`, `search`, `doctor`, `timeline`, `scan`, `cli`.
- [x] `tools/demo_systems.py` has six systems: `hil` with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on base + 3 and
  `sorter` behind a Discovery Server on base + 4 are new; `cell` runs Cyclone DDS only; a killed child leaves the
  others running.
- [x] Every payload from `serve` to the recorded page and every line of the terminal scene passes
  `web/promo/redact.ts`; a real value left in a payload stops the scene.
- [x] The README shows each GIF by an absolute raw URL with an alt text, `graph.gif` under the opening paragraph.
- [x] The status bar no longer wraps its state and counts (R991 in [../spec/SPEC-web.md](../spec/SPEC-web.md)).

**Verification:**
- [x] Tests pass: `pixi run test` (F989, F990), `pixi run web-test` (W990), `pixi run e2e` (B991)
- [x] The builder looked at a contact sheet and at full-size frames of each GIF: no host name, user name, home path,
  real interface name or address in any panel.
- [ ] Manual check: the owner looks at the seven GIFs (Task 262)

**Dependencies:** none

**Files likely touched:** `tools/promo.py`, `tools/demo_systems.py`, `web/promo/`, `docs/media/`, `README.md`,
`CONTRIBUTING.md`, `pixi.toml`, `spec/SPEC-cli.md`, `spec/SPEC-web.md`, `web/src/styles.css`

**Estimated scope:** Large

### Task 261: The `scan` scene on the systems list that fills while the scan runs (step `publish`)

**Description:** The slice `early-rows` was merged while the recorder was built: the list's rows come while the scan
runs, as one JSON line per result. `page.route` hands a page a whole answer at once, so the rows would all have come
at the scan's end.

**Acceptance criteria:**
- [x] The page's request for the scan stream goes to a relay in the recorder, which passes each line through the
  filter as it comes (`scanRelay` in `web/promo/stage.ts`).
- [x] The filter keeps the quick look of a mock domain and drops one of another domain; `serve` and the terminal
  scene run with `ROS_DOMAIN_ID` set to the first mock domain, so no quick look joins domain 0.
- [x] The scene opens the list while it records, waits for a row, then for the address each mock system ends on,
  then for the unread line; it points at no row whose address still holds two interfaces.

**Verification:**
- [x] `pixi run -e demo promo scan` exits 0; the contact sheet `build/promo/sheets/scan.png` was looked at
- [x] Tests pass: `pixi run web-test` (W990)

**Dependencies:** the slice `early-rows`

**Files likely touched:** `web/promo/stage.ts`, `web/promo/redact.ts`, `web/promo/scenes.spec.ts`,
`docs/media/scan.gif`

**Estimated scope:** Small

### Task 266: The README's images draw in a private repository (step `publish`)

**Description:** The README linked each GIF by a full raw URL into `mn297/roslurk`. GitHub serves such a URL of a
private repository only with a token, so the owner saw no image, on either repository. The README now names each
image by its path, and the build writes the full URLs into the package's description (R992, ADR-127).

**Acceptance criteria:**
- [x] The README names each of its seven images as `docs/media/NAME.gif` and holds no raw URL.
- [x] `METADATA` of the wheel and `PKG-INFO` of the sdist hold the seven images with the full raw URL.
- [x] `tools/check_dist.py` reports an image without a full URL in a built archive's description.
- [ ] (owner) The GIFs draw on the README of `mn297/roslurk-dev` and of `mn297/roslurk`, as GitHub shows it.

**Verification:**
- [x] Tests pass: `pixi run test` (F992, F990, F907)
- [x] Build succeeds: `pixi run -e release build`, `check_dist: 0 problems`, `twine check` passed

**Dependencies:** Task 260

**Files likely touched:** `README.md`, `hatch_build.py`, `pyproject.toml`, `tools/check_dist.py`,
`tests/test_release.py`, `tests/test_promo.py`, `spec/SPEC-cli.md`, `docs/decisions/`, `CONTRIBUTING.md`

**Estimated scope:** Small

### Task 262: The owner's word on the GIFs and on ADR-126 (step `publish`, open)

**Description:** The builder chose the set, the stories, the captions, the dark scheme, the size (1600 x 1000 px,
12 frames per second) and the font of the captions (JetBrains Mono). ADR-126 and ADR-128 are proposed.

**Acceptance criteria:**
- [ ] (owner) Each GIF: keep, change the story or the captions, or drop.
- [ ] (owner) The frame: a page 1200 px wide, captured at 2x and scaled to 1600 px. The page's 12 px text is 16 px in
  the GIF.
- [ ] (owner) The caption bar: JetBrains Mono at 25 px, left-aligned, or another font.
- [ ] (owner) `cli.gif` shows `roslurk scan` and not `roslurk scan -v`: with `-v` the scan of the six systems prints
  about 50 lines, and the table scrolls off the terminal.
- [ ] (owner) ADR-126 and ADR-128 are accepted or changed.

**Verification:**
- [ ] The owner has looked at `docs/media/*.gif` on the README as GitHub draws it

**Dependencies:** Task 260

**Files likely touched:** `web/promo/scenes.spec.ts`, `docs/media/`, `docs/decisions/`

**Estimated scope:** Small

### Task 263: The status bar in a narrow window, and beside the systems list (step `open`)

**Description:** R991 keeps the status bar on one line: the selection text takes the room that is left, and the
counts are cut short when the other parts do not fit. Under about 920 px of width for the graph's half the counts
are gone and the tools on the right, `search topics`, `settings`, `legend` and `fit`, leave it; the page then
scrolls sideways. With the systems list open at its start width of 440 px, that is every window under about 1370 px.
The `scan` scene records at 1200 px with `doctorBar=false` and `search=false` for that reason. Before R991 the state
and the counts wrapped there, and the tools left at about the same width.

**Acceptance criteria:**
- [ ] (owner) A rule for a narrow bar, such as a search field that shrinks, a second row, or a menu.
- [ ] A browser test shows `fit` inside a window 1200 px wide with the systems list open, and inside one 800 px wide
  without it.

**Verification:**
- [ ] Tests pass: `pixi run e2e`

**Dependencies:** none

**Files likely touched:** `web/src/styles.css`, `web/src/StatusBar.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 264: The recorder is not in CI, and needs Chrome (step `open`)

**Description:** `pixi run -e demo promo` needs installed Chrome, the `demo` environment and free DDS domains, so no
workflow runs it. A change of a `data-testid` that a scene uses is found only at the next recording. The fast test
F990 checks the scene names, the files and their sizes, not the scenes.

**Acceptance criteria:**
- [ ] (owner) Either the recorder stays a tool run by hand before a release, or a workflow runs it with the browser
  tests (Task 243).

**Verification:**
- [ ] The choice is written into `CONTRIBUTING.md`

**Dependencies:** Task 243

**Files likely touched:** `.github/workflows/`, `CONTRIBUTING.md`

**Estimated scope:** Small

### Task 265: A Fast DDS system and a `lo`-bound system on one domain show as one row (step `open`)

**Description:** The README says that two systems on one domain ID get one row each when no interface reaches both.
With the mock `cell` on domain 42 and the `pendant` bound to `lo` on the same domain, `roslurk scan` printed one row,
`dds:42:IFACE,lo`, while the cell held Fast DDS processes. With every process of the cell on Cyclone DDS the scan
prints `dds:42:IFACE` and `dds:42:lo`, and the mock cell is now built that way (R989). `scan.tranches` joins two
participants that share an interface: `scan -v` said `heard dds:42 on lo`, so a process of the mixed cell was heard
by multicast on `lo`, where the pendant is. Whether the pendant and such a process exchange data was not measured.
The page also holds a `duplicate` finding back for 25 s (`DUPLICATE_HOLD_MS`), which the README does not say.

**Acceptance criteria:**
- [ ] A slow test starts a Fast DDS talker with its default interfaces and a Cyclone DDS listener bound to `lo` on
  one domain, and records whether they match and how many rows the scan prints.
- [ ] (owner) If they do not match: a rule that gives two rows, or a README sentence that names the case.
- [x] The README's text on the page's findings says that a `duplicate` shows after it stood for 25 s.

**Verification:**
- [ ] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`

**Dependencies:** none

**Files likely touched:** `src/roslurk/scan.py`, `tests/slow/test_scan.py`, `spec/SPEC-scan.md`, `README.md`

**Estimated scope:** Small

### Task 267: R1040 to R1043 definitions of actions and services (step `open`, owner's ask)

**Description:** The owner clicked `/move_action` on 2026-12-01 and saw no definition. The database held `.msg` files
only, and the panel drew a definition for a topic only
([ADR-129](../docs/decisions/ADR-129-definitions-of-services-and-actions.md), proposed). The database now also holds
the parts of 128 services and 38 actions, picked by the hash their endpoints announce; `std_srvs` joins its packages.
An action's panel shows its goal, result and feedback. A service of a node opens to its request and response.

**Acceptance criteria:**
- [x] F1040 to F1044, W1040, W1041, B1040 and S1040 pass.
- [x] S308 and S1011 pass; S1011 names the one service that only Rolling has.
- [ ] (owner) The look of the action panel and of the service folds, and ADR-129.

**Verification:**
- [x] Tests pass: `pixi run test` (376), `pixi run web-test` (159), `pixi run e2e` (84)
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow` (57)
- [x] Checked by hand on the mock `cell` (domain 92): the three action rows that showed no definition show their
  parts; 24 of 24 service parts of `move_group` have one; each comes from Jazzy's text.

**Dependencies:** Task 225 (the four distributions)

**Files likely touched:** `tools/build_msgdb.py`, `src/roslurk/definitions.py`, `src/roslurk/server.py`,
`web/src/TypeBlock.tsx`, `web/src/InspectPanel.tsx`

**Estimated scope:** Medium

### Task 268: R1044 a fresh page moves to a system with activity (step `open`, owner's ask)

**Description:** The owner on 2026-12-01: "we should open main view to the view with activity when launch browser in case
user see empty and let down at start". A fresh page opens the shell's address and leaves it for the busiest system of
the scan when its view stays empty for 2 s
([ADR-130](../docs/decisions/ADR-130-a-fresh-page-moves-to-a-system-with-activity.md), proposed).

**Acceptance criteria:**
- [x] W1044 and B1044 pass; B1044 fails with the move disabled.
- [ ] (owner) ADR-130: the 2 s, the busiest row, and that a click or a key ends it.

**Verification:**
- [x] Tests pass: `pixi run test` (378), `pixi run web-test` (160), `pixi run e2e` (85)
- [x] Checked by hand with the mock `amr` and `cell` on domains 91 and 92 and an empty domain 0: the first page drew the
  AMR's 19 cards from 2.6 s on, a second page from 2.0 s on.

**Dependencies:** none

**Files likely touched:** `web/src/App.tsx`, `web/src/systems.ts`

**Estimated scope:** Small

### Task 269: R1045 the topic table opens by default (step `open`, owner's ask)

**Description:** The owner asked on 2026-12-01 for the topic table on by default
([ADR-131](../docs/decisions/ADR-131-topic-table-opens-with-its-own-filter.md), proposed). `table` lists `true`
first. The tests that used `table=true` as the value off the default now use `table=false`; B208, B211 and C206 open
with `table=false`, as they switch the table on. The promo scenes open with `table=false`; no GIF is recorded again.

**Acceptance criteria:**
- [x] W201 and B1045 pass; B208, B211, C206, W219, W223, W405, W605 and W818 pass with `table=false` as the changed value.

**Verification:**
- [x] Tests pass: `pixi run web-test` (164), `pixi run e2e` (90), `pixi run test` (378)

**Dependencies:** none

**Files likely touched:** `web/src/settings.ts`, `web/e2e/cards.spec.ts`, `web/promo/scenes.spec.ts`

**Estimated scope:** Small

### Task 270: R1046 and R1047 the table's filter and its dragged height (step `open`, owner's ask)

**Description:** A filter field over the table's headers hides the rows whose name and types do not hold its text,
with the count `N of M topics`; Escape empties it. The search still lights and hides nothing. The table's top edge is
a drag handle: 240 px at the start, 120 to 900 px, kept in `App` beside the two panel widths
([ADR-131](../docs/decisions/ADR-131-topic-table-opens-with-its-own-filter.md), proposed).

**Acceptance criteria:**
- [x] W1046, W1047, B1046 and B1047 pass; W406 and B407 still pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` (164), `pixi run e2e` (90), `pixi run test` (378)

**Dependencies:** Task 269

**Files likely touched:** `web/src/topicRows.ts`, `web/src/TopicTable.tsx`, `web/src/panels.ts`,
`web/src/ResizeHandle.tsx`, `web/src/App.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 271: R1048 the theme setting and its button (step `open`, owner's ask)

**Description:** A setting `theme`: `system` (default), `light`, `dark`, `sepia`, `sequoia`, set as `data-theme` on
`<html>`. Each colour token holds `light-dark(LIGHT, DARK)` and `color-scheme` picks one, so `system` follows the
browser as before. A `◐` button in the status bar steps through the five values. The owner picked the four palettes
on 2026-12-01; they replace the light and dark values of ten tokens
([ADR-132](../docs/decisions/ADR-132-theme-setting.md), proposed). The `dataviz` validator passes the ten process
colours on each of the four grounds. B8 checks the new `--bg` of each scheme. The README's GIFs show the old dark
palette until they are recorded again.

**Acceptance criteria:**
- [x] W1048 and B1048 pass; B8 (new `--bg` values), B207, B309, B406 and B501, which emulate a scheme, still pass.
- [x] B991 passes: the theme button filled the bar at 1100 px, and the selection's gap moved inside it (R991).
- [ ] (owner) H1048: the five values on a live page.

**Verification:**
- [x] Tests pass: `pixi run web-test` (164), `pixi run e2e` (90), `pixi run test` (378)

**Dependencies:** none

**Files likely touched:** `web/src/settings.ts`, `web/src/SettingsPanel.tsx`, `web/src/StatusBar.tsx`,
`web/src/App.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 272: R1049 a click on a timeline mark shows that mark's snapshot (step `open`, owner's ruling)

**Description:** The owner on 2026-12-01: "each mark is a snapshot ... we click a snapshot we see the snapshot,
intuitive design". A change mark opens its own entry, the newest one too; a stale note keeps the entry of its time;
the steps do not change ([ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md), proposed).
`entryBefore` became `markEntry`. The mark-click halves of W815 and B801 are retired (CONSTRAINTS.md, Exceptions;
that change goes in its own commit). B802 and B803 step back once after the click; B982 clicks the second mark. The
promo scene `timeline` clicks the stale note's mark, which shows the camera; its GIF is not recorded again.

**Acceptance criteria:**
- [x] W1049 and B1049 pass; W815 (steps), B801 (mark), B802, B803 and B982 pass.
- [ ] (owner) ADR-133, and H801 by the new rule.

**Verification:**
- [x] Tests pass: `pixi run web-test` (164), `pixi run e2e` (90), `pixi run test` (378)

**Dependencies:** none

**Files likely touched:** `web/src/timeline.ts`, `web/src/useTimeline.ts`, `web/e2e/timeline.spec.ts`,
`web/promo/scenes.spec.ts`

**Estimated scope:** Small

### Task 273: R1051 three font variables and the setting `font` (step `open`, owner's pick)

**Description:** `styles.css` names every font by `--font-mono`, `--font-ui` or `--font-table`. A setting `font`
(`mono` default, `inter`, `plex`, `system`) sets the last two, written as `data-font` on `<html>`. `--font-mono` never
changes, so the cards keep `CHAR_PX` and the layout key
([ADR-135](../docs/decisions/ADR-135-font-setting-and-two-shipped-fonts.md), proposed). W201 lists 59 fields.

**Acceptance criteria:**
- [x] W1051 and B1051 pass; W201, W224, W601 and B203 pass with the new field.

**Verification:**
- [x] `pixi run web-test` 165 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0
- [x] `pixi run e2e`: 95 passed

**Dependencies:** none

**Files likely touched:** `web/src/settings.ts`, `web/src/SettingsPanel.tsx`, `web/src/App.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 274: R1052 Inter and IBM Plex Sans ship in the page, the wheel and the notices (step `open`)

**Description:** The six latin files (400, 600, 700) and the two licence texts go to `web/src/fonts/`, declared with
`@font-face`. `serve` answers a `.woff2` with `font/woff2`. `build_notices.py` lists both fonts with the OFL-1.1 text;
`pyproject.toml`'s `license` adds `OFL-1.1`; `check_dist.py` requires the six files
([ADR-135](../docs/decisions/ADR-135-font-setting-and-two-shipped-fonts.md), proposed).

**Acceptance criteria:**
- [x] B1052 passes; F904, F905 and F906 pass with the fonts; `pixi run notices` writes the file in the tree, byte
  for byte, twice.
- [x] A built wheel holds the six font files, and `check_dist.py` passes on it: `python -m build --no-isolation`
  into a scratch folder, `check_dist: 0 problems`, `twine check --strict` passed both; the fonts are 141 971 bytes
  of the 1 124 790-byte wheel. `License-Expression` ends in `AND OFL-1.1`.

**Verification:**
- [x] `pixi run test` 378 passed; B1052 passes in `pixi run e2e`

**Dependencies:** Task 273

**Files likely touched:** `web/src/fonts/`, `web/src/styles.css`, `src/roslurk/server.py`, `tools/build_notices.py`,
`tools/check_dist.py`, `tests/test_release.py`, `pyproject.toml`, `NOTICE`, `THIRD_PARTY_NOTICES.md`

**Estimated scope:** Small

### Task 275: R1053 to R1055 the owner's fixed look (step `open`, owner's picks)

**Description:** UI text at 13 px, small capital headings, tabular digits, title strips on cards and boxes, and the
table's dense, shaded rows with a ground by state (`data-state` on the row) under a filled header bar. A hover lays
`--group` over any ground ([ADR-134](../docs/decisions/ADR-134-one-fixed-look-from-the-look-lab.md), proposed).

**Acceptance criteria:**
- [x] B1053 and B1055 pass.
- [x] B991 passes unchanged. In the default font `mono` the bar's parts other than the counts take 944 px, 1068 px
  with the padding and the gaps. A bar narrower than that draws the search field 60 px wide, not 180 px; then the
  counts are cut, and last the doctor's text and the subscribed text.
- [ ] (owner) H1053: the look in each theme, in `mono` and `inter`.

**Verification:**
- [x] `pixi run web-test` 165 passed
- [x] `pixi run e2e`: 95 passed

**Dependencies:** Task 273

**Files likely touched:** `web/src/styles.css`, `web/src/TopicTable.tsx`

**Estimated scope:** Small

### Task 276: R1056 panel heads that do not overlap at their minimum width (step `open`)

**Description:** With the mono font at 13 px, the doctor panel's head (`doctor` and its counts) overlapped itself.
Each side panel's head and the systems list's head wrap to a second line instead of a fixed height
([ADR-134](../docs/decisions/ADR-134-one-fixed-look-from-the-look-lab.md), proposed).

**Acceptance criteria:**
- [x] B1056 passes in `mono` and `inter` at the minimum widths of Panels. With the old fixed heights the doctor's
  counts and the systems list's `Scan again` button leave their heads in both fonts.

**Verification:**
- [x] B1056 passes in `pixi run e2e`

**Dependencies:** Task 275

**Files likely touched:** `web/src/styles.css`

**Estimated scope:** Small

### Task 277: R1057 a second click on the sorted header reverses the table (step `open`, owner's ask)

**Description:** A setting `tableDir` (`natural`, `reverse`) after `tableSort`. A click on the current order's header
flips it; a click on another header sorts by it with `natural`. `aria-sort` and the header's arrow follow
([ADR-136](../docs/decisions/ADR-136-table-direction-keys-and-row-grounds.md), proposed). W201 lists 60 fields.

**Acceptance criteria:**
- [x] W1057 and B1057 pass; W201, W223, W224, W601 and B208 pass with the new field.

**Verification:**
- [x] `pixi run web-test` 173 passed; `pixi run e2e` 101 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0

**Dependencies:** none

**Files likely touched:** `web/src/settings.ts`, `web/src/SettingsPanel.tsx`, `web/src/topicRows.ts`,
`web/src/TopicTable.tsx`, `web/src/App.tsx`

**Estimated scope:** Small

### Task 278: R1058 the keys walk the table's rows (step `open`, owner's ask)

**Description:** The rows' box is a `grid` that Tab reaches, with `aria-activedescendant` on the selected row. Up,
Down, Home and End select a row as a click does (`stepRow`); Left and Right stay with the timeline
([ADR-136](../docs/decisions/ADR-136-table-direction-keys-and-row-grounds.md), proposed).

**Acceptance criteria:**
- [x] W1058 and B1058 pass; B208, B209 and the inspect tests that read the table's rows still pass.

**Verification:**
- [x] `pixi run web-test` 173 passed; `pixi run e2e` 101 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0

**Dependencies:** none

**Files likely touched:** `web/src/topicRows.ts`, `web/src/TopicTable.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 279: R1059 a ground for a silent row and for the doctor's errors (step `open`, owner's ask)

**Description:** A row carries `data-silent` while its rate reads `silent`, and `data-doctor` (`error` or `warning`,
while `doctorMarks` is on) from `topicSeverities` in `doctor.ts`. Each takes a faint ground, the doctor's also its
3 px bar; the text on them takes `--text`; a lit row keeps `--hl`
([ADR-136](../docs/decisions/ADR-136-table-direction-keys-and-row-grounds.md), proposed).

**Acceptance criteria:**
- [x] W1059 and B1059 pass; the doctor tests pass unchanged. B1055 opens with `doctorMarks`, `showRate` and
  `tableRate` off: its `/scan` row now takes the error ground.
- [x] B1059 measures every text on the three new grounds at 4.5:1 or more in `light`, `dark`, `sepia` and `sequoia`,
  at rest and under the hover's shade (lowest 8.09, `dark` `warning` under the hover); the numbers are in the spec.

**Verification:**
- [x] `pixi run web-test` 173 passed; `pixi run e2e` 101 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0

**Dependencies:** none

**Files likely touched:** `web/src/doctor.ts`, `web/src/TopicTable.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 280: R1060 to R1062 field filters, the field's ground, and the filter in the URL (step `open`, owner's ask)

**Description:** `parseFilter` reads the terms of polish.md (`type:Image`, `node:amcl`, `writers:0`, `rate<1`,
`-type:Log`, `doctor:error` and the rest) and names the first bad term; `filterRows` applies the good terms with the
rate and the doctor's severities. The field is green or red with the bad term named. The URL key `tableFilter`
holds the text ([ADR-137](../docs/decisions/ADR-137-table-filter-language-in-the-url.md), proposed).

**Acceptance criteria:**
- [x] W1046, W1060 and W1062 pass; B1046, B1061 and B1062 pass.

**Verification:**
- [x] `pixi run web-test` 173 passed; `pixi run e2e` 101 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0

**Dependencies:** Task 279 (`doctor:` reads `topicSeverities`)

**Files likely touched:** `web/src/topicRows.ts`, `web/src/url.ts`, `web/src/TopicTable.tsx`, `web/src/App.tsx`,
`web/src/styles.css`, `README.md`

**Estimated scope:** Medium

### Task 281: R1063 a filter from a cell (step `open`, owner's ask)

**Description:** A right click on a cell, or Shift+F10 and the context-menu key on the rows' box, opens a menu with
`filter by this value` and `hide this value`; each appends `cellTerm`'s term to the filter text
([ADR-137](../docs/decisions/ADR-137-table-filter-language-in-the-url.md), proposed).

**Acceptance criteria:**
- [x] W1063 and B1063 pass.

**Verification:**
- [x] `pixi run web-test` 173 passed; `pixi run e2e` 101 passed; `pixi run test` 378 passed; `pixi run web-build` exit 0

**Dependencies:** Task 278 (the keyboard's menu opens on the selected row), Task 280

**Files likely touched:** `web/src/topicRows.ts`, `web/src/TopicTable.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 282: The owner's word on the table after Wireshark (step `open`, owner check)

**Description:** The owner tries the five steps in each theme and rules on ADR-136 and ADR-137.

**Acceptance criteria:**
- [ ] (owner) H1057: "table accepted" or a list of what is wrong.
- [ ] (owner) ADR-136 and ADR-137 accepted, or overruled.

**Verification:**
- [ ] H1057 on `pixi run roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767`

**Dependencies:** Tasks 277 to 281

## `release`: the demo network

The owner on 2026-12-01: a demo network in the page of a plain `roslurk serve`, a fake scenario shaped like the `amr`
mock robot, which nobody may take for a live system; then turtlesim as the first demo
([docs/research/polish.md](../docs/research/polish.md), section 4;
[ADR-138](../docs/decisions/ADR-138-a-demo-address-plays-a-bundled-mock-robot.md) and
[ADR-139](../docs/decisions/ADR-139-turtlesim-types-in-the-built-in-set.md), proposed).

### Task 283: R1070 and R1071 the scenario keys and the fake observer the demos need (step `open`, owner's ruling)

**Description:** A scenario names its host, joins nodes in one process by `pid`, gives an endpoint its QoS, and holds
many samples in one file (`split`). The fake observer names that host, reads `ended` inside the loop, and sends a
topic's taps nothing while every writer's process has ended.

**Acceptance criteria:**
- [x] F1070 and F1071 pass; F10, F11, F14, F303 and F307 pass unchanged, so every fixture keeps its bytes.

**Verification:**
- [x] `pixi run test`: 387 passed

**Dependencies:** none

**Files likely touched:** `src/roslurk/scenario.py`, `src/roslurk/fake_observer.py`

**Estimated scope:** Small

### Task 284: R1072 and R1073 the address words `demo` and `demo-amr` (step `open`, owner's ruling)

**Description:** Two more addresses, which `sources.open_observer` plays from the bundled scenarios: `demo` is
turtlesim, `demo-amr` the AMR. Every command that takes `--on` takes them; `env` refuses them.

**Acceptance criteria:**
- [x] F1072 and F1073 pass.
- [x] `roslurk --on demo`, `roslurk doctor --on demo` (exit 0, clean) and `roslurk doctor --on demo-amr` (exit 1, one
  error and one info) print the robots with no robot in reach.

**Verification:**
- [x] `pixi run test`: 387 passed

**Dependencies:** Task 283

**Files likely touched:** `src/roslurk/address.py`, `src/roslurk/sources.py`, `src/roslurk/cli.py`

**Estimated scope:** Small

### Task 285: R1074 to R1076 the bundled scenarios, their tool, the wheel and the README (step `open`, owner's ruling)

**Description:** `tools/demo_scenario.py` writes `src/roslurk/demo/turtlesim.json` from its `TURTLESIM` table and
`amr.json` from `amr(faults=True)`, with their samples; `amr(faults=True)` gains the `near-name` fault. The wheel
carries both; the README says how to open them.

**Acceptance criteria:**
- [x] F1074, F1075 and F1076 pass; F904 passes with the demo files.
- [x] Turtlesim checked against the real Jazzy turtlesim 1.8.4 and `turtle_teleop_key` on domain 71: names, types,
  QoS, the action, 62.5 Hz for the pose and the colour, the serialized bytes.
- [x] `pixi run -e release build` holds both scenarios and the 21 samples, and `check_dist` finds no problem.

**Verification:**
- [x] `pixi run test`: 387 passed
- [x] `pixi run -e release build`: `check_dist: 0 problems`, `twine check` passed. The 23 demo files take 6.2 kB
  packed in the wheel, about 12 kB with their zip and RECORD entries (123 kB unpacked); turtlesim's types add 2.0 kB
  to the database.

**Dependencies:** Task 284

**Files likely touched:** `tools/demo_scenario.py`, `tools/demo_systems.py`, `src/roslurk/demo/`, `tools/check_dist.py`,
`README.md`

**Estimated scope:** Medium

### Task 286: R1077 and R1078 the demo rows and the mark in the page (step `open`, owner's ruling)

**Description:** Two rows under the scanned rows, turtlesim first, each with `not a live system`; the status bar reads
`not a live system` in place of `live` while a demo is open. No setting is added. Beside the systems list at
960 px the bar was already wider than the window with any address (Task 263); the mark adds about 90 px there.

**Acceptance criteria:**
- [x] B1077 and B1078 pass; B1044 and B991 pass unchanged.
- [x] Checked in Chrome on a plain `roslurk serve` (shell domain 72): the two rows under seven scanned rows, and the
  fresh page moved to a scanned system, not a demo. Turtlesim: `doctor: clean`, the pose at 63 Hz with `x` and `y` on
  a circle, `/turtle1/cmd_vel` at 1.0 Hz, the Pose definition from the built-in set (Jazzy), the action's parts. The
  AMR: its rates, a `/scan` message, the two findings, the stale mark at 40 s (with `/scan` selected, `silent` and
  `1 error, 2 info`), the restart mark at 60 s.

**Verification:**
- [x] `pixi run web-test`: 165 passed
- [x] `pixi run e2e`: 97 passed

**Dependencies:** Task 284

**Files likely touched:** `web/src/systems.ts`, `web/src/SystemsList.tsx`, `web/src/StatusBar.tsx`,
`web/src/styles.css`, `web/e2e/systems.spec.ts`

**Estimated scope:** Small

### Task 287: R1079 turtlesim's types in the built-in set (step `open`, owner's ask)

**Description:** The msgdb features add `turtlesim` (Humble, Jazzy) and `turtlesim_msgs` (Kilted, Lyrical);
`pixi run msgdb` and `pixi run notices` write the set and the notices again.

**Acceptance criteria:**
- [x] F1079 passes; F320 counts 40, 42, 42 and 41 packages; F906 passes with the two new rows.
- [x] 30 types added, no other entry changed; the Jazzy hashes equal the real turtlesim's.

**Verification:**
- [x] `pixi run test`: 387 passed

**Dependencies:** none

**Files likely touched:** `pixi.toml`, `pixi.lock`, `src/roslurk/ros_msgs.json.gz`, `THIRD_PARTY_NOTICES.md`, `NOTICE`,
`README.md`

**Estimated scope:** Small

### Task 288: The owner's word on the demos (step `open`, owner check)

**Description:** H1078: the two demos in a plain `roslurk serve`, and the rulings of ADR-138 and ADR-139.

**Acceptance criteria:**
- [ ] (owner) H1078: "demos accepted" or a list of what is wrong.
- [ ] (owner) ADR-138: the words `demo` and `demo-amr`, the AMR's second fault, the topics left out, turtlesim's 1 Hz
  drive and its background colour.
- [ ] (owner) ADR-139: turtlesim's types in the set, and the Qt they pull into two msgdb environments.

**Verification:**
- [ ] The owner's word in this task.

**Dependencies:** Tasks 285 to 287

**Files likely touched:** none

**Estimated scope:** Small

### Task 290: R1090 a line of badges under the README's title (step `open`)

**Description:** Four badges as `<img>` tags from img.shields.io: PyPI version, Python versions, licence, CI
([ADR-140](../docs/decisions/ADR-140-readme-badges-are-no-images-of-the-tree.md), proposed).

**Acceptance criteria:**
- [x] F1090 passes; F907, F990 and F992 pass unchanged.
- [ ] (owner) The four badges draw on the README of the public repository and on PyPI.

**Verification:**
- [x] `pixi run test`: 388 passed

**Dependencies:** none

**Files likely touched:** `README.md`, `tests/test_readme.py`

**Estimated scope:** Small

### Task 291: R1091 the inspect panel's two steps of type and a message's two tones (step `open`)

**Description:** The owner found the inspect panel hard to read. A name is 12 px and a detail 11 px muted; a line
parts the blocks; the message and the definition take the full width; a decoded message shows names muted and values
plain ([ADR-134](../docs/decisions/ADR-134-one-fixed-look-from-the-look-lab.md), proposed).

**Acceptance criteria:**
- [x] W1091 and B1091 pass; B1053 and the inspect tests B302 to B309 pass unchanged.
- [ ] (owner) H1091: the panel reads well on a topic with a message, in the theme the owner uses.

**Verification:**
- [x] `pixi run web-test`: 174 passed
- [x] `pixi run e2e`: 104 passed

**Dependencies:** Task 275

**Files likely touched:** `web/src/styles.css`, `web/src/MessageBlock.tsx`, `web/src/messageView.ts`

**Estimated scope:** Small

### Task 292: R1092 a light set of GIFs for the README and a dark set beside it (step `publish`, owner's ruling)

**Description:** The owner ruled on 2026-12-01 that the README of 0.2.0 shows light GIFs, with a dark set of the same
scenes beside them ([ADR-141](../docs/decisions/ADR-141-light-readme-gifs-and-a-dark-set.md), proposed).
`pixi run -e demo promo --theme light|dark`, `light` by default, opens each page with that `theme` in its URL and
colours the caption bar and the terminal page to match. A light recording writes `docs/media/`, a dark one
`docs/media/dark/`. Both sets show the look of ADR-134. The `doctor` scene waits for 21 nodes on `amr`, which the
`battery_monitor` fault added.

**Acceptance criteria:**
- [x] F1092 passes; F990, F992 and F993 pass unchanged.
- [x] `graph`, `inspect`, `search`, `doctor` and `timeline` recorded in both themes with `--base-domain 51`. The
  builder viewed three frames or more of each GIF.
- [x] `scan` and `cli` recorded in both themes, once the owner's demo let go of port 11845: light 10.5 MB and dark
  10.7 MB in all.
- [x] The hero `graph` on the owner's storyboard: the whole page of `amr`, then the camera moves in on the graph, the
  topic table with `type:sensor_msgs` and the live message, and back out (R990, Design). Light 3.9 MB at 12 frames
  per second, dark 3.7 MB at 10; the status bar reads whole in both full views.
- [x] `pixi run -e release build`: `check_dist: 0 problems`; neither archive holds a file of `docs/`.
- [ ] (owner) The light set on the README as GitHub draws it, and the dark set where the owner uses it.

**Verification:**
- [x] `pixi run test`: 390 passed

**Dependencies:** Task 260

**Files likely touched:** `tools/promo.py`, `web/promo/stage.ts`, `web/promo/terminal.ts`,
`web/promo/scenes.spec.ts`, `web/promo/playwright.config.ts`, `tests/test_promo.py`, `docs/media/`

**Estimated scope:** Small

### Task 293: R1093 a list of the themes in the bar, in place of the button that steps (step `open`, owner's ruling)

**Description:** The owner ruled the stepping button out: a theme took up to four clicks. The `◐` button now opens a
list of the five themes ([ADR-132](../docs/decisions/ADR-132-theme-setting.md), proposed). The stepping half of B1048
is retired (CONSTRAINTS.md, Exceptions).

**Acceptance criteria:**
- [x] B1093 passes; B1048's forced-theme half, B1059 and B991 pass.

**Verification:**
- [x] B1093 passes in `pixi run e2e`

**Dependencies:** Task 271

**Files likely touched:** `web/src/StatusBar.tsx`, `web/src/styles.css`, `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 294: R1094 a new layout holds the read card at its place on the screen (step `open`, owner's report)

**Description:** The owner reported that the graph jumps whenever something changes. The view now moves with the
selected card, or the one nearest the centre ([ADR-142](../docs/decisions/ADR-142-a-new-layout-holds-the-read-card.md),
proposed). A layout that moves less is a later step: it needs a spike on ELK's interactive strategies.

**Acceptance criteria:**
- [x] W1094 passes.
- [x] B1094 passes; B4 passes with the clicked toggle held.
- [ ] (owner) H1094: on a system that changes, the card you read stays put; say whether the other cards' moves still
  break your focus.

**Verification:**
- [x] `pixi run web-test`: 175 passed
- [x] B1094 passes in `pixi run e2e`

**Dependencies:** none

**Files likely touched:** `web/src/viewport.ts`, `web/src/CardCanvas.tsx`, `web/src/lights.ts`

**Estimated scope:** Small

### Task 295: R1095 a double click on a table row moves the canvas to the topic (step `open`, owner's ask)

**Description:** One click selects as before. A double click, or Enter on the selected row, moves the canvas to the
cards at the topic's ends, at a zoom of 1 at most and with 30% of the window around them.

**Acceptance criteria:**
- [x] B1095 passes; B1058 and B1063 pass unchanged.

**Verification:**
- [x] B1095 passes in `pixi run e2e`

**Dependencies:** Task 278

**Files likely touched:** `web/src/TopicTable.tsx`, `web/e2e/table.spec.ts`

**Estimated scope:** Small

## `zenoh`: read an rmw_zenoh system as it runs

Specified 2026-12-01. The owner: "orchestrate full zenoh support for roslurk ... in bev_ws". The spec is R1100 to
R1103 in [../spec/SPEC-scan.md](../spec/SPEC-scan.md), R1104 to R1117 in
[../spec/SPEC-observer.md](../spec/SPEC-observer.md), R1118 and R1119 in
[../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md), R1120 in [../spec/SPEC-doctor.md](../spec/SPEC-doctor.md),
R1121 to R1124 in [../spec/SPEC-web.md](../spec/SPEC-web.md) and R1125 to R1129 in
[../spec/SPEC-cli.md](../spec/SPEC-cli.md); the steps and the rulings are in [plan.md](plan.md), Phase 15.

A task marked **Bench: yes** needs the Zenoh bench: `rmw_zenohd` on 127.0.0.1:17447 and rmw_zenoh nodes on domain 71
(`pixi run -e bench python -m tests.slow.bench up --zenoh --domain 71`, Task 303). No test talks to port 7447, where
the owner's stack runs, and no task stops or restarts the stack's Docker container.

### Task 311: The owner's stack, and the owner's word (step `owner-checks`)

**Description:** The owner reads the `bev_ws` stack with roslurk, and rules on ADR-144 to ADR-154 and the CONSTRAINTS
floor. The stack runs as root in Docker with `network_mode: host`, so H1117 expects the host and no PID. The PID check
is S1117 on the bench, or the owner's run on a system of the owner's own user. The builder prepares and stops; it
never marks an H box and never stops or restarts the stack's container. Bench: no.

**Acceptance criteria:**
- [ ] (owner) H1102: `pixi run roslurk scan > /tmp/roslurk-h1102.txt 2>&1` lists `zenoh:80` with the stack's
  processes, vendor `Zenoh`, found by `router`.
- [ ] (owner) H1121: in a shell with `RMW_IMPLEMENTATION=rmw_zenoh_cpp ROS_DOMAIN_ID=80`, `pixi run roslurk serve`
  opens the page on `zenoh:80` with the stack's graph.
- [ ] (owner) H1113: a selected topic, such as `/tf`, shows live messages and a rate.
- [ ] (owner) H1114: with a topic open for 5 min, Foxglove and the stack keep working.
- [ ] (owner) H1117: `pixi run roslurk ls --on zenoh:80 > /tmp/roslurk-h1117.txt 2>&1`: each node row names this
  host and no PID.
- [ ] (owner, optional) H1127: the `env` lines in a shell with `rmw_zenoh_cpp`.
- [ ] (owner) The owner accepts or changes ADR-144 to ADR-154 and the CONSTRAINTS.md floor of ADR-148.

**Verification:**
- [ ] The owner's words, or the `/tmp/roslurk-h11*.txt` files: the builder expects a `zenoh:80` row with three or
  more processes and no PID, and the nodes `/foxglove_bridge`, `/tf_relay` and `/tf_static_relay`.

**Dependencies:** Task 310

**Files likely touched:** `docs/decisions/`, `spec/`

**Estimated scope:** XS
