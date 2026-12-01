# Done tasks: `timeline`

Moved word for word from [../todo.md](../todo.md) on 2026-11-30; only the link paths changed. Tasks with an open
box stay there.

## `timeline`: scrub back to the graph before a node died

### Task 154: The timeline's tasks and the rulings on what waited on `trace` (step `schema`, docs)

**Description:** Before code, the tasks of the slice go here, and each point of SPEC-web's "What waits on `trace`"
gets a line on how `trace` turned out and the builder's ruling. The words of a mark are a ruling that binds later
work, so they get an ADR.

**Acceptance criteria:**
- [x] Tasks 154 to 171 hold the slice's steps `schema` to `owner-checks`.
- [x] SPEC-web's table "What waited on `trace`" holds, per point, how `trace` turned out and the ruling.
- [x] ADR-094 (Proposed) records where a mark's words come from; the ADR index lists it.
- [x] Q15 of SPEC-web holds the builder's rules known before code; SPEC-snapshot's `Entry` holds its participants.

**Verification:**
- [x] Tests pass, unchanged: `pixi run test` 257 passed, `pixi run web-test` 129 passed (2026-11-30)

**Dependencies:** Task 153

**Files likely touched:**
- `tasks/todo.md`, `spec/SPEC-web.md`, `spec/SPEC-snapshot.md`, `docs/decisions/`

**Estimated scope:** Small

### Task 155: R801 one version per message type (step `schema`)

**Description:** `messages.SCHEMAS` maps each message type roslurk writes to its version, and `message` writes it.
`messages.READS` maps each type roslurk reads to the versions it takes; `from_wire` and `read_page_message` take
those. `wire.ts` holds the versions the page reads per type, and its guards read them; the parity test compares them
with `SCHEMAS`. Every number stays 1.

**Acceptance criteria:**
- [x] F801 passes: every type has the value 1; `message("nosuch")` raises `KeyError`; a snapshot of schema 2 gives
  today's `ValueError` text.
- [x] The parity test checks that each type `wire.ts` reads has a version list that holds `SCHEMAS[type]`.
- [x] F104, F105, F304 and every web guard test pass unchanged.

**Verification:**
- [x] Tests pass: `pixi run test` 259 passed; `pixi run web-test` 129 passed; `pixi run web-build` (2026-11-30)

**Dependencies:** Task 154

**Files likely touched:**
- `src/roslurk/messages.py`, `src/roslurk/model.py`, `web/src/wire.ts`, `tests/test_messages.py`,
  `tests/test_wire_parity.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 156: R802 and R803 `feed.History` (step `ring`)

**Description:** `feed.History` keeps the past snapshots of one feed: each as its wire text packed with zlib level 1,
with its `seq`, its time, its changes against the one before and the participants they name. It drops the oldest
entries past `max_count` or `max_bytes`, and gives back a kept entry's text.

**Acceptance criteria:**
- [x] F802 and F803 pass.
- [x] C801 is printed and written into SPEC-snapshot, under 20 ms: 3.8 to 5.0 ms.

**Verification:**
- [x] Tests pass: `pixi run test` 262 passed (2026-11-30)

**Dependencies:** Task 155

**Files likely touched:**
- `src/roslurk/feed.py`, `tests/test_feed.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 157: R804 the `history` message, and the fold parity fixture (step `ring`)

**Description:** `messages.history_json` writes the `history` message; `messages.entry_json` writes one entry's
`changes` message by R714's rule. The fixture `tests/fixtures/changes_fold.json` holds F713's change lists and the
keys `folded` names (ADR-094).

**Acceptance criteria:**
- [x] F804 passes; F714 passes unchanged.
- [x] F823 passes.

**Verification:**
- [x] Tests pass: `pixi run test` 264 passed (2026-11-30)

**Dependencies:** Task 156

