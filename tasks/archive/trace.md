# Done tasks: `trace`

Moved word for word from [../todo.md](../todo.md) on 2026-11-30; only the link paths changed. Tasks with an open
box stay there.

## `trace`: who feeds what, and what changed

### Task 138: R701 `GraphIndex` and `index` (step `index`)

**Description:** `query.py` gets `GraphIndex` and `index(snapshot)`: one read of the snapshot gives the participant,
node, topic and endpoint tables and, per node, the names of the topics it writes and reads. `label` gives a
participant's process label. Nothing else uses it yet; Task 149 moves the existing readers onto it.

**Acceptance criteria:**
- [x] F701 passes: the tables of both fixtures, `published`, `subscribed` and `label`.
- [x] C704's first number, the time of `index` on the 300-node fixture, is printed and written into SPEC-cli; it is
  under 20 ms.
- [x] `query.py` imports `model` and `labels` only.

**Verification:**
- [x] Tests pass: `pixi run test` (186 older tests, plus the new ones)
- [x] Manual check: `pixi run roslurk ls --from tests/fixtures/snapshot_small.json` prints what it printed before

**Dependencies:** Task 137

**Files likely touched:**
- `src/roslurk/query.py`, `tests/test_trace.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 139: R702 and R703 links and walks (step `index`)

**Description:** A new `trace.py` holds `Link`, `Reach`, `Step`, `Walk`, `links` and `walk`. A link is a topic from
a publisher node to a subscriber node, or an action from a client node to a server node (ADR-081). `walk` searches
breadth first from the seeds, up and down, and gives each link its hop numbers.

**Acceptance criteria:**
- [x] F702 passes: the three links of the small fixture; no service link, no link of an endpoint with no node, no
  link from a node to itself; the hidden links only with `show_hidden`.
- [x] F703 passes: the hop numbers of the four walks of the small fixture, and the three-node cycle.
- [x] C701 is printed and written into SPEC-cli: 1749 links and a walk of 13 hops on the 300-node fixture, under
  100 ms in sum.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `trace.py` imports `model` and `query` only

**Dependencies:** Task 138

**Files likely touched:**
- `src/roslurk/trace.py`, `tests/test_trace.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 140: R708 shortest paths (step `index`)

**Description:** `trace.shortest_paths` gives every path with the fewest hops between two nodes, at most
`PATHS_MAX` of them, with the count of all and the links between their neighbours (ADR-082).

**Acceptance criteria:**
- [x] F708 passes: the small fixture both ways, the diamond with its longer side route left out, two topics on one
  hop, and a node to itself.
- [x] C702 is printed and written into SPEC-cli: 12 hops and 9 paths between the two furthest nodes of the 300-node
  fixture, under 100 ms.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 139

**Files likely touched:**
- `src/roslurk/trace.py`, `tests/test_trace.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 141: R704 to R707 `roslurk graph`: text, JSON and Mermaid (step `graph-path`)

**Description:** The command `roslurk graph [PATTERN] [--up N] [--down N] [--mermaid]`. `text.graph_text` prints the
header and one section per hop; `messages.graph_json` writes the graph message; `text.mermaid_text` writes the
flowchart. `cmd_graph` gets its snapshot by the source rule, builds the index once, and returns 0 or 1.

**Acceptance criteria:**
- [x] F704 passes: exit 0; exit 1 with `no node matches` and close names; the graph message before the line with
  `--json`; exit 1 for an empty snapshot.
- [x] F705 passes: the four examples of SPEC-cli line for line; 20 rows per section, then a count; ASCII; no
  trailing space.
- [x] F706 passes: the graph message's keys in table order; `"up":null` for `all`.
- [x] F707 passes: the Mermaid example line for line; `--json` with `--mermaid` exits 2 before the command observes.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk graph /perception --from tests/fixtures/snapshot_small.json` prints the third
  example of SPEC-cli; `pixi run roslurk graph /simulation/unit1/node_210 --up 0 --down all --from
  tests/fixtures/snapshot_300.json | wc -l` prints 197 or fewer

**Dependencies:** Task 139

**Files likely touched:**
- `src/roslurk/cli.py`, `src/roslurk/text.py`, `src/roslurk/messages.py`, `tests/test_trace.py`,
  `tests/conftest.py` and `tests/test_cli.py` (the `empty_file` fixture moves), `spec/SPEC-cli.md`, `README.md`

**Estimated scope:** Medium

### Task 142: R709, R710 and R727 `roslurk path` and the field document (step `graph-path`)

