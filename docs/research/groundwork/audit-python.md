# Audit: abstraction design of the roslurk Python backend

Scope: `src/roslurk/*.py` (18 files, about 3.8k lines), `tests/*.py`, `tests/slow/*.py`, and the Python side of
the wire boundary. Read-only. Date: 2026-11-24, on `main` at `74e1ca8`.

Checks run:

- `pixi run pytest tests -m 'not slow' -q --durations=15`: **175 passed, 32 deselected in 18.12 s**.
- Two measurement scripts on `tests/fixtures/scenario_300.json` (numbers quoted in P4, P16, P17, P25).
- The slow suite and e2e did not run (they need the DDS bench). Every claim about live DDS behaviour is marked
  PLAUSIBLE.

Terms used here. **Feed**: my word for a unit that turns a stream of raw graphs into a stream of numbered
snapshots; the code has no such unit today (P1). **Hub**: `_Hub` in `server.py`, one observer and its open
sockets. **Tap**: one best-effort reader on one topic.

---

## 1. Verdict

The foundation is sound. The pure core (`names`, `model`, `assemble`, `query`, `doctor`, `budget`, `rates`,
`address`, `messages`) is small, tested through public functions, and needs no redesign. The weak part is the
layer above it: `server.py`, `dds_observer.py`, `cli.py` and `scan.py` each hold several jobs, and the
"raw graph in, numbered snapshot out" step exists only inside `_Hub._flush`, tied to asyncio. Three changes
matter most:

1. **Extract the snapshot feed** from `_Hub` (P1), then let a hub take snapshots, not raw graphs (P2). `watch`,
   `diff`, `wait`, the ring, recording and replay all need it.
2. **Give a tap request a record** (`TapSpec`) and split the taps out of `DdsObserver` (P5, P6, P12). The plot,
   the durability fix and the silent fix all land in that code, and only the slow suite guards it today.
3. **One table per concept**: one check registry for `doctor` (P7), one module for every JSON document (P8), one
   function per CLI command (P10). The next slices add checks, messages and five commands.

Nothing here needs a superseding ADR, except two options named in P2 and P3 (`fake:PATH` as an address; the
hub's source at snapshot level), which touch ADR-026 and the capability map's data flow.

---

## 2. Findings

Ranked by value for maintenance and the upcoming features. Cost: S = hours, M = a day or two, L = more.

### P1. The raw-graph-to-snapshot step lives only inside `_Hub._flush` — CONFIRMED

- **Where:** `server.py:186-200`, `cli.py:223-234`, `scan.py:422-436`.
- **Category:** missing abstraction, duplication.
- **Evidence:** the hub assembles, compares by wire text, and numbers the snapshot in one asyncio callback:
  ```python
  snapshot = assemble(self._raw, self.observer.source, 0)
  body = to_wire(snapshot)
  if body == self._body:
      return
  self.seq += 1
  ```
  The CLI has its own, simpler copy (`cli.py:233`): `return assemble(graphs[-1], observer.source, seq=1)`.
  `scan.probe` repeats the same "start, collect in a list, sleep, stop, take the last" loop (`scan.py:427-436`).
- **Why it matters:** `watch`, `diff` and `wait` need "each changed snapshot, numbered" in a plain thread.
  The ring and the recording need "one record per change". Today the only code that knows the rule
  (throttle, content compare, `seq`) cannot run outside the hub.
- **Proposed change:** a new `feed.py` with two things.
  `SnapshotFeed(source)` is a plain state machine: `push(raw) -> Snapshot | None` returns the next numbered
  snapshot, or None when the content is equal. It owns `seq`. It compares `Snapshot` objects with `seq` 0
  (measured: 0.34 ms extra on the 300-node fixture, against 5.5 ms for a second `to_wire`).
  `watch_for(observer, seconds) -> RawGraph` replaces the loop in `cli.observe` and `scan.probe`.
  `_Hub` keeps the throttle timer and calls `feed.push`.
- **Tests that guard it:** `test_f15_empty_start_snapshot`, `test_f16_ws_sends_latest_at_once`,
  `test_f18_burst_is_throttled_to_newest`, `test_seq_holds_for_equal_content`,
  `test_f518_serve_sends_the_doctor_message_after_each_snapshot`; CLI side `test_f108_dump_export_line`,
  `test_f129_nothing_seen`; scan side `test_f144_scan_probes_local_domains`. New: unit tests of `SnapshotFeed`.
- **Cost:** M. **Risk:** low; the server tests go through `make_app`.
- **Unblocks:** `watch`, `diff`, `wait`; ring; recording.

### P2. A hub can only take raw DDS graphs, so a replay and a second transport have no way in — CONFIRMED for replay, PLAUSIBLE for Zenoh

- **Where:** `observer.py:21-32`, `server.py:140`, `server.py:188`, `scenario.py:50`, `model.py:10-55`.
- **Category:** seam at the wrong level.
- **Evidence:** the seam promises a `RawGraph` (`observer.py:30`):
  `def start(self, on_change: Callable[[RawGraph], None]) -> None: ...`
  `RawGraph` is DDS-shaped: 16-byte GUIDs, `dds_topic`, `dds_type`, node claims by endpoint GUID. The fake
  source already pays for that. It turns ROS names into DDS spelling so that `assemble` can turn them back
  (`scenario.py:50`):
  `RawEndpoint(end_guid, guid, direction, "rt" + topic, dds_type(type_name), "reliable", "volatile")`
  A recording holds wire snapshots. `from_wire` gives a `Snapshot`; nothing turns a `Snapshot` into a
  `RawGraph`, and `_Hub` accepts nothing else.
- **Proposed change:** make the hub's input "a source of snapshots". With P1 done this is small:
  `_Hub` takes an object with `start(on_snapshot)`, `stop()`, `source`. `ObserverFeed(observer)` wraps
  observer + `SnapshotFeed`. Later `ReplayFeed(path)` reads NDJSON, and a Zenoh observer brings its own
  assembly. Keep `Observer` and `RawGraph` as they are: they become the DDS and fake observers' inner model.
  Do **not** build the Zenoh half now (ADR-058 parks it).
- **ADR check:** no accepted decision breaks. The capability map's data flow ("raw graph on change" into
  `asm`) changes its drawing, so update `spec/capability-map.md` and SPEC-observer first.
- **Tests that guard it:** every `tests/test_server.py` test that uses `ManualObserver.report(graph)`
  (all of them); `test_f14_frames_follow_the_clock_and_loop`.
- **Cost:** M after P1. **Risk:** medium; do it inside the `timeline` slice, when `ReplayFeed` gives it a
  second user.
- **Unblocks:** replay through `--from`, the scrubber, Zenoh, Discovery Server observer.

### P3. Four places build an observer, and the fake source is not an address — CONFIRMED

- **Where:** `cli.py:197-202`, `cli.py:212`, `cli.py:225`, `scan.py:427`; `server.py:59`, `135`, `394`,
  `472`, `511`; `address.py:46-49`; `server.py:406-410`.
