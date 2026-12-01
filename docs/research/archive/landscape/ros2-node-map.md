# ros2-node-map (HowardWhile) — notes for roslurk

Path read: `third_party/ros2-node-map/`. All cites are lines I opened. "README says" marks a claim I read only in prose. Nothing was built or run.

Short answer:

- It is a live viewer plus a file viewer. It learns the graph by polling one `rclpy` node (`rclpy.create_node("ros2_node_map_backend")`), so it needs a ROS install and adds a ROS node.
- It has two wiring checks, both on the snapshot: duplicate node name and type conflict. It has no QoS check.
- It is the closest prior art for the `doctor` slice: the checks are pure functions of a snapshot (ADR-0002), so Live and File mode agree.
- It reads no launch files and no source code. Its "map" is the live graph.

## 1. What it is

An Electron + React + Cytoscape.js app with a FastAPI/`rclpy` backend. It shows nodes, topics, services and actions as separate graph items, with a search/filter explorer. It exports JSON, PNG and Mermaid.

- First commit 2026-07-13 (`41538e5`), last commit 2026-08-02 (`98ec8f7`, release v0.4.1). 80 commits. Authors: "HowardCheng", "Howard Cheng", "Howard" (one person, three git names). `git -C third_party/ros2-node-map log`.
- About 4,100 lines of Python and TypeScript source. Version 0.4.1 (`third_party/ros2-node-map/backend/pyproject.toml:7`).
- Most project docs are in Traditional Chinese (`CHANGELOG.md`, `CONTEXT.md`, `.scratch/*/spec.md`). `README.md` is English.

## 2. Features

| Feature | Where |
|---|---|
| Snapshot of nodes, topics, publisher and subscriber edges | `third_party/ros2-node-map/backend/ros2_node_map/graph_reader.py:35-78` |
| Service client and server edges, per node | `third_party/ros2-node-map/backend/ros2_node_map/service_reader.py:46-53` |
| Action nodes inferred from `/_action/send_goal` etc. topics and services | `third_party/ros2-node-map/backend/ros2_node_map/action_reader.py:26-34`, `:46-` |
| Duplicate node name: every instance kept, edges fanned out to all | `third_party/ros2-node-map/backend/ros2_node_map/graph_reader.py:81-99`; ADR `third_party/ros2-node-map/docs/adr/0003-fan-out-relationships-for-duplicate-node-names.md:3` |
| Anomaly `duplicate_node` (same full name, 2+ instances) | `third_party/ros2-node-map/app/src/graph/anomalies.ts:30-37` |
| Anomaly `type_conflict` (one topic, service or action with 2+ type strings; action evidence per channel) | `third_party/ros2-node-map/app/src/graph/anomalies.ts:38-52` |
| "Recovered" state: a cleared anomaly stays 5 s, then fades | `third_party/ros2-node-map/app/src/graph/GraphSessionStore.ts:240-248` |
| Display policy: hide debug, infrastructure, common and lifecycle services, action internals | `third_party/ros2-node-map/app/src/graph/presentation.ts:3-36` |
| Mermaid Markdown export (directed edges, class per kind) | `third_party/ros2-node-map/app/src/graph/exporters.ts:29-67` |
| JSON snapshot with strict validator; reads old 0.1.0 and new 0.2.0 | `third_party/ros2-node-map/app/src/graph/snapshot.ts:99-128` |
| Minimap and PNG export | `third_party/ros2-node-map/app/src/graph/GraphCanvas.tsx:211`, `:198` |
| Copyable `ros2 topic info/hz/bw/echo` commands and a tmux dashboard | `third_party/ros2-node-map/app/src/DetailPanel.tsx:23-37` |
| Headless web server and one-shot capture to JSON | `third_party/ros2-node-map/app/electron/cli.ts:71-84`; `third_party/ros2-node-map/app/electron/main.ts:370-378` |

Not found: QoS in the snapshot (`rg -i "qos|reliab|durab"` hits only a marketing doc), a dead-end topic check, a CLI check with an exit code, any parse of launch files or source code.

## 3. Data path

