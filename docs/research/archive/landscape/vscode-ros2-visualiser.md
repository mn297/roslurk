# vscode-ros2-visualiser (ROS 2 Visualiser, publisher mjlee111) — notes for roslurk

Path read: `third_party/vscode-ros2-visualiser/`. All cites are lines I opened. "README says" marks a claim I read only in prose. Nothing was built or run.

Short answer:

- It is an rqt clone inside VS Code: graph, topic monitor, image, 3D, plot, service caller, publisher, parameters, console, TF tree, URDF. It is not a map of the code. It reads no launch file, no `package.xml`, no source (`rg -i "launch|package.xml|colcon"` over `src`, `webview`, `python/ros_backend.py` found only `launch.json` and URDF hits).
- It learns the graph by polling one `rclpy` node, like rqt. It needs a ROS install and adds a ROS node. It also publishes, calls services and sets parameters, so it breaks ADR-001 on purpose.
- It has small wiring hints, not a checker: duplicate node name, one-sided topic, stale TF, disconnected TF trees. It shows QoS per endpoint but never compares QoS.
- The editor part is thin: a tree view and webview panels. The one code link is "open the source file at the logged line" from `/rosout`.

## 1. What it is

A VS Code extension (TypeScript host and webviews) with one Python process (`ros_backend.py`, 1,527 lines) that uses `rclpy`. The host talks to it over stdin and stdout with a binary frame protocol.

- First commit 2026-11-10 14:02 (`e824f51`, "v0.1.0"), last commit 2026-11-10 16:01 (`d975886`). 3 commits in 2 hours, one git author (`menggu`). README names the author as Myeongjin Lee. `git -C third_party/vscode-ros2-visualiser log`.
- About 9,400 lines of source and test code. Version 0.1.0 (`package.json:6`).
- Tested only on Ubuntu 24.04, Jazzy, `rmw_fastrtps_cpp`. Cyclone, Humble, Remote SSH: "not tested" (README:44-47).

## 2. Features

| Feature | Where |
|---|---|
| Graph snapshot: nodes with pubs, subs, services, clients, action servers and clients; topics; services; actions | `third_party/vscode-ros2-visualiser/python/ros_backend.py:1049-1097` |
| Graph views: Nodes, Active (pub and sub both present), All topics | `third_party/vscode-ros2-visualiser/webview/graph.ts:377-380`, `:409-433` |
| Filters: debug topics, TF, dead sinks, unfed topics, hidden nodes (`_` prefix), regex include and `-` exclude | `third_party/vscode-ros2-visualiser/webview/graph.ts:109-116`, `:362-380` |
| One-sided topic (no publisher or no subscriber) drawn dashed; "No publisher." and "No subscriber." boxes | `third_party/vscode-ros2-visualiser/webview/graph.ts:429-430`, `:713` |
| Duplicate node name: count, label `fqn ×N`, warning in graph, side panel and tree | `third_party/vscode-ros2-visualiser/python/ros_backend.py:1057-1059`; `webview/graph.ts:403`, `:685`; `src/vscode/explorer.ts:133-136` |
| Group by namespace as nested boxes | `third_party/vscode-ros2-visualiser/webview/graph.ts:386-397` |
| Per-topic Hz on the graph (opt-in, subscribes to every shown topic) | `third_party/vscode-ros2-visualiser/webview/graph.ts:118`, `:617-626` |
| Per-endpoint QoS (reliability, durability, history, depth) shown in the topic monitor | `third_party/vscode-ros2-visualiser/python/ros_backend.py:1165-1187`; `webview/topics.ts:421`, `:442` |
| Topic rate, period (mean, min, max, std), bandwidth, size, header-stamp delay; stale flag | `third_party/vscode-ros2-visualiser/python/ros_backend.py:210-258`, stale at `:241` |
| TF tree: static dashed, stale > 2 s, "disconnected trees!" when more than one root | `third_party/vscode-ros2-visualiser/webview/tf.ts:179-190` |
| `/rosout` console; double-click opens the source file at the logged line | `third_party/vscode-ros2-visualiser/webview/console.ts`; `src/vscode/panels.ts:140-147` |
| URDF and xacro viewer with live reload on save | `third_party/vscode-ros2-visualiser/webview/urdf.ts`; `python/ros_backend.py:1499-1517` |
| Image, point cloud, laser scan, plot | `webview/image.ts`, `webview/pointcloud.ts`, `webview/plot.ts` (not read in detail) |
| Publisher, service caller, parameter set | `python/ros_backend.py:1331-1336`, `:1280-1304`, `:1432` |

Not found: a QoS mismatch check, a "two types on one topic" warning (types are listed with `join(', ')` at `webview/graph.ts:711`, never flagged), any launch-file or source analysis, any export other than PNG, CSV and copy-as-YAML.

