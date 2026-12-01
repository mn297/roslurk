# CycloneDDS Insight

Notes for roslurk. Studied at commit `6c872ed` (2026-11-15), version 11.1.0. I read the code only. I did not run the
tool: it joins DDS domain 0 by default.

All cites are relative to the roslurk repo root. "README says" or "docs say" marks a claim read only in a README or
manual.

## Answer first

- Insight computes QoS compatibility itself, from the QoS in discovery data, in `qos_match`
  (`third_party/cyclonedds-insight/src/dds_access/dds_qos.py:19`). It does not read Cyclone's
  requested/offered-incompatible-QoS status for other programs' endpoints. It reads that status only on its own test
  readers and writers, and only writes it to the log.
- Of its 14 checks, 8 work, 5 never fire (dead code or bugs), 1 is an approximation. Type compatibility is a TODO: it
  compares type names only.
- It joins as one plain Cyclone participant per domain. It has no ROS awareness at all: no `rt/` handling, no
  `ros_discovery_info`, no node names.
- It adds entities that other programs see: a participant per joined domain, a user DataReader on topic `CMParticipant`
  in every domain, up to 8 probe participants during a domain scan, and readers and writers on demand.
- Licence: EPL-2.0 OR EDL-1.0 (BSD-3-Clause). roslurk may copy code under EDL-1.0 if it keeps the notice.

Terms used below:

- **Builtin topics**: the discovery data every DDS participant publishes. `DCPSParticipant` (from SPDP, the participant
  discovery protocol), `DCPSPublication` and `DCPSSubscription` (from SEDP, the endpoint discovery protocol).
- **RxO** ("requested vs offered"): the DDS rule that a reader's requested QoS must be no stronger than a writer's
  offered QoS, policy by policy. If a pair fails it, DDS does not connect them.
- **XTypes**: the OMG spec for typed DDS data. **TypeLookup** is its request/reply service that fetches a type
  description from a remote participant. **XCDR1/XCDR2** are its two byte encodings.
- **Debug monitor**: a Cyclone feature (`Internal/MonitorPort`) that serves a process's DDS counters as JSON over TCP.

## 1. What it is

A desktop GUI (PySide6 and QML) for a DDS system. It shows domains, topics, readers and writers with their QoS,
processes grouped by host, a process-to-domain graph, and Cyclone traffic counters. It also creates readers and writers
to test a system (Listener, Tester, Shapes demo). It is an Eclipse project.

Activity: first commit 2024-04-03, last commit 2026-11-15, 259 commits (48 in 2024, 94 in 2025, 117 in 2026; 77 in the
last six months). Authors: Sven Trittler 252, Erik Boasson 6 (two spellings), the otterdog bot 1. Tags 11.0.0, 11.0.1,
11.1.0 (`third_party/cyclonedds-insight/src/version.py:12`). One active maintainer.

## 2. Features

