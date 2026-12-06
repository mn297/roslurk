# rqt_execution_flow: live action goals and service calls, as an rqt plugin

Checked against roslurk `1ecae8b` (branch `service-call`) and `github.com/nivednivu1997/rqt_execution_flow` at
`99062e3` (release 0.2.0, 2026-11-22, Apache-2.0, author Nived Krishnan). Each roslurk `file:line` is a line of that
commit; `tasks/wishlist.md` is not committed yet. The working tree also held unfinished work on calling a service by
hand (ADR-155). Section 5.0 says how that work touches this plan.

Short forms: `X/` is the root of the rqt_execution_flow clone, `P/` is `X/rqt_execution_flow/`. A path with no prefix
starts at the roslurk repository root. The code blocks marked with a `P/` path quote rqt_execution_flow, which is
licensed Apache-2.0. Each block names its file and lines; a comment at the right of a line is this page's note, and
docstrings are left out. Nothing of it was run, built or imported: every claim about its behaviour comes from reading
the source and the tests. A claim marked "deduced" follows from the code but is not
stated in it. A claim marked "untested" was not checked on a running system.

Terms used on this page:

- **Action**: a ROS 2 long-running request. A client sends a **goal**, the server reports **status** and **feedback**,
  then a result.
- **Hidden topic**: a topic whose name has a part that starts with `_`. An action `A` has two: `A/_action/status` and
  `A/_action/feedback`.
- **Service introspection**: a ROS 2 feature (Iron and later) that makes a service or a client publish one message
  per request and per response on the hidden topic `S/_service_event`. It is off until the node's own code turns it
  on.
- **gid**: the id of one DDS endpoint as the RMW layer reports it. A service event carries the gid of the calling
  client.
- **Op**: one `Operation` of the plugin: one action goal or one service call.
- **Tap**: roslurk's word for one best-effort reader on one topic, open only while a page names it.

## 1. Verdict

- rqt_execution_flow is an rqt plugin that shows **action goals and service calls** as they run: a nested call tree,
  an animated node-and-link view, an event list, per-name statistics, slow-call marks, and record and replay. It is
  3302 lines of Python in 10 files, plus 351 lines of tests in 3 files.
- It does **not** watch ordinary topics. It has no "message on topic X caused message on topic Y" inference. Its
  causality is one rule about calls: the newest running call that a node serves is the parent of each call that node
  makes. `schedule.py` orders animation packets; it is not a view of executor or callback scheduling. Its only export
  is its own JSON recording.
- It joins the system as a node and subscribes to every action's two hidden topics and every `_service_event` topic,
  all the time. Sections 5.2 to 5.9 take the ideas one topic at a time, on topics the page names, which costs the
  watched system least. No decision bars the whole-system form any more (the note at the top of `DECISIONS.md`):
  section 5.10 says what it adds and what it costs.
- Worth taking, in order: `goal-status` (click an action, see its goals), `message-age` (the DDS source time in the
  sample header), `call-stats`, `slow-call`, `calls-visible`, `service-events` (exact caller and two timings),
  `call-tree` (the nesting rule), `action-watchers`. Total: six S and two M.
- Open since the scope limits went, and worth taking (section 5.10): a reliable latched reader on the status topic,
  so the goal list fills at once; a tap on every action's status topic and every `_service_event` topic, so the call
  tree and the statistics cover the whole system; `roslurk calls` in the terminal; calls in a recording.
- Not worth taking, on merit: a node of its own and the rclpy graph API, the busy-caller guess, the helper that user
  nodes import, a copy of the tracker. The packet animation is a visual choice for the owner.
- roslurk can do one thing better than the plugin with no extra cost: a goal's start time is in the status message
  itself (`goal_info.stamp`), so a goal that began before the click still gets a true duration.

## 2. What it is

| Fact | Value | Where |
|---|---|---|
| Form | rqt plugin `Plugins -> Actions -> Execution Flow`, or standalone `ros2 run rqt_execution_flow rqt_execution_flow` | `X/plugin.xml:1-18`, `P/main.py:8-9`, `X/README.md:98-102` |
| Target | ROS 2 Jazzy, Python 3.12, Ubuntu 24.04 | `X/README.md:69-70` |
| Dependencies | `rclpy`, `rqt_gui`, `rqt_gui_py`, `python_qt_binding`, `action_msgs`, `service_msgs`, `rosidl_runtime_py`; the demo adds `action_tutorials_interfaces`, `std_srvs` | `X/package.xml:21-30` |
| Pure modules, unit tested | `tracker.py` (500 lines), `schedule.py` (45), `recorder.py` (169) have no ROS and no Qt import | `X/README.md:369-370`; `P/tracker.py:3`, `P/schedule.py:14`, `P/recorder.py:8` |
| ROS side | `monitor.py` (284), `introspection.py` (55), `demo.py` (192) | |
| Qt side | `flow_widget.py` (1295), `flow_scene.py` (723), `plugin.py` (26), `main.py` (13) | |
| Tests | 19 for the tracker, 5 for the scheduler, 6 for the recorder; none for the ROS or Qt side | `X/test/test_tracker.py`, `X/test/test_schedule.py`, `X/test/test_recorder.py` |
| History | 0.1.0 on 2026-11-21, 0.2.0 on 2026-11-22 | `X/CHANGELOG.rst:5-30` |

### 2.1 Threads and data path

```mermaid
flowchart LR
  subgraph watched["watched system"]
    st["A/_action/status"]
    fb["A/_action/feedback"]
    ev["S/_service_event"]
  end
  subgraph plugin["plugin process"]
    spin["thread execution_flow_spin: RosMonitor callbacks"]
    q["queue.Queue"]
    qt["Qt thread: _on_frame every 33 ms"]
    tr["Tracker"]
    ui["call tree, flow scene, timeline, statistics"]
    rec["Recording"]
    gr["Qt timer every 1500 ms: RosMonitor.refresh"]
  end
  st -->|"reliable, transient local, depth 10"| spin
  fb -->|"best effort, depth 100"| spin
  ev -->|"best effort, depth 100"| spin
  spin -->|"event tuples"| q
  q -->|"get_nowait, at most 3000 per frame"| qt
  qt -->|"handle(ev)"| tr
  tr -->|"UiEvent list"| ui
  qt -->|"add_event while recording"| rec
  gr -->|"GraphSnapshot; new subscriptions"| tr
```

- The widget creates its own hidden node, `_execution_flow_<pid>_<n>`, on rqt's context, with its own
  `SingleThreadedExecutor` in a daemon thread that calls `spin_once(timeout_sec=0.1)` (`P/flow_widget.py:139-162`).
  The stated reason: rqt's executor "can deliver messages late and out of order" (`P/flow_widget.py:142-143`).
- Callbacks run on that thread and only put tuples into a `queue.Queue` (`P/monitor.py:228`, `:242`, `:256`).
- The Qt thread drains the queue every `FRAME_MS` = 33 ms, at most 3000 events per frame; with 300 or more waiting it
  skips the animation (`P/flow_widget.py:45`, `:556-566`). The `Tracker` lives on the Qt thread only.
- A Qt timer calls `RosMonitor.refresh` every `GRAPH_PERIOD_MS` = 1500 ms, and once 100 ms after start
  (`P/flow_widget.py:44`, `:130-136`). Deduced: `refresh` creates subscriptions from the Qt thread while the executor
  thread spins the same node; only the status cache has a lock (`P/monitor.py:87`, `:213`).

### 2.2 What it adds to the watched system

| Added | Where |
|---|---|
| 1 ROS node per plugin instance. Deduced from rclpy defaults, untested: the node brings parameter services and writers on `/rosout` and `/parameter_events`; it shares rqt's DDS participant, because it uses rqt's context | `P/flow_widget.py:145-147` |
| Per action: 1 reader on `A/_action/status`, **reliable**, transient local, depth 10 | `P/monitor.py:31-33`, `:164-166` |
| Per action: 1 reader on `A/_action/feedback`, best effort, depth 100 | `P/monitor.py:35-36`, `:167-171` |
| Per introspected service: 1 reader on `S/_service_event`, best effort, depth 100 | `P/monitor.py:186-188` |
| Nothing else: no publisher, no client, no goal, no cancel | `P/monitor.py:3-4` |

There is no budget and no teardown while the plugin runs: a subscription lives until `shutdown`
(`P/monitor.py:200-208`). For illustration: with 50 actions and 100 introspected services it holds 200 readers. Service
introspection itself is a cost the user chooses: one more topic per service, and with `CONTENTS` every request and
response is copied onto it (`X/README.md:307-308`).

## 3. Features

One running example goes through sections 3.1 to 3.9. It is the test `test_nested_calls_build_a_tree`
(`X/test/test_tracker.py:24-37`) on the demo system (`P/demo.py:3-6`):

