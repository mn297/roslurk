# foxglove_extensions (Polymath Robotics): the `ros2-graph` panel

Repo: `third_party/foxglove_extensions/`. Paths below are relative to the repository root.
Short form: `P/` = `third_party/foxglove_extensions/`.

Result first: `ros2-graph` is a small Foxglove panel (1208 lines with tests) that draws one `/rosgraph` message as a node-and-topic graph. It has no health model and no issue rules. Its "health" is three hide filters (dead sinks, leaf topics, internals) and a QoS dump. Its main value for roslurk is the field list it reads and the filter list.

## 1. What it is

- A repo of Foxglove Studio panel extensions by Polymath Robotics. Three live: `ros2-graph`, `behavior-tree`, `markdown` (`P/README.md:1-2`, directory listing).
- `ros2-graph` draws the `/rosgraph` topic that graph-monitor publishes (`P/ros2-graph/src/constants.ts:14`; `P/ros2-graph/package.json:4`).
- Activity (from `git -C P log`): 42 commits; first 2025-05-16 ("Initial commit"), last 2026-10-14 ("release 0.1.0 (#6)", `89bf8178`). Authors: Dhruv Tyagi 20, Troy Gibb 17, Emerson Knapp 3, Thomas Kølbæk Jespersen 1, Amazing Betty-Anne 1.
- `ros2-graph` history: first panel 2025-06-12 (`424d39bb`). It called a service `/get_ros2_graph` and parsed a JSON string (`git show 424d39bb:ros2-graph/src/ROS2GraphPanel.tsx`, lines 26-37). A refactor on 2025-07-31 (`248027a2`, "Refactor for rosgraph") moved it to topic subscription. On 2026-10-14 `47fa62c4` added the `rosgraph_msgs/msg/Graph` schema. Dead leftover type `GetROS2GraphResponse` stays at `P/ros2-graph/src/types.ts:98-101`.

## 2. Features of `ros2-graph`

| Feature | Where |
|---|---|
| Panel name "[Polymath] ROS2 Graph", registered in `activate` | `P/ros2-graph/src/index.ts:18-22` |
| Topic setting, default `/rosgraph`; autocomplete lists only topics with schema `rosgraph_msgs/msg/Graph` or `rosgraph_monitor_msgs/msg/Graph` | `P/ros2-graph/src/constants.ts:14-21`; `P/ros2-graph/src/ROS2GraphPanel.tsx:59-71, 73-104` |
| Draws bipartite graph: ROS node boxes (blue `#2a4365`) and topic boxes (grey `#444`); edge node -> topic for a publisher, topic -> node for a subscription | `P/ros2-graph/src/GraphView.tsx:115-150, 124-131, 175-186` |
| Five hide toggles, all on by default: dead sinks, leaf topics, TF, ROS internal, topic statistics | `P/ros2-graph/src/GraphView.tsx:95-99, 151-174, 288-337` |
| Search box with suggestion list; Enter selects the first match (substring on the id, case-sensitive on Enter) | `P/ros2-graph/src/GraphView.tsx:339-422, 359-365` |
| Click a node or topic: highlight it, colour its edges, open a detail box | `P/ros2-graph/src/GraphView.tsx:219-258, 435-441` |
| Detail box for a node: publishers and subscribers with types; parameters with type name and value | `P/ros2-graph/src/SelectedNode.tsx:139-209, 18-89` |
| Detail box for a topic: type, each publisher's QoS fields, subscriber names | `P/ros2-graph/src/SelectedNode.tsx:212-285` |
| Drag nodes, zoom and pan, fit view on load, animated smoothstep edges | `P/ros2-graph/src/GraphView.tsx:260-263, 424-451` |
| Placeholder "No graph data available" until the first message | `P/ros2-graph/src/ROS2GraphPanel.tsx:107-121` |

### 2a. Message schema it reads, field by field

The panel reads the `rosgraph_msgs/msg/Graph` family from the ROS Graph Working Group graph-monitor. It does not read any other `/rosgraph` field than those below. "Declared" is a type in the panel; "used" means code reads it.