| Feature | Where |
| --- | --- |
| Domain tree with topics; a warning triangle on a topic with a QoS mismatch | `third_party/cyclonedds-insight/src/models/overview_model/tree_model.py:127-162`, `third_party/cyclonedds-insight/src/views/TopicOverview.qml:118-127` |
| Full QoS of each endpoint, one policy per line | `third_party/cyclonedds-insight/src/models/endpoint_model.py:173-179` |
| QoS mismatch per reader-writer pair | `third_party/cyclonedds-insight/src/dds_access/dds_data.py:94-111`, `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:19-95` |
| Partition highlighter: pick a partition, see which endpoints match it, with Cyclone's wildcard rules | `third_party/cyclonedds-insight/src/models/endpoint_model.py:243-260`, `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:263-326` |
| Process tree: domain, host, process, participant, topic, endpoint | `third_party/cyclonedds-insight/src/models/participant_model.py:26-35`, `third_party/cyclonedds-insight/src/models/participant_model.py:224-267` |
| Host, process name, PID and addresses from participant properties | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:27-30`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:67-86`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:123-141` |
| DDS vendor from the GUID prefix (25 vendor ids) | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:37-63`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:104-112` |
| Node view: a process-to-domain graph with a force layout and host groups | `third_party/cyclonedds-insight/src/models/graph_model.py:272-325`, `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:440-656` |
| Node size from participant, topic and endpoint counts on a log scale | `third_party/cyclonedds-insight/src/models/graph_model.py:425-460` |
| Edge bandwidth (bytes/s) and a Statistics tab from the Cyclone debug monitor | `third_party/cyclonedds-insight/src/models/graph_model.py:48-140`, `third_party/cyclonedds-insight/src/models/statistics_model.py:54-181` |
| Domain scan of domains 0 to 232 with probe participants, on a button | `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:25-46`, `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:202-209`, `third_party/cyclonedds-insight/src/views/DomainDiscoveryView.qml:192` |
| Listener (echo): a reader on any topic; the type comes from TypeLookup or from imported IDL | `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:189-198`, `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:257-263` |
| Per sample: writer GUID, writer process, source time, transmission time | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:212-268`, `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:107-129` |
| Instance view: the latest sample per DDS instance | `third_party/cyclonedds-insight/src/models/listener/receiver_model.py:147-168` |
| Tester: create writers; write, dispose, unregister | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:86-108`, `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:169-173` |
| Shapes demo (publishes shapes) | `third_party/cyclonedds-insight/src/models/shapes_demo_model.py:273`, `third_party/cyclonedds-insight/src/models/shapes_demo_model.py:305` |
| Cyclone XML editor with XSD completion and a network interface list | `third_party/cyclonedds-insight/src/models/dds_config_model.py:42-104`, `third_party/cyclonedds-insight/src/main.py:171-175` |
| Rotating log file (5 MB, 7 files) | `third_party/cyclonedds-insight/src/utils/logger_config.py:54-68` |

## 3. Data path

### How it learns the graph

- It creates one `DomainParticipant(domain_id)` per domain with default QoS. A ref-counted factory shares it:
  `third_party/cyclonedds-insight/src/dds_access/domain_participant_factory.py:22-26`.
- It opens builtin readers on `DCPSParticipant`, `DCPSPublication` and `DCPSSubscription`:
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:118-131`. It adds `DCPSTopic` when the bindings
  have topic discovery: `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:133-136`.
- A WaitSet waits forever. Each wake takes every sample. NotRead + Alive means new; NotAliveDisposed means gone:
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:159`,
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:173-194`.
- It hides builtin topic names (`DCPS*`, OpenSplice `CM*`):
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:31-36`.
- OpenSplice support: it creates a user DataReader on topic `CMParticipant`, partition `__BUILT-IN PARTITION__`,
  reliable, transient-local, in every joined domain:
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:138-152`. Every other participant sees this reader
  in SEDP.
- If a session fails, it retries after 1, 2, 4, 8, then 10 s:
  `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:79-107`.
- Config: `CYCLONEDDS_URI` from the environment, or an XML saved in Insight's settings:
  `third_party/cyclonedds-insight/src/models/dds_config_model.py:56-71`. The default saved XML sets `ParticipantIndex
  auto`: `third_party/cyclonedds-insight/src/models/dds_config_model.py:9-16`. `run.sh` points at `cyclone.xml`
  (`third_party/cyclonedds-insight/run.sh:4`), which enables topic discovery endpoints and a debug monitor on any port
  (`third_party/cyclonedds-insight/cyclone.xml:5`, `third_party/cyclonedds-insight/cyclone.xml:8`). The packaged app
  bundles no XML (`third_party/cyclonedds-insight/main.spec:57`). So a packaged install likely runs on Cyclone defaults
  unless the user sets a config.