- **Category:** missing factory, special case leaking.
- **Evidence:** `cli.py:202`:
  `opener = _as_value_error(lambda a: DdsObserver(a.domain, dds_config(a.interfaces, environ)))`
  and again `cli.py:212` `observer = DdsObserver(address.domain, config)` and `cli.py:225`. The transport of
  the address is never read. The fake source enters by `--source fake:PATH`, so the server carries a magic
  key in five places, for example `server.py:135`:
  `self.domain = None if key == FAKE_KEY else parse_address(key).domain`
  The hub registry also holds a Cyclone rule (`server.py:406`): "One process holds one Cyclone config per
  domain, so a second address on an open domain waits for its pages."
- **Proposed change:** one function `open_observer(address, environ) -> Observer` in a new `sources.py`
  (it holds `dds_config` too, see P14). `cli.observe`, `cli.serve` and `scan.probe` call it. Give `_Hub` an
  `Address | None` field in place of the key string it parses back. Let the observer (or the factory) say
  which hubs exclude each other (`exclusive_key`: the domain for Cyclone, nothing for a file), so `_Hubs`
  holds no Cyclone fact.
- **Option that needs an ADR:** read `fake:PATH` as an address, so `--source` and `FAKE_KEY` go away. It
  changes the address forms of ADR-026 and SPEC-cli; worth it only if replay also becomes an address
  (`file:PATH`).
- **Tests that guard it:** `test_f418_serve_modes` (it asserts the observer class and `options["opener"]`),
  `test_f411_one_hub_per_address_key`, `test_f412_a_second_address_on_an_open_domain_is_busy`,
  `test_f420_a_hub_with_no_socket_gives_its_domain_away`, `test_f416_refusals`,
  `test_f106_dds_config_checks_interface_names`.
- **Cost:** S for the factory, M with the `Address` field. **Risk:** low.
- **Unblocks:** Zenoh and Discovery Server observers, replay.

### P4. `_Hub` holds three jobs and reads other hubs' private fields — CONFIRMED

- **Where:** `server.py:126-329`; `server.py:241-245`, `271-273`; `server.py:143-144`, `552-553`, `560-561`.
- **Category:** responsibility, state ownership.
- **Evidence:** one class does (a) the snapshot feed and broadcast, (b) tap admission, (c) per-page pacing
  of rates, definitions and samples. Its `__init__` sets 28 fields. The cross-hub budget is each hub reading its peers'
  privates (`server.py:242`):
  `int(max(0.0, self.budget.msgs - sum(hub._used.msgs for hub in others))),`
  Two collections hold the same sockets and are kept equal by hand (`server.py:552-553`):
  ```python
  hub.sockets.add(ws)
  hub.pages[ws] = _Page()
  ```
  `self.tapping = self.taps is not None` (`server.py:148`) is a second name for one fact.
- **Proposed change:** keep `_Hub` for sockets and broadcast. Move admission and pacing into a `_TapDesk`
  class in the same file (`round`, `send_rates`, `_rates_for`, `_send_definitions`, `send_samples`, the
  `_Page` records). Give the shared budget one owner: a small `_Ledger` held by `_Hubs`, where each desk
  writes its `used` and tap count and reads what is left. Drop `sockets`; use `pages` keys.
- **Tests that guard it:** `test_f308_each_socket_keeps_its_requests`,
  `test_f310_set_taps_only_when_the_wanted_set_changes`,
  `test_f311_rates_once_per_second_and_at_once_after_a_request`,
  `test_f312_one_sample_of_the_newest_and_only_to_the_page_that_selected_it`,
  `test_f324_the_type_the_writer_announces_wins_and_comes_again`, `test_f414_the_caps_hold_across_hubs`,
  `test_f413_a_named_hub_stops_after_its_linger`.
- **Cost:** M. **Risk:** low to medium; all seven tests go through the socket.
- **Unblocks:** the plot (a third pacing mode), the ring (the hub gets small enough to add it).

### P5. A tap request is a bare `topic -> type` map in six places — CONFIRMED

- **Where:** `observer.py:62`, `budget.py:33`, `budget.py:42`, `server.py:153`, `dds_observer.py:257`,
  `fake_observer.py:31`; `dds_observer.py:339-346`.
- **Category:** primitive type carrying a growing concept.
- **Evidence:** `observer.py:62`:
  `def set_taps(self, wanted: Mapping[str, str]) -> None: ...  # ROS topic -> ROS type, the whole set each time`
  The reader QoS is fixed where the tap opens (`dds_observer.py:346`):
  `qos = Qos(Policy.Reliability.BestEffort, Policy.Durability.Volatile, Policy.History.KeepLast(depth))`
  The observer cannot tell a selected topic from a window topic, so "a clicked tap follows its writers'
  durability" and "forward every sample of the plotted topic" have nowhere to say so.
  A side fault from the same cause, by reading (effect on a live system untested): `_Tap` does not keep the
  type it opened with, and `opening` skips topics that already have a tap (`dds_observer.py:343`), so a held
  topic whose first type changes keeps its old reader.
- **Proposed change:** a frozen `TapSpec(ros_type, selected=False)` in `observer.py`; later fields are
  `durability` and `keep_samples`. `Admission.wanted`, `Held.wanted`, `_Hub._wanted`, `set_taps` and both
  observers carry `Mapping[str, TapSpec]`. `_Tap` keeps its spec and reopens when the spec changes.
- **ADR check:** a transient-local tap needs a reliable reader on some vendors; ADR-052 says best effort.
  The landscape research already names this as "decision 8". The record makes room; the decision stays open.
- **Tests that guard it:** the five `test_f309_*` in `tests/test_budget.py`,
  `test_f310_set_taps_only_when_the_wanted_set_changes` (asserts the exact dicts passed to `set_taps`; it
  must change with the type), `test_f303_fake_taps_follow_the_script_on_the_clock`, slow `test_s301`,
  `test_s310`.
- **Cost:** S to M. **Risk:** low; mechanical, but F310 and F303 change their literals.
- **Unblocks:** tap durability, the plot.

### P6. A tap keeps only its newest sample, with no time — CONFIRMED

- **Where:** `dds_observer.py:356-366`, `observer.py:49-56`, `server.py:297-317`, `messages.py:86-93`.
- **Category:** fitness for the plot.
- **Evidence:** every poll counts all samples and keeps the last one (`dds_observer.py:365-366`):
  ```python
  if samples:
      tap.newest = (tap.received, bytes(samples[-1]))
  ```
  All samples of one poll share one time (`at = time.monotonic()`, line 357). `tap_report()` copies every
  tap's state under the lock at each call, and `send_samples` calls it every 0.1 s (`server.py:301`).
  `SampleHeader` has `topic, ros_type, type_hash, received, size`: no time field.
- **Why it matters:** a plot needs every sample of one topic, each with a time. Neither the tap, the
  `TopicTaps` protocol, nor the `sample` frame can carry that today.