```
orchestrator     --/main_task-->  main_task_server
main_task_server --/sub_task-->   sub_task_server
sub_task_server  --/get_data-->   data_server
```

Four events arrive, at t = 1.0, 1.1, 1.5 and 2.0 s:

```python
# X/test/test_tracker.py:26-29
t.handle(('goal_status', 1.0, '/main_task', 'aa', 1))   # goal aa ACCEPTED
t.handle(('goal_status', 1.1, '/main_task', 'aa', 2))   # goal aa EXECUTING
t.handle(('goal_status', 1.5, '/sub_task', 'bb', 2))    # goal bb EXECUTING
t.handle(('service_event', 2.0, '/get_data', 0, '/sub_task_server', '/sub_task_server', 1, None, 0.0))
```

### 3.1 Graph discovery: who serves and who calls

**What the user sees.** Node boxes and links in the `Flow` area, and the status line `Watching 2 action(s) and 1 of 1
service(s). Read-only: this tool never calls, sends goals or cancels.` (`P/flow_widget.py:445-447`).

**Mechanism.** `QTimer` -> `_refresh_graph` (`P/flow_widget.py:429-439`) -> `RosMonitor.refresh`
(`P/monitor.py:101-157`) -> `Tracker.set_graph` (`P/tracker.py:180-217`) -> `_refresh_topology`
(`P/flow_widget.py:483-520`).

- `refresh` walks `get_node_names_and_namespaces()` and asks the rclpy graph API four questions per node: action
  servers, action clients, services, service clients (`P/monitor.py:105-118`). It skips its own node (`:112-113`).
- The result is a `GraphSnapshot` (`P/tracker.py:57-68`): `action_servers`, `action_clients`, `service_servers`,
  `service_clients` (name -> set of node names), `action_types`, `service_types`, and `introspected` (the services
  that have a `_service_event` topic, `P/monitor.py:141-147`).
- It drops "internal" services: the six parameter services, `get_type_description`, and everything under `/_action/`
  (`P/introspection.py:21-34`).
- One rule differs from ROS's own listing. A node counts as an action client only when it also has a `send_goal`
  service client:

```python
# P/monitor.py:124-131
raw_clients = {sname for sname, _ in s_cli}          # this node's service clients
for aname, types in a_cli:                           # actions ROS lists this node as a client of
    g.action_types.setdefault(aname, types[0])
    # ROS counts any node that listens to an action's feedback as a
    # "client", including watchers like this plugin or
    # `ros2 action echo`. Only nodes that can send goals are callers.
    if aname + '/_action/send_goal' in raw_clients:  # decides: it can send a goal
        g.action_clients.setdefault(aname, set()).add(full)
```

- At the end of `refresh` every action not yet subscribed gets two subscriptions and every introspected service one
  (`P/monitor.py:150-155`).

**Running example.** The `GraphSnapshot` is the one the test builds (`X/test/test_tracker.py:6-12`):
`action_clients={'/main_task': {'/orchestrator'}, '/sub_task': {'/main_task_server'}}`,
`service_clients={'/get_data': {'/sub_task_server', '/main_task_server'}}`, `introspected={'/get_data'}`.

**Trade-offs and failure points.**

- Polling every 1.5 s through a node: a goal can arrive before discovery names its caller. `Tracker` keeps such an
  op in `_unresolved` and retries on the next 5 graph updates (`P/tracker.py:186-217`, limit at `:191`).
- Two nodes with one name: the second copy is skipped and reported (`P/monitor.py:105-110`); see 3.14.
- A short-lived caller (`ros2 service call`) may leave the graph before a refresh sees it; the op then reads `caller
  not visible in the ROS graph (e.g. a short-lived CLI node)` (`P/tracker.py:452`).

### 3.2 Event capture: three hidden topics

**What the user sees.** Nothing directly; this feeds every other view.

**Mechanism.**

| Topic | Callback | Tuple put in the queue |
|---|---|---|
| `A/_action/status` (`GoalStatusArray`) | `_on_status`, `P/monitor.py:211-231` | `('goal_status', t, action, goal_id_hex, code, baseline)` once per goal whose code changed |
| `A/_action/feedback` | `_on_feedback`, `P/monitor.py:233-242` | `('feedback', t, action, goal_id_hex, text_or_None)` |
| `S/_service_event` | `_on_service_event`, `P/monitor.py:244-257` | `('service_event', t, service, event_type, client_node, client_id, sequence_number, payload, stamp)` |

- A status message holds **every** goal the server still remembers. `_on_status` keeps `_status_cache[action][goal]`
  and emits a tuple only for a changed code; a goal missing from the array leaves the cache (`P/monitor.py:217-231`).
- A status message that arrives within `BASELINE_WINDOW` = 1.5 s of subscribing carries `baseline=True`
  (`P/monitor.py:40`, `:214-215`). The tracker then drops a goal that is already finished and unknown
  (`P/tracker.py:237-238`), so old results from the latched topic do not flood the tree.
- Feedback text is built at most every `TEXT_INTERVAL` = 0.2 s per goal, with `message_to_yaml(msg,
  truncate_length=40)` cut at 4000 characters (`P/monitor.py:41`, `:72-78`, `:237-241`).
- The event time is the time the message was **sent**:

```python
# P/monitor.py:45-54
def _event_time(info):
    now = time.time()
    try:
        sent = info['source_timestamp'] * 1e-9       # the writer's clock, from the DDS sample info
    except (KeyError, TypeError):
        return now
    if sent <= 0 or abs(now - sent) > MAX_CLOCK_SKEW:  # MAX_CLOCK_SKEW = 5.0 s (monitor.py:42)
        return now                                    # decides: fall back to the arrival time, silently
    return sent
```

**Running example.** The service event of t = 2.0 is a `Trigger_Event` with `info.event_type` 0 (`REQUEST_SENT`),
`info.sequence_number` 1 and the gid of `sub_task_server`'s client. `_resolve_client` (3.3) turns the gid into
`/sub_task_server`, which lands twice in the tuple: as `client_node` and as `client_id`.

**Trade-offs and failure points.**

- Sent time keeps durations right when delivery is late. It trusts each writer's clock: a skew under 5 s between two
  hosts shifts every duration that spans them by that skew, with no mark. Over 5 s the time silently becomes the
  arrival time.
- Deduced: a goal already running when the plugin starts is first seen through the latched status message. Its `start`
  is that message's sent time, or the arrival time when the message is older than 5 s (`P/tracker.py:230-239` sets no
  `partial` on this path). So its duration is too short and not marked `?`. The README says such calls show `?`
  (`X/README.md:337`); the code does that only for a goal first seen through feedback (`P/tracker.py:276-280`) and a
  service call first seen at its response (`:326-327`).
- Feedback and service events are best effort. A lost `RESPONSE` event leaves the call running for ever, so it turns
  slow (3.10). A lost `REQUEST` event makes the call `partial`.
- Jazzy shows no goal request and no result data, and no rejected cancel (`X/README.md:331-334`).

### 3.3 Caller attribution

**What the user sees.** The column `Caller → Server`, and in `Details` the rows `Caller` and `Server`, each with a
grey note when it was not exact, such as `(guessed: 2 possible callers, only /sub_task_server was busy at the time)`.

**Mechanism.** Three sources, by how exact they are:

| Case | Rule | Where |
|---|---|---|
| Service call | The event's `client_gid` is looked up in a gid -> node table built from the endpoints of `rq<service>Request` (publishers) and `rr<service>Reply` (subscriptions); `endpoint_gid[:16]` is the key. A miss retries at most once a second per service | `P/monitor.py:259-284` |
| Server | The only node that serves the name; else no server and the note `several servers: a, b` or `no server visible in the ROS graph` | `P/tracker.py:439-445` |
| Action goal, or a service event with an unknown gid | The only possible client other than the server; else the only possible client that is **busy**; else none | `P/tracker.py:447-457` |

```python
# P/tracker.py:447-457
def _pick_client(self, nodes, server):
    nodes = sorted(n for n in (nodes or ()) if n != server)     # possible callers, the server itself left out
    if len(nodes) == 1:
        return nodes[0], ''                                      # exact: one node can call
    if not nodes:
        return None, 'caller not visible in the ROS graph (e.g. a short-lived CLI node)'
    busy = sorted({o.server for o in self.active if o.server in nodes})  # callers that serve a running op
    if len(busy) == 1:
        return busy[0], (f'guessed: {len(nodes)} possible callers, only '   # decides: the guess
                         f'{busy[0]} was busy at the time')
    return None, 'several possible callers: ' + ', '.join(nodes)
```

