# Done tasks: `groundwork`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `groundwork`: split the glue, delete the dot view, test the copied facts

The goal: the glue code of both sides is split along the two design audits, so `trace`, `timeline` and the plot land
in small modules with fast tests. A crash exits 2, the dead dot view goes, and one test checks the facts the page
copies from Python. The owner's answers are [ADR-077](../../docs/decisions/ADR-077-groundwork-before-trace.md) to
[ADR-080](../../docs/decisions/ADR-080-page-keeps-unknown-names.md). The steps and their gates are in
[plan.md](../plan.md), Phase 9. Not in this slice: the list under Phase 9.

Each task cites the audit items it carries out: P1 to P25 in
[../docs/research/groundwork/audit-python.md](../../docs/research/groundwork/audit-python.md), W1 to W25 in
[../docs/research/groundwork/audit-web.md](../../docs/research/groundwork/audit-web.md). Read the item there for the
evidence, the proposed change and the tests that guard it; this file does not copy them. An item's W id is not a web
test id: this file writes "item W5" for the audit and "W5" for the test.

Rules for every task of this slice:

- One task is one commit, unless the task says otherwise. Each suite in the step's gate passes after it; the
  Verification box holds the real counts.
- A move edits the spec text that names the moved file or function, in the same commit. Find it with
  `grep -n "OLD_NAME" spec/*.md`. A behaviour change edits its spec first.
- The audits' keep lists move whole, not rewritten.
- No test id changes. A test that moves to another file keeps its name. New ids start at 601.
- The Python track (Tasks 109 to 114, 123, 125 to 131) and the web track (Tasks 115 to 122, 124, 132 to 136) run in
  parallel.

### Task 108: The `groundwork` slice: ADR-077 to ADR-080, plan, todo, START-HERE (step `decisions`)

**Description:** Before any code, the owner's four answers get one ADR each, and the plan, this file, START-HERE and
the proposal hold the slice.

Written 2026-11-25. The owner chose the builder's recommendation on all four questions. One fact of the proposal was
wrong: Ctrl-C does not exit 1. It exits 130 with a traceback on `dump`, and 0 on `serve` (measured, ADR-078). No
product code changed.

