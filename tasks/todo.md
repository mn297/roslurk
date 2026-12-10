# Todo: roslurk

The open tasks only. The slices, risks, parked work and how to build are in [plan.md](plan.md). Each task names the
spec that holds its rules; read them there.

- Check a box only after you saw the output. Never check an `(owner)` box or an H box yourself.
- When a task's last box is checked, delete its block; git keeps the history.
- A failed owner check becomes a new task here.
- The owner's verdict on an H check goes under its box here, as "pass" or "fail" with the reason.
- `readable-graph`'s owner checks H201 and H202 have no task; SPEC-web holds them.
- The next free task number is 354.

## `find-and-look`

### Task 1: Owner checks H101 to H104

On the owner's b2 simulation: domain 77, bound to `lo`, about 25 nodes and 48 topics. Replace 77 with the domain
H101 prints if it differs. The builder prepares and stops; each command writes a file the next session reads.

- [ ] (owner) H101 (R132 to R134): `pixi run roslurk scan -v > /tmp/roslurk-h101.txt 2>&1`. Expected: a row for b2's
  domain whose address ends in `:lo`, found by `probe`, with about 10 processes.
- [ ] (owner) H102 (R114, R119 to R122):
  `(pixi run roslurk --on 77:lo; pixi run roslurk ls --on 77:lo; pixi run roslurk show /joint_states --on 77:lo) > /tmp/roslurk-h102.txt 2>&1`.
  Expected: about 25 nodes and 48 topics; a hidden line with about 190 services; who talks to whom readable from the
  topic rows.
- [ ] (owner) H103 (R135): in a b2 workspace shell on `rmw_cyclonedds_cpp` with no `CYCLONEDDS_URI`, where `REPO` is
  this repository: `eval "$(pixi run --manifest-path REPO/pixi.toml roslurk env 77:lo)"; ros2 node list > /tmp/roslurk-h103.txt 2>&1`.
  Expected: the node names of b2, the same set as H102.
- [ ] (owner, optional) H104 (R127), with a second machine running a ROS node:
  `pixi run roslurk scan -v > /tmp/roslurk-h104.txt 2>&1`. Expected: a row with 2 hosts, or a row for the other
  machine's domain.
- [ ] Verify: the next session reads the four files and writes "pass" or "fail", with the reason, under each H box.
- [ ] Verify: the owner confirms each verdict.
- [ ] H101, H102 and H103 pass; H104 passes or is skipped.
- [ ] Then plan.md, START-HERE and the `cli` row of the capability map mark `find-and-look` done.

## `clickable-graph`

### Task 2: Decide the layout rule

The rule is ADR-042: containers of groups stand in data-flow columns (W14 at 3.0%).

- [ ] (owner) Verify: the owner approves the text of ADR-042.

### Task 10: R42 theme and screenshots

- [ ] Verify: the builder looks at B8's four screenshots and fixes any overlapping or unreadable label.

### Task 14: Owner checks H1 to H3

The checks cover R36 to R43 and R45 by hand (SPEC-web). Every `serve` here passes `--port 8767`: `foxglove_bridge`
holds 8765.

- [ ] (owner) H1 (R45): from a fresh clone, follow the README: `pixi install && pixi run web-install && pixi run
  web-build`; `pixi run -e bench python -m tests.slow.bench up --domain 71` in one shell; `pixi run roslurk serve --on
  71 --port 8767` in another, then open http://127.0.0.1:8767. Expected: `/talker` and `/listener` linked by
  `/chatter`.
- [ ] (owner) H2 (R36 to R42): open groups, select elements and switch the scheme on
  `pixi run roslurk serve --source fake:tests/fixtures/scenario_300.json --port 8767`, and judge the layout. Expected:
  "look accepted" or a list of what is ugly.
- [ ] (owner) H3 (R43): `pixi run roslurk serve --on 77:lo --port 8767` on the b2 simulation; compare with
  `ros2 node list`; record the layout time from `window.__roslurk` and whether the groups help.
- [ ] Verify: one verdict line per H check here.
- [ ] If H2 says "look accepted": plan.md and START-HERE mark `clickable-graph` done.

## `inspect`

### Task 64: Owner checks H301 to H303

The commands and expected results are in SPEC-web, Owner checks (`inspect`).

- [ ] (owner) H301: the panel and the messages match `ros2 node info` and `ros2 topic echo --once`; look verdict.
- [ ] (owner) H302: rates within 5% of `ros2 topic hz`; one best-effort subscription while a topic is open, none
  10 s after.
- [ ] (owner, optional) H303: two rates on a second host recorded.
- [ ] Verify: the owner's verdicts on H301 and H302 are written here.

### Task 88: R334 a tap reads a topic of any message type

The tap's reader type declares no field, because Cyclone drops a sample that does not fit the reader's type.

- [ ] (owner) On the live sim, a clicked topic with a Header shows its message, and the terminal prints no
  `deserialization` line.

### Task 95: R340 and R341 the page decodes with the type the writer announces

- [ ] (owner) H304, after the `dds_observer.py` split too: on the live B2, `/lowstate` and `/sportmodestate` show
  live decoded messages; each reads `exact: the type the writer announces`; `path_point` has 10 entries.

## `networks`

### Task 67: The `networks` ADRs

- [ ] (owner) ADR-063, the default port 8767, accepted or changed.

### Task 93: R435 to R437 an address may name one IPv4 address

- [ ] (owner) H404, after the `dds_observer.py` split too: on the B2's wire, the scan row reads
  `dds:0:192.168.123.222`, and its graph shows the robot's topics.

