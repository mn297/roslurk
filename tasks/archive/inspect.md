# Done tasks: `inspect`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `inspect`: panel, live messages, rates

### Task 45: R329 the nine panel fields (step `panel`)

**Description:** `settings.ts` gains `panel`, `panelWidth`, `panelProcess`, `panelQos`, `panelServices`,
`panelRate`, `panelMessage`, `msgView` and `arrayCap` after `minimapSize`. The settings panel lists them in a last
group, `Inspect`. None is in `VIEW_FIELDS`. `showRate` and `tableRate` come in Task 62.

Built 2026-11-22. Ruling (Q12): `panelRate`, `panelMessage`, `msgView` and `arrayCap` draw nothing before step
`messages`, so the settings panel lists them disabled and marked `(not built yet)`, as it lists `pills` and `pairs`.
Cost if wrong: look only, one list in `SettingsPanel.tsx`.

**Acceptance criteria:**
- [x] W311 (its step `panel` half) passes; it is written first and fails because the fields do not exist.
- [x] W201 lists 43 fields; W224 passes with the nine outside `VIEW_FIELDS`; B203 counts 43 fields.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 44

**Files likely touched:**
- `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx`, `cards.test.ts`, `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 46: R318 and R319 `nodeFacts` and `topicFacts` (step `panel`)

**Description:** `facts.ts`, pure, turns the snapshot and the settings into what the node, process, box and topic
panels list, each part behind its setting.

Built 2026-11-22. `facts.ts` holds `nodeFacts`, `topicFacts` and `panelFacts`; `cards.ts` exports `cardTitle`,
`processName` and `processLine`, so the panel names a card as the card does. `topicFacts` takes the view as a fourth
argument: the link state comes from the view's entry, so the panel and the cards agree (spec updated first). Rulings
(Q12, each with its cost): a node's services follow the hidden-name rule of `infra`; QoS values that disagree are
joined by `, `; an endpoint of a node the cards hide is left out of the topic panel; a row is a topic when the view's
entry of that name ends on the row's card, else an action.

**Acceptance criteria:**
- [x] W301 and W302 pass; each is written first and fails. W313 (new, R317) checks `panelFacts` for the other
  selections: process card, process and namespace boxes, action row and line, pair line, link id, topic row.

**Verification:**
- [x] Tests pass: `pixi run web-test`

**Dependencies:** Task 45

**Files likely touched:**
- `web/src/facts.ts`, `web/src/facts.test.ts`

**Estimated scope:** Small

### Task 47: R317 the panel on the page (step `panel`)

**Description:** `InspectPanel.tsx` shows the selection's panel at the top of the side column, at the width of
`panelWidth`, with a close button. A topic entry in a node panel selects its link id. The page sends nothing new.
This task also creates the fixture `scenario_inspect.json`, with its `taps` section, and the nine spike samples
(SPEC-snapshot, Scenario taps), and adds the third fake server on port 8797. Today's loader reads `frames` and
`loop_seconds` only, so the `taps` section waits for Task 51 without harm.

Built 2026-11-22: 90 web tests, 45 browser tests, 101 Python tests. The nine samples match the branch
`spike/inspect` byte for byte; the three hashes of `scenario_inspect.json` match the bench install's `.json` files.
B301 also checks that the panel runs no layout (R330) and that a topic entry opens the topic panel (spec row updated
first). Rulings (Q12): the side column takes `panelWidth` while the panel shows, else 260 px; the panel's words.
Cost if wrong: look only.

**Acceptance criteria:**
- [x] B301 passes on port 8797.
- [x] Every older browser test passes beside the third server; F10 and F11 pass with the old fixtures unchanged.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`

**Dependencies:** Task 46

**Files likely touched:**
- `web/src/InspectPanel.tsx`, `App.tsx`, `styles.css`, `web/e2e/inspect.spec.ts`, `web/playwright.config.ts`,
  `web/e2e/servers.ts`, `tests/fixtures/scenario_inspect.json`, `tests/fixtures/samples/`

**Estimated scope:** Medium

### Task 65: R331 the linked panel (step `panel`)

**Description:** The owner asked on 2026-11-22, after Task 47, that the panel and the canvas light each other. Each
panel entry that names an element on the canvas selects it on a click and lights it under the pointer (while `hover`
is on). A new setting, `panelLit`, lights a panel entry while the element under the pointer lights its id, so it is
one tick to keep or drop. W201 and B203 then name 44 fields after step `panel` and 46 after step `rates`.

