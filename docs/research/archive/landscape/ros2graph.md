# ros2graph (vincent-tvincent) — notes for roslurk

Path read: `third_party/ros2graph/`. All cites are lines I opened. "README says" marks a claim I read only in prose.

Short answer:

- It sees service calls with LTTng tracepoints (`ros2:rmw_send_request` and three more), not with DDS topics and not with service introspection.
- It counts four phases per service endpoint. It has no latency, no caller-to-callee match and no per-call record.
- It has no wiring or QoS check. It only prints the QoS of each endpoint.
- Its watch budget is a per-topic and a global receipt count over 5 s. Over budget, the topic goes `throttled` for 5.5 s, then it re-subscribes.
- It runs inside a ROS install (rclpy, ROS 2 node). It conflicts with roslurk's ADR-001 and ADR-006 in almost every way.

## 1. What it is

A browser ROS 2 graph explorer: one `rclpy` node, an aiohttp server, a plain JavaScript SVG page. It polls an HTTP JSON snapshot. It adds optional service and action counters from a separate LTTng collector.

- First commit 2026-11-15 (`750cf40`), last commit 2026-11-19 (`74ac038`). 7 commits, one git author (`blue_lobster`). `git -C third_party/ros2graph log`.
- `third_party/ros2graph/setup.py:19` names the maintainer as Vincent Pu.
- `third_party/ros2graph/NOTICE:3-5`: the renderer and observer came from SO-Arm Station Runtime (another repo, not read here).
- Size: about 3,300 lines of Python and JS source plus 1,636 lines in `third_party/ros2graph/ros2graph/web/graph.js`. Version 0.1.0 (`third_party/ros2graph/ros2graph/__init__.py:3`).

## 2. Features

| Feature | Where |
|---|---|
| Discovery of nodes, topics, services, actions with rclpy graph calls | `third_party/ros2graph/ros2graph/graph_observer.py:244-285` |
| Endpoint GID, type and QoS per publisher and subscription | `third_party/ros2graph/ros2graph/graph_observer.py:32-41`, `:263` |
| Unresolved endpoint owner (the middleware gives no node name) kept as its own node, never guessed | `third_party/ros2graph/ros2graph/graph_observer.py:253-261` |
| Topic rate, bytes, 20-bucket history, per-publisher counts from a best-effort raw subscription | `third_party/ros2graph/ros2graph/graph_watch.py:246-269`, `:388-397` |
| Action status and feedback counted as topics; status decoded into goal-state counts | `third_party/ros2graph/ros2graph/graph_watch.py:276-299`, `:483-500` |
| Service and action request/reply phase counters (optional LTTng collector) | `third_party/ros2graph/ros2graph/rpc_trace.py:20-25`, `third_party/ros2graph/ros2graph/graph_rpc.py:194-241` |
| Domain proof for traced nodes by exact endpoint GID match | `third_party/ros2graph/ros2graph/graph_rpc.py:27-64` |
| Transport alias topics (`/_buf_*`) not subscribed; counts projected from the base topic by GID | `third_party/ros2graph/ros2graph/graph_transport.py:14`, `:43-141`, `third_party/ros2graph/ros2graph/graph_watch.py:346`, `:369-380` |
| One-off 5 s sample of one topic, media types blocked | `third_party/ros2graph/ros2graph/graph_observer.py:45-46`, `:67-79` |
| Click to highlight a path; double-click to isolate; search; type filters; infrastructure toggle | README says (`third_party/ros2graph/README.md:63-66`); code in `third_party/ros2graph/ros2graph/web/graph.js` |
| Local node notes (in memory only, lost on reload) | `third_party/ros2graph/ros2graph/web/graph.js:615`, `:1599-1613` |
| Update interval 0.5/1/2/5/10 s, kept in `localStorage` | `third_party/ros2graph/ros2graph/web/graph.js:69`, `:622`, `:688` |
| Bearer token, TLS, same-origin check on POST, CSP headers | `third_party/ros2graph/ros2graph/server.py:22-48`, `third_party/ros2graph/ros2graph/settings.py:71-77` |

## 3. Data path

### How it learns the graph

