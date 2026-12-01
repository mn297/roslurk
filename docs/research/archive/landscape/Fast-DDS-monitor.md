# Fast-DDS-monitor (eProsima DDS Monitor, community edition)

Studied: `third_party/Fast-DDS-monitor` at commit `b2e1b71` (2026-11-19). Read only. Not built, not run.

Answer first: the monitor computes no problem itself. Every problem it shows (incompatible QoS, deadline missed,
liveliness lost, sample lost) comes from the watched Fast DDS processes. Each process must opt in to publish its own
DDS statuses. eProsima's Statistics Backend library reads them and gives the monitor a severity per entity. The monitor
only draws a tree. roslurk's `doctor` must compute a QoS mismatch itself from discovery QoS: the monitor's path does not
exist for Cyclone nodes, and likely not for Jazzy's Fast DDS 2.14 either (section 3.3).

Terms used below:

- **Statistics Backend**: eProsima's C++ library `fastdds_statistics_backend` (repo `Fast-DDS-statistics-backend`). It
  runs inside the monitor process, owns the DDS participant and an in-memory database. It is **not cloned here**. Every
  claim about its inside is marked "likely" or cites the monitor's own headers that call it.
- **Monitor service**: a Fast DDS feature. Each participant publishes the DDS statuses of its own readers and writers on
  the topic `_fastdds_monitor_service_status`
  (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/topic_names.hpp:63`).
- **Statistics topics**: Fast DDS topics named `_fastdds_statistics_*` (latency, throughput, packet counts, physical
  data), published by each process that opts in (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/topic_names.hpp:28-61`).
- **GUID**: the 16-byte DDS id of a participant, reader or writer.
- **RxO rule**: the DDS "requested versus offered" rule that decides if a reader's QoS is compatible with a writer's.

The two Fast DDS paths under `spikes/` are headers of Fast DDS 2.14.7 in roslurk's own discovery spike env
(`spikes/discovery/.pixi/envs/default/include/fastrtps/config.h:21`), not part of the monitor.

## 1. What it is

A desktop GUI (C++, Qt 6 QML) that shows one Fast DDS domain: hosts, users, processes, participants, readers, writers,
topics and locators, plus statistics charts and a problem panel (`third_party/Fast-DDS-monitor/README.md:36-55`). The
open repo is now the community edition; a closed "Pro" edition adds multi-domain, recording, MCP and more (README says,
`third_party/Fast-DDS-monitor/README.md:61-109`).

