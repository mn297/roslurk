# Plan: roslurk

Source spec: [../spec/capability-map.md](../spec/capability-map.md). Open tasks: [todo.md](todo.md).

## The slices in order

A slice is one piece of work that ships and gets checked on its own. A slice keeps its name when the order changes.
`release` is the first public release, not the finished product; later work comes from Parked and from what users
ask for.

- `spikes`: discovery without rclpy, and the layout engine. Done.
- `skeleton`: graph model, DDS observer, server, web view model, layout and drawing; a browser draws a live graph of
  one DDS domain. Done.
- `find-and-look`: the CLI finds systems and prints their graph: `scan`, `env`, summary, `ls`, `show`, `--json`,
  `--from`. Built; open: H101 to H104 (Task 1).
- `clickable-graph`: the page folds groups, fades on a click, labels edges, follows the scheme, and works on real
  nodes; the wire schema is written down. Built; open: H1 to H4 (Task 14).
- `readable-graph`: every topic name and each node's key facts with no click: port cards, a process view, a settings
  panel, a topic table, a mini-map, a tile layout. Built; open: H201 and H202 (SPEC-web).
- `inspect`: a click on a node or topic opens a panel with live messages and rates; `serve` taps only the topics a
  page names. Built; open: H301 to H304 (Tasks 64, 88, 95).
- `networks`: `serve` opens on a systems list of what `scan` finds; one row per reach group; Discovery Servers and
  unread local domains named; port 8767. Built; open: H401 to H404 (Tasks 85, 93).
- `doctor`: `roslurk doctor` flags wiring mistakes with an exit code; the page marks and lists the same findings.
  Built; open: H501 and H502 (Task 107).
- `groundwork`: the glue code split along two design audits, the dot view deleted, a crash exits 2, one test checks
  the facts the page copies from Python. Done.
- `trace`: `graph` and `path` print who feeds what; `watch`, `diff` and `wait` report changes. Built; open: H701 and
  H702 (Task 152).
- `timeline`: each hub keeps a history; the page scrubs back to the graph before a node died; a node whose local
  process ended reads stale; `serve --record` and `--from`. Built; open: H801 and H802 (Task 171).
- `release`: `pip install roslurk` gives the tool and its page; PID and program of local nodes; input checks; demos,
  GIFs and the page's look. Built; open: below.
- `distros`: roslurk measured on the nodes of Humble, Iron, Jazzy, Kilted, Lyrical and Rolling; built-in definitions
  for four of them. Built; open: Tasks 228 to 238.
- `early-rows`: the scan reports its result so far and probes the shell's domain at once; `serve` streams partial
  results and remembers the last scan. Built; open: Tasks 254 to 257.
- `zenoh`: `zenoh:` addresses; a Zenoh observer that reads liveliness tokens through a client session that declares
  nothing; processes from the router's admin space; taps through a ring; Zenoh rows in the scan and the page; `env`
  lines. Built; open: the owner checks and ADR-144 to ADR-154 (Task 311).
- `service-call`: the page calls a service by hand: it writes the request as CDR, `serve` passes it to a Fast DDS,
  Cyclone DDS or rmw_zenoh server and passes the reply back (ADR-155). Also who calls whom: `graph --services` and
  `path --services`, the `no-server` check of `doctor`, and service lines in the page behind the `services` setting.
  Built; open: H1140 (Task 321).
- `goals`: a click on an action shows its live goals: id, status, start, duration (`goal-status`). The list fills at
  once from the status topic's stored array (`status-latched`). Each sample carries its writer's send time, and the
  message block shows a message's age from it (`message-age`). Under the goals: how many ran, how they ended, and
  their timings (`call-stats`). A goal over a limit reads slow and becomes a page finding (`slow-call`). Tasks 340
  to 345.
- `tf-tree`: a TF tab under the graph lists every transform in a tree table: kind, topic, rate, age, delay, writer,
  what feeds the writer, and the value. A TF tap keeps every sample and names each sample's writer (`tf-taps`).
  `serve` decodes the samples into one frame tree per hub and sends it each second (`tf-model`). The tab draws the
  tree, or the transforms grouped by writer (`tf-table`). The inspect panel explains a transform and who is
  responsible for it; the doctor list holds two writers, two parents, a second root and a stale transform; cards light
  and wear badges (`tf-who`). Task 351.
