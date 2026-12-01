# The ROS graph tool landscape: what roslurk takes from ten other tools

Written 2026-11-23. Ten tools are cloned in `third_party/`. One reader per repo filled a fixed schema; the full notes
are in [archive/landscape/](archive/landscape/). Every `file:line` cited on this page was opened again by the author of this page,
except where a line says "from the notes". Paths start at the roslurk repository root.

Status: done. Section 1, for the `doctor` spec, was written first; 1.8 adds a check on the owner's z1 sim.

Terms used on this page:

- **Writer** and **reader**: the DDS endpoints behind a ROS publisher and a ROS subscription.
- **Offered** and **requested**: the QoS a writer offers and the QoS a reader requests. DDS matches a pair only when
  the offer is at least as strong as the request for every policy marked "RxO" (requested versus offered).
- **rgd**: `ros_graph_debugger`, the broadest rival. **Insight**: `cyclonedds-insight`. **FDM**: `Fast-DDS-monitor`.
  **GM**: `graph-monitor`, the ROS 2 Graph Working Group's monitor.

## 1. For the doctor spec

### 1.1 The answer in short

- **No tool checks all four planned `doctor` rules.** QoS mismatch: rgd and Insight. Dead ends: rgd and GM. Two
  types on one topic and duplicate node names: only ros2-node-map. rgd, GM and ros2graph_explorer hide the last two:
  they keep the first type and merge nodes by name.
- **The best QoS rule to start from is rgd's** (5 policies, per writer-reader pair, tested), widened to the full DDS
  order that Insight covers. Both have gaps; see 1.2.
- **roslurk's snapshot carries only reliability and durability per endpoint** (`src/roslurk/model.py:89-90`,
  `spec/SPEC-snapshot.md:324-325`). The deadline and liveliness rules need new endpoint fields, so a wire schema
  change.
- **Cyclone gives every RxO policy for both vendors, absent ones filled with DDS defaults.** Measured on bench domain
  71 on 2026-11-23 (1.3). So `doctor` can apply the deadline and liveliness rules from discovery alone, with no
  subscription.
- **Every finding model the tools use is weak in one way.** rgd's ids change every second. Insight names the policy
  but not the values. GM's evidence is a topic name. greenwave keeps the numbers in debug logs only. 1.6 lists what to
  take from each.
- **One trap sits in the Python binding roslurk uses.** `Kind in qos` matches on the policy, not the kind, for kinds
  that take arguments (1.3). Insight falls into it.
- **On the owner's z1 sim the QoS rule finds nothing today; the client rule finds two.** A discovery capture of
  2026-11-19 has 0 mismatched pairs and 0 endpoints with a non-default deadline or liveliness. Two `rviz2` service
  clients have no server, and dead ends are 35 of 56 user topics (1.8).

### 1.2 QoS mismatch: the exact rules

The rule column is the DDS RxO rule, stated from the DDS 1.4 specification (section 2.2.3, the QoS table). That
specification was not opened in this study. "W" is the writer's offer, "R" the reader's request.

| Policy | Incompatible when | rgd (`third_party/ros_graph_debugger/ros_graph_debugger/qos_compat.py`) | Insight (`third_party/cyclonedds-insight/src/dds_access/dds_qos.py`) | In roslurk's snapshot |
|---|---|---|---|---|
| Reliability | W best effort, R reliable | yes, `:39-40` | yes, `:26-29` | yes |
| Durability | W < R, in the order volatile < transient local < transient < persistent | only volatile against transient local, `:41-42` | yes, full order, `:31-34` | yes |
| Deadline | W period > R period; infinite is the largest | yes, `:43-46`; absent counts as infinite (`_longer`, `:24-28`) | yes, `:51-54`, but skipped when either side lacks the policy | no |
| Liveliness kind | W < R, in the order automatic < manual by participant < manual by topic | automatic against manual by topic only, `:21`, `:47-51` | never fires: the binding trap at `:237` maps every kind to automatic | no |
| Liveliness lease | W lease > R lease | yes, `:52-56` | yes, `:71-74` | no |
| Ownership | W kind differs from R kind | no | yes, `:61-64` | no |
| Destination order | W < R, in the order by reception < by source | no | yes, `:76-79` | no |
| Latency budget | W duration > R duration | no | yes, `:56-59` | no |
| Presentation | W access scope < R, or R wants coherent or ordered access and W does not | no | never fires (from the notes: every scope maps to instance) | no |
| Data representation | the writer's first representation is not in the reader's list (XTypes rule) | no | approximate, `:81-87` | no |
| Type name | names differ | not a QoS rule there | `:89-93`; the real XTypes check is a `TODO` at `:90` | yes (`types`) |

What each tool does with a mismatch:

- **rgd** checks every writer against every reader on a topic and writes one evidence line per pair and policy, for
  example `/a -> /b: reliability: publisher best_effort, subscriber requests reliable`
  (`third_party/ros_graph_debugger/ros_graph_debugger/qos_compat.py:60-65`). A mismatch is a `critical` issue
  (`third_party/ros_graph_debugger/ros_graph_debugger/analysis.py:65-82`). It treats 0 and any period of 10^17 ns or
  more as infinite, because Fast DDS and Cyclone encode infinity differently through rclpy
  (`third_party/ros_graph_debugger/ros_graph_debugger/qos_utils.py:39-49`).
- **Insight** checks each new endpoint against every opposite endpoint on its topic and stores `{other GUID: [policy
  ids]}` on both (`third_party/cyclonedds-insight/src/dds_access/dds_data.py:94-111`). The user sees a warning
  triangle and lines such as `DDS_RELIABILITY_QOS_POLICY_ID with <guid>`: no values, no severity. It has no tests.