### Task 90: R335 to R337 a built-in message database; `--msgs` takes an install folder

- [ ] (owner) On the live system, the types of its topics are found with no `--msgs` and no ROS install. From
  `~/b2_ws`, with the live system on domain 0 (use `--on 0:lo` if it binds `lo`):

  ```sh
  cd ~/b2_ws && pixi run --manifest-path ~/rosgraph-best/pixi.toml roslurk ls --on 0 --all --json | pixi run --manifest-path ~/rosgraph-best/pixi.toml python -c 'import json, sys, pathlib; from roslurk.definitions import builtin_types, find_definitions; sel = json.load(sys.stdin); db = builtin_types(); robot = pathlib.Path.home() / "b2_ws/.pixi/envs/default/share"; types = sorted({t for topic in sel["topics"] for t in topic["types"] if "/msg/" in t}); found = [t for t in types if find_definitions(t, [], {}).source]; hashes = [json.loads(p.read_text()) for t in found if (p := robot / t.split("/")[0] / "msg" / (t.split("/")[2] + ".json")).exists()]; same = sum(next(x["hash_string"] for x in d["type_hashes"] if x["type_name"] == d["type_description_msg"]["type_description"]["type_name"]) == db[d["type_description_msg"]["type_description"]["type_name"]]["hash"] for d in hashes); print(f"{len(types)} message types on the live system; {len(found)} found with no --msgs and no ROS install"); print(f"hash cross-check against b2_ws env: {same} equal, {len(hashes) - same} differ"); print("not found:", *[t for t in types if t not in found], sep="\n  ")' > /tmp/roslurk-msgdb-check.txt 2>&1
  ```
  Expected in `/tmp/roslurk-msgdb-check.txt`: every `control_msgs`, `controller_manager_msgs`, `pal_statistics_msgs`,
  `moveit_msgs`, `std_msgs`, `sensor_msgs` and `tf2_msgs` type found; `0 differ`; under `not found` only vendor or
  simulator types such as `unitree_go/...` or `ros_gz_interfaces/...`.

### Task 85: Owner checks H401 to H403

The commands and expected results are in SPEC-web, Owner checks (`networks`).

- [ ] (owner) H401: the list, the `dds:77:lo` row, its graph, `Systems`, and `ros2 node list` from the copied lines;
  look verdict.
- [ ] (owner, optional) H402: two rows on domain 77.
- [ ] (owner, optional) H403: the unread line and two server lines.
- [ ] Verify: the owner's verdicts are written here.

## `doctor`

### Task 96: The `doctor` spec and its ADRs

- [ ] (owner) The `doctor` docs are reviewed: SPEC-doctor and the doctor rules of SPEC-web.

### Task 107: Owner checks H501 and H502

The commands and expected results are in SPEC-doctor (H501) and SPEC-web, Owner checks (`doctor`) (H502).

- [ ] The builder runs `pixi run roslurk doctor --on 0` and, while b2 runs, `--on 77:lo`, read-only, and pastes the
  output here for H501. Neither system was up at the last try: both printed `nothing seen ... in 4 s` and exit 2.
- [ ] (owner) H501: each line reads clearly; no finding is wrong or missing.
- [ ] (owner) H502: keep or drop per field, and the default of `doctorMin`.
- [ ] Verify: the owner's verdicts on H501 and H502 are written here.

## `trace`

### Task 137: The `trace` and `timeline` specs and their ADRs

- [ ] (owner) The `trace` and `timeline` docs are reviewed: SPEC-cli, SPEC-snapshot and the timeline rules of
  SPEC-web.

### Task 152: Owner checks H701 and H702

The builder runs `graph`, `path`, `watch` and `diff` on the owner's live system, read-only, and hands the output
over. The commands and expected results are in SPEC-cli (H701, H702).

- [ ] (owner) H701: each link is true, none is missing, and the text reads clearly at this size.
- [ ] (owner) H702: one line per thing the owner did; the restart wording reads right; `diff` exits 1 on the owner's
  change.
- [ ] Verify: the owner's verdicts on H701 and H702 are written here.

## `timeline`

### Task 171: Owner checks H801 and H802

The owner kills a node on the bench, scrubs back, and ticks each field of the group `Timeline` on live data. The
commands and expected results are in SPEC-web, Owner checks (`timeline`).

- [ ] (owner) H801: a mark when the talker leaves; a click shows the graph after it left, the left arrow the graph
  with the talker (R1049); Esc returns to live; keep or drop per field of the group `Timeline`, and each default.
- [ ] (owner) H802: within 2 s of the `kill -9` the talker's card reads `process ended, still announced`; the verdict
  on the stale look.
- [ ] Verify: the owner's verdicts are written here.

## `release`

### Task 322: R1236 to R1239 roslurk on a Mac

SPEC-scan, macOS. Built: pixi locks `osx-arm64`; `lo` binds `lo0`; the listener sets `SO_REUSEPORT`; the legend
component is `LegendPanel.tsx`, as a Mac read `./Legend` as `legend.ts`.

- [ ] CI's fast tests, `web-test`, `web-build` and the release build pass on Linux.
- [ ] (owner) H1238 on the owner's Mac, and the macOS rulings of SPEC-scan.

### Task 188: New screenshots without this machine's interface names

- [ ] (owner) Verify: the owner looks at `docs/shots/networks/systems-dark.png`, `systems-light.png` and
  `refused-light.png`.

### Task 189: Publish from a new repository with one commit

The public repository `mn297/roslurk` holds one commit per published tree (`tools/publish_snapshot.py`, R987,
ADR-119). A forced orphan push to an old repository would keep its pull-request refs, so it is not an option.

