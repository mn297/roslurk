# Done tasks: `early-rows`

The tasks of the slice `early-rows` with no open box, written on 2026-11-30 when the slice's last builder task was
done. Tasks with an open box are in [../todo.md](../todo.md).

## `early-rows`: the systems list fills as the scan finds things

### Task 246: The rulings, the spec, the phase and the tasks (step `decisions`)

**Description:** Docs only. ADR-121 to ADR-123 with their rows in the ADR index, the `early-rows` parts of the five
specs, Phase 14 of the plan, the section in the todo list, and one item in START-HERE. The ids start at 1020: the
slice `distros` holds 1001 to 1012.

**Acceptance criteria:**
- [x] Each of R1020 to R1037 is in the spec of its module, with its tests.
- [x] Each ADR is `Proposed: a builder's ruling, open for the owner`, and ADR-036 and ADR-061 name their amendment.
- [x] The requirements this slice changes say so where they stand: R128, R132, R134, R406 and R963 of SPEC-scan, R415
  and R419 of SPEC-web.

**Verification:**
- [x] `pixi run test` passes.

**Files touched:** `docs/decisions/`, `spec/`, `tasks/plan.md`, `tasks/todo.md`, `START-HERE.md`

### Task 247: R1020, R1021, R1023, R1024 the result so far, and probes that report early (step `partial`)

**Description:** `scan` takes `on_partial` and reports its result so far 0.25 s after each change, from a reporter
thread. `probe` is a generator over a queue that its observers fill; `scan` no longer uses `feed.watch_all`. A probe
sighting off `lo` counts as reach on its interface, and the scan drops the probe sightings of its own process. A scan
that ends early, as on Ctrl-C, stops its probes at once (R1028).

**Acceptance criteria:**
- [x] A partial result has `done` false and no `unread`; the returned result has `done` true.
- [x] No call of `on_partial` comes after `scan` returns, and no reporter thread is left.
- [x] The stubs of `scan.probe` that return a list still work: `scan` only iterates what `probe` gives. Each takes
  a third argument, `stopped`.
- [x] An error of `on_partial` in the reporter thread rises from `scan`, with no thread left.
- [x] F961's probe stub yields after the listener's last sighting, since the cap now counts in arrival order.

**Verification:**
- [x] `pixi run test`: F1020, F1021, F1023, F1024, F1028 and F961 pass. These and the stream tests of the server
  passed 40 runs in a row beside six busy loops.

**Files touched:** `src/roslurk/scan.py`, `tests/test_scan.py`

### Task 248: R1022, R1027 the quick look, and two observers of one domain (step `quick-look`)

**Description:** Unless passive, the scan probes the domain of `ROS_DOMAIN_ID` on `lo` and on each physical interface
that holds exactly one IPv4 address, also with no port holder and no `ss`. `DdsObserver` takes an `instance`: a spare Cyclone
domain id, with the real domain as `ExternalDomainId` in the config (`dds_config.external_domain`).
`sources.open_observer` passes it on. Every slow test now runs with `ROS_DOMAIN_ID=71` (`tests/conftest.py`), so
no test's scan probes domain 0.

**Acceptance criteria:**
- [x] The `lo` observer of a domain keeps the domain's own id and the plain `lo` config.
- [x] An observer off `lo` that does not start is skipped with one warning; one on `lo` still ends the scan.
- [x] F144 changed with R134: with no socket table the scan probes the quick look's targets and no local domain.
- [x] During the quick look the bench shows no new node and no new subscription (S1023).

**Verification:**
- [x] `pixi run test`: F1022, F1027 and F144 pass.
- [x] `pixi run -e bench test-slow`: S1020, S1021 and S1023 pass. C1020: the first line with the row of domain 71
  came 0.44 to 0.49 s after the scan started.

**Files touched:** `src/roslurk/scan.py`, `src/roslurk/dds_config.py`, `src/roslurk/dds_observer.py`,
`src/roslurk/sources.py`, `tests/conftest.py`, `tests/test_scan.py`, `tests/test_cli.py`, `tests/test_dds_parts.py`,
`tests/slow/test_scan.py`, `tests/slow/test_dds_observer.py`

### Task 249: R1025, R1026 the scan message at schema 2, and `scan --json --stream` (step `stream`)

**Description:** The scan message ends with `quick` and `done`, at schema 2. The listening line names the quick
look. `roslurk scan --json --stream` prints one flushed line per partial result, then the final message.