- **Proposed change (design it with the plot, not before):** a bounded per-tap queue filled only when the
  spec asks (`TapSpec.keep_samples`, P5); a second protocol call `take_samples(topic) -> list[(count,
  time, bytes)]` so `tap_report()` stays small; a `stamp` field on the `sample` header. The source time is
  likely on `sample.sample_info` (PLAUSIBLE: `_RawBytes` is a `bytes` subclass, so Cyclone can attach it;
  not checked on a bench).
- **Wire note for the web reviewer:** adding `stamp` to the `sample` header is a wire change; the page
  checks header fields one by one (`web/src/messages.ts:79-80`).
- **Tests that guard it:** `test_f312_...`, `test_f303_...`, `test_f305_server_messages`, slow `test_s302`,
  `test_s304`.
- **Cost:** M. **Risk:** medium (memory at 1000 Hz; the byte budget must cap the queue).
- **Unblocks:** the plot.

### P7. A `doctor` check is spread over six places, and `Finding` fits topics only — CONFIRMED

- **Where:** `doctor.py:14-17`, `doctor.py:149-153`, `doctor.py:178`, `text.py:256-272`, `cli.py:253`,
  `doctor.py:24-33`, `model.py:102-106`, `assemble.py:75`.
- **Category:** scattered registry, model gap.
- **Evidence:** adding one check means editing `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS`, `_RUN`, the kind rule
  in `diagnose` (`doctor.py:178`):
  `kind = "node" if f.check == "duplicate" else "topic"`
  and the `if finding.check == ...` chain in another module (`text.py:256-272`, six branches).
  `Finding` names endpoints (`writers`, `readers`: "endpoint ids"), and `finding_detail` looks them up in
  topics only (`text.py:242`). A service has no endpoints in the model (`model.py:105`:
  `servers: tuple[str, ...]  # Node ids`), and `assemble` drops a service end that no node claims
  (`assemble.py:75`: `if node is not None:`).
- **Why it matters:** "service client with no server" is the next check. Its subject is a service, its
  parties are nodes, and a client from a plain DDS program is not in the snapshot at all.
- **Proposed change:** one frozen `Check(name, severity, default, subject_kind, run, detail)` per check and
  one tuple `ALL`; derive `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS` from it. Each check owns its `detail`
  function, so `text.py` loses the chain. Add `subject_kind` to `Finding` or derive it from the check. Add a
  derived stable id (`check:subject`): the landscape research says `--ignore`, `diff` and `timeline` key on
  it. For the service check, decide in the spec whether unclaimed service ends matter; if yes it is
  schema 2 work.
- **ADR check:** ADR-071 holds ("One pure Python module, `doctor.py`, holds every check"). Its consequence
  line "`server.py` imports `doctor.py` and `text.py`" changes with P8; that is a consequence, not the
  decision.
- **Tests that guard it:** `test_f501_check_list`, `test_f502` to `test_f508`, `test_f509_diagnose`,
  `test_f510_finding_detail_and_text`, `test_f511_doctor_message`,
  `test_f517_spec_names_every_finding_and_report_field`, `test_f514_doctor_option_errors`.
- **Cost:** S to M. **Risk:** low; the wire `doctor` message must stay byte-equal (F511 checks it).
- **Unblocks:** new doctor checks, findings in `diff`.

### P8. JSON documents are built in three modules, with two naming rules — CONFIRMED

- **Where:** `model.py:132-133`, `messages.py:159-160`, `text.py:170-172`; `text.py:225`, `text.py:297`;
  `server.py:46`, `server.py:463-465`; `text.py:279`.
- **Category:** duplication, naming, module boundary.
- **Evidence:** the same envelope three times. `messages.py:160`:
  `return json.dumps({"type": kind, "schema": SCHEMA, **body}, separators=(",", ":"), ensure_ascii=False)`
  `text.py:172`:
  `return json.dumps({"type": kind, "schema": SCHEMA, **fields}, separators=(",", ":"), ensure_ascii=False)`
  In `messages.py`, `rates_text` and `start_text` return JSON. In `text.py`, `scan_text` and `doctor_text`
  return terminal tables and `scan_json`, `doctor_json` return JSON. Two functions are both called
  `doctor_text`: `server.py:463` returns JSON, `text.py:279` returns ASCII.
  `text.py` says of itself "Plain ASCII tables and lines for the terminal", yet the server imports it
  (`server.py:46`: `from roslurk.text import doctor_json`), and it holds the `scan` and `doctor` wire
  documents.
- **Proposed change:** `messages.py` owns every JSON document: one public `message(kind, **fields)`, plus
  `snapshot`, `scan`, `doctor`, `selection`, `summary` writers. One suffix rule: `_json` for JSON, `_text`
  for terminal text. Rename `server.doctor_text` to `doctor_json_of` or inline it. Move the label helpers
  that both sides use (`plural`, `process_label`, `node_list`, `source_label`) to a small `labels.py`, so
  `messages.py` and `doctor.py` do not import the terminal module.
- **Tests that guard it:** `test_f305_server_messages`, `test_f409_start_and_refused_messages`,
  `test_f134_scan_text_and_json`, `test_f407_...`, `test_f408_scan_fixture_matches_its_generator`,
  `test_f511_doctor_message`, `test_f116_ls_json`, `test_f124_summary_json_and_all`,
  `test_f9_deterministic_wire`, `test_f22_spec_names_every_wire_field`,
  `test_f306_spec_names_every_message_field`.
- **Cost:** S. **Risk:** low; every document has a byte-level test. The specs cite `text.py` and
  `doctor_json` (SPEC-doctor 10 times, SPEC-cli 9, SPEC-scan 4, SPEC-web 3), so the spec edit is part of the
  change.
- **Unblocks:** new messages (`changes`, recording header), new doctor checks.

### P9. One `SCHEMA` number covers twelve message types, and the reader takes that number only — CONFIRMED

- **Where:** `model.py:6`, `model.py:151-152`, `messages.py:15`, `messages.py:143`, `text.py:172`.
- **Category:** fitness for schema 2 and for files that outlive a version.
- **Evidence:** `model.py:151`:
  `if obj.get("schema") != SCHEMA:` then `raise ValueError(...)`.
  `messages.py:143` rejects a page message the same way:
  `... type(obj.get("schema")) is not int or obj["schema"] != SCHEMA:`
  `snapshot`, `rates`, `definitions`, `sample`, `start`, `refused`, `scan`, `doctor`, `selection`, `summary`,
  `inspect` and `watch` all print the one constant.
- **Why it matters:** schema 2 adds endpoint fields to the snapshot. With one constant, that bumps `scan`
  and `inspect` too, and a page built for 1 can no longer name topics. A recording written at schema 1 stops
  loading through `--from` the day `SCHEMA` becomes 2.