- [ ] The push names `main` and the tag only, never `--all` or `--mirror`: `git ls-remote NEW_URL` lists
  `refs/heads/main` and `refs/tags/vX.Y.Z` and nothing else, no `refs/pull/*`.

### Task 191: Upload to PyPI and make the repository public

The owner's steps; the builder has no PyPI account and must not push.

- [ ] (owner) The name `roslurk` is free on PyPI, or the owner picks another and ADR-076 is superseded.
- [ ] (owner) PyPI has a trusted publisher: owner `mn297`, repository `roslurk`, workflow `publish.yml`, environment
  `pypi`; the repository has an environment `pypi`.
- [ ] (owner) Private vulnerability reporting is on in the repository settings, so the link of `SECURITY.md` works.
- [ ] The repository is public, after Tasks 188 and 189.
- [ ] A version tag is pushed; the publish workflow is green and uploads to PyPI; the version's PyPI page shows the
  README with working links.
- [ ] On a machine with no checkout, `pipx run roslurk --version` prints the version, and the install check of
  SPEC-cli passes on the wheel from PyPI.
- [ ] On Linux aarch64, `pip install roslurk` is tried once, and the README's note says what happened.
- [ ] Verify: the install check, with its real output written into SPEC-cli.

### Task 192: The owner's word on the release rulings

- [ ] (owner) ADR-100: Apache-2.0 or MIT; the version 0.1.0; the holder line "The roslurk authors".
- [ ] (owner) ADR-101: the build hook.
- [ ] (owner) ADR-102: the build task and trusted publishing.
- [ ] (owner) The builder's rules for `release` in SPEC-cli, each kept or changed.
- [ ] Verify: each ADR reads Accepted in DECISIONS.md, or a new ADR supersedes it. MIT also changes `LICENSE`,
  `NOTICE`, `pyproject.toml`, `README.md`, `tools/build_notices.py` and `THIRD_PARTY_NOTICES.md`.

### Task 193: The licence texts and holders of the 40 message packages

The RoboStack install holds no licence file for a message package, so the notices give each `package.xml`'s licence
and no holder. Eleven declare a plain `BSD`: `ackermann_msgs`, `controller_manager_msgs`, `geographic_msgs`,
`gps_msgs`, `map_msgs`, `moveit_msgs`, `object_recognition_msgs`, `octomap_msgs`, `pcl_msgs`, `tf2_msgs`,
`unique_identifier_msgs`.

- [ ] For each of the 40 packages, the upstream `LICENSE` at the packaged version is read and written into a data
  file that `tools/build_notices.py` reads.
- [ ] Each of the eleven `BSD` packages has its exact SPDX id; the expression in `pyproject.toml` follows.
- [ ] The notices hold each holder line an upstream file states, and every distinct text.
- [ ] F906 checks the new rows.
- [ ] Verify: `pixi run test`; `pixi run notices` writes the same bytes twice.

Files: `tools/build_notices.py`, a new data file under `tools/`, `THIRD_PARTY_NOTICES.md`, `pyproject.toml`,
`tests/test_release.py`.

### Task 208: The `local-processes` ADRs

- [ ] (owner) ADR-103, ADR-104 and ADR-105 accepted or changed.

### Task 212: R929 and R930 the program rows of `show` and `show --cmdline`

- [ ] Verify: `pixi run roslurk show /talker --on 71` beside the bench names the bench's `talker` binary.

### Task 214: The status of `local-processes`

- [ ] (owner) After Task 212 and a look at the panel: local nodes show PID and executable.

### Task 239: A topic whose writers announce no hash reads as Humble's type

With no announced hash, `builtin_choice` picks the oldest distribution that holds the type, Humble (ADR-113, R1006).
That is wrong for a later system whose writer announces no hash, and for `serve --no-subscribe` and a `--from FILE`
replay, which have no hash: the type tree shows Humble's text of a type Jazzy changed, such as `sensor_msgs/msg/Range`.

- [ ] With no hash, the type tree's head names the distribution whose text it shows, such as `as Humble defines it`.
- [ ] (owner) The owner rules whether a hash that any writer of the same system announces picks the distribution for
  the topics with none; the spec says so before it is built.
- [ ] A test shows a `--no-subscribe` page of a Jazzy system and the text it reads.
- [ ] Verify: `pixi run test`, `pixi run web-test`.

Files: `src/roslurk/definitions.py`, `web/src/TypeBlock.tsx`, `spec/SPEC-web.md`.

### Task 240: A killed 1 Hz topic reads `1.0 Hz` for up to 30 s

`RateCounter.state` in `src/roslurk/rates.py` reads a topic slower than one sample per 5 s window from the gap
between its last two samples, until `STALE_SECONDS` (30 s) after the last one.

- [ ] A slow topic stops reading its rate once its silence is longer than a set number of its own gaps (for example
  3), and never later than 30 s; the spec gives the number.
- [ ] A test with a 1 Hz scripted tap that stops shows the rate gone within that time.
- [ ] Verify: `pixi run test`.

Files: `src/roslurk/rates.py`, `tests/test_taps.py`, `spec/SPEC-observer.md`.

### Task 241: One fixture for both wildcard matchers

The page's `nameMatches` (`web/src/doctor.ts`) copies Python's `query.name_matches`; nothing checks that they agree.

- [ ] A fixture under `tests/fixtures/` holds the cases, as `changes_fold.json` does for the fold rule, and a Python
  test and a web test each check their matcher against it.
- [ ] Verify: `pixi run test`, `pixi run web-test`.

