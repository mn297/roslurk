# Done tasks: `networks`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `networks`: the systems list, reach groups, Discovery Server names

### Task 68: R401 reach groups (step `groups`)

**Description:** `tranches` returns one tranche per reach group of each domain, by the rule of SPEC-scan Networks.
F402 replaces F141: remove F141's test in the same commit, and mark its spec row removed.

**Acceptance criteria:**
- [x] F401 and F402 pass; each is written first and fails on today's `tranches`. (2026-11-22: both failed on the
  per-domain rule, then passed.)
- [x] F133 passes unchanged; F141's test is gone. F141 is listed under Exceptions in CONSTRAINTS.md, as the floor
  asks for a deleted test; that change goes in its own commit.

**Verification:**
- [x] Tests pass: `pixi run test` (121 passed, 2026-11-22)

**Dependencies:** Task 67

**Files likely touched:**
- `src/roslurk/scan.py`, `tests/test_scan.py`, `spec/SPEC-scan.md`

**Estimated scope:** Small

### Task 69: R402 port holders and R403 unread domains (step `groups`)

**Description:** `port_holders` maps each domain to the processes on its port pairs; `local_domains` becomes its
sorted keys. `scan` lists each probed domain with no tranche in `ScanResult.unread`.

**Acceptance criteria:**
- [x] F403 and F404 pass; each is written first and fails. (2026-11-22: F403 failed on the import, F404 on the
  missing `unread` key. The JSON key `unread` lands here, since F404 reads it; Task 72 adds `servers` and the text.)
- [x] F140, F143 and F144 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` (123 passed, 2026-11-22)

**Dependencies:** Task 68

**Files likely touched:**
- `src/roslurk/scan.py`, `tests/test_scan.py`, `tests/test_cli.py`

**Estimated scope:** Small

### Task 70: R404 Discovery servers (step `groups`)

**Description:** `discovery_servers(ss_text, environ)` finds `fast-discovery-` processes in the socket table and the
entries of `ROS_DISCOVERY_SERVER`; `scan` puts them in `ScanResult.servers`.

**Acceptance criteria:**
- [x] F405 passes; it is written first and fails (on the import of `Server`).

**Verification:**
- [x] Tests pass: `pixi run test` (124 passed, 2026-11-22)

**Dependencies:** Task 69

**Files likely touched:**
- `src/roslurk/scan.py`, `tests/test_scan.py`

**Estimated scope:** XS

### Task 71: R405 drops and `--drop-pid` (step `groups`)

**Description:** `scan` takes `drop_pids` and drops every multicast or probe sighting of those PIDs on this host. The
`scan` command takes `--drop-pid PID`, repeatable, hidden from `--help`.

**Acceptance criteria:**
- [x] F406 passes; it is written first and fails (`scan()` took no `drop_pids`).
- [x] `test_scan_drops_its_own_probe_participants` passes unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` (125 passed, 2026-11-22)

**Dependencies:** Task 68

**Files likely touched:**
- `src/roslurk/scan.py`, `src/roslurk/cli.py`, `tests/test_scan.py`, `tests/test_cli.py`

**Estimated scope:** XS

### Task 72: R406 text and JSON, R407 the scan fixture (step `groups`)

**Description:** `scan_text` prints the `unread:` and `discovery server:` lines; the scan message carries `unread`
and `servers`. `fixture_result()` and `python -m roslurk.scan --write-fixture PATH` write
`tests/fixtures/scan_networks.json`; the `goldens` task in `pixi.toml` runs it too.

**Acceptance criteria:**
- [x] F407 and F408 pass; each is written first and fails (on the import of `fixture_result`). F134 and F135 pass
  unchanged.
- [x] After `git add tests/fixtures`, `pixi run goldens` leaves `git diff --stat tests/fixtures` empty. (2026-11-22:
  checked without staging: the checksums of every `tests/fixtures/*.json` match before and after a second
  `pixi run goldens`, and `git diff --stat tests/fixtures` is empty.)
- [x] The fixture holds no real host name, user name or PID (hosts `fake-host` and `fake-robot`, pids 1001 to 1009).

**Verification:**
- [x] Tests pass: `pixi run test` (127 passed, 2026-11-22)

**Dependencies:** Tasks 69 to 71

**Files likely touched:**
- `src/roslurk/scan.py`, `src/roslurk/text.py`, `pixi.toml`, `tests/test_scan.py`, `tests/fixtures/scan_networks.json`

**Estimated scope:** Small

### Task 73: S401 and S402 on the bench (step `groups`)