- **Proposed change:** decide the rule before the first recording exists. Cheapest: `from_wire` accepts a
  set of versions and fills the new endpoint fields with None; the snapshot version moves alone
  (`SNAPSHOT_SCHEMA`), the other messages keep theirs. Build endpoints by keyword in `assemble.py:59-62` and
  `scenario.py:50` (both positional today), and let `_qos` (`dds_observer.py:468`) return a record, so a new
  QoS field is one line in each.
- **ADR check:** ADR-007 says "Every JSON message that roslurk prints carries `type` and `schema`" and that
  a schema change lands alone. A per-message version keeps both; an ADR should record the choice.
- **Tests that guard it:** `test_f104_round_trip`, `test_f105_rejects`, `test_f304_read_page_message`,
  `test_f22_...`, `test_f11_fixtures_regenerate_byte_equal`.
- **Cost:** S for the rule and keyword construction; M for schema 2 itself. **Risk:** low now, high if
  left until recordings exist.
- **Unblocks:** schema 2, recording and replay.

### P10. `cli.run` is one 80-line `if` chain; five more commands are coming — CONFIRMED

- **Where:** `cli.py:272-352`; `cli.py:293`, `cli.py:307`.
- **Category:** long function mixing levels.
- **Evidence:** each branch repeats "read the source, print JSON, warn if empty, print text, pick the exit
  code", in a slightly different order. The empty test is spelled twice:
  `if selection == Selection((), (), (), ()):` (`cli.py:293`) and
  `found = selection != Selection((), (), (), ())` (`cli.py:307`).
  The last branch falls through to a shared `return 0` (`cli.py:345-352`).
- **Proposed change:** one function per command (`cmd_ls(args) -> int`), bound with
  `parser.set_defaults(run=cmd_ls)`; `main` calls `args.run(args)`. One helper prints a document or a text
  and maps "found" to the exit code. Add `Selection.empty`.
- **Tests that guard it:** all of `tests/test_cli.py` goes through `main(argv)`; `test_f512` to `test_f515`
  for `doctor`; `test_f150_readme_names_every_command`.
- **Cost:** S. **Risk:** low.
- **Unblocks:** `graph`, `path`, `watch`, `diff`, `wait`.

### P11. An unexpected failure exits 1, the code for "found nothing" — CONFIRMED

- **Where:** `cli.py:355-368`, `cli.py:223-231`.
- **Category:** error handling, exit codes.
- **Evidence:** `main` catches two exceptions only: `except CliError` (2) and `except BrokenPipeError` (0).
  Run with a failing observer:
  `main raised RuntimeError -> the process exits 1 with a traceback`.
  Python exits 1 on an uncaught exception. ADR-028 gives 1 the meaning "found nothing".
  `KeyboardInterrupt` during `time.sleep(seconds)` (`cli.py:229`) also leaves as a traceback.
- **Why it matters:** `wait` and `diff` exist for scripts. A script cannot tell "no change" from "Cyclone
  failed to start".
- **Proposed change:** in `main`, catch `Exception`: print the traceback, then one `roslurk: ` line, and
  return 2. Catch `KeyboardInterrupt` and return 130. SPEC-cli line 198 states today's rule ("a stray
  `ValueError` stays a traceback"), so the spec changes first; no ADR changes.
- **Tests that guard it:** `test_f107_errors_exit_2`, `test_f117_ls_exit_codes`,
  `test_ls_into_closed_pipe_is_quiet`. New: one test with a raising `observe`.
- **Cost:** S. **Risk:** low.
- **Unblocks:** `watch`, `diff`, `wait` exit codes.

### P12. `dds_observer.py` holds seven concerns, and one class runs two threads on one lock — CONFIRMED

- **Where:** `dds_observer.py:56-88` and `122-127` (Cyclone config), `91-107` (discovery types), `110-119`
  (type hash), `130-158` (raw reader type), `161-226` (XTypes to `.msg`), `229-392` (taps), `394-447`
  (graph), `468-487` (QoS).
- **Category:** module boundary, state ownership.
- **Evidence:** `DdsObserver.__init__` sets 14 fields. Which thread owns which is in two comments only
  (`dds_observer.py:260-261`):
  ```python
  self._announced: dict[str, object] = {}  # DDS topic -> the XTypes type id its writer announces
  self._fetched: dict[object, type] = {}  # type id -> the reader type made from it; taps thread only
  ```
  The graph thread and the taps thread share three things: the participant, `_stop`, and `_announced`.
  `set_taps` shadows the imported function `ros_type` with a loop variable (`dds_observer.py:305`):
  `self._wanted = {topic: ros_type for topic, ros_type in wanted.items() if "/msg/" in ros_type}`
- **Proposed change:** four files. `dds_observer.py`: the participant, the graph thread, `_qos`.
  `dds_taps.py`: a `_DdsTaps` class that owns the lock, `_wanted`, `_taps`, `_fetched`, `_texts` and the taps
  thread; `DdsObserver.set_taps` and `tap_report` forward to it. `xtypes_msg.py`: `msg_texts` (pure, already
  fast-tested by F323). `dds_config.py`: `interface_config`, `pick_config`, `LOCALHOST_XML`.
  Inside `_poll_taps`, pull the bookkeeping into a pure function `plan_taps(wanted, open, announced) ->
  (drop, open)`, so the reopen rule has a fast test (P22).
- **Tests that guard it:** fast: `test_f12_pick_config`,
  `test_interface_config_binds_names_and_pings_localhost_for_lo`, `test_f302_type_hash`,
  `test_f316_the_reader_type_declares_no_field`, `test_f323_...`. Everything else is slow only: `test_s1`
  to `test_s9`, `test_s301`, `test_s302`, `test_s307`, `test_s310`. **The slow suite must run for this
  step.**
- **Cost:** M. **Risk:** medium; this is the code that broke on the owner's B2 twice.
- **Unblocks:** tap durability, the plot, schema 2 (`_qos`), a Discovery Server observer (it reuses the
  graph half with another config).

### P13. Three pieces decide "silent", and the fake observer skips one of them — CONFIRMED

- **Where:** `rates.py:7`, `rates.py:47-48`, `budget.py:127-135`, `fake_observer.py:78-79`.
- **Category:** one rule in several places.
- **Evidence:** `RateCounter` decides when a rate ends (`rates.py:47`):
  `elif self._before is not None and self._newest is not None and now - self._newest < STALE_SECONDS:`
  `_tap_state` turns that into a word (`budget.py:131`): `if state.hz is not None: return "counting"`.
  So `RateCounter` decides and `_tap_state` only names it. The fake observer computes its own rate and
  never uses `RateCounter` (`fake_observer.py:79`): `hz = script.hz if received >= 2 else None`.
- **What breaks without each:** without the `STALE_SECONDS` branch, a 0.1 Hz topic never shows a rate.
  With it, a stopped 100 Hz topic reads `counting` for 30 s (the landscape research measured about 100 Hz
  for 5 s, then 50.0 Hz). A fake scenario cannot show either, because its taps never stop.
