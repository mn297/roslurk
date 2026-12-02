# Done tasks: `zenoh`

The tasks of the slice `zenoh` with no open box, written on 2026-12-02 when the slice's last builder task was
done. Tasks with an open box are in [../todo.md](../todo.md).

## `zenoh`: read an rmw_zenoh system as it runs

Specified 2026-12-01. The owner: "orchestrate full zenoh support for roslurk ... in bev_ws". The spec is R1100 to
R1103 in [../spec/SPEC-scan.md](../../spec/SPEC-scan.md), R1104 to R1117 in
[../spec/SPEC-observer.md](../../spec/SPEC-observer.md), R1118 and R1119 in
[../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md), R1120 in [../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md),
R1121 to R1124 in [../spec/SPEC-web.md](../../spec/SPEC-web.md) and R1125 to R1129 in
[../spec/SPEC-cli.md](../../spec/SPEC-cli.md); the steps and the rulings are in [plan.md](../plan.md), Phase 15.

A task marked **Bench: yes** needs the Zenoh bench: `rmw_zenohd` on 127.0.0.1:17447 and rmw_zenoh nodes on domain 71
(`pixi run -e bench python -m tests.slow.bench up --zenoh --domain 71`, Task 303). No test talks to port 7447, where
the owner's stack runs, and no task stops or restarts the stack's Docker container.

### Task 296: The ADRs, the specs, the plan and CONSTRAINTS.md hold `zenoh` (step `decisions`)

**Description:** The docs of the slice: CONSTRAINTS.md's Zenoh floor in its own commit, ADR-143 to ADR-154, the
requirements R1100 to R1129 with their tests in six specs, the old texts that said Zenoh is parked, Phase 15, these
tasks and START-HERE.md. The manifests that add `eclipse-zenoh` and `ros-jazzy-rmw-zenoh-cpp` go in with them. No
code changes. Bench: no.

**Acceptance criteria:**
- [x] CONSTRAINTS.md gains the Zenoh floor and the row "Read only on a Zenoh system", in a commit of its own.
- [x] ADR-143 (accepted, the owner) and ADR-144 to ADR-154 (proposed) are in the index; ADR-006, 007, 012, 026, 027,
  033, 052 and 058 carry a status line, and no Decision section changed.
- [x] No spec, plan row or todo row says Zenoh is parked, but as history.
- [x] The ids R/F/S/W/B/H/C 1100 to 1129 are used once each.
- [x] `NOTICE` names `eclipse-zenoh` (EPL-2.0 or Apache-2.0) as a third package that pip installs, since the
  manifests of this task add it.

**Verification:**
- [x] `pixi run test` passes with the docs alone.

**Dependencies:** none

**Files likely touched:** `CONSTRAINTS.md`, `docs/decisions/`, `spec/`, `tasks/plan.md`, `tasks/todo.md`,
`START-HERE.md`, `NOTICE`, `pixi.toml`, `pixi.lock`, `pyproject.toml`

**Estimated scope:** M

### Task 297: R1100, R1101 `zenoh:` addresses (step `address`)

**Description:** `parse_address` reads `zenoh:D`, `zenoh:D:HOST` and `zenoh:D:HOST:PORT`; `format_address` writes
them back; `zenoh_router` gives the router, `127.0.0.1:7447` by default. The reason `zenoh is not supported yet`
goes. F102 drops its `zenoh:73` case, and F107's first case moves to `zenoh:73:robot-pc:0`, so no fast test opens a
session. Bench: no.

**Acceptance criteria:**
- [x] Every Zenoh row of the address table parses as the table says, with the reason of Design for each invalid one.
- [x] `parse_address(format_address(a)) == a` for every Zenoh address of F1101.
- [x] No other module yet accepts a `zenoh:` address: `open_observer` raises `ValueError` for one until Task 299.

**Verification:**
- [x] `pixi run test`: F1100, F1101, F102 and F107 pass.

**Dependencies:** Task 296

**Files likely touched:** `src/roslurk/address.py`, `tests/test_address.py`, `tests/test_cli.py`

**Estimated scope:** S

### Task 298: R1104 to R1107 tokens become a raw graph (step `graph`)

