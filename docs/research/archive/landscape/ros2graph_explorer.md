# ros2graph_explorer: notes for roslurk

Read on 2026-11-23. Source: `third_party/ros2graph_explorer/` (read only, nothing run). All cites are lines I opened.
[discovery.md](../../discovery.md) ("The existing tool") and [ADR-004](../../../decisions/ADR-004-fresh-code.md) cover the base
facts. This file adds only what they missed. Every idea below is a feature checklist item: roslurk copies no code.

## 1. What it is

A ROS 2 node that samples the rclpy graph API, serves a canvas web page, and lets you echo, plot, tune parameters and
call services from that page. It needs a ROS install.

- Activity: 80 commits, all by one author (git name "Marton Juhasz"). First 2025-10-26 (`9acacd9`), last 2026-02-20
  (`9a046bd`). The history is two bursts (2025-10 and 2025-11) and one commit in 2026-02. The last commit is older than
  the 2026-11-19 notes, so the repo did not change after them. The notes missed the tool set in section 2.
- The LICENSE names "nils" as copyright holder; package.xml names "nils" as maintainer
  (`third_party/ros2graph_explorer/LICENSE:3`, `third_party/ros2graph_explorer/package.xml:7`). The git author differs.
  Cause not found.

## 2. Features

As discovery.md says: graph poll, `dot` layout on the server, HTTP poll in the browser. New items:

| Feature | Where | New? |
|---|---|---|
| Edge QoS shown as a text label `RELIABLE/VOLATILE/KEEP_LAST/depth=10` | `third_party/ros2graph_explorer/ros2graph_explorer/utils/qos.py:9-22`, `.../graph/builder.py:213,218` | new |
| QoS compatibility check | not found (see section 4) | new: absent |
| Topic stats probe: Hz (avg, min, max), bytes per message, bandwidth, 2.5 s window | `.../services/topic_tools.py:182,445-593` | new: discovery.md says "no rates"; rates exist, but only on demand, never on the graph |
| Topic echo: live latest message, header + data rows, 1 s client poll | `.../services/topic_tools.py:18-117,194-260`, `.../web/static/js/controllers/topicStreamManager.js:1` | new |
| Topic plot: up to 4 numeric fields, 60 s window, 480 points | `.../web/static/js/controllers/topicPlotController.js:3-5`, point cap `:444-445` | new |
| Message schema and example from `rosidl` | `.../services/topic_tools.py:343-381` | new |
| Node info: services per node | `.../services/node_tools.py:116-144` | new |
| Parameter list, describe, **set** | `.../services/node_tools.py:146-174,341-389,531-561` | new |
| Service describe and **call** with a schema-built form | `.../services/node_tools.py:207-253,469-529` | new |
| stdout dump as DOT, JSON or adjacency, `print_once` | `.../ros2_graph_node.py:60-62,119-133`, `.../graph/snapshot.py:358-391` | new (no exit codes) |
| Filter of internal nodes (its own, `ros2cli_daemon`, tf listeners) | `.../graph/constants.py:1-17`, `.../graph/builder.py:220-244` | new |
| Layout modes `auto`/`rqt`/`simple`; `rqt` reuses rqt_graph's dotcode generator | `.../graph/layout.py:18-21,140-224` | new |
| Theme and settings, saved in `localStorage` | README says (`third_party/ros2graph_explorer/README.md:91-101`) | new |
| `/healthz` | `.../web/server.py:66,229-234` | new |

Checks of the old claims:

- "No rates": half true. No rate on the graph. A per-topic rate probe exists (above).
- "No search": still true. I found no search box or filter in `web/static` (grep for search/filter found only array
  filters). The one hide rule is `/rosout`
  (`.../web/static/js/data/graphSelectors.js:1-8`).
- "No namespace groups": still true. `CLUSTER_NAMESPACE_LEVEL = 0` (`.../graph/layout.py:9`) and no cluster code in the
  JS. It does group TF nodes, image nodes and actions through rqt's options (`layout.py:10-12`).
- "No functional tests": true. `test/` holds only three ament lint tests; the copyright test is skipped
  (`third_party/ros2graph_explorer/test/test_copyright.py:20`).

## 3. Data path

- **Graph:** a `Node` timer (`.../graph/monitor.py:293-296`) calls `get_topic_names_and_types`, then
  `get_publishers_info_by_topic` and `get_subscriptions_info_by_topic` for each topic (`.../graph/builder.py:205-218`).
  This is the rclpy graph API. The default interval is 2 s (`ros2_graph_node.py:61`). A SHA-1 of the snapshot decides
  whether to publish (`.../graph/snapshot.py:348-356`, `monitor.py:310-317`). Cost grows with topics times calls per tick.
  Scale: untested.
- **Rates:** none on the graph. On a click, `_collect_topic_metrics` makes a new rclpy `Context` and a new node, spins
  2.5 s, and counts messages (`.../services/topic_tools.py:471,510,519-520`). A 5 s cache (`:121,424-431`) is the only
  limit. No cap on how many probes run at once: the HTTP server is threaded (`.../web/server.py:22`).
