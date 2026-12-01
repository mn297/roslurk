# ADR-013: Systems bound to `lo` are read by an observer bound to `lo` with a `localhost` peer

## Status
Accepted. Amended by [ADR-041](ADR-041-lo-keeps-pinging.md): the `lo` config also never prunes its initial peers
and pings them every second.

## Date
2026-11-19

## Context
Some systems send no multicast that roslurk can hear:

- In localhost-only mode (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) the passive scan and a default observer see
  nothing. Spike 1 found that an observer with multicast off and a `localhost` peer sees the graph again. Through
  `CYCLONEDDS_URI`, that config found both bench nodes in 3.0 s.
- The owner's b2_ws binds Cyclone to `lo` (`B2_IFACE=lo`; `scripts/dds.sh` sets `NetworkInterface name="lo"`,
  `AllowMulticast spdp`, no peers). `lo` has no MULTICAST flag on this machine. Its participants sit on the
  participant-index ports 26660 to 26679 (indices 0 to 9), and nothing listens on the multicast port 26650.

Measured on 2026-11-19 with `roslurk dump --domain 77`:

| roslurk config | Found |
|---|---|
| none (default interface) | nothing |
| b2's own `CYCLONEDDS_URI` | nothing |
| `skeleton` R13 localhost XML (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) | nothing |
| `lo` interface + localhost peer + `ParticipantIndex auto` | 9 participants, 25 nodes, 48 topics |
| `lo` interface + localhost peer + `ParticipantIndex none` | 9 participants, 25 nodes, 48 topics; roslurk on random port 60922, no index slot used |

On one domain, an observer bound to `lo`, `eno1` and `docker0` with a `localhost` peer saw three systems: a Cyclone
node bound to `lo`, a Cyclone node on the default interface and a Fast DDS node. The default observer missed the node
bound to `lo`. Measured on one host only; a second host was not tested.

Decided by: planner; the owner's go for the `lo` binding.

## Decision
- When `CYCLONEDDS_URI` is not set and `ROS_AUTOMATIC_DISCOVERY_RANGE` is `LOCALHOST` or `ROS_LOCALHOST_ONLY` is `1`,
  the observer uses the localhost config (`skeleton` requirement R13, tests F12 and S5).
- That config is `interface_config(["lo"])`: bound to `lo`, a `localhost` peer, `ParticipantIndex none`
  ([ADR-012](ADR-012-no-participant-index.md)). It replaces the spec's default-interface XML.
- The user can bind the observer to named interfaces. The `skeleton` slice added `--iface lo,eno1` to `dump` and
  `serve`, with the owner's go; `find-and-look` replaced it with `--on ADDR` ([ADR-026](ADR-026-address-option.md)). The
  names are checked against `socket.if_nameindex()`. roslurk prints the `export CYCLONEDDS_URI='...'` line for the chosen
  interfaces.
- The browser form (the `networks-and-zenoh` slice), as the decisions of 2026-11-19 state it: roslurk observes on every network
  interface the user picks, `lo` included. The entry screen lists the host's interfaces with checkboxes. With `lo`
  picked, the observer also pings `localhost`, because a system bound to `lo` sends no multicast that roslurk can hear.
  The page shows the Cyclone config built from the picks as one `export CYCLONEDDS_URI='...'` line with a copy
  button, so the owner can run `ros2` or another tool on the same networks.

## Alternatives Considered
### Leave localhost-only systems for `networks-and-zenoh`
Rejected. Spike 1 measured the fix, and without it the page is empty on such setups.

### The spec's localhost XML (default interface, `localhost` peer, `ParticipantIndex auto`)
Rejected. It found nothing on b2, and `auto` takes an index slot.

### b2's own `CYCLONEDDS_URI`
Measured to find nothing.

## Consequences
- Cost if wrong: a system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` that is reachable only off `lo` would
  be missed. None is known. The observer also gets an extra code path.
- With an `eno1`-only `CYCLONEDDS_URI` in the shell, `--iface lo,eno1` still found all 25 nodes on domain 77.
- `scan` reuses this config as its probe of local domains ([ADR-036](ADR-036-scan-probes-local-domains.md)).
- One participant bound to two interfaces merges two systems that share a domain ID into one graph, for example a
  robot's domain 0 on its NIC and a sim's domain 0 on `lo`. Inferred, not tested. The `networks-and-zenoh` slice
  decides between one participant on every picked interface and one per interface.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