- `unitree-msgs`: the built-in set holds `unitree_api`, `unitree_go` and `unitree_hg` of upstream `unitree_ros2` at a
  pinned commit, so a Unitree robot's ROS 2 topics decode with no `--msgs`. Task 353.

### `release`: what is left

- `local-processes`: `show /talker --on 71` beside the bench names the `talker` binary (Task 212); the owner looks
  at the panel (Task 214).
- `publish`: the owner looks at the new screenshots (Task 188); the public repository lists only `main` and the
  version tags (Task 189); the trusted publisher, private vulnerability reporting, the PyPI page and the install check
  from PyPI (Task 191).
- `licences`: the upstream licence texts and holders of the 40 message packages (Task 193).
- The owner's word on the release rulings, the GIFs, the demos and the page's look (Tasks 192, 262, 266 to 294).
- What the release audit left open (Tasks 239 to 244); what the GIFs left open (Tasks 263 to 265).
- `macos`: CI on Linux and the owner's check H1238 (Task 322); the scan's network facts on a Mac are open (SPEC-scan,
  macOS).

## Risks

| Module | Live risk | Mitigation |
|---|---|---|
| `web`, `snapshot`, `cli` | The 300-node fixture is denser than a real graph (288 of 300 nodes on a cycle), so its numbers read pessimistic | H3 and H701 on a real system |
| `observer` | Polling 6000 endpoints every 200 ms is slow in Python; the cost at 300 nodes is not measured | C2 on the bench; ADR-010 names the fix |
| `observer` | A hard-killed node stays visible until its lease ends: about 20 s on Fast DDS, 10 s on Cyclone DDS | The stale mark on roslurk's own host (R810) |
| `observer`, `scan` | Other DDS traffic on test domains 71 to 73 | Tests assert on named nodes, not on totals, except S1 |
| `scan` | A host with more than 20 interfaces: a socket cannot join every one | Physical interfaces and `lo` join first; the listening line names the skipped ones |
| `scan` | `ss` output differs on another iproute2 version | `local_domains` is one pure function with a test; the not-checked line covers a missing `ss` |
| `scan` | A second host behaves differently | H104; the README says "tested on one host" |
| `scan` | Two temporary ports of one process pair by chance | A probe result with no participant adds no row |
| `cli` | Users script against the text layout | The README says scripts use `--json`; the JSON has a schema number |
| `cli` | A Fast DDS node's endpoints show before its name, so `watch` prints `?` lines | H702; a claim rule in `diff` is the fix |
| `cli` | A restart reads as `second process` for up to 20 s | `process gone` follows when the lease ends; the stale mark shortens it on roslurk's host |
| `observer`, `web` | A best-effort tap misses messages on a real network, so a rate reads low | The page says the rate is what roslurk receives (R326); H303 |
| `observer`, `web` | The tap caps fit one host over loopback; 4 MB/s is a guess | The caps are `serve` options; C301; H302 |
| `web` | The page's own RIHS01 code has a bug, so every checked decode is refused | W307 checks it against the bench install's hashes |
| `web`, `snapshot` | The history holds full snapshots: 65 MB for 1000 of 300 nodes | A count cap and a 128 MB cap (ADR-088); `--history 0` |
| `web` | A node in a container has a PID of another namespace, so it never reads stale | A PID counts only after `serve` saw it alive (ADR-091); not tested |
| `observer` | A burst of Zenoh token changes holds its sender while roslurk's session receives it | None in roslurk; SPEC-observer, Known risks (R1135) |
| `observer`, `web` | A call on a Fast DDS server takes the first reply after its request, which may answer another client | The reply reads `matched` false and the page names the other clients; SPEC-observer, Known risks |
| `web` | One press runs a service that moves the robot, and `serve` has no login | The owner's ruling (ADR-155); R953's warning on a non-loopback `--host` |
| `observer` | A reliable status tap that stops reading holds back the action server | A frozen reader held back no goal on the bench (Fast DDS, Cyclone, Zenoh); a freeze past the leases is not tested |
| `web` | A goal's running time counts on the page's clock, so a skew between the browser's host and the server's shifts it | SPEC-web, Goals, Known wrong cases |
| `observer` | A Zenoh sample's writer comes from a hash of its token key; a big-endian host and rmw_zenoh other than Jazzy 0.2.11 are not checked on the bench | SPEC-observer, Writer (R1244); ADR-164 |
| `server` | A busy `/tf` costs Python one decode per sample; the cost at 50000 samples/s is not measured | C1115 in Task 348 |