- One `rclpy` node, created once, one `spin_once` for the discovery wait (`third_party/ros2-node-map/backend/ros2_node_map/main.py:58-61`).
- Every snapshot calls rclpy graph APIs: `get_node_names_and_namespaces`, `get_topic_names_and_types`, `get_publishers_info_by_topic`, `get_subscriptions_info_by_topic` (`graph_reader.py:39-57`), plus per-node client and server lookups (`service_reader.py:46-53`).
- Rate: one full snapshot per client per `--interval`, default 1.0 s (`main.py:37`; `graph_server.py:198-205`). Each connected client runs its own snapshot call. No rate budget.
- It does not subscribe to any topic. It sees no message rates and no message content (`rg "create_subscription|create_publisher"` over `backend/ros2_node_map`, `app/src` and `app/electron` found nothing). Its only "rates" are the `ros2 topic hz` commands it offers to copy.
- Network cost: one DDS participant through rmw, one node named `ros2_node_map_backend`. I found no code that hides that node from the graph (`filters.py:1` is a one-line placeholder).
- One domain at a time. The domain comes from `ROS_DOMAIN_ID`. The user can switch with `PUT /api/domain` (0 to 232), which restarts the `rclpy` context (`graph_server.py:81`, `:193-196`; `main.py:90-103`). It does not scan for domains.
- Endpoint to node: it uses the node name in the endpoint info. Two nodes with one name cannot be told apart, hence the fan-out (ADR-0003).

## 4. Design

- Update push: full snapshot per tick over WebSocket `/ws/graph` and the legacy `/` path (`graph_server.py:207-209`). Roadmap says "periodically refreshed WebSocket snapshot rather than incremental graph events" (`docs/architecture.md:57-58`). The same shape as roslurk's push.
- Layout: force-directed only. One `cose` pass, then a never-ending `cola` run (`GraphCanvas.tsx:303`, `:309`). No flow columns and no grouping box for namespaces. The explorer tree gives the namespace view.
- Issue model: anomalies are not in the JSON. The renderer derives them from snapshot facts, so a file loaded offline gives the same list (`docs/adr/0002-derive-anomalies-from-snapshot-facts.md:3`). Order: duplicates first, then type conflicts, by name (`anomalies.ts:53-55`). Each anomaly has an id such as `type_conflict:ros_topic:/x` (`anomalies.ts:42`).
- Detection runs on the full snapshot, not the filtered one. Hidden debug topics cannot hide a conflict (`.scratch/detect-ros-graph-anomalies/spec.md:49`).
- Node ids are `node:/ns/name#N` with N a per-snapshot ordinal (`graph_model.py:68`). The ordinal is not stable across snapshots (`docs/graph-json-schema.md:19-22`).
- History: roadmap lists 10 steps from skeleton to export (`docs/roadmap.md:3-12`). v0.3 added headless and capture, v0.4 added anomalies (`CHANGELOG.md:10-23`). The project keeps agent-written specs in `.scratch/` and `.agents/`.

## 5. Interfaces

- Backend CLI: `snapshot [--wait --pretty]` prints one JSON; `serve [--host --port --interval --wait --frontend-dir]` (`main.py:16-48`). Exit 0 on success, 2 on error (`main.py:73`, `:117-118`). No exit code for findings.
- HTTP: `GET /api/health`, `/api/snapshot`, `/api/domain`; `PUT /api/domain`; OpenAPI and Swagger at `/docs` (`graph_server.py:177-196`). CORS allows only localhost origins (`graph_server.py:170-175`).
- App CLI: `--headless`, `-p`, `-c/--capture`, `--install`, `-h`, `-v` (`app/electron/cli.ts:71-84`). Headless binds `0.0.0.0` (`app/electron/main.ts:372`). No auth found.
- JSON schema file `docs/graph.schema.json`, version 0.2.0 (`graph_model.py:11`).

## 6. Packaging and tests

- Linux AppImage (x86-64, ARM64) and a Windows portable File-only build. Install script `scripts/install-node-map.sh`. The AppImage bundles the Python backend but not ROS: live mode needs `/opt/ros/jazzy/setup.bash` (`app/electron/main.ts:42`). No ROS gives File-only Mode (`docs/architecture.md:45-54`).
- Tests: about 31 Python tests with fake nodes (`backend/tests/`, no live DDS) and about 37 Node tests (`app/tests/`, including anomaly derivation at `export.test.mjs:87`). `docs/testing.md:6` lists ROS integration tests as planned; none found.
- Demo scripts start duplicate nodes and conflicting types (`scripts/start-type-conflicts.py`, `scripts/start-duplicate-turtlesim.sh`). These need rclpy and publish; they are test fixtures, not part of the tool.
- A stated or tested graph size: not found.

