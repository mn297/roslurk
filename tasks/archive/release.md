# Done tasks: `release`

Moved word for word from [../todo.md](../todo.md) on 2026-11-30; only the link paths changed. Tasks with an open
box stay there.

## `release`: one command installs it

### Task 181: R901 `roslurk --version`; the version is 0.1.0 (step `version`)

**Description:** `roslurk --version` prints the version of the installed distribution. `pyproject.toml` holds the
only copy of the number, now 0.1.0.

**Acceptance criteria:**
- [x] F901 passes.
- [x] `cli.py` imports `importlib.metadata` only inside the option's action.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `pixi run roslurk --version` prints `roslurk 0.1.0`

**Dependencies:** Task 180

**Files likely touched:**
- `src/roslurk/cli.py`, `pyproject.toml`, `pixi.lock`, `tests/test_release.py`, `spec/SPEC-cli.md`

**Estimated scope:** XS

### Task 182: R902 and R903 the page inside the wheel (step `page`)

**Description:** `hatch_build.py` maps `web/dist` into a standard wheel as `roslurk/web` and into an sdist as
`web/dist`, and refuses a standard build without the page. `server.default_web_dir` picks the packaged page when it
is there, else the checkout's `web/dist`.

**Acceptance criteria:**
- [x] F902 and F903 pass. F20 passes unchanged.
- [x] `pixi install` works on a checkout with no `web/dist`: the editable build needs no page.
- [x] `pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8791` still serves the
  checkout's `web/dist`.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: with `web/dist` moved away, `pixi run python -m hatchling build -t wheel` fails with the line
  that names `pixi run web-build`, and writes no wheel

**Dependencies:** Task 180

**Files likely touched:**
- `hatch_build.py`, `pyproject.toml`, `pixi.toml`, `pixi.lock`, `src/roslurk/server.py`, `tests/test_release.py`,
  `spec/SPEC-web.md`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 183: R905 and R906 the licence files and the generated notices (step `licences`)

**Description:** `LICENSE` is the Apache-2.0 text. `tools/build_notices.py` writes `THIRD_PARTY_NOTICES.md` from the
lock file, the licence files in `web/node_modules`, the message database and each message package's `package.xml`.
`NOTICE` names the product, the notices file and the two runtime dependencies. `pyproject.toml` carries the SPDX
expression of the whole wheel and the three licence files.

**Acceptance criteria:**
- [x] F905 and F906 pass.
- [x] `pixi run -e msgdb notices` writes the same bytes twice in a row.
- [x] The notices name 34 npm packages and 40 message packages, hold five licence texts, and state that `elkjs` is
  distributed under EPL-2.0 with its two source URLs.
- [x] No holder is written that no file on disk names.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Manual check: `sha256sum LICENSE` prints `cfc7749b...523d30`, the sum of
  `https://www.apache.org/licenses/LICENSE-2.0.txt` fetched the same day

**Dependencies:** Task 180

**Files likely touched:**
- `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `tools/build_notices.py`, `pyproject.toml`, `pixi.toml`,
  `pixi.lock`, `tests/test_release.py`, `spec/SPEC-cli.md`

**Estimated scope:** Medium

### Task 184: R904 and R908 one task builds and checks the release files (step `build`)

**Description:** `pixi run -e release build` builds the page, the sdist and, from the sdist, the wheel; then
`tools/check_dist.py` reads both files against their allow-lists, and `twine check` reads their metadata.

**Acceptance criteria:**
- [x] F904 passes.
- [x] The build check of SPEC-cli passes: the task exits 0; with `web/dist/index.html` gone, a build exits
  non-zero and writes no wheel.
- [x] The install check of SPEC-cli passes from a folder outside the checkout: `--version`, `ls /demo --from`, and
  `serve --source fake:` on port 8791 answering `GET /` with the built `index.html` and one asset.
- [x] The file lists of the wheel and the sdist are written into SPEC-cli, with the sizes.

**Verification:**
- [x] Tests pass: `pixi run test`; `pixi run -e release build`
- [x] Manual check: no server is left on port 8791; the virtual environment of the install check is under the
  session's temp folder, not in the checkout

**Dependencies:** Tasks 181, 182 and 183

**Files likely touched:**
- `tools/check_dist.py`, `pixi.toml`, `pixi.lock`, `tests/test_release.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 185: R907 the README is the PyPI page (step `readme`)