Activity: first commit 2021-03-08, last 2026-11-19, 270 commits, 19 author names (`git log`). Since 2026-06 the commits
are mostly Pro documentation; the last code changes are the Qt 6.4 bump and the rename to "DDS Monitor" (#311,
2026-08-11). On 2026-04-07 (#293) the open edition was capped at one monitor.

## 2. Features

| Feature | Where |
|---|---|
| Start one monitor on a domain id 0 to 232, typed by the user | `third_party/Fast-DDS-monitor/qml/InitMonitorDialog.qml:65`, `:79-85` |
| Only one active monitor in the free edition | `third_party/Fast-DDS-monitor/src/Engine.cpp:427-433` |
| Start on a Discovery Server network (locator list) | `third_party/Fast-DDS-monitor/src/Engine.cpp:458-497`, `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:553-560` |
| Start from a Fast DDS XML profile | `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:574-581` |
| ROS 2 "Easy Mode" (Vulcanexus Discovery Server by IP) | `third_party/Fast-DDS-monitor/src/Controller.cpp:35-41`, `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:532-539` |
| Problems panel: per-entity tree of DDS statuses, error and warning counters | `third_party/Fast-DDS-monitor/src/Engine.cpp:1544-1842`, `third_party/Fast-DDS-monitor/qml/StatusLayout.qml:64-77`, `:151-157`, `:214-246` |
| Alerts: "new data" and "no data" with threshold, time between triggers, timeout, optional script | `third_party/Fast-DDS-monitor/src/Engine.cpp:2175-2189`, `:1520-1534` |
| Domain view: nested host > user > process > participant > endpoint boxes, topics as vertical lines | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:153-163`, `:1497-1712` |
| Status icon (warning or error) on every box of the domain view | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:627-636` |
| Filter the domain view by topic | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1484-1547` |
| Hide or show metatraffic, proxy and inactive entities (defaults: hidden, hidden, shown) | `third_party/Fast-DDS-monitor/src/Engine.cpp:117-123` |
| Live charts (poll period default 5 s) and historic charts of 18 data kinds | `third_party/Fast-DDS-monitor/qml/DynamicDataKindDialog.qml:166-170`, `third_party/Fast-DDS-monitor/src/backend/backend_utils.cpp:194-237` |
| Summary of medians and sums per entity, refreshed every 10 s | `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:849-900`, `third_party/Fast-DDS-monitor/qml/SummaryView.qml:33-40` |
| Topic spy: one topic at a time, samples as a JSON tree | `third_party/Fast-DDS-monitor/src/Engine.cpp:540-571`, `third_party/Fast-DDS-monitor/docs/rst/user_manual/spy_view.rst:27-29` (docs) |
| Type IDL view, with ROS 2 type demangling on by default | `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:1314-1347`, `third_party/Fast-DDS-monitor/src/Engine.cpp:122` |
| Alias (rename) any entity | `third_party/Fast-DDS-monitor/src/Engine.cpp:2109`, `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:1419` |
| Export chart series to CSV; dump the database to JSON; dump on a schedule | `third_party/Fast-DDS-monitor/src/Engine.cpp:2302-2369`, `third_party/Fast-DDS-monitor/qml/ScheduleClearDialog.qml:347-365` |
| Log of every discovery and status callback with a timestamp | `third_party/Fast-DDS-monitor/src/Engine.cpp:1469-1498` |

## 3. Data path

### 3.1 How it learns the graph

The monitor is a Qt app linked to the Statistics Backend in-process (`third_party/Fast-DDS-monitor/CMakeLists.txt:92-95`,
`:340-344`). The monitor's own code never touches DDS. It calls `StatisticsBackend::init_monitor(domain, ...,
CallbackMask::all(), DataKindMask::none(), DDS_MONITOR_APP, ...)`
(`third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:538-539`). The backend then likely creates one
Fast DDS DomainParticipant in that domain. `DDS_MONITOR_APP` is the app id it announces, so other eProsima tools can
tell it apart.

The backend calls back on each discovered host, user, process, locator, topic, participant, reader and writer
(`third_party/Fast-DDS-monitor/include/dds_monitor/backend/Listener.h:50-92`). Each callback goes into a queue and
crosses to the GUI thread by a queued Qt signal (`third_party/Fast-DDS-monitor/src/Engine.cpp:247-266`, `:1367-1401`).
The monitor then reads the entity back with `get_info` (a JSON object) and edits its list models
(`third_party/Fast-DDS-monitor/src/Engine.cpp:1927-1978`).

Participants, readers and writers likely come from standard DDS discovery. Hosts, users and processes (with PID) come
from the `_fastdds_statistics_physical_data` topic: its type holds `host`, `user` and `process` strings per participant
GUID (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/types.idl:114-120`). The docs tell users to list
`PHYSICAL_DATA_TOPIC` in `FASTDDS_STATISTICS` (`third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:42-47`). So
without that opt-in the physical tree is likely empty.

"Proxy entities" are entities the backend infers from statistics samples whose writer it never discovered (docs say,
`third_party/Fast-DDS-monitor/docs/rst/getting_started/entities.rst:161-171`). Each entity carries
`discovery_source` = `discovery` or `proxy`; the domain view draws proxies in pale colours
(`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:600`, `:1554`).

### 3.2 Where each status comes from

Chain, from the watched process to the screen:

1. The watched Fast DDS process enables the monitor service (`MONITOR_SERVICE_TOPIC` in `FASTDDS_STATISTICS`,
   `third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:42-47`). It then publishes `MonitorServiceStatusData`
   samples keyed by (local entity GUID, status kind)
   (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:77-117`).
2. The Statistics Backend likely subscribes to `_fastdds_monitor_service_status`, stores the latest sample per
   (entity, kind), assigns a `StatusLevel` (OK, WARNING, ERROR), and calls the monitor's listener. Not verifiable here.
3. `Listener::on_status_reported(domain_id, entity_id, kind)` queues a `StatusCallback`
   (`third_party/Fast-DDS-monitor/src/backend/Listener.cpp:203-209`,
   `third_party/Fast-DDS-monitor/include/dds_monitor/backend/StatusCallback.h:33-57`). The callback carries no data,
   only ids and the kind.
4. `Engine::read_callback_(StatusCallback)` logs it, drops dead entities, then calls `update_entity_status`
   (`third_party/Fast-DDS-monitor/src/Engine.cpp:1489-1505`).
5. `update_entity_status` pulls the sample with `get_status_data(id, sample)` and reads `sample.status` for the severity
   (`third_party/Fast-DDS-monitor/src/Engine.cpp:1580-1803`). The monitor never sets a severity itself.

The sample types are backend aliases over Fast DDS monitor-service types
(`third_party/Fast-DDS-monitor/include/dds_monitor/backend/backend_types.h:53-62`). One overload of `get_status_data`
exists per kind (`third_party/Fast-DDS-monitor/include/dds_monitor/backend/SyncBackendConnection.h:222-256`).

### 3.3 QoS mismatch: who computes it

The monitor does **not** compute QoS compatibility. No RxO rule exists in its code: the only QoS logic maps a policy id
to a name (`third_party/Fast-DDS-monitor/src/backend/backend_utils.cpp:503-584`) and to a documentation anchor
(`third_party/Fast-DDS-monitor/src/backend/backend_utils.cpp:630-656`).

The watched Fast DDS process computes it. Its reader or writer finds the mismatch during matching and reports it
through the monitor service. The monitor shows only the kind `EXTENDED_INCOMPATIBLE_QOS`: one entry per remote GUID,
with the list of incompatible policy ids (`third_party/Fast-DDS-monitor/src/Engine.cpp:1725-1782`). It ignores the
older `INCOMPATIBLE_QOS` kind on purpose, because both kinds count the same mismatch
(`third_party/Fast-DDS-monitor/src/Engine.cpp:1793-1796`).

What the watched process must enable: Fast DDS built with statistics, plus the monitor service turned on. RoboStack
Jazzy's Fast DDS 2.14.7 is built with statistics (`spikes/discovery/.pixi/envs/default/include/fastrtps/config.h:104`).
But its monitor-service status enum has no `EXTENDED_INCOMPATIBLE_QOS`
(`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:77-88`). The monitor added
extended support in its v3.2.0, built on Fast DDS 3.2
(`third_party/Fast-DDS-monitor/docs/rst/notes/previous_versions/v3.2.0.rst:6`). So against Jazzy nodes the Problems
panel likely shows no QoS mismatch at all. Untested. A Cyclone node never publishes the monitor service.

The policies the monitor links to a compatibility rule are Durability, Presentation, Deadline, Latency budget,
Ownership, Liveliness, Reliability, Destination order and Resource limits
(`third_party/Fast-DDS-monitor/src/backend/backend_utils.cpp:635-652`). That is the standard DDS RxO set.

### 3.4 Rates

The monitor subscribes to no user topic for rates. Rates and bandwidth come from statistics topics that each watched
process publishes after opting in (`PUBLICATION_THROUGHPUT_TOPIC`, `SUBSCRIPTION_THROUGHPUT_TOPIC`, `DATA_COUNT_TOPIC`
and so on, `third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:42-47`). The backend stores them; the monitor
queries `get_data(kind, sources, targets, bins, start, end, statistic)`
(`third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:950-996`). Live charts call it on a timer
(`third_party/Fast-DDS-monitor/qml/DynamicStatisticsChartView.qml:108-118`). The monitor passes `DataKindMask::none()`,
so it gets no per-sample data callback; it only polls. No rate budget exists. The only cap is one spied topic at a time
(docs, `third_party/Fast-DDS-monitor/docs/rst/user_manual/spy_view.rst:27-29`).

### 3.5 What it adds to the watched network

- One DDS participant, created by the backend, with app id `DDS_MONITOR`
  (`third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:538-539`; icon
  `third_party/Fast-DDS-monitor/resources/images/app_icons/DDS_MONITOR.svg`).
- Readers on the statistics topics and the monitor-service topic: likely, inside the backend. Not verifiable here.
- One reader on the spied topic while the spy runs (`third_party/Fast-DDS-monitor/src/Engine.cpp:547`).
- No ROS node. No DDS writer found in the open code. Pro adds a topic publisher (README says,
  `third_party/Fast-DDS-monitor/README.md:99`).
- In the watched processes: the user must set `FASTDDS_STATISTICS`, which makes each process create extra statistics
  writers. That is a change to the watched system, done by the user.

### 3.6 Discovery Server

The monitor joins a Discovery Server network from a locator list such as `127.0.0.1:11811;192.168.1.2:12000`
(`third_party/Fast-DDS-monitor/src/Engine.cpp:458-497`; docs
`third_party/Fast-DDS-monitor/docs/rst/getting_started/monitor.rst:61-83`). Which client role the backend uses (client
or super client): not found.

### 3.7 ROS 2 awareness

- No `ros_discovery_info`: the string appears nowhere in `src`, `include` or `qml`. ROS 2 participants show as `/`; the
  tutorial tells the user to set aliases by hand (`third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:105-110`).
  There are no node names.
- No topic name demangling: topics show as `rt/chatter`
  (`third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:80-82`).
- Type name demangling only, in the IDL view, done by the backend
  (`third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:1328-1347`,
  `third_party/Fast-DDS-monitor/qml/TabLayout.qml:383-388`).
- `ros_discovery_info` and the statistics topics are hidden as "metatraffic" by default
  (`third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:128-136`, `third_party/Fast-DDS-monitor/src/Engine.cpp:121`).

## 4. Design

### 4.1 How it pushes updates to the UI

- Lists and the problem tree: event-driven, incremental. Each backend callback edits one Qt model row
  (`third_party/Fast-DDS-monitor/src/Engine.cpp:1418-1505`). No snapshot, no diff.
- Domain view: a full JSON pull, `controller.get_domain_view_graph(domain)`, then a full rebuild
  (`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1484-1497`). It reloads only when the tab opens, on the
  "Refresh" button, or after an alias change (`third_party/Fast-DDS-monitor/qml/TabLayout.qml:287-293`,
  `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1424-1427`, `third_party/Fast-DDS-monitor/qml/TabLayout.qml:1045-1055`).
  A retry timer with a doubling interval re-pulls until all connections are drawn
  (`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1454-1468`, `:1712`). I found no other caller, so the domain
  view does not follow discovery live.
- Charts and summary: polling timers (5 s default, 10 s for the summary; see section 2).

### 4.2 Layout of large graphs

No layout algorithm. The domain view is nested vertical lists (host, user, process, participant, endpoints) on the left
and a horizontal list of topics drawn as vertical bars (`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:153-163`,
`:513-515`). Each endpoint gets a horizontal arrow to its topic bar
(`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1375-1400`). The only scale tool is the topic filter
(`third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1484-1547`). No graph size is stated or tested.

### 4.3 How it models an issue

Three separate "issue" streams exist:

1. **Problems** (DDS statuses from watched processes), in `entity_status_model_`
   (`third_party/Fast-DDS-monitor/src/Engine.cpp:179-184`, shown by
   `third_party/Fast-DDS-monitor/qml/StatusLayout.qml:151-157`).
2. **Alerts** (user rules evaluated by the backend), in `alert_message_model_`
   (`third_party/Fast-DDS-monitor/src/Engine.cpp:1507-1542`).
3. **Issues** (the monitor's own errors, such as "only one active monitor"), in `issue_model_`
   (`third_party/Fast-DDS-monitor/src/Engine.cpp:1985-1990`, `:799-807`).

#### Problem kinds

| Kind | Source | Severity | Evidence shown | Code |
|---|---|---|---|---|
| `EXTENDED_INCOMPATIBLE_QOS` | monitor service, via backend | `sample.status`; docs: error | per remote entity: its alias and kind (or raw GUID if unknown), each incompatible policy name, a link to the rule | `third_party/Fast-DDS-monitor/src/Engine.cpp:1705-1790` |
| `INCOMPATIBLE_QOS` | monitor service | ignored | none (double count) | `third_party/Fast-DDS-monitor/src/Engine.cpp:1793-1796` |
| `DEADLINE_MISSED` | monitor service | `sample.status`; docs: warning | total count, last instance handle | `third_party/Fast-DDS-monitor/src/Engine.cpp:1582-1611` |
| `LIVELINESS_LOST` (writer side) | monitor service | `sample.status`; docs: warning | total count | `third_party/Fast-DDS-monitor/src/Engine.cpp:1668-1686` |
| `LIVELINESS_CHANGED` (reader side) | monitor service | `sample.status`; docs: not listed | alive count, not-alive count, last publication handle | `third_party/Fast-DDS-monitor/src/Engine.cpp:1631-1667` |
| `SAMPLE_LOST` | monitor service | `sample.status`; docs: warning | total count | `third_party/Fast-DDS-monitor/src/Engine.cpp:1687-1704` |
| `INCONSISTENT_TOPIC` | monitor service | `sample.status`; docs: not listed | total count | `third_party/Fast-DDS-monitor/src/Engine.cpp:1612-1630` |
| `CONNECTION_LIST` | monitor service | not a problem; ignored | none | `third_party/Fast-DDS-monitor/src/Engine.cpp:1791` |
| `PROXY` | monitor service | not a problem; ignored | none | `third_party/Fast-DDS-monitor/src/Engine.cpp:1792` |

The docs state the severity split: errors "prevent DDS entities from communicating", and only `INCOMPATIBLE_QOS` is an
error; `LIVELINESS_LOST`, `DEADLINE_MISSED` and `SAMPLE_LOST` are warnings
(`third_party/Fast-DDS-monitor/docs/rst/user_manual/chart_panel/problem_summary.rst:21-44`). The thresholds that turn a
count into WARNING are inside the backend: not found. All counts are totals since the entity started, not windowed.

#### The data structure

A tree of `StatusTreeItem` (`third_party/Fast-DDS-monitor/include/dds_monitor/model/tree/StatusTreeItem.h:58-200`):

```text
entity row        (id, name "DataReader: x", level, description, guid)   <- one per entity
  kind row        (id, kind, "Extended Incompatible QoS", level)         <- one per kind; a new report replaces it
    policy row    ("Reliability:", level, link to the rule)
      leaf        ("Remote entity: <alias> (DataWriter)", guid)          <- evidence
```

- One top-level row per entity, found by id or created (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:604-625`).
- Adding a kind row replaces an older row of the same entity and kind
  (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:365-389`).
- The entity's counter is the number of leaves at the given level
  (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeItem.cpp:245-256`, `:402-415`).