- **FDM** computes nothing. It shows the `EXTENDED_INCOMPATIBLE_QOS` status that a Fast DDS process reports about
  itself, and ignores the older `INCOMPATIBLE_QOS` kind (`third_party/Fast-DDS-monitor/src/Engine.cpp:1705-1796`).
  Each watched process must opt in with `FASTDDS_STATISTICS`. The Fast DDS 2.14 status list in roslurk's spike
  environment has no extended kind
  (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:77-88`), so FDM likely
  shows no QoS mismatch for Jazzy nodes (untested). Cyclone nodes never report one.
- **ROS itself** grades a pair OK, WARNING ("may not be compatible", when a policy is system default or unknown) or
  ERROR (`/opt/ros/jazzy/include/rmw/rmw/qos_profiles.h:142-152`, `:156-198`). Discovery data always carries real
  values, so WARNING should not arise from discovery.
- **ros2graph_explorer** has no rule. Its "QoS-aware edges" are a text label on the edge
  (`third_party/ros2graph_explorer/ros2graph_explorer/utils/qos.py:9-22`). ros2graph, foxglove's
  `ros2-graph` and vscode-ros2-visualiser show QoS values and never compare them.

### 1.3 Three facts the rules depend on

**Cyclone gives every policy, defaults filled in.** A plain Cyclone participant on bench domain 71 read `rt/chatter`
from the bench's Fast DDS talker and Cyclone listener (script in the session scratchpad, not kept). Both endpoints
showed every RxO policy. Absent ones carried DDS defaults:

```text
pub rt/chatter  vendor 010f (Fast DDS)          sub rt/chatter  vendor 0110 (Cyclone)
  Deadline(deadline=9223372036854775807)          Deadline(deadline=9223372036854775807)
  Liveliness.Automatic(lease_duration=9223372036854775807)   (same)
  Reliability.Reliable(max_blocking_time=100000000)          Reliability.Reliable(max_blocking_time=9223372036854775807)
  History.KeepLast(depth=1)                       History.KeepLast(depth=10)
  Userdata(data=b'typehash=RIHS01_df668c74...;')  Userdata(data=b'typehash=RIHS01_df668c74...;')
```

- 9223372036854775807 ns (2^63 - 1) is infinity in both vendors' entries. Only default values were seen; a Fast DDS
  writer with an explicit infinite deadline was not tested. rgd's "10^17 ns or more is infinite" rule is a cheap guard.
- The Fast DDS writer's `depth=1` is likely Cyclone's default, not the writer's: Fast DDS sends no depth in discovery
  (`spec/SPEC-snapshot.md:324`). History depth is not RxO, so no rule needs it. `doctor` must not flag on it.
- Both entries carry the RIHS01 type hash in user data. roslurk already parses it (`type_hash`,
  `src/roslurk/dds_observer.py:99`). None of the ten tools compares hashes; see 1.4.

**The binding trap.** In the PyPI `cyclonedds` 11.1.0 that roslurk uses, `Qos.__contains__` tests a policy class by
its scope only (`.pixi/envs/default/lib/python3.12/site-packages/cyclonedds/qos.py:776-785`). Kinds that take
arguments are classes, so the test is true for the wrong kind. Run on 2026-11-23:

```text
Policy.Liveliness.ManualByTopic in Qos(Policy.Liveliness.Automatic(lease_duration=10**9))  -> True   (wrong)
isinstance(q[Policy.Liveliness], Policy.Liveliness.ManualByTopic)                         -> False  (right)
Policy.Reliability.Reliable in Qos(Policy.Reliability.BestEffort)                          -> True   (wrong)
Policy.Durability.TransientLocal in Qos(Policy.Durability.Volatile)                        -> False  (right: no arguments)
```

roslurk's `_qos` reads `str(policy)` and so avoids the trap (`src/roslurk/dds_observer.py:342-361`). A `doctor` that
reads liveliness or reliability must do the same or use `isinstance`, with one test per kind.

**Defaults when a policy is absent.** roslurk already applies the DDS defaults: a writer is reliable, a reader best
effort, both volatile (`src/roslurk/dds_observer.py:343-345`). Insight skips a rule when either side lacks the policy,
so it misses the most common deadline mismatch: a reader that requests a deadline from a writer that sets none.

### 1.4 The other wiring rules

| Rule | Tool | Exact condition | Severity | Code |
|---|---|---|---|---|
| Dead sink: readers, no writer | rgd | `subscriber_count and not publisher_count` | warning | `third_party/ros_graph_debugger/ros_graph_debugger/analysis.py:41-53` |
| | GM | `counts.subs > 0 && counts.pubs == 0` | WARN | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:548-568` |
| | vscode-ros2-visualiser | no publisher: dashed topic and a "No publisher." box | none | `third_party/vscode-ros2-visualiser/webview/graph.ts:429`, `:713` |
| Leaf: writers, no reader | rgd | `publisher_count and not subscriber_count`, no exclusions | info | `third_party/ros_graph_debugger/ros_graph_debugger/analysis.py:54-63` |
| | GM | `counts.pubs > 0 && counts.subs == 0` | WARN | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:548-568` |
| Two types on one topic | ros2-node-map | more than one distinct type on a topic; for an action, evidence per `_action/` channel | none | `third_party/ros2-node-map/app/src/graph/anomalies.ts:38-52` |
| Duplicate node name | ros2-node-map | more than one node with one full name | none | `third_party/ros2-node-map/app/src/graph/anomalies.ts:30-37` |
| | vscode-ros2-visualiser | counts nodes that share a full name | none | `third_party/vscode-ros2-visualiser/python/ros_backend.py:1055-1059` |
| Client with no server | rgd | a service or action has clients and no server; parameter services and action internals left out | (from the notes) | `third_party/ros_graph_debugger/ros_graph_debugger/services.py:18-33`, `:63-72` |
| Node gone | GM | a node seen once is not in the current list | ERROR, or WARN for `warn_only_prefixes` | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:412-417` |
| Endpoint with no owner | ros2graph | the graph API names no node for an endpoint; drawn as an "unresolved" node, not a finding | none | `third_party/ros2graph/ros2graph/graph_observer.py:253-260` |

The dead-end rules need exclusions, or nobody reads them at scale (the warning in
[cli-use-cases.md](cli-use-cases.md), section D):

- GM's defaults ignore nodes whose name starts with `/_ros2cli_`, `/dummy`, `/launch_ros_`,
  `/transform_listener_impl_`, `/rqt_` or `/rviz_`. Its dead-end check ignores the topic `/rosout`, the
  types `visualization_msgs/msg/Marker`, `MarkerArray`, `foxglove_msgs/msg/ImageAnnotations` and `SceneUpdate`, and
  treats `/rosbag2_recorder` and `/foxglove_bridge` as if they subscribed to nothing
  (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:14-51`). Apache-2.0.
- Even so, GM's shipped launch file turns the dead-end check off
  (`third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:27-28`). The check is too
  noisy as a WARN.
- rgd has no exclusion, so `/rosout` likely trips its leaf rule on every system (from the notes).
- roslurk's own taps and other bare DDS readers appear as node `_CREATED_BY_BARE_DDS_APP_`. By GM's logic they should
  not count as consumers. roslurk's infrastructure rule ([ADR-022](../decisions/ADR-022-infrastructure-rule.md))
  already hides names with a part that starts with `_`. An observer leaves out only its own endpoints (R11,
  `spec/SPEC-observer.md:526`), so `roslurk doctor` run beside an open `serve` page sees that page's taps as readers.
  They may hide a leaf topic. Untested.
- The names clash. vscode-ros2-visualiser calls a topic nobody subscribes to a "dead sink"
  (`third_party/vscode-ros2-visualiser/webview/graph.ts:113`); GM and foxglove use the term for readers with no
  writer. Name the rules by what is missing: `no-publisher` and `no-subscriber`.

Rules that need rates, so only `serve` can run them inside [ADR-052](../decisions/ADR-052-subscribe-to-named-topics.md)
and [ADR-055](../decisions/ADR-055-rate-budget.md), never the CLI `doctor`:

- **Expected rate, greenwave:** the mean rate of the last 300 intervals leaves `[expected x (1 - p), expected x
  (1 + p)]`; a hit latches ERROR for 5 s
  (`third_party/greenwave_monitor/greenwave_monitor/include/greenwave_diagnostics.hpp:538-578`, `:46`).
- **Deadline as the declared rate, GM:** a writer's Deadline QoS is its promised period; a mean period over deadline
  x 1.1 is WARN, no statistics for 3 s is ERROR (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:468-479`,
  `:650-705`). The rate comes from `rmw_stats_shim`, which each process must load.
- **Stale, vscode-ros2-visualiser:** no message for `max(2 s, 4 x mean period)`
  (`third_party/vscode-ros2-visualiser/python/ros_backend.py:241`).

Rules none of the ten has, which roslurk can run from discovery alone:

- **One type name, two type hashes** on one topic: two builds of one message package. The data is in user data
  (1.3); roslurk parses it already. Whether DDS still matches such a pair was not tested.
- **Endpoint that no node claims** (U17): roslurk's model already keeps `node = None` for it (`src/roslurk/model.py:87`).

### 1.5 graph-monitor: its diagnostics and the `/rosgraph` format

GM is one rclcpp node. It reads the graph through the rclcpp graph API and publishes two topics. Full notes:
[archive/landscape/graph-monitor.md](archive/landscape/graph-monitor.md).

**`/diagnostics`**, every 1000 ms (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:3-7`), one
`DiagnosticStatus` per check:

| Check | Rule | Level |
|---|---|---|
| `nodes` | a node seen once is gone | ERROR; WARN for names in `warn_only_prefixes` |
| `continuity` | dead sinks and leaf topics, with the ignore lists above | WARN |
| `publish_frequency`, `receive_frequency` | only endpoints with a Deadline QoS: mean period > deadline x 1.1, or no statistics for 3 s | WARN, or ERROR when stale |

Evidence is the topic or node name only. One bug: in the frequency checks a WARN summary overwrites an ERROR summary
(`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:673-678`). GM has no QoS check, no type check and no
duplicate-name check: its own comment says the continuity test "does not yet account for QoS mismatch" (`:548`).

**`/rosgraph`** is `rosgraph_msgs/msg/Graph`, now upstream (Jazzy `rosgraph_msgs` 2.0.4 in `/opt/ros/jazzy`):

```text
Graph      Node[] nodes                                       /opt/ros/jazzy/share/rosgraph_msgs/msg/Graph.msg
Node       string name
           rcl_interfaces/ParameterDescriptor[] parameters
           rcl_interfaces/ParameterValue[] parameter_values
           Topic[] publishers, Topic[] subscriptions
           Service[] service_clients, service_servers
           Action[] action_clients, action_servers           Node.msg
Topic      string name, InterfaceType type (name + RIHS01 hash), QoSProfile qos     Topic.msg
QoSProfile uint32 depth; Duration deadline, lifespan, liveliness_lease_duration;
           uint8 history, reliability, durability, liveliness (enum constants)        QoSProfile.msg
```

- The graph is per node, with QoS on each endpoint. roslurk's snapshot is per topic (`spec/SPEC-snapshot.md`).
- GM sends a full message on every graph change, with no rate limit and no diff. The writer is reliable, transient
  local, depth 1 (`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:62`). GM leaves service
  and action fields empty. The message has no timestamp (the pre-0.3 format had one).
- Parameters ride along, so a `robot_description` URDF may make each message large (from the notes).
- `rmw_stats_shim` gives rates without a subscription. It wraps the RMW in each process. Each process must load it
  through a forked `rmw_implementation` built from source. It publishes `TopicStatistics` on `/topic_statistics` once
  a second per node: published period, received period and take age, each with mean, min and max
  (`third_party/graph-monitor/rosgraph_monitor_msgs/msg/TopicStatistic.msg`).

### 1.6 How ros_graph_debugger models an issue, and what the others add

rgd's record (`third_party/ros_graph_debugger/ros_graph_debugger/model.py:170-181`):

```python
@dataclass
class Issue:
    id: str                 # "issue_<kind>_<n>": n counts up within one run, so the id changes every second
    severity: str           # "critical", "warning" or "info"
    kind: str               # the rule, e.g. "qos_mismatch", "no_publisher"
    title: str              # one line, e.g. "/scan has subscribers but no publisher"
    explanation: str = ''   # why it matters
    evidence: list[str]     # free text, e.g. "subscribers: 3", "/a -> /b: reliability: ..."
    suggested_actions: list[str]
    related_nodes: list[str]; related_topics: list[str]; related_frames: list[str]
```

- A 1 s timer reruns all 17 rules from nothing
  (`third_party/ros_graph_debugger/ros_graph_debugger/analysis.py:26-34`). Ids come from a counter per run
  (`analysis.py:401-408`), so the same fault gets a new id each time. The live engine has no deduplication, no
  silencing, no expiry and no hold time.
- The verdict is `critical` if any issue is critical, `degraded` if any is a warning, else `ok`; info never moves it
  (`third_party/ros_graph_debugger/ros_graph_debugger/health.py:14-38`).
- The CI gate `rgd assert` fails on a verdict, a forbidden kind or a rate below a floor, and ignores listed kinds
  (`third_party/ros_graph_debugger/ros_graph_debugger/assertions.py:29-60`). It has `--settle`, `--max-breach` and
  JUnit output (from the notes). Run on its demo: 14 of 40 samples failed and it exited 1; with `--max-breach 0.5` it
  exited 0.
- rgd's own `rgd doctor` only pings the agent (`third_party/ros_graph_debugger/ros_graph_debugger/cli.py:680-682`).

What the other tools add to that model:

| Tool | What it does better | Code |
|---|---|---|
| ros2-node-map | stable id `kind:subject`; status `current` or `recovered` with a `recoveredUntil` time; findings derived from the snapshot alone, so live, file and import give the same result | `third_party/ros2-node-map/app/src/graph/anomalies.ts:3-12`, `:32`; `third_party/ros2-node-map/docs/adr/0002-derive-anomalies-from-snapshot-facts.md:3` |
| greenwave | a hold time: a hit keeps ERROR for 5 s, so a flapping fault stays visible | `third_party/greenwave_monitor/greenwave_monitor/include/greenwave_diagnostics.hpp:46`, `:503-507` |
| FDM | a tree: entity, then kind, then one evidence leaf per other endpoint and policy; two severities, error (cannot talk) and warning (talks badly) | `third_party/Fast-DDS-monitor/src/Engine.cpp:1705-1790` |
| Insight | the evidence key is the other endpoint's GUID, so a finding points at one pair | `third_party/cyclonedds-insight/src/dds_access/dds_data.py:94-111` |

What each does worse: greenwave keeps the numbers behind a hit in DEBUG logs only (`greenwave_diagnostics.hpp:496-501`).
GM's evidence is a name. Insight shows no values. FDM likely keeps a problem listed after it clears (from the notes).

### 1.7 What this suggests for the doctor spec

These were proposals for the `doctor` author. While this study ran, the owner accepted
[ADR-070](../decisions/ADR-070-doctor-checks-and-severities.md) to
[ADR-075](../decisions/ADR-075-silent-check-in-the-page-only.md), which settle items 2, 4, 6 and 7 in part or in
full. Section 5 says where. The list stays as written, as the record of what the study found.

1. **A finding is** `{id, rule, severity, subject, evidence, hint}`. The id is `rule:subject` (`qos:/scan`), stable
   across runs, as ros2-node-map does, so `--ignore`, `diff` and `timeline` can key on it. Evidence is fields, not
   text: writer node and GID, reader node and GID, policy, offered value, requested value. This is rgd's record with
   Insight's pair key and the values that Insight and GM leave out.
2. **Three severities, defined by effect:** error = data cannot flow (QoS mismatch, two types on one topic); warning =
   likely wrong (`no-publisher`, duplicate name, client with no server, two type hashes); info = often harmless
   (`no-subscriber`, counted in one line). FDM's split matches this.
3. **The QoS rule is pairwise, over the full DDS orders,** with one test per rule case. Start from rgd's five policies,
   add transient and persistent durability and manual by participant. Ownership, destination order and latency
   budget cost one line each; ROS nodes always send defaults for them (1.3).
4. **Ship first on schema 1, then add the fields.** Reliability and durability are in today's snapshot, so the first
   QoS rule needs no schema change. Deadline, liveliness kind, lease duration and the type hash per endpoint are a
   second step. That is a wire schema change: today's reader refuses any schema but 1 and any unknown endpoint field
   (`src/roslurk/model.py:151-152`, `:158`), so it lands alone, in `spec/SPEC-snapshot.md` and the fixtures first
   ([plan](../../tasks/plan.md), "Must be sequential"). Until then, `doctor` prints what it did not check.
5. **Run the rules on the full snapshot, before any filter or hiding,** as ros2-node-map does, so `--from FILE`,
   `serve` and the CLI give the same findings. Ship roslurk's own exclusion list (GM's defaults hide only 2 of the 35
   dead ends on the z1 capture, 1.8) and say how many findings it hid. A `--baseline FILE` that prints only the
   findings a known-good snapshot does not have may silence more than any list.
6. **The exit code needs a ruling.** [ADR-028](../decisions/ADR-028-exit-codes.md) says 1 means "ran and found
   nothing". Read literally, a clean `doctor` exits 1 and a dirty one 0, as `grep` does. CI users expect the reverse:
   rgd's gate exits 1 on failure, and [cli-use-cases.md](cli-use-cases.md) sketches `roslurk doctor --fail-on error`.
   See section 5.
7. **The CLI `doctor` stays discovery only.** Rate rules (greenwave's window, GM's deadline period, a stale topic)
   belong to `serve`, inside ADR-052 and ADR-055.
8. **Decide what a bare reader is.** A `serve` page's taps, `ros2 topic echo` and other tools' readers belong to
   node `_CREATED_BY_BARE_DDS_APP_` or to none. They should not count as consumers, nor trip "endpoint that no node
   claims" (1.4).
9. **Prove the QoS rule on a deliberate mismatch.** The bench showed defaults only (1.3) and the z1 capture has no
   mismatch (1.8). One bench pair per policy and per vendor, set to fail, is the real test.

### 1.8 What the rules find on the owner's z1 sim

An untracked file in the repository root, `dds.json` (2026-11-19, 1.7 MB), is a raw Cyclone discovery dump. It holds
9 participants (`move_group`, `rviz2`, `robot_state_publisher`, `ros2_control_node`, 5 `python`), 333 writers and 288
readers. It is likely the z1 sim on domain 0. Its maker and its domain are not recorded. The judge of this study
applied the candidate rules to it; the counts below were recounted with a separate script (session scratchpad, not
kept). One capture of one moment:

| Rule | Result |
|---|---|
| Reliability or durability mismatch, per writer-reader pair | 0 pairs on 56 user (`rt/`) topics |
| Endpoints with a non-default deadline, liveliness kind or lease | 0 of 621 |
| `no-publisher`: readers, no writer | 9 of 56, for example `/controller_switcher/update`, `/impedance_target/update`, `/z1_sim/push`, `/collision_object` |
| `no-subscriber`: writers, no reader | 26 of 56 |
| Service with a client and no server | 2: `controller_switcher/get_interactive_markers`, `impedance_target/get_interactive_markers` |
| Topics with a transient-local writer | 15, `controller_manager` topics among them |

What it says for `doctor`:

- The client rule and `no-publisher` agree on two names, `controller_switcher` and `impedance_target`: likely an
  interactive-marker node that `rviz2` expects and that does not run. This is the kind of finding the owner would act
  on.
- Most `no-publisher` topics look like optional inputs (`/collision_object`, `speed_scaling_input`). Expect noise,
  hence a warning, not an error, and a baseline.
- The deadline and liveliness rules would find nothing on this sim. Their payoff here is the type-hash rule, which
  rides on the same schema step.

## 2. Top ideas

A judge on a separate model ranked the ideas that survived the evidence check, by value to the owner (two sims,
wiring and data-flow debugging), cost, and fit with ADR-001, 004, 006, 052 and 055. Each source line below was
opened for this page. Cost: S = days, M = a week or two. No idea needs a copy, so roslurk's own licence stays open.

| # | Idea | Source | Verdict | Slice | Cost | ADR conflict | Source licence |
|---|---|---|---|---|---|---|---|
| 1 | QoS rule on reliability and durability: every writer against every reader, full durability order; evidence names both nodes, the policy and both values | `third_party/ros_graph_debugger/ros_graph_debugger/qos_compat.py:39-65`; `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:19-95` | reimplement | `doctor` | S: both fields are in schema 1 (`src/roslurk/model.py:89-90`); one test per rule case | none | Apache-2.0; EPL-2.0 or BSD-3 |
| 2 | Finding record: id `rule:subject`, stable across runs; severity by effect; evidence as fields; a hint; one function of the full snapshot | `third_party/ros_graph_debugger/ros_graph_debugger/model.py:170-181`; `third_party/ros2-node-map/app/src/graph/anomalies.ts:3-12`, `:32`; `third_party/Fast-DDS-monitor/src/Engine.cpp:1705-1796` | absorb the shape (FDM: learn) | `doctor` | S | none | Apache-2.0; MIT; GPL-3.0 (shape only) |
| 3 | Rules on schema 1 alone: client with no server (parameter services left out), duplicate node name, two types on one topic, endpoint that no node claims | `third_party/ros_graph_debugger/ros_graph_debugger/services.py:18-33`, `:63-72`; `third_party/ros2-node-map/app/src/graph/anomalies.ts:30-52`; `third_party/ros2graph/ros2graph/graph_observer.py:253-260` | reimplement | `doctor` | S: the snapshot holds `Node.participants`, `Topic.types`, service servers and clients, `Endpoint.node` | none | Apache-2.0; MIT; Apache-2.0 (origin unclear) |
| 4 | Gate and silencing: `--fail-on SEVERITY`, `--ignore RULE-or-ID`, `--baseline FILE` (print only findings a known-good snapshot lacks) | `third_party/ros_graph_debugger/ros_graph_debugger/assertions.py:29-60`; `cli.py:531-551`; `diff.py:38-56` | absorb | `doctor` | S | ADR-028: the exit code (decision 1) | Apache-2.0 |
| 5 | A stopped topic reads silent after `max(2 s, 4 x mean period)`, not after a fixed 30 s | `third_party/vscode-ros2-visualiser/python/ros_backend.py:241`; roslurk's own `src/roslurk/rates.py:45-48` | reimplement | `inspect` follow-up | S: spec R303 first | none: the same taps | MIT |
| 6 | Change events and a diff by stable key: node gone or back, endpoint added or removed, finding new or resolved; one function of two snapshots | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:380-417`, `:586-605`; `third_party/ros_graph_debugger/ros_graph_debugger/diff.py:19-60`; `third_party/Fast-DDS-monitor/src/Engine.cpp:1469-1498` | absorb (FDM: learn) | `trace`, reused by `timeline` | S to M | none | Apache-2.0; Apache-2.0; GPL-3.0 (line format only) |
| 7 | Dead ends named by what is missing: `no-publisher` (warning), `no-subscriber` (info, counted), with roslurk's own exclusion list | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:548-568`; `params_decl.yaml:14-51`; `third_party/ros_graph_debugger/ros_graph_debugger/analysis.py:41-63` | absorb the rule; reimplement the list | `doctor` | S | none | Apache-2.0 |
| 8 | The clicked topic's tap takes its writers' durability, so `/robot_description` shows at once | `third_party/vscode-ros2-visualiser/python/ros_backend.py:1117-1137`; roslurk's open question at `spec/SPEC-observer.md:657`, `:677` | reimplement | `inspect` follow-up | S, plus one bench test | ADR-052 says best effort; history may need a reliable reader (untested; decision 8) | MIT |
| 9 | Findings in the page: mark the mismatched pair in the topic panel's QoS rows and on the edge; mark dead ends; a cleared finding shows "recovered" for a few seconds | `third_party/ros2graph_explorer/ros2graph_explorer/web/static/js/controllers/actionController.js:164-193` (a QoS table, no mark); `third_party/vscode-ros2-visualiser/webview/graph.ts:429`, `:713`; `third_party/ros2-node-map/app/src/graph/anomalies.ts:10-11` | absorb the feature | `doctor`, last step | M: a `findings` message on `/ws` and the web work | ADR-004: feature only, no code from ros2graph_explorer | BSD-3 (copy banned); MIT; MIT |
| 10 | Mermaid export: `roslurk graph --format mermaid` (U11) | `third_party/ros2-node-map/app/src/graph/exporters.ts:29-53` | reimplement | `trace` | S | none | MIT |
| 11 | Recording as NDJSON: a header line, then one wire snapshot per change; a reader that survives a cut-off file; replay with seek | `third_party/ros_graph_debugger/ros_graph_debugger/recording.py:1-12`; `replay.py:41-85` | absorb the format | `timeline` | M: the scrubber, not the format | ADR-027 if it records by default (decision 5) | Apache-2.0 |
| 12 | Schema 2: deadline, liveliness kind, lease and type hash per endpoint; then the full RxO rule and "one type name, two hashes" | `third_party/ros_graph_debugger/ros_graph_debugger/qos_compat.py:43-56`; `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:51-74`; roslurk's `src/roslurk/dds_observer.py:99` | reimplement | `doctor`, own step | M: schema 2, fixtures, both readers, one test per kind for the binding trap | ADR-007: a schema change lands alone | Apache-2.0; EPL-2.0 or BSD-3 |

Why each ranks where it does:

1. It answers "why does B not hear A", the first wiring fault of a sim, and needs no schema change. The z1 capture
   has no mismatch today, so its proof is a deliberate mismatch on the bench.
2. Every later idea keys on the stable id: `--ignore`, the baseline, `diff`, `timeline`, the page. It is cheap now and
   costly after scripts use it.
3. On the z1 capture the client rule fires twice, on `rviz2` clients whose node does not run (1.8). "MoveIt waits for
   an action server" is this rule too.
4. The `doctor` checkpoint asks for an exit code. A baseline hides known findings with no shipped list. rgd's
   `--settle`, `--max-breach` and `--junit` are left out: they serve flapping rates, and discovery findings do not
   flap.
5. It fixes a wrong reading in built code. Run on 2026-11-23 with roslurk's `RateCounter`: a 100 Hz topic that stops
   reads about 100 Hz for 5 s, then 50.0 Hz until 30 s, while its state says `counting`
   (`src/roslurk/budget.py:131-132`). The code follows its spec (`spec/SPEC-observer.md:419-422`). "Which topic went
   silent" is the owner's data-flow question.
6. "What changed since it last worked" (U23 to U26) is a daily question in a sim, and `timeline` needs the same
   events. It ranks below 5 because `trace` comes later.
7. The plan's checkpoint asks for it, but it is mostly noise: 35 of 56 user topics on the z1 capture, and GM's own
   launch file turns its check off.
8. The z1 capture has 15 topics with a transient-local writer. A click on one shows nothing until its next publish.
   Cheap, but it may need an ADR-052 amendment.
9. The owner works in the page, so findings pay off there. It ranks low only because it is M and needs 1 to 3 first.
10. About 25 lines for U11. A researcher pastes graphs into docs and reviews.
11. The format is nearly free: [ADR-008](../decisions/ADR-008-full-snapshot-per-change.md) already gives one full
    snapshot per change. The lesson matters more: rgd scrubs recordings only, and roslurk's checkpoint needs a live
    scrub.
12. On the z1 capture 0 of 621 endpoints set a deadline, a liveliness kind or a lease. Its payoff is the type-hash
    rule, which no rival has.

Where the `doctor` ADRs accepted on 2026-11-23 already stand:

- Idea 1 matches [ADR-070](../decisions/ADR-070-doctor-checks-and-severities.md): reliability and durability are
  errors. ADR-070 also has a `near-name` check that no rival has.
- Idea 2: [ADR-071](../decisions/ADR-071-doctor-cli-first-then-page.md) puts every check in one Python module. A
  stable finding id is not named in it; it is still a proposal for the spec.
- Idea 3: ADR-070 has duplicate names, two types and unclaimed endpoints, not "client with no server" (decision 10).
- Idea 4: `--fail-on` matches [ADR-072](../decisions/ADR-072-doctor-exit-codes.md), and `--ignore` matches
  [ADR-073](../decisions/ADR-073-silence-by-flags-and-url.md). A `--baseline FILE` may conflict with ADR-073's
  "roslurk reads no ignore file"; `trace diff` gives the same answer without it.
- Idea 5 now matters more: [ADR-075](../decisions/ADR-075-silent-check-in-the-page-only.md)'s `silent` check reads
  the rate entry, which says `counting` for up to 30 s after a fast topic stops (decision 11).
- Idea 7: ADR-070 makes dead ends info and off by default.
- Idea 9: ADR-071 settles the page step.
- Idea 12: [ADR-074](../decisions/ADR-074-no-more-qos-policies-yet.md) parks deadline, liveliness and ownership. The
  type hash is not a QoS policy, and no ADR covers it (decision 12).

Left out, one line each:

- Per-writer message counts and per-sample writer ids (ros2graph `graph_watch.py:262-268`; Insight
  `dispatcher.py:237-249`): no user topic on the z1 capture has writers in two processes. S when wanted; the binding
  attaches `sample_info` to every sample (`.pixi/envs/default/lib/python3.12/site-packages/cyclonedds/sub.py:193-194`).
- Rate verdicts against a declared rate (GM's deadline period, greenwave's window): they need idea 12 and a system
  that sets deadlines, or the user's numbers.
- Process start ticks for PID reuse (ros2graph `rpc_trace_collector.py:49-53`): take it when `release` reads `/proc`.
- Path walk by the lowest rate (rgd `pipeline.py:52-82`): the CLI has no rates ([ADR-034](../decisions/ADR-034-rates.md)).
- An MCP server (rgd `mcp_server.py`: 15 read tools and one write, a proxy over its REST API): decision 4.
- A `rosgraph_msgs/msg/Graph` JSON export for Foxglove: the `ros2-graph` panel subscribes to a live topic
  (`third_party/foxglove_extensions/ros2-graph/src/ROS2GraphPanel.tsx:52-57`), so a JSON file does not reach it.

Rejected after the check: rgd's auto-probes of the first 12 topics (ADR-052, ADR-055) and its `GetState` calls
(ADR-001); Insight's domain scan with probe participants; parameter set and service call from a page
(ros2graph_explorer, vscode-ros2-visualiser; ADR-001); any Fast-DDS-monitor code (GPL-3.0); TF freshness (needs a
`/tf` subscription; the TF view is parked); rgd's demo mode (roslurk has `serve --source fake:`); ros2graph's LTTng
service tracing (same host, same user, collector first).

Web-search notes that did not hold:

- ros2graph has no per-topic watch budget. It subscribes to every discovered topic while a tab is open, capped by
  message counts, with no byte cap (`third_party/ros2graph/ros2graph/graph_watch.py:82-93`, `:340`).
- ros2graph_explorer's "QoS-aware edges" are a text label (1.2).
- Fast-DDS-monitor ignores `INCOMPATIBLE_QOS` and shows only `EXTENDED_INCOMPATIBLE_QOS` (1.2).
- graph-monitor's "graph-health diagnostics" are 4 checks, with no QoS, type or name check (1.5).
- rgd scrubs a timeline only in recordings, not in the live view (from the notes).

## 3. What only roslurk does

What none of the ten does, ordered for a README demo. "Checklist" is section 8 of each notes file.

1. **It finds the system for you, also one bound to `lo`.** `roslurk scan` lists every domain in reach, with the
   address to pass to `--on`. No rival finds domains by itself; Insight's scan is started by hand and adds up to 8
   probe participants. None reads a system bound to `lo` without a hand-written config (checklists, rows "Finds
   domains by itself" and "Reads a system bound to `lo`").
2. **It splits two systems that share a domain ID, and names what it cannot read.** Rows `dds:72:eno1` and
   `dds:72:lo`; `unread:` and `discovery server:` lines (README). No rival scans, so none can.
3. **It puts your own `ros2` shell on the address it found.** `roslurk env 72:lo`. No note records such a feature;
   the readers did not search for one by name.
4. **A ROS graph with node names, with no ROS install and no node.** Eight of the ten need ROS and add a node
   (checklists). Insight and FDM need no ROS but show no node names: Insight has no `rt/` handling and no
   `ros_discovery_info` (`docs/research/archive/landscape/cyclonedds-insight.md:17-18`). roslurk still joins as one DDS
   participant, as every rival does; do not claim otherwise.
5. **It subscribes only to what the page shows, inside a message cap and a byte cap, and says so.** README, "What
   `serve` subscribes to". ros2graph subscribes to every topic while a tab is open and has no byte cap; rgd taps the
   first 12 topics; the others have no cap.
6. **It decodes a ROS message with no ROS install, and only when the type hash matches.** The rclpy tools decode
   through ROS; Insight and FDM decode through XTypes or their backend. Outside test files, only GM's
   `monitor.cpp` handles a type hash at all, and it only copies it into `/rosgraph`.
7. **Every graph command reads a saved snapshot, prints JSON and returns an exit code.** A lead, not a monopoly: rgd's
   `assert` and `diff` exit 0, 1 or 2, and ros2-node-map exits 0 or 2.
8. **It states a size target and measures against it**: 300 nodes and 1000 topics (`CONSTRAINTS.md:52`). No rival
   states a tested graph size; the largest tests found are 5 pipeline nodes (rgd), 90 topics (ros2graph) and 4 mocked
   nodes (GM). roslurk's measure is a fixture, not a live system of that size.

Not unique, so do not lead with it: several domains at once (Insight), Fast DDS and Cyclone in one view (Insight and
FDM by design), PID and host from discovery (Insight, FDM).

What a rival does that roslurk should not try to do:

- Publish, call a service or set a parameter from the UI (vscode-ros2-visualiser, ros2graph_explorer). ADR-001.
- Read lifecycle states or parameter values, which takes service calls (rgd's `GetState`; GM's `/rosgraph`). ADR-001.
- Subscribe to topics nobody asked for (rgd's first 12; ros2graph's every topic). ADR-052, ADR-055.
- Run code inside the watched processes (`rmw_stats_shim`, greenwave's inline library, `FASTDDS_STATISTICS`).
- Trace service calls with LTTng (ros2graph): same host, same user, collector started first.
- Add probe participants or test writers to a domain (Insight).
- Merge a fleet over HTTP agents, analyse bags, time callbacks (rgd). The owner is not a fleet operator.
- Monitor expected rates as a ROS node (greenwave). [ADR-034](../decisions/ADR-034-rates.md) hands that over.

## 4. The ten tools, one table each

Activity comes from `git log` on each clone, read on 2026-11-23. "Adds" names what the tool puts on the watched
system's network while it runs. The full notes, with `file:line` for each fact, are in [archive/landscape/](archive/landscape/).

### ros_graph_debugger (rgd)

| | |
|---|---|
| What it is | The broadest rival: a live agent and an offline CLI `rgd`, with a Cytoscape page, 17 issue rules, rates, TF freshness, recording, replay, diff, a CI gate and an MCP server. Targets Autoware, Nav2 and MoveIt through profile packs |
| Data path | One rclpy node polls the rclpy graph API every 1 s. It subscribes to the first 12 topics by default (`ProbeConfig.enabled = True`, `max_topics = 12`, `third_party/ros_graph_debugger/ros_graph_debugger/config.py:18-23`) and never closes them |
| Adds | One node `ros_graph_debugger`, its participant, up to 12 subscriptions, one `GetState` call per lifecycle node every 2 s (`node.py:211-218`) |
| Install | colcon in a ROS workspace; `pip install "ros_graph_debugger[web]"` for the offline parts; Docker for the agent (README says) |
| Licence | Apache-2.0 |
| Activity | 2026-06-03 to 2026-10-14, 76 commits on `main`, one author. Young, one maintainer |
| Notes | [archive/landscape/ros_graph_debugger.md](archive/landscape/ros_graph_debugger.md), with a demo run (`rgd serve --demo`, no ROS, no DDS) |

### cyclonedds-insight (Insight)

| | |
|---|---|
| What it is | Eclipse's desktop GUI (PySide6, QML) for any DDS system: domains, topics, readers and writers with QoS, processes by host, QoS mismatch marks, Cyclone traffic counters, test readers and writers |
| Data path | One plain Cyclone participant per domain (cyclonedds-python) reads the builtin discovery topics. No ROS, no node: the closest data path to roslurk's. A user-started scan creates up to 8 probe participants at once |
| Adds | One participant per joined domain; readers and writers only when the user starts a test |
| Install | Linux tarball or `.deb`, macOS bundle, Windows installer |
| Licence | EPL-2.0 or EDL-1.0 (a BSD-3 licence), at the user's choice |
| Activity | 2024-04-03 to 2026-11-15, 259 commits, one main maintainer. Active |
| Notes | [archive/landscape/cyclonedds-insight.md](archive/landscape/cyclonedds-insight.md) |

### Fast-DDS-monitor (FDM)

| | |
|---|---|
| What it is | eProsima's desktop GUI (C++, Qt 6) for one Fast DDS domain: entities from host down to locator, statistics charts, a problem panel. A closed "Pro" edition adds multi-domain, recording and MCP (README says) |
| Data path | A Fast DDS Statistics Backend participant. Rates and problems come from the watched processes, which must opt in with `FASTDDS_STATISTICS`. It reads no `ros_discovery_info`, so it shows no node names |
| Adds | One participant, readers of the statistics topics, one "spy" reader per inspected topic |
| Install | `.run` installer or AppImage from eProsima; colcon from source |
| Licence | GPL-3.0-or-later: copying any file would bind roslurk to the GPL |
| Activity | 2021-03-08 to 2026-11-19, 270 commits. Since 2026-06 mostly Pro docs; the open edition was capped at one domain on 2026-04-07 |
| Notes | [archive/landscape/Fast-DDS-monitor.md](archive/landscape/Fast-DDS-monitor.md) |

### graph-monitor (GM)

| | |
|---|---|
| What it is | The ROS 2 Graph Working Group's monitor: one rclcpp node that publishes the whole graph on `/rosgraph` and 4 health checks on `/diagnostics`; plus `rmw_stats_shim`, which measures rates inside each process |
| Data path | The rclcpp graph API and its graph events. Rates come from `/topic_statistics`, which only processes that load the shim publish. Parameters come from parameter service calls |
| Adds | One node (plus `diagnostic_aggregator` from its launch file), writers on `/rosgraph` and `/diagnostics`, parameter service calls; the shim adds a writer to each process that loads it |
| Install | ROS build farm binaries for Humble to Rolling (README says; not on this machine). The shim needs a forked `rmw_implementation` built from source |
| Licence | Apache-2.0 |
| Activity | 2024-10-21 to 2026-11-02 (release 0.3.2), 79 commits, one main author. Its messages moved upstream into `rosgraph_msgs` |
| Notes | [archive/landscape/graph-monitor.md](archive/landscape/graph-monitor.md) |

### foxglove_extensions

| | |
|---|---|
| What it is | Polymath Robotics' Foxglove panels. `ros2-graph` draws GM's `/rosgraph` with dagre; it hides dead sinks and leaf topics by default and shows publisher QoS as numbers. No health model |
| Data path | Reads `/rosgraph` through Foxglove's connection, so GM must run on the robot |
| Adds | Nothing itself; `foxglove_bridge` and GM do |
| Install | A `.foxe` file loaded into Foxglove |
| Licence | Apache-2.0 |
| Activity | 2025-05-16 to 2026-10-14, 42 commits, 5 authors |
| Notes | [archive/landscape/foxglove_extensions.md](archive/landscape/foxglove_extensions.md) |

### ros2graph

| | |
|---|---|
| What it is | A browser graph explorer: rclpy node, aiohttp server, plain SVG page in three fixed columns. Optional service and action counters from an LTTng collector |
| Data path | Polls the rclpy graph API. While a tab is open it subscribes, best effort, to every discovered topic, capped at 10000 messages per topic and 50000 in all per 5 s, with no byte cap (`third_party/ros2graph/ros2graph/graph_watch.py:82-93`, `:340`) |
| Adds | One node `ros2graph` and one subscription per topic, up to 64 to 256 |
| Install | colcon; LTTng tools for the service counters |
| Licence | Apache-2.0. Its NOTICE says the renderer and observer came from another repo, whose licence was not read |
| Activity | 2026-11-15 to 2026-11-19, 7 commits, one author. A week old |
| Notes | [archive/landscape/ros2graph.md](archive/landscape/ros2graph.md) |

### ros2graph_explorer

| | |
|---|---|
| What it is | A browser graph with Graphviz layout, plus echo, plot, parameter set and service call from the page. [discovery.md](discovery.md) missed the echo, plot, rate probe, parameter and service tools |
| Data path | One rclpy node polls the graph API every 2 s ([discovery.md](discovery.md)). Echo and rate probes subscribe on demand; a rate probe makes a second node |
| Adds | One node, a second per rate probe, subscriptions on demand, parameter sets and service calls on a click. The server binds `0.0.0.0` with no authentication (from the notes) |
| Install | colcon; Graphviz `dot` |
| Licence | BSD-3. [ADR-004](../decisions/ADR-004-fresh-code.md) bans copying from it |
| Activity | 2025-10-26 to 2026-02-20, 80 commits, one author. Quiet since February |
| Notes | [archive/landscape/ros2graph_explorer.md](archive/landscape/ros2graph_explorer.md) |

### greenwave_monitor

| | |
|---|---|
| What it is | NVIDIA's rate and latency monitor: one rclcpp node for the topics you name, `/diagnostics` per topic every second, an ncurses dashboard, and a header-only library a producer can embed |
| Data path | One generic best-effort subscription per named topic, no cap. Rate is the mean of the last 300 intervals; latency reads the header stamp from raw bytes, for 40 known types |
| Adds | One node, one subscription per named topic, `/diagnostics` writer, two services |
| Install | apt or colcon |
| Licence | Apache-2.0 |
| Activity | 2025-09-23 to 2026-09-08, 29 commits, 4 authors |
| Notes | [archive/landscape/greenwave_monitor.md](archive/landscape/greenwave_monitor.md). [cli-use-cases.md](cli-use-cases.md) has the README-level summary |

### ros2-node-map

| | |
|---|---|
| What it is | An Electron app (React, Cytoscape.js) with a FastAPI and rclpy backend. Nodes, topics, services and actions as items; two anomaly kinds (`duplicate_node`, `type_conflict`); JSON, PNG and Mermaid export; a File mode with no ROS |
| Data path | The rclpy graph API, one snapshot per client per second |
| Adds | One node `ros2_node_map_backend` |
| Install | Linux AppImage; live mode needs `/opt/ros/jazzy` |
| Licence | MIT |
| Activity | 2026-07-13 to 2026-08-02, 80 commits, one author |
| Notes | [archive/landscape/ros2-node-map.md](archive/landscape/ros2-node-map.md) |

### vscode-ros2-visualiser

| | |
|---|---|
| What it is | A VS Code extension: graph, TF tree, rates, echo and plots in webviews, from one rclpy backend process. Dashed one-sided topics, a duplicate-name count, stale TF frames |
| Data path | The rclpy graph API; subscriptions for rates and echo; a per-consumer rate cap |
| Adds | One node `_vscode_ros_vis_<pid>`. It can also publish, call services and set parameters on a user action |
| Install | `.vsix` from the VS Code Marketplace |
| Licence | MIT |
| Activity | 2026-11-10, 3 commits in 2 hours, one author. Tested only on Jazzy with Fast DDS (README says) |
| Notes | [archive/landscape/vscode-ros2-visualiser.md](archive/landscape/vscode-ros2-visualiser.md) |

## 5. Decisions for the owner

No ADR is written and the plan is unchanged: the owner decides first. Each open decision gives the options, a
recommendation and the cost if the recommendation is wrong.

### Settled while this study ran

The owner accepted ADR-070 to ADR-075 on 2026-11-23. They answer five questions this study would have asked:

| Question | Answer | This study's view |
|---|---|---|
| 1. What does `doctor` exit with? | 0 clean, 1 on a finding at or above `--fail-on`, 2 could not run ([ADR-072](../decisions/ADR-072-doctor-exit-codes.md)) | the same as its recommendation |
| 2. When does the snapshot gain more QoS fields? | Not now: deadline, liveliness and ownership are parked ([ADR-074](../decisions/ADR-074-no-more-qos-policies-yet.md)) | the same; the z1 capture sets none of them (1.8) |
| 6. Copy graph-monitor's ignore list? | No ignore file at all; flags and URL parameters only ([ADR-073](../decisions/ADR-073-silence-by-flags-and-url.md)) | compatible: it recommended roslurk's own list |
| 7. Are dead ends findings by default? | Info, off by default ([ADR-070](../decisions/ADR-070-doctor-checks-and-severities.md)) | stricter than its proposal (`no-publisher` as a warning); fits the z1 noise |
| 9. Does `doctor` end at the CLI or the page? | CLI first, then the page, one Python module ([ADR-071](../decisions/ADR-071-doctor-cli-first-then-page.md)) | the same |

### Still open

**3. May roslurk read what a system publishes about itself (`/diagnostics`, `/topic_statistics`, Fast DDS statistics)
beyond ADR-052?**

- (a) No change: such a topic is a topic, and a click taps it. (b) Amend ADR-052: `serve` holds one tap on a short
  list while a page is open, inside the budget. (c) Let CLI commands read them too.
- Recommendation: (a). The z1 capture has `/diagnostics`, which roslurk does not count as infrastructure
  ([ADR-022](../decisions/ADR-022-infrastructure-rule.md)), and `diagnostic_msgs/msg/DiagnosticArray` is in the
  built-in message set (`src/roslurk/jazzy_msgs.json.gz`). So a click already works under ADR-052. The stats shim,
  greenwave and `FASTDDS_STATISTICS` are likely absent from both sims.
- Cost if wrong: rates stay limited to topics in view; one later ADR, plus `rosgraph_monitor_msgs`, which the built-in
  set lacks.

**4. Does an MCP server become a slice?**

- (a) No server; the README tells agents to use `--json`, `--from` and the exit codes. (b) A slice `mcp` after
  `trace`. (c) Part of `release`.
- Recommendation: (a) now, and ask again at `release`. The owner's agents have a shell, so the CLI already serves
  them. If built: stdio, read only, a wrapper over `dump`, `ls`, `show`, `doctor` and `diff`. It must never open a
  tap, or "only `serve` subscribes" (ADR-052) breaks. rgd's one write tool is not needed.
- Cost if wrong: S to add later. At a public release roslurk may look behind rgd and Fast-DDS-monitor Pro, which both
  advertise MCP.

**5. Does `timeline` record to disk?**

- (a) Memory only: `serve` keeps the last N snapshots. (b) The memory ring, plus a file when the user names one
  (`serve --record FILE`, `roslurk watch --json > FILE`), replayed through `--from`. (c) Always record to a default
  folder.
- Recommendation: (b). The checkpoint needs a live scrub, which is the ring. (c) is a saved state in all but name,
  which [ADR-027](../decisions/ADR-027-no-saved-context.md) rules out, and it grows unseen: a 300-node snapshot is
  734 kB, and ADR-008 allows four a second.
- Cost if wrong: a crash nobody recorded is gone when `serve` restarts, so the owner runs again. (c) can come later on
  the same format.
- Answered by the owner on 2026-11-29: (b)
  ([ADR-087](../decisions/ADR-087-history-in-memory-plus-a-named-file.md)). The file holds full snapshots, one per
  line, and is the last step of `timeline`.

**8. May the clicked topic's tap follow its writers' durability, and be reliable if history needs it?**

- (a) Keep volatile and best effort, as today. (b) Follow the writers' durability, stay best effort. (c) Reliable and
  transient local for the clicked topic only, when every writer is transient local; this amends ADR-052.
- Recommendation: test (b) on the bench first; whether a best-effort transient-local reader gets the history is
  untested (`spec/SPEC-observer.md:657`). Take (c) only if (b) delivers nothing.
- Cost if wrong: a reliable reader can make a reliable writer wait for roslurk, the load that ADR-052's "best effort"
  guards against. Latched topics are slow, so the risk is small, not zero.

**10. Does `doctor` gain "client with no server"?**

- (a) No: ADR-070's seven checks stand. (b) Add it as a warning for services and actions, with parameter services
  and action internals left out, as rgd does (`third_party/ros_graph_debugger/ros_graph_debugger/services.py:18-33`,
  `:63-72`).
- Recommendation: (b), in a later `doctor` step. It is discovery only and needs no schema change. On the z1 capture
  it is the one rule that names a likely real fault: two `rviz2` clients whose interactive-marker node does not run
  (1.8). "MoveIt waits for an action server" is the same rule.
- Cost if wrong: one more check that a user may `--skip`. Small.

**11. Should a stopped topic read `silent` sooner than 30 s?**

- (a) Keep R303: a topic slower than one message per 5 s still reads a rate from its last two samples, for up to
  30 s. (b) Read silent after `max(2 s, 4 x mean period)`, as vscode-ros2-visualiser does
  (`third_party/vscode-ros2-visualiser/python/ros_backend.py:241`).
- Recommendation: (b), as a spec change to R303 in `inspect`. Measured with roslurk's `RateCounter`: a 100 Hz topic
  that stops reads about 100 Hz for 5 s, then 50.0 Hz until 30 s, and its state says `counting`
  (`src/roslurk/rates.py:45-48`, `src/roslurk/budget.py:131-132`). ADR-075's `silent` check inherits the delay.
- Cost if wrong: a slow topic, say 0.2 Hz, may flicker between `counting` and `silent`. The `4 x period` term exists
  to prevent that; test it on a slow bench topic.

**12. Does the type hash join the snapshot, for a "one type name, two hashes" check?**

- (a) No, park it with ADR-074. (b) Add `type_hash` per endpoint in its own schema step, and extend the `types` check
  of ADR-070 to flag one name with two hashes.
- Recommendation: (a) for now, (b) when a real case shows up. Every one of the 621 endpoints on the z1 capture carries
  a hash, and none differs. No rival checks it, so it is a strong claim for a public release, but it is untested
  whether DDS still delivers between two such endpoints.
- Cost if wrong: a stale message package in one workspace goes unflagged; the owner finds it by a decode failure in
  the inspect panel, which already compares hashes.

Rate rules need no decision: they stay in `serve` ([ADR-034](../decisions/ADR-034-rates.md)), and ADR-075 puts the
`silent` check in the page.