## Parked

These have no design and no date. Promote one by adding a slice.

- A Fast DDS super-client observer that reads a system behind a Discovery Server (ADR-062).
- Two systems on one domain open at once in one `serve`, one child process per address (ADR-059).
- Styles B and C of ADR-043: a linked topic as its own named pill, and one line per node pair (ADR-051).
- More QoS policies in the snapshot for `doctor`: deadline, liveliness kind and lease, ownership (ADR-074).
- More `doctor` checks: a reader whose writer runs on another domain the scan sees; a service client with no server;
  one type name with two definitions. A `doctor` line in the bare summary. An ignore file (ADR-073).
- An expected-versus-actual graph check (`roslurk check`), with a failing exit code for CI.
- Topic rates in the CLI; greenwave_monitor already does this, and roslurk may hand over to it (ADR-034).
- A ROS package and a `ros2` verb, next to the standalone program.
- A terminal dashboard.
- Process stats (CPU, memory) for local nodes.
- An action goal sent from the page; a service call from the command line.
- Longer paths than the shortest in `path`; a hold-back for a flapping node in `watch`; `wait` for a subscriber.
- A per-host agent for process info on remote machines.
- Bag or trace replay.
- `roslurk tf`: the TF tree in the terminal, and the TF checks in `roslurk doctor`.
- Rust backend.

## How to build

### Commands

Run every command from the repository root. Set up with pixi only: no conda, no system Python, no pip, no global
npm install.

| Check | Command | Expected |
|---|---|---|
| The environment installs | `pixi install && pixi run web-install` | exit code 0 |
| Fast Python tests pass | `pixi run test` | every test passes |
| Web unit tests pass | `pixi run web-test` | every test passes; no expected fail is left |
| Types check | `cd web && pixi run npx tsc --noEmit` | no output |
| The page builds | `pixi run web-build` | `web/dist/index.html` exists |
| Browser tests pass | `pixi run e2e` | every test passes; it builds the page first |
| Slow tests pass on real nodes | `env -u CYCLONEDDS_URI pixi run -e bench test-slow` | every test passes |
| One distribution's tests pass | `env -u CYCLONEDDS_URI pixi run test-distro humble` | every test passes; domain 73 |
| The release builds | `pixi run -e release build` | `check_dist: 0 problems` |
| Fixtures match the generator | `pixi run goldens`, then `git diff --stat tests/fixtures` | no change |
| No bench process is left | `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp\|action_tutorials_cpp)"` | `0` (the bracket keeps `pgrep` from counting its own shell) |
| The backend imports no ROS | `grep -rnE "import (rclpy\|rosidl\|rcl_)" src/` | no line |
| No personal address is committed | `git log --format='%ae %ce' \| sort -u` | only `mn297@users.noreply.github.com` |
| No `--domain` or `--iface` option exists | `git grep -n "\-\-domain\|\-\-iface" -- src` | no line |
| The summary fits a screen | `pixi run roslurk --from tests/fixtures/snapshot_300.json; echo $?` | at most 20 lines; `0` |
| `ls` filters | `pixi run roslurk ls '/topic_1*' --type PointCloud2 --from tests/fixtures/snapshot_300.json \| head -1` | `TOPICS 25` |
| `show` prints one block | `pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json` | a `topic /chatter` block |
| No match exits 1 | `pixi run roslurk ls nosuch --from tests/fixtures/snapshot_small.json; echo $?` | `1` |
| `graph` prints who feeds what | `pixi run roslurk graph /perception --from tests/fixtures/snapshot_small.json` | 3 nodes, 2 links; `0` |
| `path` finds a path | `pixi run roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json` | `2 hops  1 path`; `0` |
| `diff` of equal snapshots exits 0 | `pixi run roslurk diff tests/fixtures/snapshot_small.json tests/fixtures/snapshot_small.json; echo $?` | one header line of zeros; `0` |
| `watch` refuses a file | `pixi run roslurk watch --from x; echo $?` | the `--from does not apply` line; `2` |
| `wait` gives up | `pixi run roslurk wait /nosuch --on 71 --timeout 2; echo $?` | the `still missing` line; `1` |
| The passive scan runs | `pixi run roslurk scan --seconds 3 --passive; echo $?` | a table or only the not-checked line; `0` or `1` |
| `--record` never overwrites | `pixi run roslurk serve --on 71 --record README.md; echo $?` | the `README.md exists; name a new file` line; `2` |
| A past snapshot answers by `seq` | `pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8792`, then after 4 s `curl -s 'http://127.0.0.1:8792/api/snapshot?seq=1'` | the first frame's snapshot, 5 nodes |

