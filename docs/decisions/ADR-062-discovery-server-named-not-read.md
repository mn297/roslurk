# ADR-062: `scan` names a Fast DDS Discovery Server and the local domains it cannot read; it does not read them

## Status
Accepted

## Date
2026-11-22

## Context
Fast DDS Discovery Server replaces multicast discovery with one or more server processes. Clients send their
announcements to the server by unicast. The scan has always listed it under `not checked`
([ADR-035](ADR-035-tranche.md)).

Spike 5 (2026-11-22, [../research/spikes.md](../research/spikes.md)) ran a server and two clients on domain 74:

- The passive listen, the `lo` probe, and a Cyclone observer that also pinged the server's port 11811 read nothing.
- `ss -H -ulnp` showed the server process `fast-discovery-` on UDP 11811 and the clients on the port pairs of
  domain 74. So the socket table found domain 74 and probed it, and the probe read nothing.
- A client takes its servers from `ROS_DISCOVERY_SERVER`, for example `127.0.0.1:11811`.

Reading the graph would need a Fast DDS participant in super-client mode: a second observer kind and a Fast DDS
dependency beside Cyclone ([ADR-006](ADR-006-native-observers.md)).

Decided by: the owner, on 2026-11-22, with the builder's recommendation.

## Decision
- `scan` names each Discovery Server it finds: each local process whose name starts with `fast-discovery-` in the
  socket table, with its PID and its non-ephemeral UDP ports, and each entry of `ROS_DISCOVERY_SERVER` in its
  environment.
- `scan` names each probed local domain that the probe read nothing on, with the processes that hold its ports. This
  covers Discovery Server clients and any other local system that does not answer the probe.
- `scan` reads neither. `Fast DDS Discovery Server` stays in `not checked`.
- The page's systems list shows the same lines.
- A super-client observer that reads such a system goes to the Parked list.

## Alternatives Considered
### Read it too, with a Fast DDS super-client observer
Rejected by the owner for this slice: a new dependency and a new observer kind.

### Leave it as is
Rejected. The socket table already holds the facts, and "nothing found" then reads as "nothing running" (U2).

## Consequences
- Cost if wrong: a server on another host is named only when `ROS_DISCOVERY_SERVER` names it in the shell that runs
  roslurk. A server started under another program name is not named.
- The scan JSON gains two keys, `unread` and `servers`. The `scan` message keeps `schema` 1: the keys are new, and no
  old key changes.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