## 7. Licence

MIT, "Copyright (c) 2026 ros2-node-map contributors" (`third_party/ros2-node-map/LICENSE:1-3`). `backend/pyproject.toml:11` says MIT. Code may be copied with the notice kept (ADR-004 allows it for other repos when the licence fits). Do not copy for now: the useful part is small and easy to rewrite.

## 8. roslurk checklist

| Question | Answer |
|---|---|
| Needs a ROS install or rclpy | Yes for live mode (`main.py:55`). No for File-only mode. |
| Adds a ROS node | Yes, `ros2_node_map_backend` (`main.py:59`). |
| Adds a DDS participant | Yes, through rmw. |
| Sees more than one domain | No. One at a time; manual switch (`graph_server.py:193`). |
| Finds domains by itself | No. |
| Reads Fast DDS and Cyclone nodes together | No. One rmw per process; it uses whatever `RMW_IMPLEMENTATION` selects. Not found in code. |
| A rate budget | No. One snapshot per client per second. |
| CLI with JSON and exit codes | JSON yes (`snapshot`). Exit codes 0 and 2 only; none for findings. |
| A stated, tested graph size | No. Not found. |

## 9. Ideas for roslurk

| Idea | Verdict | Why | Slice | Cite |
|---|---|---|---|---|
| Two named issue kinds, `duplicate_node` and `type_conflict`, derived from snapshot facts only | reimplement | Matches the `doctor` list. A pure function of a snapshot works for `--from FILE`, `serve` and `diff`. roslurk reads QoS and GIDs, so it can do better than a name count. | `doctor` | `app/src/graph/anomalies.ts:23-56`; `docs/adr/0002-derive-anomalies-from-snapshot-facts.md:3` |
| Run detection on the full snapshot, show it on the filtered one; clicking an issue reveals hidden items | learn | A filter must never hide a finding. Put this in the `doctor` spec. | `doctor` | `.scratch/detect-ros-graph-anomalies/spec.md:49`, `:16` |
| Treat an action as one item with channel evidence for a type conflict | learn | Avoids five reports for one action. roslurk folds action topics too. | `doctor` | `anomalies.ts:47-50` |
| Duplicate names: keep each instance, fan edges to all, mark them "not exact" | learn | roslurk has GIDs, so it can attribute per participant and drop the fan-out. Keep the mark for cases where only a name is known. | `doctor` | `graph_reader.py:81-99`; ADR-0003 |
| "Recovered" state with a 5 s fade, no history | learn | Cheap way to show a flap in a live page. `timeline` will do more. | `timeline` | `GraphSessionStore.ts:240-248` |
| Mermaid Markdown export of the graph | reimplement | Small (25 lines), useful in bug reports and READMEs. Directed edges, class per kind. | `trace` (`graph` output formats) | `app/src/graph/exporters.ts:29-67` |
| Copyable `ros2 topic hz/echo` commands per topic | skip | roslurk has its own rates and an inspect panel. Copyable commands add little. | none | `DetailPanel.tsx:23-37` |
| Display policy with named groups (debug, infrastructure, common services, lifecycle) | absorb | roslurk needs the same default hide list. The name lists are plain data. | `serve` polish | `app/src/graph/presentation.ts:3-36` |
| Strict snapshot validator with versions and "reject unknown fields" | learn | roslurk's `--from FILE` needs a validator and a schema version. | `trace` | `app/src/graph/snapshot.ts:27-30`, `:99-128` |
| Force-directed layout (`cola`, infinite) | skip | roslurk uses flow columns; a never-ending simulation moves nodes the reader is looking at. | none | `GraphCanvas.tsx:309` |
| Headless server bound to `0.0.0.0` with open WebSocket | skip | roslurk must default to loopback. | none | `app/electron/main.ts:372` |