Start the bench by hand (a Fast DDS talker and a Cyclone listener; Ctrl-C or `kill` stops them). `--zenoh` starts
the Zenoh bench: `rmw_zenohd` on 127.0.0.1:17447 and rmw_zenoh nodes:

```sh
pixi run -e bench python -m tests.slow.bench up --domain 71
pixi run -e bench python -m tests.slow.bench up --zenoh --domain 71
```

Serve the fake source or a bench domain on the demo port:

```sh
pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767
pixi run roslurk serve --on 71 --port 8767
```

### Rules

1. Bench nodes run on domains 71, 72 and 73 only; the distro tests use 73. Never start a node or a participant on
   domain 0 (the owner's live simulation) or 77 (the owner's b2 simulation, bound to `lo`). `roslurk scan` may
   observe any domain, since it is read-only; tests assert on domains 71 to 73 only. Stop only the processes the
   tests started. When several agents share the machine, run bench commands under the one shared bench lock
   (`flock`).
2. No test talks to port 7447, where the owner's Zenoh router runs, and nothing stops or restarts the stack's Docker
   container.
3. Demos use port 8767; the owner's `foxglove_bridge` holds 8765. The browser tests start their own servers on
   8797 to 8799; the install check serves the fake source on 8791.
4. Every command that starts ROS or DDS processes runs with `CYCLONEDDS_URI` unset (`env -u CYCLONEDDS_URI`).
5. Write tests first, see them fail, then write the code. Keep every test id and requirement id
   ([../CONSTRAINTS.md](../CONSTRAINTS.md)).
6. Touch only the files that the task names. If a task needs another file, write the reason under the task first.
   `pixi.lock` and `web/package-lock.json` are always allowed; commit them.
7. After `npm install` changes `web/package-lock.json`, or a `msgdb` feature of `pixi.toml` changes, run
   `pixi run web-install` and `pixi run notices`, and commit `THIRD_PARTY_NOTICES.md`; F906 fails until
   then. A change to what the wheel holds runs `pixi run -e release build` again: `tools/check_dist.py` is the gate.
8. If a check fails twice for the same cause, stop and report with the output. Do not weaken a test or a threshold.
9. Write code comments and docstrings as present facts about the code. Do not cite a spec, a task, a step or a date
   in them.
10. Do not run an owner check (an H id) yourself, and never check its box. Prepare the commands and hand over.
11. Git identity and every author field: `mn297` and `mn297@users.noreply.github.com`. Before each commit, check that
    the staged diff holds no other address, no real host name and no user name. In output pasted into a doc,
    replace the host name with `robot`.

### Resume and record

- A fresh session reads [todo.md](todo.md) and starts at the first unchecked box.
- Check a box only after you saw the output that proves it. When a task's last box is checked, delete its block.
- Write a measured number into its spec only when a test or the code depends on it.
- Write a ruling (a call the spec did not make) under its task, with its cost if wrong. A ruling that binds later
  work gets a new ADR id in [../DECISIONS.md](../DECISIONS.md).
- Commit after each task passes its verification.
- At a checkpoint, report the test counts, the measurements, every ruling with its cost if wrong, and the owner
  commands with the result you expect for each.