- **Proposed change:** put the whole rule in `RateCounter.state` (return `hz` and a `stale` flag, with the
  new threshold in one constant). Let a fake `TapScript` carry an optional `until` second and feed a real
  `RateCounter`, so the fix has a fast test and a browser test.
- **Tests that guard it:** `test_f301_rate_counter`, `test_f309_states_of_a_tap`,
  `test_f303_fake_taps_follow_the_script_on_the_clock`, `test_f307_scenario_taps`.
- **Cost:** S. **Risk:** low. SPEC-observer R303 changes first.
- **Unblocks:** "a topic reads `silent` sooner than 30 s".

### P14. Host network facts and their rules are scattered over `scan.py`, `cli.py`, `address.py`, `text.py` — CONFIRMED

- **Where:** `scan.py:31`, `address.py:11`, `cli.py:60`, `text.py:178`; `scan.py:296`, `cli.py:167`;
  `scan.py:357-365`, `scan.py:393-403`; `cli.py:38-49`.
- **Category:** duplication.
- **Evidence:** the highest domain, four times: `MAX_DOMAIN = 232` (`scan.py:31`), `_MAX_DOMAIN = 232`
  (`address.py:11`), `int(value) <= 232` (`cli.py:60`), `"... on 233 domains ..."` (`text.py:178`).
  The interface order, twice: `scan.py:296`
  `key=lambda pair: (pair[1] not in physical, pair[1] != "lo", pair[1])` and `cli.py:167`
  `key=lambda n: (n not in physical, n != "lo", n)`.
  The `ss` line reader, twice, with the same field rule and the same pattern
  `r'\("([^"]*)",pid=(\d+)'` (`scan.py:362` and `scan.py:398`).
  `cli.dds_config` checks interface names against the host by calling into `scan` (`cli.py:46`).
- **Proposed change:** a `host.py` with `interface_names()`, `physical_interfaces()`, `interface_order()`,
  `read_addresses()`, `read_socket_table()` and one `ss_rows(text)` parser that both `port_holders` and
  `discovery_servers` use. `address.MAX_DOMAIN` is the one constant. `dds_config` moves next to
  `interface_config` (P12) and returns `ValueError`, which removes `_as_value_error` (`cli.py:171-179`).
- **Tests that guard it:** `test_f140_local_domains`, `test_f403_port_holders`,
  `test_f405_discovery_servers`, `test_f422_parse_addresses`, `test_f423_arrival_entry`,
  `test_f106_...`, `test_f424_...`, `test_f135_scan_command`, `test_f410_start`. Note: F424, F135, F143,
  F144, F404 and F406 patch `scan.read_addresses`, `scan.listen`, `scan.probe` and
  `scan.read_socket_table` by name, so they change with the move.
- **Cost:** S to M. **Risk:** low.
- **Unblocks:** a second transport's scan rows; less to read for a new developer.

### P15. `scan.py` and `scenario.py` carry fixture writers and one test-only function — CONFIRMED

- **Where:** `scan.py:506-545`, `scenario.py:85-155`, `scan.py:376-378`, `scan.py:439-503`.
- **Category:** test tooling in product code, near-dead code, long function.
- **Evidence:** `scan.fixture_result()` and `scan.main()` exist to write
  `tests/fixtures/scan_networks.json`; `scenario.generate_scenario`, `write_fixtures` and `main` write the
  other fixtures. `pixi.toml` runs both as `python -m roslurk.scenario ... && python -m roslurk.scan ...`.
  `local_domains` has no caller in `src/`; `scan()` uses `probed = tuple(sorted(holders))` (`scan.py:459`).
  `scan()` is 65 lines and passes state between closures in two dicts (`scan.py:460-461`):
  ```python
  state: dict = {"interfaces": (), "skipped": (), "start": time.monotonic()}
  probe_result: dict = {"sightings": []}
  ```
- **Proposed change:** move the fixture writers to `tools/write_fixtures.py` (next to `build_msgdb.py`) and
  point the `goldens` task at it. Split `scan.py` into `spdp.py` (the packet parser, pure) and `scan.py`
  (listen, probe, tranches, `scan`). Replace the two dicts with a small local class or a future for the
  probe thread.
- **Constraint to respect:** F140 (`test_f140_local_domains`) cites `local_domains`, and SPEC-scan names
  it 12 times. CONSTRAINTS.md forbids deleting a test, so keep the id: re-point F140 at
  `tuple(sorted(port_holders(text)))`, or keep the function.
- **Tests that guard it:** `test_f11_fixtures_regenerate_byte_equal`,
  `test_f408_scan_fixture_matches_its_generator`, `test_f130`, `test_f131`, `test_f132_cover`,
  `test_f133_tranches`, `test_f401`, `test_f402`, `test_scan_drops_its_own_probe_participants`.
- **Cost:** S to M. **Risk:** low.
- **Unblocks:** nothing directly; it shortens the two files a newcomer opens first.

### P16. The event loop does blocking work when a hub opens, closes or flushes — CONFIRMED path, PLAUSIBLE cost

- **Where:** `server.py:412-417`, `server.py:444`, `server.py:450`, `server.py:176`,
  `dds_observer.py:287-291`, `server.py:186-196`.
- **Category:** threading.
- **Evidence:** `_Hubs.join` runs in the socket handler and calls `self.opener(address)` then `hub.start()`
  with no executor; `DdsObserver.start` creates the Cyclone domain and participant there. `_close` and
  `_expire` call `hub.stop()`, which joins two threads (`dds_observer.py:289-291`):
  ```python
  for thread in (self._thread, self._taps_thread):
      if thread is not None:
          thread.join()
  ```
  The taps thread may sit in a type fetch of up to `FETCH_SECONDS = 2.0`. During that join no hub sends
  anything. Measured on the 300-node fixture: one `_flush` (assemble, two `to_wire`, the doctor message)
  takes **25.7 ms** on the loop; the snapshot text is 734 056 characters.
- **Not measured:** the real time of `start` and `stop` on a DDS domain (it needs the bench).
- **Proposed change:** `await loop.run_in_executor(None, ...)` around observer `start` and `stop` in
  `_Hubs`. For the flush, P1 removes one `to_wire` (5.5 ms) and P17 removes most of the doctor message's
  8.5 ms. Check the ring's memory before choosing what it stores: 734 kB of text per snapshot.
- **Tests that guard it:** `test_f411`, `test_f413`, `test_f420`, `test_f421`,
  `test_an_observer_that_fails_to_start_holds_no_domain`; slow `test_s403`, `test_s404`.
- **Cost:** S to M. **Risk:** medium (ordering between an executor call and a second `join` on the same
  domain must stay serial).
- **Unblocks:** smooth address switches; the ring.

### P17. A snapshot has no index, so each reader rebuilds its own — CONFIRMED

