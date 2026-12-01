# ros_graph_debugger (Ryohei Sasaki): runtime DevTools for ROS 2, as an rclpy agent

Repo: `third_party/ros_graph_debugger/`. Paths below are relative to the repository root.
Short form: `R/` = `third_party/ros_graph_debugger/`. So `R/ros_graph_debugger/analysis.py:41` is the package file.

The code blocks on this page quote ros_graph_debugger, which is licensed Apache-2.0 (Ryohei Sasaki). Each block names
its file and lines.

Result first: the web notes hold up. Every claimed feature exists in code: rates, QoS mismatch, issues with evidence,
timeline scrub, TF freshness, fleet view, MCP server, record and replay. All live data comes from one rclpy node,
`ros_graph_debugger`. That node also auto-subscribes to up to 12 data topics and calls `GetState` on lifecycle nodes.
The issue engine is 17 hand-written rules re-run from scratch every second. It has no stable ids, no deduplication, no
silencing and no expiry. Its QoS check covers 5 policies, from rclpy's view of QoS. It has no check for two types on
one topic or for duplicate node names: it hides both. Timeline scrub works only on recordings, never on the live view.

## 1. What it is

- A ROS 2 package (`ament_python`) with a live agent and an offline CLI, `rgd`. The agent is an rclpy node plus a
  FastAPI server on port 3939. A Cytoscape page shows the graph, metrics and an issue panel
  (`R/ros_graph_debugger/agent.py:1-6`; `R/README.md:16-23`).
- It targets Autoware, Nav2 and MoveIt through "profile packs": topic groups plus expected rates
  (`R/profiles/nav2.yaml`; `R/ros_graph_debugger/profile.py:1-5`).