Built 2026-11-22: 92 web tests, 46 browser tests. B308 failed first against the page built before the change. Each
entry carries `data-select`; B301 reads it in place of `data-link`. W301, W302 and W313 now also check the id each
entry selects. A click on an entry clears the hover first, because the panel redraws under the pointer and the
button may leave with no `mouseleave`.

**Acceptance criteria:**
- [x] W314 passes; it is written first and fails. W201, W311 and W224 name `panelLit`; B203 counts 44 fields.
- [x] B308 passes on port 8797; B301 passes.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 47

**Files likely touched:**
- `web/src/facts.ts`, `facts.test.ts`, `lights.ts`, `InspectPanel.tsx`, `App.tsx`, `settings.ts`, `settings.test.ts`,
  `SettingsPanel.tsx`, `cards.test.ts`, `styles.css`, `web/e2e/inspect.spec.ts`, `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 66: R332 the selected card in its own colour

**Description:** The owner asked on 2026-11-22, after step `rates`: "highlight same color around outline of selected
node when selected". A new setting, `selectColour` (after `hover`, group `Finding`), outlines the selected card or box
in its own colour (`--tint`, the colour of its left stripe) with a 3 px halo of that colour at 35%; the lit neighbours
keep the `--accent` outline. It is one tick to keep or drop, outside `VIEW_FIELDS`, so it runs no layout.

Built 2026-11-22: 104 web tests, 54 browser tests. W315, W201 (47 fields), W224, B203 and B309 were written first and
failed: B309 read the talker's outline as the accent `rgb(47, 111, 237)`, not its own `rgb(27, 175, 122)`. Looked at
in light and dark on the inspect fixture. Ruling: "same color" is read as the card's own colour, not the yellow of a
lit row. Cost if wrong: one CSS rule.

**Acceptance criteria:**
- [x] W315 passes; W201 lists and B203 counts 47 fields; W224 names `selectColour`. Each is written first and fails.
- [x] B309 passes on port 8797; every older browser test passes.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 63

**Files likely touched:**
- `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx`, `App.tsx`, `styles.css`, `cards.test.ts`,
  `web/e2e/cards.spec.ts`, `web/e2e/inspect.spec.ts`, `spec/SPEC-web.md`

**Estimated scope:** XS

### Task 48: The owner commits the CONSTRAINTS.md change alone (step `floor`)

**Description:** The floor of CONSTRAINTS.md allows the named-topic subscription (ADR-052), and two rows name S301,
S304, F309 and F310. The change goes in its own commit, before any code that subscribes.

**Acceptance criteria:**
- [x] (owner) One commit holds CONSTRAINTS.md and nothing else: `c6d2c71`, made on the owner's word, 2026-11-22.

**Verification:**
- [x] `git show --stat HEAD` lists `CONSTRAINTS.md` only

**Dependencies:** Task 44

**Files likely touched:**
- `CONSTRAINTS.md`

**Estimated scope:** XS

### Task 49: R303 `RateCounter` and R304 `type_hash` (step `taps`)

**Description:** `rates.py`, standard library only, counts a topic's rate and bytes over 5 s.
`dds_observer.type_hash` reads the RIHS01 hash out of USER_DATA.

Built 2026-11-22: 103 fast tests. Both failed first at import. Rulings, each with its cost if wrong:
`RateCounter.state` returns a small `Rate(hz, bytes_per_s, mean_size)`, which `TapState` copies (cost: none,
internal). F301's "five takes of 0.2 s" is read as the first sample taken alone at 0 s and the other 50 in five takes
0.2 s apart; a first take at 0.2 s would give 62.5 Hz, not 50 (cost: one test line).

**Acceptance criteria:**
- [x] F301 and F302 pass; each is written first and fails.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 48

**Files likely touched:**
- `src/roslurk/rates.py`, `src/roslurk/dds_observer.py`, `tests/test_taps.py`

**Estimated scope:** Small

### Task 50: R301 and R302 taps on the DDS observer (step `taps`)

**Description:** `observer.py` gains `TapState`, `TapReport` and `TopicTaps`. `DdsObserver` gains `set_taps` and
`tap_report`, with the `dds-taps` thread, the raw reader type per DDS type name, and the matched writers' hashes. The
bench gains `pub` for `ros2 topic pub`.

Built 2026-11-22. The full slow suite: 20 passed in 216 s, `pgrep` 0, no `ros2 topic pub` and no writer left. S302:
`/joint_states` 49.97 Hz, 120 B; `/chatter` 1.00 Hz; both hashes as the spike read them. C302: 2.4% and 2.2% of one
core (first run), 2.6% and 1.5% (full run), without and with a tap. `get_matched_publications` and
`get_matched_publication_data` work on `cyclonedds` 11.1.0, so the fallback is not used. `LARGE_TYPES` lives in
`observer.py`, beside the protocol, so `dds_observer.py` and `budget.py` share one list.

A file outside the list: `tests/slow/writers.py`, a plain Cyclone writer process. S303 needs a writer that announces
its XTypes type, and C301 (Task 57) one with the tap's own layout; a writer in the test process would match the tap
inside one Cyclone domain, not over the wire. `Bench.writer` starts it and stops it like every bench process. Ruling:
S301 holds the tap until both "during" commands return (about 10 s), not a fixed 6 s (SPEC-observer, builder's
rules; cost: none).

**Acceptance criteria:**
- [x] S301, S302 and S303 pass on the bench, beside every older slow test; C302 is printed.
- [x] S1 passes with its code unchanged.
- [x] If `get_matched_publication_data` fails on `cyclonedds` 11.1.0, the fallback of SPEC-observer's builder's rules
  is used, and the change is written under this task. (It did not fail.)

**Verification:**
- [x] Tests pass: `pixi run test`; `env -u CYCLONEDDS_URI pixi run -e bench test-slow`
- [x] No bench process is left: `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0, and
  no `ros2 topic pub` remains