**Description:** The bench gains a Cyclone node bound to `lo` with multicast off (as b2 binds it) and a Discovery
Server with two clients on port 11871. S401 checks two rows on domain 72; S402 the unread line and the two servers on
domain 73.

**Acceptance criteria:**
- [x] S401 and S402 pass; each is written first and fails on the code before Task 68 or Task 70. (2026-11-22: run
  against `git archive HEAD src` on `PYTHONPATH`, S401 got one row `dds:72:eno1,lo` and S402 found no `unread`
  key; on the new code both pass.)
- [x] Every older slow test passes as before (S6 fails often on `HEAD`; SPEC-snapshot, Open Questions). (2026-11-22:
  25 passed in 272 s, S6 included.)
- [x] After the run, `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0 and no
  `fast-discovery-` process is left (`pgrep -c fast-discovery` prints 0).

**Verification:**
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`

Rulings (also in SPEC-scan, Networks, and Q13 of SPEC-web): the bench starts `fast-discovery-server` itself, not
the `fastdds` wrapper script, so a stop reaches the server; S401's `lo` node takes b2's own config; both tests scan 3 s
after the nodes start.

**Dependencies:** Task 72

**Files likely touched:**
- `tests/slow/bench.py`, `tests/slow/test_scan.py`, `spec/SPEC-scan.md` (the measured lines)

**Estimated scope:** Medium

## Checkpoint: `networks` step `groups`

- [x] `pixi run test` and the slow tests of Task 73 pass; `roslurk scan` on the owner's machine still prints its rows.
  (2026-11-22: 127 fast and 25 slow passed. `roslurk scan --seconds 4 -v` on this machine, with no system up, printed
  the listening line and the not-checked line, as before. The bench runs printed the new rows and lines, SPEC-scan
  Networks.)
- [x] Every rule the builder applied is in Q13 of SPEC-web or under its task.

### Task 74: R408 and R409 the `start` and `refused` messages (step `hubs`)

**Description:** `messages.py` gains `Start`, `Interface`, `Refused`, `start_text` and `refused_text`.

**Acceptance criteria:**
- [x] F409 passes; it is written first and fails (on the import). F306 walks the three new types and passes.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 67

**Files likely touched:**
- `src/roslurk/messages.py`, `tests/test_messages.py`, `tests/test_wire_schema_doc.py`

**Estimated scope:** XS

### Task 75: R411 and R416 hubs and the opening steps (step `hubs`)

**Description:** The server keeps one hub per address key and opens each socket by the seven steps of SPEC-web
(Server for `networks`). `make_app` takes `start`, `opener`, `scanner`, `env` and `linger`; `make_app(observer)`
keeps working. `/ws?on=` and `/api/snapshot?on=` reach a hub. Refusals send `refused` and close with their codes.

**Acceptance criteria:**
- [x] F411 and F416 pass; each is written first and fails (`make_app` took no `start`).
- [x] F15 to F21 and F308 to F312 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 74

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** Medium

### Task 76: R412 busy and R413 linger (step `hubs`)

**Description:** A second address on an open hub's domain gets `busy`. A hub other than the start hub stops `linger`
s after its last socket closes; a socket in that time cancels the stop.

**Acceptance criteria:**
- [x] F412 and F413 pass; each is written first and fails (F412 got a second hub, F413 `make_app` took no
  `linger`).

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 75

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** Small

### Task 77: R414 caps across hubs (step `hubs`)

**Description:** Each hub's round admits with the `serve` caps minus the other hubs' last use; `rates` counts
`subscribed` and `used` over every hub.