- Global counters: per-entity error and warning counts, plus `shared_errors[entity][remote_guid]`, the errors one entity
  owes to a remote entity (`third_party/Fast-DDS-monitor/include/dds_monitor/Controller.h:67-77`).
- When an entity dies, its row goes, and every "Remote entity" leaf that points at its GUID goes from the other rows
  (`third_party/Fast-DDS-monitor/src/Engine.cpp:1844-1925`,
  `third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:390-393`).
- The panel filters to one entity on request (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:81-105`).

Quirks found by reading:

- A status that returns to OK adds nothing and removes nothing: every branch acts only when
  `sample.status != OK_STATUS` (for example `third_party/Fast-DDS-monitor/src/Engine.cpp:1587`). A fixed problem likely
  stays listed until its entity dies or the user clears it.
- An entity row keeps the severity it had when created: `getTopLevelItem` returns the old row unchanged
  (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:612-619`), and nothing calls the level setter
  (`third_party/Fast-DDS-monitor/src/model/tree/StatusTreeItem.cpp:343-347`). An entity first flagged with a warning
  likely keeps a warning icon after an error arrives. Untested.

#### Alerts

An alert is a rule on a domain, host, user and topic name: kind (`NEW_DATA` or `NO_DATA`), threshold, time between
triggers, timeout and an optional script (`third_party/Fast-DDS-monitor/src/Engine.cpp:2175-2189`). The backend
evaluates it on a polling period (`third_party/Fast-DDS-monitor/src/Engine.cpp:2203-2207`). `NEW_DATA` reports a
`DATA_COUNT` sample; `NO_DATA` reports a `SUBSCRIPTION_THROUGHPUT` sample
(`third_party/Fast-DDS-monitor/src/Engine.cpp:1523-1534`). Both need statistics from the watched process.