**Description:** The command `roslurk path FROM TO`. `text.paths_text` prints each shortest path as a table;
`messages.paths_json` writes the paths message. F727 checks that SPEC-cli names every field of the new records.

**Acceptance criteria:**
- [x] F709 passes: exit 0 with the text; a leading `/` may be left out; exit 1 with the `no path` line, which names
  the other direction when one exists; exit 1 with `no node is named`; the paths message first with `--json`.
- [x] F710 passes: the example of SPEC-cli line for line; 20 paths, then a count; ` (+1)` after three names.
- [x] F727 passes.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk path /camera/driver /perception/tracker --from
  tests/fixtures/snapshot_small.json; echo $?` prints the example and `0`; the reverse prints the `no path` line and
  `1`

**Dependencies:** Tasks 140 and 141

**Files likely touched:**
- `src/roslurk/cli.py`, `src/roslurk/text.py`, `src/roslurk/messages.py`, `tests/test_trace.py`,
  `tests/test_wire_schema_doc.py` or `tests/test_trace.py` for F727, `spec/SPEC-cli.md`, `README.md`

**Estimated scope:** Small

### Task 143: R711 to R713 the change record: `diff`, `listed`, `folded` (step `changes`)

**Description:** A new `changes.py` holds `Change`, `diff`, `listed` and `folded`: one change per fact that differs
between two snapshots, keyed by names and never by a DDS id (ADR-084). A node's value is its participants, so a
restart is a `changed` node (ADR-083). It imports `model` and `query` only.

**Acceptance criteria:**
- [x] F711 passes: the 12 keys of the hand-built snapshot, in order, with their values.
- [x] F712 passes: the two frames of `scenario_small.json` both ways; equal snapshots; the restart with `processes`
  true and false; the rewire's four changes in order.
- [x] F713 passes: what `listed` hides and keeps; what `folded` names.
- [x] C703 is printed and written into SPEC-snapshot: 8 changes for one node taken out of the 300-node fixture,
  under 50 ms.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: no key that `diff` gives for the fixtures holds a 32-character hex id

**Dependencies:** Task 137

**Files likely touched:**
- `src/roslurk/changes.py`, `tests/test_changes.py`, `spec/SPEC-snapshot.md`, `spec/capability-map.md`

**Estimated scope:** Medium

### Task 144: R714, R716 and R717 the `changes` message and the change text (step `changes`)

**Description:** `messages.changes_json` writes the `changes` message. `text.change_lines` turns listed changes
into lines and leaves out the folded ones unless `verbose`. F716 checks that SPEC-snapshot names every field and key.

**Acceptance criteria:**
- [x] F714 passes: the example of SPEC-snapshot byte for byte; `"time":null`; `hidden`.
- [x] F716 passes.
- [x] F717 passes: the blocks of SPEC-cli line for line, plain and with `verbose`; the four node texts of
  ADR-083; the action server line; `2 endpoints -> 1 endpoint`; a `changed` topic.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 143

**Files likely touched:**
- `src/roslurk/messages.py`, `src/roslurk/text.py`, `tests/test_changes.py`, `tests/test_watch.py`,
  `tests/test_wire_schema_doc.py`, `spec/SPEC-snapshot.md`, `spec/SPEC-cli.md`

**Estimated scope:** Medium

### Task 145: R718 and R719 `roslurk diff` (step `changes`)

**Description:** The command `roslurk diff OLD [NEW] [--processes] [-v]`. It reads two snapshot files, or one file
and the live graph, prints the header, the change lines and the hidden line, or one `changes` message, and exits 0
with no listed change and 1 with one (ADR-086).

**Acceptance criteria:**
- [x] F718 passes: the example of SPEC-cli line for line; standard input for one file; the message with
  `"time":null`; `-v`; one file against the live graph; `--processes`.
- [x] F719 passes: exit 1, 0 and 2 by the table of SPEC-cli; a change on `/rosout` alone exits 0 with the hidden
  line, and 1 with `--all`.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk diff tests/fixtures/snapshot_small.json tests/fixtures/snapshot_small.json;
  echo $?` prints one header line of zeros and `0`

**Dependencies:** Task 144

**Files likely touched:**
- `src/roslurk/cli.py`, `tests/test_watch.py`, `spec/SPEC-cli.md`, `README.md`

**Estimated scope:** Small

### Task 146: R715 `feed.Follower` and the scripted observer (step `follow`)