**Acceptance criteria:**
- [x] F414 passes; it is written first and fails (B's topic counted). F309 passes unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` (133 passed, 2026-11-22)

**Dependencies:** Task 75

**Files likely touched:**
- `src/roslurk/server.py`, `src/roslurk/budget.py` if a helper fits there, `tests/test_server.py`

**Estimated scope:** Small

### Task 78: R410 and R415 `/api/start`, `/api/scan`, `/api/env` (step `hubs`)

**Description:** The three routes answer as SPEC-web says. The `dds` scanner runs `scan_command` as a child process;
concurrent requests share one run; a failed or late child gives 502.

**Acceptance criteria:**
- [x] F410, F415 and F417 pass; each is written first and fails (no route; `make_app` took no `scanner` or
  `env`). `test_child_scanner_answers_only_a_scan_message` covers the child's three failures; it came after the code,
  and a broken exit-code check made it fail.

**Verification:**
- [x] Tests pass: `pixi run test` (137 passed, 2026-11-22)

**Dependencies:** Tasks 71, 75

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** Medium

### Task 79: R424 to R426 the `serve` modes, options and env text (step `hubs`)

**Description:** `serve` builds the start hub, `start`, opener and scanner of its mode, takes `--scan-seconds` and
`--scan-file`, defaults to port 8767 and prints its label. `env_text` and `scan_command` live in `cli.py`; `env`
prints `env_text`.

**Acceptance criteria:**
- [x] F418 and F419 pass; each is written first and fails (no `label`; no `env_text`). F21 expects 8767 and passes.
- [x] F142 and F314 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` (139 passed, 2026-11-22)
- [x] Manual check: `pixi run roslurk serve --port 8767` prints `roslurk: systems list, http://127.0.0.1:8767`, and
  `curl -s http://127.0.0.1:8767/api/start` prints a `start` message with `address` null (2026-11-22: both as
  written; `shell` `dds:0`, 16 interfaces with `eno1` and `wlan0` physical, `scan` true, `scan_seconds` 10.0;
  `/api/snapshot` with no `on` gives 404)

**Dependencies:** Task 78

**Files likely touched:**
- `src/roslurk/cli.py`, `tests/test_cli.py`, `tests/test_server.py`

**Estimated scope:** Small

### Task 80: S403, C401 and C402 end to end (step `hubs`)

**Description:** S403 drives `serve` with no `--on` on the bench with two WebSocket clients, `/api/scan` and
`/api/env`. C401 times a scan; C402 the time to the first full snapshot.

**Acceptance criteria:**
- [x] S403 passes; C401 and C402 are printed and written into SPEC-web's measurements (C401 10.2 s, C402 3104 ms,
  2026-11-22). S403 prints C401 and C402 inside its own test, as S304 prints C303.
- [x] No bench process is left.

**Verification:**
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow -k "s403 or c401 or c402 or s7 or s304"` (3 passed)

**Dependencies:** Task 79

**Files likely touched:**
- `tests/slow/test_end_to_end.py`, `spec/SPEC-web.md`

**Estimated scope:** Small

## Checkpoint: `networks` step `hubs`

### Task 81: W401 to W405 the systems view model (step `systems-list`)

**Description:** `web/src/systems.ts` holds the guards and the pure functions of Systems list: `isStart`, `isScan`,
`isRefused`, `systemRows`, `scanSentence`, `unreadLines`, `serverLines`, `formAddress`, `startPicks`, `withAddress`.
`connect` gains `more.onRefused` and stops reconnecting after a refusal other than `busy`.

**Acceptance criteria:**
- [x] W401 to W405 pass; each is written first and fails (no `systems.ts`). W16 and W17 pass unchanged.
  `withSettings(query, settings)` joins the list in `systems.ts`: W405's rewrite needs it, and `settings.ts` is
  Task 82's file (Q13).

**Verification:**
- [x] Tests pass: `pixi run web-test` (109 passed, 2026-11-22)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 72 (the fixture); it may run beside Tasks 74 to 80

**Files likely touched:**
- `web/src/systems.ts`, `systems.test.ts`, `connection.ts`, `connection.test.ts`, `testFixtures.ts`

**Estimated scope:** Small

### Task 82: R417 and R421 to R423 the load rule, the header, the notice (step `systems-list`)

**Description:** The page reads `/api/start`, then shows the graph or the list by the load table. The header shows the
address and a `Systems` link. A `refused` message shows the notice. `on` and `systems` survive a settings change.

**Acceptance criteria:**
- [x] B405 passes; it is written first and fails. Every older browser test passes. (2026-11-22: B401 to B405 were
  written together and all five failed on the old page. B405 needs the list's shell row, so `SystemsList.tsx` of
  Task 83 landed with this task. The header's address and `Systems` link live in `StatusBar.tsx`, a file this task
  does not list: the header bar is drawn there. `settings.ts` did not change: `withSettings` in `systems.ts` keeps
  `on` and `systems`.)

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e` (109 and 59 passed, 2026-11-22)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Tasks 79, 81

**Files likely touched:**
- `web/src/App.tsx`, `settings.ts`, `styles.css`, `web/e2e/systems.spec.ts`

**Estimated scope:** Medium

### Task 83: R418 to R420 the systems list and the fourth fake server (step `systems-list`)

**Description:** `SystemsList.tsx` draws the scan block, the table with the shell row and the details, the lines and
the address form with the env block, `Copy` and `Open`. Playwright gains the fake server on port 8796.

