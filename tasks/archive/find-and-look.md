# Done tasks: `find-and-look`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## Working tree on 2026-11-21

### Task 0: Land or drop the uncommitted changes

**Description:** The branch `cli-find-and-look` has uncommitted changes on top of commit `bedb5f7` (`find-and-look`
step 6, README). `git diff --stat`: 9 files, 120 insertions, 10 deletions. Two of the
changes alter behaviour, and the owner checks of Task 1 run on this tree, so settle them first.

- Observer, `src/roslurk/dds_observer.py`: `interface_config` with `lo` now also writes
  `<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval>`. Its code comment
  says: with Cyclone's defaults, nodes started 3 s after the observer were never seen in 90 s; with no pruning but
  the default interval, they took 27 s; with both, 1.2 s. Those numbers were not measured again here.
  `tests/slow/test_dds_observer.py` adds `test_late_node_arrives_on_lo` (domain 73, no test id yet).
  `tests/test_cli.py` asserts the two new elements for `lo` and their absence for `eno1`. If this lands, the
  `CYCLONEDDS_URI` line that `roslurk env 77:lo` prints also carries the two elements, so the `ros2` shell of H103
  gets them too.
- Page, `web/src/App.tsx`, `view.ts`, `view.test.ts`, `styles.css`, `web/e2e/live.spec.ts`: a header bar. This is
  `clickable-graph` step 1 work; Task 9 lists how it differs from the spec.
- `.gitignore` now ignores `greenwave_monitor/`.
- Untracked `dds.json` (1.7 MB, 2026-11-19): a raw discovery dump that holds this machine's host name and PIDs.

Checks run on this tree on 2026-11-21: `pixi run test`: 100 passed, 15 deselected. `pixi run web-test`: 26 passed,
1 expected fail (W14, 12.0%). `pixi run -e bench test-slow -k late_node_arrives_on_lo`: 1 passed in 6.51 s, and
`pgrep` then printed 0. Not run: the full slow suite and `pixi run e2e`.

**Rulings of 2026-11-21 (the owner):** land the observer change (S9, [ADR-041](../../docs/decisions/ADR-041-lo-keeps-pinging.md));
keep the header as the base of R41 ([../spec/SPEC-web.md](../../spec/SPEC-web.md) Q2); never commit `dds.json`.

**Acceptance criteria:**
- [x] The owner decides to land or drop the observer change. If it lands, its slow test gets an S id in
  [../spec/SPEC-observer.md](../../spec/SPEC-observer.md), its name cites that id, and the full slow suite passes.
  Landed: `test_s9_late_node_arrives_on_lo`; the full slow suite passed 15 of 15 in 134 s.
- [x] The header either stays as the start of Task 9, with its tests moved off the ids W15 and B3, or is dropped.
  Kept: its tests are W21 and B9; its colours use the theme tokens.
- [x] `dds.json` is not committed ([../CONSTRAINTS.md](../../CONSTRAINTS.md): no real host names in the repo).

**Verification:**
- [x] Tests pass: `pixi run test` (100 passed, 15 deselected, 2026-11-21)
- [x] Slow tests pass: `pixi run -e bench test-slow`; `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0.
  2026-11-21: 15 passed in 134 s, `pgrep` printed 0, run as `env -u CYCLONEDDS_URI pixi run -e bench test-slow`.
  With the owner's `lo`-only `CYCLONEDDS_URI` in the shell, 13 of 15 failed
  ([../spec/SPEC-observer.md](../../spec/SPEC-observer.md), Open Questions).
- [x] Manual check: `git status --short` shows only the files the owner chose to keep. After the Task 0 commits it
  shows `?? dds.json` and the next task's files only.

**Dependencies:** None

**Files likely touched:**
- `src/roslurk/dds_observer.py`
- `tests/slow/test_dds_observer.py`, `tests/test_cli.py`
- `spec/SPEC-observer.md`

**Estimated scope:** Small: the code exists; this is a commit decision and one test id.