| Field | Declared | Used | Cite |
|---|---|---|---|
| `Graph.timestamp` (only in `rosgraph_monitor_msgs`, graph-monitor 0.2.x) | yes | copied, never shown | `P/ros2-graph/src/types.ts:78-81, 90-93`; `P/ros2-graph/src/normalize.ts:28` |
| `Graph.nodes[]` | yes | yes | `P/ros2-graph/src/types.ts:92`; `P/ros2-graph/src/GraphView.tsx:115` |
| `Node.name` | yes | node id `node:<name>`, label | `P/ros2-graph/src/normalize.ts:30`; `P/ros2-graph/src/GraphView.tsx:120-121` |
| `Node.publishers[]`, `Node.subscriptions[]` (each a `Topic`) | yes | edges | `P/ros2-graph/src/normalize.ts:31-32`; `P/ros2-graph/src/GraphView.tsx:132-149` |
| `Topic.name` | yes | topic id `topic:<name>` | `P/ros2-graph/src/types.ts:29`; `P/ros2-graph/src/GraphView.tsx:133-134` |
| `Topic.type`: a string in 0.2.x; an `InterfaceType{name, hash{version, value}}` in 0.3.x. The panel keeps `name` and drops `hash` | yes | detail box only | `P/ros2-graph/src/types.ts:35-41`; `P/ros2-graph/src/normalize.ts:17-23` |
| `Topic.qos` = depth, deadline, lifespan, history, reliability, durability, liveliness, liveliness_lease_duration | yes | printed raw as `key: value` in the topic detail box, publisher side only | `P/ros2-graph/src/types.ts:16-25`; `P/ros2-graph/src/SelectedNode.tsx:243-252` |
| `Node.parameters[]` (ParameterDescriptor) and `Node.parameter_values[]` | yes | shown; matched by array index | `P/ros2-graph/src/types.ts:44-75`; `P/ros2-graph/src/normalize.ts:33-34`; `P/ros2-graph/src/SelectedNode.tsx:186-207` |
| `Node.service_clients/servers`, `action_clients/servers` (new in `rosgraph_msgs`) | no | dropped on purpose ("unused by the panel") | `P/ros2-graph/src/types.ts:83`; `P/ros2-graph/src/normalize.ts:29-35`; test fixture shows them `P/ros2-graph/test/normalize.test.ts:87-90` |

Two oddities:
- QoS enums are shown as raw numbers (`reliability: 1`). The constant names sit only in comments (`P/ros2-graph/src/types.ts:20-23`). The subscriber's QoS is not shown, so the panel cannot show a QoS mismatch.
- Topic and node ids are the plain name. A node whose name equals a topic name is told apart only by the `node:` and `topic:` prefix.

I did not find the `.msg` files in this repo. The field list above comes from the TypeScript types and the test fixture; check it against graph-monitor's `.msg` files (another agent studies graph-monitor).

## 3. Data path

- Source: a Foxglove data source (live `foxglove_bridge` WebSocket, ROS bag, MCAP file). The panel calls `context.subscribe([{ topic }])` (`P/ros2-graph/src/ROS2GraphPanel.tsx:55`) and watches `currentFrame` and `topics` (`:35-36`).
- It keeps only the last message of each frame: `currentFrame[currentFrame.length - 1]` (`:44`). Then `normalizeGraph(...)` (`:47`).
- Rate: set by graph-monitor's publish rate. The panel sets no rate. README says nothing about it. Not found in this repo.
- Cost on the robot: none from the panel itself. The panel is a plain Foxglove subscriber. The robot pays for graph-monitor (a ROS node that publishes `/rosgraph`) and for the bridge. The panel itself never calls a service in the current version.
- The old version called a ROS service `/get_ros2_graph` (`git show 424d39bb:ros2-graph/src/ROS2GraphPanel.tsx`, line 32). The current one does not.
- Debug leftovers: `console.log(graphData)` runs on every render and `console.log("lastMessage", ...)` on every frame (`P/ros2-graph/src/ROS2GraphPanel.tsx:32, 45`).

## 4. Design