**Description:** The pure part of `zenoh_observer.py`: `Token`, `parse_token`, `token_qos`, `token_graph`, and the
bound `TOKENS_MAX`. `tools/write_fixtures` writes `tests/fixtures/zenoh_tokens.txt` from the 64 bench keys with
fixed zids, and the 7000-token graph of C1107. Bench: no (the fixture's keys were recorded on 2026-12-01; the
builder records them again in Task 303 if they differ).

**Acceptance criteria:**
- [x] Each key of the Facts parses; every malformed key of F1104 gives None.
- [x] `token_qos` follows the table of R1105.
- [x] The snapshot of the fixture holds the five nodes, `/chatter`, `/add_two_ints` with its server and `/fibonacci`
  with its server, every participant `Zenoh`.
- [x] The module imports no `zenoh` at its top for these parts: the fast tests of this task run with no session.

**Verification:**
- [x] `pixi run test`: F1104 to F1107 pass. C1107 printed and recorded in SPEC-observer.

**Dependencies:** Task 296

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `tests/test_zenoh_observer.py`,
`tests/fixtures/zenoh_tokens.txt`, `tools/write_fixtures.py`

**Estimated scope:** M

### Task 299: R1108 to R1110 the session, `ZenohObserver` and `open_observer` (step `graph`)

**Description:** `session_entries` and `session_config` (client, shared memory off, no multicast scouting,
`connect/timeout_ms` 0); `ZenohObserver` with its thread, its liveliness subscriber, the 1 s retry of `open`, and
`answered`; `sources.open_observer` and `exclusive_key` for a `zenoh` address. The bench gains its router and its
Zenoh nodes here (Task 303 finishes it). Bench: yes.

**Acceptance criteria:**
- [x] The session config ignores `ZENOH_CONFIG_OVERRIDE` in roslurk's environment.
- [x] The stub session of F1109 records no token, publisher or queryable declaration.
- [x] `start` returns at once with no router; `stop` ends the thread within one retry.
- [x] `open_observer` imports `roslurk.zenoh_observer` only for a `zenoh` address; `exclusive_key` of `zenoh:80` is
  `zenoh:80`.

**Verification:**
- [x] `pixi run test`: F1108 to F1110 pass.
- [x] `pixi run -e bench test-slow -k "s1108 or s1109 or s1110"` passes; C1110's SIGKILL time recorded.

**Dependencies:** Tasks 297, 298

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `src/roslurk/sources.py`, `tests/test_zenoh_observer.py`,
`tests/slow/bench.py`, `tests/slow/test_zenoh.py`, `tests/conftest.py`

**Estimated scope:** M

### Task 300: R1118, R1119 the vendor `Zenoh` and the source `zenoh` (step `graph`)

**Description:** `assemble.participant` reads `roslurk.vendor` before the GUID table; `Source.transport` may be
`zenoh`, and `to_wire` and `from_wire` keep it. Bench: no.

**Acceptance criteria:**
- [x] A participant with `roslurk.vendor` reads that vendor; one without reads its GUID's vendor, as before.
- [x] The snapshot schema stays 2; F22 passes.

**Verification:**
- [x] `pixi run test`: F1118, F1119, F3 and F22 pass.

**Dependencies:** Task 298

**Files likely touched:** `src/roslurk/assemble.py`, `src/roslurk/model.py`, `tests/test_assemble.py`

**Estimated scope:** XS

### Task 301: R1125 to R1128 the default address, every command, `env`, and no router (step `graph`)

**Description:** `resolve_address` follows `RMW_IMPLEMENTATION=rmw_zenoh_cpp`; `serve` writes that address as
`shell`; `dump --on` and `serve --on` print no `CYCLONEDDS_URI` line for a Zenoh address; the empty-graph line says
whether a router answered; `env_text` prints the Zenoh lines; `labels.source_label` gives `zenoh:80`. Bench: yes for
S1109 and S1127 only.

**Acceptance criteria:**
- [x] `tests.helpers.ROS_SHELL` also names `ZENOH_CONFIG_OVERRIDE` and `ZENOH_SESSION_CONFIG_URI` (it already names
  `RMW_IMPLEMENTATION`), and the slow tests' shell fixture unsets those three and sets
  `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`, so a developer's shell does not turn a test's default address into
  `zenoh:` or point it at port 7447.
- [x] `roslurk env zenoh:80:robot-pc` prints three lines that `eval` accepts, and the hint on standard error.
- [x] The empty-graph line names `zenoh:80` and says whether the router answered; the exit code stays 1.

