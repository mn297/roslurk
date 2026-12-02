# Start here

roslurk shows the live graph of a ROS 2 system (nodes, topics, who talks to whom) without joining it as a node.
It was named roseye until 2026-11-23 ([ADR-076](docs/decisions/ADR-076-product-named-roslurk.md)).
This page tells you where the project is, what comes next, and which file to read in what order.

## Where we are

The work is cut into **slices**. A slice is one piece that ships and gets checked on its own. They run in this order:

```
 1  spikes              [x] done        try discovery without ROS, try the layout engine
 2  skeleton            [x] done        browser shows a live graph of one DDS domain
 3  find-and-look       [~] built       roslurk scan / ls / show / env in the terminal   <- NOW: 4 owner checks left
 4  clickable-graph     [~] built       click, fold groups, fade, labels, theme in the browser  <- NOW: 4 owner checks left
 5  readable-graph      [~] built       every topic name and node fact visible with no click; settings; tile layout  <- 2 owner checks left
 6  inspect             [~] built       click a node or topic: panel, live messages, rates  <- NOW: 2 owner checks left
 7  networks            [~] built       systems list in the browser; split one domain; name Discovery Servers  <- NOW: owner checks
 8  doctor              [~] built       flag wiring mistakes (QoS mismatch, two types, duplicates)  <- NOW: owner checks H501, H502
 9  groundwork          [x] done        split the glue code, delete the dot view, a crash exits 2
10  trace               [~] built       who feeds what; watch the graph change   <- NOW: owner checks H701, H702
11  timeline            [~] built       scrub back to the graph before a node died   <- NOW: owner checks H801, H802
12  release             [ ]             process info, one-command install, public release
13  distros             [~] built       Humble, Iron, Jazzy, Kilted, Lyrical and Rolling, each measured   <- 6 rulings open
14  early-rows          [~] built       the systems list fills while the scan runs   <- 3 rulings and the owner checks open
15  zenoh               [~] built       read an rmw_zenoh system, the bev_ws stack first   <- checkpoint passed; owner checks open
```

## What happens next

1. **Finish `find-and-look`.** Run the owner checks H101 to H104 on the b2 sim (domain 77, bound to `lo`).
   This is Task 1 in [tasks/todo.md](tasks/todo.md).
2. **Finish `clickable-graph`.** Its steps 1 and 2 are built: the page folds groups, fades on click, labels edges,
   follows the dark scheme and lays groups out by data flow (W14 passes at 3.0%,
   [ADR-042](docs/decisions/ADR-042-flow-columns.md)). Run the owner checks H1 to H4 and approve ADR-042. This is
   Task 14, with the open boxes of Tasks 2, 3 and 10.
3. **Start `readable-graph`.** The owner did not like the `clickable-graph` look on 2026-11-21. The idea and the
   owner's default settings are in [docs/research/readable-graph.md](docs/research/readable-graph.md). Steps 1 to
   3 are specified (R201 to R219 in [spec/SPEC-web.md](spec/SPEC-web.md)). Step 1, the card view model, is built
   (Tasks 15 to 17 in [tasks/archive/readable-graph.md](tasks/archive/readable-graph.md)). Step 2 is built: the page draws port cards (Tasks 18 to 21).
   Large views lay out in flow columns ([ADR-047](docs/decisions/ADR-047-flow-columns-for-large-containers.md)). The
   builder's rules for the gaps in the text are Q7 to Q9 of the spec, open for the owner. Step 3 is built (Tasks 22
   to 28): the settings panel, the legend, focus and hover, search, and a start zoom at readable text. Step 4 is built
   (R220 to R224, Tasks 29 to 36): a topic table under the graph and a mini-map in a corner, each look choice a
   setting; the builder's rules for its gaps are Q10. To see it on the live system:
   `pixi run roslurk serve --on 77:lo --port 8767`, then open http://127.0.0.1:8767/?table=true. Step 5 is built
   (R225 to R229, Tasks 37 to 43): a tile layout as the setting `layout=tiles`, beside the default `flow`
   ([ADR-049](docs/decisions/ADR-049-tile-layout.md)); the spike behind it is `spikes/tiles/RESULT.md` on the branch
   `spike/tiles`. The
   builder's rules for its gaps are Q11. To see it: open http://127.0.0.1:8767/?layout=tiles (owner check H202).
   Styles B and C are parked ([ADR-051](docs/decisions/ADR-051-park-styles-b-and-c.md)). What is left: the owner
   checks H201 and H202.