**Update push: full redraw, no diff.** Each new message calls `setGraphData` with a fresh object (`ROS2GraphPanel.tsx:47`). The effect in `GraphView.tsx:110-217` rebuilds every node and edge and runs dagre again. No equality check exists. Its dependency list also holds `selectedNodeId` (`GraphView.tsx:216`), so a click re-runs the whole layout. A drag moves a node by `applyNodeChanges` (`:261-263`), but the next message or click puts every node back at the dagre position. So manual positions do not survive. This is a read of the code; I did not run it.

**Large-graph layout.**
- Library: dagre 0.8.5 (`P/ros2-graph/package.json:39`) with reactflow 11.11.4 (`:41`). No ELK.
- Algorithm and options: dagre layered layout, `rankdir: "LR"`, `nodesep: 50`, `ranksep: 80` (`GraphView.tsx:41-53`). Edges carry no weights. Node size is a guess from label length: 8 px per character + 30 padding, min 180 wide, 40 high (`:29-39`). No port rows.
- Nodes are both ROS nodes and topics, so a graph of N nodes and T topics has N+T boxes. A topic with many subscribers gets many edges.
- Large-graph handling: only the five hide filters (`:151-174`) and search (`:339-422`). No grouping, no namespace folding, no collapse, no clustering, no paging. Not found.
- Filter rules, exact:
  - Dead sink: topic with no publisher (`pubCount === 0`, `:163`).
  - Leaf topic: topic with no subscriber (`subCount === 0`, `:162`).
  - TF: topics `/tf`, `/tf_static` and nodes whose name starts with `/transform_listener_impl` (`:116, 159`).
  - Internal: `/rosout`, `/parameter_events`, `/bond` (`:160-161`).
  - Statistics: `/topic_statistics` (`:164`).
- Bug to note: `pubCount` and `subCount` use `edges.filter` inside a loop over topics (`:152-158`), so the filter step is O(topics x edges). It may be slow on big graphs. Untested.
- Bug to note: hiding leaf topics also hides every topic with zero subscribers, so a topic that only has a publisher disappears by default.

**Issue model.** None.
- No rule, threshold, severity or diagnostics. The panel does not read `/diagnostics`.
- Colours carry no health: nodes blue, topics grey (`GraphView.tsx:124-131, 175-186`). Selection colours: edges into the selection `#00bfff`, out of it `yellow`, others `#999` (`:226-236`).
- "Dead sink" and "leaf topic" are filter names, not flags. The user hides them. The panel never marks them as a problem.
- QoS is shown raw for publishers only (`SelectedNode.tsx:243-252`). No compare.

**History.** None. The panel holds the last message only (`graphData` state, `ROS2GraphPanel.tsx:28`). It does not use `timestamp`. In Foxglove playback, the user can scrub the data source, so the panel shows whatever frame Foxglove delivers. Whether `currentFrame` after a seek holds the right message is not tested here.

## 5. Interfaces

- Web: only the Foxglove panel. Panel settings: one field "Topic" (`ROS2GraphPanel.tsx:73-104`, handler starts `:75`).
- CLI: none. JSON export: none. No export of the graph or any list.
- Other panels: `behavior-tree` reads an XML `std_msgs/msg/String` and `nav2_msgs/msg/BehaviorTreeLog` (`P/behavior-tree/README.md:1-30`).

## 6. Packaging and tests