- `rclpy.Node("ros2graph")` (`third_party/ros2graph/ros2graph/node.py:95`) calls `get_node_names_and_namespaces`, `get_topic_names_and_types`, `get_publishers_info_by_topic` and `get_subscriptions_info_by_topic` (`graph_observer.py:244-250`). Then it asks per node for services and clients, and for action servers and clients (`graph_observer.py:275-285`).
- A thread loops every 0.1 s (`graph_observer.py:199-219`). Discovery runs every `refresh_s` = 2.0 s (default `settings.py:10`; clamp 0.2 to 30 at `graph_observer.py:194`).
- Scope string: `'observer_visible_ros_domain'` (`graph_observer.py:294`). One domain, the one in `ROS_DOMAIN_ID` (README says: `third_party/ros2graph/README.md:134-141`). I found no code that lists or scans domains.
- It does not read `ros_discovery_info` or the DDS builtin topics itself. rclpy does that below it.

### How it measures rates

1. The browser acquires a lease: `POST /api/graph/watch {"operation":"acquire"}` (`third_party/ros2graph/ros2graph/web/graph.js:466-467`). It renews about every 2 s, at most every 4 s (`graph.js:655-657`, `:476-478`).
2. While any lease is live, `reconcile()` subscribes to every discovered topic, up to the cap. See `graph_watch.py:339-340` (`topics = dict(self.topics) if active`) and `:354-397`. The subscription is raw (no decode), `BEST_EFFORT`, `VOLATILE`, depth 1 (`graph_watch.py:391-397`).
3. The page does not name topics. The README says so: "Filtering changes the view, not what the observer measures" (`third_party/ros2graph/README.md:66`; `third_party/ros2graph/docs/api.md:122-124`).
4. Rate = messages in the last 5 s window / elapsed time (`graph_watch.py:417-422`). The window is 10 buckets of 0.5 s (`graph_watch.py:230-244`).
5. Counts come from raw receipt callbacks. With newer rclpy it also reads `publisher_gid` from message info (`graph_watch.py:319-330`, `:263-269`).

### The watch budget (exact rule)

Three limits, all in `third_party/ros2graph/ros2graph/graph_watch.py`.

| Limit | Value | Scope | Line | Over the limit |
|---|---|---|---|---|
| Subscriptions open at once | `max_topics`: 64 in `GraphWatch`, 256 in `settings.py` and the README (`settings.py:12`, `observer_config` `:64`) | total, not per topic | `graph_watch.py:82`, `:383-384` | topic gets state `limited`, reason "Live topic subscription limit reached"; no subscription is made |
| Receipts per topic | `max_messages_per_window` = 10000 per 5 s (about 2000 msg/s); settable 1 to 50000 | per topic | `graph_watch.py:88`, `:273-275`, `settings.py:41-43` | state `throttled`, `retry_at = now + 5.5 s` |
| Receipts over all topics | `global_max_messages_per_window` = 50000 per 5 s (about 10000 msg/s) | total | `graph_watch.py:92`, `:270-272` | same `throttled` state for the topic that crossed it |
| Watch leases | `max_clients` = 8; lease 3 to 30 s, default 12 s | per observer | `graph_watch.py:83-84`, `:127-128` | `client_limit` reply |

What `throttled` does: the next `reconcile()` sees `state != 'watching'` and destroys the subscription (`graph_watch.py:342-349`). It re-subscribes after `retry_at` (`:366-367`). So the topic is off the wire for about 5.5 s, then on again. Counters reset on the new record only when the type or session changes (`:363-365`), so the cumulative counts survive.

Notes:

- The global limit is not set by any parameter. `observer_config` passes only `max_messages_per_window` (`settings.py:59-69`). The global 50000 is a code default. README does not list it; `docs/measurements.md:80-82` does.
- There is no byte budget. `max_bytes` is `None` and "byte volume is measured, never a reason to exclude" (`graph_watch.py:85-89`, `:93`, `:470`). Images and point clouds are subscribed in full (README says: `third_party/ros2graph/README.md:338-339`).
- Order when over the cap: action topics first, then alphabetical (`graph_watch.py:352-354`). Topics beyond the cap are silently the last alphabetically.
- The one-off sampler has its own limits: 2 topics, 10 s, 64 KiB per message, 2000 messages or 1 MiB per sample (`graph_observer.py:50-51`, `:128-129`).
- README says the default is 256; `GraphWatch` alone defaults to 64 (`graph_watch.py:82`). The standalone node always passes 256 from `settings.py:12`.