4. **Build `inspect`** ([ADR-048](docs/decisions/ADR-048-inspect-after-readable-graph.md)). The spike passed on
   2026-11-22 (research page "Spike 4"). The owner answered its five decisions the same day:
   [ADR-052](docs/decisions/ADR-052-subscribe-to-named-topics.md) (subscribe, best effort, only to the topics the page
   names), [ADR-053](docs/decisions/ADR-053-decode-in-the-page.md) (decode in the page),
   [ADR-054](docs/decisions/ADR-054-definitions-install-bundle-paths.md) (where definitions come from),
   [ADR-055](docs/decisions/ADR-055-rate-budget.md) (the rate budget) and
   [ADR-056](docs/decisions/ADR-056-page-names-topics-on-ws.md) (the page names topics on `/ws`). The spec is
   written: R301 to R305 in [spec/SPEC-observer.md](spec/SPEC-observer.md), R306 to R309 in
   [spec/SPEC-snapshot.md](spec/SPEC-snapshot.md), R310 to R330 in [spec/SPEC-web.md](spec/SPEC-web.md). The steps
   are `panel`, `floor`, `taps`, `wire`, `messages`, `rates` and `owner-checks` ([tasks/plan.md](tasks/plan.md),
   Phase 6; Tasks 44 to 64 in [tasks/todo.md](tasks/todo.md) and
   [tasks/archive/inspect.md](tasks/archive/inspect.md)). Step `panel` is built (Tasks 45 to 47 and 65): a click
   opens a panel with what discovery knows, and the panel and the canvas light each other; to see it, `pixi run roslurk serve --source fake:tests/fixtures/scenario_inspect.json
   --port 8767` and click a card. The CONSTRAINTS.md change is committed alone (`c6d2c71`, Task 48). Steps `taps`, `wire`,
   `messages` and `rates` are built (Tasks 49 to 63, not committed): `serve` taps the topics a page shows or selects,
   inside the rate budget; a topic's panel shows its live message, decoded and hash-checked; each row in view shows its
   rate; the status bar says `subscribed to N topics`. To see it on the fake source:
   `pixi run roslurk serve --source fake:tests/fixtures/scenario_inspect.json --port 8767`. On 2026-11-23 the owner
   saw the taps read nothing on a live sim: Cyclone dropped each message that did not fit the tap's reader type. The
   reader type now declares no field (R334 in SPEC-observer, Task 88). A topic's panel also shows its type as a tree
   down to the primitives (R333, Task 89). What is left: the owner checks H301 and H302 (H303 optional), Task 64, and
   the owner's check of Task 88. The builder's rules for the gaps are Q12 of the web spec and the
   builder's rules of SPEC-observer and SPEC-snapshot, open for the owner; one ruling that binds later work is
   [ADR-057](docs/decisions/ADR-057-rates-only-to-a-naming-page.md), Proposed.
5. **Build `networks`** ([ADR-058](docs/decisions/ADR-058-networks-next-zenoh-parked.md): it comes right after
   `inspect`; Zenoh was parked until `zenoh`, item 14). The spec is written: R401 to R407 in [spec/SPEC-scan.md](spec/SPEC-scan.md), R408
   and R409 in [spec/SPEC-snapshot.md](spec/SPEC-snapshot.md), R410 to R423 in [spec/SPEC-web.md](spec/SPEC-web.md),
   R424 to R426 in [spec/SPEC-cli.md](spec/SPEC-cli.md). The owner's four answers are
   [ADR-059](docs/decisions/ADR-059-address-in-the-url.md) to
   [ADR-062](docs/decisions/ADR-062-discovery-server-named-not-read.md); the port 8767 is a proposed ruling,
   [ADR-063](docs/decisions/ADR-063-default-port-8767.md). Spike 5 is in
   [docs/research/spikes.md](docs/research/spikes.md). The steps are `groups`, `hubs`, `systems-list` and
   `owner-checks` ([tasks/plan.md](tasks/plan.md), Phase 7; Tasks 67 to 85 in [tasks/todo.md](tasks/todo.md) and
   [tasks/archive/networks.md](tasks/archive/networks.md)).
   Steps `groups`, `hubs` and `systems-list` are built (Tasks 68 to 84, 2026-11-22, not committed, on top of the
   uncommitted `inspect` work). The list is the page's left panel, and both side panels resize (Task 86,
   [ADR-064](docs/decisions/ADR-064-systems-list-left-panel.md)). To see it: `pixi run roslurk serve --port 8767`, then
   open http://127.0.0.1:8767. The
   builder's rules for the gaps are Q13 of [spec/SPEC-web.md](spec/SPEC-web.md). On 2026-11-23 the header's address
   became a picker of the scan's systems that also takes a typed address, and a row click keeps the list shown (R429,
   R430, Task 87). Also on 2026-11-23, a hub that no page uses gives its domain at once to another address on it,
   the start hub of `serve --on` included; before, `--on 0` refused `dds:0:eno1` forever (R432 to R434, Task 92,
   [ADR-067](docs/decisions/ADR-067-idle-hub-gives-way.md)). What is left: the owner checks H401 (H402 and H403
   optional), Task 85, and ADR-063.