**Acceptance criteria:**
- [x] B401 to B404 pass; each is written first and fails (no list, no form, no notice on the old page).
- [x] Every older browser test passes; W14 and C204 stay under 10% (3.0% and 2.7%).

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e` (109 and 59 passed, 2026-11-22)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 82

**Files likely touched:**
- `web/src/SystemsList.tsx`, `App.tsx`, `styles.css`, `web/playwright.config.ts`, `web/e2e/servers.ts`,
  `web/e2e/systems.spec.ts`

**Estimated scope:** Medium

### Task 84: Screenshots, the README and the spec's record (step `systems-list`)

**Description:** B406 takes three screenshots into `docs/shots/networks/`; the builder looks at each. The README
shows `roslurk serve` opening the systems list, the `unread:` and `discovery server:` lines, and the port 8767. The
spec rows get their status and the measured numbers.

**Acceptance criteria:**
- [x] B406 passes and the three PNG files are looked at (2026-11-22). The look found one fault, fixed before the box:
  after a refusal other than `busy` the header said `retrying every 2 s`; it now says `refused by the server`.
- [x] F150 passes; the README names the systems list and drops `--port 8767` from the demos only if ADR-063 is
  accepted. (ADR-063 is still proposed, so the demos keep `--port 8767`; the README states the built default, 8767.)
- [x] The Status cells of R401 to R426 say built and passing, with the test ids and the date.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run web-test`, `pixi run e2e` (139, 109 and 60 passed, 2026-11-22)
- [x] Build succeeds: `pixi run web-build`

**Dependencies:** Task 83

**Files likely touched:**
- `web/e2e/systems.spec.ts`, `docs/shots/networks/`, `README.md`, `spec/`

**Estimated scope:** Small

### Task 86: The systems list as a left panel; both side panels resizable (step `systems-list`)

**Description:** The owner asked on 2026-11-22, after Task 84: "change scanner to be left side panel now; both left
right resizable" ([ADR-064](../../docs/decisions/ADR-064-systems-list-left-panel.md)). The systems list becomes the
page's left panel beside the graph; a row click or `Open` switches the graph in place (R427); the left panel and the
right side column get drag handles (R428). R417, R418, R420 to R423 change their text; the spec rows changed first.

**Acceptance criteria:**
- [x] W406 and the changed W405 pass; each is written first and fails (no `panels.ts`; `withAddress` dropped
  `systems`).
- [x] B407, B408 and the changed B401 to B405 pass; each is written first and fails (all eight failed on the old
  page). Every older browser test passes; W14 and C204 stay under 10% (3.0% and 2.7%).
- [x] B406 retakes the three screenshots, and the builder looks at each. The look found two faults, both fixed: the
  open process list pushed Vendors and Found by out of the panel, and the new page class `roslurk-frame` clashed with
  the canvas frames' class (renamed `roslurk-page`).
- [x] The README and Q13 say what changed.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`, `pixi run test` (110, 62 and 140 passed, 2026-11-22)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 84

**Files likely touched:**
- `web/src/App.tsx`, `SystemsList.tsx`, `StatusBar.tsx`, `systems.ts`, `systems.test.ts`, `panels.ts`,
  `panels.test.ts`, `ResizeHandle.tsx`, `styles.css`, `web/e2e/systems.spec.ts`, `docs/shots/networks/`,
  `README.md`, `spec/SPEC-web.md`, `docs/decisions/`

**Estimated scope:** Medium

### Task 87: R429 and R430 the header picker; a row click keeps the panel (step `systems-list`)

**Description:** The owner asked on 2026-11-23: "need main panel top bar able to pick which tranche we in; we can
pick any while scan run; and click on tranche choice in systems panel should not hide it", then "in top bar mid view
can either enter manually or drop down, top choices are what systems scan see". The header's address becomes a
combobox (R429) whose list holds the scan's rows first; it takes a typed address and works while a scan runs. The
page holds the scan (`useScan`), so the picker and the list share it. A row click or `Open` writes `systems=1`, so
the list stays shown (R430). R418, R419, R421, R423 and R427 change their text; the spec rows changed first.

**Acceptance criteria:**
- [x] W407 passes; it is written first and fails (no `pickerOptions`).
- [x] B409, B410 and B411 pass; each is written first and fails on today's page (all three failed on the old
  page). Every older browser test passes unchanged; W14 and C204 stay under 10% (3.0% and 2.7%). A first build put a
  text field in the header; B7 and B9 failed, since a field's value is not the header's text, and both are "Ask
  first". The picker became a button with a pop-up (Q13), and B7 and B9 pass unchanged.
- [x] B406 retakes the screenshots, and the builder looks at the header in each; the pop-up was also looked at in
  both schemes.
- [x] The README and Q13 say what changed.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`, `pixi run test` (111, 65 and 141 passed, 2026-11-23)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 86