**Acceptance criteria:**
- [x] Plain `scan --json` prints exactly one message, with `done` true.
- [x] `scan --stream` without `--json` exits 2 and starts no scan.
- [x] F407 and F801 changed with the message: two more keys, schema 2, and the new type `scan_failed`.
- [x] `pixi run goldens` leaves `tests/fixtures/scan_networks.json` and `scan_early.ndjson` unchanged.

**Verification:**
- [x] `pixi run test`: F1025, F1026, F407, F408 and F801 pass.

**Files touched:** `src/roslurk/messages.py`, `src/roslurk/text.py`, `src/roslurk/cli.py`, `tools/write_fixtures.py`,
`tests/fixtures/`, `tests/test_scan.py`, `tests/test_cli.py`, `tests/test_messages.py`

### Task 250: R1030 to R1032, R1036 the stream of `serve` and the remembered scan (step `server`)

**Description:** A scanner takes `report`. `child_scanner` reads the child's output by line and reports each line
with `done` false. `GET /api/scan` with `Accept: application/x-ndjson` streams the run's lines; `_Scans` holds the
run, its newest partial result and the last scan that ended well. `--scan-file` plays a file of several lines, with
`--scan-file-pause` between them.

**Acceptance criteria:**
- [x] Concurrent requests, streamed or plain, share one run.
- [x] Every stream opens with the remembered scan, with `age`, when there is one; a request that joins late then
  gets the newest partial result at once.
- [x] A failed scan ends its stream with one `scan_failed` line and leaves the remembered scan as it was.
- [x] A page that leaves its stream does not end the scan.
- [x] F415, F418, F419 and the child scanner's test changed with R1032: `report`, and `--stream` in `scan_command`.

**Verification:**
- [x] `pixi run test`: F1030 to F1035 and F415 pass.
- [x] `pixi run -e bench test-slow`: S1022 passes. C1021: the first line with the row of domain 71 came 0.38 to 0.53 s
  after the request.

**Files touched:** `src/roslurk/server.py`, `src/roslurk/messages.py`, `src/roslurk/cli.py`, `tests/test_server.py`,
`tests/test_cli.py`, `tests/slow/test_end_to_end.py`

### Task 251: R1033 to R1035 the list that fills (step `page`)

**Description:** `useScan` asks for the stream and holds the newest scan message (`scanStream.ts`). A remembered scan
stays until the new scan has a row or ends. The list shows the age line, and the sentence of a running scan reads
`Listening`.

**Acceptance criteria:**
- [x] The page reads schema 1 and 2 of the scan message, and an answer of one JSON document.
- [x] A remembered scan does not end the scan the page waits for.
- [x] B408 and B411, which count and hold `GET /api/scan`, pass unchanged.

**Verification:**
- [x] `pixi run web-test`: W1020 to W1023 pass.
- [x] `pixi run e2e`: B1020 and B1021 pass.

**Files touched:** `web/src/scanStream.ts`, `web/src/scanStream.test.ts`, `web/src/SystemsList.tsx`,
`web/src/systems.ts`, `web/src/wire.ts`, `web/src/styles.css`, `web/e2e/early.spec.ts`, `web/e2e/servers.ts`

### Task 252: R1037 the README and the changelog (step `words`)

**Description:** The README says what the quick look sends and on which interfaces, that `--passive` sends nothing,
that the list fills while the scan runs, and names `scan --json --stream`. The changelog's first entry says the same.
The listening line of the README's `scan -v` example was edited by hand to the line this code prints; the run was
not repeated.

**Acceptance criteria:**
- [x] The README no longer says that nothing leaves the machine without naming the shell's domain.

**Verification:**
- [x] `pixi run test`: F1037, F150 and F986 pass.

**Files touched:** `README.md`, `CHANGELOG.md`, `tests/test_readme.py`

### Task 253: The checkpoint (step `checkpoint`)

**Description:** Every suite, run on the branch `streaming-scan` on 2026-11-30.

**Verification:**
- [x] `pixi run test`: 361 passed, in each of ten runs. One run before them gave 1 failed, 360 passed; its name was
  not kept. Beside twelve busy loops C802 failed in three of six runs: a wall-clock threshold of the history's flush,
  which this slice did not touch. (Task 253)
- [x] `pixi run web-test`: 152 passed. (Task 253)
- [x] `pixi run e2e`: 82 passed in 1.7 min. (Task 253)
- [x] `pixi run -e bench test-slow`: 56 passed in 538 s. A first run, beside other test runs on the machine, gave 55
  passed and 1 failed: in S304 the test's own `ros2 node list` child did not end within 60 s. S304 passed alone
  and in the second run. (Task 253)

**Files touched:** `tasks/plan.md`, `tasks/todo.md`, `tasks/archive/early-rows.md`, `START-HERE.md`