**Description:** `feed.Follower` runs an observer and hands out each numbered snapshot, at most one per `throttle`
seconds, with a timeout. `tests/helpers.py` gets `ScriptedObserver`: it delivers given raw graphs from its own
thread after given delays, and can then interrupt the main thread as Ctrl-C does (SPEC-cli, Project Structure, names
the call).

**Acceptance criteria:**
- [x] F715 passes: None before a change; `seq` 1, None for equal content, `seq` 2; one snapshot of the newest raw
  graph per throttle window; the observer is stopped when the block ends, also by an exception.
- [x] `feed.py` still imports `assemble` and `model` only, and `observer` for types.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: F715 takes under 0.5 s (`pixi run pytest tests/test_feed.py --durations=3`)

**Dependencies:** Task 137

**Files likely touched:**
- `src/roslurk/feed.py`, `tests/test_feed.py`, `tests/helpers.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 147: R720 to R722 `roslurk watch` (step `follow`)

**Description:** The command `roslurk watch [PATTERN] [-v]`. It watches for `--seconds`, prints the base line, then
the lines of each later snapshot's listed changes with their clock time, and flushes after each (ADR-085). With
`--json` it prints the base snapshot, then one `changes` message per line. It refuses `--from` and stops its observer
on every way out.

**Acceptance criteria:**
- [x] F720 passes: `clock_text` and `base_line`; the base line and one change line from the scripted observer; the
  pattern `/camera` prints the base line only; exit 130.
- [x] F721 passes: line 1 is a snapshot; line 2 a `changes` message with `seq` 2 and a `time`.
- [x] F722 passes: `--from` exits 2 before the observer opens; the observer is stopped after the interrupt; a bad
  interface exits 2 with one line.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk watch --from x; echo $?` prints the `--from does not apply` line and `2`
- [x] Manual check on the bench: with `pixi run -e bench python -m tests.slow.bench up --domain 71` in one shell,
  `timeout -s INT 15 pixi run roslurk watch --on 71 --seconds 5` prints one base line with 2 nodes and ends with no
  traceback; stop the bench after

**Dependencies:** Tasks 144 and 146