- **Where:** `text.py:74`, `text.py:130`, `text.py:242-245`, `query.py:127-141`.
- **Category:** missing abstraction, measured cost.
- **Evidence:** `finding_detail` builds the endpoint index of the whole snapshot for every finding
  (`text.py:242`):
  `ends: dict[str, Endpoint] = {e.id: e for t in snapshot.topics for e in (*t.publishers, *t.subscribers)}`
  Measured, 300-node fixture, 74 findings, 2749 endpoints: `diagnose` 0.77 ms; `finding_detail` for all
  findings **8.48 ms**. `by_id = {p.id: p ...}` plus a `label` closure appears three times (`text.py:74`,
  `130`, `245`). `describe` scans every topic's endpoints for one node.
- **Why it matters:** `graph` and `path` need "which nodes feed this node". Without an index each new
  command writes its own loops.
- **Proposed change:** a frozen `GraphIndex` built once per snapshot in `query.py`: `participant(id)`,
  `endpoint(id)`, `topics_out(node)`, `topics_in(node)`, `label(participant_id)`. `finding_detail`,
  `list_text`, `detail_text`, `describe` and the new `path` take it.
- **Tests that guard it:** `test_f125_describe`, `test_f126_show_text`, `test_f114_ls_text`,
  `test_f510_finding_detail_and_text`, `test_c501_diagnose_time`, `test_c101_ls_type_on_300_nodes`.
- **Cost:** S to M. **Risk:** low.
- **Unblocks:** `graph`, `path`.

### P18. Four words carry several meanings — CONFIRMED

- **Where:** see each line.
- **Category:** naming that misleads.
- **Evidence:**
  - **source**: the record `Source(transport, domain)` (`model.py:59`); the option `--source dds|fake:PATH`
    (`cli.py:122`); `Definitions.source`, a folder name (`messages.py:80`); `read_source(args)`, which
    returns a `Snapshot` (`cli.py:237`).
  - **start**: the `Start` message; `_Hubs.start`, the start hub; `_Hub.start()`, a method. Together
    (`server.py:575`): `hubs.start.start()`.
  - **watch**: the page message `watch` means "the topics in my canvas window" (`messages.py:30`). The
    `trace` slice adds `roslurk watch`, which means "print graph changes". The CLI help also says
    "the system to watch".
  - **socket / page**: `_Page` is "What one open socket asks for"; the hub has `sockets` and `pages`.
- **Proposed change:** `read_source` -> `read_snapshot`; `_Hubs.start` -> `start_hub`; `Definitions.source`
  -> `found_in` only if the wire may change (it is a wire field, so likely keep and note it). Decide the
  `watch` clash in the `trace` spec: rename the command (`follow`?) or accept it and say so in the terms
  table. Keep one of socket/page (P4 removes `sockets`).
- **Tests that guard it:** renames inside `server.py` and `cli.py` touch no test, except
  `test_f418_serve_modes` (it reads `options["start"]`, a `make_app` keyword that should stay).
- **Cost:** S. **Risk:** low. **Unblocks:** the `trace` spec.

### P19. Three records name "what we watch", with three formatters — CONFIRMED

- **Where:** `model.py:59-63`, `address.py:15-20`, `server.py:129-135`; `address.py:64-67`, `text.py:57-58`,
  `server.py:468-475`; `server.py:393-394`.
- **Category:** duplication, two words for one thing.
- **Evidence:** `Source(transport, domain)` has no interfaces, `Address(transport, domain, interfaces)` has
  them, and a hub holds a key string. Three functions print them: `format_address`, `source_label`
  (`text.py:58`: `return f"dds:{source.domain}" if source.transport == "dds" else source.transport`) and
  `_default_start` (`server.py:474`: `address = f"{observer.source.transport}:{observer.source.domain}"`).
  `join` parses the same text twice (`server.py:393-394`):
  ```python
  key = self.key_of(on)
  address = parse_address(on) if key != FAKE_KEY else None
  ```
- **Consequence today:** a snapshot dumped from `77:lo` says `{"transport":"dds","domain":77}`; the file
  does not say which interfaces it was read on. A recording inherits that gap.
- **Proposed change:** observers carry their `Address`; `Source` is derived from it for the wire. One
  formatter. Whether the wire `source` gains `interfaces` is a schema 2 question; list it there.
- **Tests that guard it:** `test_f101` to `test_f103`, `test_f410_start`, `test_f122_summary_small`,
  `test_f512_doctor_command`.
- **Cost:** S. **Risk:** low. **Unblocks:** recording header, Zenoh addresses.

### P20. The server tests wait on wall-clock constants — CONFIRMED

- **Where:** `server.py:48-50`, `tests/test_server.py:263`, `tests/test_server.py:595`.
- **Category:** tests, speed and flakiness.
- **Evidence:** `THROTTLE_SECONDS = 0.25`, `RATES_SECONDS = 1.0`, `SAMPLE_SECONDS = 0.1` are module
  constants; `make_app` takes `linger` and `busy_wait` but not these. Tests sleep through them:
  `await asyncio.sleep(2.2)  # two rounds of admit with nothing new`.
  The durations run shows the 15 slowest tests are all in `test_server.py` and add up to 16.7 s of the
  suite's 18.12 s (`test_f310` 2.96 s, `test_f414` 2.71 s, `test_f324` 2.20 s).
- **Proposed change:** pass the three intervals through `make_app` (keyword only, defaults unchanged) and
  let tests use 0.02 to 0.05 s. The ring and replay add more time-driven behaviour; inject the intervals
  before that.
- **Tests that guard it:** the same tests, with shorter waits.
- **Cost:** S. **Risk:** low. **Unblocks:** fast tests for the ring, replay and the plot.

### P21. Tests share helpers by copy and by importing each other — CONFIRMED

- **Where:** `tests/test_cli.py:75-81`, `tests/test_doctor.py:268-272`; `tests/test_cli.py:61`;
  `tests/slow/test_msgdb.py:13`; no `tests/conftest.py`.
- **Category:** test structure, brittleness under refactor.
- **Evidence:** the `no_network` fixture is defined twice, word for word. `FIXTURES`/`SMALL` paths are
  built in 10 test files. `test_cli.py` imports from another test module
  (`from tests.test_scan import IP_TEXT`), and `tests/slow/test_msgdb.py` imports five helpers from
  `tests.slow.test_end_to_end`. Five places replace `cli.observe` by name with a fixed signature, for
  example `tests/test_cli.py:287`:
  `monkeypatch.setattr(cli, "observe", lambda address, seconds, environ: empty_snapshot(address.domain))`
  so moving or re-signing `observe` (P1, P3) breaks them although behaviour is equal.