6. **The Unitree B2 fixes** (2026-11-23). The owner's B2 showed its processes but no topics, then
   no messages. Three fixes are built:
   - An address can name one IPv4 address, and the scan names the address on the robot's subnet (R435 to R437,
     Task 93, [ADR-068](docs/decisions/ADR-068-address-names-an-ipv4-address.md)).
   - A tap reads a writer that announces its XTypes type, as the Unitree SDK's writers do (R338, R339, Task 94).
   - The page decodes with that type, before any `--msgs` folder (R340, R341, Task 95,
     [ADR-069](docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)).

   What is left: the owner checks H304 and H404 on the robot.
7. **Finish `doctor`.** Spike 6 ran on 2026-11-23 ([docs/research/spikes.md](docs/research/spikes.md)): on the bench a
   best_effort writer to a reliable reader, a volatile writer to a transient_local reader and two types on one topic
   each delivered 0 messages on all four Fast DDS and Cyclone mixes, and the snapshot shows all three. On the owner's
   z1 sim every default check finds 0 and dead ends find 41. The owner answered its six decisions the same day,
   [ADR-070](docs/decisions/ADR-070-doctor-checks-and-severities.md) to
   [ADR-075](docs/decisions/ADR-075-silent-check-in-the-page-only.md): three errors, one warning, three info checks,
   dead ends off by default; `roslurk doctor` first, then the page; exit 0 clean, 1 findings, 2 could not run; silence
   by `--skip` and `--ignore`, no file; no more QoS policies yet; a silent-topic check on the page's own taps only.
   The spec is [spec/SPEC-doctor.md](spec/SPEC-doctor.md) (R501 to R517) with R518 to R527 in
   [spec/SPEC-web.md](spec/SPEC-web.md). The steps are `checks`, `command`, `server`, `page` and `owner-checks`
   ([tasks/plan.md](tasks/plan.md), Phase 8; Tasks 96 to 107 in [tasks/todo.md](tasks/todo.md) and
   [tasks/archive/doctor.md](tasks/archive/doctor.md)). Every step but
   `owner-checks` is built (2026-11-23). Try it: `pixi run roslurk doctor --on 77:lo`, or the page on the fake
   scenario: `pixi run roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767`. What is left:
   the owner checks H501 (the command on z1 or b2; neither ran on 2026-11-23) and H502 (each page setting, keep or
   drop), and the rules open for the owner: SPEC-doctor's Builder's rules and Q14 of SPEC-web.