- Domains at start: the `general/domains` setting, plus every `<Domain Id>` in `CYCLONEDDS_URI`, else domain 0:
  `third_party/cyclonedds-insight/src/main.py:218-239`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:160-201`.
- Bug: `DdsData.add_topic` returns early when the domain exists, so `DCPSTopic` samples never reach the model (and a
  missing domain would raise `KeyError`): `third_party/cyclonedds-insight/src/dds_access/dds_data.py:414-417`.
- Gap: when an endpoint's QoS changes, the model keeps the old QoS, because it adds a key only once:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:58-66`.

### How it measures rates

- It never subscribes to measure a rate.
- Bandwidth comes from the Cyclone debug monitor. Insight reads each participant's `__DebugMonitor` property
  (`tcp/ip:port`) and sends `GET http://ip:port/` every 3 s:
  `third_party/cyclonedds-insight/src/models/graph_model.py:43`,
  `third_party/cyclonedds-insight/src/models/graph_model.py:66-75`,
  `third_party/cyclonedds-insight/src/models/graph_model.py:314-325`. It sums `sent_bytes` over writers and
  `received_bytes` over readers per process, then computes bytes/s as delta over elapsed time:
  `third_party/cyclonedds-insight/src/models/graph_model.py:88-128`. The Statistics tab adds retransmitted bytes,
  ACK and NACK counts, and matched reliable readers:
  `third_party/cyclonedds-insight/src/models/statistics_model.py:109-181`,
  `third_party/cyclonedds-insight/src/models/statistics_model.py:276-305`.
- Only Cyclone programs with `Internal/MonitorPort` enabled answer. Docs say so:
  `third_party/cyclonedds-insight/docs/manual/user_manual/statistics.rst:26-28`. ROS 2 nodes likely do not enable it.
- No budget. The Listener keeps every sample in an unbounded list:
  `third_party/cyclonedds-insight/src/models/listener/receiver_model.py:157`. Its reader takes one sample per wake:
  `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:216`.

### What it adds to the robot's network

| Entity | When | Where |
| --- | --- | --- |
| 1 DDS participant per joined domain | always | `third_party/cyclonedds-insight/src/dds_access/domain_participant_factory.py:26` |
| 1 user DataReader on `CMParticipant` per domain | always | `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:148-150` |
| Up to 8 probe participants at once, 3.8 s each, over all 233 domains | on "scan" | `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:25`, `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:35`, `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:202-209` |
| TypeLookup requests to a remote participant | when the Listener needs a type | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:204-212` (the request itself happens inside Cyclone: `.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/dynamic.py:55`) |
| User readers and writers | Listener, Tester, Shapes demo | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:157-173`, `third_party/cyclonedds-insight/src/models/shapes_demo_model.py:273` |
| HTTP connections to each Cyclone process's debug monitor | graph speed on, or Statistics started | `third_party/cyclonedds-insight/src/models/graph_model.py:69`, `third_party/cyclonedds-insight/src/models/statistics_model.py:80` |
| Its own debug monitor server | with `run.sh`'s `cyclone.xml` | `third_party/cyclonedds-insight/cyclone.xml:8` |

It adds no ROS node: it writes no `ros_discovery_info`. A search for `ros_discovery_info`, `rt/`, `rq/`, `rmw` and
`ros2` in `src/` and `docs/` found nothing.

## 4. Design

### How it pushes updates to the UI