**Files likely touched:**
- `src/roslurk/cli.py`, `src/roslurk/text.py`, `tests/test_watch.py`, `spec/SPEC-cli.md`, `README.md`
- `src/roslurk/follow.py` (new; the owner's call, 2026-11-29): `cli.py` passed 600 lines with `watch`, and SPEC-cli's
  rule then moves the `watch` and `wait` loops there

**Estimated scope:** Medium

### Task 148: R723 and R724 `roslurk wait` (step `follow`)

**Description:** The command `roslurk wait NAME... [--gone] [--timeout S]`. `query.there` says whether a name is
there: a node of that id, a topic with a publisher, a service or an action with a server. `wait` returns 0 as soon
as every name is there, or with `--gone` as soon as, after `--seconds`, none is; 1 when `--timeout` passes first
(ADR-086).

**Acceptance criteria:**
- [x] F723 passes: `there` for each kind of name; `wait` returns at once for names of the first frame, and after the
  second frame for a late node; `--gone` not before `--seconds`.
- [x] F724 passes: exit 1 with `still missing after` and the missing names only; `still there after` with `--gone`;
  exit 2 for `--from`, and for a `--gone` timeout below `--seconds`.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk wait /nosuch --on 71 --timeout 2; echo $?` prints the `still missing` line
  and `1`

**Dependencies:** Tasks 138 and 146

**Files likely touched:**
- `src/roslurk/cli.py`, `src/roslurk/query.py`, `tests/test_watch.py`, `spec/SPEC-cli.md`, `README.md`
- `src/roslurk/follow.py` (new; the owner's call, 2026-11-29): `cli.py` passed 600 lines with `watch`, and SPEC-cli's
  rule then moves the `watch` and `wait` loops there

**Estimated scope:** Small

### Task 149: R726 `ls`, `show` and `doctor` read the index (step `readers`)

**Description:** `text.list_text`, `text.detail_text`, `query.describe`, and `doctor.finding_detail` with its
`detail_NAME` functions take a `GraphIndex` and build no participant or endpoint table of their own (item P17 of the
Python audit). `doctor_text`, `doctor_json` and the server's doctor message build the index once. No output changes
by one byte. SPEC-doctor's signatures follow in the same commit.

**Acceptance criteria:**
- [x] Before the change, take the SHA-256 of each output F726 names and write the sums into the test; after it,
  F726 passes: every output is byte-equal, and
  neither `text.py` nor `doctor.py` builds a table from `snapshot.participants` or from every endpoint.
- [x] F114, F125, F126, F510, F511 and F518 pass with no change to their bodies, other than a call that now passes
  an index; F115 passes an index built from its hand-built topic; C501 passes untouched.
- [x] C704's second number is printed and written into SPEC-cli: the 74 finding details of the 300-node fixture,
  under 5 ms. The time of one hub flush on `scenario_300.json` is measured as spike 7 did and written beside it.

**Verification:**
- [x] Tests pass: `pixi run test`; `pixi run web-test` (the page reads the doctor message); `pixi run goldens`, then
  `git diff --stat tests/fixtures` shows no change
- [x] Manual check: `pixi run roslurk doctor --check dead-end --all --from tests/fixtures/snapshot_300.json | md5sum`
  equals the sum taken before the change

**Dependencies:** Tasks 142 and 148

**Files likely touched:**
- `src/roslurk/query.py`, `src/roslurk/text.py`, `src/roslurk/doctor.py`, `src/roslurk/messages.py`,
  `src/roslurk/server.py`, `src/roslurk/cli.py`, `tests/test_trace.py`, the tests that call the changed functions,
  `spec/SPEC-cli.md`, `spec/SPEC-doctor.md`

**Estimated scope:** Medium

### Task 150: R725 the README shows the five commands (step `bench`)

**Description:** `README.md` gets one section per new command and one `diff` row in its exit-code table. Each
command already has one line in the README's command list, from the task that added it.

**Acceptance criteria:**
- [x] F725 and F150 pass.
- [x] The README says that a change's time is when roslurk saw it, and that a hard-killed node leaves up to 20 s
  late.
- [x] The Commands table of plan.md, How to build, gets one row per new command.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: each command line of the new README sections runs as written against the fixtures

**Dependencies:** Tasks 142, 145, 147 and 148

**Files likely touched:**
- `README.md`, `tests/test_readme.py`, `tasks/plan.md`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 151: S701 to S703 on the bench, and the slice checkpoint (step `bench`)

**Description:** The slow tests run the five commands as child processes against real nodes on domain 71: a link and
a path between a Fast DDS talker and a Cyclone listener; a `watch` that sees a node join, leave, and restart after
`kill -9`; a `wait` that returns when a node starts and times out for one that never does.

**Acceptance criteria:**
- [x] S701, S702 and S703 pass, each three times in a row.
- [x] Every older slow test passes; no bench process is left.
- [x] The checkpoint of plan.md, Phase 10, is run and reported: the test counts, C701 to C704 and C101, each
  builder's rule with its cost if wrong, and the commands of H701 and H702 with the result expected for each.

**Verification:**
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`; `pixi run test`; `pixi run web-test`
- [x] Manual check: `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints `0`

**Dependencies:** Tasks 149 and 150

**Files likely touched:**
- `tests/slow/test_trace.py`, `tests/slow/helpers.py`, `spec/SPEC-cli.md`, `spec/SPEC-snapshot.md`, `tasks/plan.md`,
  `START-HERE.md`

**Estimated scope:** Medium

### Task 153: R713 a changed node folds its endpoint counts (step `changes`, fix, ADR-092)

**Description:** A rehearsal of H702 on the bench printed 42 lines for one hard restart of a 20-topic node. `folded`
also names a link of a `changed` node whose endpoint count alone changed
([ADR-092](../../docs/decisions/ADR-092-a-second-process-folds-its-endpoint-counts.md)).

**Acceptance criteria:**
- [x] F713 passes with its new cases, and F717 prints one line for a second process that doubles a link.
- [x] On the bench, one hard restart of the 20-topic node prints two lines for Cyclone DDS, and no
  `N endpoint -> M endpoints` line for Fast DDS. (Fast DDS still prints 40 `?` lines in 5 of 9 runs: not decided here.)

**Verification:**
- [x] Tests pass: `pixi run test`; S702 passes unchanged
- [x] Manual check: no bench process is left

**Dependencies:** Task 151

**Files likely touched:**
- `src/roslurk/changes.py`, `tests/test_changes.py`, `tests/test_watch.py`, `spec/SPEC-snapshot.md`,
  `docs/decisions/ADR-092-a-second-process-folds-its-endpoint-counts.md`, `docs/decisions/README.md`,
  `docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md` (its status only), `tasks/plan.md`

**Estimated scope:** XS