**Running example.** `/main_task`: one client, `/orchestrator`, exact. `/sub_task`: one client, `/main_task_server`,
exact. `/get_data` has two possible clients, but the event carries the gid, so `/sub_task_server` is exact. The test
`test_ambiguous_service_caller_uses_busy_node` (`X/test/test_tracker.py:98-103`) shows the guess: with no gid and goal
`bb` running on `/sub_task_server`, the caller reads `/sub_task_server` with a `guessed` note.

**Trade-offs and failure points.**

- The comment at `P/monitor.py:262-263` says a client-side event carries the gid of the client's request writer and a
  server-side event the gid of the client's response reader. Not checked against any RMW here.
- The busy guess is wrong when the real caller is idle and another candidate is busy: an orchestrator and a server
  both call one action, the server is executing something else, and the orchestrator sends the goal.
- Two top-level callers of one action, neither busy: no caller at all.
- An action goal never has an exact caller on Jazzy; the README says action introspection came later
  (`X/README.md:331-332`, not checked).

### 3.4 Nesting: which call triggered which

**What the user sees.** Child rows under a parent row in the call tree; in `Details` the row `Called from` with the
note `/main_task_server was handling /main_task #aa when this call started (inferred)`; in the timeline the detail
`inside /main_task #aa`.

**Mechanism.** ROS 2 Jazzy carries no call id from a goal to the calls its server makes (`P/tracker.py:15-18`). The
plugin infers the parent from two facts only: the caller's name and which ops are running when the new op is first
seen.

```python
# P/tracker.py:427-437
def _infer_parent(self, op: Operation):
    if not op.client:                                  # no caller known: no parent
        return
    candidates = [o for o in self.active               # ops with no end yet
                  if o.server == op.client and o is not op]   # decides: the caller serves them
    if not candidates:
        return                                         # the caller is idle: a root
    parent = max(candidates, key=lambda o: o.start)    # several: the one that started last
    op.parent = parent
    op.parent_note = (f'{op.client} was handling {parent.label} '
                      f'when this call started (inferred)')
```

No timestamp is compared here: `self.active` is whatever is running in arrival order. Two repairs cover late arrival:

- `_adopt_orphans` (`P/tracker.py:387-407`): when a new op appears, every root whose `client` is the new op's `server`
  and whose `start` lies inside the new op's life moves under it. This does compare times (`:398-399`).
- `_attach_late` (`P/tracker.py:409-425`): when a graph update names a caller afterwards, the root looks for a parent
  among all ops whose life covers its `start`.

```mermaid
flowchart TD
  ev["new op: caller C, first seen now"] --> known{"is C known?"}
  known -->|no| root["root; retry on the next 5 graph updates"]
  known -->|yes| cand{"running ops whose server is C"}
  cand -->|none| root2["root"]
  cand -->|one| p1["that op is the parent"]
  cand -->|several| p2["the one with the latest start is the parent"]
  p1 --> adopt["then: roots called by this op's server during its life move under it"]
  p2 --> adopt
  root2 --> adopt
```

**Running example.**

| Event | `op.client` | `self.active` before | Candidates | Result |
|---|---|---|---|---|
| 1.0 `/main_task` aa | `/orchestrator` | empty | none | root |
| 1.5 `/sub_task` bb | `/main_task_server` | aa (server `/main_task_server`) | aa | `sub.parent is main` |
| 2.0 `/get_data` seq 1 | `/sub_task_server` | aa, bb (server `/sub_task_server`) | bb | `call.parent is sub` |

The test asserts exactly this and `t.roots == [main]` (`X/test/test_tracker.py:31-37`).
`test_late_parent_adopts_children_already_shown_as_roots` (`:164-175`) feeds the parent last and gets the same tree.

**When the inference is wrong.**

| Case | What happens |
|---|---|
| One node executes two goals at once and makes a call | The newest running goal is the parent (`X/README.md:335-336`) |
| A node makes a call from a timer while it also executes a goal | The call nests under the goal, though the goal did not trigger it |
| The parent's result event arrives before the child's first event (two topics, no order between them) | The parent is no longer in `self.active`; the child becomes a root. `_adopt_orphans` runs only when an op is created |
| The caller is unknown or guessed wrong (3.3) | No parent, or the wrong subtree |
| A goal that is only `ACCEPTED`, not yet executing | It still counts as running, so it can become a parent |
| Clock skew under 5 s between hosts | `_adopt_orphans` compares starts from two clocks; a child can read as started before its parent and stay a root |

### 3.5 Call tree

**What the user sees.** The area `Call tree (live)` with five columns (`P/flow_widget.py:252-253`): `Call`, `Status`,
`Caller → Server`, `Duration`, `Feedback`. An action row starts with `▶`, a service row with `⇄`
(`P/flow_widget.py:691-692`). A running row is bold (`:723-726`). Service states are shortened: `REQUESTED`, `IN
SERVER`, `RESPONDED`, `DONE` (`:40-41`). A call whose start was not seen shows `?` as duration (`:731-735`).

**Mechanism.** `Tracker.handle` returns `UiEvent` objects (`P/tracker.py:152-160`; kinds `new`, `update`, `packet`,
`log`, `removed`). `_apply` (`P/flow_widget.py:610-630`) turns `new` into `_add_item` (`:688-704`) and `update` into
`_update_item` (`:706-729`); `_place_item` moves a row when its parent was found late (`:737-754`). The tracker keeps
at most `max_roots` = 400 finished trees and prunes the oldest (`P/tracker.py:165`, `:493-500`).

**Running example.** After the four events, with `now` = 2.0:

```
▶ /main_task  #aa          EXECUTING   orchestrator → main_task_server     1.0 s   0
  ▶ /sub_task  #bb         EXECUTING   main_task_server → sub_task_server  0.5 s   0
    ⇄ /get_data  #seq 1    REQUESTED   sub_task_server → data_server       0.0 s
```

An `Operation` (`P/tracker.py:71-100`) holds what a row shows: `kind`, `name`, `key`, `start`, `end`, `short_id` (the
first 6 hex digits of the goal id, or `seq N`), `client`, `server`, their notes, `status`, `outcome` (`ok`, `failed`,
`canceled`), `feedback_count`, `history`, `parent`, `children`, `partial`. Keys: `('action', name, goal_id)` and
`('service', name, client_id, sequence_number)` (`P/tracker.py:233`, `:313`).

### 3.6 Flow view: nodes, links, roles

**What the user sees.** The area `Flow`: one box per node, one curved arrow per (kind, name, caller, server), labelled
`▶ /main_task` or `⇄ /get_data`, with ` ×N` for N running calls and ` (introspection off)` on a dotted service link
(`P/flow_scene.py:258-266`, `:334-335`). A link never used is dashed (`:336-337`). Each box has a coloured stripe and
tags for its roles: `action server`, `action client`, `service server`, `service client`, or the short forms `A-srv`,
`A-cli`, `S-srv`, `S-cli` when the tags do not fit, with ` ×N` for N of one role (`P/flow_scene.py:44-56`,
`:138-169`). Buttons: `Fit view`, `Re-layout`. Drag moves a box; scroll zooms.

**Mechanism.**

- `_refresh_topology` builds `specs` = `{(kind, name, caller, server): introspected}` from the graph, plus every edge
  that ever carried a call (`P/flow_widget.py:483-520`). `FlowScene.sync` adds and removes items
  (`P/flow_scene.py:455-491`).
- Layout is the plugin's own: depth = longest path from a caller, one column per depth, rows ordered by the mean
  position of their callers (`P/flow_scene.py:539-573`); `COLUMN_GAP` 380, `ROW_GAP` 110 (`:61`). A dragged box is
  `pinned` and keeps its place (`:177-179`, `:568-569`).
- Every 0.25 s `_slow_update` counts running ops per edge and marks busy servers (`P/flow_widget.py:552-554`,
  `:632-653`); `set_activity` draws moving dashes on a busy link and a glow on a busy node (`P/flow_scene.py:617-637`,
  `:330-333`, `:87-92`).

**Running example.** Three links: `▶ /main_task` (orchestrator to main_task_server), `▶ /sub_task`, `⇄ /get_data`
(sub_task_server to data_server), each with running count 1, and a fourth, idle and dashed: `⇄ /get_data` from
main_task_server.

### 3.7 Packet animation and its cause-before-effect scheduler

**What the user sees.** Dots that travel along a link for each step (`P/flow_scene.py:30-40`):

| Packet | Shape | Direction |
|---|---|---|
| `Goal` | blue dot | caller to server |
| `Accepted` | blue ring | back |
| `Feedback` | small green dot | back |
| `Cancel` | orange cross | caller to server |
| `Succeeded`, `Canceled`, `Aborted` | green, orange, red square | back |
| `Request` | purple dot | caller to server |
| `Response` | magenta square | back |