**Files likely touched:**
- `src/roslurk/messages.py`, `tests/test_messages.py`, `tests/test_changes.py`, `tests/fixtures/changes_fold.json`,
  `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 158: R807 to R809 each hub keeps a history; `serve --history N` (step `ring`)

**Description:** Each hub adds each snapshot it numbers to its `History` with the wall-clock time of the flush. A new
socket gets the `history` message after its first snapshot and doctor frames; every socket gets one `changes` message
after each later snapshot and doctor frame. `GET /api/snapshot` and `GET /api/doctor` take `seq`. `serve --history N`
sets the count.

**Acceptance criteria:**
- [x] F807, F808 and F809 pass; every older server test passes with its body unchanged (their `run` and `serve`
  helpers pass `history=0`, Q15).
- [x] C802 is printed and written into SPEC-web, under 50 ms: 32.9 to 36.1 ms.
- [x] `serve --history` is in SPEC-cli's option list and in `roslurk serve --help`.

**Verification:**
- [x] Tests pass: `pixi run test` 269 passed (2026-11-30)
- [x] Manual check: `pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8792`, then
  `curl -s 'http://127.0.0.1:8792/api/snapshot?seq=1'` answers 5 nodes after 4 s (seen: `1 5`; `seq=99` gave 404)

**Dependencies:** Tasks 156 and 157

**Files likely touched:**
- `src/roslurk/server.py`, `src/roslurk/cli.py`, `tests/test_server.py`, `spec/SPEC-web.md`, `web/src/wire.ts`,
  `web/src/connection.ts`, `web/src/session.ts`, `web/src/timelineStore.ts`, `web/src/timeline.ts`, `web/src/useTimeline.ts`,
  `web/src/App.tsx`, `web/src/StatusBar.tsx`, `web/src/timeline.test.ts` (the replay page),
  `spec/SPEC-cli.md`

**Estimated scope:** Medium

### Task 159: R813 the page holds the history (step `strip`)

**Description:** `wire.ts` gets the `history`, `changes` and `stale` messages and their guards; `connection.ts`
passes each on. A `TimelineStore` in the session holds the entries of the `history` message, appends each `changes`
message, and drops the oldest past the message's `limit`.

**Acceptance criteria:**
- [x] W813 passes.

**Verification:**
- [x] Tests pass: `pixi run web-test` 130 passed; `pixi run web-build` (2026-11-30)

**Dependencies:** Task 158

**Files likely touched:**
- `web/src/wire.ts`, `web/src/connection.ts`, `web/src/session.ts`, `web/src/timelineStore.ts`, `web/src/timeline.test.ts`

**Estimated scope:** Small

### Task 160: R814 and R821 the marks and the settings group `Timeline` (step `strip`)

**Description:** `timeline.ts` gives the marks: one per entry with a change the page shows, one per stale note, in
time order, each with its words; it holds the copy of `folded` (ADR-094). The settings get the group `Timeline`
with five fields.

**Acceptance criteria:**
- [x] W814, W821 and W823 pass; W224, W201 and W507 pass with the five fields added to their lists (Q15).

**Verification:**
- [x] Tests pass: `pixi run web-test` 134 passed; `pixi run web-build` (2026-11-30)

**Dependencies:** Tasks 157 and 159

**Files likely touched:**
- `web/src/timeline.ts`, `web/src/timeline.test.ts`, `web/src/settings.ts`, `web/src/settings.test.ts`,
  `web/src/SettingsPanel.tsx` (the five labels), `web/src/cards.test.ts` (W224's list)

**Estimated scope:** Small

### Task 161: R814 the strip on the page (step `strip`)

**Description:** `TimelineStrip.tsx` draws the strip at the bottom or the top of the graph while `timeline` is on: a
time axis from the oldest entry to now, one mark per mark of `timeline.ts` with its words as a hover, and `live`.

**Acceptance criteria:**
- [x] The page draws the strip on the fake source; every older browser test passes.

**Verification:**
- [x] Tests pass: `pixi run web-test` 134 passed; `pixi run web-build`; `pixi run e2e` 72 passed (2026-11-30)

**Dependencies:** Task 160

**Files likely touched:**
- `web/src/TimelineStrip.tsx`, `web/src/App.tsx`, `web/src/styles.css`

**Estimated scope:** Small

### Task 162: R815, R817 and R818 the scrub rules and the past view (step `scrub`)

**Description:** `timeline.ts` gives `entryBefore`, `step` and `entryAt`. The session opens a past view of one entry:
it reads `GET /api/snapshot` and `GET /api/doctor` with `seq`, and returns to live on Esc. A new `changes` message
adds its mark and leaves the view where it is. `url.ts` reads and writes `at`.

**Acceptance criteria:**
- [x] W815, W817 and W818 pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` 137 passed; `pixi run web-build` (2026-11-30)

**Dependencies:** Task 160

