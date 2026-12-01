# Discovery and layout research

This page holds the research facts behind the decisions of 2026-11-19, and the discovery measurements of 2026-11-20.
In short: a plain Cyclone DDS participant reads the DDS graph of a domain without ROS. A passive listener hears every
domain that announces by multicast. Systems bound to `lo` or set to localhost-only send no multicast and need an
active probe. ELK.js is the only layout candidate found with layered layout, ports and nested groups together.

Each fact keeps its hedge. "Verified" means read in a primary source. "Measured" means run on this machine. "Untested"
or "not tested" means nobody ran it here. "Inferred" means reasoned from other facts, not run. The spike results are in
[spikes.md](spikes.md). The decisions are in [../decisions/](../decisions/README.md).

## The existing tool

- `ros2graph_explorer` polls the rclpy graph API every 2 s and runs Graphviz `dot` on the server for each request. The
  browser polls over HTTP.
- It sees one domain and one RMW. It has no rates on the graph, no process info, no search and no namespace groups.
- It has no functional tests.

## Landscape

- No open tool found gives a live, stable, namespace-grouped graph at hundreds of nodes.
- No tool found reads the rmw_zenoh graph natively, and none spans DDS vendors and Zenoh.
- Several small tools appeared in 2026 with rates and QoS on the graph. None states a tested graph size.
- rqt_graph users ask for: services and actions, message types, topic grouping, auto-refresh.

## Discovery

- **DDS graph without ROS.** Cyclone DDS has builtin readers for participants, publications and subscriptions.
  Verified in Cyclone's source. Reading Fast DDS 2.14 nodes this way worked in spike 1.
- **Node names.** Both vendors publish `ros_discovery_info` with the shared `rmw_dds_common` type. It maps participant
  IDs to node names. Verified.
- **Domain scan.** SPDP is the DDS participant discovery protocol. Its multicast port is `7400 + 250 * domain` on group
  `239.255.0.1`. Verified in the RTPS 2.5 spec. A passive listener per port counts participants. This worked in spike 1
  on one host.
- **Scan blind spots.** Localhost-only discovery range, Fast DDS Discovery Server and shared-memory-only transports send
  no multicast. Verified in the RMW sources.
- **Systems bound to `lo`.** The owner's b2_ws binds Cyclone to `lo` (`B2_IFACE=lo`). `lo` has no multicast flag on
  this machine, so those processes find each other by unicast pings to the participant-index ports
  `7400 + 250 * domain + 10 + 2 * index`. Nothing listened on the multicast port. A default observer saw nothing on
  domain 77. The spec's localhost config (`localhost` peer, default interface) also saw nothing. An observer bound to
  `lo` with a `localhost` peer saw 9 participants, 25 nodes and 48 topics. Measured 2026-11-19
  ([ADR-013](../decisions/ADR-013-loopback-systems.md)).
- **One participant, several interfaces.** On one domain, an observer bound to `lo`, `eno1` and `docker0` with a
  `localhost` peer saw three systems: a Cyclone node bound to `lo`, a Cyclone node on the default interface and a Fast
  DDS node. The default observer missed the node bound to `lo`. Measured on one host only; a second host was not
  tested.
- **Participant index.** With `ParticipantIndex auto` the observer took a free index slot. With `none` it used a random
  port and found the same graph. b2's processes use Cyclone's default of 10 slots, and 9 were taken. Measured
  2026-11-19 ([ADR-012](../decisions/ADR-012-no-participant-index.md)).
- **Local socket table.** Each local participant holds UDP ports at the formula above, so `ss -ulnp` names the active
  local domains and their processes with no packet sent. Seen for Cyclone processes on domain 77. Not checked for Fast
  DDS (on 2026-11-19; see the port-pair facts of 2026-11-20 below).
- **Same domain ID on two networks.** One participant bound to two interfaces merges two systems that share a domain
  ID into one graph, for example a robot's domain 0 on its NIC and a sim's domain 0 on `lo`. Inferred, not tested.
- **Zenoh graph.** rmw_zenoh encodes domain, node, topic, type, type hash and QoS in liveliness tokens. The router
  listens on port 7447 by default. Verified. A client session received every token in spike 1, with one router on the
  same host.