Files: `tools/write_fixtures.py`, `tests/test_doctor.py`, `web/src/doctor.test.ts`.

### Task 242: Split `server.py` and `feed.py`

`server.py` is over 1,000 lines (hubs, tap desk, outbox, recorder, request guard, routes); `feed.py` does five jobs.
No behaviour is wrong.

- [ ] (owner) The owner says whether the split comes before or after the first upload.
- [ ] Each new module has one job and its own test file; no test changes but its imports.
- [ ] Verify: `pixi run test`, `pixi run -e bench test-slow`, `pixi run e2e`.

Files: `src/roslurk/server.py`, `src/roslurk/feed.py`, `spec/SPEC-web.md`, `spec/SPEC-snapshot.md`.

### Task 243: The browser tests and the slow tests are not in CI

`.github/workflows/ci.yml` runs the fast tests, the web unit tests and the two builds only.

- [ ] CI runs `pixi run e2e` on a runner with Chrome.
- [ ] CI runs `pixi run -e bench test-slow` on a runner that allows multicast on `lo`, or the spec says why it cannot.
- [ ] Verify: both jobs pass on GitHub.

Files: `.github/workflows/ci.yml`, `tests/test_release.py` (F909).

### Task 244: Marks within about 25 s of each other overlap on an hour-long live strip

A live axis runs from the oldest kept entry to now (R814, R982); a mark is 7 px wide, so the topmost of two close
marks takes the click. The arrow keys still reach every entry.

- [ ] (owner) The owner picks the rule on real data, one tick box per option: a window of the last N minutes that
  scrolls, marks that stack, or a zoom on the strip.
- [ ] A web test shows two changes 5 s apart in an hour-long history at two places, or the chosen rule's equivalent.
- [ ] Verify: `pixi run web-test`, `pixi run e2e`.

Files: `web/src/timeline.ts`, `web/src/TimelineStrip.tsx`, `spec/SPEC-web.md`.

### Task 266: The README's images draw in a private repository

- [ ] (owner) The GIFs draw on the README of `mn297/roslurk-dev` and of `mn297/roslurk`, as GitHub shows it.

### Task 262: The owner's word on the GIFs, ADR-126 and ADR-128

- [ ] (owner) Each GIF: keep, change the story or the captions, or drop.
- [ ] (owner) The frame: a page 1200 px wide, captured at 2x and scaled to 1600 px; the page's 12 px text is 16 px.
- [ ] (owner) The caption bar: JetBrains Mono at 25 px, left-aligned, or another font.
- [ ] (owner) `cli.gif` shows `roslurk scan`, not `roslurk scan -v`, which prints about 50 lines for the six systems.
- [ ] (owner) ADR-126 and ADR-128 accepted or changed.
- [ ] Verify: the owner has looked at the seven GIFs of `docs/media/` on the README as GitHub draws it.

### Task 263: The status bar in a narrow window, and beside the systems list

R991 keeps the bar on one line. Under about 920 px for the graph's half, the counts go and the tools on the right
(`search topics`, `settings`, `legend`, `fit`) leave the bar, and the page scrolls sideways; with the systems list
open at 440 px, that is every window under about 1370 px.

- [ ] (owner) A rule for a narrow bar, such as a search field that shrinks, a second row, or a menu.
- [ ] A browser test shows `fit` inside a window 1200 px wide with the systems list open, and 800 px wide without it.
- [ ] Verify: `pixi run e2e`.

Files: `web/src/styles.css`, `web/src/StatusBar.tsx`, `spec/SPEC-web.md`.

### Task 264: The recorder is not in CI, and needs Chrome

`pixi run -e demo promo` needs Chrome, the `demo` environment and free DDS domains; F990 checks the scene names and
files, not the scenes.

- [ ] (owner) Either the recorder stays a tool run by hand before a release, or a workflow runs it with the browser
  tests (Task 243).
- [ ] Verify: the choice is written into `CONTRIBUTING.md`.

### Task 265: A Fast DDS system and a `lo`-bound system on one domain show as one row

A Fast DDS process heard by multicast on `lo` shares an interface with a `lo`-bound system, so `scan.tranches` joins
them into one row (`dds:42:IFACE,lo`). Whether the two exchange data is not measured.

- [ ] A slow test starts a Fast DDS talker with its default interfaces and a Cyclone DDS listener bound to `lo` on
  one domain, and records whether they match and how many rows the scan prints.