- **What it adds to the network (new; discovery.md says nothing).**

| Action | Network effect | Cite |
|---|---|---|
| Start | One ROS node `ros2graph_explorer` | `ros2_graph_node.py:59` |
| Graph tick | Reads only, through the node | `graph/builder.py:205-218` |
| Echo | A subscription from the main node, `BEST_EFFORT`, `VOLATILE`, depth 10, shared by all viewers of a topic, dropped 30 s after the last poll | `topic_tools.py:28-36,121,316-341` |
| Stats | A second node `ros2graph_explorer_metrics_probe` in its own Context, subscription `BEST_EFFORT`/`VOLATILE`/depth 20, 2.5 s | `topic_tools.py:182,465-469,510-516` |
| Plot | Uses the echo stream (not checked in detail) | `topicPlotController.js:19-21` |
| Parameters read | Service calls `list_parameters` (depth 0) then `get_parameters` on the target node | `node_tools.py:345-371` |
| Parameters write | Service call `<node>/set_parameters` | `node_tools.py:541-554` |
| Service call | A client for any service name the browser sends; with a type hint the name need not be in the node's list (likely) | `node_tools.py:216,434-440,517-523` |
| Per call | Creates a client, waits up to 5 s, destroys it | `node_tools.py:563-592` |

- **Safety (new):** the HTTP server binds `0.0.0.0` by default (`ros2_graph_node.py:64`). I found no auth, origin check
  or read-only mode (grep of `server.py` for auth, token, origin, cors: no hit). Anyone who reaches port 8734 can set
  parameters and call services on the robot.
- **Messages decode with ROS:** `rosidl_runtime_py.get_message` (`topic_tools.py:274,278`). Every echo callback converts
  the full message to Python primitives (`topic_tools.py:39`). No rate cap on that.

## 4. Design

- **Update push:** none. The browser polls `GET /graph` every `graphRefreshIntervalMs` (default 2000, floor 500)
  (`.../web/static/js/main.js:751-764`, `constants/index.js:45`). It receives the full snapshot plus the layout each time.
  The server runs `dot -Tplain` on every request when the layout is not cached
  (`web/server.py:210`, `:306-338`); `layout.py:50-68` caches the DOT text by fingerprint but not the `dot` result. So the
  cache saves the DOT build, not the `dot` run (reading of the code).
- **Layout:** Graphviz `dot` on the server, parsed on the client (`web/static/js/layout/graphviz.js`,
  `render/sceneBuilder.js:244-248`). Without `dot` or without the layout the page is empty
  (`sceneBuilder.js:245-247`). The canvas is drawn by hand (`render/graphRenderer.js`), not a graph library.
- **Issue model: none.** There is no rule, threshold, evidence or severity anywhere. Facts for roslurk's `doctor` spec:
  - **QoS-edge rule: not found.** The only QoS code is a string label: reliability, durability, history, then
    `depth=N` joined by `/` (`.../utils/qos.py:9-22`). Deadline, lifespan, liveliness and lease are dropped. The label is
    part of the edge identity (`snapshot.py:346`), so two QoS values on one pair make two edges.
  - The README's "QoS-aware edge rendering" (`README.md:13`) is this label, shown only in the topic info table
    (`web/static/js/controllers/actionController.js:164-193`, `data/graphSelectors.js:75-93`). It does not colour or style
    any edge. In the rqt path the QoS reaches the layout as `qos=None` (`layout.py:175-189`) and the two incompatibility
    maps that rqt_graph would read are handed over empty (`layout.py:152-153`). So rqt_graph's own incompatible-edge
    drawing, if it has one, never fires. I did not open rqt_graph (outside the repo).
  - **Two types on one topic:** stored (`topics: Dict[str, Tuple[str,...]]`, `builder.py:206`) and listed in the info
    overlay (`topic_tools.py:412`), not flagged. Echo and stats use `type_names[0]` only (`topic_tools.py:272,459`).
  - **Dead-end topic:** rqt option `HIDE_DEAD_END_TOPICS = False` (`layout.py:15`). It hides, it does not flag, and it is
    off.
  - **Duplicate node name:** `node_names` is a `set` (`builder.py:201,212`), so duplicates merge silently.
  - From general ROS 2 knowledge, not from this repo: the usual incompatible pairs are a `BEST_EFFORT` publisher with a
    `RELIABLE` subscriber, a `VOLATILE` publisher with a `TRANSIENT_LOCAL` subscriber, a publisher deadline longer than
    the subscriber's, and weaker liveliness on the publisher. roslurk needs the full QoS on both ends, which its builtin
    topic readers already give.
- **History:** none. No timeline, no log. One snapshot, replaced each time (`web/server.py:122-126`).

## 5. Interfaces

- **CLI:** `ros2 run ros2graph_explorer ros2graph_explorer` with ROS parameters, not flags
  (`README.md:33-51`, `ros2_graph_node.py:60-66`). Output is DOT, `json` or `adjacency` on stdout. No exit codes, no
  `--from FILE`, no subcommands.