**Dependencies:** Task 49

**Files likely touched:**
- `src/roslurk/observer.py`, `src/roslurk/dds_observer.py`, `tests/slow/bench.py`, `tests/slow/test_taps.py`

**Estimated scope:** Medium

### Task 51: R309 scenario taps and R305 fake taps (step `taps`)

**Description:** `scenario.taps` reads a scenario's `taps` section, from the fixture Task 47 created.
`FakeObserver` gains `set_taps` and `tap_report` on its own clock.

Built 2026-11-22: 105 fast tests. F307 failed first at import, F303 on the missing `set_taps`. Ruling (SPEC-observer,
builder's rules; spec updated first): a script with `matched` 0 reports no sample and no rate, as a real tap that
matched no writer; read literally, R305 would count `/typed` at 10 Hz, and B304 and B306 could not read `no match`.
Cost if wrong: one condition in `fake_observer.py`. F303 also checks that an unscripted topic stays at `received` 0
as the clock runs; a first build got that wrong and the check caught it.

**Acceptance criteria:**
- [x] F303 and F307 pass; each is written first and fails.
- [x] F10, F11 and every web test pass; `git diff --stat tests/fixtures` lists no change.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run web-test`

**Dependencies:** Task 49

**Files likely touched:**
- `src/roslurk/scenario.py`, `src/roslurk/fake_observer.py`, `tests/test_scenario.py`, `tests/test_fake_observer.py`

**Estimated scope:** Small

### Task 52: R306 to R308 the inspect messages (step `wire`)

**Description:** `messages.py` holds the two page messages, `read_page_message`, the three server messages and their
writers. F306 checks that SPEC-snapshot names every field.

Built 2026-11-22. All three failed first at import. `rates_text` rounds `hz` to 0.1 and the byte rates to 1 as it
writes, so the server cannot send another form. `Definitions.texts` is a sorted tuple of pairs (the module keeps
tuples, never lists or dicts) and goes out as an object. `read_page_message` also returns None for the
`RecursionError` of a deeply nested text, which F304 checks with 100 000 `[`.

**Acceptance criteria:**
- [x] F304, F305 and F306 pass; each is written first and fails.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 51

**Files likely touched:**
- `src/roslurk/messages.py`, `tests/test_messages.py`, `tests/test_wire_schema_doc.py`

**Estimated scope:** Small

### Task 53: R311 `admit`, the budget (step `wire`)

**Description:** `budget.py`, pure: the nine rules of Design (Server for `inspect`) in SPEC-web.

Built 2026-11-22: 113 fast tests; F309 is five tests and failed first at import. Ruling (Q12): asked topics take reader
slots first, and a tap no page asks for keeps its slot for its 5 s only while slots are left. Had a lingering tap
come first, a quick pan across 300 topics would mark the new window `over_budget` for as long as it stays in view
(rule 6). Cost if wrong: one loop order in `admit`. `admit` takes `now` from the tap report's `at`, the observer's own
clock, so the fake clock and the taps' `opened_at` agree.

**Acceptance criteria:**
- [x] F309 passes; it is written first and fails.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 52

**Files likely touched:**
- `src/roslurk/budget.py`, `tests/test_budget.py`

**Estimated scope:** Medium

### Task 54: R315 `find_definitions` (step `wire`)

**Description:** `definitions.py` finds a type and its nested types in the `--msgs` folders, then in
`AMENT_PREFIX_PATH`.

Built 2026-11-22. F313 (two tests) failed first at import. Checked beyond F313: for each of the 203 types of the bench
install, `find_definitions` found exactly the nested types its `.json` lists, 0 differ. The largest `.msg` there is
6351 bytes, under the 64 KiB cut.

**Acceptance criteria:**
- [x] F313 passes; it is written first and fails.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 52

**Files likely touched:**
- `src/roslurk/definitions.py`, `tests/test_definitions.py`

**Estimated scope:** Small

### Task 55: R19, R310 and R312 to R314 the server (step `wire`)

**Description:** The server keeps each socket's requests, runs `admit` once per second and on each change, calls
`set_taps`, and sends `rates`, `definitions` and `sample` frames. `ManualObserver` gains taps.

Built 2026-11-22: 119 fast tests; the four new tests failed first with no `rates` frame. Rulings (Q12), each with its
cost if wrong:
- A socket gets `rates` only after it sent one valid `inspect` or `watch`. Sent to every socket, a `rates` frame would
  break F16 to F18, which read each frame as a snapshot, and an older page would get frames it cannot read. Cost: one
  condition in `server.py`.
- The `sample` header's `type_hash` is the first of the tap's hashes in sort order. `TapState.type_hashes` holds each
  hash once, so "the hash most writers announce" cannot be counted. Cost: a tie-break for writers of mixed distros;
  one more field in `TapState`.
- A page whose last sample is still being sent skips the next one, so a slow socket never queues images. Cost: a slow
  page sees fewer than 10 samples per second.
- `definitions` go out at the inspect, and again at the next round when the selected topic's type was not in the
  snapshot yet. Cost: none.

**Acceptance criteria:**
- [x] F308 and F310 to F312 pass; each is written first and fails.
- [x] F15 to F21 pass unchanged, F19 included.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Tasks 53, 54

**Files likely touched:**
- `src/roslurk/server.py`, `tests/test_server.py`

**Estimated scope:** Medium

### Task 56: R316 the `serve` options (step `wire`)

**Description:** `serve` takes `--rate-msgs`, `--rate-bytes`, `--msgs` and `--no-subscribe` and hands them to the
server.

Built 2026-11-22: 120 fast tests. F314 failed first on the missing `rate_msgs`. A negative cap exits with code 2 and
names the option, through `argparse`.

**Acceptance criteria:**
- [x] F314 passes; it is written first and fails. F21 passes unchanged.

**Verification:**
- [x] Tests pass: `pixi run test`

**Dependencies:** Task 55

**Files likely touched:**
- `src/roslurk/cli.py`, `tests/test_cli.py`

**Estimated scope:** XS

### Task 57: S304, C301 and C303 end to end, and the third fake server (step `wire`)

**Description:** S304 drives `serve --on 71` with a WebSocket client on the bench. C301 measures `serve`'s CPU at the
cap; C303 the time to the first sample. The fake server on port 8797 gains `--rate-msgs 100`.

Built 2026-11-22. S304 passed: 10 `/chatter` samples in 10 s, `/joint_states` counting at 50.0 Hz, `ros2 node list`
unchanged, 2 subscriptions while the page names `/chatter` and 1 after. C303: 733 ms to the first sample (the talker
sends once per second). C301: `serve` took 8.0% of one core with 49 of 50 topics counting, 4905 msg/s and 352 kB/s
in the budget; the 50th topic does not fit the 5000 msg/s cap once its 100 Hz is measured. `pixi run e2e`: 46 passed
with the cap on port 8797.

Spec gap: S304's bench named the talker and the `ros2 topic pub` only, yet expected "subscription count 1" after the
page lets go; with no listener it would be 0. The bench adds the Cyclone listener, as S7 has, and S304 also checks
2 subscriptions and no new node while the page names the topic (the CONSTRAINTS.md row). Cost if wrong: none.

Found by the browser run: with a SIGINT to the process group (Playwright's stop, which reaches `pixi` and `roslurk`
both), `serve` ended with `RuntimeError: Event loop stopped before Future completed` in 1 of 3 runs; `HEAD` did not
(0 of 3). The cause: the rates and sample loops were cancelled but not awaited, so aiohttp ran the loop once more,
where the second SIGINT landed. The cleanup hook now awaits them: 0 of 6 runs fail, and the second e2e log holds no
traceback.

The full slow suite after this task: 21 passed, 1 failed in 255 s (S304 49.9 Hz, C303 632 ms, C301 7.0%); no bench
process left. The failure is S6, an older test (`skeleton`): it stops at the first graph that names the action, and
that graph may still lack the server's node claim (`servers=()`) or the feedback topic's type (`types=()`). It fails
the same way on `HEAD`'s code, with no tap code in it: 4 of 5 runs in a worktree on 2026-11-22. Not changed: an
older test, for the owner. Proposed: S6 waits for a graph with the name, one server and a type, then asserts as now.

The final full slow suite, at the end of step `rates`: 23 passed in 254 s, S6 among them; `pgrep` 0, no
`ros2 topic pub` and no writer left (S304 50.0 Hz, C303 621 ms, C301 7.5%). S6 passing once does not clear it: it
stays an owner call.

**Acceptance criteria:**
- [x] S304 passes beside every older slow test; C301 and C303 are printed and written into SPEC-web's measurements.
  (The final full run passed all 23; S6 fails often, as on `HEAD`.)
- [x] Every browser test passes, B301 included, with the cap on port 8797.

**Verification:**
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`; `pixi run e2e`
- [x] No bench process is left (Task 50's check)

**Dependencies:** Tasks 50, 56

**Files likely touched:**
- `tests/slow/test_end_to_end.py`, `web/playwright.config.ts`, `web/e2e/servers.ts`, `web/e2e/inspect.spec.ts`

**Estimated scope:** Medium

### Task 58: R320 the page's messages and the connection (step `messages`)

**Description:** `messages.ts` holds the message types and guards. `connect` gains `more` and `send`, with
`binaryType` `arraybuffer`. The page sends `inspect` and `watch` (an empty `watch` until Task 61).

Built 2026-11-22. W303 and W304 failed first at import. `PageRequests` in `messages.ts` holds what the page asks
for: `ask` sends `inspect` at once on a change, `watch` sends 500 ms after the last call when the list changed, and
`resend` sends both on each open. The page's first open therefore sends `inspect null` and `watch []`, so every page
gets `rates` and its status bar can show what roslurk subscribes to. The two frame helpers of the tests live in
`testFixtures.ts` (not in the list; a test file that imports another test file runs that file's tests twice).

**Acceptance criteria:**
- [x] W303 and W304 pass; each is written first and fails. W16 and W17 pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run web-test`

**Dependencies:** Task 57

**Files likely touched:**
- `web/src/messages.ts`, `messages.test.ts`, `connection.ts`, `connection.test.ts`, `App.tsx`

**Estimated scope:** Small

### Task 59: R322 to R324 decode, type hash, definition pick (step `messages`)

**Description:** The three `@foxglove` packages join `web/package.json`, pinned exact. `decode.ts` builds definitions
from the server's texts or the lazily loaded bundle, computes RIHS01 and picks the definition. A bench task,
`type-hashes`, writes `tests/fixtures/type_hashes.json` from the install's `.json` files.

Found in step `panel`: the three `chatter` samples hold `Hello World: 4`, `5` and `6`, not 6, 7 and 8 as the spike's
RESULT.md says. W306's row now names the files' values.

Built 2026-11-22. W306 to W308 failed first at import; S305 failed first with no fixture, then passed with 203 types.
Before the TypeScript, the RIHS01 rule was checked in Python on the bench install's own type descriptions: drop
`default_value`, write `{type_description, referenced_type_descriptions}` with the separators `, ` and `: `, SHA-256;
203 of 203 hashes matched. W307: 150 of the 151 bundled Jazzy types are in the table, and all 150 match.

Ruling (Q12), with its cost if wrong: the parser and the bundle read `byte` as `uint8`, which decodes the same but
hashes differently (field type 16, not 3). `Definitions` carries the fields declared `byte`: from the `.msg` texts
for the server's definitions, and from a list of four fields for the bundle (`DiagnosticStatus.level`,
`ParameterValue.byte_array_value`, `Byte.data`, `ByteMultiArray.data`). Without the list, 7 of the 150 bundled types
fail the check, `/diagnostics` and `/parameter_events` among them. The bundle also writes `builtin_interfaces/Time`
and `Duration` as the primitives `time` and `duration`; the hash describes them as the nested types they are. A type
with no field gets rosidl's `structure_needs_at_least_one_member`. Cost: the list must follow the bundle's version;
W307 fails when they part.

**Acceptance criteria:**
- [x] W306, W307 and W308 pass; each is written first and fails. W307 records how many bundled types the table holds.
- [x] S305 passes in the bench environment.

**Verification:**
- [x] Tests pass: `pixi run web-test`; `env -u CYCLONEDDS_URI pixi run -e bench test-slow -k type_hashes`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 58

**Files likely touched:**
- `web/package.json`, `web/package-lock.json`, `web/src/decode.ts`, `decode.test.ts`, `tests/slow/type_hashes.py`,
  `tests/slow/test_type_hashes.py`, `tests/fixtures/type_hashes.json`, `pixi.toml` (the bench task)

**Estimated scope:** Medium

### Task 60: R325 the message block and the panel's rate line (step `messages`)

**Description:** `messageView.ts` formats a message; `rates.ts` gains `rateText`. The topic panel shows the rate line
and the message block, with pause, the check word and the hex view.

Built 2026-11-22: 100 web tests. W309 and W310 failed first at import. B302, B303, B306 and C304 passed on their
first run; they were written after the page code, so their failure was not seen first. C304: 125 ms from the click
to the first decoded `/chatter` message. C305 (gzip -9): the main chunk grew from 151 396 to 175 018 bytes (+23 622;
raw 481 785 to 567 678); the bundle's own chunk, loaded at the first decode, is 6 560 bytes (raw 57 741). The bundler
keeps only the Jazzy set of `@foxglove/rosmsg-msgs-common`, so the chunk is far under the spike's 61 898 bytes for
every distro.

Rulings (Q12), each with its cost if wrong (look only, one component):
- The settings panel lists `panelRate`, `panelMessage`, `msgView` and `arrayCap` as built.
- The rate line reads `10 Hz · 240 B/s · 1 writer matched`; with no rate it shows the slot's word, `no writer`,
  `not subscribing: serve --no-subscribe`, or `…` before the first `rates`.
- Before a sample: `waiting for a message`. While the definition is checked: `checking the definition`. A failed
  decode says `decode failed: <error>` and shows the hex view.
- `SampleStore` (in `messages.ts`) keeps the newest sample per topic and the server's definitions per type.
- `window.__roslurk.decodedAt` stamps the first decoded message of a block, for C304.

**Acceptance criteria:**
- [x] W309 and W310 pass; each is written first and fails.
- [x] B302, B303 and B306 pass; C304 and C305 are printed and written into SPEC-web's measurements.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`

**Dependencies:** Task 59

**Files likely touched:**
- `web/src/messageView.ts`, `messageView.test.ts`, `rates.ts`, `rates.test.ts`, `InspectPanel.tsx`, `styles.css`,
  `web/e2e/inspect.spec.ts`

**Estimated scope:** Medium

### Task 61: R321 the topics in the canvas window (step `rates`)

**Description:** `watch.ts` lists the topics with a row in the canvas window, nearest the centre first. The canvas
reports its window after each pan and zoom; the page sends `watch` 500 ms after it settles.

Built 2026-11-22, with Task 62's page work. W305 failed first at import. The canvas reports its window on React Flow's
`onMoveEnd` and after each new drawing; `PageRequests.watch` waits the 500 ms. Rulings (Q12): the row's centre (the
middle of its card, at the row's height) decides "in the window"; `visibleTopics` takes the density as a fifth
argument; an action row is told by the view's topic entry, as in `facts.ts`, since the `ACT` tag is empty while
`showQos` is off. Cost if wrong: one condition each.

**Acceptance criteria:**
- [x] W305 passes; it is written first and fails.

**Verification:**
- [x] Tests pass: `pixi run web-test`

**Dependencies:** Task 60

**Files likely touched:**
- `web/src/watch.ts`, `watch.test.ts`, `CardCanvas.tsx`, `App.tsx`

**Estimated scope:** Small

### Task 62: R326, R328, R329 and R330 rates on rows and the notice (step `rates`)

**Description:** `showRate` and `tableRate` join the settings (46 fields). `showRate` joins `VIEW_FIELDS` and widens
each topic row by the rate slot. `RateStore` feeds the slots. The legend gains `Hz`. The status bar shows the
subscribed notice; `window.__roslurk` gains `subscribed` and `samples`.

Built 2026-11-22: 103 web tests, 53 browser tests. W312, W311's second half, W201 (46 fields), W224, B203, B304 and
B305 were written first and failed: the unit tests on the missing fields, the browser tests against a page built
without the change (`vite build`, then Playwright; `web-build` itself stops on the new test files' types). With
`showRate` on by default: W14 3.0%, C204 2.7%, C3 24 ms, C4 91 and 126 ms.

Older tests that pinned the defaults, each updated in its spec row first, none weaker: W213 expects `Hz`; B208 counts
7 columns (`tableRate`); W210's title-sized card and W211's narrow-card frame run with `showRate=false`, and W210 also
checks the same card with the slot (286 px). Files outside the list: `Legend.tsx` (the `Hz` mark and the state
words), `TopicTable.tsx` (Task 63's column, built here), `watch.ts`. Rulings (Q12): the notice sits after the counts;
the legend lists each state word a slot in view shows, its mark column growing to fit; `showRate` sits in `Rows`
after `showQos` and `tableRate` in `Topic table` after `tableQos`. Cost if wrong: look only.

**Acceptance criteria:**
- [x] W312 and W311's step `rates` half pass; each is written first and fails. W201 lists and B203 counts 46 fields.
- [x] B304 passes; W14 and C204 stay under 10%; C3 stays under 2000 ms and C4 under 300 ms, or the builder stops and
  reports.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`

**Dependencies:** Task 61

**Files likely touched:**
- `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx`, `cards.ts`, `cards.test.ts`, `cardLayout.test.ts`,
  `rates.ts`, `CardCanvas.tsx`, `StatusBar.tsx`, `App.tsx`, `styles.css`, `web/e2e/inspect.spec.ts`,
  `web/e2e/cards.spec.ts`

**Estimated scope:** Medium

### Task 63: R327 the table's rate column, the screenshots and the record (step `rates`)

**Description:** The table gains the `rate` column. B307 takes four screenshots into `docs/shots/inspect/`. The
README says what `serve` subscribes to and how to stop it (`--no-subscribe`). The spec's status cells and
measurements are filled in.

Built 2026-11-22. B305 failed first (no column), then failed once on its own locator (`tr[data-topic]`; the table
draws grid rows with `data-link`) and passed after the fix. The four screenshots, looked at: the slots, the notice,
the node panel, the JointState tree, the hex view. Two look defects found and fixed: the legend's 30 px mark column
let `budget` and `no match` run into their text, and the no-definition line ran past the panel on its 64-digit hash.
B307 now waits for each word it shows, so each run takes the same picture. The README says what `serve` subscribes
to, its four options and `--no-subscribe`, and drops its two lines that said roslurk never subscribes.

Found by the runs, not a gate: C211 (`?layout=tiles&frameBy=namespace`) read 1932 and 2355 ms, over C3's 2000 ms,
while another program used 6.5 cores of this machine. The same probe gave 2106 to 2243 ms with `showRate` on and
2127 to 2214 ms with it off, and the tile code did not change in `inspect`: the load, not the slot. To rerun idle.

**Acceptance criteria:**
- [x] B305 and B307 pass; the builder has looked at the four screenshots.
- [x] F150 passes with the README change.

**Verification:**
- [x] Tests pass: `pixi run test`, `pixi run web-test`, `pixi run e2e`
- [x] Manual check: the four screenshots, opened

**Dependencies:** Task 62

**Files likely touched:**
- `web/src/TopicTable.tsx`, `styles.css`, `web/e2e/inspect.spec.ts`, `docs/shots/inspect/`, `README.md`, `spec/`

**Estimated scope:** Small