- [ ] (owner) If they do not match: a rule that gives two rows, or a README sentence that names the case.
- [ ] Verify: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`.

Files: `src/roslurk/scan.py`, `tests/slow/test_scan.py`, `spec/SPEC-scan.md`, `README.md`.

### Task 267: R1040 to R1043 definitions of actions and services

- [ ] (owner) The look of the action panel and of the service folds, and ADR-129.

### Task 268: R1044 a fresh page moves to a system with activity

- [ ] (owner) ADR-130: the 2 s, the busiest row, and that a click or a key ends it.

### Task 271: R1048 the theme setting

- [ ] (owner) H1048: the five themes on a live page.

### Task 272: R1049 a click on a timeline mark shows that mark's snapshot

- [ ] (owner) ADR-133. H801 checks the new rule (Task 171).

### Task 275: R1053 to R1055 the owner's fixed look

- [ ] (owner) H1053: the look in each theme, in `mono` and `inter`.

### Task 282: The owner's word on the table

- [ ] (owner) H1057: "table accepted" or a list of what is wrong.
- [ ] (owner) ADR-136 and ADR-137 accepted, or overruled.
- [ ] Verify: H1057 on `pixi run roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767`.

### Task 288: The owner's word on the demos

- [ ] (owner) H1078: the two demos in a plain `roslurk serve`: "demos accepted" or a list of what is wrong.
- [ ] (owner) ADR-138: the words `demo` and `demo-amr`, the AMR's second fault, the topics left out, turtlesim's 1 Hz
  drive and its background colour.
- [ ] (owner) ADR-139: turtlesim's types in the set, and the Qt they pull into two msgdb environments.
- [ ] Verify: the owner's word is written here.

### Task 290: R1090 a line of badges under the README's title

- [ ] (owner) The four badges (ADR-140) draw on the README of the public repository and on PyPI.

### Task 291: R1091 the inspect panel's two steps of type

- [ ] (owner) H1091: the panel reads well on a topic with a message, in the theme the owner uses.

### Task 292: R1092 a light set of GIFs and a dark set

- [ ] (owner) The light set on the README as GitHub draws it, and the dark set where the owner uses it (ADR-141).

### Task 294: R1094 a new layout holds the read card at its place

- [ ] (owner) H1094: on a system that changes, the card you read stays put; say whether the other cards' moves still
  break your focus (ADR-142).

## `distros`

Run every command that starts ROS or DDS processes with `CYCLONEDDS_URI` unset; the distro tests use domain 73.

### Task 228: Host and PID of a Humble Fast DDS process

Fast DDS 2.6.12 (Humble) announces no `fastdds.physical_data.*` property, so its node shows no host and no PID and
never reads stale. On roslurk's host the participant's unicast port (`__NetworkAddresses`) is in `ss -H -ulnp` with
the PID.

- [ ] A spec says where the PID of a participant with no announced PID comes from, and what another host shows.
- [ ] On the Humble bench the Fast DDS talker shows this host's name and its PID; `FACTS` of
  `tests/slow/test_distros.py` no longer has `fast_dds_process` false for Humble.
- [ ] A process of another user or another host shows neither, and nothing is guessed.
- [ ] Verify: `pixi run test`; `env -u CYCLONEDDS_URI pixi run test-distro humble`.

Files: `src/roslurk/assemble.py`, `src/roslurk/host.py`, `spec/SPEC-snapshot.md`.

### Task 229: The scan's probe and the `lo` address on a localhost-range system with Cyclone DDS 11

On Lyrical and Rolling, `scan` and `--on D:lo` show the Fast DDS nodes of a `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`
system and not its Cyclone DDS 11 nodes (S1012 asserts it): those sit on the default interface with multicast off
and ping `localhost`. An observer with `RANGE_XML` reads both (S1006).

- [ ] A ruling says what the address of such a system is: `D:lo` with another config, or a new form.
- [ ] `roslurk scan` lists both vendors of a range system on Lyrical and Rolling, and its row's address reads both.
- [ ] A system bound to `lo` (S401, S1007) and Humble's `ROS_LOCALHOST_ONLY=1` system still read.
- [ ] `FACTS` no longer has `FAST_ONLY`, and S1012 asserts both vendors on all six.
- [ ] Verify: the six `test-distro` runs; S9, S102, S103, S401 in the Jazzy slow suite.

Files: `src/roslurk/dds_config.py`, `src/roslurk/scan.py`, `spec/SPEC-scan.md`, `spec/SPEC-observer.md`, a new ADR.

### Task 230: `roslurk env` for a system started with the range variable

Under `roslurk env D:lo`, `ros2 node list` on `rmw_cyclonedds_cpp` lists no node of a `LOCALHOST`-range system on
Iron, Jazzy and Kilted. `env` cannot tell such a system from one bound to `lo`; the README names the limit. After
Task 229.

- [ ] A ruling says which lines `env` prints for which system, and how it tells them apart, or that the user says.
- [ ] A test like S1007 passes on a range system on Iron, Jazzy, Kilted, Lyrical and Rolling.
- [ ] (owner) H103 is run with the new lines.
- [ ] Verify: the six `test-distro` runs.

Files: `src/roslurk/cli.py`, `src/roslurk/dds_config.py`, `spec/SPEC-cli.md`, `README.md`.

### Task 231: The distributions as Ubuntu packages them

Five of the six benches are RoboStack builds; whether Ubuntu's Kilted Fast DDS also announces a type Cyclone refuses
is not known. `DockerInstall` of `tests/slow/bench.py` already runs an image.

- [ ] A Dockerfile and an image per distribution that Ubuntu packages (Humble, Jazzy, Kilted, Lyrical), each with
  the demo nodes, the action tutorials and `rmw_cyclonedds_cpp`.
- [ ] The `distro` tests pass on each image, or each difference from RoboStack is a row of `FACTS` and a README line.
- [ ] Verify: `env -u CYCLONEDDS_URI pixi run test-distro NAME` for each image, under the bench lock.

Files: `tests/slow/docker/`, `tests/slow/bench.py`, `tests/slow/test_distros.py`, `README.md`.

### Task 232: `rmw_zenoh_cpp`, Connext and a Discovery Server on each distribution

Zenoh reading is measured on Jazzy only. The scan's Discovery Server rows (S402) ran on Jazzy only. No Connext is
installed.

- [ ] On each other distribution, a talker on `rmw_zenoh_cpp` beside roslurk: record whether `roslurk scan` lists
  its `zenoh:D` row and `roslurk ls --on zenoh:D` lists it; the README claims a distribution only after its run.
- [ ] S402 runs on each distribution's `fast-discovery-server`; Fast DDS 3's server may differ.
- [ ] Connext stays "untested" in the README unless a licence and an install exist.
- [ ] Verify: the runs above, under the bench lock.

Files: `tests/slow/test_distros.py`, `README.md`.

### Task 233: The announced type of a ROS writer as a definition, off the taps thread

From Kilted on (Fast DDS) and Lyrical on (Cyclone) a ROS writer announces its XTypes type, which would decode a type
no folder or built-in set holds. ADR-112 dropped the fetch for ROS writers: 2.0 s per type on the taps thread on
Lyrical, and Kilted's types fail.

- [ ] The fetch runs on a thread of its own; a tap opens at once and is never reopened for it.
- [ ] The server uses the fetched texts only when no folder and no built-in text has the announced hash.
- [ ] On Lyrical a custom message type decodes with no `--msgs`; the taps of 20 types open within 1 s.
- [ ] No type lookup request is sent for a type whose definition roslurk already holds.
- [ ] Verify: `pixi run test`; the `test-distro` runs of `kilted`, `lyrical` and `rolling`; S310.

Files: `src/roslurk/dds_taps.py`, `src/roslurk/dds_observer.py`, `src/roslurk/server.py`, `spec/SPEC-observer.md`,
`spec/SPEC-web.md`.

### Task 234: Iron's definitions and the page's own set

RoboStack has no Iron channel, so the database holds no Iron text; 2 of the Iron image's 189 types
(`rosbag2_interfaces/msg/ReadSplitEvent`, `WriteSplitEvent`) have no hash in it. The page's fallback set is
`ros2jazzy` of `@foxglove/rosmsg-msgs-common`.

- [ ] The Iron image's `.msg` files and hashes are a fifth part of the database, or the README says which Iron types
  show as hex.
- [ ] The page's fallback set fits a system with no announced hash, or the spec says why Jazzy's stays.
- [ ] Verify: `pixi run test`, `pixi run web-test`, `pixi run test-distro iron`.

Files: `tools/build_msgdb.py`, `pixi.toml`, `web/src/decode.ts`, `spec/SPEC-web.md`.

### Task 235: Cyclone's `invalid type object` lines on Kilted

Beside two or more Kilted Fast DDS processes, the Cyclone C library prints pairs of `ddsi_xt_type_init_impl with
invalid type object` and `ddsi_xt_type_add_typeobj with invalid type object` to standard error. roslurk reads the
system all the same.

- [ ] The lines no longer reach the user's terminal, and a real Cyclone error, such as a refused config, still does.
- [ ] The way does not call Python from a Cyclone thread.
- [ ] Verify: `env -u CYCLONEDDS_URI pixi run test-distro kilted` with a test that reads the standard error of
  `roslurk ls`.

Files: `src/roslurk/dds_observer.py` or `src/roslurk/dds_readers.py`, `spec/SPEC-observer.md`.

### Task 236: The name of another host whose Fast DDS 3 processes announce a machine ID

A Fast DDS 3 process of another machine shows 32 hex digits as its host (ADR-115); a Cyclone process of that machine
announces the host's name, and both announce their addresses. No second host was measured.

- [ ] A ruling says how such a host is named, and what a machine with only Fast DDS 3 processes shows.
- [ ] A fast test with two participants of one address, one of each vendor.
- [ ] Verify: `pixi run test`.

Files: `src/roslurk/assemble.py`, `spec/SPEC-snapshot.md`.

### Task 237: The owner's word and the owner's Humble system

- [ ] (owner) ADR-110 to ADR-115 accepted or changed.
- [ ] (owner) H1001: on the owner's Humble sim (`dds:0:br-...`, 8 Fast DDS processes),
  `pixi run roslurk ls --on ADDR > /tmp/roslurk-h1001.txt 2>&1` lists its nodes, and a click on a topic in
  `pixi run roslurk serve --on ADDR` shows a decoded message `from roslurk's built-in set (Humble)`. Expected: the
  node names of ADR-093's run; the panel says `unchecked: the writers announce no hash`.