- Packaging: Foxglove extension in TypeScript on `@foxglove/extension` 2.27.1 (`P/ros2-graph/package.json:24`). `npm run package` makes a `.foxe` file (README says it holds `package.json` and the built code: `P/ros2-graph/README.md:23-30`). The built `.foxe` files are committed: `P/ros2-graph/polymathrobotics.ros2-graph-0.1.0.foxe` (555,748 bytes), also `behavior-tree` 0.2.0 and `markdown` 0.1.0. Install: `npm run local-install` for the desktop app (`P/ros2-graph/README.md:18`), or publish to the Foxglove registry. README says publish is possible "to the public registry or privately" (`P/ros2-graph/README.md:37`). Whether this repo is on the public marketplace: not found.
- Version history: `P/ros2-graph/CHANGELOG.md:1-8`; 0.1.0 adds `rosgraph_msgs/msg/Graph` from graph-monitor 0.3.0.
- Tests: `ros2-graph` has one file, two tests of `normalizeGraph` only (`P/ros2-graph/test/normalize.test.ts:95-108`). Runner: `node --experimental-strip-types --test` (`P/ros2-graph/package.json:19`). No test of layout, filters or the panel. `behavior-tree` has vitest tests (`P/behavior-tree/src/dag.test.ts`, `liveState.test.ts`, `parse.test.ts`; `P/behavior-tree/package.json:19-21`).
- CI: `P/.github/workflows/ci.yml` is empty (0 bytes). Only `pre-commit.yml` runs (`P/.github/workflows/pre-commit.yml:1-17`). So no CI runs the tests. Hooks include a copyright header check (`P/.pre-commit-config.yaml:27-28`).
- Graph size stated or tested: not found. No fixture has more than one node.

## 7. Licence

- Apache-2.0. Repo `P/LICENSE` is the full Apache text; each extension has its own identical `LICENSE` (checked first lines of `ros2-graph`, `behavior-tree`, `markdown`). `package.json` of each says `"license": "Apache-2.0"` (`P/ros2-graph/package.json:8`; `P/behavior-tree/package.json:8`; `P/markdown/package.json:8`).
- Source headers: "Copyright (c) 2025-present Polymath Robotics, Inc.", Apache-2.0 (`P/ros2-graph/src/GraphView.tsx:1-13`; `P/.config/copyright.txt`).
- No file I read differs. Apache-2.0 allows copy with notice and a state-changes note. ADR-004 only names ros2graph_explorer; for this repo the licence decides, so copy is legal if the notice is kept. Dependencies: reactflow and dagre are MIT as far as I know (not verified here).

## 8. roslurk checklist

| Question | Answer | Evidence |
|---|---|---|
| Needs a ROS install | No for the panel. Yes for the data: graph-monitor must run on the robot, and Foxglove needs a bridge | `P/ros2-graph/src/ROS2GraphPanel.tsx:55`; `P/ros2-graph/src/constants.ts:14` |
| Adds a ROS node | Not the panel. graph-monitor is one (it publishes `/rosgraph`) | same |
| Adds a DDS participant | Not the panel itself. The bridge and graph-monitor each are one | not found in this repo |
| Sees more than one domain | No. One topic on one connection | `P/ros2-graph/src/ROS2GraphPanel.tsx:27, 55` |
| Finds domains by itself | No | not found |
| Reads Fast DDS and Cyclone nodes together | Not decided by the panel; depends on graph-monitor and the rmw it runs on. Not found | not found |
| Process info (pid, host) | No | fields read: `P/ros2-graph/src/normalize.ts:29-35` |
| A rate budget | No. It takes the last message of each frame and never limits | `P/ros2-graph/src/ROS2GraphPanel.tsx:44` |
| A stated, tested graph size | No | not found |

## 9. Ideas for roslurk