**Description:** The README opens with an Install section, keeps the pixi commands as the path from source, links
to repository files by absolute URL, and ends with the licence and the Open Robotics sentence.

**Acceptance criteria:**
- [x] F907 passes; F150 and F725 pass unchanged.
- [x] The Install section says: `pip install roslurk`, the `pipx` and `uvx` one-liners, Python 3.12 or newer, Linux
  only, and that `cyclonedds` has no wheel for Linux aarch64.
- [x] `twine check --strict` accepts the README as the long description.

**Verification:**
- [x] Tests pass: `pixi run test`; `pixi run -e release build`
- [x] Manual check: `grep -n "](" README.md | grep -v "](http" | grep -v "](#"` prints no line

**Dependencies:** Task 184

**Files likely touched:**
- `README.md`, `tests/test_release.py`, `spec/SPEC-cli.md`

**Estimated scope:** Small

### Task 194: The spec, the ADRs and the tasks of the input checks (step `input-checks`)

**Description:** Before any code, the specs hold R951 to R966 with their tests, four ADRs record the builder's
rulings, and these tasks name one finding each. Findings 1 to 15 of the review map to the tasks below.

**Acceptance criteria:**
- [x] SPEC-web holds R951 to R961 (Server for `release`: what reaches it) with F951 to F959, W951, W952, B951 and
  B952, and Q13's rule on the interfaces of the browser tests' systems server; SPEC-scan R962 and R963 with F960 and
  F961; SPEC-observer R964 with F962; SPEC-cli R965 and R966 with F963 and F964.
- [x] ADR-106 to ADR-109 are written as "Proposed: a builder's ruling, open for the owner", and the index lists them.
  ADR-011 and ADR-029 name the ADR that would supersede part of them; their decisions are unchanged.
- [x] plan.md Phase 12 holds the step `input-checks`.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` (291 passed, 2026-11-30)
- [x] Manual check: this task's commit touches docs, specs and tasks only

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-web.md`, `spec/SPEC-scan.md`, `spec/SPEC-observer.md`, `spec/SPEC-cli.md`, `tasks/todo.md`,
  `tasks/plan.md`, `docs/decisions/`

**Estimated scope:** Medium

### Task 195: R951 and R952 `serve` answers only its own Host and origin (finding 1)

**Description:** One aiohttp middleware checks the `Host` of every request, the `Origin` of `/ws` and the
`Sec-Fetch-Site` of `/api/*` ([ADR-106](../../docs/decisions/ADR-106-serve-answers-only-its-own-origin.md)). `run` passes
the host and port to `make_app`. The dev proxy of `vite.config.ts` keeps working.