- [ ] Verify: the owner's two commands.

### Task 238: The Kilted suite failed 2 of 12 tests in one run of five

`test-distro kilted` gave `2 failed, 10 passed` once, under load from other runs, and `12 passed` four times after;
the names were not kept. Kilted's own Cyclone `ros2 topic pub` can end with a segmentation fault beside Fast DDS
publishers.

- [ ] The two tests are named, with the cause: the machine's load, Kilted's own crash, or a fault in roslurk.
- [ ] If the cause is in roslurk, then a test that fails every time shows it, and the fault is fixed.
- [ ] Verify: `env -u CYCLONEDDS_URI pixi run test-distro kilted` passes 20 runs in a row, each run's output kept.

Files: `tests/slow/test_distros.py`, `tests/slow/bench.py`.

## `early-rows`

### Task 254: The owner's word and the owner's network

- [ ] (owner) ADR-121, ADR-122 and ADR-123 accepted or changed.
- [ ] (owner) H1020: with a robot on the wired interface, `pixi run roslurk serve --port 8767`, then open
  http://127.0.0.1:8767. The robot's row, such as `dds:0:eno1`, shows about one second after the page, while the scan
  bar still runs.
- [ ] (owner) H1021: reload the page within a minute. The last scan's rows show at once, under
  `Rows from a scan N s ago. A new scan is running.`, and the fresh rows replace them.
- [ ] (owner, optional) H1022, on the laptop with two subnets on the B2's cable: the listening line of
  `pixi run roslurk scan` names no entry of `enp7s0`, and the robot's row still reads `dds:0:192.168.123.222` when the
  scan hears it.