### What it adds to the robot network

- One ROS 2 node (`node.py:95`) with 2 executor threads (`node.py:102`). rclpy nodes also create parameter services by default. That is rclpy behaviour; I did not find it in this repo, so treat it as likely, not read.
- Up to 256 best-effort subscriptions, one per discovered topic, while a browser tab is open and visible. Closing the tab lets the lease expire (12 s default); then `reconcile()` removes every subscription (`graph_watch.py:339-349`).
- The README warns that this "still adds ROS traffic" and that images "consume middleware/transport bandwidth and CPU" (`third_party/ros2graph/README.md:203-204`, `:338-339`).
- The LTTng collector adds no network traffic. It records tracepoints from local processes of one user (`rpc_trace_collector.py:61-69`, `:253-259`).

### How it sees a service call (RPC tracing)

- Not DDS topics. It never subscribes to `rq/` or `rr/` topics. Not service introspection. `grep` for `_service_event`, `introspection`, `rq/`, `rr/` finds nothing in the source (only tests mention `sequence_number`).
- It uses four ROS 2 tracepoints from the `ros2_tracing` package (`rpc_trace.py:20-25`):

  | Tracepoint | Role | Phase |
  |---|---|---|
  | `ros2:rmw_send_request` | client | `request_sent` |
  | `ros2:rmw_take_request` | server | `request_received` |
  | `ros2:rmw_send_response` | server | `response_sent` |
  | `ros2:rmw_take_response` | client | `response_received` |

  plus init tracepoints that map handles to node, service, topic and GID (`rpc_trace.py:28-31`, `rpc_trace_collector.py:30-40`).
- The collector starts an LTTng snapshot session with a ring buffer (`rpc_trace_collector.py:236-260`), takes a snapshot every 1 s (clamp 0.25 to 2 s, `:344`, `:387-390`), decodes it with Babeltrace 2 (`:135-212`) and counts events per endpoint and phase (`rpc_trace.py:241-262`).
- Each endpoint channel keeps: a message count, last-event time, 20 half-second buckets, a 5 s rate (`rpc_trace.py:249-262`, `:293-297`). The page shows four phase counts per service.
- The service "headline" is request-received plus response-sent on the server side (`graph_rpc.py:230-234`). The code and docs say it is "not a count of unique completed calls" (`third_party/ros2graph/README.md:322-324`; `graph_rpc.py:3-5`).
- It reads `sequence_number` from each event (`rpc_trace_collector.py:42`) but only uses it in a de-duplication fingerprint (`:203`). I found no code that joins a request to its reply. So: no latency, no caller, no call count per client-server pair, no payload.
- Action goal, cancel and result are the three hidden services under `<action>/_action/` and are folded in by name (`graph_rpc.py:252-258`). Feedback and status come from the topic counters (`graph_watch.py:483-500`).
- Limits: Linux only, same host and same user only (`rpc_trace_collector.py:61-69`; README says: `third_party/ros2graph/README.md:146`). The collector must start before the nodes, or their handles are unmapped (README says: `third_party/ros2graph/README.md:287-291`). The ROS and RMW build must emit the tracepoints (README says: `:262-265`). Verified only on Lyrical with Fast DDS (`third_party/ros2graph/docs/validation.md:79-81`).
- Counts start only while a watch lease is live (`rpc_trace.py:243`; `docs/measurements.md:68-69`).
- Domain safety: a traced node is accepted only if one of its publisher or subscription GIDs matches a GID the observer discovered (`graph_rpc.py:27-64`). A name match alone is not enough.

### QoS and wiring checks

None. I searched the Python and JS for QoS compare, mismatch, dead-end, duplicate-name and type-conflict rules and found none.