**Mechanism.** The tracker emits `UiEvent('packet', op, packet=..., delay=...)`. Two packets of one op leave at least
`PACKET_SPACING` = 0.35 s apart (`P/tracker.py:52`, `:459-462`); a goal's feedback packets at least 0.15 s apart
(`:54`, `:290-294`), and a link shows at most 40 at once (`P/flow_scene.py:580-581`). A packet travels `TRAVEL_TIME` =
0.9 s (`:57`), far longer than the real message. So a result could visibly leave a server before the cancel reached
it. `PacketScheduler` prevents that:

```python
# P/schedule.py:31-45
def schedule(self, now, delay, depart, arrive, travel, sets_ready=True):
    start = max(now + delay, self.ready.get(depart, 0.0))   # decides: wait until every earlier packet
                                                            # heading to the departure node has landed
    start = min(start, now + MAX_WAIT)                      # never hold a packet over 4.0 s
    if start - now > BACKLOG:                               # waiting over 1.0 s: a backlog
        travel = max(MIN_TRAVEL, travel * FAST_FACTOR)      # fly faster: 0.9 s * 0.55, floor 0.4 s
    if sets_ready:                                          # feedback passes False: nothing waits for it
        self.ready[arrive] = max(self.ready.get(arrive, 0.0), start + travel)
    return start - now, travel
```

**Example** from `test_cancel_chain_keeps_cause_and_effect` (`X/test/test_schedule.py:13-26`). The times below were
worked out by hand from the code above, not run:

| Packet | Real time | Leaves | Arrives |
|---|---|---|---|
| cancel `/orch` to `/main` | 0.00 | 0.00 | 0.90 |
| cancel `/main` to `/sub` | 0.17 | 0.90 | 1.80 |
| result `/sub` to `/main` | 0.47 | 1.80 | 2.295 (fast: 0.495 s) |
| result `/main` to `/orch` | 0.50 | 2.295 | 2.79 |

A chain that took 0.5 s plays in 2.79 s, in the right order. The timeline and the durations keep the real times
(`P/schedule.py:10-12`).

**Running example.** `/main_task` aa at 1.0 gets `goal` with delay 0 and `accepted` with delay 0.35. `/sub_task` bb,
first seen while already executing, gets `goal` and `accepted` too (`P/tracker.py:249-252`;
`X/test/test_tracker.py:42-43`). `/get_data` gets `request`.

**Trade-off.** The animation lies about time to tell the truth about order. It runs behind real time by up to 4 s per
packet, so a link stays "busy" until its packets land (`P/flow_scene.py:617-621`).

### 3.8 Event timeline

**What the user sees.** The tab `Event timeline` with columns `Time`, `Event`, `Call`, `Caller → Server`, `Detail`
(`P/flow_widget.py:273`). Event texts: `Goal sent`, `Goal accepted`, `Executing`, `Cancel requested`, `Result:
SUCCEEDED`, `Result: CANCELED`, `Result: ABORTED`, `Feedback started`, `Request sent`, `Response sent`, `Response
received`, `Slow: running over N s`; with `Log every feedback` also `Feedback #N` and `Request received by server`.
A click on a row selects its call.

**Mechanism.** `Tracker._log` emits `UiEvent('log', ...)` (`P/tracker.py:464-465`); `_add_log` appends a row with
`_clock(t)` to the millisecond (`P/flow_widget.py:91-92`, `:929-953`). At most `MAX_LOG_ROWS` = 3000 rows (`:43`,
`:950-951`). `_log_detail` writes `after 0.29 s` for a result or response and `inside <parent>` for a nested start
(`:955-965`).

**Running example.** Six rows: `Goal sent`, `Goal accepted`, `Executing` for `/main_task #aa`; `Goal sent` (detail
`inside /main_task #aa`) and `Executing` for `/sub_task #bb`; `Request sent` for `/get_data #seq 1` (detail `inside
/sub_task #bb`).

### 3.9 Details panel, with two timings on two clocks

**What the user sees.** The area `Details` for the selected call (`P/flow_widget.py:971-1028`): `Kind`, `Type`,
`Status`, `Caller`, `Server`, `Goal id` or `Call`, `Started`, `Duration`, `Feedback messages`, `Called from`, `Calls
made`, a `History` table (`+0.000 s ACCEPTED`), then `Last feedback`, `Request`, `Response` as YAML text. For a
service call also:

```python
# P/flow_widget.py:998-1002
st = op.stamps                                   # event code -> info.stamp of that event
if 0 in st and 3 in st:                          # REQUEST_SENT and RESPONSE_RECEIVED: both on the client
    rows.append(('Round trip (client clock)', f'{(st[3] - st[0]) * 1000:.1f} ms'))
if 1 in st and 2 in st:                          # REQUEST_RECEIVED and RESPONSE_SENT: both on the server
    rows.append(('Server work (server clock)', f'{(st[2] - st[1]) * 1000:.1f} ms'))
```

**Mechanism.** One service call can produce four events: codes 0 to 3 = `REQUEST SENT`, `REQUEST RECEIVED`,
`RESPONSE SENT`, `RESPONSE RECEIVED` (`P/tracker.py:43-49`). `_on_service_event` merges them under one key, keeps the
earliest time as `start` because the two ends publish separately and arrive out of order (`P/tracker.py:331-334`), keeps
`info.stamp` per code in `op.stamps` (`:342-343`), and ends the call at the first response event (`:354-358`).

**Example** from `test_service_both_sides_make_one_call` (`X/test/test_tracker.py:84-95`): stamps 10.0 and 10.31 on
the client, 20.0 and 20.3 on the server. The panel shows `Round trip (client clock) 310.0 ms` and `Server work (server
clock) 300.0 ms`. The two clocks are 10 s apart in the test, and neither number is hurt, because each subtraction
stays on one clock.

**What each end gives** (`X/README.md:289-294`):

| Introspection on at | Call shown | Steps seen | Timing |
|---|---|---|---|
| Server only | yes | received, responded | server work |
| Caller only | yes | sent, response received | round trip |
| Both | yes | all four | both |
| Neither | no | | |

### 3.10 Slow and stuck calls

**What the user sees.** A spin box `Slow after` (default 5.0 s, range 0.1 to 3600.0 s, step 0.5;
`P/flow_widget.py:56`, `:218-227`). A running call past the limit gets a red row background; its link turns red; the
timeline gets one line `Slow: running over 5 s`. A finished call that took longer keeps a red duration.

**Mechanism.** Every 0.25 s `_slow_update` (`P/flow_widget.py:552-554`, `:632-653`) tests each running op with
`_is_slow`: `not op.partial and op.duration(now) > limit` (`:775-776`). `_slow_logged` keeps the line to one per call
(`:648-650`). Changing the limit restyles every row at once (`:787-794`).

**Failure point.** A call whose response event was lost (best effort) never ends, so it reads slow for ever.

### 3.11 Statistics

**What the user sees.** The tab `Statistics`, one row per action or service name, with columns `Action / service`,
`Kind`, `Calls`, `Running`, `OK`, `Canceled`, `Failed`, `Slow`, `Avg`, `p95`, `Max` (`P/flow_widget.py:61-67`). A
header click sorts; a double-click on a row puts the name into the filter (`:310-314`).

**Mechanism.** `CallStats` per name (`P/tracker.py:117-149`): counters `calls`, `ok`, `canceled`, `failed`, and
`durations`, an ordered map of op uid -> seconds capped at `MAX_SAMPLES` = 5000. `_new_op` counts a call (`:364-365`),
`_finish` counts the outcome and records the duration unless the op is `partial` (`:467-480`). `timing(slow_limit)`
sorts the durations and takes the nearest-rank 95th percentile, `values[max(0, ceil(0.95 * n) - 1)]` (`:146`), so
with few samples p95 is never below the average. The tab refreshes at most once a second and only while shown
(`P/flow_widget.py:654-655`, `:878-881`). Statistics survive pruning and reset on `Clear`
(`X/test/test_tracker.py:205-213`).

**Example** from `test_statistics_count_outcomes_and_timings` (`X/test/test_tracker.py:188-202`): four `/main_task`
goals: 2.0 s succeeded, 0.5 s canceled, 6.0 s aborted, one still running. The row reads `Calls 4`, `Running 1`, `OK
1`, `Canceled 1`, `Failed 1`, `Slow 1` (limit 5 s), `Avg 2.83 s`, `p95 6.00 s`, `Max 6.00 s`.

### 3.12 Filters, focus, pause