- **Proposed change:** `tests/conftest.py` with `fixtures_dir`, `small`, `big`, `no_network`,
  `empty_snapshot`; `tests/helpers.py` for `ManualObserver`, `TapObserver`, `next_text`, `watch`, `inspect`
  (the slow suite's `page_message` duplicates the last two). Give the CLI one documented seam for tests
  (`cli.read_snapshot` or the factory of P3) and patch only that.
- **Tests that guard it:** the suite itself; no id changes.
- **Cost:** S. **Risk:** low. Do it before P1 and P3.

### P22. The DDS observer's logic has no fast test — CONFIRMED

- **Where:** `dds_observer.py:334-369`, `dds_observer.py:407-447`, `dds_observer.py:468-487`;
  `tests/test_taps.py:11`.
- **Category:** test gap.
- **Evidence:** the fast suite imports three names from `dds_observer`:
  `from roslurk.dds_observer import _raw_type, msg_texts, type_hash`. Nothing fast covers `_qos` (QoS read
  by string prefix: `if text.startswith("Policy.Reliability.Reliable"):`), the tap open, drop and reopen
  rules, the "smallest GUID names the type" rule (`dds_observer.py:433-434`), or the claims kept for dead
  participants. A refactor of P12 passes `pixi run test` whatever it breaks.
- **Proposed change:** extract the pure parts and test them without a network: `_qos` on real
  `cyclonedds.core.Policy` objects (no participant needed); `plan_taps(...)` (P12); `announced_types(...)`
  from a list of `(guid, topic, type_id)`; `claims_of(...)`. Constructing Policy objects sends nothing, so
  the test-domain rule holds.
- **Cost:** S to M. **Risk:** low. **Unblocks:** P12, schema 2.

### P23. Rate states, refusal reasons and check names are bare strings, and the page repeats two lists — CONFIRMED

- **Where:** `budget.py:73`, `88`, `99`, `104`, `109`, `118`, `130-135`; `server.py:266-269`; `server.py:61`,
  `390-420`; `messages.py:58`, `messages.py:120`.
- **Category:** stringly typed protocol.
- **Evidence:** 23 source lines spell one of the eight rate states or four refusal reasons; the only list of
  valid values is a comment (`messages.py:58`):
  `state: str  # waiting, counting, silent, unmatched, over_budget, large, no_writer or off`
  The server branches on them by spelling (`server.py:269`):
  `rate = tap.bytes_per_s if tap and state in ("counting", "silent") else None`
- **Wire note for the web reviewer:** the page holds its own copies of two Python lists:
  `web/src/doctor.ts:17` repeats `CHECKS`, line 20 repeats the default set, and `web/src/view.ts` repeats
  the infrastructure names of `query.py:10-14`. The `doctor` message already sends `checks`; it could send
  each check's default and severity too, and the `start` message could send the infrastructure names.
- **Proposed change:** `typing.Literal` aliases (`RateState`, `RefusedReason`, `CheckName`) in
  `messages.py`, used in the dataclass fields and signatures. No runtime change; a type checker then
  catches a typo.
- **Tests that guard it:** `test_f309_*`, `test_f416_refusals`, `test_f305_server_messages`.
- **Cost:** S. **Risk:** none.

### P24. Small duplicates and leftovers — CONFIRMED

One line each; fix them in one mechanical pass.

- `cli.py:33-35` `default_domain` and `cli.py:59-62`: `resolve_address` validates `ROS_DOMAIN_ID` by hand,
  then calls `default_domain`, which parses it again. One function. F13 cites `default_domain`: keep the id.
- `cli.py:211` and `cli.py:348`: `print(f"export CYCLONEDDS_URI='{config}'")` twice, with plain quotes;
  `env_text` uses `shlex.quote` (`cli.py:160`). One helper. (Stdout for `serve`, stderr for `dump` is in
  SPEC-cli; keep.)
- `"rt" + topic` at `dds_observer.py:340`, `347`, `348` and `scenario.py:50`: the inverse of
  `names.classify_topic` has no function. Add `names.dds_topic(ros_name)`.
- `dds_observer.py:161` `_PRIMITIVES` and `definitions.py:21` `PRIMITIVES`: two lists of `.msg` primitives.
- `observer.py:36-45` `TapState` copies the three fields of `rates.Rate` (`dds_observer.py:319`); hold a
  `Rate`.
- `server.py:131`: `hubs: Callable[[], Iterable["_Hub"]] = tuple`; the default `tuple` reads as a type, it
  is "no other hub". P4 removes it.
- `fake_observer.py:26` and `scenario.py:82` both read and parse the scenario file.
- `text.py:186-190` `_vendor_counts` and `query.py:122` count vendors twice.
- `scan.py:503` reads `os.environ` directly; every other function takes `environ`.
- `server.py:170-177`: `stop()` returns the cancelled loops, but `_close` and `_expire` drop them
  (`server.py:444`, `450`); only `on_cleanup` awaits. Make `stop` return nothing and keep the loops on the
  hub for cleanup.
- **Cost:** S. **Risk:** low. **Tests:** `test_f13`, `test_f108`, `test_f142_env`, `test_f10_load_small`.

### P25. Every command imports Cyclone — CONFIRMED

- **Where:** `cli.py:14-19`, `scan.py:27`.
- **Category:** import boundary.
- **Evidence:** `cli.py:17`: `from roslurk.dds_observer import DdsObserver, interface_config, pick_config`.
  Measured: the pure modules import in 7 ms; `import roslurk.cli` adds 56 ms, 48 ms of it
  `roslurk.dds_observer`. `roslurk ls --from FILE` and `roslurk diff a b` need no DDS but fail without
  `cyclonedds`. The capability map already keeps `aiohttp` out this way ("`cli` imports `server.py` only
  inside `roslurk serve`").
- **Proposed change:** the factory of P3 imports the transport's module when it opens an observer. Then a
  Zenoh observer adds no import to the other commands.
- **Tests that guard it:** `test_c101_ls_type_on_300_nodes`. New: one test that `--from` runs with
  `cyclonedds` blocked in `sys.modules`.
- **Cost:** S after P3. **Risk:** low. **Unblocks:** Zenoh as an optional dependency.

---

## 3. Keep list

Leave these alone; a refactor should move them whole, not rewrite them.

- `names.py:10-33` — `classify_topic`, `ros_type`, `dds_type`: three pure functions, table-tested.
- `model.py:42-55` — `RawGraph` with `raw_graph()` sorting: equal content compares equal; the observers'
  change detection rests on it.
- `model.py:130-172` — `to_wire` / `from_wire`: a round trip with errors that name the field.
- `assemble.py:26-99` — `assemble` is pure and order-independent (F9). Long, but one level.
- `budget.py:49-124` — `admit` is a pure function of requests, topics, report and `Held`; the server only
  carries `Held` between rounds. This is the model for P1.
- `rates.py:19-50` — `RateCounter`: small, explicit about time, tested (only the stale rule moves, P13).
- `address.py:36-67` — `parse_address` / `format_address`: one place, round-trip tested.
- `messages.py:132-156` — `read_page_message`: strict, size-capped, never raises.
- `messages.py:22-122` — one frozen dataclass per message; `test_f306` keeps the spec in step.
- `definitions.py:48-114` — the type name comes from the snapshot, parts are checked for `..`, files are
  size-capped.
- `doctor.py:52-146` — each check is a pure function of a `Snapshot`; `check_near_name` indexes by delete
  keys. Only the registry around them changes (P7).
- `query.py:35-71` — `is_infrastructure`, `name_matches`, `select`: pure, shared by `ls` and `doctor`.
- `scan.py:126-234` — `parse_spdp`, `cover`, `_reach_groups`, `tranches`: pure, fed bytes and records in
  tests.
- `fake_observer.py:25-40`, `54-65` — clock injection and `poll()` let tests drive frames with no sleep.
- `server.py:478-492` — `make_app` takes `opener`, `scanner`, `env`, `budget` as arguments, so the server
  tests need no DDS and no child process.
- `server.py:78-112` — the scan runs as a child process, so its 233 sockets and probes never share the
  serve process.
- `server.py:369-435` — the `join` / `join_soon` / `leave` rules (busy, linger, give way) are subtle and
  covered by F411 to F421; restructure around them, do not rewrite them.
- `dds_observer.py:141-158` — `_raw_type`, the reader type with no field: each comment records a measured
  failure. Move it, do not "tidy" it.
- `dds_observer.py:56-84` — `interface_config` and its comments on `lo` pinging (ADR-041).
- `cli.py:70-81` — `_source_options` with `argparse.SUPPRESS`, so options work before and after the
  command (F119).
- Tests: ids in names; byte-level goldens (`test_f11`, `test_f408`); spec-in-step tests (`test_f22`,
  `test_f306`, `test_f517`, `test_f150`); the server tests go through HTTP and WebSocket only.

---

## 4. Target module map

Only the files that change. A file not listed stays as it is.

| Current | Proposed | Responsibility |
|---|---|---|
| `server.py` `_Hub._flush`, `cli.observe`, `scan.probe` loop | **`feed.py`** (new) | `SnapshotFeed` (raw graph in, numbered snapshot out, equal content dropped), `watch_for(observer, seconds)`; later `ReplayFeed` and the ring |
| `cli.py` observer construction, `cli.dds_config` | **`sources.py`** (new) | `open_observer(address, environ)`; imports a transport's module on demand |
| `server.py` (612 lines) | `server.py` | app, routes, `_Hubs`, `_Hub` (sockets, broadcast), `_TapDesk` (admission, rates, definitions, samples), `_Ledger` (budget across hubs). One file is fine once the classes are apart |
| `dds_observer.py` (487 lines) | `dds_observer.py` | participant, graph thread, `_qos`, discovery types |
| | **`dds_taps.py`** (new) | `_DdsTaps`: lock, taps thread, `_Tap`, `_raw_type`, `type_hash`, `plan_taps` |
| | **`xtypes_msg.py`** (new) | `msg_texts` |
| | **`dds_config.py`** (new) | `interface_config`, `pick_config`, `LOCALHOST_XML`, `dds_config` |
| `text.py` (302 lines) | `text.py` | terminal tables and lines only |
| | `messages.py` | every JSON document: `message`, `snapshot`, `scan`, `doctor`, `selection`, `summary`, and the page messages it holds now |
| | **`labels.py`** (new) | `plural`, `process_label`, `node_list`, `source_label` |
| `doctor.py` + `text.finding_detail` | `doctor.py` | `Check` records (run and detail together), `diagnose` |
| `scan.py` (545 lines) | `scan.py` | `listen`, `probe`, `tranches`, `scan` |
| | **`spdp.py`** (new) | `parse_spdp` and the port formula |
| | **`host.py`** (new) | interface names and order, `physical_interfaces`, `read_addresses`, `read_socket_table`, the `ss` row parser, `port_holders`, `discovery_servers` |
| `scan.fixture_result`, `scan.main`, `scenario.generate_scenario`, `scenario.write_fixtures`, `scenario.main` | **`tools/write_fixtures.py`** | fixture writers; the `goldens` task points here |
| `query.py` | `query.py` | plus `GraphIndex` |
| `cli.py` | `cli.py` | parser, `main`, one function per command. Split only if `trace` pushes it past about 500 lines |
| `observer.py` | `observer.py` | plus `TapSpec` |
| (none) | `tests/conftest.py`, `tests/helpers.py` | shared fixtures and fake observers |

The capability map's module table lists files per module, so it changes with each move
(`spec/capability-map.md`, "Modules").

---

## 5. Refactor order

Each step keeps `pixi run test` green. Steps 1 to 7 are behaviour-neutral. Specs cite function and file
names, so each move updates the spec's Design text in the same change (AGENTS.md: spec first).

1. **Test scaffolding (P21, P20).** `tests/conftest.py`, `tests/helpers.py`; the three intervals as
   `make_app` keywords. S. No source behaviour changes.
2. **Exit codes (P11).** SPEC-cli line 198 first, then `main`. S.
3. **Mechanical dedupe (P24, P23).** `names.dds_topic`, one `MAX_DOMAIN`, one interface order, `Literal`
   aliases, the export-line helper, `Selection.empty`. S.
4. **JSON in one module (P8).** Move `message`, `scan_json`, `doctor_json`; add `labels.py`; one suffix
   rule. Byte-level tests F305, F134, F407, F408, F511 guard it. S.
5. **CLI commands as functions (P10).** S. Do it before the `trace` spec is built.
6. **Check registry (P7).** `Check` records, `detail` per check, stable finding id. F511 must stay
   byte-equal unless the spec adds the id. S to M.
7. **`SnapshotFeed` and `watch_for` (P1).** Extract, then switch `_Hub`, `cli.observe`, `scan.probe`. M.
8. **Observer factory, `Address` on the hub, lazy imports (P3, P19, P25).** S to M.
9. **Split `_Hub` (P4)** into hub, tap desk and ledger; drop `sockets`. M.
10. **`TapSpec` (P5).** Through budget, hub and both observers. S to M. Run the slow suite.
11. **Fast tests for the DDS observer's pure parts (P22)**, then **split `dds_observer.py` (P12).** M. Run
    the slow suite (`pixi run -e bench test-slow`); this step is not safe on the fast suite alone.
12. **`host.py`, `spdp.py`, fixture writers to `tools/` (P14, P15).** S to M. Run the slow scan tests.
13. **With `trace`:** `GraphIndex` (P17), then `graph`, `path`, `diff`, `watch`, `wait` on top of steps 5
    and 7. Settle the `watch` name clash (P18) in the spec.
14. **With the silent fix:** the rule into `RateCounter`, fake taps on a real counter (P13).
15. **With `timeline`:** the hub takes snapshots (P2); the schema rule for files (P9, one ADR); executor
    around observer start and stop (P16); the ring and `ReplayFeed` in `feed.py`.
16. **With the plot:** the sample queue and the `stamp` field (P6).

Steps 1 to 6 are about three days and touch no threading. Steps 7 to 12 are about two weeks and are the
real foundation work. Steps 13 to 16 belong to their slices.
