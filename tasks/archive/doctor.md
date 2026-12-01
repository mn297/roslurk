# Done tasks: `doctor`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `doctor`: flag wiring mistakes in the CLI, then on the page

### Task 97: R501 to R504 the check list and the three error checks (step `checks`)

**Description:** `doctor.py` defines `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS`, `SEVERITIES`, `Finding`, and the checks
`reliability`, `durability` and `types`, by SPEC-doctor Design (Checks).

**Acceptance criteria:**
- [x] F501 to F504 pass; each is written first and fails (on the import of `roslurk.doctor`).
- [x] `doctor.py` imports `roslurk.model` and `roslurk.query` only.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py -k "f501 or f502 or f503 or f504"`, then `pixi run test`
- [x] Import check: `grep -n "^from roslurk\|^import roslurk" src/roslurk/doctor.py` prints `model` and `query` only

**Dependencies:** Task 96

**Files likely touched:**
- `src/roslurk/doctor.py`, `tests/test_doctor.py`

**Estimated scope:** Small

### Task 98: R505 to R508 duplicate, unclaimed, near-name, dead-end (step `checks`)

**Description:** The checks `duplicate`, `unclaimed`, `near-name` (delete keys, a shared type, read-only next to
write-only, one edit or the same last part) and `dead-end`, by SPEC-doctor Design.

**Acceptance criteria:**
- [x] F505 to F508 pass; each is written first and fails. F507 gives 0 findings on `snapshot_300.json`.
- [x] F501 to F504 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py`, then `pixi run test`

**Dependencies:** Task 97

**Files likely touched:**
- `src/roslurk/doctor.py`, `tests/test_doctor.py`

**Estimated scope:** Small

### Task 99: R509 `diagnose` and C501 (step `checks`)

**Description:** `diagnose` runs the named checks in `CHECKS` order, keeps the pattern's findings, drops the ignored
ones, hides the info findings on infrastructure names unless `show_hidden`, counts them, sorts the rest, and raises
`ValueError` for an unknown check. F509 reads `tests/fixtures/scenario_doctor.json`, so that file lands here, as
SPEC-web Doctor on the page lists it.

**Acceptance criteria:**
- [x] F506's `diagnose` part, F508's and F509 pass; each is written first and fails.
- [x] C501 prints the mean of 10 runs of `diagnose(snapshot_300, CHECKS, show_hidden=True)`, under 50 ms, and the
  number is in SPEC-doctor's measurements table. Measured 0.82 ms on 2026-11-23.
- [x] `scenario_doctor.json` gives 7 nodes and 4 topics, and `pixi run goldens` leaves `git diff --stat tests/fixtures`
  empty: no generated fixture changes.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py -k "f506 or f508 or f509 or c501" -s`, then `pixi run test`
- [x] Fixtures: `pixi run goldens && git diff --stat tests/fixtures` prints nothing for the generated files

**Dependencies:** Task 98

**Files likely touched:**
- `src/roslurk/doctor.py`, `tests/test_doctor.py`, `tests/fixtures/scenario_doctor.json`, `spec/SPEC-doctor.md`

**Estimated scope:** Small

## Checkpoint: `doctor` step `checks`

- [x] `pixi run test` passes; C501 is recorded.
- [x] Every rule the builder added is in SPEC-doctor's Builder's rules, with its cost if wrong.

### Task 100: R510, R511 and R517 the text, the doctor message, the field check (step `command`)

**Description:** `text.py` gains `finding_detail`, `doctor_text` and `doctor_json` by SPEC-doctor Design (Text and
JSON). F517 checks that SPEC-doctor names every field of `Finding` and `Report`, as F22 does for the snapshot.

**Acceptance criteria:**
- [x] F510, F511 and F517 pass; each is written first and fails.
- [x] F511's text equals the example of SPEC-doctor, byte for byte; if a detail differs, the spec changes first, with
  the reason.
- [x] F114 and F134 pass unchanged: `text.py`'s older output does not move.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py tests/test_text.py`, then `pixi run test`

**Dependencies:** Task 99

**Files likely touched:**
- `src/roslurk/text.py`, `tests/test_doctor.py`, `spec/SPEC-doctor.md`