- Observer thread, then a Python `Queue`, then a receiver that drains the queue every 2 s and emits one Qt signal per
  event: `third_party/cyclonedds-insight/src/dds_access/dds_data.py:289-321` (the sleep is at
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:293`). Updates are per-event diffs, not snapshots. The UI
  may lag up to about 2 s.
- A view that opens asks for the full state with a request id:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:481-552`.
- Graph counters merge bursts with a 100 ms single-shot timer:
  `third_party/cyclonedds-insight/src/models/graph_model.py:190-193`,
  `third_party/cyclonedds-insight/src/models/graph_model.py:397-400`.

### How it lays out large graphs

- The graph has two node kinds: processes (`host:exe:pid`) and domains. An edge means "this process has a participant
  in this domain". It is not a topic graph: `third_party/cyclonedds-insight/src/models/graph_model.py:277-311`.
- A force layout runs in QML JavaScript on a 16 ms timer and compares all node pairs:
  `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:440-656` (pair repulsion at
  `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:577`, timer at
  `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:651-656`). Hosts attract their processes; domains
  are pushed off host clusters: `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:489-545`. Cost is
  O(n²) per frame. No size limit is stated.

### How it models an issue: QoS mismatch

- Rule: `qos_match(reader, writer)` returns a list of DDS policy ids:
  `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:19-95`.
- Trigger: each new endpoint is checked against every opposite endpoint with the same topic name in the same domain:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:94-111`.
- Evidence: each endpoint holds `{other endpoint GUID: [policy ids]}`:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:35`,
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:110-111`. Removing an endpoint cleans both sides:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:68-83`.
- No severity, no threshold, no rule text, no offending values. A type-name mismatch shows as
  `DDS_INVALID_QOS_POLICY_ID`: `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:92-93`.

#### The rules, policy by policy

`rd` is the reader's value, `wr` the writer's. Each check runs only when both sides carry the policy and both values
are truthy (`if rd and wr and ...`). All cites in this table are lines in
`third_party/cyclonedds-insight/src/dds_access/dds_qos.py`.

| Policy | Insight's rule (mismatch when) | DDS rule | Lines | Works? |
| --- | --- | --- | --- | --- |
| Topic name | `rd.topic_name != wr.topic_name` | names must match | 23-24 | Dead: only same-topic pairs reach it (`third_party/cyclonedds-insight/src/dds_access/dds_data.py:96-107`) |
| Reliability | `rd > wr`, BEST_EFFORT=0 < RELIABLE=1 | offered ≥ requested | 26-29, 116-118, 167-173 | Yes |
| Durability | `rd > wr`, VOLATILE < TRANSIENT_LOCAL < TRANSIENT < PERSISTENT | offered ≥ requested | 31-34, 97-101, 175-185 | Yes |
| Presentation access scope | `rd > wr`, INSTANCE < TOPIC < GROUP | offered ≥ requested | 36-39, 187-195 | No, two bugs. (1) `Policy.PresentationAccessScope.Instance in q` is true for any presentation policy, so every scope maps to INSTANCE (see the binding trap below). (2) The mapper returns GROUP for Topic and TOPIC for Group (191-194). |
| Coherent access | `rd > wr`, as 0 or 1 | requested true needs offered true | 41-44, 197-205 | No: the guard `rd and wr` skips `wr == 0`, the only failing case |
| Ordered access | `rd > wr`, as 0 or 1 | requested true needs offered true | 46-49, 207-215 | No, same guard |
| Deadline | `rd < wr` (ns) | offered period ≤ requested period | 51-54, 217-220 | Yes |
| Latency budget | `rd < wr` (ns) | offered ≤ requested | 56-59, 222-225 | Yes |
| Ownership | `rd != wr`, SHARED or EXCLUSIVE | kinds equal | 61-64, 227-233 | Yes |
| Liveliness kind | `rd > wr`, AUTOMATIC < MANUAL_BY_PARTICIPANT < MANUAL_BY_TOPIC | offered ≥ requested | 66-69, 235-243 | No: `Policy.Liveliness.Automatic in q` is true for any liveliness policy, so every kind maps to AUTOMATIC |
| Liveliness lease | `rd < wr` (ns) | offered lease ≤ requested lease | 71-74, 245-253 | Yes (`q[class]` fetches the policy by scope, so the value is right) |
| Destination order | `rd > wr`, BY_RECEPTION < BY_SOURCE | offered ≥ requested | 76-79, 255-261 | Yes |
| Data representation | neither "both allow XCDR1" nor "both allow XCDR2" | the writer's first (preferred) representation must be in the reader's list | 81-87 | Approximation. The Python policy has two booleans, so the writer's order is lost (`.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/qos.py:611-615`). Skipped when either side lacks the policy. |
| Type | `rd.type_name != wr.type_name` | XTypes assignability under TypeConsistencyEnforcement | 89-93 | Name only. The XTypes check is a TODO at line 90. |

Not checked: Partition (correctly: a partition miss is a silent non-match, not an RxO failure; Insight uses its
partition matcher only to highlight in the UI), TypeConsistencyEnforcement, the reader's time-based filter against its
deadline, and participant lease. History, resource limits and lifespan are not RxO policies.

**The binding trap.** In cyclonedds-python, `Qos.__contains__` tests a class only by its scope
(`.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/qos.py:776-785`). `Liveliness.Automatic`,
`ManualByParticipant`, `ManualByTopic` and the three `PresentationAccessScope` kinds are classes that share one scope
(`.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/qos.py:175`, `:190`, `:205`, `:314`, `:327`, `:340`). So
`Policy.Liveliness.ManualByTopic in q` is true when `q` holds `Automatic`. Singletons such as `Durability.Volatile`
compare by equality (`.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/qos.py:791`) and work. I read the
11.1.0 bindings in roslurk's pixi env. Insight builds the bindings from master
(`third_party/cyclonedds-insight/build.sh:14-16`); they likely behave the same, untested. roslurk uses the same PyPI
bindings, so the trap applies to roslurk's `doctor` too.

#### How the user sees a mismatch

- A warning triangle on the topic row, tooltip "QoS mismatch detected.":
  `third_party/cyclonedds-insight/src/views/TopicOverview.qml:118-127`,
  `third_party/cyclonedds-insight/src/translations/cyclonedds-insight_en.ts:259-260`.
- A flag on the domain row: `third_party/cyclonedds-insight/src/models/overview_model/tree_model.py:139-153`. Clearing
  one topic clears the domain flag too, even if other topics still mismatch:
  `third_party/cyclonedds-insight/src/models/overview_model/tree_model.py:143`.
- On each endpoint card: a "QoS mismatch" badge, an amber border, and lines such as
  `DDS_RELIABILITY_QOS_POLICY_ID with <other GUID>`:
  `third_party/cyclonedds-insight/src/models/endpoint_model.py:194-206`,
  `third_party/cyclonedds-insight/src/views/selection_details/EndpointDetailsView.qml:116-130`,
  `third_party/cyclonedds-insight/src/views/selection_details/EndpointDetailsView.qml:234-262`.

#### Cyclone's own incompatible-QoS status

`DdsListener` logs `on_offered_incompatible_qos` and `on_requested_incompatible_qos` with `last_policy_id`. It skips
PARTITION because "currently there is a bug in cyclonedds that causes the partition to be shown as incompatible":
`third_party/cyclonedds-insight/src/dds_access/dds_listener.py:68-79`,
`third_party/cyclonedds-insight/src/dds_access/dds_listener.py:111-123`. It attaches only to Insight's own Listener
and Tester entities (`third_party/cyclonedds-insight/src/dds_access/dispatcher.py:67`,
`third_party/cyclonedds-insight/src/dds_access/dispatcher.py:157-171`). The result goes to the log, not the UI.

### Types and echo

- The Listener needs a Python type. It first looks in imported IDL; else it asks the network:
  `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:189-198`.
- The network path picks the first endpoint with the same type name and a non-empty `type_id`, readers before writers:
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:124-132`. It then calls
  `dynamic.get_types_for_typeid(participant, type_id, 3 s)`:
  `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:204-212`. That call fetches TypeObjects through Cyclone
  (`.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/dynamic.py:27-69`).
- So the reader uses an exact copy of a discovered type. This avoids roslurk's decode trap (reader type differs from
  writer type). But because readers come first, it may fetch a reader's type, not the writer's. It also needs a peer
  that announces XTypes type information; whether ROS 2 writers do depends on the RMW and version (not checked).
- IDL import runs `idlc` and imports the generated Python: `third_party/cyclonedds-insight/src/module_handler.py:75-133`.
- A sample shows as `str(sample)`: `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:228-232`.
- Writer per sample: `reader.get_matched_publication_data(sample_info.publication_handle)`, cached by handle:
  `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:237-251`.
- Transmission time = receive time minus source timestamp; a negative value reads "source clock is ahead":
  `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:39-63`.

### How it keeps history

- No graph history, no timeline, no recording.
- The Listener keeps every sample in memory and exports `[receive time] - sample` lines to a text file:
  `third_party/cyclonedds-insight/src/models/listener/receiver_model.py:157`,
  `third_party/cyclonedds-insight/src/models/listener/receiver_model.py:181-189`.
- Statistics charts keep values over time and export CSV:
  `third_party/cyclonedds-insight/src/views/statistics/StatisticsView.qml:390-401`.

## 5. Interfaces

- GUI only. The CLI has one flag, `--loglevel`: `third_party/cyclonedds-insight/src/main.py:91-96`. No exit codes, no
  headless mode.
- JSON export of the system from the File menu: participants, then readers and writers with topic, type and partitions.
  It exports no other QoS: `third_party/cyclonedds-insight/src/views/main.qml:53`,
  `third_party/cyclonedds-insight/src/utils/qml_utils.py:126-136`,
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:238-273`,
  `third_party/cyclonedds-insight/src/dds_access/dds_data.py:554-564`.
- Listener presets as JSON (domain, topic, type, QoS), export and import:
  `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:218-255`,
  `third_party/cyclonedds-insight/src/models/datamodel_model/datamodel_model.py:317-337`.
- No web UI, no MCP or AI interface: not found.

## 6. Packaging and tests

- Users download a Linux tarball or a `.deb`, a macOS bundle or a Windows installer. Docs say so:
  `third_party/cyclonedds-insight/docs/manual/installation/linux.rst:16-36`, `third_party/cyclonedds-insight/README.md:9-11`.
- Developers run `build.sh`. It clones and builds Cyclone C and cyclonedds-python from master into `deps/`, makes a
  venv and runs PyInstaller: `third_party/cyclonedds-insight/build.sh:1-29`. It does not use the PyPI wheel.
- Tests: none found. The repo has no test files. CI builds and packages on Ubuntu 22.04, macOS 15 and Windows 2022,
  with no test step: `third_party/cyclonedds-insight/azure-pipelines.yml:24-37`. The domain scanner takes a
  `probe_factory` hook (`third_party/cyclonedds-insight/src/dds_access/domain_finder.py:202-210`), which looks made for
  tests, but no test in the repo uses it. The live parts are untested in the repo. The five dead QoS checks fit that.

## 7. Licence

- `LICENSE` offers "the Eclipse Public License v. 2.0 ... or the Eclipse Distribution License v. 1.0":
  `third_party/cyclonedds-insight/LICENSE:1-5`. The EDL-1.0 text starts at
  `third_party/cyclonedds-insight/LICENSE:289`. Each source file says `SPDX-License-Identifier: EPL-2.0 OR
  BSD-3-Clause`, for example `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:10`. EDL-1.0 is the BSD-3-Clause
  text.
- No GPL Secondary License is declared. Exhibit A is the empty template:
  `third_party/cyclonedds-insight/LICENSE:270-286`.
- Two files have no header: `third_party/cyclonedds-insight/src/models/dds_config_model.py` and
  `third_party/cyclonedds-insight/src/utils/platform_utils.py`. The repo `LICENSE` likely covers them.
- Can roslurk copy code? Yes, under EDL-1.0 (BSD-3-Clause). That binds roslurk to keep the copyright line
  ("Copyright(c) 2024 Sven Trittler"), the licence conditions and the disclaimer, in source and in binary
  distributions, and not to use the Eclipse name to endorse roslurk. No copyleft. Choose EDL, not EPL: under EPL-2.0,
  roslurk would have to offer the source of modified files under EPL. ADR-004 bans copying only from
  ros2graph_explorer, so it does not apply. roslurk has not chosen its own licence yet (the `release` slice); BSD-3 code
  fits any choice.

## 8. roslurk checklist

| Question | Answer | Evidence |
| --- | --- | --- |
| Needs a ROS install or rclpy | No | `third_party/cyclonedds-insight/requirements.txt:1-5` (PySide6, pyinstaller, loguru, requests, psutil); Cyclone from source, `third_party/cyclonedds-insight/build.sh:10-16`; no ROS import found |
| Adds a ROS node | No | no `ros_discovery_info` writer found |
| Adds a DDS participant | Yes, one per domain, plus probes during a scan | `third_party/cyclonedds-insight/src/dds_access/domain_participant_factory.py:26`, `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:35` |
| Sees more than one domain at once | Yes | `third_party/cyclonedds-insight/src/dds_access/dds_data.py:383-390`, `third_party/cyclonedds-insight/src/main.py:237-239` |
| Finds domains by itself | Partly: a user-started scan with probe participants, then a click to join | `third_party/cyclonedds-insight/src/models/overview_model/tree_model.py:261-307`, `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:202-209` |
| Reads a system bound to `lo` | Only if the user writes a Cyclone config for it; nothing automatic; untested | `third_party/cyclonedds-insight/src/models/dds_config_model.py:56-104` |
| Reads Fast DDS and Cyclone nodes together | Yes, at DDS level (vendor table, Fast DDS property names). No Discovery Server support found. | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:27-29`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:52-53` |
| Decodes messages without ROS | Yes, through XTypes TypeLookup or imported IDL | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:204-212`, `third_party/cyclonedds-insight/src/module_handler.py:75-90` |
| Process info (PID, host, executable) | Yes, from participant properties, for remote hosts too | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:27-30`, `third_party/cyclonedds-insight/src/models/endpoint_model.py:182-189` |
| A rate or bandwidth budget | No. Bandwidth comes from debug monitor polls; Listener storage is unbounded | `third_party/cyclonedds-insight/src/models/graph_model.py:104-128`, `third_party/cyclonedds-insight/src/models/listener/receiver_model.py:157` |
| CLI with JSON and exit codes | No. GUI JSON export only | `third_party/cyclonedds-insight/src/main.py:91-96`, `third_party/cyclonedds-insight/src/dds_access/dds_data.py:554-564` |
| A stated, tested graph size | No. Not found | `third_party/cyclonedds-insight/src/views/nodes/NodeDetailView.qml:440-656` (O(n²) layout, no limit) |

## 9. Ideas for roslurk

| Idea | Verdict | Reason | Slice | Where |
| --- | --- | --- | --- | --- |
| RxO rule table for QoS mismatch | Reimplement | The licence allows a copy, but 5 of 14 checks never fire. Write each rule fresh, with one test per rule case (`test_fNNN_...`). Compare kinds with `isinstance` on `q[Policy.X]`, not `in`; compare booleans, not truthiness; order scopes INSTANCE < TOPIC < GROUP. | `doctor` | `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:19-95` |
| The binding trap: `Policy.X.Kind in qos` is true for any kind of a class-typed policy | Learn | roslurk reads QoS through the same PyPI bindings. A `doctor` rule written the obvious way would go silent for liveliness kind and presentation scope. | `doctor` | `.pixi/envs/bench/lib/python3.12/site-packages/cyclonedds/qos.py:776-785` |
| Pair-level evidence: `{other endpoint: [policies]}`, built on add, cleaned on remove | Absorb, extended | Insight shows only policy ids and a GUID. roslurk's finding should name both nodes, the topic, the policy, both values and the rule, with a severity. | `doctor` | `third_party/cyclonedds-insight/src/dds_access/dds_data.py:94-122` |
| Keep "different type" apart from QoS | Learn | Insight files a type-name mismatch under `DDS_INVALID_QOS_POLICY_ID`. roslurk plans a separate "two types on one topic" rule; it can compare type names and RIHS01 hashes. | `doctor` | `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:89-93` |
| Data representation: skip when a side omits the policy; say "may" because order is unknown | Learn | Writer order is lost in the Python policy; a hard verdict could be wrong. Fast DDS peers may omit the policy (not checked). | `doctor` | `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:81-87` |
| Partitions that never overlap, as an info finding | Reimplement (or copy about 60 lines under BSD-3 with the notice) | Not an RxO failure, but a silent non-match. ROS 2 likely sets no partitions, so the value is low. | `doctor` | `third_party/cyclonedds-insight/src/dds_access/dds_qos.py:263-326` |
| Which writer sent each sample (`get_matched_publication_data(publication_handle)`) | Absorb | It uses the reader roslurk already opens for a named topic, so it fits ADR-052 and ADR-055. It shows who feeds a topic with two writers. | `inspect` follow-up or `trace` | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:237-251` |
| Transmission time per sample, with a "source clock ahead" case | Absorb | Cheap latency and clock-skew signal from data roslurk already receives. | `inspect` follow-up or `trace` | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:39-63` |
| Host, process name and PID from participant properties, including Fast DDS key names | Absorb | Observe only. Works for remote hosts, where `ss` cannot help. Whether ROS nodes send these keys depends on the RMW and its config (not checked). | `release` | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:27-30`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:67-86`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:123-141` |
| Vendor name from the GUID prefix | Copy the table (BSD-3 notice) or reimplement from the public OMG vendor list | Lets the page label a node Fast DDS or Cyclone. | `release` or a new `networks` follow-up | `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:37-63` |
| Bytes/s per process from the Cyclone debug monitor | Learn | No subscription needed, but it opens TCP connections to the robot's processes, and only Cyclone processes with `MonitorPort` on answer. It sits outside ADR-001's list but against its spirit; it would need a new ADR. | new slice, if ever | `third_party/cyclonedds-insight/src/models/graph_model.py:48-140` |
| Domain scan with probe participants | Skip | It adds up to 8 visible participants at once. roslurk's passive SPDP listen adds nothing to the network. | none | `third_party/cyclonedds-insight/src/dds_access/domain_finder.py:25-46` |
| Echo with a type fetched by TypeLookup | Learn | Using the exact remote type avoids roslurk's decode trap. But it sends requests to the robot (a grey zone under ADR-001), needs peers that announce type information, and may pick a reader's type. roslurk's raw-bytes reader with ROS definitions stays the better path for ROS topics. | none now | `third_party/cyclonedds-insight/src/dds_access/dds_data.py:124-132`, `third_party/cyclonedds-insight/src/dds_access/dds_utils.py:204-212` |
| OpenSplice `CMParticipant` reader | Skip | A user reader in every domain conflicts with ADR-052. | none | `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:138-152` |
| Tester and Shapes demo writers | Skip | Conflicts with ADR-001. | none | `third_party/cyclonedds-insight/src/dds_access/dispatcher.py:169-173` |
| Retry a failed DDS session with backoff | Learn | A small robustness pattern for `serve`. | `trace` (`watch`, `wait`) | `third_party/cyclonedds-insight/src/dds_access/builtin_observer.py:79-107` |
| Node size on a log scale of counts | Learn | Keeps small nodes readable next to large ones. | readable-graph follow-up | `third_party/cyclonedds-insight/src/models/graph_model.py:440-458` |
| No tests on the rule code | Learn | Five dead checks shipped unnoticed. `doctor` needs a rule-by-rule case table, including the binding trap. | `doctor` | `third_party/cyclonedds-insight/azure-pipelines.yml:24-37` |