### 4.4 History

- The backend keeps time series since the monitor started; historic charts default to that start
  (`third_party/Fast-DDS-monitor/src/Engine.cpp:1187-1200`).
- Dead entities stay visible ("inactive") until the user deletes them
  (`third_party/Fast-DDS-monitor/src/Engine.cpp:120`, `third_party/Fast-DDS-monitor/docs/rst/user_manual/application_menu.rst:127-132`).
- A scheduler dumps the whole database to `<name>_<timestamp>.json` every N seconds and can clear old data
  (`third_party/Fast-DDS-monitor/qml/ScheduleClearDialog.qml:347-365`).
- No graph timeline and no replay in the open code. Pro records to MCAP or SQLite and replays (README says,
  `third_party/Fast-DDS-monitor/README.md:92`, `:103`).

## 5. Interfaces

- GUI only. `main()` reads no arguments (`third_party/Fast-DDS-monitor/src/main.cpp:31-58`). No CLI, no exit codes.
- JSON: database dump with keys `datareaders`, `datawriters`, `domains`, `hosts`, `locators`, `participants`,
  `processes`, `topics`, `users`, `version` (`third_party/Fast-DDS-monitor/src/Engine.cpp:2363-2369`; format in docs
  `third_party/Fast-DDS-monitor/docs/rst/user_manual/export_data.rst:57-87`).