- **HTTP:** `GET /graph`, `GET /topic_tool?action=info|stats|schema|echo`, `GET|POST /node_tool`, `GET /healthz`
  (`web/server.py:50-97`). Documented in `README.md:166-329`. No WebSocket. State-changing calls sit behind `POST
  /node_tool` (`server.py:94-95`).
- **Browser:** right-click menu with Info, Stats, Echo, Plot, Services, Parameters (`README.md:70-71`).

## 6. Packaging and tests

- ament_python package; needs `rclpy` (`third_party/ros2graph_explorer/package.xml:10`), `rosidl_runtime_py` for echo,
  stats, plot, services, and Graphviz `dot` for the layout (`README.md:25-29`). Layout `rqt` also needs `rqt_graph` and
  `qt_dotgraph`, falls back to the simple layout if the import fails (`layout.py:60-65,141-143`).
- `setup.py` says version 0.0.0 and package.xml says 0.1.0 (`setup.py:40`, `package.xml:5`).
- Tests: three lint tests only (flake8, pep257, copyright; copyright skipped). No unit or functional test.

## 7. Licence

BSD 3-Clause, "Copyright (c) 2024, nils" (`third_party/ros2graph_explorer/LICENSE:1-3`). ADR-004 stands: read as a
checklist, copy nothing.

## 8. roslurk checklist

| Question | Answer | Cite |
|---|---|---|
| Needs a ROS install or rclpy | Yes | `package.xml:10`, `ros2_graph_node.py:5-6` |
| Adds a ROS node | Yes: one always, a second per stats probe | `ros2_graph_node.py:59`, `topic_tools.py:510` |
| Adds a DDS participant | Yes, through rcl: one for the node, one more Context per stats probe | `topic_tools.py:471` |
| Sees more than one domain | No: one `rclpy.init()` | `ros2_graph_node.py:173` |
| Finds domains by itself | No | not found |
| Reads Fast DDS and Cyclone nodes together | No: one RMW per process, from the environment | `ros2_graph_node.py:173` |
| Decodes messages without ROS | No: `rosidl_runtime_py` | `topic_tools.py:274` |
| Process info | No | not found |
| A rate budget | No: 5 s stats cache and 30 s echo timeout only; no cap on probes or message conversion | `topic_tools.py:121,424-431` |
| CLI with JSON and exit codes | JSON on stdout yes; exit codes no | `ros2_graph_node.py:121-133` |
| A stated, tested graph size | No | not found |

## 9. Ideas for roslurk

All verdicts are for the feature, never for the code.

1. **A QoS and type diagnostics list.** Verdict: **skip as a source**, **reimplement** in `doctor`. This tool has no
   rule to learn from (`utils/qos.py:9-22`, `layout.py:152-153`). The need is real: it shows the QoS only as text.
   roslurk already reads full QoS from the builtin topics. Slice: `doctor`.
2. **Show the other end's QoS next to each endpoint in a topic card, as a table.** Verdict: **absorb** the idea.
   Source: `actionController.js:164-193`. roslurk's inspect panel can show the same, with one row per writer and reader
   and the mismatch cell marked. Slice: `doctor`, then the page.
3. **Echo a message, plot up to N numeric fields over a window.** Verdict: **reimplement** later, inside the budget
   (ADR-052, ADR-055). Sources: `topic_tools.py:18-117`, `topicPlotController.js:3-5`. roslurk's inspect panel has live
   messages already; the plot is new. Slice: `timeline` or a later page slice. Needs the type, so only for types roslurk
   can decode without ROS.
4. **Rate on demand, with the cache.** Verdict: **learn**. The tool measures Hz, min Hz, max Hz and bandwidth over 2.5 s
   (`topic_tools.py:445-593`) and caches 5 s (`:424-431`). roslurk already has rates inside a budget, so this is a check
   of the field list: min and max Hz and bytes per message may be worth adding. Slice: inspect (done) or `trace`.
5. **Hide the tool's own helper nodes from the graph.** Verdict: **learn**. It filters itself and the ros2cli daemon by
   name (`graph/constants.py:1-17`, `builder.py:220-244`). roslurk is not a node, so it needs no self-filter, but it may
   want a "ros2cli daemon" and "tf listener" tag. Slice: `doctor` (noise control).
6. **Parameter list and service call from the page.** Verdict: **skip**. They break ADR-001 (no parameter set, no
   service call). A read-only parameter list also needs a service call, so it breaks ADR-001 too. Source:
   `node_tools.py:341-389,531-561`.
7. **Server-side `dot` on every request, HTTP poll, no auth on a `0.0.0.0` bind.** Verdict: **skip** all three; ELK in
   the browser and WebSocket pushes are already roslurk's design. For `serve`: bind `127.0.0.1` by default and keep
   it read-only. Source: `ros2_graph_node.py:64`.
8. **A `print_once` style one-shot output.** Verdict: **skip**: roslurk's `dump --json` and exit codes already cover it
   (`ros2_graph_node.py:62,115-117`).
