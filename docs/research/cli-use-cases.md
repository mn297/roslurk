# roslurk as a CLI first: use cases

Written 2026-11-19. This is a product-needs study, not a spec. The owner cut it on 2026-11-20 (see "Owner's cut" at the
end). The slice that was built from the cut is specified in [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and
[../../spec/SPEC-scan.md](../../spec/SPEC-scan.md). The slices and their order are in
[../../tasks/plan.md](../../tasks/plan.md).

The output sketches on this page are invented to show a shape. The built output differs, and it is ASCII only
([ADR-029](../decisions/ADR-029-ascii-output.md)). Notes marked "Later:" add what was measured after this page was
written; the rest is the page as the owner read it.

## The answer in short

- **The snapshot is the product.** A snapshot is the full graph of one system at one moment, as data. The CLI prints
  it, filters it, checks it and compares it. The browser draws it. Both read the same data.
- **We are half there.** `roslurk dump` already prints the same snapshot JSON that the browser receives. The change is
  one of order and emphasis, not a rewrite.
- **36 of the 44 use cases below need discovery data only.** Discovery data is what nodes announce about themselves.
  Reading it costs the watched system nothing. Only rates, bandwidth and message contents need a subscription.
- **The CLI wins on reach.** It works over SSH, in Docker, in CI, in a launch script and in an AI agent's loop. A
  browser UI needs a free port, a forwarded port and a human.
- **The UI keeps one job the CLI cannot do:** show the shape of a 300-node graph, and scrub through time.

## Who uses it

| User | Where they work | What they need from the output |
|---|---|---|
| Learner | One laptop, tutorials | One command, no setup, a readable answer |
| Robot developer | One robot or one sim | Fast answers to "who talks to whom" and "why is this silent" |
| Integrator | Robot, laptop and sim on several networks | Which domain, which machine, which network |
| Large-stack engineer | Autoware-class stack, one subsystem is theirs | Filters. Their part only, never the whole list |
| Field engineer | SSH into a robot, no browser | Text that fits a terminal, exit codes |
| CI or release engineer | No human present | Stable JSON, exit codes, a file to compare against |
| Script or AI agent | A shell loop | The same: JSON and exit codes |

## The scale ladder

A tier is a size class of system. Each tier adds a new first question and breaks another part of today's tools.

| Tier | Example | Size | First question | What breaks today |
|---|---|---|---|---|
| T0 Hello world | `talker` and `listener` | 2 nodes, 1 user topic | "Did it work?" | Nothing. `ros2 topic list` is enough. roslurk must not be slower or harder |
| T1 Tutorial robot | turtlesim, a TurtleBot3 sim | About 10 nodes, tens of topics (estimate) | "Why does B not hear A?" | The first QoS and remap mistakes. The answer takes three commands |
| T2 One real robot | The owner's b2 sim. A Nav2 or MoveIt stack | b2 measured 2026-11-19: 25 nodes, 48 topics, 195 services, 10 participants | "What feeds what?" | Lists pass one screen. Tracing one chain takes a command per hop |
| T3 Several machines | Robot, laptop and sim. A fleet with one namespace per robot | T2 times the machine count | "Which machine, which domain, which network?" | `ros2` shows one domain and one RMW per shell. RMW is the ROS layer that picks the transport: Fast DDS, Cyclone DDS or Zenoh |
| T4 Large stack | Autoware | Hundreds of nodes, over 1000 topics (estimate, not measured here). roslurk's target is 300 nodes and 1000 topics | "Show me only my part" | Every flat list is useless. `rqt_graph` draws a hairball |
| T5 No human | CI, launch scripts, fleet checks, AI agents | Any | "Is the graph what we expect?" | No stable machine output and no graph-level exit code, to my knowledge |

The b2 numbers come from `roslurk dump --domain 77 --iface lo`, run on 2026-11-19. (Later: those two flags became
`--on 77:lo`, [ADR-026](../decisions/ADR-026-address-option.md).) The 195 services on 25 nodes are almost all
parameter services that every node creates. So even at T2 the default output must hide infrastructure, or the user's
own 48 topics drown.

## Use cases

Each row is one question in the user's words.

- **From** is the smallest tier where the question starts to hurt.
- **Needs** is the data it takes:
  - **D**: discovery only. No cost to the watched system.
  - **S**: a subscription. The observer receives the messages, so it costs bandwidth.
  - **L**: the local machine only. It reads process data from the host.
  - **H**: history. Something must have been recording.
- Command names are sketches, not decisions.

### A. Orient: is anything there?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U1 | Is anything running, and on which domain, transport and network? | T0 | Guess `ROS_DOMAIN_ID` and try each | `roslurk scan` | D |
| U2 | Why do I see nothing? | T0 | `ros2 doctor`, `ros2 multicast`, a forum search | `roslurk scan` says what it tried: localhost-only, bound to `lo`, other RMW | D |
| U3 | How big is this system and what is it made of? | T1 | `ros2 node list \| wc -l` | `roslurk` with no arguments: counts, namespaces, hosts, vendors | D |
| U43 | Is someone else's system on my domain? Whose processes are those? | T3 | Not shown. The symptom is a robot that obeys another laptop | `roslurk scan`: hosts, users and process names per row | D |
| U44 | Which domain IDs are free on this network? | T3 | Ask the lab | `roslurk scan` lists the used ones | D |

U1, U2, U43 and U44 are one command. "Scan: find the active tranches" below describes it.

### B. List and find

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U4 | What nodes, topics, services and actions exist? | T0 | Four `list` commands | `roslurk ls` | D |
| U5 | Who publishes `PointCloud2`? What is under `/perception`? | T2 | `ros2 topic list -t \| grep`, then `topic info` per hit | `roslurk ls /perception --type '*PointCloud2'` | D |
| U6 | Tell me everything about this node | T1 | `ros2 node info`: no QoS, no process | `roslurk show /node` | D |
| U7 | Who is on this topic, with which QoS? | T1 | `ros2 topic info -v` | `roslurk show /topic` | D |

### C. Trace: who talks to whom?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U8 | What feeds this node, and what does it feed? | T2 | `node info`, then one `topic info` per topic | `roslurk graph /node --up 2 --down 1` | D |
| U9 | How does data get from the lidar driver to the controller? | T2 | By hand, or by eye in `rqt_graph` | `roslurk path /lidar_driver /controller` | D |
| U10 | If this node dies, what is downstream? | T4 | By hand | `roslurk graph /node --down all` | D |
| U11 | Give me this subsystem as a diagram for a doc or a review | T2 | An `rqt_graph` screenshot | `roslurk graph /perception --format mermaid` | D |

### D. Diagnose: what is wired wrong?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U12 | Which publisher and subscriber pairs have QoS that cannot match? | T1 | `ros2 doctor` has a QoS check (not retested here). Else read `topic info -v` | `roslurk doctor` | D |
| U13 | Which topics are dead ends: publishers with no subscriber, or the reverse? | T1 | By eye | `roslurk doctor` | D |
| U14 | Does one topic carry two types? | T2 | By eye in `topic list -t` | `roslurk doctor` | D |
| U15 | Do two nodes share one name? | T2 | A warning in `ros2 node list` | `roslurk doctor` | D |
| U16 | Is `/scan` versus `/scan_raw` a remap mistake? Is `/cmd_vel` versus `/robot1/cmd_vel` a namespace mistake? | T2 | By eye | `roslurk doctor` (a name-similarity guess, so it can be wrong) | D |
| U17 | Which endpoints does no node claim? | T3 | Not shown | `roslurk doctor` | D |

One warning from the data: in our synthetic 300-node fixture, 74 of 1000 topics have a publisher and no subscriber. A
real stack also has many harmless dead ends, such as debug topics. So `doctor` needs severity levels and a way to
silence known findings, or nobody reads it at T4.

### E. Measure: is data flowing?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U18 | At what rate do these topics publish? | T1 | `ros2 topic hz`, one topic per call in Jazzy (newer distros may take several; not checked) | `roslurk hz '/sensing/**'` | S |
| U19 | Which topics have a publisher and send nothing? | T2 | One `hz` per suspect | `roslurk hz --silent` | S |
| U20 | Which topics use the most bandwidth? | T2 | `ros2 topic bw` per topic | `roslurk hz --bw` | S |
| U21 | Show me the messages | T0 | `ros2 topic echo` | Leave to `ros2` at first. roslurk has no message decoder yet | S |
| U22 | How long does data take along this chain? | T4 | Tracing tools, by hand | Parked | S |

### F. Watch: what changed?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U23 | Tell me when a node joins or leaves | T2 | Run `list` again and compare by eye | `roslurk watch`: one event per line | D |
| U24 | What differs between the graph before and after my change? | T2 | Not possible | `roslurk diff before.json after.json` | D |
| U25 | Block until the system is up, then go on | T2 | `sleep 10` in a script | `roslurk wait --node /controller --timeout 60` | D |
| U26 | What died at 14:02? | T3 | Not possible after the fact | `roslurk watch > log.ndjson`, read it later | H |

### G. Assert: is the graph what we expect?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U27 | Does the live graph match the expected one? Fail the build if not | T5 | Test code written by hand | `roslurk check expected.yaml` | D |
| U28 | Fail the build on a QoS mismatch | T5 | Not as one command | `roslurk doctor --fail-on error` | D |
| U29 | Keep the graph of each release and compare releases | T5 | Not possible | `roslurk dump > v1.2.json`, then `roslurk diff` | D |

### H. Process and host: where does it run?

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U30 | Which process, PID and host own this node? | T2 | `ps aux \| grep` | `roslurk show /node`. DDS only: rmw_zenoh sends no PID | D |
| U31 | Which nodes share one process? | T2 | `ros2 component list`, for containers only | `roslurk ls --by process`. Untested for component containers | D |
| U32 | Which executable and launch arguments started this node? | T2 | `ps`, by hand | `roslurk show /node`, local nodes only | L |
| U33 | How much CPU and memory does each node's process use? | T4 | `top`, by hand | Parked | L |
| U34 | Which machine hosts which nodes? | T3 | Not shown | `roslurk ls --by host` | D |

### I. Scale: keep the answer readable

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U35 | Show counts per namespace, not 300 lines | T4 | Not possible | `roslurk ls --depth 1` | D |
| U36 | Which topics and nodes are the hubs? | T4 | Not possible | `roslurk ls --sort links` | D |
| U37 | Hide `/rosout`, `/parameter_events`, `/clock`, TF and parameter services unless I ask | T0 | Hidden-topic flags only | The default. `--all` shows them | D |
| U38 | Let one filter work on every command | T2 | `grep` | A name glob as the first argument, plus `--type`, `--host` | D |

### J. Plug in

| ID | The user asks | From | With `ros2` today | roslurk sketch | Needs |
|---|---|---|---|---|---|
| U39 | Give me JSON for `jq`, a script or an agent | T5 | No general JSON output, to my knowledge | `--json` on every command | D |
| U40 | Now show me the picture | T2 | `rqt_graph` | `roslurk serve`. Exists | D |
| U41 | Let my `ros2` commands see the same networks as roslurk | T3 | Write Cyclone XML by hand | The `export CYCLONEDDS_URI=...` line. Exists | D |
| U42 | Work with no ROS sourced, on any distro, across DDS vendors | T3 | A shell per distro and RMW | Already true for DDS. Zenoh is the `networks-and-zenoh` slice | D |

### Out of scope

roslurk observes only. It does not publish, call services, set parameters, drive lifecycle states, launch nodes or
record bags. `ros2` does those well ([ADR-001](../decisions/ADR-001-observe-only.md)).

## Scan: find the active tranches

A tranche is one slice of the network where ROS processes can find each other: one transport, one domain ID and one
set of network interfaces. Every other roslurk command watches exactly one
tranche, so scan is the step before all of them.

**What makes two tranches differ**

| Part | Values | Splits systems apart? |
|---|---|---|
| Transport | `dds` or `zenoh` | Yes. A DDS node and an rmw_zenoh node never see each other |
| Domain ID | 0 to 232 | Yes |
| Interface | `lo`, `eno1`, `docker0`, ... | Yes, when a system binds to one interface only. The owner's b2 binds to `lo` |
| DDS vendor | Fast DDS, Cyclone DDS, RTI Connext | No. They share one discovery protocol. In spike 1 a Cyclone observer read a Fast DDS node. So the vendor is a column, not a row |
| Discovery mode | Multicast, localhost-only, Discovery Server | It changes how scan must look, not what the user joins |

**Sketch of the output.** The rows are shaped like spike 1's real scan and the b2 measurement of 2026-11-19. The layout
is invented. (Later: the built layout is in [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).)

```
$ roslurk scan
listening 10 s: 233 domain ports on lo, eno1, docker0 · local sockets · zenoh tcp/127.0.0.1:7447

TRANCHE         VENDORS                PROCS  HOSTS  FOUND BY
dds:0:eno1      Cyclone 10             10     1      multicast
dds:71:eno1     Fast DDS 1, Cyclone 1  2      1      multicast
dds:77:lo       Cyclone 10             10     1      local sockets, then a unicast probe
zenoh:73        rmw_zenoh, 2 sessions  ?      1      router tcp/127.0.0.1:7447

not checked: Fast DDS Discovery Server (pass --server HOST:PORT), shared-memory-only systems

$ roslurk scan -v dds:77:lo          # the processes behind one row
$ roslurk env dds:77:lo              # the line that puts a ros2 shell on that tranche
export ROS_DOMAIN_ID=77 CYCLONEDDS_URI='<Interfaces>...lo...</Interfaces>...'
$ roslurk ls --on dds:77:lo          # every other command takes the same address
```

**Where each column comes from**

| Column | Source | Status |
|---|---|---|
| Domain | The UDP port a discovery packet arrives on: `7400 + 250 * domain` | Verified in the RTPS spec. Worked in spike 1 on one host |
| Vendor | The first two bytes of the participant's ID | Measured for Fast DDS and Cyclone. `assemble.py` already maps them |
| Process, PID, host, user | Properties in the first announcement | Measured for Fast DDS 2.14 and Cyclone. rmw_zenoh sends no PID |
| Interface | The interface the packet arrived on | Untested. Spike 1 recorded the sender's IP, not the interface. (Later: the socket option `IP_PKTINFO` gives it, measured 2026-11-20) |
| Systems bound to `lo` | The local socket table names the domain and process. An observer with a `localhost` peer then reads the graph | Measured for Cyclone on b2. The socket table is not checked for Fast DDS. (Later: a Fast DDS talker with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` held a port pair, measured 2026-11-20) |
| Localhost-only systems | The same unicast probe | Worked in spike 1 |
| Zenoh | A session to the router. The tokens carry the domain ID | Worked in spike 1 with one local router. A router on another host needs its address; finding one by itself is untested |
| Node and topic counts | Not in the passive scan. roslurk must join the tranche for about 3 s | So counts are a `--deep` flag, or a second pass |

**What scan must be honest about**

- It takes about 10 s to be complete. Fast DDS answered in 1.2 s, Cyclone in 7.8 s. So it prints each row when it
  first hears it. (Later: with the bench running 5 s before the listen, C102 measured Fast DDS at 1.5 to 1.6 s and
  Cyclone DDS at 3.1 s.)
- It cannot hear a Fast DDS Discovery Server setup or a shared-memory-only system. It must say so in the output, as
  above, or "nothing found" reads as "nothing running".
- One host was tested. A second host on the network is untested.
- The passive part sends nothing. The unicast probe and `--deep` send discovery packets. The output says which one
  found each row.

**The `env` line is the adoption hook.** A user who cannot see their robot runs `roslurk scan`, copies one line, and
their own `ros2` commands work. They need to trust roslurk for nothing else. `serve --iface` already prints this line
for Cyclone. (Later: `--iface` became part of `--on ADDR`.) A Fast DDS shell needs a different line (`ROS_DOMAIN_ID`,
`RMW_IMPLEMENTATION`, and the discovery range for localhost-only systems). That line is untested.

## What a session looks like

These are sketches. The output is invented to show the shape, not measured.

**T0, hello world.** One command, one line of answer.

```
$ roslurk
domain 0 · dds · lo, eno1     2 nodes · 1 topic     (hidden: 2 infra topics, 14 services)
/talker ──/chatter [std_msgs/String]──▶ /listener
```

**T4, a large stack.** The same command prints a summary, because the full list would not help.

```
$ roslurk
domain 0 · dds · eno1     312 nodes · 1104 topics · 3 hosts
NAMESPACE      NODES  TOPICS
/sensing          41     180
/perception       88     310
/planning         97     402
...
doctor: 3 errors, 12 warnings  (run `roslurk doctor`)

$ roslurk ls /perception --type '*PointCloud2'
$ roslurk graph /perception/lidar/centerpoint --up 2
$ roslurk doctor /planning
```

**T5, no human.** Exit codes carry the answer.

```
roslurk wait --node /controller_server --timeout 60 || exit 1
roslurk doctor --fail-on error
roslurk dump > now.json && roslurk diff golden.json now.json
```

## What the ladder teaches

1. **One data model, many views.** Almost every command is a pure function of one snapshot: `ls`, `show`, `graph`,
   `path`, `doctor`, `diff`, `check`. That is cheap to build and cheap to test. The fixtures `snapshot_small.json` and
   `snapshot_300.json` already exist.
2. **Three run modes cover everything.**
   - One shot: observe, print, exit. Most commands.
   - Stream: print one event per line until stopped. `watch`, `hz`.
   - Server: `serve`, for the browser.
3. **The wait is the main CLI problem.** A one-shot command must first listen for the graph. Spike 1 measured 3.0 s
   until the graph stopped changing, and 7.8 s until a Cyclone participant was heard. `ros2` hides this wait with a
   background daemon, and that daemon is a known source of stale answers. Options:
   - Pay the wait on every call. Simple and never stale. `dump` does this today with `--seconds 4`.
   - Let any command take a saved snapshot: `roslurk ls --from now.json`. No wait, and it serves U24 and U29 for free.
   - Later: ask a running `roslurk serve` when one is up.
   - Recommended: the first two now. No daemon.
4. **The output is a contract.** A table for a terminal. `--json` for a pipe, with the schema version that the wire
   format already carries. Exit code 0 for clean, 1 for findings, 2 for "could not observe".
5. **Scale changes the default, not the command.** The same `roslurk` prints everything at T0 and a summary at T4.
   Infrastructure stays hidden at every tier.
6. **Subscriptions are a separate, later tier.** Rates and message contents cost bandwidth and need a message decoder
   that roslurk does not have. They are 5 of 44 use cases. `ros2 topic hz` and `echo` already work, and
   greenwave_monitor does rates well (see "Reference: greenwave_monitor").
7. **Where the CLI stops.** A path is text. A neighbourhood of 10 nodes is text. The shape of 300 nodes is a picture,
   and time is a scrubber. That stays the UI's job, and `roslurk serve` is how the CLI hands over.

## A possible command set

| Command | Covers | Cut |
|---|---|---|
| `roslurk` (summary) | U3, U35, U37 | First |
| `roslurk ls` | U4, U5, U31, U34, U36, U38 | First |
| `roslurk show` | U6, U7, U30 | First |
| `roslurk doctor` | U12 to U17, U28 | First |
| `roslurk dump`, `--json`, `--from` | U24, U29, U39 | First. `dump` exists |
| `roslurk serve` | U40 | Exists |
| `roslurk scan`, `roslurk env` | U1, U2, U41 to U44 | First for DDS: passive listen, local sockets, the `lo` probe. Zenoh rows and Discovery Server stay in `networks-and-zenoh` |
| `roslurk graph`, `roslurk path` | U8 to U11 | Second |
| `roslurk watch`, `diff`, `wait` | U23 to U26 | Second |
| `roslurk check` | U27 | Third |
| `roslurk hz` | U18 to U20 | Third |
| Echo, latency, process stats | U21, U22, U32, U33 | Parked |

Fifteen commands may be too many. `scan`, `ls`, `show` and `doctor` carry most of the value.

## How people install it

Two ways exist. They are not exclusive.

- **Standalone: `roslurk ...`.** One Python package. It needs no ROS install, so it works on any distro and in a bare
  container. This matches the "native observers, not rclpy" decision
  ([ADR-006](../decisions/ADR-006-native-observers.md)). Install outside pixi (`pipx` or `uvx`) is untested.
- **A `ros2` plugin: `ros2 eye ...`.** `ros2` loads extra commands from Python packages in the ROS environment. Users
  find it where they already look. But it must run inside ROS's own Python, and roslurk's Cyclone DDS binding would have
  to install there. That is untested and likely the hard part.

Recommended: standalone first. Add `ros2 eye` later as a thin command that starts the standalone program.

## Reference: greenwave_monitor

greenwave_monitor is NVIDIA's open tool for topic rates. The facts below come from its README, read on 2026-11-19:
https://github.com/NVIDIA-ISAAC-ROS/greenwave_monitor

- **What it does:** it subscribes to the topics you name and measures frame rate and latency. It publishes the result as
  ROS diagnostics. Services add and remove topics and set an expected rate for each.
- **How people run it:** `sudo apt install ros-${ROS_DISTRO}-greenwave-monitor`, then
  `ros2 run greenwave_monitor ncurses_dashboard`. A richer terminal UI, `r2s_gw`, is a separate package.
- **Reach:** Humble through Rolling. Apache-2.0. The README states no node or topic count.

What it teaches roslurk:

1. **Its install path is the adoption argument.** One `apt install` and one `ros2 run`. That is the bar. It favours
   shipping roslurk as a ROS package too, which the section above ranks second. This needs a second look.
2. **A terminal dashboard is a third front end.** It sits between one-shot text and the browser, and it works over SSH.
   roslurk's `watch` could grow into one. Not in the first cut.
3. **Expected values make a monitor useful.** greenwave checks a rate against an expected rate. roslurk's `check` does
   the same for the graph (U27).
4. **Do not rebuild it.** greenwave covers U18 and partly U19. roslurk can drop `hz` and hand over:
   `roslurk ls --type ... --names` gives the topic list that greenwave's launch file takes.

Where roslurk differs:

| | greenwave_monitor | roslurk |
|---|---|---|
| Question | Is data flowing at the right rate? | What exists, and how is it wired? |
| You must already know | The domain, the RMW and the topic names | Nothing. `scan` finds the tranche |
| How it attaches | A ROS node that subscribes | An observer that joins no graph and subscribes to nothing |
| Sees | One domain and one RMW | Every tranche it can reach |
| Needs | A sourced ROS of the same distro | No ROS |

The two fit in a row: `roslurk scan` finds the system, `roslurk doctor` checks the wiring, greenwave watches the rates.

## What this does to the plan

A proposal of 2026-11-19. The owner adopted it on 2026-11-20; the slices live in
[../../tasks/plan.md](../../tasks/plan.md).

- `skeleton` stays. Its snapshot and wire schema are what the CLI needs.
- A new CLI slice comes next: summary, `ls`, `show`, `doctor`, `--json`, `--from`. It needs no new observer work.
- Diagnostics get their own slice. They are discovery-only and are the strongest reason to install
  the tool.
- Scan splits. The DDS part (passive listen, local sockets, the `lo` probe, `env`) moves into the CLI slice,
  because it is the first question at every tier and spike 1 already proved it. Zenoh rows, Discovery Server and the
  browser's entry screen stay in `networks-and-zenoh`.
- The parked "expected-versus-actual graph diff" becomes `diff` and `check`, and gets a slice.
- Rates and the timeline UI move later.

## How it was tackled

1. The owner read this page and filled in the cut below (2026-11-20).
2. The plan was one session of hard questions on the top five use cases, to grill the cut. Whether it ran is not
   recorded.
3. The plan was recut, and the decisions were recorded as ADRs in
   [../decisions/README.md](../decisions/README.md).
4. One spec was written for the first CLI slice. Its content is in
   [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).

## Open decisions for the owner

| Question | Outcome |
|---|---|
| Standalone, `ros2` plugin, or both? See "How people install it" | Still open |
| Is the default output of bare `roslurk` a summary, or the help text? | A summary ([ADR-003](../decisions/ADR-003-first-cli-slice.md)); it also lists every node and topic of a graph with at most 12 visible nodes ([ADR-032](../decisions/ADR-032-summary-lists-small-graphs.md)) |
| Does `doctor` ship in the first cut, or after `ls` and `show`? | After: `doctor` is the second slice ([ADR-003](../decisions/ADR-003-first-cli-slice.md)) |
| Does the UI work pause until the CLI slice is done, or run in parallel? | It pauses: `skeleton` ends after its step 5, and `clickable-graph` waits for `find-and-look` ([ADR-002](../decisions/ADR-002-cli-first.md)) |
| Is the tranche address `dds:77:lo` the one way to pick a system on every command? The flags were `--domain` and `--iface` | Yes: one option `--on ADDR` ([ADR-026](../decisions/ADR-026-address-option.md)) |
| Does roslurk drop `hz` and point to greenwave_monitor? | Still open. Rates stay out of the CLI for now ([ADR-034](../decisions/ADR-034-rates.md)) |

## Owner's cut

Decided on 2026-11-20. The specs are [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and
[../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).

- First slice: `find-and-look`. `scan`, `env`, the summary, `ls` and `show`, with `--json` and `--from`. It covers U1 to
  U7, U30, U34, U35, U37 to U39 and U41 to U44.
- The browser work pauses: `skeleton` ends after its step 5, and `clickable-graph` waits for `find-and-look`.
- One address option, `--on`, replaces `--domain` and `--iface`.
- `doctor` is the second slice.

Still open: standalone program or ROS package first, and whether roslurk drops `hz` for greenwave_monitor.
