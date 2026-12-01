# graph-monitor (ROS Graph Working Group): `rosgraph_monitor`, `/rosgraph`, `rmw_stats_shim`

Repo: `third_party/graph-monitor/`. Every path below is relative to the repository root. Paths under
`/opt/ros/jazzy/` are outside the repo: the installed Jazzy packages on this machine, read for the upstream message
files.

The code blocks on this page quote graph-monitor, which is licensed Apache-2.0 (copyright 2024 Bonsai Robotics, Inc.).
Each block names its file and lines.

Result first: graph-monitor runs a C++ ROS node, `rosgraph_monitor`. The node reads the graph through the rclcpp graph
API (the ROS client library's view of discovery), publishes the whole graph as `rosgraph_msgs/msg/Graph` on
`/rosgraph`, and publishes 4 health checks on `/diagnostics` once a second. The checks are: missing nodes, dead-end
topics, and publish and receive rates against each publisher's Deadline QoS. Rates come from `rmw_stats_shim`, a
library that each watched process must load through a forked `rmw_implementation`. The shim publishes
`/topic_statistics`. The monitor has no QoS-mismatch check, no two-types check and no duplicate-name check: the 3
wiring checks that roslurk's `doctor` plans. Two bugs are likely: a WARN hides an ERROR in the rate checks, and sim
time may break the stale check.

Terms used below:

- **RMW**: the ROS middleware interface, the C layer between rclcpp and a DDS vendor (Fast DDS, Cyclone DDS).
- **DDS**: the publish-subscribe standard that ROS 2 runs on. A DDS **writer** sends samples; a **reader** receives
  them.
- **QoS**: the quality-of-service policies of an endpoint. **Deadline QoS** is the longest promised gap between two
  messages. **Transient local** durability makes a writer keep its last samples for late readers.
- **GID**: the global id of one publisher or subscription.
- **`diagnostic_msgs` levels**: OK = 0, WARN = 1, ERROR = 2, STALE = 3.

## 1. What it is

- 4 ament packages: `rosgraph_monitor` (library and node), `rosgraph_monitor_msgs` (topic statistics messages),
  `rmw_stats_shim` (RMW wrapper that measures rates) and `rosgraph_monitor_test` (launch tests)
  (`third_party/graph-monitor/README.md:7-9`). The graph messages now live upstream in `rosgraph_msgs`
  (`third_party/graph-monitor/rosgraph_monitor_msgs/README.md:8-9`).
- Origin: Bonsai Robotics, shown at ROSCon 2024; now developed in the ROSGraph Working Group (README says,
  `third_party/graph-monitor/README.md:84-88`). Later file headers name Polymath Robotics.
- Activity (`git -C third_party/graph-monitor log`): 79 commits, first 2024-10-21, last 2026-11-02 (release 0.3.2).
  Authors: Emerson Knapp 67, Troy Gibb 5, and one commit each from Michal Sojka, Parth Oza, Rahul Seervi, Ravisankar,
  Skyler Medeiros, Tobias Fischer and shrujan. The busiest months: 2025-10 (13 commits), 2026-08 (18) and 2026-10 (8).
  It is active.

## 2. Features

| Feature | Where |
|---|---|
| Node `rosgraph_monitor` (the launch file renames it `graph_monitor`), an rclcpp component | `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:51-52, 114`; `third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:20-29` |
| Library class `RosGraphMonitor`: graph tracking and checks, usable inside another node | `third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:163-214` |
| Full graph on `/rosgraph` on every graph change | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:340-363, 903-910`; `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:62, 107-110` |
| 4 checks on `/diagnostics` every 1000 ms: `rosgraph/nodes`, `rosgraph/continuity`, `rosgraph/publish_frequency`, `rosgraph/receive_frequency` | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:583, 612, 643, 683, 849-861`; `third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:3-7` |
| Parameters of every node (names, descriptors, values), read through the nodes' parameter services | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:259-323`; `third_party/graph-monitor/rosgraph_monitor/src/rclcpp_parameter_client.cpp:55-132` |
| Parameter changes from `/parameter_events`, with no new query | `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:57-60`; `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:800-847` |
| Configuration from ROS parameters, changeable at run time; a change rebuilds all tracking | `third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:1-74`; `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:80-84`; `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:750-761` |
| Launch file that also starts a `diagnostic_aggregator` with a ready-made grouping (Health / RosGraph / Nodes, Continuity, Topics) | `third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:30-38`; `third_party/graph-monitor/rosgraph_monitor/config/diagnostic_aggregator_params.yaml:3-31` |
| `rmw_stats_shim`: rates (publish period, receive period) and take age (latency) of every endpoint, inside each process, with no subscription to user topics | `third_party/graph-monitor/rmw_stats_shim/src/shim.cpp:64-231`; `third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:95-149, 274-303` |

## 3. Diagnostics rules (the `doctor` facts)

All 4 checks live in `RosGraphMonitor::evaluate` (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:571-714`).
The node calls it on a wall timer, every `diagnostics_publish_period_ms` = 1000 ms
(`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:63-64, 96-105`). Each check gives one `DiagnosticStatus`
named `<diagnostic_namespace>/<check>` (default namespace `rosgraph`), with `hardware_id = "health"`
(`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:849-861`). The evidence is a list of key-value pairs:
the key is a fixed phrase, the value a node or topic name.

All thresholds come from ROS parameters of the monitor node (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml`),
copied into `GraphMonitorConfiguration` (`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:33-49`;
`third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:107-161`). The only per-topic input
from the watched system is each publisher's Deadline QoS. There is no config file of expected nodes or topics, and no
per-topic tags.

### R1. Node liveness: `rosgraph/nodes`

Rule: a node is "missing" when its name was seen once and is not in the current `get_node_names()` list. Any node
ever seen counts as required. There is no list of expected nodes.

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:412-417 (watch thread, each graph change)
  for (auto & [node_name, tracking] : graph.nodes) {
    if (tracking.stale && !tracking.missing) {
      RCLCPP_WARN(logger_, "Node %s went missing", node_name.c_str());
      tracking.missing = true;
      changes.departed.push_back(node_name);
      graph.returned_nodes.erase(node_name);
```

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:588-594, 600-605 (evaluate)
        if (match_any_prefixes(config_.nodes.warn_only_prefixes, node_name)) {
          nodes_status.add("Optional node missing", node_name);
          missing_optional_nodes++;
        } else {
          nodes_status.add("Required node missing", node_name);
          missing_required_nodes++;
        }
    if (missing_required_nodes > 0) {
      nodes_status.summaryf(DiagnosticStatus::ERROR, "%d required node(s) missing.", missing_required_nodes);
    }
    if (missing_optional_nodes > 0) {
      nodes_status.mergeSummaryf(DiagnosticStatus::WARN, "%d optional node(s) missing.", missing_optional_nodes);
    }
```

- Level: ERROR for any required node missing; WARN for a node whose name starts with a `warn_only_prefixes` entry
  (default empty). The ERROR stays until the node returns.
- Evidence: `Required node missing` / `Optional node missing` = node name; `Node came back: <name>`
  (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:597-599`). The "came back" set is never cleared while
  the node stays (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:403-408`).
- Thresholds: `nodes.ignore_prefixes`, default `/_ros2cli_`, `/dummy`, `/launch_ros_`, `/transform_listener_impl_`,
  `/rqt_`, `/rviz_` (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:14-23`). The name
  `_NODE_NAMESPACE_UNKNOWN_/_NODE_NAME_UNKNOWN_` is always ignored (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:367-369`).
- Identity: a node is its full name string (`third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:270`).
  Two processes with one name merge into one entry. No duplicate-name check exists.
- Tests (mocked graph): `node_liveness`, `ignore_nodes`, `warn_nodes`
  (`third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:903-925, 927-939, 972-980`).

### R2. Graph continuity: `rosgraph/continuity` (dead sinks and leaf topics)

Rule: per topic, count publishers and subscriptions. Publishers and no subscriptions = "leaf topic". Subscriptions and
no publishers = "dead sink". The code's own comment: "does not yet account for QoS mismatch".

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:548-558
  // Super basic graph continuity test - does not yet account for QoS mismatch
  if (config_.continuity.enable) {
    for (auto it = graph.topic_endpoint_counts.begin(); it != graph.topic_endpoint_counts.end();) {
      auto & [topic_name, counts] = *it;
      // Check counts to see if any pubs or subs don't have matches
      if (counts.pubs > 0 && counts.subs == 0) {
        graph.pubs_with_no_subs.insert(topic_name);
      }
      if (counts.subs > 0 && counts.pubs == 0) {
        graph.subs_with_no_pubs.insert(topic_name);
      }
```

- What is counted (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:497-499, 523-526`): a topic is skipped
  when its name is in `continuity.ignore_topic_names` or its *first* type is in `continuity.ignore_topic_types`. A
  subscription is not counted when its node is in `continuity.ignore_subscriber_nodes`. The comment at line 497 says
  "multiple types on the topic is an error already handled elsewhere". Not found elsewhere: no check reads the other
  types.
- Level: WARN when any issue exists (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:630-632`).
- Evidence: `Leaf topic (No subscriptions): Topic` = topic; `Dead sink (No publishers): Topic` = topic; once,
  `Dead sink cleared. Topic now has publisher(s).` and `Leaf topic cleared. ...`
  (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:613-629`).
- Defaults (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:28-51`): `enable: true`; ignore
  subscriber nodes `/rosbag2_recorder`, `/foxglove_bridge`; ignore types `foxglove_msgs/msg/ImageAnnotations`,
  `foxglove_msgs/msg/SceneUpdate`, `visualization_msgs/msg/Marker`, `visualization_msgs/msg/MarkerArray`; ignore
  names `/rosout`.
- The shipped launch file turns the check off: `graph_monitor.continuity.enable: false`
  (`third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:27-28`). No reason is given. A likely one:
  the monitor's own `/rosgraph` (no subscriber) and `/topic_statistics` (no publisher without the shim) would be
  flagged, because the monitor node is not in the ignore list. Untested.
- Tests (mocked graph): `endpoint_continuity` and 4 ignore-list tests
  (`third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:982-1074`). No live test: the launch tests
  use the launch file, which disables the check.

### R3. Publish frequency: `rosgraph/publish_frequency`

Rule: only publishers with a Deadline QoS are checked. The deadline is the expected period. The measured period is
the shim's rolling mean.

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:650-670 (comment lines cut)
      bool stale = (now - tracking.last_stats_timestamp) > config_.topic_statistics.stale_timeout;
      bool no_deadline = deadline_not_set(deadline);
      bool ignore_deadline = config_.topic_statistics.ignore_topics.count(topic) > 0;
      bool mandatory_deadline = config_.topic_statistics.mandatory_topics.count(topic) > 0;
      bool deadline_not_required = (no_deadline && !mandatory_deadline) || ignore_deadline;
      if (deadline_not_required) {
      } else if (stale) {
        pub_freq_status.add("Stale topic statistics for publisher with deadline", topic);
        pub_freq_errors++;
      } else if (!tracking.period_stat.has_value()) {
      } else if (!topic_period_ok(*tracking.period_stat, deadline)) {
        pub_freq_status.add("Publisher sending too slowly", topic);
        pub_freq_warns++;
      } else {
        pub_freq_status.add("Publisher frequency OK", topic);
```

The period test, slow side only:

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:468-479
bool RosGraphMonitor::topic_period_ok(
  const rosgraph_monitor_msgs::msg::TopicStatistic & stat, const rclcpp::Duration & deadline) const
{
  const std::chrono::nanoseconds measured_period = rclcpp::Duration(stat.mean).to_chrono<std::chrono::nanoseconds>();
  const std::chrono::nanoseconds chrono_deadline = deadline.to_chrono<std::chrono::nanoseconds>();
  if (measured_period < chrono_deadline) {
    return true;            // faster than promised is always OK
  }
  const auto period_error = measured_period - chrono_deadline;
  const auto allowed_error = chrono_deadline * config_.topic_statistics.deadline_allowed_error;
  return period_error <= allowed_error;   // 10 ms deadline passes up to 11 ms mean
}
```

- Levels: WARN "too slowly" when the mean period exceeds deadline × 1.1. ERROR "stale" when no statistics arrived for
  `stale_timeout` = 3000 ms. A new endpoint starts its stale clock at discovery
  (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:205-213`), so it has 3 s of grace. A publisher that
  stops sends no statistics (the shim sends only new data), so a stopped publisher shows as stale ERROR, not as slow.
- Thresholds: `deadline_allowed_error` 0.1 and `stale_timeout_ms` 3000
  (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:53-62`); the deadline from the publisher's QoS
  as discovered (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:648`). README says the deadline is used
  only as a declared rate; the RMW's deadline machinery does not matter
  (`third_party/graph-monitor/rosgraph_monitor/README.md:45-58`).
- `mandatory_topics` says "must exist, have deadlines, and meet them"
  (`third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:63-68`). The code only forces the check on a
  publisher that exists (line 654-655). Nothing reports a mandatory topic with no publisher. `ignore_topics` drops a
  topic (line 653). Neither list has a test (grep of the test files finds no use).
- Evidence: the topic name only. The measured period, the deadline and the node name are not in the evidence.
- Tests (mocked graph, fed `TopicStatistics` by hand): `topic_frequency_no_deadline_dont_care`, `_happy` (9 ms on a
  10 ms deadline), `_slow` (12 ms), `_fast` (8 ms), `_tx_good_rx_bad`, `_tx_bad_rx_good`, `_not_received`, `_stale`
  (`third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:1076-1244`).

### R4. Receive frequency: `rosgraph/receive_frequency`

Same rule as R3 for subscriptions, on the subscription's *own* Deadline QoS
(`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:686-705`). Two differences: the subscription path skips
`mandatory_topics` and `ignore_topics` (line 690 tests only `deadline_not_set`). The tests and the README say
"subscriptions do not need any special treatment" (`third_party/graph-monitor/rosgraph_monitor/README.md:51`), but
with no deadline on the subscription, the code checks nothing. The tests give the subscription the same deadline as
the publisher (`third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:1092-1094`).

### Bug: a WARN hides an ERROR in R3 and R4

```cpp
// third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:673-678
    if (pub_freq_errors > 0) {
      pub_freq_status.summaryf(DiagnosticStatus::ERROR, "Frequency errors detected.", pub_freq_errors);
    }
    if (pub_freq_warns > 0) {
      pub_freq_status.summaryf(DiagnosticStatus::WARN, "Frequency warnings detected.", pub_freq_warns);
    }
```

`summary` sets the level outright; only `mergeSummary` keeps the higher one
(`/opt/ros/jazzy/include/diagnostic_updater/diagnostic_status_wrapper.hpp:91-95` versus `:117-130`). So one stale
publisher (ERROR) plus one slow publisher (WARN) reports WARN. R1 uses `mergeSummaryf` and is correct. No test mixes
the two cases.

### Likely bug: sim time and the stale check

The shim stamps `TopicStatistics.timestamp` with the system clock
(`third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:279-281`). The monitor stores it as ROS time
(`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:795`) and compares it with the node clock
(`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:67`; `monitor.cpp:650`). With `use_sim_time: true` on the
monitor, the two clocks differ, and the stale check likely never fires or always fires. Untested.

### Likely bug: two publishers of one node on one topic

Statistics are joined to an endpoint by the pair (node name, topic name)
(`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:773, 780`). The lookup keeps only the last GID per pair
(`insert_or_assign`, `monitor.cpp:435`). A second publisher of the same node on the same topic likely never gets
statistics and turns stale ERROR after 3 s. Untested.

### Checks it does not have

QoS mismatch (comment at `monitor.cpp:548`), two types on one topic (`monitor.cpp:497-499` reads `topic_types[0]`),
duplicate node names (nodes keyed by name), services and actions (none tracked), latency (the shim's `TAKE_AGE` is
dropped at `monitor.cpp:785-786`). Not found anywhere in the repo.

## 4. The `/rosgraph` format

The monitor publishes `rosgraph_msgs/msg/Graph` (`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:62`). Since
0.3.0 this type lives upstream in `rcl_interfaces/rosgraph_msgs`, not in this repo
(`third_party/graph-monitor/rosgraph_monitor_msgs/CHANGELOG.rst:11`; `third_party/graph-monitor/rosgraph_monitor_msgs/README.md:8-9`).
The fields below come from the installed Jazzy `rosgraph_msgs` 2.0.4 (`/opt/ros/jazzy/share/rosgraph_msgs/package.xml:5`).

| Message | Field | What the monitor puts there | Cite |
|---|---|---|---|
| `Graph` | `Node[] nodes` | every present, not-ignored node; missing nodes left out | `/opt/ros/jazzy/share/rosgraph_msgs/msg/Graph.msg:1-2`; `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:871-874` |
| `Node` | `string name` | full name, e.g. `/node1` | `/opt/ros/jazzy/share/rosgraph_msgs/msg/Node.msg:4-5`; `monitor.cpp:877` |
| `Node` | `rcl_interfaces/ParameterDescriptor[] parameters` | descriptors from `list_parameters` + `describe_parameters`; a name seen before its descriptor has type `PARAMETER_NOT_SET` | `Node.msg:7-8`; `monitor.cpp:102-127, 879-880` |
| `Node` | `rcl_interfaces/ParameterValue[] parameter_values` | empty, or one value per descriptor in the same order; empty while any value is unknown | `Node.msg:10-14`; `monitor.cpp:154-168, 881` |
| `Node` | `Topic[] publishers`, `Topic[] subscriptions` | one per endpoint (per GID), so one node can list a topic twice | `Node.msg:16-18`; `monitor.cpp:884-898` |
| `Node` | `Service[] service_clients`, `service_servers`, `Action[] action_clients`, `action_servers` | always empty: not filled | `Node.msg:20-24`; `monitor.cpp:863-901` |
| `Topic` | `string name` | topic name | `/opt/ros/jazzy/share/rosgraph_msgs/msg/Topic.msg:3-4`; `monitor.cpp:232` |
| `Topic` | `InterfaceType type` = `string name` + `TypeHash hash` (`uint8 version`, `uint8[32] value`, RIHS01) | type name, e.g. `std_msgs/msg/Bool`; hash from rclcpp; on Humble the hash stays at default | `Topic.msg:6-7`; `/opt/ros/jazzy/share/rosgraph_msgs/msg/InterfaceType.msg:3-8`; `/opt/ros/jazzy/share/rosgraph_msgs/msg/TypeHash.msg:1-4`; `monitor.cpp:233-239` |
| `Topic` | `QoSProfile qos` | the endpoint's discovered QoS | `Topic.msg:9-10`; `monitor.cpp:240` |
| `QoSProfile` | `uint32 depth`; `Duration deadline, lifespan, liveliness_lease_duration`; `uint8 history, reliability, durability, liveliness` with constants | enums cast straight from rclcpp; infinite and unspecified durations become 0, so 0 means "none" | `/opt/ros/jazzy/share/rosgraph_msgs/msg/QoSProfile.msg:7-48`; `monitor.cpp:170-199` |

- No timestamp. The pre-0.3 in-repo `Graph.msg` had `builtin_interfaces/Time timestamp` and `Topic.type` as a plain
  string (`git -C third_party/graph-monitor show 6119187^:rosgraph_monitor_msgs/msg/Graph.msg`, lines 4-5; `...Topic.msg`,
  line 4).
- An integration test keeps the QoS constants equal to rclcpp's
  (`third_party/graph-monitor/rosgraph_monitor_test/test/test_qos_profile_constants.cpp:15-51`). Fast DDS before
  Kilted does not report history and depth (`third_party/graph-monitor/rosgraph_monitor_test/test/test_graph_monitor_launch.py:177-187`).
- Publisher QoS: depth 1, reliable, transient local (`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:62`). A
  late subscriber gets the last graph.
- When: full snapshot, never a diff. It goes out after every graph event
  (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:362`) and after each parameter answer or event that
  changes something (`monitor.cpp:844-846, 958-960, 983-985, 1013-1015`). There is no rate limit and no check that
  the graph changed.
- Size: not stated, not measured. Parameter values ride in every message. A node that holds `robot_description` as a
  parameter puts the whole URDF text in each `/rosgraph` message, so the message is likely tens of KB or more on a
  MoveIt system.

## 5. `rmw_stats_shim`

Result: the shim counts calls inside each watched process. It needs no subscription to user topics, but each process
must opt in, and the opt-in needs a forked `rmw_implementation` built from source.

- **Loading**: not `LD_PRELOAD` and not `RMW_IMPLEMENTATION` (grep finds neither). Each process sets
  `RMW_IMPLEMENTATION_WRAPPER=rmw_stats_shim` (`third_party/graph-monitor/rmw_stats_shim/README.md:19-21, 31-35`).
  A "modified version of `rmw_implementation`" reads it (README says, `third_party/graph-monitor/rmw_stats_shim/README.md:3`).
  CI builds that fork from `github.com/ros-tooling/rmw_implementation`, branch `<distro>-rmw-wrapper`
  (`third_party/graph-monitor/.github/workflows/build.yml:41-53`). The fork's code is not in this repo. The shim
  exports `wrap_<rmw function>` symbols; each takes the real function pointer as its first argument
  (`third_party/graph-monitor/rmw_stats_shim/include/rmw_stats_shim/shim.h:9-16`). `wrap_rmw_init` receives the real
  RMW library handle (`third_party/graph-monitor/rmw_stats_shim/src/shim.cpp:16-21`).
- **Wrapped calls** (`third_party/graph-monitor/rmw_stats_shim/src/shim.cpp`): `rmw_create_node` /
  `rmw_destroy_node` (23-38); `rmw_create_publisher` / `destroy` (40-62); `rmw_publish`,
  `rmw_publish_loaned_message`, `rmw_publish_serialized_message` (64-96); `rmw_create_subscription` / `destroy`
  (98-120); `rmw_take`, `rmw_take_with_info`, `rmw_take_sequence`, `rmw_take_serialized_message[_with_info]`,
  `rmw_take_loaned_message[_with_info]` (122-231). Services and clients are not wrapped.
- **What it measures**: the gap between two successful calls on one endpoint, on the steady clock:

  ```cpp
  // third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:95-105
  void EndpointStatistics::onMessage(MonoTime ts)
  {
    if (!last_ts_) {
      last_ts_ = ts;
      return;
    }
    auto delta = ts - *last_ts_;   // period between two publish (or two take) calls
    last_ts_ = ts;
    period_acc_.accumulate(delta); // rolling window, ROS_TOPIC_STATISTICS_WINDOW_SIZE = 50
    new_data_ = true;
  }
  ```

  The receive side counts at `rmw_take`, so the receive period includes executor delay (README says,
  `third_party/graph-monitor/rmw_stats_shim/README.md:8-10`). Take age = system time now minus the DDS source
  timestamp (`third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:258-272`); it needs synced clocks across
  hosts.
- **What it publishes**: `rosgraph_monitor_msgs/msg/TopicStatistics` on `/topic_statistics`, one publisher per RMW
  node, every `ROS_TOPIC_STATISTICS_PUBLISH_PERIOD` = 1.0 s, default RMW QoS (reliable, volatile, depth 10), only for
  endpoints with new data, and nothing when no endpoint has new data
  (`third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:153-166, 192-200, 274-303, 305-318`). The topic
  name is an env var (`:12-14`). It skips its own publishers and subscriptions to the statistics topic (`:232-235,
  244-247`).
- **Message** (`third_party/graph-monitor/rosgraph_monitor_msgs/msg/TopicStatistic.msg:1-14`;
  `third_party/graph-monitor/rosgraph_monitor_msgs/msg/TopicStatistics.msg:1-5`):
  `TopicStatistics { builtin_interfaces/Time timestamp; TopicStatistic[] statistics }`;
  `TopicStatistic { uint8 statistic_type (PUBLISHED_PERIOD=0, RECEIVED_PERIOD=1, TAKE_AGE=2); string node_name;
  string topic_name; int32 window_count; Duration mean, min, max }`. `min` and `max` were always 0 before 0.3.2
  (`third_party/graph-monitor/rmw_stats_shim/CHANGELOG.rst:6-19`).
- **Cost in each opted-in process**: one extra DDS writer per node in the existing participant (no new participant),
  one timer thread per process (`stat_collector.cpp:316-317`), and one uncontended mutex lock per publish and per take
  (`third_party/graph-monitor/rmw_stats_shim/CHANGELOG.rst:47-50`). Release 0.3.0 aborted every opted-in process at
  exit; 0.3.2 fixes it (`third_party/graph-monitor/rmw_stats_shim/CHANGELOG.rst:51-67`).

## 6. Data path of the monitor

- **How it learns the graph**: the rclcpp graph API of its own node. One watch thread wakes on the rclcpp graph event
  or every 100 ms, and rebuilds the whole graph on each event:

  ```cpp
  // third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:718-731
    const auto wait_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::milliseconds(100));
    while (!shutdown_) {
      if (graph_change_event_->check_and_clear()) {
        try {
          update_graph();   // get_node_names, get_topic_names_and_types, then per topic
        } catch (const std::exception & e) {   // get_publishers_info_by_topic + get_subscriptions_info_by_topic
          RCLCPP_DEBUG(logger_, "Stopping graph watch: %s", e.what());
          break;
        }
        update_event_.set();
      }
      node_graph_->wait_for_graph_change(graph_change_event_, wait_ns);
    }
  ```

  The graph calls are at `monitor.cpp:342-343, 503, 516`. So the poll is event-driven, and the 100 ms is only a
  wake-up bound.
- **How it measures rates**: it does not. It subscribes to `/topic_statistics` (depth 10, reliable) and trusts the shim
  (`third_party/graph-monitor/rosgraph_monitor/src/node.cpp:55-56`). No budget exists; the cost scales with the
  number of opted-in nodes, at 1 message per node per second.
- **Parameters**: one `rclcpp::AsyncParametersClient` per watched node
  (`third_party/graph-monitor/rosgraph_monitor/src/rclcpp_parameter_client.cpp:26-42`). It calls `list_parameters`
  (all names, depth 0), then `describe_parameters` and `get_parameters`, once per node appearance
  (`rclcpp_parameter_client.cpp:65, 89, 114`; `monitor.cpp:953-957`). At most 4 nodes at once, 10 s timeout, retry
  backoff 0.5 s doubling to 5 s (`third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:131-142`;
  `third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/query_queue.hpp:27-55`). Later changes come
  from `/parameter_events` (`node.cpp:57-60`).
- **What it adds to the robot's network**:
  - 1 ROS node (`rosgraph_monitor`, or `graph_monitor` from the launch file), so 1 DDS participant through its rclcpp
    context (ROS 2 behaviour, not code in this repo).
  - Writers: `/diagnostics` (depth 10), `/rosgraph` (transient local) (`node.cpp:61-62`), plus rclcpp's defaults for
    any node (`/rosout`, `/parameter_events`, its own parameter services; not in this repo).
  - Readers: `/topic_statistics`, `/parameter_events` (`node.cpp:55-60`).
  - Service clients: per watched node, one `AsyncParametersClient`, which holds 6 service clients on Jazzy rclcpp
    (`/opt/ros/jazzy/include/rclcpp/rclcpp/parameter_client.hpp:369-377`). Each client is a request writer and a
    response reader in DDS. On the z1 MoveIt sim with tens of nodes, that is hundreds of extra DDS endpoints in the
    monitor's participant (estimate, not measured).
  - Service calls into every watched node: 3 per node appearance, more on retry.
  - A second node from the launch file: `diagnostic_aggregator`
    (`third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:30-38`).
  - README says the class "is built to not initiate any ROS communications"
    (`third_party/graph-monitor/rosgraph_monitor/README.md:94-95`). That holds only for the class without its injected
    parameter client; the shipped node calls services.

## 7. Design

- **Updates**: `/rosgraph` = full snapshot per graph event, unthrottled (section 4). `/diagnostics` = full set of 4
  statuses per 1 s timer. Diffs: none.
- **Layout of large graphs**: not in this repo. README says visualization is out of scope; the Foxglove `ros2-graph`
  extension draws `/rosgraph` (`third_party/graph-monitor/README.md:67-71`; see `foxglove_extensions.md` in this
  folder). README lists `ros2graph_explorer` and `ros2-studio-vscode-plugin` as similar projects and wants "one
  generic visualization component" (`third_party/graph-monitor/README.md:73-82`).
- **Issue model**: one `DiagnosticStatus` per check category, never per issue. Level = worst level in the category
  (except the bug in section 3). Evidence = key-value list of fixed phrase and name. Thresholds = node parameters plus
  the publisher's Deadline QoS. A user tunes by prefix lists, name lists and type lists. Aggregation and the top-level
  state come from the stock `diagnostic_aggregator` (README says, `third_party/graph-monitor/rosgraph_monitor/README.md:66-72`).
- **History**: none. The monitor keeps per-node flags (`missing`, `returned`) and drops endpoints of missing nodes and
  topics with no endpoints (`third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:531-568`). `/rosgraph` keeps
  only the last snapshot (depth 1). No timeline, no log of events beyond `RCLCPP_WARN` "Node %s went missing"
  (`monitor.cpp:414`).
- **Threads**: watch thread, 3 query-queue threads, the executor; one mutex over the graph state
  (`third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:363-378`). CI runs a
  ThreadSanitizer job (`third_party/graph-monitor/.github/workflows/build.yml:101-160`).
- **Design notes**: no REP or design doc in the repo. `DEVELOPING.md` covers pre-commit and the parameter doc
  generator only (`third_party/graph-monitor/DEVELOPING.md:1-30`). A `.claude/CLAUDE.md` states a composability
  philosophy (`third_party/graph-monitor/.claude/CLAUDE.md`).

## 8. Interfaces

- CLI: none. `ros2 launch rosgraph_monitor monitor_launch.yaml` or `ros2 run rosgraph_monitor rosgraph_monitor_node`
  (`third_party/graph-monitor/rosgraph_monitor/README.md:66-78`). No exit codes.
- ROS topics: `/rosgraph` (`rosgraph_msgs/msg/Graph`), `/diagnostics` (`diagnostic_msgs/msg/DiagnosticArray`); with
  the aggregator, `/diagnostics_agg` and `/diagnostics_toplevel_state` (README says,
  `third_party/graph-monitor/rosgraph_monitor/README.md:68`).
- C++ API: `RosGraphMonitor` with `evaluate`, `fill_rosgraph_msg`, `on_topic_statistics`, `on_parameter_event`, and a
  `GraphChangeCallback` (`third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:41-42, 183-213`).
- Web, JSON, MCP or AI, file export: not found.

## 9. Packaging and tests

- **Install**: README says binaries exist on the ROS build farm for Humble, Jazzy, Kilted and Rolling
  (`third_party/graph-monitor/README.md:24-65`). Not checked: this machine has none installed, and `apt-cache policy`
  returned nothing. The monitor needs `rclcpp`, `rclcpp_components`, `diagnostic_*`, `rosgraph_msgs` and
  `generate_parameter_library` (`third_party/graph-monitor/rosgraph_monitor/package.xml:14-26`). Its CMake fails
  without `ROS_DISTRO` (`third_party/graph-monitor/rosgraph_monitor/CMakeLists.txt:18-24`). The shim is useless
  without the forked `rmw_implementation`, which is source-only (section 5).
- **CI**: Humble, Jazzy, Kilted, Lyrical and Rolling, each package alone, all with the shim enabled
  (`third_party/graph-monitor/.github/workflows/build.yml:17-38`). No `RMW_IMPLEMENTATION` is set, so CI tests the
  distro's default RMW only. No mixed-vendor test.
- **Unit tests** (gmock, mocked `NodeGraphInterface` and mocked parameter service): all rules, `/rosgraph` content,
  parameter query bounds, retries, cancels (`third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:59-117, 903-1996`).
  The largest mocked graph has 4 nodes (`test_graph_monitor.cpp:1423`).
- **Live tests** (`launch_testing`, rclpy test nodes, real monitor from the launch file):
  - `/rosgraph` shows an added node, its parameters (types, values, a change, an added and a deleted parameter), an
    added publisher and subscription with type and QoS, and a removed node
    (`third_party/graph-monitor/rosgraph_monitor_test/test/test_graph_monitor_launch.py:210-434`).
  - `/diagnostics_agg` reaches all OK with a 10 Hz publisher that declares a 0.1 s deadline under the shim
    (`third_party/graph-monitor/rosgraph_monitor_test/test/test_diagnostics_launch.py:42-46, 67-81`). This is the only
    end-to-end test of the shim and the rate rule, and it tests only the happy path.
  - No live test of a missing node ERROR, a dead sink, a slow topic or a stale topic.
- **Shim tests**: the rolling window, the timer, and a concurrency test of the collector; no test loads the shim into
  a real RMW (`third_party/graph-monitor/rmw_stats_shim/test/test_stat_collector.cpp:36, 84`;
  `third_party/graph-monitor/rmw_stats_shim/CMakeLists.txt:41-52`).
- **Stated graph size**: not found.

## 10. Licence

Apache License 2.0, copyright 2024 Open Source Robotics Foundation
(`third_party/graph-monitor/LICENSE:1-2, 189-201`). Every `package.xml` says Apache 2.0 (for example
`third_party/graph-monitor/rosgraph_monitor/package.xml:9`). File headers differ in holder only, all
`SPDX-License-Identifier: Apache-2.0`: Bonsai Robotics 2024, Polymath Robotics 2025 and 2026, Rahul Seervi 2026, and
PAL Robotics 2020 on `third_party/graph-monitor/rmw_stats_shim/include/rmw_stats_shim/rolling_mean_accumulator.hpp:1-3`
("Copied from rcppmath", line 12). Apache-2.0 allows copying with the licence text and notices kept. ADR-004 bans
copying only from ros2graph_explorer, so it does not block this repo. roslurk's own licence is still parked; Apache-2.0
fits most choices but not GPLv2.

## 11. roslurk checklist

| Question | Answer | Where |
|---|---|---|
| Needs a ROS install or rclpy | Yes: an rclcpp C++ node built with ament. rclpy only in tests | `third_party/graph-monitor/rosgraph_monitor/package.xml:14-26`; `third_party/graph-monitor/rosgraph_monitor_test/package.xml:15` |
| Adds a ROS node | Yes: `rosgraph_monitor` (plus `diagnostic_aggregator` from the launch file) | `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:52`; `third_party/graph-monitor/rosgraph_monitor/launch/monitor_launch.yaml:20-38` |
| Adds a DDS participant | Yes, through its rclcpp context (ROS 2 behaviour). The shim adds none; it adds writers to existing nodes | `node.cpp:51-52`; `third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:153-166` |
| Sees more than one domain at once | No: one rclcpp context, one domain. No domain code found | `grep -rni domain` hits only an English word in `third_party/graph-monitor/.claude/CLAUDE.md:6` |
| Finds domains by itself | No. Not found | — |
| Reads a system bound to `lo` | Only if the monitor runs with the same RMW config (for example a Cyclone XML on `lo`). No own mechanism, no test | not found |
| Reads Fast DDS and Cyclone nodes together | Likely, through standard DDS interop of its own RMW. Not tested: CI sets no `RMW_IMPLEMENTATION` | `third_party/graph-monitor/.github/workflows/build.yml:36-38` |
| Decodes messages without ROS | No: generated C++ types only | `third_party/graph-monitor/rosgraph_monitor/CMakeLists.txt:35-41` |
| Process info (PID, host, executable) | No. Not found | grep for `pid`, `hostname` finds nothing |
| A rate or bandwidth budget | No budget. Rates come from the opt-in shim; parameter queries are capped at 4 in flight | `third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:135` |
| CLI with JSON and exit codes | No CLI, no JSON, no exit codes | `third_party/graph-monitor/rosgraph_monitor/README.md:66-78` |
| A stated, tested graph size | No. Largest test graph: 4 mocked nodes | `third_party/graph-monitor/rosgraph_monitor/test/test_graph_monitor.cpp:1423` |

## 12. Ideas for roslurk

Verdicts: **absorb** (take the feature into a slice), **reimplement** (write a mechanism fresh), **copy** (take code or
data as is; licence fits), **learn** (a design lesson, no code), **skip**.

| # | Idea | Verdict | Reason | Slice | Where | ADR notes |
|---|---|---|---|---|---|---|
| 1 | Dead-end topic rule: publishers and no subscriptions ("leaf"), subscriptions and no publishers ("dead sink"), with ignore lists by topic name, topic type and subscriber node | absorb | It is `doctor`'s "dead-end topic" check, and roslurk has the counts from discovery alone | `doctor` | `third_party/graph-monitor/rosgraph_monitor/src/monitor.cpp:548-568` | none: discovery only |
| 2 | The default ignore lists: nodes `/_ros2cli_`, `/launch_ros_`, `/transform_listener_impl_`, `/rqt_`, `/rviz_`, `/dummy`; subscribers `/rosbag2_recorder`, `/foxglove_bridge`; types `visualization_msgs/msg/Marker[Array]`, `foxglove_msgs/msg/ImageAnnotations`, `SceneUpdate`; name `/rosout` | copy | Field-tested defaults; Apache-2.0 allows it with the notice kept. Compare with roslurk's infrastructure rule (ADR-022) first | `doctor` | `third_party/graph-monitor/rosgraph_monitor/src/params_decl.yaml:14-51` | ADR-004 does not apply |
| 3 | Deadline QoS as the declared expected period: flag a mean period above deadline × 1.1; never flag "too fast" | absorb | roslurk reads the deadline from discovery for free. In `serve`, a counted topic gets a verdict with no extra subscription. The CLI `doctor` cannot measure rates | `doctor` (serve side) or `inspect` | `monitor.cpp:468-479, 648-668`; `third_party/graph-monitor/rosgraph_monitor/README.md:45-58` | rate only inside ADR-052 and ADR-055; CLI has no rates (ADR-034) |
| 4 | "Stale": a deadline topic with no message for 3 s is an ERROR, not "slow" | absorb | Separates a dead publisher from a slow one; roslurk can see it on any counted topic | `doctor` or `inspect` | `monitor.cpp:650-662`; `params_decl.yaml:58-62` | same as 3 |
| 5 | The checks graph-monitor lacks: QoS mismatch, two types on one topic, duplicate node names | learn | The Working Group's tool leaves exactly roslurk's planned `doctor` checks open, so `doctor` adds value next to it. Key by GID, not by name | `doctor` | `monitor.cpp:497-499, 548`; `third_party/graph-monitor/rosgraph_monitor/include/rosgraph_monitor/monitor.hpp:270` | none |
| 6 | Evidence with numbers: graph-monitor reports only the topic name, not the measured period, the deadline or the node | learn | `doctor` output must say "/x: 14.2 ms mean, deadline 10 ms, node /y" to be useful in a terminal and in JSON | `doctor` | `monitor.cpp:661, 667` | none |
| 7 | Severity: take the max; graph-monitor lets a WARN overwrite an ERROR | learn | `doctor`'s exit code must come from the worst issue; add a test with both kinds at once | `doctor` | `monitor.cpp:673-678`; `/opt/ros/jazzy/include/diagnostic_updater/diagnostic_status_wrapper.hpp:91-95` | none |
| 8 | Node "went missing" and "came back" as events; required versus optional by name prefix | absorb | `trace watch`, `wait` and `timeline` need exactly these events; roslurk gets them from discovery | `trace`, `timeline` | `monitor.cpp:380-424, 586-605` | none |
| 9 | Read `/topic_statistics` when a system already runs the shim | absorb, behind a new ADR | One topic gives publish period, receive period and take age of every endpoint in opted-in processes, at 1 msg per node per second: tiny next to the 5000 msg/s budget. The writer is reliable, depth 10, so a best-effort reader matches. roslurk's message database lacks the type (`src/roslurk/jazzy_msgs.json.gz` has no `rosgraph_monitor_msgs`); the definition is 2 short files. The owner's sims likely do not run the shim (it needs the forked `rmw_implementation`) | `inspect` follow-up or a new `opt-in-stats` slice | `third_party/graph-monitor/rmw_stats_shim/src/stat_collector.cpp:153-166, 274-303`; `third_party/graph-monitor/rosgraph_monitor_msgs/msg/TopicStatistic.msg:1-14` | ADR-052: the page does not name this topic, so ADR-052 needs an amendment; fits ADR-055 |
| 10 | Read `/rosgraph` when a monitor runs | learn now; maybe absorb later | Its only gain over discovery is parameters (names, descriptors, values), which roslurk cannot get: ADR-001 forbids service calls. Costs: the writer is transient local and reliable; a best-effort volatile reader gets no stored sample and waits for the next graph event (DDS rule, not measured). Each message is a full snapshot, unthrottled, and may carry URDF strings. roslurk's database already holds `rosgraph_msgs/msg/Graph` | `inspect` (a parameters tab) | `third_party/graph-monitor/rosgraph_monitor/src/node.cpp:62`; `monitor.cpp:362, 863-901` | ADR-052 amendment; size must fit ADR-055's 4 MB/s |
| 11 | Track parameter changes from `/parameter_events` with no service call | learn | Gives changes only after roslurk starts, never the initial values; useful for `timeline` ("param X changed at t") | `timeline` | `node.cpp:57-60`; `monitor.cpp:800-847` | ADR-052 amendment |
| 12 | Export a roslurk snapshot as `rosgraph_msgs/msg/Graph` JSON (file only) | absorb | Lets Foxglove `ros2-graph` and other WG tools read roslurk's graph. Fields map 1:1 except parameters (left empty; `Node.msg:11-14` allows it). roslurk must never publish it | `release` or `trace` (`dump --format rosgraph`) | `/opt/ros/jazzy/share/rosgraph_msgs/msg/Node.msg:4-24` | ADR-001: no DDS writer, file only |
| 13 | QoS enum values and "0 means infinite or none" in `QoSProfile` | learn | Align roslurk's wire schema names with the WG message, to ease idea 12 | `release` | `/opt/ros/jazzy/share/rosgraph_msgs/msg/QoSProfile.msg:7-48`; `monitor.cpp:170-199` | none |
| 14 | Use wall clock for liveness and rate windows | learn | graph-monitor mixes the shim's system time with the node's ROS time; the owner's sims likely run with `use_sim_time` | `doctor`, `inspect` | `stat_collector.cpp:279-281`; `monitor.cpp:650, 795`; `node.cpp:67` | none |
| 15 | Test the stated contract: `mandatory_topics` promises "must exist" but nothing checks existence | learn | For `trace wait` and `doctor`: an "expected topics" option must report an absent topic, with a test | `trace`, `doctor` | `params_decl.yaml:63-68`; `monitor.cpp:653-655` | none |
| 16 | Snapshot coalescing | learn | graph-monitor sends a full snapshot on every graph event with no limit; roslurk's at-most-one-per-250-ms (ADR-008) is the better choice; keep it | none | `monitor.cpp:340-363, 716-732` | none |
| 17 | The shim mechanism (wrap RMW calls in each process) | skip | It runs inside the watched processes and needs a forked `rmw_implementation`; roslurk has no code in the robot. Reading its output is idea 9 | none | `third_party/graph-monitor/rmw_stats_shim/include/rmw_stats_shim/shim.h:9-16` | conflicts with ADR-001's spirit if roslurk shipped it |
| 18 | Run the monitor as a node, parameter collection by service calls, diagnostics via `diagnostic_msgs` | skip | A node, writers and service calls | none | `node.cpp:51-75`; `rclcpp_parameter_client.cpp:55-132` | conflicts with ADR-001 and ADR-006 |