**Verification:**
- [x] `pixi run test`: F1125 to F1128, F107, F128, F129 and F142 pass.
- [x] `pixi run -e bench test-slow -k "s1109 or s1127"` passes.

**Dependencies:** Task 299

**Files likely touched:** `src/roslurk/cli.py`, `src/roslurk/labels.py`, `tests/test_cli.py`, `tests/helpers.py`,
`tests/conftest.py`, `tests/slow/test_zenoh.py`

**Estimated scope:** M

### Task 302: R1120 the doctor's QoS checks on a Zenoh snapshot (step `graph`)

**Description:** `check_reliability` and `check_durability` return nothing on a snapshot whose source is `zenoh`.
S1120 confirms on the bench that a best_effort publisher reaches a reliable `ros2 topic echo` on rmw_zenoh, the fact
the rule rests on. Bench: yes.

**Acceptance criteria:**
- [x] The DDS findings of F502 and F503 do not change.
- [x] If S1120 shows that the echo gets no message, stop: the rule is wrong, and ADR-152 goes back to the owner.

**Verification:**
- [x] `pixi run test`: F1120, F502 and F503 pass.
- [x] `pixi run -e bench test-slow -k s1120` passes.

**Dependencies:** Task 300

**Files likely touched:** `src/roslurk/doctor.py`, `tests/test_doctor.py`, `tests/slow/test_zenoh.py`

**Estimated scope:** S

### Task 303: R1106, R1111 the Zenoh bench and the footprint (step `graph`)

**Description:** `tests/slow/bench.py` gets `ZENOH`, `Bench.router()` and `up --zenoh`; S1106 compares the snapshot
with the `ros2` CLI on rmw_zenoh, and S1111 checks the CONSTRAINTS row "Read only on a Zenoh system" with no tap.
Bench: yes.

**Acceptance criteria:**
- [x] `python -m tests.slow.bench up --zenoh --domain 71` starts the router on 17447 and the five processes, and
  Ctrl-C stops all six.
- [x] The token set and `ros2 node list` are the same with and without the observer; the router's record lists the
  observer's session as `client`, and no session of a router the test did not start.
