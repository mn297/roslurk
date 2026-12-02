# ADR-006: Python backend with pixi; native observers (a plain Cyclone participant, later a plain Zenoh session), no rclpy

## Status
Accepted. The PID of an rmw_zenoh node, which a Zenoh session does not carry, comes from the router's admin
space and this host's TCP socket table: [ADR-149](ADR-149-zenoh-processes-from-the-routers-admin-space.md) (proposed).

## Date
2026-11-19

## Context
An observer is the backend part that reads one transport's graph. The usual way to read a ROS graph is the rclpy
graph API, which needs a sourced ROS install of the right distro.

Facts behind the choice (details in [../research/discovery.md](../research/discovery.md) and
[../research/spikes.md](../research/spikes.md)):

- Cyclone DDS has builtin readers for participants, publications and subscriptions. Verified in Cyclone's source.
- Both DDS vendors publish `ros_discovery_info` with the shared `rmw_dds_common` type. It maps participant IDs to node
  names. Verified.
- rmw_zenoh encodes domain, node, topic, type, type hash and QoS in liveliness tokens. Verified.
- Spike 1 passed (2026-11-19). A plain Cyclone DDS participant read a Fast DDS node and a Cyclone node on one domain,
  with node names, topics, types and QoS. The output matched the `ros2` CLI. A plain Zenoh client read the rmw_zenoh
  graph of a domain in under 10 ms. The observer did not appear in `ros2 node list`.
- Measured in spike 1: a Cyclone participant from PyPI `cyclonedds` 11.1.0 on Python 3.12 read Fast DDS 2.14.7 and
  Cyclone 0.10.5 nodes.
- On this machine apt ROS 2 Jazzy has the Fast DDS and Zenoh RMWs, not Cyclone. Its `rclpy` is built for Python 3.12
  and the system Python is 3.14. This is inferred from file names, not run.

Decided by: owner (the owner's choice in the grilling; spike 1 passed).

## Decision
- The backend is Python, set up with pixi.
- Observers are native, not rclpy:
  - DDS domains: a plain Cyclone DDS participant reads the builtin discovery topics and `ros_discovery_info`.
  - rmw_zenoh (the `networks-and-zenoh` slice): a plain Zenoh session reads the liveliness tokens under `@ros2_lv/**`.
- The backend MUST NOT import rclpy or any ROS Python package. In `src/`, only `dds_observer.py` imports `cyclonedds`.

## Alternatives Considered
### An rclpy helper per domain
Rejected by the owner in the grilling. Spike 1 showed that the native path works.

### Rust
Rejected for now. A Rust backend stays on the parked list.

## Consequences
- Cost if wrong: a backend rewrite behind the same wire schema ([ADR-007](ADR-007-wire-schema-boundary.md)).
- roslurk needs no ROS install, so it works on any distro and in a bare container. Install outside pixi (`pipx` or
  `uvx`) is untested.
- A `ros2 eye` plugin would have to run inside ROS's own Python, with roslurk's Cyclone binding installed there. That is
  untested and likely the hard part.
- rmw_zenoh nodes carry no PID. The `release` slice decides the node-to-PID mapping for rmw_zenoh.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md).