| Control | Effect | Where |
|---|---|---|
| Text field `Filter by action, service or node name` | Hides tree rows, timeline rows and flow links that do not contain the text | `P/flow_widget.py:190-194`, `:510-514`, `:819-822` |
| `Show:` list: `All calls`, `Running`, `Succeeded`, `Canceled`, `Failed`, `Slow`, `Problems` | Filters tree and timeline by result; `Problems` = canceled, failed or slow. A parent stays while a child matches | `P/flow_widget.py:58-60`, `:824-835` |
| Click a node in `Flow` | Only calls that node made or served; amber border; other nodes and links fade to 22%; a chip `Node: name ✕` clears it. A drag does not focus | `P/flow_widget.py:797-808`; `P/flow_scene.py:185-191`, `:598-615` |
| `Only links with traffic` | Hides links that never carried a call | `P/flow_widget.py:195-198`, `:507-509` |
| `Log every feedback` | Shows the `verbose` timeline lines | `P/flow_widget.py:199-200`, `:626-628` |
| `Pause` / `Resume` | Freezes the display; events keep collecting in the queue | `P/flow_widget.py:173-177`, `:533-536` |
| `Clear` | Forgets every call and all statistics | `P/flow_widget.py:1031-1047` |

Statistics ignore the filters (`X/README.md:197-198`). rqt keeps the filter, the `Show` choice, the slow limit, the
replay speed and the splitter sizes between sessions (`P/flow_widget.py:1059-1097`).

### 3.13 Record and replay

**What the user sees.** `Record` / `Stop recording`, the label `Recording: 12.3 s, 456 events`, `Replay last
recording`, `Open…`, `Save copy…`. In replay a second row: a back-to-start button, `Play`, `Step`, `Speed` (`0.1×`,
`0.25×`, `0.5×`, `1×`, `2×`; default `0.25×`), `Skip quiet time`, a slider, a time label, `Back to live`
(`P/flow_widget.py:333-408`).
The tree title reads `Call tree (replay)`.

**Mechanism.**

- A `Recording` (`P/recorder.py:49-108`) keeps the **raw event tuples** and the `GraphSnapshot`s seen, not the UI
  state. Replay feeds them into a fresh `Tracker`, so replay shows what live showed (`P/recorder.py:3-6`).
- Recording starts by storing one synthetic event per call already running, so the replay starts with them and their
  children find their parent (`P/flow_widget.py:1106-1129`).
- `add_graph` stores a graph only when it differs from the last (`P/recorder.py:71-76`). `MAX_EVENTS` = 500 000; at
  the limit recording stops (`:18`; `P/flow_widget.py:568-570`).
- File: one compact JSON object with `format` `rqt_execution_flow.recording`, `version` 1, `start`, `end`, `graphs`
  (`[t, graph]` pairs) and `events` (`P/recorder.py:16-17`, `:84-94`). `load` refuses another `format` and a newer
  `version` (`:100-103`). Autosaved as `flow_YYYYMMDD_HHMMSS.flowrec.json` under `$ROS_HOME/rqt_execution_flow/
  recordings/` (`P/flow_widget.py:52-54`, `:1148-1154`).
- `Player` (`P/recorder.py:111-169`): `advance_to(t)` returns every graph and event up to `t`, a graph before events
  of the same time; `step()` jumps to the next event. A seek backwards resets the tracker and replays from the start
  (`P/flow_widget.py:1258-1269`).
- `Skip quiet time`: while nothing runs and no packet flies, a gap over `QUIET_GAP` = 0.4 s to the next event is
  jumped to 0.1 s before it (`P/flow_widget.py:55`, `:597-602`).
- Live events are thrown away during replay (`P/flow_widget.py:572-578`). `Back to live` rebuilds the display and
  calls `rebaseline`, so running goals come back and old results do not (`:1226-1238`; `P/monitor.py:190-198`).

**Example** from `X/test/test_recorder.py:5-14`: a recording that starts at 100.0 with one graph and three events at
101.0, 101.5 and 102.0. `advance_to(101.2)` returns `graph`, then the first event, and `offset` reads 1.2.

**Trade-offs.** Recording raw events instead of UI state costs a full replay on each backward seek but keeps the file
format independent of the UI. A recording is one JSON document, written only at stop: a crash loses it. Payload texts
(`request`, `response`, feedback YAML) go into the file.

### 3.14 Problem warnings

One warning at a time, in this order (`P/flow_widget.py:449-481`):

1. `N node name(s) are used by more than one node: ...` (red). Found when `get_node_names_and_namespaces` returns one
   full name twice (`P/monitor.py:105-110`).
2. `Can't load N message type(s). Source the workspace that defines them, then restart.` (red). The plugin imports
   each action's and each `_Event` type in Python (`P/monitor.py:61-69`, `:172-185`).
3. `N service(s) have introspection off, so their calls are invisible` (amber): services with a server and no
   `_service_event` topic (`P/flow_widget.py:443`).

### 3.15 The introspection helper

`enable_service_introspection(node)` turns introspection on for every client and service of an rclpy node, with
`CONTENTS` or `METADATA` (`P/introspection.py:37-55`). The user must import it in their own node, or write the C++
call per client and service (`X/README.md:247-282`). Jazzy has no parameter or environment variable for it
(`X/README.md:234-236`).

### 3.16 The demo

`ros2 run rqt_execution_flow execution_flow_demo` starts four nodes in one process on a `MultiThreadedExecutor` with 8
threads (`P/demo.py:171-177`). The orchestrator loops over `SCRIPT` = succeed (order 8), cancel after 3.0 s (order
10), succeed (order 6), abort (order 1) (`P/demo.py:139`, `:161-163`). `main_task_server` calls `/get_data`, then sends
a `/sub_task` goal and forwards a cancel to it (`P/demo.py:100-133`). `sub_task_server` calls `/get_data` every third
step (`:77-78`). So one loop shows nesting, a shared service, a cancel chain and an abort.

## 4. What roslurk has today

| Feature | roslurk today | Where |
|---|---|---|
| 3.1 Who serves and who calls | **Has it**, with no node: `assemble` builds each `Service` and `Action` from discovery. One difference: a feedback subscriber counts as an action client | `src/roslurk/assemble.py:46-77`, the client rule at `:55-58` and `:71-72`; `src/roslurk/model.py:104-117`; SPEC-snapshot, Assembly rules, rule 6 |
| 3.2 Goal status and feedback | **None.** The hidden action topics never reach `snapshot.topics`, so `admit` answers `no_writer` for them | `src/roslurk/assemble.py:53-59`; `src/roslurk/budget.py:97`; SPEC-observer, Out of Scope: "taps on services, actions" |
| 3.2 Service events | **None.** `S/_service_event` is in the snapshot as an infrastructure topic, but `set_taps` drops its type, which holds no `/msg/`; the built-in message set holds no `_Event` type (checked: 0 of 840) | `src/roslurk/query.py:42-49`; `src/roslurk/dds_taps.py:167`; `src/roslurk/zenoh_observer.py:371` |
| 3.2 Sent time of a message | **None.** A tap stamps each sample with its poll time; the sample header holds no time | `src/roslurk/dds_taps.py:223-231`; `src/roslurk/messages.py:141-149`; wishlist `message-age` |
| 3.3 Caller of one call | **Has part:** who *can* call, from discovery. Missing: who *did* call | `src/roslurk/model.py:104-117` |
| 3.4 Nesting | **None.** `graph` and `path` walk static links; an action is a link, a service is not | `src/roslurk/trace.py:76-95`; ADR-081 |
| 3.5 Call tree | **None** | |
| 3.6 Flow view and roles | **Has it in another form:** cards and lines; an action line is dashed; services are not drawn. The node panel lists `action server` and `action client` entries. Missing: role marks on the card | ADR-043, ADR-021; `web/src/cards.ts:194-196`, `:272-275`; `web/src/InspectPanel.tsx:189-190` |
| 3.6 Running count on a link | **None** | |
| 3.7 Packets | **None** | |
| 3.8 Event timeline | **Has part:** a timeline of graph changes. Missing: call events | SPEC-web R813 to R822; `web/src/timeline.ts:202` |
| 3.9 Details | **Has part:** the action panel shows type, servers, clients and the goal, result and feedback layouts. Missing: any live goal or call | `web/src/InspectPanel.tsx:234-243`; `web/src/facts.ts:202-211`; R1043 |
| 3.10 Slow calls | **None.** The nearest thing is the page's own `silent` finding, which also needs a tap | `web/src/doctor.ts:231`; ADR-075 |
| 3.11 Statistics | **Has part:** rate, bytes per second and mean size per tapped topic. Missing: anything per call | `src/roslurk/rates.py:19-50` |
| 3.12 Filters and focus | **Has part:** search, select-to-light with `focus` `highlight` or `fade`, the topic table's filter terms. Missing: a filter by call result, "only links with traffic" | `web/src/lights.ts:23`; `web/src/settings.ts:24`; `web/src/topicRows.ts:63-64`; ADR-137 |
| 3.13 Record and replay | **Has part:** `serve --record FILE` writes one `frame` line per graph snapshot, flushed per line; `serve --from FILE` scrubs it; arrow keys step. Missing: any message or call in a recording; play at a speed | `src/roslurk/server.py:517-541`, `:544-555`; `src/roslurk/feed.py:178-208`; `web/src/timeline.ts:152`; ADR-087 |
| 3.14 Duplicate node names | **Has it:** `doctor` check `duplicate` | `src/roslurk/doctor.py:108`; ADR-070 |
| 3.14 Types that do not load | **Not needed:** definitions come from `--msgs`, a built-in set and the page bundle | ADR-054, ADR-065 |
| 3.14 Introspection off | **None** | |
| 3.15 Helper for user nodes | **None, and out of reach:** roslurk ships no ROS package | `tasks/plan.md`, Parked |
| 3.16 Demo | **Has part:** `demo` and `demo-amr` scenario addresses; the bench has `fibonacci_action_server` and `add_two_ints_server`. Missing: a nested-call scenario | ADR-138; `tests/slow/bench.py:204-205` |