- It prints QoS per endpoint in the inspector: reliability, durability, depth (`graph.js:1542-1557`).
- The only "issue" objects are discovery coverage flags: `partial` per section, an `UnknownEndpointOwner` error for an endpoint with no node name (`graph_observer.py:243`, `:253-260`).
- Duplicate node names: counted as `instance_count` (`graph_observer.py:244-246`) and mentioned in the README troubleshooting table (README says: `:374`). No flag.
- Multi-type topics: the watcher marks the topic `unavailable`, "A single discoverable message type is required" (`graph_watch.py:381-382`). That is a skip, not a finding.

## 4. Design

### Update push

Polling, full snapshots, no diff.

- Browser: `setInterval` fetch of `GET /api/graph` every 0.5, 1, 2, 5 or 10 s (`graph.js:680-683`, `:881`). Default 2000 ms (`graph.js:70-72`). Server builds the snapshot in a thread (`server.py:59-60`).
- The page compares a structure signature and re-renders only when it changed. Otherwise it only updates the numbers (`graph.js:896-908`; signature `:180-187`).
- No WebSocket or SSE. Rates are computed from counter deltas between polls in the browser (`graph.js:283-354`).
- Counters carry a `sample_id` epoch. The client takes deltas only inside one epoch (`docs/api.md:95-99`).

### Large-graph layout

- Fixed three columns, no layout engine: publisher-heavy nodes left, topics/services/actions in the middle, subscriber-heavy nodes right (`graph.js:1085-1135`). A node goes left if it has at least as many outgoing as incoming edges (`:1087-1094`). Each column sorts by name (`:1096-1099`). Fixed 100 px row pitch (`:1114-1129`).
- Edges are curves. Moving flow dots are capped at 128 edges (`graph.js:68`, `:433`).
- No grouping by namespace, no folding, no virtualisation. A large graph is one tall SVG you pan and zoom. Large-graph quality: untested.
- The initial focus is the topic with one publisher and most subscribers (`graph.js:891-899`).
- Largest stated or tested size: a unit test with 90 discovered topics and `max_topics` 80 (`third_party/ros2graph/tests/test_graph_watch.py:328-334`). No stated node count. The demo graph is small (`third_party/ros2graph/ros2graph/demo.py`).

### Issue model

None. See "QoS and wiring checks" above. The nearest idea is its state vocabulary for a measurement: `watching`, `partial`, `inactive`, `unavailable`, `limited`, `throttled`, `cleanup_pending`, with a human `reason` string (`graph_watch.py:62-67`, `:386`; `docs/measurements.md:99-109`). Unknown values stay `null`, never 0 (`CONTRIBUTING.md:13-14`, README says).

### History

Only the last 20 half-second buckets per topic or endpoint (10 s), kept in memory (`graph_watch.py:261-262`). No recording, no replay, no time scrub. The `docs/demos/recording.json` file is for README GIFs, not a product feature.

## 5. Interfaces

- CLI: `ros2 run ros2graph ros2graph` with ROS parameters (`third_party/ros2graph/setup.py:24-28`; params `settings.py:7-20`). No summary, `ls` or `show` command. No exit codes. `rpc_trace_collector` has argparse flags (`rpc_trace_collector.py:336-343`). `demo_graph` starts a fake graph.
- Web: one page at `http://127.0.0.1:8080/` (`server.py:81-86`).
- JSON: `GET /healthz`, `GET /api/graph`, `POST /api/graph/watch`, `POST /api/graph/sample` (`server.py:83-86`). The schema is in `third_party/ros2graph/docs/api.md:61-75`. It carries `schema_version: 1`.
- MCP or AI: none found.
- Export: none. No file save, no `--from FILE`. `payload_export: false` is set everywhere (`graph_watch.py:67`).

## 6. Packaging and tests