- [ ] Verify: the owner's words, or `pixi run roslurk scan --json --stream > /tmp/roslurk-h1020.ndjson 2> /tmp/roslurk-h1020.txt`:
  a line with the robot's row in the first second with `"done":false`, and a last line with `"done":true` after 10 s.

### Task 255: How long and how often the quick look joins the robot's network

Each scan joins the shell's domain on each physical interface for the whole listening time (10 s by default): every
page load with the list shown, and every `Scan again`. The rows come in the first second (C1020), so the probes off
`lo` could leave after about 3 s. `serve` has no flag that makes the list's scan passive. ADR-122 names both options.
After Task 254.

- [ ] (owner) The owner says whether the probes off `lo` end after a set time, and which.
- [ ] (owner) The owner says whether `serve` gets a flag such as `--scan-passive`, for a network where roslurk must
  send nothing.
- [ ] Each "yes" is a requirement in SPEC-scan or SPEC-cli, with a fast test, and S1020 still passes.
- [ ] A number says what one quick look costs a system of 300 nodes: the packets and bytes they send one probe,
  counted on the bench with `tcpdump` or Cyclone's own counters.
- [ ] Verify: `pixi run test`, `pixi run -e bench test-slow`.

Files: `src/roslurk/scan.py`, `src/roslurk/cli.py`, `spec/SPEC-scan.md`, `tests/test_scan.py`.

### Task 256: Remembered rows leave the list when the first fresh row comes

The page replaces the scan it holds with each message and merges nothing (ADR-123), so remembered rows leave until
the new scan hears their systems; B1021 shows four rows, then two, then four. After Task 254.

- [ ] (owner) The owner picks the rule on real data, one tick box per option: as built; the remembered rows stay,
  marked old, until the new scan ends; the remembered rows stay until the new scan has as many rows.
- [ ] The chosen rule is in SPEC-web (R1033), and W1021 and B1021 show it.
- [ ] Verify: `pixi run web-test`, `pixi run e2e`.

Files: `web/src/scanStream.ts`, `web/src/SystemsList.tsx`, `web/e2e/early.spec.ts`.

### Task 257: What `early-rows` did not measure

- [ ] The quick look probes an interface with two or more IPv4 addresses, and a process found there gets the row of
  the address on its own subnet. A probe needs the found participant's address: Cyclone announces it in
  `__NetworkAddresses`; Fast DDS's property is not known. A test with two sightings of one participant, one per
  address, shows the row.