## 5. Absorption plan

### 5.0 The cheapest form first

Sections 5.2 to 5.9 are the form that costs the watched system least: one tap per click. Section 5.10 is the
whole-system form. Four facts shape both.

1. **The hidden topics are ordinary `rt/` topics.** A tap can read them: its reader matches by name and reads bytes
   (`src/roslurk/dds_taps.py:67-85`). A best-effort, volatile reader matches the reliable, transient-local status
   writer, because a reader may ask for less than the writer offers. So the tap mechanism of ADR-052 already fits; two
   "out of scope" lines leave it out today (SPEC-observer, Out of Scope; SPEC-web, Out of scope: "messages of services
   and actions").
2. **The page gets one topic's newest sample, 10 times a second** (`src/roslurk/server.py:77`, `:481-502`). That is
   enough for a status message, which holds the state of every live goal. It is not enough for service events, which
   are a stream: a skipped sample is a lost call.
3. **The page decodes; the server forwards bytes** (ADR-053). So the call logic belongs in TypeScript in the page.
   The plugin's `tracker.py` is pure and has no ROS import, so its rules port as ideas, not as code.

4. **roslurk may call a service by hand** (ADR-155: one request per press of Call in a page; in work, not
   committed). That work adds no reader on any hidden topic, so it changes nothing below. It takes the names
   `calls.py`, `calls.ts`, `CallStore`, `call` and `reply`, so this plan uses other names: `call-watch` for the
   slice and `serviceEvents.ts` for the page module. Its call block sits in the `serves` and `calls` entries of a
   node's panel (R1148 in the uncommitted SPEC-web); `service-events` puts its list in the same entries.

The cost on the watched system, compared:

| | rqt_execution_flow | roslurk with `goal-status` |
|---|---|---|
| Node | 1 | 0 |
| Readers | 2 per action and 1 per introspected service, always | 1 on the selected action's status topic, while it is selected |
| Reliability | status reliable, the rest best effort | status reliable and latched (DDS) or one query (Zenoh), the rest best effort |

### 5.1 Order

| Rank | Name | Wish | Size | Needs |
|---|---|---|---|---|
| 1 | `goal-status` | Click an action: see its goals, each with id, status, start and duration | S | nothing |
| 2 | `message-age` (wishlist row) | The sample header carries the time the message was sent | S | nothing |
| 3 | `call-stats` | Under the goals: calls, running, ok, canceled, failed, average, p95 and slowest | S | 1 |
| 4 | `slow-call` | A goal that runs longer than a limit turns red and becomes a page finding | S | 1 |
| 5 | `calls-visible` | Each service says whether its calls can be watched, from discovery alone | S | nothing |
| 6 | `service-events` | Click a service: see each call with its exact caller and two timings | M | 2, 5 |
| 7 | `call-tree` | Select a node: see the calls it serves and makes, nested under the goal it was executing | M | 1, 2, 6 |
| 8 | `action-watchers` | A node that only listens to an action's feedback is not drawn as its client | S | owner's answer |

Ranks 1 to 4 make a slice of their own; a name such as `goals` fits. Ranks 5 to 7 make a second one, such as
`call-watch`. The owner picks the names.

### 5.2 `goal-status`

In the specs: SPEC-web R320 and R1200 to R1202 (Goals), SPEC-observer R1206 to R1208, SPEC-snapshot R1209, ADR-160 and ADR-161.

### 5.3 `message-age`

In the specs: SPEC-web R1205, SPEC-observer R1208, SPEC-snapshot R1209, ADR-161.

### 5.4 `call-stats`

In the specs: SPEC-web R1203.

### 5.5 `slow-call`

In the specs: SPEC-web R1204 and R604.

### 5.6 `calls-visible`

**Wish.** Each service says whether its calls can be watched, from discovery alone.

**Mechanism.** A service `S` has introspection on when the snapshot holds a topic `S/_service_event` with a publisher;
that publisher's node is the end that turned it on (server, client or both). This is a pure function of the
snapshot: no tap, no schema change. The plugin uses the same test (`P/monitor.py:141-147`). Show it in the node
panel's `serves` and `calls` entries (`web/src/facts.ts:34`) as `calls visible (server side)` or `calls not visible:
introspection is off in this node`, and as one line in `roslurk show SERVICE`. The README gets the two snippets a
user needs to turn it on.

**Known wrong cases.** The rule assumes the event writer exists only while introspection is on. Not checked in the
`rcl` source. Humble has no service introspection, so every Humble service reads "not visible".

**Spec.** SPEC-web, Inspect panel (next free R id); SPEC-cli, `show` (next free R id). **Tests.** F: a snapshot with
and without the event topic gives the two texts in `show`. W: `panelFacts` carries the flag. S: `add_two_ints_server`
on the bench reads "not visible" (it turns nothing on). **Size.** S. **Slice.** `call-watch`.

**Open question.** Is the line worth showing before `service-events` exists? Recommendation: build both in one slice.
Alone it only tells the user that another tool could watch.

### 5.7 `service-events`

**Wish.** Click a service: see each call with its exact caller, its sequence number, two timings and, when the node
sends them, the request and the response.

**Mechanism.**

1. **Name.** Services have no canvas element (ADR-021). A click on a `serves` or `calls` entry of the node panel
   selects the service, and `inspect` names `S/_service_event`. The topic is in the snapshot with a publisher, so
   `admit` passes it.
2. **Tap type.** Relax the test `"/msg/" in spec.ros_type` (`src/roslurk/dds_taps.py:167`;
   `src/roslurk/zenoh_observer.py:371`) so a type that ends in `_Event` passes. `names.dds_type`
   (`src/roslurk/names.py:35`) already spells `pkg::srv::dds_::X_Event_`.
3. **Every event, not the newest.** Add `stream: bool` to `TapSpec` (`src/roslurk/observer.py:41`). A stream tap
   keeps a bounded queue of `(received, sent, seen, bytes)`, 256 entries, oldest dropped and counted. `send_samples`
   (`src/roslurk/server.py:481-502`) sends each in order, with `missed` in the header when the queue dropped some. An
   event over 64 KiB is counted and not sent.
4. **Definition.** The built-in set has `service_msgs/msg/ServiceEventInfo` for Jazzy, Kilted and Lyrical, and each
   `X_Request` and `X_Response`, but no `X_Event`. The server builds the text of `X_Event` from them: `info`, then
   `request` and `response`, each a sequence of at most one. This layout is taken from how the plugin reads the
   message (`P/monitor.py:246-254`) and from memory of the ROS generators; a test must check it against a real
   install (below).
5. **Caller.** The page needs gid -> node for the endpoints of the DDS topics `rq<S>Request` and `rr<S>Reply`.
   The snapshot keeps
   node ids per service, not endpoint ids (`src/roslurk/model.py:104-109`); the raw graph has both
   (`src/roslurk/model.py:19-39`). Send a new message, `callers`, after such an `inspect`: for the selected service,
   each endpoint's id, node and role. A new message type has its own schema number (ADR-089) and leaves the snapshot
   alone. roslurk reads these ids from discovery itself, so it needs no graph call and no retry timer, unlike
   `P/monitor.py:259-284`.
6. **Page logic.** A pure `serviceEvents.ts`. Key = `(client_gid, sequence_number)` (`P/tracker.py:313`). Merge up to
   four events. `start` = the earliest event time; status = the highest code seen; done at code 2 or 3; a call first
   seen at code 2 or 3 has no start and shows `?` (`P/tracker.py:326-358`).
7. **Timings.** `round trip (client clock)` = stamp 3 less stamp 0. `server work (server clock)` = stamp 2 less
   stamp 1. Never subtract across the two.

**Known wrong cases.**

| Case | Effect |
|---|---|
| A response event is lost (best effort) | The call reads running until the page gives up; mark it `no response seen` after `slowAfter` |
| Introspection on at one end only | Two of the four steps and one of the two timings |
| The gid in the event is not the endpoint id roslurk reads | No exact caller; fall back to the service's `clients`, marked `one of N`. Untested on Fast DDS, Cyclone DDS and Zenoh; on Zenoh roslurk makes its ids from session ids, so a miss is likely |
| A short-lived caller has left the graph | `caller left` |
| More than 256 events between two rounds of 0.1 s | Dropped, and counted in `missed` |
| `CONTENTS` events of a large request | Over 64 KiB: counted, not shown |
| The user presses Call in the page (ADR-155) | Deduced, untested: that call shows in the list, and its caller is in no graph, because roslurk has no node. The page knows the time of its own press and can mark the row |
| Humble | No service events at all |

**Spec.** SPEC-snapshot: the `callers` message and the `stream` sample rule (next free R ids). SPEC-observer, Topic
taps: stream taps and the `_Event` type. SPEC-web: the service block, `serviceEvents.ts`, the outbox kind (next free R
ids).

**Tests.** F: a stream tap hands over every sample in order and counts drops. F: `callers` lists the request writer
and reply reader of each client with its node. F: the built text of `X_Event`. W: `serviceEvents.ts` on the four events
of `X/test/test_tracker.py:86-89` gives one call, 310.0 ms and 300.0 ms. W: events out of order keep the real duration
(`X/test/test_tracker.py:115-122` as the model). S: a bench node with introspection on (a new bench node, since
`add_two_ints_server` turns nothing on): the page-side hash of the built `X_Event` text equals the announced hash; the
gid of an event resolves to the client's node on Fast DDS and on Cyclone DDS. H: the owner looks at a real service.

**Size.** M. **Slice.** `call-watch`. **ADRs.** ADR-052 (read as in 5.2), ADR-053 (kept), ADR-089, ADR-108 (a new frame
kind in the outbox), ADR-021.

**Risks.** The every-sample path is new: it needs its own cap and back-pressure rule, and one slow page must not hold
the tap thread. The S test needs a bench node that roslurk's bench does not have.

**Open questions.**

1. Forward every event to the page, or decode the fixed 40-byte head of the event on the server and send a small
   JSON message? Recommendation: forward. The second way is less traffic but amends ADR-053.
2. Show request and response contents? Recommendation: yes, as for any topic message a click shows today.
3. Which bench node turns introspection on? Recommendation: a small C++ or Python node in `tests/slow/`, started only
   by this slice's tests.

### 5.8 `call-tree`

**Wish.** Select a node: see the calls it serves and makes, nested under the goal it was executing.

**Mechanism.**

- **Scope by node.** The plugin watches the whole system. roslurk watches what one node touches: the status topics of
  the actions it serves (the parents) and of the actions it calls, and the event topics of the services it calls and
  serves. All of them are named by the page, so ADR-052 holds.
- **Protocol.** `inspect` names one topic. Add a page message `follow` with at most 32 hidden call topics. They count
  inside the rate caps and the reader cap, like window topics, and each is a stream tap (5.7).
- **Rule.** A pure `tree.ts` over the rows of `goals.ts` and `serviceEvents.ts`. For a new op with caller `C`: the
  candidates are the running ops whose server is `C`; the parent is the one that started last; the row says
  `inferred`. When an op appears late, each root whose caller is its server and whose start lies inside its life moves
  under it. This is the rule of `P/tracker.py:427-437` and `:387-407`, written again.
- **Times.** Starts come from `sent` stamps and `goal_info.stamp`. Two hosts mean two clocks: when the newest `seen -
  sent` of the two writers differ by more than 5 s, the page does not nest across them and says why.

**Known wrong cases.** Every row of the table in 3.4. Also: an action goal has no exact caller, so a goal reached
through an action with two possible clients has none, and its subtree hangs under no parent.

**Spec.** SPEC-snapshot (the `follow` message), SPEC-web (the tree, the scope rule, the budget rule): next free R ids.

**Tests.** F: `follow` is read strictly, as `watch` is; a 33rd name is refused. F: followed topics count in `used`.
W: the four events of `X/test/test_tracker.py:26-29` give the tree of 3.5. W: the late-parent case of
`X/test/test_tracker.py:164-175`. W: two goals on one node: the newest is the parent, marked `inferred`. B: a
scenario with the demo's four nodes. S: nested bench nodes; one more subscription per followed topic, none 10 s
after. H: the owner compares the tree with what the stack did.

**Size.** M. **Slice.** `call-watch`. **ADRs.** ADR-052, ADR-055 (a new kind of counted topic), ADR-056 (a new page
message).

**Risks.** The inference is a guess that looks like a fact in a tree. Every inferred link must say so.

**Open questions.**

1. May a page ask for the samples of several hidden topics at once? With what cap? Recommendation: yes, 32, inside
   the caps.
2. Guess an action's caller as the plugin does, by "the only busy candidate"? Recommendation: no guess by default;
   list the candidates.

### 5.9 `action-watchers`

**Wish.** A node that only listens to an action's feedback is not drawn as its client.

**Today.** An action's `clients` are its feedback subscribers and its `send_goal` clients
(`src/roslurk/assemble.py:55-58`, `:71-72`; SPEC-snapshot, Assembly rules, rule 6). So a monitor that subscribes to
feedback gets an action line and a `graph` link. The plugin counts only nodes with a `send_goal` client
(`P/monitor.py:124-131`).

**Mechanism.** In `assemble`, add a node to `clients` only for a `send_goal` client. A feedback subscriber with no
such client stays out. The wire schema does not change; the content of `clients` does.

**Known wrong cases.** roslurk's rule today matches what ROS itself lists, by the plugin's own comment. A user who
compares with `ros2 action info` sees one client fewer.

**Spec.** SPEC-snapshot, Assembly rules, rule 6, edited in place. **Tests.** F8 changes: a feedback subscriber alone
is no client (`tests/test_assemble.py:132-158` is the test to extend). **Size.** S. **Slice.** `goals`.

**Open question.** Follow ROS's listing or the stricter rule? Recommendation: the stricter rule, only if the owner has
seen a watcher drawn as a client on a real system. Otherwise leave it.

### 5.10 The whole-system form (open since the scope limits went)

Sections 5.2 to 5.9 were written when a tap needed a page to name its topic and had to be best effort. Neither holds
now (ADR-052 states what is built, not a limit). Four changes follow. None is built or tried.

| Name | Change | What it fixes | Cost on the watched system | Size |
|---|---|---|---|---|
| `status-latched` | In the specs: SPEC-observer R1206 (DDS) and R1207 (Zenoh), SPEC-web R1200, ADR-160 | | | |
| `calls-everywhere` | `serve` taps every action's status topic and every `_service_event` topic in the snapshot, with no click | `call-tree` covers the system and needs no `follow` message; `call-stats` becomes a table of all actions; a slow goal is a finding on any action, not only the selected one | One reader per action and one per introspected service, always: 50 actions and 100 introspected services give 150 readers of the 200 the budget allows (`CONSTRAINTS.md`, Rate budget) | M, replaces the `follow` part of 5.8 |
| `calls-cli` | `roslurk calls [NAME]` prints one line per goal and call as it happens, as `watch` does for graph changes | The view works over SSH and in CI, where no page is open | The same readers, for the life of the command | S after `goal-status`, plus a decoder |
| `calls-recorded` | `serve --record` also writes each status and event sample; `--from` replays the goals block and the tree | A past run shows what was executing when a node died, beside the graph the timeline already shows | None beyond the taps | M |

**Mechanism notes.**

- `status-latched`: SPEC-observer R1206 and R1207.
- `calls-everywhere`. The server, not the page, picks the topics: the helper of 5.2 step 2 already lists one status
  topic per served action; add the `_service_event` topics with a publisher. They count inside the reader cap.
  Status topics send only on a change, so the rate caps hardly move; a `_service_event` topic with `CONTENTS` copies
  every request and response, so it counts against `--rate-bytes`. `--no-subscribe` opens none.
- `calls-cli`. The page decodes today and the server forwards bytes (ADR-053). A command needs a decoder in Python:
  `GoalStatusArray` has a fixed layout (a sequence of 16-byte id, stamp, one status byte), about 20 lines. Service
  events need the head only (`ServiceEventInfo`) unless the request text is wanted. This also opens the parked "Topic
  rates in the CLI" (`tasks/plan.md`, Parked; ADR-034 as it reads now).
- `calls-recorded`. A recording is one `frame` line per snapshot today (`src/roslurk/server.py:517-541`; ADR-087).
  Add a `call` line kind with the sample's time, topic and bytes. Keep the plugin's rule: record raw events, not the
  drawn state, and rebuild the tree on replay (`P/recorder.py:3-6`). Request and response texts then travel in the
  file, as they do in the plugin's (section 3.13).

**Spec.** SPEC-observer, Topic taps: the `latched` reader and taps the server names. SPEC-web: the table of all
actions, the system-wide tree, the budget rule. SPEC-cli: `calls`. SPEC-snapshot: the recording line. `CONSTRAINTS.md`:
the row "Named topics only" names one best-effort subscription per named topic; it changes with `status-latched` and
`calls-everywhere`.

**Tests.** S: with `calls-everywhere` on, the watched system shows one more subscription per action status topic and
no node; with it off, none. S1200 and S1201 cover `status-latched`. F:
`calls` text for the four events of `X/test/test_tracker.py:26-29`. F: a recording with `call` lines replays to the
same tree. C: the cost of 150 readers on the bench, in CPU and bytes a second.

**Questions for the owner.**

1. Is `calls-everywhere` on by default, or a setting (`calls`), or a flag of `serve`? Recommendation: a page setting,
   off at first, like `services`. Turn it on by default once the C test shows the cost on z1.
2. Build 5.2 to 5.9 first and widen after, or go straight to the whole-system form? Recommendation: `goal-status`
   with `status-latched` first (S, useful alone), then `calls-everywhere`; skip the `follow` message of 5.8.

## 6. Graded on merit, not taken

No row here cites a rule. Each is weighed on use and cost.

| Idea of the plugin | Where | Why not |
|---|---|---|
| A node of its own, and the rclpy graph API | `P/flow_widget.py:145-147`; `P/monitor.py:105-118` | roslurk's discovery reader gives more with no node: QoS, endpoint ids, no 1.5 s poll, no ROS install (ADR-006) |
| A helper that user nodes import to turn introspection on | `P/introspection.py:37-55` | roslurk ships no ROS package and edits no user code. A README hint with the two snippets does the job |
| Turn messages into YAML text on the backend | `P/monitor.py:72-78` | The page decodes (ADR-053). `calls-cli` adds a small decoder for two fixed types, not a general one |
| The busy-caller guess (3.3) | `P/tracker.py:447-457` | A wrong name is worse than `one of N` |
| The silent fall-back to arrival time (3.2) | `P/monitor.py:45-54` | Keep the 5 s threshold, show the fact |
| Copy the tracker | `P/tracker.py` | See section 7: write each rule again in TypeScript |
| Packet animation and `PacketScheduler` (3.7) | `P/schedule.py` | A visual choice; it goes to the owner as one tick box on real data (`tasks/wishlist.md`). With `calls-everywhere` the data for it exists. Keep the lesson: when the picture is slower than the system, order by cause |
| The plugin's layout (3.6) | `P/flow_scene.py:539-573` | roslurk has ELK and flow columns (ADR-045, ADR-047) |
| Replay at a speed, `Skip quiet time` (3.13) | `P/flow_widget.py:597-602` | roslurk's timeline steps from mark to mark (SPEC-web R814, R815). Worth a second look once `calls-recorded` exists |
| Role stripes and tags (3.6) | `P/flow_scene.py:44-56` | The node panel lists the roles; `colourBy` has four values already (`web/src/settings.ts:13`). A tick-box candidate at most |
| `Only links with traffic` (3.12) | `P/flow_widget.py:195-198` | For topics, the table's `rate>0` filter term likely covers it (`web/src/topicRows.ts:63-64`; not tried) |

## 7. Licence

- rqt_execution_flow is Apache-2.0 (`X/package.xml:13`, `X/setup.py:21`; `X/LICENSE` has 202 lines and was not read
  line by line). The clone has no `NOTICE` file.
- roslurk is Apache-2.0, proposed (ADR-100). The two licences are the same, so a copy would be lawful with the
  notices Apache-2.0 asks for: keep the copyright and licence notices and mark changed files.
- roslurk's own rules: ADR-004 forbids copying from `ros2graph_explorer` only. `THIRD_PARTY_NOTICES.md` is generated
  by `tools/build_notices.py` and "names every one" of the works a wheel holds (`THIRD_PARTY_NOTICES.md:3-5`); a fast
  test checks it (ADR-100). `NOTICE` lists the kinds of bundled work. A copied file would need a new entry in the
  generator and in `NOTICE`. `tools/build_notices.py` was not opened here.
- **Plan: copy nothing.** Everything in section 5 is an idea of about ten lines: the parent rule, the adoption rule,
  nearest-rank p95, the 5 s threshold, same-clock subtraction, the `send_goal` test for a client. The call logic is
  written in TypeScript in the page (ADR-053), against roslurk's own decoded messages, so it is a new implementation,
  not a port. No notice is needed for that.
- This page quotes six short blocks of the plugin, each with file and lines, as the house notes do.
- One question for the owner: is a line-by-line port of a function from Python to TypeScript a copy? Recommendation:
  treat it as one, and do not do it. Write each rule from its description in this page and from the tests' cases.

## 8. Sources checked

Read in full, at `99062e3`:

- `X/README.md`, `X/CHANGELOG.rst`, `X/package.xml`, `X/plugin.xml`, `X/setup.py`, `X/setup.cfg`, `X/.gitignore`.
- `P/tracker.py`, `P/monitor.py`, `P/schedule.py`, `P/recorder.py`, `P/introspection.py`, `P/flow_widget.py`,
  `P/flow_scene.py`, `P/plugin.py`, `P/main.py`, `P/demo.py`. `P/__init__.py` is empty.
- `X/test/test_tracker.py`, `X/test/test_schedule.py`, `X/test/test_recorder.py`.
- `X/docs/screenshot.png` (the 0.1.0 window, with `Hide finished`) and `X/docs/statistics.png` (the 0.2.0 window),
  both looked at.

Read in roslurk, at `1ecae8b`:

- In full: `START-HERE.md`, `CONSTRAINTS.md`, `DECISIONS.md`, `spec/capability-map.md`, `tasks/plan.md`,
  `tasks/wishlist.md`; `src/roslurk/rates.py`, `budget.py`, `dds_taps.py`, `messages.py`, `feed.py`, `trace.py`,
  `assemble.py`, `names.py`, `observer.py`; `web/src/watch.ts`.
- In part: `src/roslurk/server.py:300-720`, `zenoh_observer.py:296-470`, `model.py:60-160`, `query.py:30-60`,
  `definitions.py:36-56`; `web/src/samples.ts`, `InspectPanel.tsx:228-262`; `tests/test_assemble.py:128-200`;
  SPEC-web (Server, Inspect panel, Timeline strip, Messages and rates, Timeline, Out of scope, Open questions);
  SPEC-observer (Topic taps, Out of Scope, Open Questions); SPEC-snapshot (Assembly rules, Inspect messages, History
  and recordings); SPEC-cli (the first lines of Trace); `tasks/todo.md` (Task 240).
- By search only: the other files of `web/src/` and `src/roslurk/` cited above, each at the cited lines.
- The uncommitted work for ADR-155, read with `git diff` in part: `DECISIONS.md`, SPEC-observer, SPEC-web,
  SPEC-snapshot. It is unfinished and may change; `src/roslurk/calls.py` and `tests/test_calls.py` were not opened.
- `src/roslurk/ros_msgs.json.gz`, read with Python: 840 types; it holds `action_msgs/msg/GoalStatusArray`,
  `GoalStatus`, `GoalInfo`, `service_msgs/msg/ServiceEventInfo` and 40 `X_Feedback` parts; it holds no type ending in
  `_Event` or `_FeedbackMessage`.
- The Cyclone DDS Python binding 11.1.0 in the pixi environment: `sub.py:170-200`, `:239`; `internal.py:250-270`.
- The house format: `git show docs-history:docs/research/archive/landscape/ros_graph_debugger.md` and
  `docs-history:docs/research/landscape.md`.

Not checked:

- rqt_execution_flow was never run. No number on this page was measured on it. The scheduler table in 3.7 is hand
  arithmetic.
- `X/docs/demo.gif` was not opened. The clone's `git log` shows one commit; older history was not read.
- No ROS source was opened: `rcl`, `rcl_action`, any RMW, the message generators. So these stay unverified: which gid
  a service event carries; that the `_service_event` writer exists only while introspection is on; how long a server
  keeps a finished goal in the status array; the field layout of `X_Event` and `X_FeedbackMessage`; whether a
  best-effort reader can get stored samples; whether `rmw_zenoh` stamps its samples.
- Nothing in section 5 was built or tried on a bench. No roslurk test was run for this page.
- `tools/build_notices.py`, `SPEC-doctor.md`, `SPEC-scan.md` and most of `SPEC-cli.md` were not read.