**Files likely touched:**
- `web/src/App.tsx`, `AddressPicker.tsx`, `StatusBar.tsx`, `SystemsList.tsx`, `systems.ts`, `systems.test.ts`,
  `styles.css`, `web/e2e/systems.spec.ts`, `docs/shots/networks/`, `README.md`, `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 89: R333 the type tree in a topic's panel (step `messages`, owner's ask)

**Description:** The owner asked on 2026-11-23: "need also topic type description in inspect panel like tree
breakdown of all subtypes down to primitives". A topic's panel ends with the block `definition`: the type, where its
definition came from and its check, then every field as a line, each nested type a fold, down to the primitives. A new
setting `panelType` turns it on and off. It reads the definition the message block picks, and shows before the first
message, so a topic that no tap reads still shows its type.

**Acceptance criteria:**
- [x] W316 passes; it is written first and fails (no `typeTree.ts`).
- [x] B310 passes; it is written first and fails (no `definition` block).
- [x] W201, W311, W224, W312 and B203 name `panelType` (48 fields); every older test passes; W14 and C204 stay under
  10% (3.0% and 2.7%). The first build gave the new block the same React key as the message block, and B307 found two
  message blocks after a switch of topic; the block's key is now `type:<topic>`.
- [x] The builder looks at the block on `/joint_states` (B307's `topic-panel-dark.png`).

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e` (113 and 66 passed, 2026-11-23)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 60 (the message block)

**Files likely touched:**
- `web/src/typeTree.ts`, `typeTree.test.ts`, `InspectPanel.tsx`, `settings.ts`, `settings.test.ts`,
  `cards.test.ts`, `SettingsPanel.tsx`, `styles.css`, `web/e2e/inspect.spec.ts`, `spec/SPEC-web.md`

**Estimated scope:** Small

### Task 91: R431 a fresh page opens the shell's address (step `systems-list`, ADR-066)

**Description:** The owner asked on 2026-11-23: "when open page fresh it should start mid view at dds:0 to avoid the
waiting page". A page with no `on`, on a `serve` that opens on the systems list, rewrites its URL in place to
`on=<shell>&systems=1` and shows the shell's graph beside the list. The text `Pick a system: ...` goes. The builder
chose the shell's address over a fixed `dds:0`: it is `dds:0` when `ROS_DOMAIN_ID` is unset
([ADR-066](../../docs/decisions/ADR-066-open-on-the-shell-address.md)).

**Acceptance criteria:**
- [x] B412 and the changed B409 pass; each is written first and fails on the old page (both failed).
- [x] Every older browser test passes.
- [x] README and SPEC-cli say what a fresh page shows.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`, `pixi run test` (113, 67 and 141 passed, 2026-11-23)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 87

**Files likely touched:**
- `web/src/App.tsx`, `web/e2e/systems.spec.ts`, `spec/SPEC-web.md`, `spec/SPEC-cli.md`, `README.md`,
  `docs/decisions/`

**Estimated scope:** XS

### Task 92: R432 to R434 a hub that no page uses gives its domain away (step `systems-list`, fix, ADR-067)

**Description:** On 2026-11-23 the owner ran `serve --on 0` and clicked the `dds:0:eno1` row (9 processes). The page
showed `domain 0 is open as dds:0 in another page; waiting for it to close`, an empty graph, and
`disconnected, retrying every 2 s`. No page used `dds:0`: the start hub held domain 0 with no socket and never
closes. The owner: "it should change immediately". A hub with no socket now gives its domain to the address a page
names (R432). A `busy` socket waits 1 s for the holder's last socket, which covers the page's own switch (R433).
While it waits on `busy`, the page's status bar says `waiting`, not `disconnected` (R434).

**Acceptance criteria:**
- [x] F420, F421, W408, S404 and B413 pass; each is written first and fails on the old code (F420 and F421 got
  `refused`, W408 and W404 the old states, S404 a `refused` frame, B413 no cards within 1.5 s).
- [x] F412, F413, S403, W404 and B404 still pass.
- [x] On the owner's machine, `serve --on 0` on another port answers `/ws?on=dds:0:eno1` with a snapshot (the
  live domain 0 graph 258 ms after the open; then `/ws` and `dds:0:eno1` again, each about 257 ms).

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run web-test`, `pixi run e2e`, `pixi run -e bench test-slow` (149, 114, 68
  and 30 passed, 2026-11-23; no bench process left)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 91

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`, `tests/slow/test_end_to_end.py`, `web/src/connection.ts`,
  `web/src/StatusBar.tsx`, `web/src/connection.test.ts`, `web/e2e/systems.spec.ts`, `spec/SPEC-web.md`,
  `docs/decisions/`

**Estimated scope:** S