**Estimated scope:** Small

### Task 101: R512 to R515 the `roslurk doctor` command (step `command`)

**Description:** The `doctor` subcommand: `[PATTERN]`, the source options, `--json`, `--all`, `--check`, `--skip`,
`--ignore`, `--fail-on`; the exit codes of ADR-072; the option errors before any observe; the empty graph.

**Acceptance criteria:**
- [x] F512 to F515 pass; each is written first and fails.
- [x] `pixi run roslurk doctor --from tests/fixtures/snapshot_small.json; echo $?` prints
  `fake  0 errors  0 warnings  0 info  (5 nodes, 4 topics, 6 checks)` and `0`.
- [x] `pixi run roslurk doctor --check dead-end --fail-on info --from tests/fixtures/snapshot_300.json >
  /tmp/roslurk-doctor-300.txt; echo $?; head -2 /tmp/roslurk-doctor-300.txt` prints `1`, then
  `fake  0 errors  0 warnings  74 info  (300 nodes, 1000 topics, 7 checks)`, then `INFO 74`. (Not through a pipe:
  `main` returns 0 when a pipe closes early.)
- [x] F107, F117 and the other command tests pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py tests/test_cli.py`, then `pixi run test`
- [x] Manual check: the two commands above, with their output pasted into SPEC-doctor as real output

**Dependencies:** Task 100

**Files likely touched:**
- `src/roslurk/cli.py`, `tests/test_doctor.py`, `spec/SPEC-doctor.md`

**Estimated scope:** Medium

### Task 102: R516 the README, and S501 on the bench (step `command`)

**Description:** The README gets a `doctor` section and a `doctor` row in its exit-code table. The bench gains QoS
flags on `Bench.pub` and a `Bench.echo`; S501 runs the four pairs of SPEC-doctor on domain 71 and `roslurk doctor` as
a child process.

**Acceptance criteria:**
- [x] F516 and F150 pass; F516 is written first and fails.
- [x] S501 passes on the bench: exit 1 with exactly the three errors on the `/doctor_*` topics, then exit 0 with the
  three checks skipped.
- [x] No bench process is left.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Slow test: `env -u CYCLONEDDS_URI pixi run -e bench test-slow -k s501`
- [x] No bench process: `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)|[r]os2 topic (pub|echo)"`
  prints `0`

**Dependencies:** Task 101

**Files likely touched:**
- `README.md`, `tests/test_readme.py`, `tests/slow/bench.py`, `tests/slow/test_doctor.py`

**Estimated scope:** Small

## Checkpoint: `doctor` step `command`

### Task 103: R518 `serve` sends the doctor message; F518 and S502 (step `server`)

**Description:** Each hub keeps the doctor text of its latest snapshot and sends it right after each snapshot, and
to a new socket right after its first snapshot, by SPEC-web Server for `doctor`.

**Acceptance criteria:**
- [x] F518 passes; it is written first and fails (no frame after the snapshot).
  `next_snapshot` now also reads the doctor frame after each snapshot, and the slow `first_snapshot_with` skips
  other frames (SPEC-web Q14); the bodies of F15 to F21 did not change.
- [x] S502 passes on the bench; no bench process is left.
- [x] F15 to F21 and F410 to F417 pass unchanged; an older page drops the frame (no change in `connection.ts` is
  needed for that).

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_server.py`, then `pixi run test`
- [x] Slow test: `env -u CYCLONEDDS_URI pixi run -e bench test-slow -k "s502 or s304 or s403"`

**Dependencies:** Task 102

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`, `tests/slow/test_end_to_end.py`

**Estimated scope:** Small

### Task 104: R519 to R522 the store, the filters, silent topics, the duplicate hold (step `page`)

**Description:** `doctor.ts` holds `isDoctor`, `DoctorStore`, `doctorFilters`, `nameMatches`, `shownFindings`,
`silentFindings` and `holdDuplicates`; `connection.ts` passes a doctor frame to `more.onDoctor`; the settings read
`check`, `skip` and `ignore` from the URL and keep them there.