- CSV: one column per chart series, four header rows (data kind, chart name, unit, series name)
  (`third_party/Fast-DDS-monitor/src/Engine.cpp:2302-2361`; docs `third_party/Fast-DDS-monitor/docs/rst/user_manual/export_data.rst:28-45`).
- MCP: Pro only, closed. Docs say an assistant can read entities, QoS, the Problems panel and alerts, and act in the
  window in "plans" of up to 20 changes (`third_party/Fast-DDS-monitor/docs/rst/user_manual/pro/ai_assistants.rst`).

## 6. Packaging and tests

- Users install a `.run` installer or an AppImage from eProsima's site (docs,
  `third_party/Fast-DDS-monitor/docs/rst/installation/linux.rst:12-23`), or build with colcon from
  `third_party/Fast-DDS-monitor/dds_monitor.repos` (Fast DDS 3.x, Statistics Backend 2.x).
- Tests do not cover the live parts. Four test files exist. The blackbox test only checks that `Engine::enable()` sets a
  flag (`third_party/Fast-DDS-monitor/test/blackbox/static_mock/BlackboxStaticMockTest.cpp:50-61`). The listener test is
  a `TODO` (`third_party/Fast-DDS-monitor/test/unittest/backend/SyncBackendConnectionTest.cpp:46-49`). The rest test
  string conversions. Linux CI builds with `-DBUILD_APP_TESTS=OFF`
  (`third_party/Fast-DDS-monitor/.github/workflows/configurations/Linux/colcon.meta:17`).
- Two mock backends exist (static and complex). Neither models statuses: `status` does not occur in either mock
  `StatisticsBackend.cpp`. The problem panel has no test.

## 7. Licence

- `LICENSE` is the GNU GPL version 3 (`third_party/Fast-DDS-monitor/LICENSE:1-2`). eProsima file headers say "either
  version 3 of the License, or (at your option) any later version", so GPL-3.0-or-later
  (`third_party/Fast-DDS-monitor/include/dds_monitor/backend/StatusCallback.h:6-7`).
- Different headers:
  - MIT (Maurizio Ingrassia, 2021) above the eProsima GPL header in the status tree files, for example
    `third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:1-23` and `:25-30`; also
    `StatusTreeItem.cpp/.h`, `StatusTreeModel.h`, `qml/StatusTreeView.qml`, `qml/StatusTreeViewItem.qml`.
  - LGPL-2.1 or GPL-3.0 (Tepee3D) in `third_party/Fast-DDS-monitor/src/model/ListModel.cpp:1-22`, `ListItem.cpp`,
    `SubListedListModel.cpp`.
  - Qt Company LGPL-3 in six QML controls under `qml/QtQuick/Controls/eProsimaBrand/` (ItemDelegate, ScrollBar,
    SplitView, TabButton, ToolBar, ToolButton), for example
    `third_party/Fast-DDS-monitor/qml/QtQuick/Controls/eProsimaBrand/ToolBar.qml:3-8`.
  - No header in 18 files (for example `third_party/Fast-DDS-monitor/src/io/ClipboardHandler.cpp`); the repo licence
    then applies.
- No Apache-2.0 file in this repo. The Fast DDS IDL that defines the monitor-service types is Apache-2.0
  (`spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:3`). The Statistics
  Backend's licence: not checked (not cloned).
- What copying binds roslurk to: copying any eProsima file, or a close translation of it, makes roslurk a derivative work
  under GPL-3.0-or-later. If roslurk is distributed, its whole source must then ship under GPL-3.0 (or later). ADR-004
  leaves this choice to the licence, and the licence choice sits in the `release` slice, still open. Facts (status
  kinds, policy ids, the RxO policy list) are not copyrightable and come from the DDS spec and Apache-2.0 Fast DDS IDL.

## 8. roslurk checklist