8. **`groundwork`, the clean-up before `trace`, is done.** Two design audits ran on 2026-11-24, one of the Python backend
   and one of the web page ([docs/research/groundwork.md](docs/research/groundwork.md)). They find the foundation
   sound and the debt in the glue code. The owner answered the four decisions on 2026-11-25, each with the builder's
   recommendation: phases A, B and C now ([ADR-077](docs/decisions/ADR-077-groundwork-before-trace.md)); a crash
   exits 2 and Ctrl-C ends by SIGINT with no traceback
   ([ADR-078](docs/decisions/ADR-078-crash-exits-2-ctrl-c-130.md)); the dot view goes
   ([ADR-079](docs/decisions/ADR-079-delete-the-dot-view.md)); the page keeps names it does not know, and one test
   checks the facts it copies from Python ([ADR-080](docs/decisions/ADR-080-page-keeps-unknown-names.md)). The steps
   are `decisions`, `tidy`, `prune` and `foundation` ([tasks/plan.md](tasks/plan.md), Phase 9; Tasks 108 to 136 in
   [tasks/archive/groundwork.md](tasks/archive/groundwork.md); Task 130 in [tasks/todo.md](tasks/todo.md)). Every step is built (2026-11-26), one commit per task, and
   the slice checkpoint passed: 186 fast, 129 web unit, 72 browser and 33 slow tests. Merged to `main` on 2026-11-29
   ([PR #1](https://github.com/mn297/roslurk/pull/1)). Still open, optional: H304 and H404 on the B2 after the
   observer split.

9. **Finish `trace`.** Spike 7 ran on 2026-11-29 ([docs/research/spikes.md](docs/research/spikes.md)): after a
   `kill -9` and a respawn the graph never shows the node gone, only a second process for 10 to 20 s; one 300-node
   snapshot packs to 65 kB; every shortest path between two nodes takes under 1 ms. The owner answered eleven
   decisions the same day, each with the builder's recommendation. For `trace`:
   [ADR-081](docs/decisions/ADR-081-links-are-topics-and-actions.md) (links are topics and actions),
   [ADR-082](docs/decisions/ADR-082-path-prints-every-shortest-path.md) (every shortest path),
   [ADR-083](docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md) (a restart is a change on the node),
   [ADR-084](docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md) (a change is one fact keyed by names),
   [ADR-085](docs/decisions/ADR-085-watch-settles-then-prints-changes.md) (`watch` prints a base line, then changes)
   and [ADR-086](docs/decisions/ADR-086-diff-and-wait-exit-codes.md) (`diff` exits as Unix `diff`). The spec is
   R701 to R710 and R717 to R727 in [spec/SPEC-cli.md](spec/SPEC-cli.md) and R711 to R716 in
   [spec/SPEC-snapshot.md](spec/SPEC-snapshot.md). The steps are `index`, `graph-path`, `changes`, `follow`,
   `readers`, `bench` and `owner-checks` ([tasks/plan.md](tasks/plan.md), Phase 10; Tasks 137 to 152 in
   [tasks/todo.md](tasks/todo.md) and [tasks/archive/trace.md](tasks/archive/trace.md)). Every step but `owner-checks` is built (2026-11-29, Tasks 138 to 151, one commit
   per task on the branch `trace`): 250 fast, 129 web unit and 36 slow tests pass. Try it:
   `pixi run roslurk graph /perception --from tests/fixtures/snapshot_small.json`, or `pixi run roslurk watch --on 71`
   beside the bench. What is left: the owner checks H701 and H702 (Task 152), and the builder's rules for the gaps in
   both specs, open for the owner.
10. **Finish `timeline`.** The owner's answers are
    [ADR-087](docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) (memory, plus a file the user names),
    [ADR-088](docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md) (packed snapshots in `serve`),
    [ADR-089](docs/decisions/ADR-089-one-schema-version-per-message-type.md) (one schema version per message type),
    [ADR-090](docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md) (a past view freezes the live parts) and
    [ADR-091](docs/decisions/ADR-091-stale-by-pid-on-own-host.md) (stale by PID on the own host). The spec is R801 to
    R806 in [spec/SPEC-snapshot.md](spec/SPEC-snapshot.md) and R807 to R822 in [spec/SPEC-web.md](spec/SPEC-web.md);
    the steps are in [tasks/plan.md](tasks/plan.md), Phase 11. Every step but `owner-checks` is built (2026-11-30,
    Tasks 154 to 170 in [tasks/archive/timeline.md](tasks/archive/timeline.md), one commit per task): each hub of `serve` keeps a history, the page draws a timeline strip and
    scrubs back to a past graph, a node whose local process ended reads stale, and `serve --record FILE` and
    `serve --from FILE` write and replay a recording. Try it: `pixi run roslurk serve --on 71 --port 8767` beside the
    bench, `kill -9` the talker, then click its mark. What is left: the owner checks H801 and H802 (Task 171), the
    builder's rules in Q15 of SPEC-web, and [ADR-094](docs/decisions/ADR-094-the-page-copies-the-fold-rule.md), a
    proposed ruling on where a mark's words come from.

11. **`release`: the packaging half is built, the upload is open.** `pip install roslurk` is ready to give the
    command and its page: a hatch build hook puts the built page into the wheel, `roslurk --version` exists, and
    `LICENSE`, `NOTICE` and a generated `THIRD_PARTY_NOTICES.md` travel in the wheel and the sdist. The spec is R901
    and R903 to R910 in [spec/SPEC-cli.md](spec/SPEC-cli.md) (Design, Release) and R902 in
    [spec/SPEC-web.md](spec/SPEC-web.md); the steps are in [tasks/plan.md](tasks/plan.md), Phase 12; Tasks 180 to
    186 in [tasks/todo.md](tasks/todo.md) and [tasks/archive/release.md](tasks/archive/release.md) are built (2026-11-30). Try it: `pixi run -e release build`, then install
    `dist/roslurk-0.1.0-py3-none-any.whl` into a new virtual environment. Three builder's rulings wait for the
    owner's word: Apache-2.0 and version 0.1.0
    ([ADR-100](docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md); MIT is the named alternative), the build hook
    ([ADR-101](docs/decisions/ADR-101-a-build-hook-puts-the-page-in-the-wheel.md)) and the build task with trusted
    publishing ([ADR-102](docs/decisions/ADR-102-release-build-from-pixi-and-trusted-publishing.md)). The input
    checks of the security review are built (2026-11-30, Tasks 194 to 207, R951 to R966): `serve` answers only its
    own Host and origin, bounds what a slow page or the network makes it hold, and the command line prints names
    escaped. Four builder's rulings wait for the owner's word:
    [ADR-106](docs/decisions/ADR-106-serve-answers-only-its-own-origin.md) to
    [ADR-109](docs/decisions/ADR-109-bounded-claims-and-sightings.md). The screenshots of Task 188 are taken again
    with invented interface names. What is left, Tasks 189 and 191 to 193: a fresh git
    history, the upload to PyPI, the first CI run, and the upstream licence files of the message packages.

    The step `local-processes` is built (Task 187, expanded into Tasks 208 to 214, 2026-11-30): a node whose process
    runs on roslurk's host shows its executable in `roslurk show` and in the page's panel, read from `/proc`. The
    snapshot carries it in a `local` section and moved to schema 2; every reader still takes schema 1. Three builder's
    rulings wait for the owner: [ADR-103](docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md) (where the
    fact travels), [ADR-104](docs/decisions/ADR-104-program-words-by-default.md) (the program words by default, the
    whole command line only on `show --cmdline`) and
    [ADR-105](docs/decisions/ADR-105-program-checked-by-process-name.md) (the PID-reuse check). B932 ran in the merged
    `pixi run e2e`, and `pixi run roslurk show /talker --on 71` beside the bench.

    An independent audit of the merged branch (2026-11-30) found 15 defects; R971 to R986 fix them
    ([spec/SPEC-cli.md](spec/SPEC-cli.md) and [spec/SPEC-web.md](spec/SPEC-web.md), "Release audit"). Three builder's
    rulings wait for the owner: [ADR-116](docs/decisions/ADR-116-a-newline-in-a-name-prints-escaped.md) (a newline
    in a name), [ADR-117](docs/decisions/ADR-117-the-announced-hash-picks-among-every-source.md) (definitions by the
    announced hash) and [ADR-118](docs/decisions/ADR-118-python-3-12-to-3-13-and-cyclonedds-11-1.md) (Python 3.12 or
    3.13, `cyclonedds` 11.1). Task 189 now publishes from a new repository; Tasks 239 to 244 are what the audit left
    open.

12. **`distros`: roslurk reads six ROS 2 distributions.** Built 2026-11-30 beside `release`. A bench starts the
    real demo nodes of Humble, Iron, Jazzy, Kilted, Lyrical or Rolling beside roslurk: one pixi environment per
    distribution, a Docker image for Iron ([ADR-110](docs/decisions/ADR-110-a-bench-of-each-distributions-own-nodes.md)).
    Try it: `pixi run test-distro humble` (12 tests, about 80 s). What the bench found and what changed:
    - Kilted's Fast DDS showed no node name and no message of a type with a sequence. roslurk's readers now announce
      no type and match by name ([ADR-111](docs/decisions/ADR-111-readers-announce-no-type.md)), and fetch no type
      from a ROS writer ([ADR-112](docs/decisions/ADR-112-a-ros-writers-type-is-not-fetched.md)).
    - On Humble the page decoded 19 message types with Jazzy's layout. The built-in definitions now cover Humble,
      Jazzy, Kilted and Lyrical ([ADR-113](docs/decisions/ADR-113-one-message-database-for-four-distributions.md)).
    - `eval "$(roslurk env 72:lo)"` broke every `ros2` command on Cyclone DDS 0.10, and a `lo` observer missed the
      Cyclone DDS 11 nodes of a localhost-range system
      ([ADR-114](docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)).
    - Fast DDS 3 announces a machine ID as the host ([ADR-115](docs/decisions/ADR-115-fast-dds-3-machine-id-is-this-host.md)).

    The spec is R1001 to R1008 in the observer, snapshot, CLI and web specs; the steps are in
    [tasks/plan.md](tasks/plan.md), Phase 13; Tasks 220 to 227 are built ([tasks/archive/distros.md](tasks/archive/distros.md)). The README has the table. What is left:
    the owner's word on the six rulings, and Tasks 228 to 237 (what was not measured or not fixed).

13. **`early-rows`: the systems list fills while the scan runs.** Built 2026-11-30 on the branch `streaming-scan`.
    The owner: "too long before first see anything ... everytime i open website i need to wait full scan before
    seeing anything." What changed:
    - The scan reports its result so far each time it changes, and `roslurk scan --json --stream` prints each one
      as a line ([ADR-121](docs/decisions/ADR-121-the-scan-reports-partial-results.md)).
    - The scan probes the shell's domain, `ROS_DOMAIN_ID` or 0, on `lo` and on each physical interface with one
      IPv4 address from its first moment, with one read-only observer each
      ([ADR-122](docs/decisions/ADR-122-quick-look-at-the-shells-domain.md)). On the bench the row of that domain
      came 0.44 to 0.49 s after the scan started; before, it came when the 10 s were over. An interface with two
      subnets, as the laptop on the B2's cable has, is not probed yet (Task 257).
    - `serve` streams the partial results to the page and remembers its last finished scan, so a reload shows
      rows at once, under `Rows from a scan N s ago`
      ([ADR-123](docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md)).

    The spec is R1020 to R1026 in [spec/SPEC-scan.md](spec/SPEC-scan.md), R1027 in
    [spec/SPEC-observer.md](spec/SPEC-observer.md), R1030 to R1036 in [spec/SPEC-web.md](spec/SPEC-web.md) and R1037
    in [spec/SPEC-cli.md](spec/SPEC-cli.md); the steps are in [tasks/plan.md](tasks/plan.md), Phase 14; Tasks 246 to
    253 are built ([tasks/archive/early-rows.md](tasks/archive/early-rows.md)). Try it:
    `pixi run roslurk serve --port 8767`, or `pixi run roslurk scan --json --stream`. What is left: the owner's word
    on the three rulings and the owner checks H1020 to H1022 on the robot's network (Task 254), and Tasks 255 to
    257: how long the probes stay on the robot's network, rows that leave the list when the first fresh row comes,
    and what was measured on one machine only.
14. **Finish `zenoh`: roslurk reads an rmw_zenoh system as it runs.** Built 2026-12-02 (Tasks 296 to 309); the
    review's findings fixed (Tasks 312 to 320); checkpoint passed 2026-12-02 (Task 310). The owner:
    "orchestrate full zenoh support for roslurk ... in bev_ws". The `bev_ws` stack runs on `rmw_zenoh_cpp` 0.2.13,
    domain 80, with one router on port 7447. The owner took `zenoh` off the Parked list
    ([ADR-143](docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)); the builder's eleven rulings,
    [ADR-144](docs/decisions/ADR-144-zenoh-address-names-one-router.md) to
    [ADR-154](docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md), are open for the owner. CONSTRAINTS.md has a
    Zenoh floor: a client session that declares nothing, taps through a ring, and no test on port 7447.
    The spec is R1100 to R1103 and R1132 in [spec/SPEC-scan.md](spec/SPEC-scan.md), R1104 to R1117 and R1133 to
    R1135 in [spec/SPEC-observer.md](spec/SPEC-observer.md), R1118 and R1119 in
    [spec/SPEC-snapshot.md](spec/SPEC-snapshot.md), R1120 in [spec/SPEC-doctor.md](spec/SPEC-doctor.md), R1121 to
    R1124 and R1130 in [spec/SPEC-web.md](spec/SPEC-web.md) and R1125 to R1129 and R1131 in
    [spec/SPEC-cli.md](spec/SPEC-cli.md); the steps are in
    [tasks/plan.md](tasks/plan.md), Phase 15. The README's section "A Zenoh system" says what it reads and its
    limits. Try it: `pixi run roslurk serve --on zenoh:80`. What is left, Task 311: the owner's word on the rulings,
    and the owner checks H1102, H1113, H1114, H1117, H1121 and H1127 (optional). One measured risk is open for the
    owner: a burst of token changes holds its sender while roslurk's session receives it (SPEC-observer, Known risks).

## Read in this order

Stop at any step. Each step is enough on its own.

| # | File | Read it for | Time |
|---|---|---|---|
| 1 | this page | where we are | 3 min |
| 2 | [README.md](README.md) | how to use the tool. Try the commands on `--on 77:lo` | 10 min |
| 3 | [tasks/plan.md](tasks/plan.md), first section only | the slices in order, with what each delivers | 5 min |
| 4 | [tasks/todo.md](tasks/todo.md), the next task only | exactly what to do now, with checkboxes | 5 min |
| 5 | [spec/capability-map.md](spec/capability-map.md) | the 6 code modules on one page, and how data flows through them | 5 min |
| 6 | `spec/SPEC-<module>.md` | the full rules of one module. Read only the one your task touches (`clickable-graph` touches [SPEC-web.md](spec/SPEC-web.md); `inspect` touches SPEC-observer, SPEC-snapshot and SPEC-web; `networks` touches SPEC-scan, SPEC-snapshot, SPEC-web and SPEC-cli; `doctor` touches SPEC-doctor, SPEC-web and SPEC-cli; `trace` touches SPEC-cli and SPEC-snapshot; `timeline` touches SPEC-snapshot, SPEC-web and SPEC-cli; `zenoh` touches all six) | when needed |
| 7 | [CONSTRAINTS.md](CONSTRAINTS.md) | what every change must pass | before you write code |
| 8 | [docs/decisions/](docs/decisions/README.md) | why something is the way it is: one ADR per decision | when you ask "why?" |
| 9 | [docs/research/](docs/research/) | spike results, DDS facts, the CLI use-case study | background only |

## Words

| Word | Meaning |
|---|---|
| slice | One piece of work that ships and gets checked on its own. The list above |
| module | One part of the code: `snapshot`, `observer`, `scan`, `doctor`, `web`, `cli`. A slice can touch several modules |
| spec | One file per module in `spec/`. It says what the module must do |
| ADR | Architecture decision record: one file per decision, with the options we rejected |
| owner check | A check that needs you: your eyes, your sim, your shell |
| tap | One best-effort reader that `roslurk serve` opens on a topic an open page names, from `inspect` on |
| hub | One observer and its open pages, per address that a page names, inside `roslurk serve`, from `networks` on |
| systems list | The page's list of what `roslurk scan` finds, with the shell's own address as one row, from `networks` on |
| finding | One wiring fault that a `doctor` check found, with a severity: error, warning or info, from `doctor` on |
| link | Two nodes joined by one topic or one action, from `trace` on |
| change | One fact of the graph that was added, removed or has another value, keyed by names, from `trace` on |
| history | The past snapshots one hub of `roslurk serve` keeps, from `timeline` on |

## Ids

Specs and tests cite short ids. The letter says what kind of thing it is:

| Letter | Kind | Runs with |
|---|---|---|
| R | requirement: one "SHALL" sentence in a spec | none |
| F | fast test, no network | `pixi run test` |
| S | slow test on real ROS nodes, domains 71 to 73 | `pixi run -e bench test-slow` |
| W | web unit test | `pixi run web-test` |
| B | browser test | `pixi run e2e` |
| C | measurement: a number recorded against a threshold | the test that records it |
| H | owner check | you, by hand |
| U | use case of the CLI study | none |

Ids under 100 come from `skeleton` and `clickable-graph`. Ids from 101 up come from `find-and-look`, ids from
201 up from `readable-graph`, ids from 301 up from `inspect`, ids from 401 up from `networks`, and ids from 501 up
from `doctor`, ids from 601 up from `groundwork`, ids from 701 up from `trace`, and ids from 801 up from
`timeline`. Ids from 1001 up come from `distros`, ids from 1020 up from `early-rows`, and ids from 1100 up from
`zenoh`. A test's
function name carries its id, for example `test_f150_readme_names_every_command`.

## How one slice runs

Spec → tasks in `tasks/todo.md` → build test-first → check the boxes → owner checks → mark the slice done in
`tasks/plan.md`.