- [x] After the run, no bench process is left (`pgrep -f rmw_zenohd` prints nothing of the bench's).

**Verification:**
- [x] `pixi run -e bench test-slow -k "s1106 or s1111"` passes.

**Dependencies:** Task 299

**Files likely touched:** `tests/slow/bench.py`, `tests/slow/test_zenoh.py`, `spec/SPEC-observer.md` (the real
output)

**Estimated scope:** M

### Task 304: R1113, R1114 Zenoh taps through a ring (step `taps`)

**Description:** `ZenohObserver.set_taps` and `tap_report`: one plain subscriber per named `/msg/` topic, a
`RingChannel` of `TAP_DEPTH` or `LARGE_DEPTH`, drained by the `zenoh-taps` thread every `TAP_SECONDS`. The three
constants move to `observer.py`. The builder checks that the page decodes a Zenoh payload as it decodes a DDS tap's
bytes (the 4-byte header rule of SPEC-observer's Builder's rules). Bench: yes.

**Acceptance criteria:**
- [x] No tap has a `Callback` handler.
- [x] With a tap open, the token set is the one before (S1114, the CONSTRAINTS row).
- [x] While the drain is held for 5 s, `ros2 topic hz` on the 1000 Hz publisher stays above 90 % of its rate.
- [x] `dds_taps.py` reads the moved constants; its tests pass unchanged.

**Verification:**
- [x] `pixi run test`: F1113, F1114 and the taps tests pass.
- [x] `pixi run -e bench test-slow -k "s1113 or s1114"` passes; C1114 measured and recorded.

**Dependencies:** Tasks 299, 303

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `src/roslurk/observer.py`, `src/roslurk/dds_taps.py`,
`tests/test_zenoh_observer.py`, `tests/slow/test_zenoh.py`, `tests/slow/bench.py` (S1114's publisher needs the
KEEP_ALL history, which `Bench.pub` could not ask for), `spec/SPEC-observer.md` (C1114 and the measured rules)

**Estimated scope:** M

### Task 305: R1115 to R1117 the host and PID of a Zenoh process (step `processes`)

**Description:** `admin_links` reads the router's record, both `dst` forms; `host.read_tcp_table` and
`host.tcp_owners` read `ss -H -tnp`; `process_facts` sets `__Hostname`, `__Pid` and `__ProcessName`; the observer asks
`@/*/router` for new zids. The PID check runs on the bench, where every process is the tester's; on the owner's
stack no PID is the normal outcome (H1117, Task 311). Bench: yes.

**Acceptance criteria:**
- [x] `tcp_owners` reads `[::ffff:A.B.C.D]` as `A.B.C.D` and skips a line with no `users:` part.
- [x] A failed admin query or a missing `ss` gives no facts and no error.
- [x] On the bench the five participants carry this host, their `Popen` PID and their executable name, and the
  page's stale mark works for a killed Zenoh node (a manual look, recorded).

**Verification:**
- [x] `pixi run test`: F1115 to F1117 pass.
- [x] `pixi run -e bench test-slow -k s1117` passes.

**Dependencies:** Task 299

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `src/roslurk/host.py`, `tests/test_zenoh_observer.py`,
`tests/test_scan.py`, `tests/slow/test_zenoh.py`, `spec/SPEC-observer.md` (the measured facts, the 15-character name
`ss` prints, and the stale look)

**Estimated scope:** M

### Task 306: R1102, R1103, R1112 Zenoh rows in the scan (step `scan`)

**Description:** `router_graphs` reads every domain of one router in one query; `scan.router_look` calls it once,
before the listener joins, unless `--passive`; `zenoh_tranches` makes the rows; `not_checked` names
`Zenoh routers on other hosts or ports`. `tests/conftest.py` replaces `scan.router_look` with a stub that returns
`{}` for every fast test, and the slow shell fixture sets `ROSLURK_ZENOH_ROUTER=127.0.0.1:17447`. The not-checked
line changes in `tests/test_cli.py`, `tests/test_scan.py`, the fixtures `scan_networks.json` and `scan_early.ndjson`
where they hold a non-passive scan, and `web/e2e/systems.spec.ts`; no test is deleted. Bench: yes.

**Acceptance criteria:**
- [x] The first partial result holds the Zenoh rows (F1102, S1102).
- [x] With no router the scan's first line comes no later than with one, and no error shows.
- [x] A `--passive` scan asks no router and names `Zenoh` in `not_checked`.
- [x] One real output of the Zenoh bench is added to SPEC-scan's Zenoh section.

**Verification:**
- [x] `pixi run test`: F1102, F1103, F1112 and the old scan tests pass.
- [x] `pixi run -e bench test-slow -k "s1102 or s1112"` passes; C1102 measured and recorded.

**Dependencies:** Tasks 300, 305

**Files likely touched:** `src/roslurk/scan.py`, `src/roslurk/zenoh_observer.py`, `tests/test_scan.py`,
`tests/test_cli.py`, `tests/conftest.py`, `tests/fixtures/`, `tools/write_fixtures.py`, `tests/slow/test_zenoh.py`,
`tests/slow/test_scan.py` (`stream_scan` takes the scan's extra arguments), `spec/SPEC-scan.md`,
`spec/SPEC-observer.md`, `spec/capability-map.md`. `tests/test_cli.py` kept its expectations: each of its scans that
prints the not-checked line is `--passive`. The not-checked line of `web/e2e/systems.spec.ts` is left to Task 308.

**Estimated scope:** M

### Task 307: R1121 Zenoh hubs in `serve` (step `page`)

**Description:** A socket on `on=zenoh:...` opens a hub through `open_observer`; the exclusive key keeps it apart
from every other hub; taps, rates, samples and doctor findings run as for DDS; `/api/env` answers the Zenoh lines.
Bench: yes.

**Acceptance criteria:**
- [x] No `busy` refusal and no give-way involves a Zenoh hub but one of the same address.
- [x] A hub with no router shows the empty graph with the label `zenoh:80` and fills when a router starts
  (S1121 starts `serve` before the router: the five nodes came 1.5 s after the router started).

**Verification:**
- [x] `pixi run test`: F1121 and the hub tests pass.
- [x] `pixi run -e bench test-slow -k s1121` passes.

**Dependencies:** Tasks 301, 304

**Files likely touched:** `src/roslurk/server.py`, `tests/test_server.py`, `tests/slow/test_end_to_end.py` or
`tests/slow/test_zenoh.py`

**Estimated scope:** S

### Task 308: R1122 to R1124 the label, the Zenoh rows and a typed address in the page (step `page`)

**Description:** `wire.ts` takes the transport `zenoh`; `sourceLabel` gives `zenoh:80`; the systems list shows Zenoh
rows found by `router`; the address form stays DDS only. A browser test server `zenoh` on port 8788 reads
`tests/fixtures/scan_zenoh.json`; every Zenoh address it opens names `127.0.0.1:17447`. Bench: no.

**Acceptance criteria:**
- [x] The shell row matches a Zenoh tranche of its address.
- [x] A typed `zenoh:80:ro_bot` shows the server's refusal text.
- [x] No browser test opens a Zenoh address on port 7447: a fake-source `serve` opens every address but a demo
  with its scenario, and every Zenoh address the tests open names `127.0.0.1:17447`.
- [x] Added after a look at the owner's stack (R1130): a process with no PID reads its zid prefix, not the host, on
  the cards, the process frames, the legend and the panel; the host stays on the panel's second line.

**Verification:**
- [x] `pixi run web-test`: W1122, W1123 and W1130 pass.
- [x] `pixi run e2e`: B1123 and B1124 pass; B401 reads the new not-checked entry.

**Dependencies:** Task 307

**Files likely touched:** `web/src/wire.ts`, `web/src/names.ts`, `web/src/systems.ts`, `web/src/*.test.ts`,
`web/e2e/servers.ts`, `web/e2e/systems.spec.ts`, `tests/fixtures/scan_zenoh.json`, `tools/write_fixtures.py`

**Estimated scope:** S

### Task 309: R1129 the README, NOTICE, install section and CHANGELOG (step `docs`)

**Description:** The words of R1129, written with the behaviour: `zenoh:` addresses, the client session that
declares nothing, `RMW_IMPLEMENTATION` for the default, the `env` lines, the scan's router look and the new
not-checked entry, `rmw_zenoh_cpp` 0.2.13 on Jazzy as the one measured, and three runtime dependencies with
`eclipse-zenoh` (EPL-2.0 OR Apache-2.0). Until this task the README and the CHANGELOG stay as they are; `NOTICE`
changed in Task 296 with the manifests. F971 also checks the `eclipse-zenoh` range. Bench: no.

**Acceptance criteria:**
- [x] `NOTICE` still says three packages and names `eclipse-zenoh` and its licence (changed in Task 296).
- [x] The README's line "pip installs two packages with roslurk" (Linux aarch64) names three.
- [x] The section `Supported ROS 2 distributions` keeps the word `rmw_zenoh` (F1008).
- [x] The README's real outputs come from a run, not from the spec: the two DDS scan boxes and the Zenoh boxes
  were run again on the benches on 2026-12-02. The bench's `rmw_zenoh_cpp` is 0.2.11, not 0.2.13: the README names
  0.2.11 (the bench) and 0.2.13 (the owner's stack), and the `env` hint names 0.2.11 (R1127).
- [x] Builder B's open point: a scan that asked the router and found nothing says `found no DDS or Zenoh system`;
  `--passive` keeps `heard no DDS system` (R1131 in SPEC-cli).

**Verification:**
- [x] `pixi run test`: F1129, F971, F1008, F1131 and the README tests pass.

**Dependencies:** Tasks 301, 306, 308

**Files likely touched:** `README.md`, `NOTICE`, `CHANGELOG.md`, `tests/test_release.py`, `tests/test_readme.py`

**Estimated scope:** S

### Task 312: R1100, R1132 one address per router, and long numbers (step `review`)

**Description:** Two findings of the review of the slice's backend, both in `parse_address`. Every spelling of one
router was its own address, so `serve` opened one hub, thread and session per spelling (`zenoh:80`,
`zenoh:80:127.0.0.1`, `zenoh:80:127.0.0.1:07447`). And a domain or port of 5000 zeros and a digit passed the length
test and failed in `int()` with Python's digit-limit message. The entry now writes one form per router, and a number
loses its leading zeros before `int()`. Hubs with no page already stop 10 s after the last one; the pages bound the
hubs, so no count is added (SPEC-web, Server (R1121)). Bench: no.

**Acceptance criteria:**
- [x] `zenoh:80:127.0.0.1`, `zenoh:80:127.0.0.1:07447` and `zenoh:80` parse to one address; `zenoh:80:robot-pc:7447`
  to `zenoh:80:robot-pc`.
- [x] Four sockets on spellings of two routers open two hubs.
- [x] A long number in range parses by its value; one out of range gives the `bad address` reason.

**Verification:**
- [x] `pixi run test`: F1100, F1101, F1121 and F1132 fail before the change and pass after; 468 passed.

**Dependencies:** Task 309

**Files likely touched:** `src/roslurk/address.py`, `tests/test_address.py`, `tests/test_server.py`,
`spec/SPEC-scan.md`, `spec/SPEC-web.md`

**Estimated scope:** S

### Task 313: R1108, R1112 a port that speaks no Zenoh holds the look 1 s, not 10 s (step `review`)

**Description:** A review finding. `connect/timeout_ms` bounds the TCP connect only; once a port takes the
connection, `zenoh.open` waits Zenoh's open timeout of 10 s for the handshake. The scan's router look runs before the
listener, so a scan on a host whose 7447 is open but not Zenoh started 10 s late, and a page that named such an
address held the event loop in `observer.stop()`. The session gets `transport/unicast/open_timeout` 1000. Bench: no.

**Acceptance criteria:**
- [x] `session_entries` holds the sixth entry, and `session_config` reads it back as 1000.
- [x] On a loopback port that never writes, and on one that answers `HTTP/1.1 400`, `router_graphs` gives `{}`
  within 2 s.

**Verification:**
- [x] `pixi run test`: F1108 and the two new F1112 cases fail before the change (10.04 s each) and pass after
  (1.04 s each, three runs); C1102 recorded in SPEC-scan.

**Dependencies:** Task 312

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `tests/test_zenoh_observer.py`, `spec/SPEC-observer.md`,
`spec/SPEC-scan.md`

**Estimated scope:** XS

### Task 314: R1102 `ROSLURK_ZENOH_ROUTER` reads as an address's router part (step `review`)

**Description:** A review finding. `scan_router` split the variable at its last `:` with no check: `robot-pc` fell
back to `127.0.0.1:7447`, the live router the variable exists to avoid; `robot-pc:abc` raised a bare `ValueError`;
`x","tcp/evil:1` made a second endpoint in the config value; `[::1]:7447` and `h:99999` gave rows that
`parse_address` refuses. It now reads the value by `parse_address("zenoh:0:" + value)`. A value that names no router
asks none and logs a warning, as a bad `ROS_DOMAIN_ID` skips the quick look. The rows take the router's one address
(R1100). Bench: no.

**Acceptance criteria:**
- [x] `robot-pc` names `robot-pc:7447`, and its rows read `zenoh:71:robot-pc`.
- [x] The five bad values ask no router, give no Zenoh row, keep `Zenoh` in `not_checked` and log one warning.

**Verification:**
- [x] `pixi run test`: the new F1102 cases fail before the change (six of eight) and pass after; F1102, F1103 and
  the CLI scan tests pass.

**Dependencies:** Task 312

**Files likely touched:** `src/roslurk/scan.py`, `tests/test_scan.py`, `spec/SPEC-scan.md`

**Estimated scope:** XS

### Task 315: R1133 a DDS participant cannot name its own vendor (step `review`)

**Description:** A review finding. `assemble.participant` reads `roslurk.vendor` before the GUID table (R1118), and
`dds_observer._properties` passed every participant property on, so a DDS participant that announced
`roslurk.vendor` chose its vendor text. `_properties` drops every `roslurk.*` key. Bench: no.

**Acceptance criteria:**
- [x] A `Qos` with `roslurk.vendor`, `roslurk.x` and `__Pid` gives `__Pid` alone, and a Cyclone GUID reads
  `Cyclone DDS`.

**Verification:**
- [x] `pixi run test`: F1133 fails before the change and passes after; F1118 passes.

**Dependencies:** Task 300

**Files likely touched:** `src/roslurk/dds_observer.py`, `tests/test_dds_parts.py`, `spec/SPEC-observer.md`

**Estimated scope:** XS

### Task 316: R1104, R1113 one tap's bad key or failed undeclare stops no other tap (step `review`)

**Description:** Two review findings in the taps. `parse_token` accepted a name that unmangles to `//x`, `/x/` or
`/`; once a page named such a topic, its `declare_subscriber` raised `ZError` on every 20 ms poll, before the drain,
so no other tap was declared or drained and `tap poll failed` was logged 50 times a second. And the undeclare loops had
no `try`, so one failing `undeclare` left the rest declared until the session closed. `parse_token` refuses such a
name; each declaration has its own `try`, and a failed topic is remembered on its session; `_undeclare` goes on past
a failure. Bench: no.

**Acceptance criteria:**
- [x] The chatter key with the name `%%x`, `%x%`, `%` or `chatter` gives None.
- [x] With `//x` and `/zzz` wanted, `/zzz` gets its tap and reads, `//x` is tried once and warned once.
- [x] Taps whose `undeclare` raises leave the others undeclared, on a drop and at `stop`.

**Verification:**
- [x] `pixi run test`: the four new F1104 cases and the two new F1113 tests fail before the change and pass after;
  485 passed.

**Dependencies:** Task 304

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `tests/test_zenoh_observer.py`, `spec/SPEC-observer.md`

**Estimated scope:** S

### Task 317: R1115 to R1117, R1109 a Zenoh process is on this host only when this host holds its socket (step `review`)

**Description:** Two review findings in the process facts. An address alone said "this host": a `dst` on loopback
behind a loopback router, or on any IPv4 address this host has (172.17.0.1 on two Docker bridges), and `router_facts`
merged the records of every router that answered `@/*/router`, so in a layout of two routers a robot's loopback
process read as this host, and an unrelated local socket on the same port gave a wrong PID. And a record that was not
UTF-8 raised `UnicodeDecodeError` out of `router_facts`: the observer's tick failed with no retry, since the next tick
saw no change, and `router_graphs` raised into the scan. Now `admin_links` reads both ends of a link, `tcp_owners`
keys the table by (local, peer), `process_facts` claims this host only for a socket of that table, `router_facts`
keeps the attached router's record and turns any failure into no facts, `read_tcp_table` reads a table with a byte
that is not UTF-8 as no table, and a failed tick is tried again. Bench: S1117.

**Acceptance criteria:**
- [x] The bench keeps this host, the PID and the name of each process (S1117); the owner's stack keeps this host and
  no PID (`roslurk ls --on zenoh:80`: 38 nodes `on <host>`).
- [x] Another router's record names no process; a `dst` on an address this host has but no socket of its table gives
  that IP; the same local port toward another peer gives no PID.
- [x] A record that is not UTF-8, a table that is not UTF-8, and JSON nested 100 000 deep give no facts and no error;
  the graph still comes; a tick that fails after a change is tried again.

**Verification:**
- [x] `pixi run test`: the eight new or changed F1109, F1115, F1116, F1117 cases fail before the change and pass
  after; 489 passed.
- [x] `pixi run -e bench pytest tests/slow/test_zenoh.py -m slow -k "s1117 or s1112 or s1115"`: 2 passed.

**Dependencies:** Task 305

**Files likely touched:** `src/roslurk/host.py`, `src/roslurk/zenoh_observer.py`, `tests/test_scan.py`,
`tests/test_zenoh_observer.py`, `spec/SPEC-observer.md`, ADR-149

**Estimated scope:** M

### Task 318: R1109 one tick drains at most one FIFO's worth (step `review`)

**Description:** A review finding in `_watch`: its drain looped until `try_recv` gave None, so a sender that outpaced
the drain held the tick forever, grew `changes` without bound and delivered no graph. The drain now stops after
`TOKENS_MAX` samples, the FIFO's size, and leaves the rest for the next tick. Bench: no.

**Acceptance criteria:**
- [x] A liveliness subscriber that never runs dry gives the first graph within 2 s, after exactly `TOKENS_MAX`
  samples.

**Verification:**
- [x] `pixi run test`: the new F1109 test fails before the change (no graph in 2 s) and passes after; 490 passed.

**Dependencies:** Task 299

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `tests/test_zenoh_observer.py`, `spec/SPEC-observer.md`

**Estimated scope:** XS

### Task 319: R1110 a failed session opens another, and a late thread ends (step `review`)

**Description:** Two review findings in the observer thread's run. A failure after `zenoh.open`, such as a liveliness
`declare_subscriber` that raised, closed the session and ended the thread: nothing tried again, and `answered` stayed
true. And `start` cleared the one stop event, so after a `stop` whose 2 s join gave up, the earlier thread went on
with its old `on_change` beside the new one, and its way out stopped the new run's taps. Now the run goes back to
its retry loop after a failed session, each run waits on its own stop event, `start` takes the taps from a late
run's session, and `_stop_taps` stops only its own session's taps. Bench: S1110.

**Acceptance criteria:**
- [x] A session whose liveliness subscriber fails is closed, and a second opens after `RETRY_SECONDS` and delivers.
- [x] After a `stop` that gave up and a new `start`, the earlier thread delivers no more and closes its session; the
  new session keeps its tap.

**Verification:**
- [x] `pixi run test`: both new F1110 tests fail before the change and pass after; 492 passed.
- [x] `pixi run -e bench pytest tests/slow/test_zenoh.py -m slow -k "s1110 or s1109 or s1113"`: 3 passed.

**Dependencies:** Task 299

**Files likely touched:** `src/roslurk/zenoh_observer.py`, `tests/test_zenoh_observer.py`, `spec/SPEC-observer.md`

**Estimated scope:** S

### Task 320: R1134, R1135 a tap after a router restart, and a held tick (step `review`)

**Description:** The two questions the review could not check without the bench. Does a tap read again after the
router stops and starts? Yes: the first sample came 1.90 s after the router started again, then 100.2 Hz, with no new
`set_taps`. Does a full liveliness FIFO reach a publisher of the watched system? A publisher on another link, no: a
1000 Hz reliable KEEP_ALL `/zfast` kept 993.1 to 1000.1 Hz with the tick held. The sender of the burst, yes, and not
through the FIFO: the router holds a sender's link while roslurk's session receives its token samples, at a falling
rate (15 006 a second down to 3838, then about 1500). With roslurk's tick running, 30 000 token samples delayed the
sender's next 3000 messages 2 s, then 5 s on a second run; with no roslurk, not at all. With the tick held, 455 to
2999 of them reached another subscriber, and its `close` timed out in two runs. A thread that emptied the FIFO at once
did not change it (461 of 3000), so it was not kept: there is no fix in roslurk, and the owner has the question
(SPEC-observer, Known risks). The first version of S1135 asserted a full FIFO and every sample; in the checkpoint's
slow run it failed, as the samples of its first client were still coming 1 s after that client ended. Bench: yes.

**Acceptance criteria:**
- [x] S1134: the tap reads again at 100 Hz within 10 % after the router comes back.
- [x] S1135: a publisher on another link keeps 90 % of its rate while the tick is held; the observer reads all 30 000
  token samples after the release; the test prints what happened to the sender.
- [x] The numbers are in SPEC-observer's Facts, and the sender's stall in its Known risks and questions.

**Verification:**
- [x] `pixi run -e bench pytest tests/slow/test_zenoh.py -m slow -k s1134 -s`: passed, with the line of the Facts.
- [x] `pixi run -e bench pytest tests/slow/test_zenoh.py -m slow -k s1135 -s`: passed; its line: tokens 2.21 s, 2.14 s
  with the tick held; another subscriber got 2999 of 2999 messages, 2999 of 2999 with the tick held; `close` 0.02 s,
  then `close operation timed out!` after 10.28 s.

**Dependencies:** Task 304

**Files likely touched:** `tests/slow/test_zenoh.py`, `spec/SPEC-observer.md`

**Estimated scope:** M

### Task 310: Checkpoint `zenoh` (step `checkpoint`)

**Description:** Every suite, run and recorded in [plan.md](../plan.md), Phase 15. Bench: yes for the slow suite.

**Acceptance criteria:**
- [x] `pixi run test`, `pixi run web-build`, `pixi run web-test`, `pixi run e2e` and `pixi run -e bench test-slow`
  pass, with counts.
- [x] C1102, C1107, C1110 and C1114 hold numbers, or say why not.
- [x] No bench process is left, and `ss -tlnp | grep 17447` prints nothing after the slow run.

**Verification:**
- [x] The five commands, their last lines in Phase 15's checkpoint, run on 2026-12-02 after Tasks 312 to 320:
  `492 passed, 73 deselected in 23.00s`; `✓ built in 223ms`; `Tests  178 passed (178)`; `109 passed (2.1m)`;
  `73 passed, 2 warnings in 704.81s (0:11:44)`. The first slow run gave `1 failed, 72 passed` in 691.66 s: S1135,
  then new, counted the samples of its first client in the held window (Task 320); the second run passed.

**Dependencies:** Tasks 297 to 309 and 312 to 320

**Files likely touched:** `tasks/plan.md`, `tasks/todo.md`

**Estimated scope:** XS