| Question | Answer | Evidence |
|---|---|---|
| Needs a ROS install or rclpy | No. Needs Qt 6, Fast DDS and the Statistics Backend | `third_party/Fast-DDS-monitor/CMakeLists.txt:92-95`, `third_party/Fast-DDS-monitor/package.xml:20-22` |
| Adds a ROS node | No | same |
| Adds a DDS participant | Yes, one, created by the backend (likely); plus a reader per spied topic | `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:538-539`, `third_party/Fast-DDS-monitor/src/Engine.cpp:547` |
| Sees more than one domain at once | No in the open code (one monitor); Pro: yes (README says) | `third_party/Fast-DDS-monitor/src/Engine.cpp:427-433`, `third_party/Fast-DDS-monitor/README.md:86` |
| Finds domains by itself | No; the user types the id | `third_party/Fast-DDS-monitor/qml/InitMonitorDialog.qml:79-85` |
| Reads a system bound to `lo` | Not found. An XML profile might restrict the transport to `lo`; untested | `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:574-581` |
| Reads Fast DDS and Cyclone nodes together | Graph: likely (each participant carries `dds_vendor`; icons exist only for Fast DDS and Safe DDS). Problems, statistics, PID: Fast DDS only, with opt-in | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1051-1064`, `third_party/Fast-DDS-monitor/docs/rst/ros/ros.rst:16` |
| Decodes messages without ROS | Yes, the spy decodes to JSON inside the backend (docs say; mechanism not visible) | `third_party/Fast-DDS-monitor/src/Engine.cpp:540-571`, `third_party/Fast-DDS-monitor/docs/rst/user_manual/spy_view.rst:10-11` |
| Process info (PID, host, executable) | PID, host and user: yes, if each process publishes physical data. Executable: the `process` string; its content not verified | `third_party/Fast-DDS-monitor/src/model/physical/ProcessModelItem.cpp:45-48`, `spikes/discovery/.pixi/envs/default/include/fastdds/statistics/types.idl:114-120` |
| A rate or bandwidth budget | No. Rates come from the processes; one spy at a time | `third_party/Fast-DDS-monitor/docs/rst/user_manual/spy_view.rst:27-29` |
| CLI with JSON and exit codes | No CLI. JSON dump and CSV from the GUI | `third_party/Fast-DDS-monitor/src/main.cpp:31-58`, `third_party/Fast-DDS-monitor/src/Engine.cpp:2302-2369` |
| A stated, tested graph size | Not found | none |

## 9. Ideas for roslurk

| # | Idea | Verdict | Reason | Slice | Evidence |
|---|---|---|---|---|---|
| 1 | Finding shape: one row per entity, one child per kind, leaves hold evidence (remote endpoint, policy). A newer finding of the same kind replaces the old one | absorb | Matches what `doctor` must print and `serve` must show; gives stable grouping for JSON | `doctor` | `third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:365-389`, `third_party/Fast-DDS-monitor/src/Engine.cpp:1721-1785` |
| 2 | Compute QoS compatibility in roslurk from discovery QoS, per (reader, writer) pair, per policy, naming both ends | reimplement | The monitor's path needs the watched process to report it; Cyclone never does, Jazzy's Fast DDS 2.14 likely lacks the extended kind. roslurk already reads QoS from discovery. Write the RxO rules fresh from the DDS spec; the policy list to cover is Durability, Presentation, Deadline, Latency budget, Ownership, Liveliness, Reliability, Destination order | `doctor` | `third_party/Fast-DDS-monitor/src/backend/backend_utils.cpp:635-652`, `spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:77-88` |
| 3 | Two severities: error = the pair cannot talk (QoS mismatch); warning = it talks badly. Count per entity and in total | absorb | A clear rule for `doctor`'s exit code and the page's badge. `doctor` needs its own exit-code mapping beyond ADR-028's 0/1/2 (new ADR) | `doctor` | `third_party/Fast-DDS-monitor/docs/rst/user_manual/chart_panel/problem_summary.rst:21-44`, `third_party/Fast-DDS-monitor/include/dds_monitor/Controller.h:67-77` |
| 4 | Drop a finding when either end leaves; recompute a finding's severity from its current evidence | learn | The monitor gets the first half right and the second half wrong (stale rows, frozen entity level). roslurk's snapshot recompute avoids both if each `doctor` run starts from the current graph | `doctor` | `third_party/Fast-DDS-monitor/src/Engine.cpp:1844-1896`, `third_party/Fast-DDS-monitor/src/model/tree/StatusTreeModel.cpp:612-619` |
| 5 | Name the remote end by alias and kind, fall back to the raw GUID when unknown | absorb | A mismatch with an unnamed end is not actionable; roslurk has node names from `ros_discovery_info`, so it can do better | `doctor` | `third_party/Fast-DDS-monitor/src/Engine.cpp:1748-1774` |
| 6 | Link each finding to its rule (one doc anchor per policy) | absorb | Short output, deep detail on demand | `doctor` | `third_party/Fast-DDS-monitor/src/Engine.cpp:1734-1746` |
| 7 | Time-stamped event log: "New DataWriter discovered", "Status reported for X: KIND" | absorb | The same line format suits `roslurk watch` output | `trace` | `third_party/Fast-DDS-monitor/src/Engine.cpp:1469-1498` |
| 8 | Read the Fast DDS monitor-service topic to add deadline missed, liveliness lost and sample lost, for processes that opt in | learn | Only the watched process sees these; discovery cannot. But it is a subscription to a vendor topic: ADR-001 forbids subscriptions, ADR-052 allows only topics a page names in `serve`, ADR-055 budgets them. Needs a new ADR; parked. The types are Apache-2.0 IDL, so decoding is licence-safe | new (parked) | `spikes/discovery/.pixi/envs/default/include/fastdds/statistics/monitorservice_types.idl:90-117`, `third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:42-47` |
| 9 | Print the `FASTDDS_STATISTICS` line a user would set to get vendor rates | learn | Helps users who want rates without a subscription. Conflicts with ADR-033 (env prints two variables) if added to `env` | `release` | `third_party/Fast-DDS-monitor/docs/rst/ros/jazzy/jazzy.rst:42-47` |
| 10 | Mark where each entity fact came from (`discovery` versus inferred) and dim inferred ones | learn | roslurk joins discovery, `ros_discovery_info` and `ss`; provenance helps `trace` and `timeline` explain a ghost node | `timeline` | `third_party/Fast-DDS-monitor/docs/rst/getting_started/entities.rst:161-171`, `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1554` |
| 11 | Keep dead entities as "inactive", shown by default, cleared by the user | learn | Fits `timeline`: show the node that died, greyed, until the user moves on | `timeline` | `third_party/Fast-DDS-monitor/src/Engine.cpp:120`, `third_party/Fast-DDS-monitor/src/backend/SyncBackendConnection.cpp:1014-1017` |
| 12 | Periodic full JSON dump with a timestamped name | learn | A cheap history, but coarse. roslurk's `timeline` should record change events (ADR-008 already gives full snapshots per change) | `timeline` | `third_party/Fast-DDS-monitor/qml/ScheduleClearDialog.qml:347-365` |
| 13 | "No data for T" alert with timeout | learn | Maps to `roslurk wait`. The monitor needs vendor throughput; roslurk would need a subscription, so in the CLI it conflicts with ADR-052 and ADR-055. Running a script on trigger is out of scope (ADR-001 spirit) | `trace` | `third_party/Fast-DDS-monitor/src/Engine.cpp:2175-2189`, `:1529-1533` |
| 14 | Physical grouping view: host > user > process > participant | learn | A useful second grouping once `release` adds PID and executable | `release` | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:1550-1700` |
| 15 | Topic "bus" layout (topics as vertical bars) | skip | No layout algorithm, manual refresh; roslurk's ELK layout already does more | none | `third_party/Fast-DDS-monitor/qml/DomainGraphLayout.qml:153-163` |
| 16 | MCP server over the monitor's state | learn | Pro-only and closed; shows demand. roslurk's `dump --json` is the natural base for a read-only MCP slice | new | `third_party/Fast-DDS-monitor/README.md:104` |
| 17 | Topic publisher, alert scripts | skip | Publishing and running actions break ADR-001 | none | `third_party/Fast-DDS-monitor/README.md:99` |
| 18 | Copy the status tree code or any eProsima file | skip | GPL-3.0-or-later would bind roslurk's licence (ADR-004); Qt code is of no use to a Python and React stack | none | `third_party/Fast-DDS-monitor/LICENSE:1-2` |

Doc mismatch worth knowing: the docs still say "Several Domains can be monitored at the same time"
(`third_party/Fast-DDS-monitor/docs/rst/getting_started/monitor.rst:17`), but the code refuses a second monitor
(`third_party/Fast-DDS-monitor/src/Engine.cpp:427-433`).