**Acceptance criteria:**
- [x] F951 and F952 pass; B951 passes. Without the middleware B951 fails: the socket opens.
- [x] Every older fast test and browser test passes unchanged: none sends an `Origin` (293 fast, 77 browser). The slow tests run at the end of the step.
- [x] `npm run dev` beside `serve --source fake:... --port 8767` draws the graph through the proxy: 5 cards, `live`; a socket through the proxy with `Origin: http://evil.test` gets 403.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run e2e`
- [x] Manual check: `curl -H 'Host: evil.test:8767' http://127.0.0.1:8767/api/start` prints the 403 text

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/server.py`, `web/vite.config.ts`, `web/e2e/security.spec.ts`, `tests/test_server.py`

**Estimated scope:** Medium

### Task 196: R953 a warning on a network bind (finding 2)

**Description:** `run` prints one `roslurk: ` line on standard error when `--host` is not `localhost` and not a
loopback address.

**Acceptance criteria:**
- [x] F953 passes.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 195

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** XS

### Task 197: R954 the socket's frame cap and heartbeat (finding 8)

**Description:** Each `/ws` socket takes frames of at most `PAGE_TEXT_MAX` and pings every 30 s.

**Acceptance criteria:**
- [x] F954 passes.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** XS

### Task 198: R955 one outbox per page; a slow page gets the newest frames (finding 5)

**Description:** Every frame but a sample goes through the page's outbox
([ADR-108](../../docs/decisions/ADR-108-a-slow-page-gets-the-newest-frames.md)): one send at a time, the newest frame of
each kept kind, every `changes` frame in order, and a close with 1013 past 100 waiting `changes` frames.

**Acceptance criteria:**
- [x] F955 passes; F808, F810, F812 and every older server test pass unchanged.
- [x] B801 to B804 pass.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run e2e`
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow` (S801): 39 passed, 2026-11-30

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** Medium

### Task 199: R956 and R957 an unreadable path is 404; the response headers (findings 11, 12)

**Description:** The files route answers 404 for a path with a NUL. Every response carries `nosniff` and the CSP;
`index.html` and `/api/*` carry `Cache-Control: no-cache`. The browser tests show that the page raises no policy
violation.

**Acceptance criteria:**
- [x] F956, F957 and B952 pass. A `/%00` gave 500 before. Under a policy with `style-src 'none'` added, B952 fails on the stylesheet.
- [x] If the page needs more than the CSP of Design, the spec says what and why before the code loosens it. It needs nothing more: no `'unsafe-inline'`, no `blob:`, no `ws:`.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run e2e` (299 fast, 78 browser)

**Dependencies:** Task 195

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`, `web/e2e/security.spec.ts`

**Estimated scope:** Small

### Task 200: R958 refusal texts hold at most 400 characters (finding 13)

**Description:** `parse_address` echoes at most 200 characters of its text; `refused_json` and the 400 answer of
`/api/env` cut their text to 400.

**Acceptance criteria:**
- [x] F958 passes; F102, F409 and B404 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/address.py`, `src/roslurk/messages.py`, `src/roslurk/server.py`, `tests/test_messages.py`

**Estimated scope:** XS

### Task 201: R959 a type name with a NUL reads as no file (finding 14)

**Description:** `definitions._read` catches `ValueError` beside `OSError`.

**Acceptance criteria:**
- [x] F959 passes.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/definitions.py`, `tests/test_definitions.py`

**Estimated scope:** XS

### Task 202: R960 the page checks each sequence count before it allocates (finding 6)

**Description:** `decode.ts` wraps `CdrReader.prototype.sequenceLength` so that a count larger than the bytes left
fails the decode first.

**Acceptance criteria:**
- [x] W951 passes; W301 to W309 and B302 pass unchanged. Without the check, a count of 10^8 big-endian floats took an 800 MB array before the first read failed (measured in Node).
- [x] `package.json` names `@foxglove/cdr` at the lock's version; F906 passes.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run web-build`, `pixi run e2e`, `pixi run test`

**Dependencies:** Task 194

**Files likely touched:**
- `web/src/decode.ts`, `web/src/decode.test.ts`, `web/package.json`, `web/package-lock.json`

**Estimated scope:** Small

### Task 203: R961 the `ignore` patterns match without a RegExp (finding 7)

**Description:** `doctor.ts` reads a pattern into tokens and matches by the two-pointer wildcard algorithm.

**Acceptance criteria:**
- [x] W952 passes, and every earlier matcher test passes unchanged. With the RegExp matcher W952 took 99.75 s.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run web-build`

**Dependencies:** Task 194

**Files likely touched:**
- `web/src/doctor.ts`, `web/src/doctor.test.ts`

**Estimated scope:** Small

### Task 204: R962 and R963 a broken datagram never ends the scan; at most 10 000 sightings per domain (findings 3, 10)

**Description:** `parse_spdp` catches `IndexError`. `listen` and `scan` keep at most `SIGHTINGS_MAX` sightings per
domain and count what they drop; `roslurk scan` prints the counts on standard error
([ADR-109](../../docs/decisions/ADR-109-bounded-claims-and-sightings.md)).

**Acceptance criteria:**
- [x] F960 and F961 pass; F130 to F144 and F401 to F408 pass unchanged. Before the fix the datagram of F960 raised `IndexError`.
- [x] The scan message does not change: F408 passes.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow` (the scan tests): 39 passed, 2026-11-30

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/spdp.py`, `src/roslurk/scan.py`, `src/roslurk/cli.py`, `tests/test_scan.py`

**Estimated scope:** Small

### Task 205: R964 the observer keeps at most 4096 claims (finding 9)

**Description:** `keep_claim` and `prune_claims` bound the `claims` dict; an alive participant's sample stays
([ADR-109](../../docs/decisions/ADR-109-bounded-claims-and-sightings.md)).

**Acceptance criteria:**
- [x] F962 passes; F611 passes unchanged. S8 runs with the slow suite at the end of the step.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`: 39 passed, 2026-11-30

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/dds_observer.py`, `tests/test_dds_parts.py`

**Estimated scope:** XS

### Task 206: R965 and R966 names print escaped; the command line's JSON is ASCII (findings 4, 15)

**Description:** `text.printable` escapes every printed text and every table cell; `messages.ascii_json` writes
every JSON document of the command line as `ensure_ascii=True` would
([ADR-107](../../docs/decisions/ADR-107-names-print-escaped.md)).

**Acceptance criteria:**
- [x] F963 and F964 pass; F114 and every older CLI test pass unchanged.
- [x] No golden fixture changes: none holds a non-ASCII byte, and `pixi run goldens` rewrote every fixture unchanged.

**Verification:**
- [x] Tests pass: `pixi run test`
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`: 39 passed, 2026-11-30

**Dependencies:** Task 194

**Files likely touched:**
- `src/roslurk/text.py`, `src/roslurk/messages.py`, `src/roslurk/cli.py`, `src/roslurk/server.py`,
  `tests/test_text.py`, `tests/test_cli.py`

**Estimated scope:** Small

### Task 207: The trust model in `SECURITY.md`, `CHANGELOG.md` and the README (step `input-checks`)

**Description:** `SECURITY.md` says plainly that `serve` has no login and should stay bound to loopback, and what the
checks of R951 to R958 refuse. `CHANGELOG.md` lists the checks under "Security" for 0.1.0.

**Acceptance criteria:**
- [x] F909 and F910 pass.
- [x] The README's `serve` line on `--host` names the warning and the SSH tunnel.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Tasks 195 to 206

**Files likely touched:**
- `SECURITY.md`, `CHANGELOG.md`, `README.md`

**Estimated scope:** Small

### Task 209: R921, R922 and R933 the `local` section; the snapshot moves to schema 2 (step `local-processes`)

**Description:** `model.Local` and `model.Program`, `Snapshot.local` with the default None, `SCHEMA` 2 and
`SNAPSHOT_READS` `{1, 2}`; `from_wire` reads both versions. The fixtures move to schema 2 with `pixi run goldens`.
The tests that pinned schema 1 (F15, F105, F801, W1, and F9's key list) take the new numbers. The page's reader
moves in the same commit (R933): the regenerated fixtures are schema 2, and the web tests read them.

**Acceptance criteria:**
- [x] F921 and F922 pass; F22 also walks `Local` and `Program`.
- [x] F15, F105 and F801 pass with the numbers of their new rows; F104 and F11 pass on the regenerated fixtures.
- [x] W933 passes; W1 passes with schema 3; the parity test F801 of `wire.ts` passes with `snapshot: [1, 2]`.
- [x] `--from` on a schema 1 file still works.

**Verification:**
- [x] Tests pass: `pixi run test` (293 passed), `pixi run web-test` (143 passed), `pixi run web-build` (exit 0)
- [x] Manual check: `git diff --stat tests/fixtures` names `snapshot_300.json` and `snapshot_small.json` only, one
  line each; `roslurk ls /demo` and `roslurk show /demo/talker` with `--from` the old schema 1 file print as before

**Dependencies:** Task 208

**Files likely touched:**
- `src/roslurk/model.py`, `tests/fixtures/snapshot_small.json`, `tests/fixtures/snapshot_300.json`,
  `tests/test_programs.py`, `tests/test_from_wire.py`, `tests/test_messages.py`, `tests/test_server.py`,
  `tests/test_wire_schema_doc.py`

**Estimated scope:** Small

### Task 210: R924 to R927 read a PID, keep the right program, cut it, and the fake's programs (step `local-processes`)

**Description:** `host.read_proc` and `host.processes_of`; `stale.ProcFacts`, `Processes.read` and
`Processes.local`, which `StaleLook` now calls; `programs.py` with `ascii_text`, `program_words`, `bounded`,
`program_of`, `LocalPrograms` and `with_local`; `FakeObserver` reads the scenario's `programs`, and
`scenario_inspect.json` holds three.

**Acceptance criteria:**
- [x] F924 to F927 pass; F810 passes unchanged.
- [x] No read raises: every `OSError` gives None or an empty value.

**Verification:**
- [x] Tests pass: `pixi run test` (297 passed)

**Dependencies:** Task 209

**Files likely touched:**
- `src/roslurk/host.py`, `src/roslurk/stale.py`, `src/roslurk/programs.py`, `src/roslurk/fake_observer.py`,
  `tests/fixtures/scenario_inspect.json`, `tests/test_programs.py`

**Estimated scope:** Medium

### Task 211: R923, R928 and R931 the feed, `cli.observe` and the hub stamp each snapshot (step `local-processes`)

**Description:** `SnapshotFeed(source, processes)`; `cli.observe` stamps its snapshot after the observer stopped;
each hub takes its processes once and gives them to its feed and its stale look.

**Acceptance criteria:**
- [x] F923, F928 and F931 pass; F604, F810 and every server test pass unchanged.
- [x] The edits of `cli.py` and `server.py` stay local: no line outside `observe`, `read_source` and `_Hub.__init__`
  changes, but one import line in each.

**Verification:**
- [x] Tests pass: `pixi run test` (300 passed)

**Dependencies:** Task 210

**Files likely touched:**
- `src/roslurk/feed.py`, `src/roslurk/cli.py`, `src/roslurk/server.py`, `tests/test_programs.py`

**Estimated scope:** Small

### Task 213: R932 the panel shows the program (step `local-processes`)

**Description:** `wire.ts` already holds `Local` and `Program` and reads schema 1 and 2 (Task 209); `facts.ts`
adds `exe` and `command` to each process with `commandText`; `InspectPanel.tsx` shows them; the settings text of
`panelProcess` names the executable. B932 is written in `web/e2e/inspect.spec.ts`.

**Acceptance criteria:**
- [x] W932 passes; W301 and W313 pass unchanged.
- [x] B932 is written. Not run: the browser tests belonged to another builder that day.
- [x] B932 passes in `pixi run e2e` on the merged branch (79 passed, 2026-11-30).
- [x] No card changes, so W14 and C204 stay as they are: only `facts.ts`, `InspectPanel.tsx` and one settings text
  change.

**Verification:**
- [x] Tests pass: `pixi run web-test` (144 passed), `pixi run web-build` (exit 0), `pixi run test` (302 passed)
- [x] Manual check: `pixi run roslurk serve --source fake:tests/fixtures/scenario_inspect.json --port 18793` (8793
  was held by another builder's browser-test server); in headless Chrome the talker's panel shows
  `executable /opt/ros/jazzy/lib/demo_nodes_cpp/talker` and no command, the listener's `executable
  /usr/bin/python3.12` and `command /usr/bin/python3 /opt/ros/jazzy/lib/demo_nodes_py/listener`, no panel shows
  `--ros-args`, and `/robot/viz` shows neither; the server was stopped afterwards

**Dependencies:** Task 211

**Files likely touched:**
- `web/src/wire.ts`, `web/src/facts.ts`, `web/src/InspectPanel.tsx`, `web/src/SettingsPanel.tsx`,
  `web/src/facts.test.ts`, `web/src/wire.test.ts`, `web/src/testFixtures.ts`, `web/e2e/inspect.spec.ts`

**Estimated scope:** Small