**Acceptance criteria:**
- [x] ADR-077 to ADR-080 record the owner's answers; the index lists them; ADR-028 names ADR-078 in its status.
- [x] plan.md holds the slice as item 9 and Phase 9; `trace`, `timeline` and `release` are Phases 10 to 12.
- [x] START-HERE and [../docs/research/groundwork.md](../../docs/research/groundwork.md) say the slice is decided.
- [x] (owner) ADR-078's `serve` row: the owner chose "Keep 0" on 2026-11-25.
- [x] The docs are committed on the branch `groundwork` (the owner's ruling of 2026-11-25: one commit per task).

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` 175 passed, `pixi run web-test` 131 passed (2026-11-25)
- [x] Manual check: this task's edits touch docs and tasks only; `dds.json` stays untracked

**Dependencies:** none

**Files likely touched:**
- `docs/decisions/`, `docs/research/groundwork.md`, `tasks/plan.md`, `tasks/todo.md`, `START-HERE.md`

**Estimated scope:** Small

### Task 109: Shared test helpers; the server's intervals as `make_app` keywords (step `tidy`, items P20, P21)

**Description:** `tests/conftest.py` holds `fixtures_dir`, `small`, `big`, `no_network` and `empty_snapshot`.
`tests/helpers.py` holds `ManualObserver`, `TapObserver`, `next_text`, `watch` and `inspect`; the slow suite's
`page_message` uses them too. `THROTTLE_SECONDS`, `RATES_SECONDS` and `SAMPLE_SECONDS` become keyword-only `make_app`
arguments with today's defaults, and the server tests pass 0.02 to 0.05 s. No test module imports another.

**Acceptance criteria:**
- [x] The same 175 fast tests pass, by name: the two `--collect-only` lists are equal.
- [x] `grep -rn "from tests\.test_\|from tests\.slow\.test_" tests` prints nothing.
- [x] The fast suite's time is recorded: 18.1 s before, 6.3 s after (2026-11-25). The rest is mostly F412, F413,
  F420 and F421, which wait on `linger` and `busy_wait` (3.2 s). F311 runs 0.25 s rounds, so its at-once check still
  tells the at-once `rates` from a round's.

**Verification:**
- [x] Tests pass: `pixi run test` 175 passed in 6.32 s; `tests/test_server.py` 26 passed three times in a row
- [x] The slow suite collects the same 32 tests and passes: `32 passed in 329.21s`; no bench process left

**Dependencies:** Task 108

**Files likely touched:**
- `tests/conftest.py`, `tests/helpers.py`, `tests/test_*.py`, `tests/slow/*.py`, `src/roslurk/server.py`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 110: R601 and R602 a crash exits 2; Ctrl-C ends by SIGINT with no traceback (step `tidy`, item P11, ADR-078)

**Description:** SPEC-cli (Errors) and the README's exit-code lines change first. R601: an exception that is not a
`CliError` prints its traceback, then one `roslurk: ` line, and exits 2. R602: Ctrl-C prints no traceback and ends
the process by SIGINT, so the shell reads 130; `serve` keeps 0. `main(argv)` returns 130 so tests can call it; the
console entry point, or a seam that tests patch, sends the SIGINT.

**Acceptance criteria:**
- [x] F601 (an `observe` that raises `RuntimeError`: exit 2, a traceback and one `roslurk: ` line) and F602 (an
  `observe` that raises `KeyboardInterrupt`: 130, no traceback; `entry` sends SIGINT) fail on the old `cli.py`: F601
  with the bare `RuntimeError`, F602 by aborting the pytest run.
- [x] S601 sends SIGINT to `roslurk dump --on 71 --seconds 10` after 1 s: the process ends by SIGINT and standard
  error holds no `Traceback`.
- [x] F107, F117, `test_ls_into_closed_pipe_is_quiet` and F150 pass unchanged.

**Verification:**
- [x] Tests pass: F601 and F602, then `pixi run test` 177 passed (2026-11-25)
- [x] Slow: S601 1 passed in 1.03 s; no roslurk process left
- [x] Manual check: `roslurk dump --on 71` with SIGINT after 2 s exits 130 with an empty standard error; `serve`
  exits 0. A bash loop that gets Ctrl-C stops when its child dies by SIGINT and runs on after an `exit(130)`

**Dependencies:** Task 109

**Files likely touched:**
- `spec/SPEC-cli.md`, `README.md`, `src/roslurk/cli.py`, `pyproject.toml`, `tests/test_cli.py`, `tests/slow/`

**Estimated scope:** Small

### Task 111: Small dedupes and `Literal` aliases (step `tidy`, items P23, P24, the domain count of P14)

**Description:** The one-line fixes of P24: `names.dds_topic`, one `.msg` primitives list, `TapState` holds a
`Rate`, one scenario reader, one vendor count, `scan` takes `environ`, one export-line helper, `stop()` keeps its
loops on the hub. `address.MAX_DOMAIN` is the one highest domain, in `scan.py`, `cli.py` and `text.py`. P23:
`RateState`, `RefusedReason` and `CheckName` as `typing.Literal` aliases in `messages.py`.

Built 2026-11-26. `TapState` keeps its own three rate fields: three tests build it by position with them
(`tests/test_budget.py`'s `tap`, which F309 uses, and two in `tests/test_server.py`), and tests in
`tests/test_fake_observer.py` and `tests/slow/test_taps.py` read `.hz` and `.mean_size` from it, so holding a `Rate`
is not mechanical. `export_line` writes `shlex.quote` of the config for
`dump`, `serve` and `env`; the bytes equal the old `'CONFIG'` for every config without a `'`.

**Acceptance criteria:**
- [x] `grep -rn "232\|233" src/roslurk` prints only `address.MAX_DOMAIN` and lines that derive from it: it prints
  `address.py:11:MAX_DOMAIN = 232` alone.
- [x] F13, F108, F142, F10, F309, F416 and F305 pass unchanged: 11 passed.

**Verification:**
- [x] Tests pass: `pixi run test` 177 passed in 6.31 s; the `--collect-only` list is equal to the one before
- [x] `pixi run goldens`, then `git diff --stat tests/fixtures` prints nothing
- [x] Slow: `env -u CYCLONEDDS_URI pixi run -e bench test-slow` 33 passed in 329.63 s; no bench process left

**Dependencies:** Task 109

**Files likely touched:**
- `src/roslurk/*.py`, `spec/SPEC-observer.md`, `spec/SPEC-scan.md`

**Estimated scope:** Small

### Task 112: Every JSON document in `messages.py`; `labels.py` (step `tidy`, item P8)

**Description:** `messages.message(kind, **fields)` builds every envelope. `scan_json` and `doctor_json` move to
`messages.py`; the server's JSON `doctor_text` gets a `_json` name. `labels.py` holds `plural`, `process_label`,
`node_list` and `source_label`. `text.py` keeps terminal text only. One suffix rule: `_json` for JSON, `_text` for
terminal text.

Built 2026-11-26. The suffix rule renames the server writers too: `rates_json`, `definitions_json`, `start_json`,
`refused_json`. `summary_json` and `selection_json` write the two documents `cli.py` built inline. The server's
JSON `doctor_text` is `page_doctor_json`. `finding_detail` and `severity_counts` move to `doctor.py`, since
`doctor_json` needs them and `messages.py` reads no `text.py`; `doctor.py` imports `CheckName` under
`TYPE_CHECKING` only, as `messages.py` imports `doctor.py`. `model.to_wire` keeps its own envelope: it is on the
audit's keep list. Test edits are import lines and the four renamed writers in F305 and F409; no expected value
changed.

**Acceptance criteria:**
- [x] Every byte-level test passes unchanged: F305, F409, F134, F407, F408, F511, F116, F124, F9, F22, F306: 11
  passed.
- [x] `grep -n "import" src/roslurk/server.py src/roslurk/messages.py src/roslurk/doctor.py | grep "roslurk.text"`
  prints nothing.
- [x] SPEC-doctor, SPEC-cli, SPEC-scan and SPEC-web name the new places; SPEC-snapshot and the capability map too.

**Verification:**
- [x] Tests pass: `pixi run test` 177 passed in 6.31 s; the `--collect-only` list is equal to the one before
- [x] `pixi run goldens`, then `git diff --stat tests/fixtures` prints nothing
- [x] Each module imports alone in a fresh interpreter; `import roslurk.messages` loads no `scan` and no Cyclone

**Dependencies:** Task 111

**Files likely touched:**
- `src/roslurk/messages.py`, `src/roslurk/labels.py`, `src/roslurk/text.py`, `src/roslurk/server.py`, `src/roslurk/cli.py`, `spec/*.md`

**Estimated scope:** Small

### Task 113: One function per CLI command (step `tidy`, item P10)

**Description:** Each command is `cmd_<name>(args) -> int`, bound with `parser.set_defaults(run=...)`; `main` calls
`args.run(args)`. One helper prints a document or a text and maps "found" to the exit code. `Selection.empty`
replaces the two spelled-out empty selections.

Built 2026-11-26. The helper is `print_answer(args, document, text, found=, empty=, empty_code=1)`: the bare
command, `ls`, `show` and `doctor` use it; `show` passes `warn_if_unnamed`, its close-names hint, as `empty`.
`doctor` maps a finding at `--fail-on` to 1 after it. `scan`, `env`, `dump` and `serve` print one thing and keep
their own lines. The document and the text are functions, so a command builds only the one it prints.

**Acceptance criteria:**
- [x] Every test of `tests/test_cli.py` passes unchanged: 38 passed, no test file changed; F512 to F515 and F150: 5
  passed; C101 took 0.009 s, as before.
- [x] `run` holds no `if args.command ==` chain: `run` is gone, and `grep "args.command ==" src/roslurk/cli.py` prints
  nothing.

**Verification:**
- [x] Tests pass: `pixi run test` 177 passed in 6.33 s; the `--collect-only` list is equal to the one before
- [x] Manual check: 46 command lines (the bare command, `ls`, `show`, `doctor`, `env`, `dump` and bad addresses, on
  the small, 300-node, doctor and empty snapshots) give the same stdout, stderr and exit code as commit `f9ff904`; so
  do the nine `--help` texts and `ROS_DOMAIN_ID=300 roslurk ls`
- [x] Slow: S601 1 passed in 1.03 s; no roslurk process left

**Dependencies:** Task 112

**Files likely touched:**
- `src/roslurk/cli.py`, `src/roslurk/query.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 114: One table of doctor checks (step `tidy`, item P7)

**Description:** One frozen `Check(name, severity, default, subject_kind, run, detail)` per check and one tuple of
them; `CHECKS`, `SEVERITY` and `DEFAULT_CHECKS` derive from it. Each check owns its `detail`, so the six-branch chain
in the terminal module goes, and `diagnose` reads `subject_kind`. The wire does not change. A stable finding id
waits for `trace`'s `diff`, its first user.

Built 2026-11-26. The tuple is `doctor.ALL`; each record names `check_NAME` and `detail_NAME`. The chain had moved
to `doctor.finding_detail` with Task 112; it is now one lookup of the record's `detail`. The page's own copy of the
names in `web/src/doctor.ts` stays, and SPEC-doctor says so.

**Acceptance criteria:**
- [x] F501 to F511, F514 and F517 pass: 13 passed; F511 stays byte-equal. The page's doctor message of every frame
  of the four fixture scenarios (5 frames, 80 findings) is byte-equal to `server.doctor_text` of commit `f9ff904`.
- [x] Adding a check means one `Check` record and its two functions: SPEC-doctor's Design says so.

**Verification:**
- [x] Tests pass: `pixi run pytest tests/test_doctor.py` 18 passed, then `pixi run test` 177 passed in 6.31 s with
  `--ignore=tests/test_wire_parity.py`: that file of the web track is not committed yet, and its F603 waits on
  `web/src/wire.ts`. The other collected ids are the ones before
- [x] Manual check: the 46 command lines of Task 113 still match commit `f9ff904`; C501 0.88 ms

**Dependencies:** Task 112

**Files likely touched:**
- `src/roslurk/doctor.py`, `src/roslurk/text.py`, `spec/SPEC-doctor.md`

**Estimated scope:** Small to Medium

### Task 115: Unused-code flags, the declared dependency, the dev port (step `tidy`, items W20, W23)

**Description:** `tsconfig.json` turns on `noUnusedLocals` and `noUnusedParameters`, and the two hits are fixed
(`tileLayout.ts:212`, `e2e/cards.spec.ts:96`). `package.json` declares `@foxglove/message-definition` at the version
`@foxglove/rosmsg` pins. SPEC-web line 137 changes first, then `vite.config.ts` proxies to 8767.

**Acceptance criteria:**
- [x] `tsc` with both flags prints nothing (exit 0).
- [x] With `roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767` running, the dev server's
  `/api/start` returns the start message (`"address":"fake"`).

**Verification:**
- [x] Tests pass: `pixi run web-build` (only the dependency warnings of before: chunk size, React Flow's
  `"use client"`), `pixi run web-test` 131 passed, `pixi run e2e` 72 passed in 1.2 min (2026-11-25)
- [x] Manual check: `curl -s http://127.0.0.1:5173/api/start` through `vite --port 5173`

**Dependencies:** Task 108

**Files likely touched:**
- `web/tsconfig.json`, `web/package.json`, `web/package-lock.json`, `web/vite.config.ts`, `web/src/tileLayout.ts`, `web/e2e/cards.spec.ts`, `spec/SPEC-web.md`

**Estimated scope:** XS

### Task 116: `testHook.ts`, `text.ts`, one `Emitter` (step `tidy`, items W16, W19, the first half of W13)

**Description:** `testHook.ts` holds the `RoslurkHook` type, `patchHook` and `loadedAt`, so `InspectPanel.tsx` no
longer imports the canvas. `text.ts` holds `compare`, `plural` and `lastSegment`. `decode.ts` exports `long` and
`TIME_TYPES`, and `typeTree.ts` imports them. The four stores extend one `Emitter`.

**Acceptance criteria:**
- [x] `grep -n "from './CardCanvas'" web/src/*.tsx` prints `App.tsx` only, for `CardCanvas`.
- [x] Every web unit test and every browser test passes unchanged.

**Verification:**
- [x] Tests pass: `tsc` exit 0 (with both unused flags), `pixi run web-test` 131 passed, `pixi run e2e` 72 passed in
  1.2 min (2026-11-25)

**Dependencies:** Task 115

**Files likely touched:**
- `web/src/testHook.ts`, `web/src/text.ts`, `web/src/*.ts`, `web/src/*.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 117: Tests beside their modules; shared builders; the settings groups (step `tidy`, items W21, W22, W24)

**Description:** Each test moves to the test file of the module it calls, with its name. `testFixtures.ts` holds
`settingsWith` and one build helper. The two bare counts of 52 compare the field list with the keys of `CHOICES`
instead; no test is deleted. `GROUPS` moves next to `CHOICES` in `settings.ts`, and W601 checks that every field is
in exactly one group (R214).

Built 2026-11-25. W601 cites R217, the settings panel rule; R214 is the legend rule. W312 stays in
`cardLayout.test.ts`: it checks `cardLayoutKey` and the rate slot of `buildCards`, and its `RateStore` feeds nothing
the view reads. W228 was already in `channelRouter.test.ts`, the file of `routeChannels`.

**Acceptance criteria:**
- [x] W601 is written first and fails on a field left out of `GROUPS`: before the move it failed (`GROUPS`
  undefined); with `panelLit` left out it failed while `tsc` exited 0; restored, it passed.
- [x] The web unit test count is 132: 131 plus W601. No id changes: the names of `vitest list` before and after
  differ by W601 only; ten tests changed file.

**Verification:**
- [x] Tests pass: `pixi run web-test` 132 passed in 21 files, `pixi run web-build` exit 0 (only the warnings of
  before), `pixi run e2e` 72 passed in 1.2 min, B203 included (2026-11-25)

**Dependencies:** Task 116

**Files likely touched:**
- `web/src/*.test.ts`, `web/src/testFixtures.ts`, `web/src/settings.ts`, `web/src/SettingsPanel.tsx`, `web/e2e/cards.spec.ts`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 118: Shared e2e helpers; one server table; screenshots on request (step `tidy`, item W15)

**Description:** `e2e/helpers.ts` holds `hook`, `drawn`, `card`, `row` and `select`, with one meaning of "drawn".
One table of servers feeds both `servers.ts` and `playwright.config.ts`. Screenshots go to `test-results/` unless
`SHOTS=1`. R42, R212 and R221 name `docs/shots/` as their output, so SPEC-web changes first and says how to refresh
the shots.

Built 2026-11-25. "Drawn" kept its two meanings under two names: `cardDrawn` waits for a card (live, inspect,
doctor) and `cardOrBoxDrawn` for a card or a box (interaction, cards, systems). The screenshots come from five specs,
not four: B8, B207, B212, B214, B307, B406 and B501. The systems spec's table row helper is `systemRow`, since `row`
names a card's row.

**Acceptance criteria:**
- [x] After `pixi run e2e`, `git status --short docs/shots` prints nothing; the 23 files went to
  `web/test-results/shots/`.
- [x] `SHOTS=1 pixi run e2e` writes the same files into `docs/shots/`: all 23 tracked files rewritten, no new
  name, 13 of them changed in bytes; restored with `git checkout -- docs/shots`.

**Verification:**
- [x] Tests pass: `pixi run e2e` 72 passed in 1.2 min, then `SHOTS=1 pixi run e2e` 72 passed in 1.3 min; the e2e
  test names of `playwright test --list` are the same 72 before and after; `pixi run web-test` 132 passed
  (2026-11-25)

**Dependencies:** Task 116

**Files likely touched:**
- `web/e2e/*.ts`, `web/playwright.config.ts`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 119: R603 one `wire.ts`; `requests.ts`, `samples.ts`; the parity test (step `tidy`, items W2, W17; ADR-080)

**Description:** `wire.ts` holds every message type, every guard, one `isObject`, and one block of the constants
copied from Python, each naming its Python line. `PageRequests` moves to `requests.ts` and `SampleStore` to
`samples.ts`. Both "5 s" texts read the wire constant. R603 (SPEC-web, first): one fast test reads the five copied
facts on both sides (ADR-080's table) and fails when a copy differs.

Built 2026-11-26, after Task 111's `address.MAX_DOMAIN`. Each copy's line ends in `// copies <module>.<constant>`,
and F603 checks that name too. `messages.ts` is gone: its types and guards went to `wire.ts`, `PageRequests` with
`WATCH_DELAY_MS` to `requests.ts`, `SampleStore` to `samples.ts`. `SEVERITIES` moved with `Finding`. W304 moved to
`wire.test.ts`; the `isDoctor` half of W501 stays in `doctor.test.ts`, which holds the doctor example it reads. R603
was drafted first and went into SPEC-web with this commit, since another agent edits the specs in the same tree.

**Acceptance criteria:**
- [x] F603 is written first and fails on a changed copy: before `wire.ts` held the block it failed on all five; then
  it passed; with `WATCH_MAX = 999`, then with two checks swapped, then with the comment `budget.QUIET` it failed
  each time; reverted, it passed.
- [x] W1, W16, W304, W404 and W501 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run pytest tests -k f603` 1 passed, `pixi run test` 178 passed in 6.3 s, `pixi run web-test`
  132 passed in 21 files, `pixi run web-build` exit 0 (only the warnings of before), `pixi run e2e` 72 passed in
  1.2 min; the names of `vitest list` and `playwright test --list` are the same as before (2026-11-26)

**Dependencies:** Tasks 111 and 117

**Files likely touched:**
- `web/src/wire.ts`, `web/src/messages.ts`, `web/src/requests.ts`, `web/src/samples.ts`, `web/src/doctor.ts`, `web/src/systems.ts`, `web/src/rates.ts`, `tests/test_wire_parity.py`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 120: `url.ts` with today's rules (step `tidy`, item W8, the move only)

**Description:** `url.ts` owns the query: `readPage(query)`, `writePage(query, patch)`, `pushQuery` and
`replaceQuery`. `App.tsx` stops composing URLs by hand; one `queryText`. The closed list of kept keys stays as it is;
Task 133 changes the rule.

Built 2026-11-25. `parseSettings`, `settingsQuery` and `doctorFilters` stay beside the tables they read
(`CHOICES`, `PAGE_CHECKS`), and `readPage` calls them: `DoctorStore` calls `doctorFilters('')`, so moving it would
make `url.ts` and `doctor.ts` import each other. `writePage` takes a patch of `on`, `systems`, the settings or one
ignore subject and applies the four writers in that order, which gives the same text as the nested calls of before.
W405, the second W507 and W506 test the writers, so they moved to `url.test.ts` with their names.

**Acceptance criteria:**
- [x] W201, W219, W225, W311, W315, W507, W405, W502 and W506 pass unchanged; so do B203, B402, B408 and B409.

**Verification:**
- [x] Tests pass: `pixi run web-test` 132 passed in 22 files, `pixi run web-build` exit 0 (only the warnings of
  before), `pixi run e2e` 72 passed in 1.3 min; the names of `vitest list` and `playwright test --list` are the same
  before and after, three tests changed file (2026-11-25)

**Dependencies:** Task 119

**Files likely touched:**
- `web/src/url.ts`, `web/src/settings.ts`, `web/src/systems.ts`, `web/src/doctor.ts`, `web/src/App.tsx`, `web/src/SystemsList.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Small to Medium

### Task 121: `ids.ts` and `Row.kind` (step `tidy`, item W4 step 1)

**Description:** `ids.ts` has one constructor per id kind and `parseId(id)`, which returns a tagged union. `Row`
carries `kind: 'topic' | 'action'`. No id text changes.

Built 2026-11-26. A "more" row takes `kind: 'topic'`: it may stand for loose rows of both kinds, and every reader
skips it by its state. `Row.kind` has no reader yet; the three guesses of "topic or action" stay until W4 step 2,
since a row of an action and a topic of one name on one card would read differently. `parseId` reads a link id
first and a row id second, as the readers did. `view.ts`, the dot view, keeps its own ids until Task 124 deletes it.

**Acceptance criteria:**
- [x] W212, W216, W217, W218, W222, W313, W314 and W505 pass unchanged.
- [x] `grep -n "split('|')\|startsWith('link:')" web/src/*.ts` prints only `ids.ts` (lines 59 and 66).

**Verification:**
- [x] Tests pass: `pixi run web-test` 132 passed in 22 files, `pixi run web-build` exit 0 (only the warnings of
  before), `pixi run e2e` 72 passed in 1.2 min; the names of `vitest list` and `playwright test --list` are the same
  as before (2026-11-26)

**Dependencies:** Task 120

**Files likely touched:**
- `web/src/ids.ts`, `web/src/cards.ts`, `web/src/uiState.ts`, `web/src/facts.ts`, `web/src/doctor.ts`, `web/src/DoctorPanel.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 122: `cardGeometry.ts`, `pageRects`, `elkGlue.ts`, `layoutFor` (step `tidy`, items W11, W12)

**Description:** `cardGeometry.ts` holds the named pixel constants, `cardSize`, `boxSize`, `quietSize`, `rowCentres`
and `rowWidth`; `cards.ts` and `cardLayout.ts` import them. `pageRects(view, layout)` replaces the four walks.
`elkGlue.ts` holds the ELK options and result readers both layouts share. One `layoutFor(view, settings, elk)`.

Built 2026-11-26. `nameLines`, `nameSize` and `frameHeaderWidth` moved to `cardGeometry.ts` too, so `elkGlue.ts`
(`nameLabel`) and `cardLayout.ts` do not import each other. `layoutFor` lives in `tileLayout.ts`, which already
imports `cardLayout.ts`; in `cardLayout.ts` it would make a cycle. W305's own walk in `watch.test.ts` stays: it is the
check of `visibleTopics`. Not done: the settings panel's px labels built from `MINIMAP_PX` and `PANEL_PX` (item W11's
last line); the entry does not name them. A fingerprint of card sizes, rectangles, routes, bounds, layout keys and
watch lists over eight views, both layouts, is byte-identical before and after (2769841 bytes).

**Acceptance criteria:**
- [x] W210, W211, W312, W215, W226 to W229 and W305 pass unchanged; W14 and C204 print the same numbers: W14 9 of
  300 (3.0%), C204 8 of 300 (2.7%), before and after; every other printed count matches too, timings aside.

**Verification:**
- [x] Tests pass: `pixi run web-test` 132 passed in 22 files, `pixi run web-build` exit 0 (only the warnings of
  before), `pixi run e2e` 72 passed in 1.3 min; the names of `vitest list` and `playwright test --list` are the same
  as before (2026-11-26)

**Dependencies:** Task 121

**Files likely touched:**
- `web/src/cardGeometry.ts`, `web/src/elkGlue.ts`, `web/src/cards.ts`, `web/src/cardLayout.ts`, `web/src/tileLayout.ts`, `web/src/watch.ts`, `spec/SPEC-web.md`

**Estimated scope:** Small

## Checkpoint: `groundwork` step `tidy`

- [x] `pixi run test`, `pixi run web-test`, `pixi run web-build` and `pixi run e2e` pass (after each task; the
  counts are in each task's Verification box).
- [x] Every moved file or function is named as it now is in the specs and the capability map (checked at the slice
  checkpoint, 2026-11-26).

### Task 123: The fixture writers move to `tools/write_fixtures.py` (step `prune`, item P15)

**Description:** `scan.fixture_result`, `scan.main`, `scenario.generate_scenario`, `scenario.write_fixtures` and
`scenario.main` move to `tools/write_fixtures.py`, and the `goldens` task points there. F140 keeps its id: SPEC-scan
says first whether it tests `port_holders` or keeps `local_domains`.

Built 2026-11-26. F140 tests `port_holders`: `local_domains` had no caller in `src/`, so it goes, and F140 and
F403 read the sorted keys of `port_holders`. SPEC-scan's R131, R134 and R402 name the local domains as those keys.
`python -I tools/write_fixtures.py DIR` writes all four generated files (the three snapshot fixtures and
`scan_networks.json`); `write_fixtures(folder)` still writes the three of R8, so F11 checks what it checked. The
tests import `write_fixtures` and `fixture_result` from `tools.write_fixtures`, a namespace package at the repo root.

**Acceptance criteria:**
- [x] `pixi run goldens && git diff --stat tests/fixtures` prints nothing.
- [x] F11, F408, F130 to F133, F140, F401 and F402 pass: 9 passed.

**Verification:**
- [x] Tests pass: `pixi run test` 178 passed in 6.31 s; the `--collect-only` list is equal to the one before
- [x] Slow: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_scan.py -m slow` 7 passed in 79.15 s; no
  bench process left
- [x] Manual check: 88 command lines (the bare command, `ls`, `show`, `doctor` on four snapshots, `env`, `dump`,
  `scan --passive`, the `--help` texts, bad addresses) give the same stdout, stderr and exit code as before

**Dependencies:** Task 114

**Files likely touched:**
- `tools/write_fixtures.py`, `src/roslurk/scan.py`, `src/roslurk/scenario.py`, `pixi.toml`, `spec/SPEC-scan.md`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 124: Delete the dot view (step `prune`, item W5, ADR-079)

**Description:** Three commits. (1) `layoutView` takes its own input type, the lane code goes, the live helpers move
to `names.ts` and `order.ts`, and W13 to W15 take a card view; W14's new number is recorded. (2) CONSTRAINTS.md
alone: one Exceptions row per deleted test, after reading each one, and W14's "Today" cell. (3) The deletion of
`buildView`, `allGroupIds`, `topicShape.ts`, `layoutKey`, `matchTopics`, the dot half of `uiState.ts` and their tests;
SPEC-web's file table.

Built 2026-11-26. `layout.ts` became `flowColumns.ts`, and `flowInput(view)` in `cardLayout.ts` makes its input from
a card view. W13 and W14 read card views with `frameBy=namespace`, the open-frame twin of the old "all groups
expanded"; the W13 extra builds a `FlowInput` chain by hand, as it built a dot view chain. W14's input is then C204's,
laid out by `layoutView` alone, so both print 8 of 300. W15 is deleted too, though the audit did not list it: it tests
only `layoutKey`, and its name holds the word the grep below forbids. W214 is one test, all of it on `matchTopics`, so
it goes whole, not a half. 17 tests go in all; W1 and W21 stay.

**Acceptance criteria:**
- [x] W14 stays under 10%; C204 prints the same number; W1 and W21 pass: W14 9 of 300 (3.0%) on the dot view before,
  8 of 300 (2.7%) on the card view after; C204 8 of 300 (2.7%) before and after; W1 and W21 pass after each commit.
- [x] The CONSTRAINTS.md commit holds no other file: `1f00d07`, `CONSTRAINTS.md | 14 +++++++++++++-`.
- [x] `grep -rn "buildView\|topicShape\|layoutKey\|matchTopics" web/src` prints nothing (exit 1).

**Verification:**
- [x] Tests pass after each commit: (1) `pixi run web-test` 132 passed in 22 files, `pixi run web-build` exit 0 (only
  the warnings of before), `pixi run e2e` 72 passed in 1.2 min; (2) web-test 132 passed, web-build exit 0; (3)
  web-test 115 passed in 21 files (the 17 tests of the Exceptions rows gone, no other name changed), web-build exit 0,
  e2e 72 passed in 1.2 min. A fingerprint of card views, their readers and eleven layouts is byte-identical across the
  three commits (2026-11-26)

**Dependencies:** Task 122

**Files likely touched:**
- `web/src/view.ts`, `web/src/names.ts`, `web/src/order.ts`, `web/src/layout.ts`, `web/src/flowColumns.ts`, `web/src/cardLayout.ts`, `web/src/uiState.ts`, `web/src/topicShape.ts`, `web/src/*.test.ts`, `CONSTRAINTS.md`, `spec/SPEC-web.md`

**Estimated scope:** Medium

## Checkpoint: `groundwork` step `prune`

### Task 125: `feed.py`: `SnapshotFeed` and `watch_for` (step `foundation`, item P1)

**Description:** `SnapshotFeed(source).push(raw)` returns the next numbered snapshot, or `None` for equal content;
it owns `seq`. `watch_for(observer, seconds)` returns the last raw graph. `_Hub` keeps its throttle timer and calls
`push`; `cli.observe` and `scan.probe` call `watch_for`. The capability map's data flow names `feed.py`.

Built 2026-11-26. Equal content keeps today's meaning: `push` compares `to_wire` with `seq` 0, as `_Hub._flush`
did, so no proof of `Snapshot` equality is needed. `scan.probe` watches every local domain at once, so `feed.py` also
has `watch_all(observers, seconds)`, and `watch_for` is `watch_all` of one; probe calls `watch_all`. `watch_for`
returns `RawGraph | None`, not the empty graph for none: `cli.observe` gives `seq` 1 to any raw graph that came, an
empty one after a change too (SPEC-cli), and only None keeps that byte. One new rule, R606 (SPEC-snapshot, Feed),
with F604 and F605; the rows went into the spec in this commit, after the tests failed on the import.

**Acceptance criteria:**
- [x] New fast tests of `SnapshotFeed` and `watch_for` (next free F ids from 601, in SPEC-snapshot first) are written
  first and fail on the import: F604 and F605 failed with `ModuleNotFoundError: No module named 'roslurk.feed'`.
- [x] F15, F16, F18, `test_seq_holds_for_equal_content`, F518, F108, F129 and F144 pass unchanged: 8 passed.

**Verification:**
- [x] Tests pass: `pixi run test` 180 passed in 6.41 s; the `--collect-only` list is the one before plus F604, F605
- [x] Slow: `env -u CYCLONEDDS_URI pixi run -e bench test-slow` 33 passed in 330.17 s; no bench process left
- [x] Manual check: the 88 command lines of Task 123 give the same bytes; every snapshot, doctor, rates, definitions
  and sample frame of four scenarios, a fixed tap report and five hub openings is byte-equal to before (2306585 bytes)

**Dependencies:** Task 123

**Files likely touched:**
- `src/roslurk/feed.py`, `src/roslurk/server.py`, `src/roslurk/cli.py`, `src/roslurk/scan.py`, `tests/test_feed.py`, `spec/capability-map.md`, `spec/SPEC-snapshot.md`

**Estimated scope:** Medium

### Task 126: `sources.py`: one observer factory; the hub holds an `Address`; lazy imports (step `foundation`, items P3, P19, P25)

**Description:** `open_observer(address, environ)` builds every observer and imports Cyclone only when it opens
one. `cli.observe`, `cli.serve` and `scan.probe` call it. `_Hub` holds an `Address | None` in place of a key string,
and the factory names which hubs exclude each other, so `_Hubs` holds no Cyclone fact. Observers carry their
`Address`; `Source` derives from it; one formatter. Tests patch only the factory or `cli.read_snapshot`.

Built 2026-11-26. `cli.observe` stays the one seam the tests patch (F108, F129, F515, F601, F602 and `no_network`);
it calls `open_observer`. `dds_config` moves to `sources.py` and raises `ValueError`; `cli.dds_config` raises it
again as `CliError`, so F106 and F424 import it from `cli` unchanged. The exclusion rule is
`sources.exclusive_key(address)`, a function of the address, not of an opened observer: `_Hubs` asks it before it
calls the opener, so a busy refusal opens nothing (F412 counts one opener call), and the tests' openers stay plain
callables. `_Hub.key` derives from its `address`; `add_start` parses the start text once and keys the start hub by its
full form, which every start text `serve` writes already is. `DdsObserver` takes `interfaces=()` as a third argument,
so the slow tests' `DdsObserver(domain, config)` stays; `FakeObserver.address` is None. `address` is not in the
`Observer` protocol: nothing reads it yet, and the test observers have none. One formatter: `_default_start` writes
its address with `format_address`; `labels.source_label` keeps its own text for a wire `Source`, which a file may hold
with any transport and domain, so its bytes stay. `scan.probe` opens `dds:D:lo` with an empty environment: an address
that names interfaces takes no config from it. One new rule, R607, with F606.

**Acceptance criteria:**
- [x] A new fast test runs `roslurk ls --from FILE` with `cyclonedds` blocked in `sys.modules` (SPEC-cli first): F606
  failed before the change (exit 1, a traceback) and passes after.
- [x] F418, F411, F412, F420, F416, F106, F101 to F103, F410, F122 and F512 pass; C101 stays under 1.0 s: 28 passed
  (with F606 and the parametrized cases); C101 0.008 s.

**Verification:**
- [x] Tests pass: `pixi run test` 181 passed in 6.43 s; the ids of before plus F604 to F606; slow: `env -u
  CYCLONEDDS_URI pixi run -e bench test-slow` 33 passed in 329.84 s; no bench process left
- [x] Manual check: `import roslurk.cli` loads no `cyclonedds`, no `roslurk.dds_observer` and no `aiohttp` (26.7 ms);
  the 88 command lines and 2306585 bytes of page frames of Task 125 match; pyright on src: 18 errors, the 20 of before
  less the two `domain_id` ones that the `Address` removed

**Dependencies:** Task 125

**Files likely touched:**
- `src/roslurk/sources.py`, `src/roslurk/cli.py`, `src/roslurk/server.py`, `src/roslurk/scan.py`, `src/roslurk/address.py`, `src/roslurk/text.py`, `spec/capability-map.md`, `spec/SPEC-cli.md`

**Estimated scope:** Medium

### Task 127: Split `_Hub` into hub, `_TapDesk` and `_Ledger` (step `foundation`, item P4)

**Description:** `_Hub` keeps the sockets and the broadcast. `_TapDesk` takes admission, rates, definitions, samples
and the `_Page` records. `_Ledger`, held by `_Hubs`, owns the budget across hubs: each desk writes what it uses and
reads what is left, so no hub reads another's private fields. `sockets` goes; the `pages` keys stand for it. The
`join`, `join_soon` and `leave` rules move whole.

Built 2026-11-26. The desk owns `pages`; `_Hub.pages` returns it, so `_Hubs`, the socket handler and the shutdown read
the hub's sockets there, and the three rules change only `sockets` to `pages`. The desk gets the hub's newest snapshot
through a getter and sends through the hub's `_spawn`. `tapping` is a property of `taps`. The ledger keeps an entry
per desk from its opening to its hub's `stop`, in that order, which is the order of `_Hubs.open`; it starts each at
`Use(0.0, 0)` and 0 taps and sums with the asking desk first, as the old sums over `[self, *others]` did, so every
float of `rates.used` stays the same. `hubs=tuple`, the old "no other hub" default, goes: a hub takes its ledger. The
broadcast walks the sockets in connection order, where the set had none; each socket still gets its own frames in
order. SPEC-observer names nothing of the hub, so it does not change.

**Acceptance criteria:**
- [x] F308, F310, F311, F312, F324, F413, F414 and F411 to F421 pass unchanged: 16 passed, three runs in a row.
- [x] `grep -n "hub\._" src/roslurk/server.py` prints no read of another hub's private field: it prints nothing.

**Verification:**
- [x] Tests pass: `pixi run test` 181 passed in 6.43 s, the ids of Task 126; slow: `env -u CYCLONEDDS_URI pixi run
  -e bench test-slow` (S304, S403, S404) 33 passed in 332.63 s; no bench process left
- [x] Manual check: the 88 command lines and 2306585 bytes of page frames match; three tapping hubs that share the caps
  (4935.6 msg/s in all) send the same `rates` bytes as commit `2e7afe5`

**Dependencies:** Task 126

**Files likely touched:**
- `src/roslurk/server.py`, `spec/SPEC-web.md`, `spec/SPEC-observer.md`

**Estimated scope:** Medium

### Task 128: `TapSpec` (step `foundation`, item P5)

**Description:** A frozen `TapSpec(ros_type, selected=False)` in `observer.py`. `Admission.wanted`, `Held.wanted`,
the desk's wanted set, `set_taps` and both observers carry `Mapping[str, TapSpec]`. `_Tap` keeps its spec and reopens
when the spec changes. Today a held topic whose type changes keeps its old reader, so that part is a behaviour
change: SPEC-observer first, with a fast test.

Built 2026-11-26. The reopen rule, R608 in SPEC-observer, compares `ros_type` only: `selected` is part of the spec, so
the desk calls `set_taps` when only a selection flips (F310 now records three calls: `inspect "/a"` adds one), and
that call keeps the reader and its counts. Nothing reads `selected` yet. A tap that lingers after its last ask has
`selected` false, since no page selects it; F309's linger test checks it, and one literal of F309 (`/sel`'s wanted
value) changes too. The rule needed a fast test with no network, so the pure `plan_taps(wanted, opened, announced) ->
(drop, open)` comes out here, with F607; Task 129 tests its other rules. `opened` maps each open tap to its spec and
type id. `_Tap.spec` is the spec its reader was opened for. The fake observer keeps its taps by topic, as R305 says:
its scripts are per topic. The slow tests pass `TapSpec`s. On domain 73, a Cyclone `Int32` writer on `/x` and a tap
asked as `String`, then as `Int32`: before, `matched` 0 and `received` 0 after the change; now `matched` 1 and
`received` 40 within 4 s, and a later `selected` flip keeps `opened_at`. The first full slow run failed S304 only:
`ros2 topic info` hung past its 60 s timeout after it printed its output. S304 passed alone (28 s), and the full
rerun passed.

**Acceptance criteria:**
- [x] The five F309 tests, F310 and F303 pass; F310 and F303 change their literals and keep their ids: 182 passed.
- [x] The reopen rule has a fast test that fails first: F607 failed on the import, then on today's rule with
  `assert [] == ['/a']`, then passed.

**Verification:**
- [x] Tests pass: `pixi run test` 182 passed in 6.44 s, the ids of before plus F607; slow: `env -u CYCLONEDDS_URI pixi
  run -e bench test-slow` (S301, S310) 33 passed in 332.70 s; no bench process left
- [x] Manual check: the 88 command lines give the same bytes as `a067978`; of the page frames only the `set_taps`
  record of the fixed tap run differs (the same topics and types, as `TapSpec`s, the inspected topic `selected`); the
  rates of three hubs that share the caps are byte-equal; `pixi run goldens` leaves `tests/fixtures` unchanged; pyright
  on src: the same 18 errors

**Dependencies:** Task 127

**Files likely touched:**
- `src/roslurk/observer.py`, `src/roslurk/budget.py`, `src/roslurk/server.py`, `src/roslurk/dds_observer.py`, `src/roslurk/fake_observer.py`, `tests/test_budget.py`, `tests/test_server.py`, `spec/SPEC-observer.md`

**Estimated scope:** Small to Medium

### Task 129: Fast tests for the DDS observer's pure parts (step `foundation`, item P22)

**Description:** The pure parts come out of their threads and get fast tests with no network: `_qos` on real
`cyclonedds.core.Policy` objects, `plan_taps(wanted, open, announced) -> (drop, open)`, `announced_types` from a list
of `(guid, topic, type_id)`, and `claims_of`. Building Policy objects sends nothing, so the test-domain rule holds.

Built 2026-11-26. `plan_taps` came out with Task 128 (F607); F609 tests its other rules here. `announced_types(typed)`
and `claims_of(claims, alive)` are module functions beside `_qos`, and `_read_graph` calls them; the lock and the
claims dict stay where they were. The ids are F608 to F611, in `tests/test_dds_parts.py` beside F607; R10, R12, R301
and R338 cite them. F611 shows the kept claims: a participant left out of `alive` gives no claim, and the same dict
gives it back once it is alive again.

**Acceptance criteria:**
- [x] The new tests (next free F ids from 601, in SPEC-observer first) pass, and each fails when its rule is broken
  by hand: F608 with a reader's default reliability made `reliable`, and with `Transient` tested before
  `TransientLocal`; F609 without the type-id clause, and without the not-wanted clause (`KeyError`); F610 with the
  largest GUID first; F611 without the alive filter; F607 again without the type clause. Each failed, then passed.
- [x] No behaviour change: the slow suite passes (below).

**Verification:**
- [x] Tests pass: `pixi run test` 186 passed in 6.42 s, the ids of before plus F607 to F611; slow: `env -u
  CYCLONEDDS_URI pixi run -e bench test-slow` 33 passed in 329.76 s; no bench process left
- [x] Manual check: the 88 command lines, the 2306638 bytes of page frames and the rates of three hubs equal
  `02c0758`; `pixi run goldens` leaves `tests/fixtures` unchanged; pyright on src: the same 18 errors

**Dependencies:** Task 128

**Files likely touched:**
- `src/roslurk/dds_observer.py`, `tests/test_dds_parts.py`, `spec/SPEC-observer.md`

**Estimated scope:** Small to Medium

### Task 131: `host.py` and `spdp.py` (step `foundation`, item P14 and the rest of P15)

**Description:** `host.py` holds the interface names and order, `physical_interfaces`, `read_addresses`,
`read_socket_table`, and one `ss` row parser that `port_holders` and `discovery_servers` share. `spdp.py` holds
`parse_spdp` and the port formula. `dds_config` raises `ValueError`, so `_as_value_error` goes. `scan()`'s two state
dicts become a small class. Tests that patch `scan.*` by name change their target and keep their ids.

Built 2026-11-26. `host.py` holds `interface_names`, `physical_interfaces`, `interface_order(names, physical)` (the one
order rule; `listen` and `cli.start_interfaces` call it), `parse_addresses`, `read_addresses`, `read_socket_table` and
`socket_rows`, the one `ss` row parser. A row keeps both readings the two parsers had, so neither result changes:
`users`, the `("NAME",pid=N` pairs, and `pids`, every `pid=N` of the line, which `port_holders` counts (R131). Both now
skip a line with no `users:` part, which changes nothing for `discovery_servers`: such a line names no process.
`port_holders`, `discovery_servers` and `arrival_entry` stay in `scan.py`, as scan rules on the host's text. `spdp.py`
holds `parse_spdp` with its helpers and constants, `GROUP`, `spdp_port` and `unicast_domain(port)`, the port-pair rule
that `port_holders` had inline. `scan()`'s two dicts become one `_ScanRun`: the joined interfaces, the start time, and
the probe thread with its sightings or error; its `joined` is the callback `listen` calls. `cli._as_value_error` goes:
`env_text` raises the `ValueError` of `dds_config` and `roslurk env` turns it into a `CliError`; the fake opener never
raised a `CliError`. `dds_config.py` reads `host`, at its top. `MAX_DOMAIN` already had one home, and `local_domains`
was already gone (F140 tests the sorted keys of `port_holders`). F424, F135, F143, F144, F404 and F406 patch `host.*`
where they patched `scan.*`; `test_scan.py` imports `parse_addresses` and `parse_spdp` from their new modules.

**Acceptance criteria:**
- [x] F140, F403, F405, F422, F423, F106, F424, F135, F143, F144, F404, F406 and F410 pass: 13 passed.

**Verification:**
- [x] Tests pass: `pixi run test` 186 passed in 6.50 s, the ids of Task 130; slow scan tests: `env -u CYCLONEDDS_URI
  pixi run -e bench pytest tests/slow -k scan` 8 passed in 93.85 s; the full slow suite 33 passed in 329.60 s; no bench
  process left
- [x] Manual check: the 88 command lines, the page frames, the rates of three hubs and a 2 s `scan --json` equal
  `f75b9b9`; so do `port_holders`, `discovery_servers`, `start_interfaces` and `read_addresses` on a saved socket table
  of this host plus edge cases (a name with a quote, two users on one port, a line with no users); `pixi run goldens`
  leaves `tests/fixtures` unchanged; pyright on src: the same 18 errors

**Dependencies:** Task 130

**Files likely touched:**
- `src/roslurk/host.py`, `src/roslurk/spdp.py`, `src/roslurk/scan.py`, `src/roslurk/cli.py`, `src/roslurk/address.py`, `tests/test_scan.py`, `spec/SPEC-scan.md`, `spec/capability-map.md`

**Estimated scope:** Small to Medium

### Task 132: `buildCards` from one scan; the card view's index; `cards.ts` split (step `foundation`, items W9, W10)

**Description:** `buildCards(snapshot, settings, toggled, order, colours)` folds inside, from one scan of the
snapshot. `CardView` carries `cardOfEndpoint` and `drawnAs`, which `markedIds`, `standIn` and the panel entries
read; `cardLayoutKey` ignores them. The file splits into `cards.ts`, `lights.ts`, `legend.ts`, `topicRows.ts`,
`selection.ts` and `viewport.ts`; `uiState.ts` is then empty and goes.

Built 2026-11-26. `cardOfEndpoint` holds the endpoints the view's links count: those of a visible topic on a shown
node or on none. `drawnAs` holds every card the view keeps: itself, the box of its outermost folded frame, or null in
a quiet list; a card that `quiet=hide` drops has no entry, and the readers take that as null. A topic end finds its
card in `cardOfEndpoint`, an action end by `nodeCardId`, since an action has no endpoints. `allFrameIds` stays: W207
tests it and `testFixtures.ts`'s `build` reads it. `build` keeps its `folded` option and turns it into the toggles by
`foldedSet`, its own inverse, so the guard tests pass with no edit. W211 and W305 called `buildCards` with a folded set,
so each now passes the toggles; their assertions are as before. `condensed`, `cards`, `topicIds` and `STATS` move to
`testFixtures.ts`, since two test files share each. Not done: cutting `buildCards` into `buildLines`, `buildRows` and
`buildBoxes` (item W10's last line); the entry does not name it.

**Acceptance criteria:**
- [x] W202 to W210, W212, W213, W216, W220 to W222, W224, W313, W314, W505 and W508 pass unchanged: each body is
  byte-equal to before, matched by title; of all 115 bodies only W211's and W305's changed.

**Verification:**
- [x] Tests pass: `pixi run web-test` 115 passed in 24 files, `pixi run web-build` exit 0 (only the warnings of
  before), `pixi run e2e` 72 passed in 1.2 min; the names of `vitest list` are the same as before, 13 tests changed
  file. W14 8 of 300 (2.7%) and C204 8 of 300 (2.7%), as before. A fingerprint of card views, legends, table orders,
  light and search sets, selection texts, marks, panel facts and eleven layouts is byte-identical before and after
  (2026-11-26)

**Dependencies:** Task 124

**Files likely touched:**
- `web/src/cards.ts`, `web/src/lights.ts`, `web/src/legend.ts`, `web/src/topicRows.ts`, `web/src/selection.ts`, `web/src/viewport.ts`, `web/src/uiState.ts`, `web/src/doctor.ts`, `web/src/facts.ts`, `web/src/App.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 133: R604 and R605 the page keeps names it does not know (step `foundation`, item W3, the rule of W8; ADR-080)

**Description:** SPEC-web first: R520 and the settings panel's rule on unknown keys change, and two rules are new.
R604: the page takes its check list from the `doctor` message, plus `silent`; a finding of an unknown check is
listed, counted and marked by one `subjectKind(finding)` rule, used in all three places. R605: `writePage` rewrites
the settings keys only and keeps every other key. W502's title names the old rule; it changes with the spec and keeps
its id.

Built 2026-11-26. No server change: `serve` already sends every check's findings and the checks that ran. The checks
on are the message's `checks`, then `silent`, then the other names of `check`, with `dead-end` on only when named and
`skip` winning; that list also sets the sort order, which for the known checks is `CHECKS` order as before. A finding
of a check the message does not list shows only when `check` names it. `subjectKind` takes the snapshot, so
`shownFindings` takes it as a sixth, optional argument, and the store hands each shown finding's kind to the list
(`DoctorView.kinds`); a subject of no kind is infrastructure by the topic rule, and its entry selects nothing. A new
check marks every row of a topic subject or the card title of a node subject; the known checks mark as before. R605
keeps every other key in its order; a kept `expand` would otherwise override `view=full` on reload, so `view` is
written beside it. The spec text went into SPEC-web with this commit, after the tests failed, since another agent
edits the specs in the same tree.

**Acceptance criteria:**
- [x] New web tests for R604 and R605 are written first and fail: W602, W603, W604 and W605, and W502's new first
  test, failed (5 failed, 14 passed in `doctor.test.ts` and `url.test.ts`; W603 on the missing `subjectKind`, the rest
  on assertions of the old rule); with the code, 19 passed.
- [x] W501 to W508, B501 to B504, B203, B402, B408 and B409 pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` 119 passed in 24 files (115 plus W602 to W605), `pixi run web-build` exit 0
  (only the warnings of before), `pixi run e2e` 72 passed in 1.2 min; the names of `vitest list` differ from before by
  W502's new title and W602 to W605 only. The fingerprint of Task 132, whose marks use known checks only, is
  byte-identical (2026-11-26)

**Dependencies:** Tasks 120 and 132

**Files likely touched:**
- `spec/SPEC-web.md`, `web/src/doctor.ts`, `web/src/DoctorPanel.tsx`, `web/src/url.ts`, `web/src/doctor.test.ts`

**Estimated scope:** Small

### Task 134: `layoutScheduler.ts`, its test first; `CardCanvas.tsx` split (step `foundation`, item W6)

**Description:** `layoutScheduler.ts` is a class with `submit(job)` and `onDrawn(callback)`, a small LRU of layouts
by `cardLayoutKey` and a failure state. Its Vitest test uses a fake layout function and fake timers and is written
first. Then `CardCanvas.tsx` splits into `canvasNodes.tsx`, `LineEdge.tsx`, `MiniNode.tsx` and the React Flow wiring.
Showing a failure in the status bar is item W25, not in this slice.

Built 2026-11-26. `LayoutScheduler(lay, { size, now })` takes the function that runs ELK, so it imports no elkjs and
the test passes a fake; it computes `cardLayoutKey` itself, once per newest view. The LRU keeps 4 layouts
(`LAYOUT_CACHE_SIZE`), touched on each finish and each draw; a cache hit draws at once only while no layout runs, as
the one-entry rule did. A rerun of one view gives byte-equal layouts in Node (the 300-node view flow, condensed by
namespace and tiles, the small view, the card view full and condensed), so a reused layout draws the same numbers;
only `layouts` stays lower when a key comes back. `layoutMs` stays "the last layout that ran" (`lastMs`), not the
reused one's. Failed keys sit in an LRU of the same size (one key before); `onFailed(listener)` and `failure()`, the
newest view's failure, are the failure state; the canvas's listener logs the console line of before and the page
shows nothing new (W25). `canvasNodes.tsx` also holds the two contexts, `withClass` and `tint`, which `LineEdge.tsx`
and `MiniNode.tsx` import. Three ids, W606 to W608, one per rule group; the spec rows went in with this commit, after
the tests failed, since another agent edits SPEC-web in the same tree.

**Acceptance criteria:**
- [x] The scheduler test (next free W id from 601, in SPEC-web first) fails on the import, then passes: newest wins,
  one layout at a time, a known key reuses its layout, a failed key is not retried. W606 to W608 failed with `Cannot
  find module './layoutScheduler'`, then 3 passed; each fails alone when its rule is removed by hand (no `running`
  check, a cache of 1, no failed-key check).
- [x] B2, B203, B301 and B304 pass; C3 under 2000 ms and C4 under 300 ms: C3 23 ms, C4 83 ms, C201 47 ms, C202 25 ms.

**Verification:**
- [x] Tests pass: `pixi run web-test` 122 passed in 25 files (119 plus W606 to W608), `pixi run web-build` exit 0 (only
  the warning of before), `pixi run e2e` 72 passed in 1.3 min; the names of `vitest list` are the ones of before plus
  W606 to W608, those of `playwright test --list` unchanged. W14 and C204 8 of 300 (2.7%), as before (2026-11-26)

**Dependencies:** Task 133

**Files likely touched:**
- `web/src/layoutScheduler.ts`, `web/src/layoutScheduler.test.ts`, `web/src/CardCanvas.tsx`, `web/src/canvasNodes.tsx`, `web/src/LineEdge.tsx`, `web/src/MiniNode.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 135: `definitionStore.ts`, per-topic `samples.ts`, `InspectPanel.tsx` split (step `foundation`, item W7)

**Description:** `definitionStore.pick(type, hash)` caches one promise per type, hash, source and announced type, and
both blocks read it, so a topic's definition is picked and hash-checked once. Each sample is decoded once, outside
render. `samples.ts` wakes only the listeners of one topic and drops a topic the page stops asking for.
`InspectPanel.tsx` splits into `MessageBlock.tsx` and `TypeBlock.tsx`. Unit tests of both stores come first.

Built 2026-11-26. The definitions leave `SampleStore` for `DefinitionStore`, which holds the texts, the picks
(`pick`, a promise; `choice`, the settled one, read through `useSyncExternalStore`) and the decode cache. "Outside
render" is a decoding subscription: `SampleStore.subscribeDecoded(topic, listener)` has the store's decoder (the
definition store) prepare each new sample before any listener wakes, so React draws a sample already decoded; the
type block's plain `subscribe` decodes nothing, so a hidden message block costs no decode. `decoded(sample)` only
reads the cache; the message block prepares in an effect the sample it shows at mount, a held one, and one whose type
got new texts, which shows hex and `checking the definition` until the pick settles, as the old effect did. The decode
cache is a `WeakMap` per sample and definition. "Drops a topic" is `keep(topic)`, called with the asked topic beside
`requests.ask`: the store keeps that topic only and ignores late frames of the others. One visible change, by the
task's rule: a topic selected again, or the type block after the page stops asking, shows no stale sample; it waits
for the next one (Design, Message view). `Block` and the panel's `LiveContext` move to `PanelBlock.tsx`, so the two
new files and `InspectPanel.tsx` form no import cycle. Four ids: W609 and W610 (definition store), W611 and
W612 (sample store); the spec rows went in with this commit, after the tests failed.

**Acceptance criteria:**
- [x] The store tests (next free W ids from 601, in SPEC-web first) fail on the import, then pass. W609 and W610
  failed with `Cannot find module './definitionStore'`; W611 and W612 failed on the old `samples.ts` (`listener is not a
  function`, `store.keep is not a function`), which existed since Task 119; then 4 passed.
- [x] W304, W306 to W309, W316 and W317 pass; B302, B303, B306 and B310 pass. C304 80 ms (84 ms in Task 134's run).

**Verification:**
- [x] Tests pass: `pixi run web-test` 126 passed in 27 files (122 plus W609 to W612), `pixi run web-build` exit 0
  (only the warning of before), `pixi run e2e` 72 passed in 1.2 min; the names of `vitest list` are the ones of Task
  134 plus W609 to W612, those of `playwright test --list` unchanged (2026-11-26)

**Dependencies:** Task 134

**Files likely touched:**
- `web/src/definitionStore.ts`, `web/src/samples.ts`, `web/src/InspectPanel.tsx`, `web/src/MessageBlock.tsx`, `web/src/TypeBlock.tsx`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 136: `session.ts`: `GraphSession`, its test first; one session context (step `foundation`, items W1, the second half of W13)

**Description:** A hook-free `GraphSession` calls `connect`, owns the rate, sample and doctor stores and the page's
requests, and holds the newest snapshot and doctor message. `useGraphSession(on)` creates and stops it. One context
gives the four stores; `DoctorStore` subscribes to the rate store itself; the watch list moves into the session.
`GraphPage` keeps settings, selection, fold, search and the drawing. The ring and the scrubber are `timeline` work.

Built 2026-11-26. `session.ts` imports no React and touches no DOM: `GraphSession(url, { socket, hook })` takes the
WebSocket class and the writer of `window.__roslurk`, so the test passes `SendingSocket` and a recorder. The React half
is `useSession.ts`: `useGraphSession(on)` makes the session in a `useState` initializer, so the stores exist at the
first render, and opens the socket in an effect (`start`), as the socket effect did; `stop` closes it and clears the
requests' and the doctor store's timers. `GraphPage` stays keyed by the address, so `on` is fixed for one session. The
effect order holds: the session's effect is GraphPage's first, so `ask` and `setWatch` run after it, and the two layout
effects (`lights.set`, `doctor.setInput`) stay in GraphPage as they were. The state, the snapshot and the refusal are
one `view()` value read through `useSyncExternalStore`; the newest doctor message stays in `DoctorStore`
(`doctorMessage()`), so a doctor message redraws no page. The doctor hook's writer moved into the session. The one
context is `Stores` with five stores, the four of the item plus the definition store of Task 135; `Rates`, `Doctor`,
`Lights` and the panel's `LiveContext` go, and `InspectPanel` and `MessageBlock` take `settings` as a prop.
`FakeSocket` and `SendingSocket` move to `testFixtures.ts`; the connection tests' bodies are as before. Three ids,
W613 to W615; the spec rows went in with this commit, after the tests failed.

**Acceptance criteria:**
- [x] The session test, with the `FakeSocket` of `connection.test.ts`, is written first (next free W id from 601).
  W613 to W615 failed with `Cannot find module './session'`, then 3 passed; each fails alone when its rule is removed
  by hand (no rate store subscription in `DoctorStore`, no `resend` on open, a snapshot that keeps the refusal).
- [x] W16, W17, W303, W305, W404, W408, W501, W504 and W505 pass; B1, B2, B301 to B305, B402, B404, B408 and B501 to
  B504 pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` 129 passed in 28 files (126 plus W613 to W615), `pixi run web-build` exit 0 (only
  the warning of before), `pixi run e2e` 72 passed in 1.2 min; C3 23 ms, C4 90 ms, C304 95 ms; the names of `vitest
  list` are the 119 of before Task 134 plus W606 to W615, those of `playwright test --list` unchanged. W14 and C204 8 of
  300 (2.7%) (2026-11-26)

**Dependencies:** Task 135

**Files likely touched:**
- `web/src/session.ts`, `web/src/session.test.ts`, `web/src/App.tsx`, `web/src/rates.ts`, `web/src/doctor.ts`, `web/src/lights.ts`, `spec/SPEC-web.md`

**Estimated scope:** Medium

## Checkpoint: `groundwork`

- [x] `pixi run test`, `pixi run web-test`, `pixi run web-build`, `pixi run e2e` and
  `env -u CYCLONEDDS_URI pixi run -e bench test-slow` all pass; no bench process is left. On `2956030`, 2026-11-26:
  186 fast tests in 6.46 s; 129 web unit tests; build and `tsc` exit 0; 72 browser tests in 1.2 min; 33 slow tests
  in 332.70 s; `pgrep` found no bench or roslurk process.
- [x] W14 and C204 stay under 10%; C3 under 2000 ms and C4 under 300 ms; C101 under 1.0 s. W14 and C204: 8 of 300
  (2.7%); C3 23 ms; C4 88 ms; C101 0.009 s.
- [x] The capability map's module table and SPEC-web's file table name every file as it now is. Every module of
  `src/roslurk/` is in the capability map; the rows of deleted web files say so, with ADR-079. One gap predates the
  slice: SPEC-web never named `typeTree.test.ts`.