## 3. Data path

- One `rclpy` node `_vscode_ros_vis_<pid>`, one `SingleThreadedExecutor` (`ros_backend.py:858-859`). Names starting with `_` are hidden in the graph (`webview/graph.ts:322-324`).
- Graph: a 1 s timer (setting `rosVis.graphPollInterval`, minimum 0.2, `package.json:333-337`) calls rclpy graph APIs per node (`ros_backend.py:875`, `:1049-1097`). The backend serialises the graph to JSON and sends it only when it differs from the last one (`:1106-1111`).
- Topic data: raw subscriptions (`raw=True`, serialized bytes) made on demand when a panel opens or when "Topic rates" is on (`ros_backend.py:779-804`). Rates and bandwidth use byte counts, no deserialize (README:§3.3). The message is deserialized only when a consumer is due.
- QoS: the backend adapts its subscription to the publishers it finds. If any publisher is best-effort, it uses best-effort. If all are transient-local, it uses transient-local (`ros_backend.py:1117-1137`). This avoids a QoS mismatch for itself. It does not report one.
- Rate control: per consumer `maxRate`, default 10/s (`:262`, `:273-288`). Image and cloud consumers keep one frame in flight, with a 2 s timeout (`:263`, `:280-283`). No global budget across consumers.
- Network cost: one DDS participant, one node, publishers and clients created on demand by the user (README:§5, `ros_backend.py:1297`, `:1336`).
- One domain, from `ROS_DOMAIN_ID` or the `rosVis.domainId` setting (`src/core/env.ts:67`). It does not scan domains. rmw choice via `RMW_IMPLEMENTATION` setting (`env.ts:68`).
- Environment: the host sources `/opt/ros/<distro>/setup.bash` and the workspace `install/setup.bash` with `bash -c`, then execs `/usr/bin/python3` (`src/core/env.ts:31-42`, `:59-77`).

## 4. Design

- Update push: a full graph JSON when it changes, plus a `stats` event each second (`ros_backend.py:1106-1111`, `:1139-1146`, `:876`). The host fans out to panels (`shared/protocol.ts:109-117`). A full snapshot, not a diff. The same shape as roslurk's.
- Layout: dagre (layered) per connected component, then components packed in rows by shelf packing; singles go in a grid at the bottom (`webview/graph.ts:533-594`). Direction `LR` or `TB`. With "Group by namespace", one dagre pass on the compound graph (`:535-540`). Back edges (against the flow) are drawn as arcs (`:280-283`, `:596-605`). This is the same idea as roslurk's flow columns, built with Cytoscape.js plus `dagre`.
- Issue model: none. Hints are inline: dashed topic, warning box, `×N`, a status line. There is no list, no id, no severity (`rg -i "mismatch|incompatib|deadline|liveliness"` found nothing in `src`, `webview`, `python`, `shared`).
- Panel state is saved per panel with `loadState` and restored (README:§4.1).
- History: three commits on one day, one of them "fix: node graph bug". CHANGELOG has one entry, "First Marketplace release" (`CHANGELOG.md:3-13`).

## 5. Interfaces

- VS Code: Activity Bar view with Tools and Graph Explorer (tree of nodes, topics, services, actions), status bar `ROS jazzy · D0 · 7 nodes · 23 topics`, command palette group "ROS" (`package.json:58-78`; README:§3.1). Tree items carry a warning icon for duplicate names (`src/vscode/explorer.ts:133-137`).
- Right-click on a tree item opens the matching panel (`package.json` menus, `viewItem =~ /\btopic\b/`).
- Settings under `rosVis.*`: python path, setup scripts, auto-source workspace, domain id, rmw, graph poll, JPEG quality (README:§4.1).
- Dev harness `src/harness/server.ts` runs the panels in a browser against the real backend at `localhost:8765/view/<name>` (`DEVELOPMENT.md:38`). This is a way to test panels without the editor.
- No CLI, no JSON export of the graph, no exit codes.

## 6. Packaging and tests

- Packaged as a `.vsix` and published to the Marketplace by a GitHub release with OIDC trusted publishing (`.github/workflows/publish.yml:1-49`). CI checks type and `py_compile` only; it does not run the tests (`publish.yml:48`).
- Tests need a live ROS install and a demo publisher in an isolated domain (`DEVELOPMENT.md:32-40`): `test/smoke_backend.py` (about 60 checks against the real backend, `:89-220`), `test/extension_host_test.js` (stubbed VS Code API), `test/ui_e2e.mjs` (headless Chrome).
- A stated, tested graph size: the demo has 17 topics (README:§8). No larger graph is claimed or tested. Performance numbers cover image, cloud and plot rates, not graph size.