**Files likely touched:**
- `web/src/timeline.ts`, `web/src/session.ts`, `web/src/url.ts`, `web/src/timeline.test.ts`, `web/src/url.test.ts`,
  `web/src/timelineStore.ts`, `web/src/requests.ts` (the hold of a past view)

**Estimated scope:** Medium

### Task 163: R816, R819 and R822 frozen live parts, the selection, lost history (step `scrub`)

**Description:** In a past view the session names no topic, shows no rate and no message, and the doctor store reads
the past findings with no `silent` check. A selection the past snapshot lacks gives `not in the graph at TIME`. A 404
or a closed socket returns to live with `the history no longer holds TIME`, once.

**Acceptance criteria:**
- [x] W816, W819 and W822 pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` 140 passed; `pixi run web-build` (2026-11-30)

**Dependencies:** Task 162

**Files likely touched:**
- `web/src/session.ts`, `web/src/timeline.ts`, `web/src/rates.ts`, `web/src/timeline.test.ts`

**Estimated scope:** Medium

### Task 164: R815 to R819 and R822 on the page; B801 to B803 (step `scrub`)

**Description:** The page wires the past view: a click on a mark, the arrow keys and two buttons, Esc and `live`; the
status bar's `not live:` line; `at` in the URL; the tint and the next change's lights; the panel's
`not in the graph at`. A sixth fake server plays `scenario_timeline.json`.

**Acceptance criteria:**
- [x] B801, B802 and B803 pass; every older browser test passes.

**Verification:**
- [x] Tests pass: `pixi run web-test` 140 passed; `pixi run web-build`; `pixi run e2e` 75 passed (2026-11-30)

**Dependencies:** Tasks 161 and 163

**Files likely touched:**
- `web/src/App.tsx`, `web/src/StatusBar.tsx`, `web/src/TimelineStrip.tsx`, `web/src/InspectPanel.tsx`,
  `web/src/canvasNodes.tsx`, `web/src/styles.css`, `web/e2e/timeline.spec.ts`, `web/e2e/servers.ts`,
  `tests/fixtures/scenario_timeline.json`, `web/src/useTimeline.ts` (the page's timeline hook), `web/src/timelineStore.ts`,
  `web/src/useSession.ts` (the timeline store in the page's stores), `spec/SPEC-web.md`

**Estimated scope:** Medium

### Task 165: R810 `serve` marks stale participants (step `stale`)

**Description:** `host.pid_alive` reads `/proc/PID`. A `StaleLook` per hub trusts a local PID it saw alive and marks
its participant stale once the PID is gone, with a note. The hub looks once a second and sends `stale` when the set
changes, and to a new socket. `FakeObserver` carries the processes of its scenario's `ended` section.

**Acceptance criteria:**
- [x] F810 passes.

**Verification:**
- [x] Tests pass: `pixi run test` 272 passed (2026-11-30)

**Dependencies:** Task 158

**Files likely touched:**
- `src/roslurk/stale.py`, `src/roslurk/host.py`, `src/roslurk/observer.py`, `src/roslurk/server.py`,
  `src/roslurk/messages.py`, `src/roslurk/fake_observer.py`, `src/roslurk/scenario.py` (`FAKE_HOST`),
  `src/roslurk/feed.py` (`History.oldest`), `tests/fixtures/scenario_stale.json`, `tests/test_server.py`, `spec/SPEC-web.md`,
  `spec/capability-map.md`

**Estimated scope:** Medium

### Task 166: R820 the page draws a stale node (step `stale`)

**Description:** `staleCards` names the cards whose node's every participant is stale. While `staleMarks` is on and
the page shows the live view, such a card carries `data-stale` and the words `process ended, still announced` over its
process line. A seventh fake server plays `scenario_stale.json`.

**Acceptance criteria:**
- [x] W820 and B804 pass.

**Verification:**
- [x] Tests pass: `pixi run web-test` 141 passed; `pixi run web-build`; `pixi run e2e` 76 passed (2026-11-30)

**Dependencies:** Tasks 161 and 165

**Files likely touched:**
- `web/src/timeline.ts`, `web/src/canvasNodes.tsx`, `web/src/App.tsx`, `web/src/useTimeline.ts`, `web/src/styles.css`,
  `web/e2e/timeline.spec.ts`, `web/e2e/servers.ts`, `tests/fixtures/scenario_stale.json`

**Estimated scope:** Small

### Task 167: S801 and S802 on the bench (step `stale`)

**Description:** `serve --on 71` as a child process: a SIGINT to the talker gives a `changes` message with the
`removed` node, and the snapshot before it answers by `seq`; a `kill -9` gives a `stale` message within 3 s and the
`removed` node 15 to 25 s later.

**Acceptance criteria:**
- [x] S801 and S802 pass; no bench process is left. (2026-11-30: stale 0.2 s after the kill, the node gone 19.0 s
  after; the first run failed: the test's killed child stayed a zombie with its `/proc/PID`, so `pid_alive` now reads
  state `Z` as ended, Q15)

**Verification:**
- [x] Tests pass: `env -u CYCLONEDDS_URI pixi run -e bench pytest tests/slow/test_timeline.py -m slow` 2 passed;
  `pixi run pytest tests/test_server.py -k f810` 4 passed

**Dependencies:** Task 165

**Files likely touched:**
- `tests/slow/test_timeline.py`
- `src/roslurk/host.py` and `tests/test_server.py`: the zombie rule of `pid_alive` and its fast test, which S802 found

**Estimated scope:** Small

### Task 168: R805 and R806 the recording lines (step `record`)

**Description:** `messages.recording_json` and `messages.frame_json` write the two lines of a recording;
`feed.read_recording` reads them back.

**Acceptance criteria:**
- [x] F805 and F806 pass.

**Verification:**
- [x] Tests pass: `pixi run test` 275 passed (2026-11-30)

**Dependencies:** Task 155

**Files likely touched:**
- `src/roslurk/messages.py`, `src/roslurk/feed.py`, `tests/test_feed.py`, `spec/SPEC-snapshot.md`

**Estimated scope:** Small

### Task 169: R811 and R812 `serve --record FILE` and `serve --from FILE` (step `record`)

**Description:** `serve --on ADDR --record FILE` writes the start hub's recording; `serve --from FILE` opens no
observer and fills the start hub's history from the file. The page of a replay opens on the last frame as a past
view, with no `live`.

**Acceptance criteria:**
- [x] F811 and F812 pass; a page of a replay reads the `recording` line (W822).

**Verification:**
- [x] Tests pass: `pixi run test` 279 passed; `pixi run web-test` 142 passed (2026-11-30)
- [x] Manual check, on the bench, not the fake source (`--record` refuses a fake source by Q15's rule):
  `serve --on 71 --record FILE` for 8 s wrote 3 lines; the same command again exited 2 with `FILE exists; name a new
  file`; `serve --from FILE` answered `/api/start` with `dds:71`, and its socket sent snapshot `seq` 2, doctor,
  `history` [1, 2] and `recording`

**Dependencies:** Tasks 158 and 168

**Files likely touched:**
- `src/roslurk/server.py`, `src/roslurk/cli.py`, `tests/test_server.py`, `spec/SPEC-web.md`, `web/src/wire.ts`,
  `web/src/connection.ts`, `web/src/session.ts`, `web/src/timelineStore.ts`, `web/src/timeline.ts`, `web/src/useTimeline.ts`,
  `web/src/App.tsx`, `web/src/StatusBar.tsx`, `web/src/timeline.test.ts` (the replay page),
  `spec/SPEC-cli.md`

**Estimated scope:** Medium

### Task 170: The README, the plan and the slice checkpoint (step `record`)

**Description:** The README documents the timeline, the scrubber, the stale look and the new `serve` options. The
whole slow suite runs once. The plan's Phase 11, its slice line and START-HERE say what is built.

**Acceptance criteria:**
- [x] F150 passes; the README names `--history`, `--record` and `--from` of `serve`.
- [x] `pixi run test`, `pixi run web-test`, `pixi run web-build`, `pixi run e2e` and
  `env -u CYCLONEDDS_URI pixi run -e bench test-slow` pass; no bench process is left. (2026-11-30: 279 fast, 142 web
  unit, 76 browser and 39 slow tests; `pgrep` counts 0 bench processes)

**Verification:**
- [x] The checkpoint of plan.md, Phase 11, is run and reported: every builder test passes; the three lines that name
  H801 or H802 stay open for Task 171

**Dependencies:** Tasks 164, 166, 167 and 169

**Files likely touched:**
- `README.md`, `tasks/plan.md`, `START-HERE.md`, `spec/SPEC-web.md`, `spec/SPEC-snapshot.md`
- `web/src/App.tsx`: an address switch drops `at` (a rule found while writing the README, Q15)

**Estimated scope:** Small