- **Frozen processes.** A process stopped with SIGSTOP leaves the DDS alive set when its lease ends: 8.3 s for Cyclone,
  19.7 s for Fast DDS. After it wakes, Cyclone sends its node names again. Fast DDS did not, in the 30 s that the test
  waited. So an observer must keep the node names of a process that left. Measured once on 2026-11-19
  ([ADR-011](../decisions/ADR-011-never-drop-node-claims.md)).
- **Rates.** No rate is available without a subscription, unless each monitored process opts in to vendor statistics.
  A subscription delivers the full payload ([ADR-034](../decisions/ADR-034-rates.md)).
- **Process ID.** Fast DDS 2.14 sends the full PID, host and user as `fastdds.physical_data` properties, and the low 16
  bits of the PID in the GUID prefix. Cyclone sends `__Pid`, `__ProcessName` and `__Hostname`. Both were seen on the
  wire in spike 1. rmw_zenoh carries no PID.

### Measured on 2026-11-20, one machine

- **Arrival interface.** A passive listener with `IP_PKTINFO` names the interface each discovery packet arrived on.
- **Fast DDS announces on every interface.** One Fast DDS 2.14 talker was heard on `lo`, `eno1`, three docker bridges
  and `tun0`, all within 0.7 s. A Cyclone listener was heard on `eno1` only, after 5.2 s.
- **Port pairs name local systems.** A local DDS process holds the UDP ports `7400 + 250 * domain + 10 + 2 * index`
  and the next port. `ss -ulnp` shows both with the PID. This rule found 5 processes on domains 0, 98 and 99 and gave
  no false hit. Single ports gave false hits on 28 domains, because temporary ports fall in the same range
  ([ADR-038](../decisions/ADR-038-local-systems-by-port-pairs.md)).
- **Systems the passive scan missed.** Two `ros2` daemons on domains 98 and 99 sent no multicast. The port-pair rule
  found them, and an observer bound to `lo` read their nodes
  ([ADR-036](../decisions/ADR-036-scan-probes-local-domains.md)).
- **Localhost-only nodes hold the pair too.** A Fast DDS talker and a Cyclone listener started with
  `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` held port pairs and no multicast port.
- **Three observers in one process.** Observers on domains 0, 98 and 99 ran at the same time in one process and each
  read its graph in 3.5 s.

## Layout

- ELK.js is the only candidate found with layered layout, ports and nested groups together.
- ELK has no documented incremental mode. Spike 2 found that per-group layout with model order keeps the picture
  stable.
- Runner-up: ELK with Cytoscape.js, if the visible element count passes about 1500.

## This machine

- apt ROS 2 Jazzy has the Fast DDS and Zenoh RMWs, not Cyclone.
- Its `rclpy` is built for Python 3.12 and the system Python is 3.14. This is inferred from file names, not run.

## Sources

- RTPS 2.5 spec, port formula: https://www.omg.org/spec/DDSI-RTPS/2.5/PDF
- Node to participant mapping: https://design.ros2.org/articles/Node_to_Participant_mapping.html
- `ros_discovery_info` message: https://github.com/ros2/rmw_dds_common/tree/rolling/rmw_dds_common/msg
- Cyclone builtin topics from Python: https://github.com/eclipse-cyclonedds/cyclonedds-python/tree/master/examples/builtin_topics
- rmw_zenoh design, liveliness tokens: https://github.com/ros2/rmw_zenoh/blob/rolling/docs/design.md
- rmw_zenoh token encoding: https://github.com/ros2/rmw_zenoh/blob/rolling/rmw_zenoh_cpp/src/detail/liveliness_utils.cpp
- Fast DDS GUID prefix layout: https://github.com/eProsima/Fast-DDS/blob/2.14.x/src/cpp/rtps/common/GuidUtils.hpp
- ROS domain ID range: https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Domain-ID.html
- `ros2 topic hz` subscription: https://github.com/ros2/ros2cli/blob/rolling/ros2topic/ros2topic/verb/hz.py
- ELK layered options: https://eclipse.dev/elk/reference/algorithms/org-eclipse-elk-layered.html
- React Flow layout guide: https://reactflow.dev/learn/layouting/layouting
- Cytoscape.js WebGL preview numbers: https://blog.js.cytoscape.org/2025/01/13/webgl-preview/
- rqt_graph open issues: https://github.com/ros-visualization/rqt_graph/issues