- Packaging: an `ament_python` ROS package, built with `colcon`. Depends on `rclpy`, `rcl_interfaces`, `rosidl_runtime_py`, `action_msgs`, `launch`, `launch_ros` and `python3-aiohttp` (`third_party/ros2graph/package.xml:11-20`). `setup.py:16` also lists `aiohttp` for pip. Needs a sourced ROS install (README says: `third_party/ros2graph/README.md:76-78`). The page has no build step, no CDN, no framework (README says: `:90`).
- Optional: `lttng-tools`, `python3-bt2`, `ros-<distro>-tracetools` (README says: `:259`).
- Tests: Python tests with fakes (no ROS needed) in `third_party/ros2graph/tests/test_*.py`. I counted 94 `def test` lines in them; the docs say 140 to 144 passed, likely because of parametrization (`docs/validation.md:14`, `:113-114`). JS tests with `node --test`, 119 passed per the docs (`:15`). A real-ROS smoke test: `tests/run_ros_smoke.sh` and `tests/integration_smoke.py`.
- CI: unit tests on Python 3.10 and 3.12; a smoke job on ROS Humble and Jazzy without the tracing part (`third_party/ros2graph/.github/workflows/ci.yml:10-50`). Tracing is verified only on Lyrical and Fast DDS (`docs/validation.md:79-81`).
- I did not run any of it.

## 7. Licence

Apache License 2.0, full text unmodified, with the appendix placeholder `[yyyy] [name of copyright owner]` left in (`third_party/ros2graph/LICENSE:190`). `NOTICE:2` says "Copyright 2026 Vincent Pu and contributors". No file headers in any source file (grep for copyright, SPDX and licence found only `setup.py`). `package.xml:9` and `setup.py:22` say Apache-2.0. Copying code is allowed if roslurk keeps the licence text and the NOTICE. `NOTICE:4-6` says the code came from another repo (SO-Arm Station Runtime), whose licence I did not read. ADR-004 names `ros2graph_explorer`, a different repo; this repo's licence is permissive, but I did not check that the two are unrelated. Reimplement rather than copy.

## 8. roslurk checklist

| Question | Answer | Evidence |
|---|---|---|
| Needs a ROS install or rclpy | Yes | `third_party/ros2graph/ros2graph/node.py:85-91`; `package.xml:11` |
| Adds a ROS node | Yes, one (`ros2graph`) | `node.py:95` |
| Adds a DDS participant | Yes, through rclpy's context | `node.py:91` |
| Sees more than one domain | No | `graph_observer.py:294`; README says one `ROS_DOMAIN_ID` (`README.md:134`) |
| Finds domains by itself | No (not found) | no scan code |
| Reads a system bound to `lo` | Not found; README says `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` is set only for its test (`tests/run_ros_smoke.sh:10`) | `tests/run_ros_smoke.sh:10` |
| Reads Fast DDS and Cyclone together | Not found. It follows `RMW_IMPLEMENTATION`, one RMW per process. Tracing verified on Fast DDS only | `docs/validation.md:79-81` |
| Decodes messages without ROS | No decode at all for topics (raw bytes counted). Status messages decode with `rclpy.serialization` | `graph_watch.py:397`, `:286-289` |
| Process info (PID, executable) | PID only, for traced nodes. No executable | `rpc_trace.py:277`; `rpc_trace_collector.py:49-53` reads `/proc/<pid>/stat` for PPID and start time |
| A rate budget | Yes: 10000 per topic and 50000 total per 5 s, 256 subscriptions, no byte limit | `graph_watch.py:82`, `:88`, `:92`, `:270-275`, `:383-384` |
| CLI with JSON and exit codes | No CLI; JSON over HTTP only | `server.py:83-86` |
| A stated, tested graph size | No stated size. Largest test: 90 topics | `tests/test_graph_watch.py:328-334` |

## 9. Ideas for roslurk

Names: `absorb` = take the feature into a roslurk slice. `reimplement` = write the mechanism fresh. `copy` = take code as is. `learn` = design lesson, no code. `skip`.

1. **Service call counts from the wire, not from LTTng.** Verdict: learn (and it points to a `trace` slice idea). Slice: `trace`. ros2graph shows that "four phase counts per service endpoint" is a useful view (`rpc_trace.py:20-25`, `graph_rpc.py:230-234`). Its method (LTTng, local host, same user, collector first, Fast DDS only verified) does not fit roslurk. roslurk would have to read `rq/<srv>Request` and `rr/<srv>Reply` DDS topics, or the `_service_event` topic where the distro supports service introspection. That is a DDS subscription, so it hits ADR-001, ADR-052 and ADR-055: ADR-052 allows subscription only in `serve`, only to topics a page names. A service-call view must be a named, clicked "watch this service" action with a short life and a place in the 5000 msg/s budget. It must be off in `ls`, `show` and `doctor`. Do not subscribe to payloads: a request's sequence number and writer GID are in the RTPS sample info, which is enough for counts and latency if the reader can see sample info. Untested. ros2graph did not do this (`rpc_trace_collector.py:42`, `:203`).