## 7. Licence

MIT, "Copyright (c) 2026 Myeongjin Lee" (`third_party/vscode-ros2-visualiser/LICENSE:1-3`; `package.json:12`). Bundled libraries are MIT too: three, cytoscape, cytoscape-dagre, dagre, graphlib, lodash (`THIRD_PARTY_NOTICES.md:5-12`). Code may be copied with the notice kept. The pieces worth taking are small and easy to rewrite.

## 8. roslurk checklist

| Question | Answer |
|---|---|
| Needs a ROS install or rclpy | Yes (`ros_backend.py:44-51`; README:17). |
| Adds a ROS node | Yes, `_vscode_ros_vis_<pid>` (`ros_backend.py:859`). |
| Adds a DDS participant | Yes, through rmw. |
| Sees more than one domain | No. One domain per backend; a setting change restarts it (`extension.ts:181-186`). |
| Finds domains by itself | No. |
| Reads Fast DDS and Cyclone nodes together | No. One rmw per process. Only Fast DDS is tested (README:44-46). |
| A rate budget | Partial. Per-consumer `maxRate` and one frame in flight; no global cap (`ros_backend.py:262-288`). |
| CLI with JSON and exit codes | No. |
| A stated, tested graph size | No. Demo has 17 topics (README:§8). |
| Observe only | No. It publishes, calls services and sets parameters (`ros_backend.py:1280`, `:1331`, `:1432`). |

## 9. Ideas for roslurk

| Idea | Verdict | Why | Slice | Cite |
|---|---|---|---|---|
| Rules from the graph view: one-sided topic ("dead-end"), duplicate node name | reimplement | These are two of the four `doctor` rules, named here as a user sees them. Add an id, a severity and an exit code, which this tool lacks. Split "dead-end" into "no publisher" and "no subscriber". | `doctor` | `webview/graph.ts:429-430`, `:713`; `python/ros_backend.py:1057-1059` |
| Filter presets "Dead sinks" and "Unfed topics" as one-click views | absorb | Cheap `serve` filters that find the same cases before `doctor` ships. | `serve` polish | `webview/graph.ts:375-376`, `:112-113` |
| Subscription QoS taken from the publishers found (best-effort if any; transient-local if all) | learn | roslurk's inspect panel must also match QoS to see messages. The rule is a good default. It already reads QoS from discovery, so it can apply it without a node. Test it on a mixed Fast DDS and Cyclone system. | `serve` inspect | `python/ros_backend.py:1117-1137` |
| Stale flag on a rate: stale when silent for more than max(2 s, 4 × mean period) | reimplement | A fixed timeout wrongly flags slow topics (0.2 Hz). This rule scales with the period. | `serve` inspect | `python/ros_backend.py:241-244` |
| Rate and bandwidth from raw bytes, deserialize only when a consumer is due | learn | Matches roslurk's budget idea: count bytes cheaply, decode only what a page shows. | `serve` inspect | `python/ros_backend.py:814-820`, `:779-804` |
| Per-consumer max rate and one frame in flight with a 2 s timeout | learn | A useful pattern for the WebSocket: drop to the latest frame when the browser is slow. roslurk needs a global cap too. | `serve` inspect | `python/ros_backend.py:261-288` |
| TF check: more than one root, stale frame | skip for now | Useful doctor rule for robots but needs a TF subscription on `/tf` (ADR-052: only topics a page names). Revisit after `doctor`. | later | `webview/tf.ts:179-190` |
| Graph pushed only when its JSON changed | absorb | Saves work on idle systems. A hash of the snapshot is enough. | `serve` | `python/ros_backend.py:1106-1111` |
| Dagre per component, shelf-pack the components, arcs for back edges | learn | roslurk already has flow columns. Shelf packing of disconnected components and drawing back edges as arcs are two layout ideas to test on a large graph. | `serve` layout | `webview/graph.ts:533-605` |
| Namespaces as nested compound boxes | learn | roslurk has foldable groups; this tool has no fold, only boxes. Nothing to take. | none | `webview/graph.ts:386-397` |
| VS Code panel host with a browser harness for the same page | learn | The harness runs the page outside the editor. roslurk's page already runs in a browser; a VS Code webview wrapper around `roslurk serve` is possible after `release`. Untested. | after `release` | `src/harness/server.ts`; `DEVELOPMENT.md:38` |
| Open source at the logged line from a log row | skip | roslurk has no log view and no source tree. | none | `src/vscode/panels.ts:140-147` |
| Publisher, service caller, parameter set | skip | Breaks ADR-001. | none | `python/ros_backend.py:1280`, `:1331`, `:1432` |
| Source-code or launch-file map | skip | Not present in this tool. | none | not found |