- [ ] A scan with the shell on the domain of a system kept on localhost (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`,
  and `ROS_LOCALHOST_ONLY=1` on Humble) is measured on each distribution: the probe on a physical interface reads
  none of its processes, or the spec says which row they get. Jazzy read none by hand; no test holds it.
- [ ] The quick look is measured on a second machine: a participant on another host gets the row of the interface
  that reaches it. H1020 may answer this.
- [ ] `tools/` or a test shows that Cyclone answers a new participant by unicast, which is why one observer on
  several interfaces cannot name the arrival (ADR-122).
- [ ] A `serve` that stops while its scan child runs: the child ends at once, or the spec says that it runs to the end
  of its listening time, as it does today (up to `--scan-seconds`).
- [ ] Verify: `pixi run test-distro NAME` for each distribution, under the bench lock; `pixi run -e bench test-slow`.

Files: `src/roslurk/scan.py`, `tests/test_scan.py`, `tests/slow/test_scan.py`, `tests/slow/test_distros.py`,
`src/roslurk/server.py`.

## `zenoh`

### Task 311: The owner's stack, and the owner's word

The owner's `bev_ws` stack runs `rmw_zenoh_cpp` on domain 80 with a router on port 7447, as root in Docker with
`network_mode: host`, so H1117 expects the host and no PID (S1117 checks the PID on the bench). The builder prepares
and stops; it never stops or restarts the stack's container.

- [ ] (owner) H1102: `pixi run roslurk scan > /tmp/roslurk-h1102.txt 2>&1` lists `zenoh:80` with the stack's
  processes, vendor `Zenoh`, found by `router`.
- [ ] (owner) H1121: in a shell with `RMW_IMPLEMENTATION=rmw_zenoh_cpp ROS_DOMAIN_ID=80`, `pixi run roslurk serve`
  opens the page on `zenoh:80` with the stack's graph.
- [ ] (owner) H1113: a selected topic, such as `/tf`, shows live messages and a rate.
- [ ] (owner) H1114: with a topic open for 5 min, Foxglove and the stack keep working.
- [ ] (owner) H1117: `pixi run roslurk ls --on zenoh:80 > /tmp/roslurk-h1117.txt 2>&1`: each node row names this
  host and no PID.
- [ ] (owner, optional) H1127: the `env` lines in a shell with `rmw_zenoh_cpp`.
- [ ] (owner) ADR-144 to ADR-154 and the CONSTRAINTS.md floor of ADR-148 accepted or changed.
- [ ] Verify: the owner's words, or the `/tmp/roslurk-h11*.txt` files: a `zenoh:80` row with three or more processes
  and no PID, and the nodes `/foxglove_bridge`, `/tf_relay` and `/tf_static_relay`.

## `service-call`

### Task 321: The owner calls a service of a live system

Rules: R1140 to R1149 ([../spec/SPEC-observer.md](../spec/SPEC-observer.md), [../spec/SPEC-web.md](../spec/SPEC-web.md)).
The bench stands in for a robot: `env -u CYCLONEDDS_URI ROS_DOMAIN_ID=71 pixi run -e bench ros2 run demo_nodes_cpp
add_two_ints_server` in one shell, `pixi run roslurk serve --on 71 --port 8767` in a second.

- [ ] (owner) H1140 (R1148): click `/add_two_ints_server`, open `/add_two_ints` under `serves`, set `a` and `b`,
  press `Call`. Expected: `sum` reads their sum, and `reply in N ms` under it.
- [ ] (owner) H1140 on a system of yours: a service that changes nothing, such as a `get_parameters`. Expected: the
  response decodes.
- [ ] (owner) The look of the call block, its place under the parts, and the wait of 10 s (`CALL_SECONDS`).
- [ ] (owner) ADR-155 as written: no flag, one call per system at a time, the first reply taken on Fast DDS.
- [ ] (owner) The look of a service line (dotted, tag `SRV`) with `Services, as dotted lines from client to server`
  ticked in `settings`, and whether `no-server` should stay a warning on your systems.


## `goals`

Rules: R1200 to R1205 ([../spec/SPEC-web.md](../spec/SPEC-web.md), Goals), R1206 to R1208
([../spec/SPEC-observer.md](../spec/SPEC-observer.md), Topic taps), R1209
([../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md), Inspect messages), ADR-160, ADR-161.

### Task 345: The owner reads the goals of a real action

On the robot, with `serve` on the robot's address. Replace the address and the action if they differ.

- [ ] (owner) H1200 (R1202): click `move_action` while a goal runs and after it ends. In a ROS shell on the same
  system: `(ros2 action info /move_action; ros2 topic echo --once /move_action/_action/status) > /tmp/roslurk-h1200.txt
  2>&1`. Expected: the panel lists each goal of the echoed array with the same first 6 id digits and status; the
  servers and clients match `ros2 action info`; a finished goal shows a duration, or an upper bound when it ended
  before the click.
- [ ] (owner) ADR-160 and ADR-161 as written.
- [ ] Verify: the next session reads `/tmp/roslurk-h1200.txt` and writes "pass" or "fail" with the reason under H1200.

## `tf-tree`

Rules: R1256 to R1268 ([../spec/SPEC-web.md](../spec/SPEC-web.md), TF tab), R1242 to R1246
([../spec/SPEC-observer.md](../spec/SPEC-observer.md), Topic taps), R1247 to R1250
([../spec/SPEC-snapshot.md](../spec/SPEC-snapshot.md), TF messages), R1251 to R1255
([../spec/SPEC-doctor.md](../spec/SPEC-doctor.md), TF checks), ADR-162 to ADR-164. Build order: Tasks 346 and 347
together, then 348, 349, 350. S tests run on domain 73; Zenoh S tests use the bench router on `127.0.0.1:17447`.
Before a slow run, `pgrep -af 'pytest tests/slow'` prints nothing.

### Task 351: The owner reads the TF tree of a real robot

On the robot, with `serve` on the robot's address. Replace the address if it differs.

- [ ] (owner) ADR-162 to ADR-164 as written.
- [ ] Once ADR-162 is accepted, in a commit of its own: CONSTRAINTS.md's two floor lines and its `Named topics only`
  row name the TF taps; ADR-052's line names them.
- [ ] (owner) H1239 (R1258, R1261): open the TF tab and click three transforms. In a ROS shell on the same system:
  `mkdir -p /tmp/h1239 && (cd /tmp/h1239 && ros2 run tf2_tools view_frames && cat frames_*.gv; ros2 topic info -v
  /tf; ros2 topic info -v /tf_static) > /tmp/roslurk-h1239.txt 2>&1`. Expected: every edge of the `.gv` shows in the
  tab under the same parent; each writer is one of the publishers `topic info` lists; each rate is within 10% of the
  `.gv`'s `Average rate`.
- [ ] (owner) H1240 (R1251, R1267): on the owner's simulation, not the robot, start a second writer of a transform
  that exists, such as `ros2 run tf2_ros static_transform_publisher --frame-id base_link --child-frame-id laser`.
  Then `ros2 topic info -v /tf_static > /tmp/roslurk-h1240.txt 2>&1`, and write under this box what the page showed.
  Expected: the file lists both publishers; within 2 s the doctor list holds one `tf-two-writers` error, and both
  writers' cards show a `2 writers` pill.
- [ ] Verify: the next session reads `/tmp/roslurk-h1239.txt` and `/tmp/roslurk-h1240.txt` and writes "pass" or
  "fail" with the reason under each H box.

## `unitree-msgs`

Rules: R1269, R1270 ([../spec/SPEC-web.md](../spec/SPEC-web.md), Message definitions), R1271
([../spec/SPEC-cli.md](../spec/SPEC-cli.md), release), ADR-166. The pinned source is `unitreerobotics/unitree_ros2` at
`668d1ec5a05d1c38d3306bdca7d59f2ba3581a88`, folder `cyclonedds_ws/src/unitree/`.

### Task 353: The owner reads a Unitree topic with no `--msgs`

On the B2, with `serve` on the robot's address and no `--msgs`. Replace the topic if it differs.

- [ ] (owner) ADR-166 as written.
- [ ] (owner) H1241 (R1270): click `/ros_sport_mode_cmd` while `dog_cmd` runs. In a shell with `~/b2_ws` sourced:
  `ros2 topic echo --once /ros_sport_mode_cmd > /tmp/roslurk-h1241.txt 2>&1`. Expected: the message block shows the
  decoded fields, with the same values as the echo, and the type tree reads `from roslurk's built-in set (unitree_ros2
  668d1ec)`.
- [ ] Verify: the next session reads `/tmp/roslurk-h1241.txt` and writes "pass" or "fail" with the reason under
  H1241.