2. **State vocabulary for a measurement: `watching`, `partial`, `inactive`, `unavailable`, `limited`, `throttled`, with a `reason` string; unknown stays `null`, never 0.** Verdict: absorb into `serve` and learn for `doctor`. Slice: `doctor` (and the existing inspect panel). Evidence: `graph_watch.py:62-67`, `:386`, `:403`; `docs/measurements.md:99-109`; `CONTRIBUTING.md:13-14`. roslurk's budget (ADR-055) will drop or defer rows. The page should say "throttled" or "limited", not "0 Hz". Cheap and no conflict with an ADR.

3. **Budget design: a per-topic cap and a global cap, rolling 5 s window in 0.5 s buckets, and a `retry_at` back-off.** Verdict: reimplement. Slice: `serve` budget upkeep, no new slice. Evidence: `graph_watch.py:230-244`, `:270-275`. Differences to keep: roslurk counts msg/s and bytes/s (ADR-055); ros2graph has no byte limit (`graph_watch.py:89`, `:93`), so one 4 MB/s image topic passes. Do not copy its "subscribe to every topic while a tab is open" rule (`graph_watch.py:340`): ADR-052 forbids it. Its order when over the cap (action topics first, then alphabetical, `:354`) is arbitrary; roslurk's "rows in view" rule is better.

4. **Unresolved endpoint owner as an explicit node, not a guess.** Verdict: learn. Slice: `doctor`. Evidence: `graph_observer.py:253-261`, `graph.js:520-526`. roslurk reads `ros_discovery_info` itself, so it can tell "endpoint with no node" from "node". `doctor` could flag a reader or writer that no `ros_discovery_info` entry claims. Untested idea.

5. **Domain proof by GID** (a traced node counts only if its endpoint GID is in the observed graph). Verdict: learn. Slice: `release` (PID and executable of local nodes). Evidence: `graph_rpc.py:27-64`. When roslurk matches a local process to a node by PID, a name match is unsafe across 233 domains. A GID match is the safe join key. roslurk must get the GID-to-PID map from something other than LTTng (for example `/proc` and the DDS locators), which is not in this repo.

6. **Process identity from `/proc/<pid>/stat`: PPID and start ticks, to detect PID reuse.** Verdict: reimplement. Slice: `release`. Evidence: `rpc_trace_collector.py:49-53`, `:61-88`; `rpc_trace.py:160-170`. A PID alone is not an identity.

7. **Transport alias topics (`/_buf_*`) are not subscribed.** Verdict: learn. Slice: `serve` budget. Evidence: `graph_transport.py:14`, `graph_watch.py:369-380`. Subscribing to a buffer alias creates another alias (the code says so). roslurk should skip these names when it picks rows to subscribe, or show them as "not measured".

8. **Fixed three-column layout, alphabetical, no grouping.** Verdict: skip. roslurk has flow columns, namespace groups and ELK (`graph.js:1085-1135`). Nothing to take.

9. **Polling full snapshots every 0.5 to 10 s.** Verdict: skip. roslurk pushes snapshots over a WebSocket at most every 250 ms.

10. **No QoS check, no `doctor` rule, no history.** Verdict: nothing to absorb for `doctor` or `timeline`. ros2graph is not competition there. Its 20-bucket history (`graph_watch.py:261-262`) is far short of a `timeline`.

Top conflicts with ADRs:

- ADR-001 (observe only: no node): it makes a node (`node.py:95`).
- ADR-006 (no rclpy): rclpy throughout.
- ADR-052 and ADR-055: it subscribes to every topic with no page naming (`graph_watch.py:340`) and has no byte budget (`graph_watch.py:89`).
- Idea 1 needs a DDS subscription to `rq/` or `rr/` topics. Under ADR-052 that is allowed only in `serve`, only when a page names the service, and inside the ADR-055 budget.