**Acceptance criteria:**
- [x] W501 to W504 pass; each is written first and fails. (Pass rerun by the orchestrator; the test-first order is the
  page builder's report.)
- [x] W16, W17 and W303 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Types: `cd web && pixi run npx tsc --noEmit` prints nothing

**Dependencies:** Task 96; the message example of SPEC-doctor only, so it may run beside Task 103

**Files likely touched:**
- `web/src/doctor.ts`, `web/src/doctor.test.ts`, `web/src/connection.ts`, `web/src/connection.test.ts`,
  `web/src/settings.ts`, `web/src/systems.ts` (its `withSettings` writes the URL and keeps `check`, `skip`, `ignore`)

**Estimated scope:** Medium

### Task 105: R523 to R527 marks, list, status bar, settings, legend (step `page`)

**Description:** `markedIds` and `withIgnore` in `doctor.ts`; the four settings in the group `Doctor`; the marks on
rows and card titles; `DoctorPanel.tsx` in the side column; the counts in the status bar; the legend entries; `doctor`
in `window.__roslurk`.

**Acceptance criteria:**
- [x] W505 to W508 pass; each is written first and fails. (Pass rerun by the orchestrator; the test-first order is the
  page builder's report.) W201 names 52 fields. W311 now ends its slice at
  `panelLit`, since the doctor fields come after it; its claim is the same.
- [x] W14 and C204 stay under 10%: no doctor field is in `VIEW_FIELDS`, and W508 shows equal widths.
  W14 3.0%, C204 2.7% (2026-11-23).

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Types and build: `cd web && pixi run npx tsc --noEmit` prints nothing; `pixi run web-build` succeeds

**Dependencies:** Task 104

**Files likely touched:**
- `web/src/doctor.ts`, `web/src/doctor.test.ts`, `web/src/settings.ts`, `web/src/settings.test.ts`,
  `web/src/SettingsPanel.tsx`, `web/src/DoctorPanel.tsx`, `web/src/App.tsx`, `web/src/CardCanvas.tsx`,
  `web/src/StatusBar.tsx`, `web/src/Legend.tsx`, `web/src/styles.css`, `web/src/cards.test.ts`

**Estimated scope:** Medium

### Task 106: B501 to B504, the screenshots and the record (step `page`)

**Description:** The fifth fake server on port 8794 serves `scenario_doctor.json`; B501 to B504 run against it; B501
saves two screenshots to `docs/shots/doctor/`; the spec's records get the numbers.

**Acceptance criteria:**
- [x] B501 to B504 pass beside every older browser test.
- [x] C3 stays under 2000 ms and C4 under 300 ms with every doctor setting on, or the builder stops and reports.
  C3 23 ms, C4 80 ms (2026-11-23).
- [x] The two screenshots are looked at; what they show is written under this task.
  `docs/shots/doctor/doctor-light.png` and `doctor-dark.png`: red 3 px bars on the three `/scan` rows (the `out`
  row of `robot/lidar`, the `in` rows of `robot/slam` and `robot/old_slam`); pale blue bars on `/joint_states`,
  `/joint_state` and the `/odom` writer row (`silent`); the list reads `1 error · 0 warnings · 2 info`, then `types
  /scan`, `near-name /joint_state` and `silent /odom`; the status bar reads `doctor: 1 error, 2 info`; the legend
  ends with the error and info entries. Look risks for H502: the bar covers the card's colour stripe, and the red
  and orange palette colours are near the error and warning colours; the 260 px column wraps the `types` detail
  onto four lines; the status-bar text is muted grey. Every e2e run also rewrites the older screenshots, which now
  show the doctor panel and `doctor: clean`.
- [x] Q14 of SPEC-web holds every rule the builder added.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`, `pixi run test`
- [x] Manual check: open `pixi run roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767` at
  http://127.0.0.1:8767 and see the red bars on the `/scan` rows (seen in the B501 screenshots, the same page on port 8794)

**Dependencies:** Tasks 103 and 105

**Files likely touched:**
- `web/playwright.config.ts`, `web/e2e/servers.ts`, `web/e2e/doctor.spec.ts`, `docs/shots/doctor/`,
  `spec/SPEC-web.md`

**Estimated scope:** Medium