- Activity (from `git -C R log`, read only): branch `main` has 76 commits, all by "Ryohei Sasaki". First 2026-06-03
  ("Initial commit: ros_graph_debugger v0.1", `ffb1525`). Last 2026-10-14 ("test: independently audit real trace
  loss artifacts (#42)", `1994d33`). No commits between 2026-06-11 and 2026-10-11. 42 remote branches hold 71 more
  commits by "ryohei sasaki" and 18 by "Claude" (an AI author). Version 0.5.0 (`R/ros_graph_debugger/__init__.py:1`).

## 2. Features

| Feature | Where |
|---|---|
| Live graph from the rclpy graph API, polled every 1 s | `R/ros_graph_debugger/node.py:221, 228-238`; `R/ros_graph_debugger/graph_build.py:31-99` |
| Per-endpoint QoS and a QoS mismatch check over 5 policies | `R/ros_graph_debugger/qos_compat.py:35-73`; `R/ros_graph_debugger/graph_build.py:70, 81` |
| Topic rate, bandwidth, avg and p95 size, from raw subscriptions ("probes") | `R/ros_graph_debugger/node.py:73-142, 337-381` |
| Header-stamp age p50/p95 ("latency Tier A") | `R/ros_graph_debugger/node.py:355-368, 140-141` |
| rclcpp topic statistics read from `/statistics` ("Tier B") | `R/ros_graph_debugger/statistics.py:95-176`; `R/ros_graph_debugger/node.py:197-203` |
| App-reported processing time topics, up to 300 | `R/ros_graph_debugger/node.py:63-64, 241-258` |
| Callback durations from `ros2 trace` CTF files ("Tier C"), offline | `R/ros_graph_debugger/cli.py:273-304`; `R/ros_graph_debugger/agent.py:103-112` |
| TF freshness per (parent, child) edge | `R/ros_graph_debugger/node.py:384-413` |
| `/diagnostics` statuses as issues | `R/ros_graph_debugger/node.py:416-421`; `R/ros_graph_debugger/analysis.py:182-201` |
| Lifecycle state via `GetState` service calls | `R/ros_graph_debugger/node.py:261-305` |
| Services and actions, client with no server | `R/ros_graph_debugger/services.py:37-72` |
| Node to process mapping with a confidence label; CPU and RSS | `R/ros_graph_debugger/procmap.py:56-92`; `R/ros_graph_debugger/process_metrics.py:41-54` |
| Issue engine, 17 kinds, with evidence and suggested actions | `R/ros_graph_debugger/analysis.py:26-276` |
| Health verdict `ok` / `degraded` / `critical` plus headline | `R/ros_graph_debugger/health.py:14-38` |
| Pipeline path: walk up and down from a node, following the lowest-rate link | `R/ros_graph_debugger/pipeline.py:52-82, 117-158` |
| Readiness bar: worst status per profile stage | `R/ros_graph_debugger/web/app.js:91` (`renderReadiness`) |
| Record to NDJSON, replay with a time scrubber, HTML/Markdown report | `R/ros_graph_debugger/cli.py:23-60, 63-112, 115-139`; `R/ros_graph_debugger/replay.py:41-85` |
| `rgd diff` (regression between two recordings), `rgd assert` (contract gate) | `R/ros_graph_debugger/diff.py:19-102`; `R/ros_graph_debugger/assertions.py:92-141` |
| Offline bag analysis (rosbag2 / MCAP) into the same recording format | `R/ros_graph_debugger/cli.py:307-374`; `R/ros_graph_debugger/bag_analyze.py:1-21` |
| Fleet: merge several agents' snapshots, host-prefixed | `R/ros_graph_debugger/federation.py:40-135, 157-194` |
| MCP server, 16 tools, stdio proxy over the REST API | `R/ros_graph_debugger/mcp_server.py:29-146` |
| Demo: scripted 40-frame recording, served with no ROS | `R/ros_graph_debugger/replay.py:183-284`; `R/ros_graph_debugger/cli.py:76-78` |
| "Cinema" replay and WebM export in the browser | `R/ros_graph_debugger/web/app.js:1634` (`startCinema`), `:1799` (`exportCinemaWebm`) |
| Terminal dashboard `rgd top` | `R/ros_graph_debugger/cli.py:429-482` |
| GitHub Action that comments a graph diff on a PR | `R/action.yml:27-31` |

## 3. Data path

### 3a. How it learns the graph

- One rclpy node named `ros_graph_debugger` (`R/ros_graph_debugger/node.py:159`), spun by a custom single-thread
  executor (`R/ros_graph_debugger/agent.py:118-129`; `R/ros_graph_debugger/probe_executor.py:33-50`).
- Every 1 s, `build_graph` calls the rclpy graph API (`R/ros_graph_debugger/graph_build.py:46-97`):
  - `get_node_names_and_namespaces()` to seed nodes (`:47`);
  - `get_topic_names_and_types()` (`:52`);
  - per topic, `get_publishers_info_by_topic` and `get_subscriptions_info_by_topic`, which carry QoS (`:57-70`);
  - per node, `get_service_names_and_types_by_node` and `get_client_names_and_types_by_node` (`:85-97`).
- Nodes come mainly from endpoint info. The docstring says endpoint discovery "propagates more reliably than the
  node-name graph" (`R/ros_graph_debugger/graph_build.py:3-7`).
- It hides itself and the ros2cli daemon by name (`R/ros_graph_debugger/graph_build.py:18, 36`).
- It drops `_NODE_NAME_UNKNOWN_` endpoints (`R/ros_graph_debugger/graph_build.py:20, 24-25`).
- Domain and RMW come from the environment. README says: "Match `ROS_DOMAIN_ID` / `RMW_IMPLEMENTATION` to your robot"
  (`R/README.md:81`). No domain search found.

### 3b. How it measures rates

- **Which topics.** Probing is on by default (`R/ros_graph_debugger/config.py:19`; `--no-probe` turns it off,
  `R/ros_graph_debugger/agent.py:36-37, 75`). With no `--probe-topic` or `--probe-regex`, it probes every topic in graph
  order until 12 are probed (`R/ros_graph_debugger/node.py:308-335`; `R/ros_graph_debugger/config.py:23`). It skips
  `/rosout`, `/parameter_events` (`R/ros_graph_debugger/node.py:70`) and four large types (Image, CompressedImage,
  PointCloud2, LaserScan) unless asked (`R/ros_graph_debugger/node.py:56-61, 323-324`).
  README calls probing "opt-in" (`R/README.md:158, 295`). The code turns it on by default.
- **How.** A raw subscription (`raw=True`), best effort, volatile, keep last 5 (`R/ros_graph_debugger/node.py:171-176,
  374-376`). Each message adds its size and the middleware receive stamp to a 50-sample ring
  (`R/ros_graph_debugger/config.py:24`; `R/ros_graph_debugger/node.py:76-106`).
  - rate = (n − 1) / span. The span uses the RMW receive stamps when all are valid and rising, otherwise monotonic
    callback times. It never mixes the two clocks (`R/ros_graph_debugger/node.py:108-122`).
  - bandwidth = mean size × rate (`R/ros_graph_debugger/node.py:123-124`).
  - It deserializes each message once to look for `header.stamp`, and stops for types without a header
    (`R/ros_graph_debugger/node.py:355-368`).
- **Budget.** Not found. There is no message-rate or byte-rate budget. The only caps are 12 probes, 300 processing-time
  subscriptions (`R/ros_graph_debugger/node.py:64, 248-249`) and the large-type deny list.
- **Teardown.** Not found. No `destroy_subscription` call exists in `node.py`. A probe lives as long as the agent, and
  a probe on a vanished topic still holds one of the 12 slots.
- The rate window is 50 samples, not a time span. At 1 Hz the window spans about 50 s; at 1 kHz, about 50 ms.

### 3c. What it adds to the robot's network

| Added | Where |
|---|---|
| 1 ROS node `ros_graph_debugger`; through rclpy, at least 1 DDS participant | `R/ros_graph_debugger/node.py:159`; `R/ros_graph_debugger/agent.py:118` |
| Reader `/tf`: best effort, volatile, depth 50 | `R/ros_graph_debugger/node.py:183-186` |
| Reader `/tf_static`: reliable, transient local, depth 10 | `R/ros_graph_debugger/node.py:187-191` |
| Reader `/diagnostics`, depth 10 | `R/ros_graph_debugger/node.py:192-193` |
| Reader `/statistics` (default) or each `--statistics-topic` | `R/ros_graph_debugger/statistics.py:95-103`; `R/ros_graph_debugger/node.py:198-203` |
| Up to 12 raw data-topic readers (more with `--max-probe-topics`) | `R/ros_graph_debugger/node.py:327-381` |
| Up to 300 processing-time readers, if a profile or flag names a pattern | `R/ros_graph_debugger/node.py:241-258` |
| One `GetState` client per lifecycle node; a call every 2 s, at most one in flight, abandoned after 5 s | `R/ros_graph_debugger/node.py:211-218, 267-297` |
| Likely: a `/rosout` writer, a `/parameter_events` writer and parameter services. These are rclpy defaults; the code passes no options that turn them off | `R/ros_graph_debugger/node.py:159` (inference from rclpy, untested here) |

## 4. Design

### 4a. Pushing updates to the UI

- Full JSON snapshot per WebSocket client, every `stream_period` (1.0 s live), from a loop per connection
  (`R/ros_graph_debugger/server.py:30, 172-183`). No diffs. Replay streams every `min(0.25, interval)` s
  (`R/ros_graph_debugger/cli.py:100-102`).
- The page rebuilds and re-lays out only when the set of element ids changes. Otherwise it updates labels and classes
  in place (`R/ros_graph_debugger/web/app.js:294-320`, signature check at `:303`).
- The store is written by the spin thread and read by the server under one lock
  (`R/ros_graph_debugger/model.py:203-221`). A graph re-poll keeps the last probe metrics
  (`R/ros_graph_debugger/model.py:224-259`).

### 4b. Laying out large graphs

- Cytoscape with dagre, left to right, one global layout (`R/ros_graph_debugger/web/app.js:176-178`). No folding of
  namespaces found. Profile stages tint nodes (`R/ros_graph_debugger/web/app.js:121`).
- Large-graph aids: a "Network" table view, a "focus" briefing that slices to one node and its neighbours
  (`R/ros_graph_debugger/markdown.py:29-38`), and the flow animation switches off above 220 edges
  (`R/ros_graph_debugger/web/app.js:13, 1105`).
- No stated or tested graph size found (see section 8).

### 4c. Issue model (deep dive)

The record (`R/ros_graph_debugger/model.py:170-181`):

```python
@dataclass
class Issue:
    id: str                                   # counter: "issue_<kind>_<n>", see below
    severity: str                             # 'critical' | 'warning' | 'info'  (model.py:20-22)
    kind: str                                 # rule name, e.g. 'qos_mismatch'
    title: str                                # names the subject: f'QoS mismatch on {name}'
    explanation: str = ''
    evidence: list[str] = field(default_factory=list)          # free-text lines, not fields
    suggested_actions: list[str] = field(default_factory=list)
    related_nodes: list[str] = field(default_factory=list)
    related_topics: list[str] = field(default_factory=list)
    related_frames: list[str] = field(default_factory=list)    # TF frames
```

How issues live:

- **Run.** A 1 s timer calls `analyze(store, thresholds)` and replaces the whole list
  (`R/ros_graph_debugger/node.py:223, 447-461`). `analyze` builds the list from nothing each time
  (`R/ros_graph_debugger/analysis.py:26-34`). It also writes `topic.status` and `node.status` for the graph colours
  (`:35-38, 165`).
- **Severity.** Three levels; the list is sorted critical, warning, info (`R/ros_graph_debugger/analysis.py:23, 275`).
  The verdict is `critical` if any critical, `degraded` if any warning, else `ok`. Info never moves the verdict
  (`R/ros_graph_debugger/health.py:14-38`).
- **Ids.** A per-run counter: `f'{prefix}_{kind}_{n}'`, with `n` counting every issue in this run
  (`R/ros_graph_debugger/analysis.py:401-408`). Bottlenecks use their own counter, `bottleneck_likely_<n>`
  (`:317, 349`). So the same problem changes id when another issue appears before it. Ids are not stable.
- **Deduplication.** Not found in the live engine. Each rule emits once per subject per run, and the run starts empty.
  Offline, `rgd report` and `rgd diff` group issues by `(kind, title)` (`R/ros_graph_debugger/report.py:84`;
  `R/ros_graph_debugger/diff.py:38-39`). That pair is the de facto stable identity.
- **Silencing.** Not found in the live engine or UI. Only `rgd assert --ignore KIND` leaves a kind out of the verdict
  for that gate (`R/ros_graph_debugger/assertions.py:29-40`; `R/ros_graph_debugger/cli.py:541-542`).
- **Expiry and hysteresis.** Not found. An issue exists exactly while its rule holds in the current run. `rgd assert
  --settle S` drops the first S seconds and `--max-breach F` lets a check fail in a share of samples
  (`R/ros_graph_debugger/assertions.py:79-89, 122-134`).
- **Thresholds.** Defaults in `Thresholds` (`R/ros_graph_debugger/config.py:27-35`). Per-topic expectations come from a
  profile, `--expect TOPIC=HZ`, `POST /api/v1/config` or the MCP tool `set_expected_rate`. Exact topic wins, then the
  first matching regex (`R/ros_graph_debugger/config.py:79-105, 114-174`).

The 17 rules (all in `R/ros_graph_debugger/analysis.py`):

| Kind | Severity | Rule and threshold | Code | Test |
|---|---|---|---|---|
| `no_publisher` | warning | topic has subscribers and 0 publishers | `:41-53` | `R/test/test_analysis.py:20-32` |
| `no_subscriber` | info | topic has publishers and 0 subscribers. No infrastructure exclusion, so `/rosout` likely trips it on most systems | `:54-63` | `R/test/test_analysis.py:20-32` |
| `qos_mismatch` | critical | `topic.qos_status == 'mismatch'` (section 4d) | `:65-82` | `R/test/test_qos_compat.py:64-73`; `R/test/test_analysis.py:35-50` |
| `topic_stale` | critical | probed and `now − last_seen > 2000 ms` | `:84-100` | `R/test/test_probe_timestamps.py:30-43, 46-59` |
| `rate_drop` | warning | measured rate < expected min rate for the topic | `:102-118` | `R/test/test_statistics.py:156`; `R/test/test_bag_analyze.py:83-84` |
| `stale_data` | warning | header-age p95 > expected max age | `:120-138` | `R/test/integration/run_clock_scenario.py:64` (integration only) |
| `high_bandwidth` | info | bandwidth > 50 MB/s | `:140-150` | not found |
| `large_message` | info | p95 size > 1 MB | `:152-163` | not found |
| `tf_stale` | critical | non-static edge, agent receipt age > 1000 ms (`node.py:399-413`) | `:167-180` | bag path `R/test/test_bag_analyze.py:89-90`; live `_tf_snapshot`: not found |
| `diagnostics_error` | critical | level ≥ 2. Level 3 (STALE) also lands here and is titled "ERROR" | `:183-192` | `R/test/test_bag_analyze.py:91-92` |
| `diagnostics_warn` | warning | level 1 | `:193-201` | not found |
| `high_cpu` | warning | mapped process CPU > 90 % | `:203-217` | `R/test/test_analysis.py:76` |
| `lifecycle_not_active` | critical if an output has a waiting subscriber or state is `errorprocessing`, else warning | state in unconfigured, inactive, finalized, errorprocessing | `:219-249` | `R/test/test_lifecycle.py:60-100` |
| `no_service_server`, `no_action_server` | warning | a client and no server among per-node lists; parameter services excluded | `:251-267`; `R/ros_graph_debugger/services.py:20-34, 63-72` | `R/test/test_services.py:57-80` |
| `slow_callback` | warning; critical above 2× budget | callback p95 > budget (100 ms default, per-topic from profile) | `:279-310` | `R/test/test_analysis.py:85-125` |
| `bottleneck` | critical if CPU-hot, else warning | a node's published topic is below its expected rate | `:313-362` | `R/test/test_analysis.py:53-80` |

Side findings: `high_rss_bytes` exists as a threshold but no rule reads it (`R/ros_graph_debugger/config.py:34`; grep
finds no other use). Evidence often carries honest scope lines such as "delivery completeness: unknown"
(`R/ros_graph_debugger/analysis.py:375-389`).

### 4d. QoS compatibility rules (deep dive)

The check is a pure function over every publisher × subscriber pair on a topic
(`R/ros_graph_debugger/qos_compat.py:60-65`). The publisher *offers*, the subscriber *requests*.

| Policy | Mismatch when | Code | Test |
|---|---|---|---|
| reliability | pub `best_effort`, sub `reliable` | `R/ros_graph_debugger/qos_compat.py:39-40` | `R/test/test_qos_compat.py:26, 40` |
| durability | pub `volatile`, sub `transient_local` | `:41-42` | `R/test/test_qos_compat.py:27, 41` |
| deadline | sub sets a period, and pub offers none (infinite) or a longer one | `:24-28, 43-46` | `R/test/test_qos_compat.py:28-29, 42-43` |
| liveliness kind | rank `automatic`=0 < `manual_by_topic`=1, and pub rank < sub rank | `:21, 47-51` | `R/test/test_qos_compat.py:30, 44, 46` |
| liveliness lease | like deadline | `:52-56` | `R/test/test_qos_compat.py:31-32, 45` |

- Topic status: `unknown` without both a publisher and a subscriber; `mismatch` if any pair fails; else `ok`
  (`R/ros_graph_debugger/qos_compat.py:68-73`).
- Evidence: up to 6 lines, one per failing pair and policy, e.g. `/lidar → /fusion: deadline: publisher offers
  200 ms, subscriber requests 100 ms` (`R/ros_graph_debugger/analysis.py:392-398`; `R/test/test_qos_compat.py:52-59`).
- Durations: an rclpy `Duration` becomes ms. Zero or ≥ 10^17 ns becomes `None` = infinite. The comment says Fast DDS
  encodes infinite as about 2^31 s and Cyclone as about 2^63 ns (`R/ros_graph_debugger/qos_utils.py:39-49`).
- `system_default` and `unknown` never mismatch: the code compares exact strings (`R/test/test_qos_compat.py:46`).
- Live test: an rclpy node makes a 200 ms deadline publisher and a 100 ms subscriber and expects `mismatch`
  (`R/test/test_qos_compat.py:76-110`). A multi-process CI scenario does the same with helper roles
  `deadline_pub` / `deadline_sub` (`R/test/integration/run_scenario.py:16`; `R/test/integration/helper_node.py:36-41`).
- Not checked (not found): durability `transient` and `persistent`, liveliness `manual_by_participant`, ownership,
  presentation, partition, destination order, data representation, type consistency. rclpy's endpoint info does not
  expose most of these, so the tool cannot see them.
- It never confirms with rmw's requested/offered-incompatible-QoS events (grep finds no event callbacks). The verdict
  is static, from the graph alone.

### 4e. Other wiring checks

| Check | Status | Evidence |
|---|---|---|
| Dead end: subscriber with no publisher | yes, warning | `R/ros_graph_debugger/analysis.py:41-53` |
| Dead end: publisher with no subscriber | yes, info | `R/ros_graph_debugger/analysis.py:54-63` |
| Two types on one topic | not found; hidden. `build_graph` keeps only the first type: `ttype = ttypes[0]` | `R/ros_graph_debugger/graph_build.py:53` |
| Duplicate node name | not found; hidden. Nodes are a dict keyed by full name, so two nodes merge into one | `R/ros_graph_debugger/graph_build.py:35-42` |
| Unmatched endpoints (DDS says not matched) | not found; only the static QoS rule | section 4d |
| Service or action client with no server | yes, warning | `R/ros_graph_debugger/services.py:63-72` |
| Lifecycle node not active | yes; needs a service call | `R/ros_graph_debugger/node.py:267-297`; `R/ros_graph_debugger/lifecycle.py:18-43` |
| TF: stale dynamic edge | yes, critical; uses agent receipt time, not `header.stamp` | `R/ros_graph_debugger/node.py:390-413` |
| TF: cycles, two parents, broken chain | not found | grep for cycle / parent checks finds none |

### 4f. Rates and latency

- Probe rate and bandwidth: section 3b.
- Topic statistics: rate = 1000 / avg period of the slowest subscriber; a window with 0 samples reads 0 Hz, so a dead
  sensor trips its rate rule (`R/ros_graph_debugger/statistics.py:146-167`). The message names a node, not a topic.
  Attribution is "explicit", "single_sub", "ambiguous" or "unknown_node"; only attributed rows count
  (`R/ros_graph_debugger/statistics.py:114-133`). Rows older than 10 s drop (`:36`).
- A probe measurement wins over statistics (`R/ros_graph_debugger/model.py:305-324`).
- Header age: deserialize, read `header.stamp`, subtract the node's ROS clock (`R/ros_graph_debugger/node.py:355-368`).
- In bags, `header.stamp` comes straight from the CDR bytes with no decode: bytes 0-1 must be a plain CDR
  encapsulation id, then `int32 sec` and `uint32 nanosec` at offset 4 (`R/ros_graph_debugger/bag_analyze.py:42-56`).

### 4g. History: timeline, record and replay

- The live agent keeps no history. The browser keeps 30 s of sparkline samples (`R/ros_graph_debugger/web/app.js:8`).
- `rgd record` polls `GET /api/v1/snapshot` at an interval and appends to NDJSON (`R/ros_graph_debugger/cli.py:23-60`).
- Format (`R/ros_graph_debugger/recording.py:1-12, 42-49`): line 0 is a header `{"rgd_recording": "1", "started",
  "interval", "profile"}`; each later line is one full snapshot. The reader skips blank and broken lines, so a
  Ctrl-C file still loads (`R/ros_graph_debugger/recording.py:73-96`).
- What it records: whole snapshots (graph, metrics, TF, diagnostics, callbacks, issues). No graph events.
- Scrub: `rgd serve FILE` swaps the live store for a `ReplayStore` with a cursor. A server task advances it; the page
  seeks with `POST /api/v1/replay/seek?index=N`, which also pauses (`R/ros_graph_debugger/replay.py:41-85`;
  `R/ros_graph_debugger/server.py:37-44, 70-86`; `R/ros_graph_debugger/web/app.js:1385`).
- Replay serves the recorded issues as they were. It does not re-run the rules.
- `rgd report` adds an issue timeline (severity counts per frame), readiness share per stage and the pipeline path
  over time (`R/ros_graph_debugger/report.py:135, 187-214`; `R/ros_graph_debugger/pipeline.py:182-215`).

## 5. Interfaces

- **CLI `rgd`** (`R/ros_graph_debugger/cli.py:485-688`). Live commands talk to a running agent over HTTP.

  | Command | Output | Exit codes |
  |---|---|---|
  | `snapshot`, `markdown`, `issues` | JSON, Markdown, text | 0; 1 if the agent is unreachable (`:683-687`) |
  | `doctor` | pings `/api/v1/health` only, no wiring checks | same (`:680-682`) |
  | `record` | NDJSON file | 0 (`:23-60`) |
  | `report` | HTML or Markdown | 0; 1 if empty (`:115-139`) |
  | `diff A B [--json] [--fail-on-regression]` | Markdown or JSON | 1 on regression with the flag; 2 if a file is empty (`:153-185`) |
  | `assert [URL or FILE] [--json] [--junit F]` | Markdown table or JSON, JUnit XML | 0 pass, 1 fail, 2 no samples or bad args (`:199-270`) |
  | `bag analyze` | NDJSON recording | 0; 2 on error (`:307-374`) |
  | `trace convert` | NDJSON | 0; 1 if nothing attributed; 2 if unreadable (`:273-304`) |
  | `serve`, `federate`, `top` | web UI or terminal | 0 or 1 |

- **REST** under `/api/v1/`: `health`, `profile`, `recording`, `replay`, `replay/seek`, `replay/play`, `snapshot`,
  `snapshot.md?focus=`, `graph`, `nodes`, `topics`, `tf`, `diagnostics`, `callbacks`, `statistics`, `issues`,
  `summary`, `path?target=`, `config` GET and POST (`R/ros_graph_debugger/server.py:56-169`).
- **WebSocket** `/api/v1/stream`: full snapshot JSON each period (`R/ros_graph_debugger/server.py:172-183`).
- **MCP** (stdio, needs `mcp[cli]`): a proxy over REST (`R/ros_graph_debugger/mcp_server.py:72-85`).
  - 12 read tools from a table: `get_recording_metadata`, `get_runtime_snapshot`, `get_runtime_briefing`,
    `get_issues`, `get_graph`, `get_topics`, `get_nodes`, `get_tf`, `get_diagnostics`, `get_callbacks`,
    `get_statistics`, `get_config`. No inputs; each returns the endpoint body as a string (`:29-69, 98-103`).
  - `get_node_briefing(target)`: Markdown for one node or topic and its neighbours (`:105-115`).
  - `get_pipeline_path(target)`: JSON `{target, pivot, nodes, hops, bottleneck_topic}` (`:117-126`).
  - `set_expected_rate(topic, min_hz)`: POSTs to `/api/v1/config`, the only write; it changes the agent's thresholds,
    not the robot (`:128-135`).
  - `health()` (`:137-144`).
  - Tests start a real agent and check that every table path answers (`R/test/test_mcp.py:70-138`).
- **Export:** JSON and Markdown download buttons; WebM of a cinema pass (`R/ros_graph_debugger/web/app.js:1342-1362,
  1799`). Diff as SVG or PNG (`R/ros_graph_debugger/cli.py:170-176`).

## 6. Packaging and tests

- Install paths, README says: colcon build in a ROS workspace; `pip install "ros_graph_debugger[web]"` for the offline
  CLI and replay only; Docker `--net=host --pid=host` for the live agent (`R/README.md:54-82`).
- `setup.py` keeps `install_requires` to `setuptools`; extras `web`, `image`, `tui`
  (`R/setup.py:48-56`). `package.xml` depends on `rclpy` and five message packages (`R/package.xml:14-24`).
- The Docker image is `ros:<distro>-ros-base` plus the package; its entry point runs the agent on 0.0.0.0
  (`R/Dockerfile:7, 34`).
- Tests: 308 `def test_` in `R/test/test_*.py`. Most are pure, over synthetic snapshots. 9 test files import rclpy and
  skip without it, e.g. a node that sees its own endpoints (`R/test/test_graph_build.py:86-110`).
- Live parts in CI (`R/.github/workflows/ci.yml`): pytest on Humble and Jazzy containers (`:15-16, 58`); multi-process
  scenarios on `ROS_DOMAIN_ID` 91 (`:71, 97`) that start real helper nodes and assert issue kinds
  (`R/test/integration/run_scenario.py:20-21`). Separate workflows run Nav2 on domain 93 and a navigation scenario on
  94 (`R/.github/workflows/nav2-integration.yml:21`; `R/.github/workflows/navigation-integration.yml:17`).
- Not found: a test with two RMW vendors, a test across domains, a test of graph size.

## 7. Licence

- `R/LICENSE` is the plain Apache License 2.0 text, with the appendix template unfilled. `setup.py` and `package.xml`
  say Apache-2.0 (`R/setup.py:69`; `R/package.xml:12`). No NOTICE file. Python files carry no licence headers.
- Vendored JavaScript differs: `cytoscape.min.js` and `dagre.min.js` carry MIT headers. `cytoscape-dagre.min.js` has
  only a jsDelivr header and no licence text in the file.
- ADR-004 bars only ros2graph_explorer. For this repo the licence decides: Apache-2.0 allows copying with the licence
  text, notices and a change note. Every idea below is small enough to write fresh, which keeps roslurk's own licence
  choice (`release`) open.

## 8. roslurk checklist

| Question | Answer | Evidence |
|---|---|---|
| Needs a ROS install or rclpy | yes for the live agent; no for replay, demo, report, diff, assert | `R/ros_graph_debugger/agent.py:16-17`; `R/package.xml:14`; demo run below |
| Adds a ROS node | yes, `ros_graph_debugger` | `R/ros_graph_debugger/node.py:159` |
| Adds a DDS participant | yes, through `rclpy.init` and the node | `R/ros_graph_debugger/agent.py:118-119` |
| Sees more than one domain at once | no; one agent per domain. `federate` merges agents over HTTP | `R/ros_graph_debugger/federation.py:3-6` |
| Finds domains by itself | no; not found | `R/README.md:81` |
| Reads a system bound to `lo` | no code for it; it depends on the RMW config the user exports. Untested | not found |
| Reads Fast DDS and Cyclone nodes together | untested; it sees what its own RMW sees | not found in tests or CI |
| Decodes messages without ROS | no for live (rclpy `deserialize_message`, `get_message`). Bags: `header.stamp` from raw CDR, but reading the bag needs `rosbag2_py` | `R/ros_graph_debugger/node.py:339-340, 359-360`; `R/ros_graph_debugger/bag_analyze.py:42-56, 246-248` |
| Process info (PID, host, executable) | PID, process name, CPU, RSS for local processes, with a confidence label. No host field (only `federate` adds a host label) | `R/ros_graph_debugger/procmap.py:56-92`; `R/ros_graph_debugger/process_metrics.py:41-54`; `R/ros_graph_debugger/federation.py:47` |
| Rate or bandwidth budget | no msg/s or byte budget; a 12-topic cap and a large-type deny list | `R/ros_graph_debugger/config.py:23`; `R/ros_graph_debugger/node.py:56-61` |
| CLI with JSON and exit codes | yes for `assert` (0/1/2) and `diff` (0/1/2); `snapshot` prints JSON | `R/ros_graph_debugger/cli.py:153-185, 199-270, 662-669` |
| A stated, tested graph size | not found. Largest tested: 5 pipeline nodes plus 6 helper roles; a public bag with 15 topics, README says | `R/test/integration/run_scenario.py:15-16`; `R/docs/observer-cost.md:19` |

## 9. Ideas for roslurk

| # | Idea | Verdict | Reason | Slice | Source |
|---|---|---|---|---|---|
| 1 | Issue record: kind, severity, title, explanation, evidence, suggested actions, related nodes/topics | absorb | It is the right shape for `doctor` output and JSON. Fix two gaps: a stable id from kind + subject (e.g. `qos_mismatch:/scan:/lidar→/fusion`), and evidence as fields, not only text | `doctor` | `R/ros_graph_debugger/model.py:170-181`; `R/ros_graph_debugger/analysis.py:401-408` |
| 2 | QoS request/offer check per pub × sub pair, evidence naming the pair and policy | reimplement | roslurk reads raw DDS QoS from the builtin topics, so it can rank all four durability kinds, all three liveliness kinds, and add ownership, partition, presentation and data representation. Keep the infinite-duration rule (Fast DDS ~2^31 s, Cyclone ~2^63 ns) | `doctor` | `R/ros_graph_debugger/qos_compat.py:24-73`; `R/ros_graph_debugger/qos_utils.py:39-49` |
| 3 | Two types on one topic; duplicate node name | learn | This rival hides both (first type wins; nodes merge by name). roslurk's `doctor` plan already lists both, so they set roslurk apart | `doctor` | `R/ros_graph_debugger/graph_build.py:35-42, 53` |
| 4 | Client with no server, for services and actions; skip parameter services | absorb | A pure graph check. roslurk sees service request/reply endpoints in discovery. ADR-001 safe | `doctor` | `R/ros_graph_debugger/services.py:20-34, 63-72` |
| 5 | Verdict rollup plus `assert`-style contract: `--forbid KIND`, `--ignore KIND`, `--require-node`, `--require-topic`, `--settle`, `--max-breach`, JUnit, exit 0/1/2 | absorb | Exit codes match roslurk's 0/1/2. `--ignore` gives silencing without state. Graph checks need no subscription | `doctor`, `trace` (`wait`) | `R/ros_graph_debugger/assertions.py:29-141`; `R/ros_graph_debugger/health.py:14-38` |
| 6 | Recording = NDJSON, header line plus one full snapshot per line; tolerant reader; replay store with seek | absorb | roslurk already sends full snapshots (ADR-008), so a timeline can append its wire snapshots. Record graph changes too, not only frames, so "the graph before a node died" is one lookup | `timeline` | `R/ros_graph_debugger/recording.py:1-12, 57-96`; `R/ros_graph_debugger/replay.py:41-85` |
| 7 | Diff two recordings, verdict `regressed`/`improved`/`stable`, issues keyed by `(kind, title)` | absorb | Fits `trace diff`. Use roslurk's stable issue id instead of the title | `trace` | `R/ros_graph_debugger/diff.py:19-102` |
| 8 | Pipeline path: walk up and down from a node, lowest-rate link first, max 12 hops | learn | `trace path` prints who feeds what; the lowest-rate hop helps only where roslurk has rates (named topics only, ADR-052) | `trace` | `R/ros_graph_debugger/pipeline.py:52-82, 117-158` |
| 9 | Stale separate from rate: a topic with no receipt for 2 s is "stale" even if its window rate looks fine | learn | roslurk's rate counter can show the same split for a named topic | `inspect` follow-up | `R/ros_graph_debugger/analysis.py:84-100`; `R/ros_graph_debugger/node.py:90-91` |
| 10 | `header.stamp` from raw CDR bytes (offset 4: `int32 sec`, `uint32 nanosec`) | learn | A cheap age without a decoder. roslurk decodes in the page (ADR-053); this may still help a server-side age. Untested on XCDR2 | `inspect` follow-up | `R/ros_graph_debugger/bag_analyze.py:42-56` |
| 11 | Node-to-process confidence: `__node:=` → high, executable name → medium, token → low, shared PID capped at low | absorb | Fits `release` (PID and executable). roslurk may do better from `ss -p` port pairs it already reads; untested | `release` | `R/ros_graph_debugger/procmap.py:56-92` |
| 12 | Demo: a scripted recording served by the same server, no DDS | absorb | A README demo and CI smoke test with zero risk to live domains | `release` | `R/ros_graph_debugger/replay.py:183-284`; `R/ros_graph_debugger/cli.py:76-78` |
| 13 | MCP server as a thin stdio proxy over the HTTP API; a focused briefing for one node | absorb (later) | Cheap once roslurk has JSON endpoints. Expose only reads. A write to roslurk's own config would not touch the robot | new slice, e.g. `mcp` | `R/ros_graph_debugger/mcp_server.py:29-146`; `R/ros_graph_debugger/markdown.py:29-38` |
| 14 | Lifecycle state | skip the `GetState` call; learn the passive part | The call breaks ADR-001 (no service call). Spotting a lifecycle node from its `<node>/get_state` service is passive and allowed | `doctor` (badge only) | `R/ros_graph_debugger/lifecycle.py:24-27`; `R/ros_graph_debugger/node.py:287-295` |
| 15 | Auto-probing of the first 12 topics, never torn down | skip | Breaks ADR-052 (only topics a page names) and has no msg/s or byte budget (ADR-055) | — | `R/ros_graph_debugger/node.py:308-335` |
| 16 | Profiles: expected rates per topic or regex, stage groups, readiness bar | learn | A rate rule needs a subscription, so in roslurk it can run only inside `serve` on named topics (ADR-052, ADR-055). A `doctor` rate rule would conflict | `doctor` (no), `serve` (maybe) | `R/ros_graph_debugger/config.py:79-105`; `R/ros_graph_debugger/profile.py:12-63` |
| 17 | TF freshness per edge | skip for `doctor` | Needs a `/tf` subscription: only inside `serve` when a page names `/tf` (ADR-052) | — | `R/ros_graph_debugger/node.py:384-413` |
| 18 | Fleet merge by host-prefixed names | skip | roslurk already lists many domains from one process (`scan`, systems list) | — | `R/ros_graph_debugger/federation.py:27-135` |
| 19 | Honest scope lines in evidence ("delivery completeness: unknown", mapping confidence) | learn | Same spirit as roslurk's "a rate counts received messages". Put scope in the JSON, not only the text | `doctor`, `inspect` | `R/ros_graph_debugger/analysis.py:375-389` |
| 20 | Cinema replay and WebM export | skip | Show, not diagnosis | — | `R/ros_graph_debugger/web/app.js:1634, 1799` |

Name clash: `rgd doctor` only pings the agent (`R/ros_graph_debugger/cli.py:680-682`). roslurk's `doctor` would be the
first of the two to check wiring.

## Appendix: demo run (2026-11-23)

Checked first: the `serve --demo` path imports `cli`, `replay`, `federation`, `recording`, `tracing`, `model`,
`server`, `markdown`, `health`, `measurement`, `pipeline`, `paths`. None imports rclpy. `paths` tries
`ament_index_python` inside `try/except` (`R/ros_graph_debugger/paths.py:12-17`).

Run: a pixi env with Python 3.12, fastapi, uvicorn, websockets, pydantic and pyyaml, in the scratchpad.
`PYTHONPATH` pointed at `R/`; `PYTHONDONTWRITEBYTECODE=1`; `ROS_DOMAIN_ID=71`; `--host 127.0.0.1 --port 3971`.

- In that env, after importing the server and replay modules, no module name contains `rcl` or `dds`.
- `ss -uanp` showed no UDP socket for the server's PID. It opened no DDS participant.
- `GET /api/v1/summary` at frame 15: `{"verdict":"critical","counts":{"critical":3,...},"headline":"Likely bottleneck:
  detector","issue_count":3}`. At frame 5: `{"verdict":"ok",...,"issue_count":0}`.
- First issue at frame 15: `id "demo_bn_15"`, kind `bottleneck`, evidence `/perception/object_recognition/objects:
  4.1 Hz (expected >= 10.0)`, `detector CPU: 96%`, `/sensing/camera/image_raw: 30.0 Hz`. The demo issues are
  scripted (`R/ros_graph_debugger/replay.py:243-276`); they do not come from `analyze`.
- `GET /api/v1/path?target=detector`: nodes `/camera → /detector → /tracker → /planner → /controller`,
  `bottleneck_topic` `/perception/object_recognition/objects`, `cb_bottleneck_node` `/detector`.
- `POST /api/v1/config` in replay: `{"error":"config not available in this mode"}`.
- `rgd assert --demo --expect /perception/object_recognition/objects=10 --forbid qos_mismatch`: FAIL, health critical
  in 14/40 samples, rate below 10 Hz in 14/40; exit 1. With `--max-breach 0.5 --json`: `"passed": true`; exit 0.
- One snapshot of the 5-node demo is 5740 bytes of JSON.
- The server was killed afterwards. `git status --porcelain --ignored` in `R/` was empty before and after.