| # | Idea | Verdict | Reason | Slice | Cite |
|---|---|---|---|---|---|
| 1 | Add a `rosgraph_msgs/Graph` (graph-monitor 0.3.0+) reader: an input `--from` that accepts a recorded `/rosgraph` message, or a Foxglove-style two-schema normalize (string type or `InterfaceType` -> name). | reimplement | Gives a second data source and a way to compare roslurk's graph with graph-monitor's. Needs the schema from graph-monitor, not from here. No conflict with ADR-001 if it only reads a file. A live subscribe to `/rosgraph` would be a new topic subscription: that conflicts with ADR-052 (named topics from a page only) unless the page names it. | `trace` (or `diff`) | `P/ros2-graph/src/normalize.ts:17-37`; `P/ros2-graph/src/types.ts:35-41` |
| 2 | Show QoS as names (`RELIABLE`, `BEST_EFFORT`) and compare the publisher's with each subscriber's. This panel prints raw numbers for publishers only; a `doctor` rule can do the compare. | absorb (the gap) | The panel proves the QoS fields exist in the graph message and shows what not to do: no subscriber side, so no mismatch rule. Enum names are in the comment at `types.ts:20-23`. | `doctor` | `P/ros2-graph/src/types.ts:20-23`; `P/ros2-graph/src/SelectedNode.tsx:243-252` |
| 3 | Take the default-hidden noise list as roslurk's default filter: `/tf`, `/tf_static`, `/rosout`, `/parameter_events`, `/bond`, `/topic_statistics`, and the `/transform_listener_impl*` nodes. Also make "dead sink" and "leaf topic" doctor flags instead of filters. | absorb (list) / reimplement (flags) | The list is a field-tested set of names (data, 7 strings). Roslurk can write it fresh. A `doctor` dead-end-topic rule is the same idea as "leaf topic" but marks it instead of hiding it. | `doctor` | `P/ros2-graph/src/GraphView.tsx:116, 159-164` |
| 4 | Learn from the layout cost: dagre on N+T boxes with a guessed width, full relayout on every message and on every click. Roslurk should keep a port-card layout, cache positions by node id and relayout only on a graph change. | learn | The panel loses dragged positions on each message or click (`GraphView.tsx:110-217`, dep list `:209-217`). roslurk pushes full snapshots over a WebSocket, so the same trap exists. A hash of the graph shape would avoid it. | new: `release` polish, or `timeline` | `P/ros2-graph/src/GraphView.tsx:41-53, 110-217` |
| 5 | Parameters in the inspect panel: show name, type name, value, decoded from `ParameterType` 0-9. | skip (for now) | It needs the graph message, which carries parameters. roslurk reads DDS discovery, which has no parameter values. Reading parameters means a parameter service call: forbidden by ADR-001. | none | `P/ros2-graph/src/SelectedNode.tsx:18-89` |
| 6 | Use the removed service call as a warning: the first version asked the robot for the graph with a service (`/get_ros2_graph`). Roslurk must never do this. | learn / skip | ADR-001 forbids a service call. Kept as an example of the failure mode: the panel moved to a pushed topic. | none | `git show 424d39bb:ros2-graph/src/ROS2GraphPanel.tsx` line 32 |
| 7 | Reuse the panel's search behaviour: a substring box over node and topic ids with a suggestion list. | learn | roslurk serve already has a systems list; a search over nodes and topics fits the large-graph case. Plain feature, write fresh. | `trace` (`path`) or `serve` polish | `P/ros2-graph/src/GraphView.tsx:339-422` |
| 8 | Do not copy the panel code. | skip (copy) | Licence allows it (Apache-2.0), but the code is a React Flow 11 + dagre panel with Foxglove context calls. roslurk uses ELK and port cards, and the code has no tests for layout. | none | `P/ros2-graph/src/GraphView.tsx` |

Other extensions (one line each; none bears on roslurk):
- `behavior-tree` 0.2.0: draws a BehaviorTree.CPP tree from an XML string topic, colours nodes by live status (`IDLE` grey, `RUNNING` amber, `SUCCESS` green, `FAILURE` red, `SKIPPED` slate) from `nav2_msgs/msg/BehaviorTreeLog`; dagre layout (`P/behavior-tree/src/dag.ts:14, 118`), `@xyflow/react` 12 (`P/behavior-tree/package.json:57`); README says state clears on seek (`P/behavior-tree/README.md`, last paragraph). Its status colouring is the only health-like display in the repo, and it is for behaviour trees, not for the ROS graph.
- `markdown` 0.1.0: renders markdown in a panel (`P/markdown/src/index.ts:18-20`). Two `.foxe` files of it are committed (one with a `[polymath]` prefix in the name).
- Removed from the tree (git history only): route-navigation, route-manager, cortex ("command the robot"), bag-recorder panels (`git log --diff-filter=D`, commits `d59c8d38` and others). Nothing on graph, diagnostics or timeline.
- Only `ros2-graph` and `behavior-tree` have graph drawing. No diagnostics panel and no timeline panel exist here. Not found.
