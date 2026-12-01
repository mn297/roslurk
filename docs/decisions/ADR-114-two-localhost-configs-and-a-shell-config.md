# ADR-114: Two configs for systems kept on one host, and env lines that Cyclone DDS 0.10 accepts

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-013](ADR-013-loopback-systems.md) and
[ADR-041](ADR-041-lo-keeps-pinging.md) for the environment's choice only.

## Date
2026-11-30

## Context
A ROS 2 system is kept on one host in three ways, and the distributions differ in which they offer:

| How | Distributions | Where its nodes sit |
|---|---|---|
| `ROS_LOCALHOST_ONLY=1` | Humble. `rmw_node.cpp` of `jazzy` still reads it; that of `kilted` and `rolling` holds no `localhost_only` | where an observer bound to `lo` reads both vendors (measured on Humble) |
| `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | Iron and later | on the default interface, no multicast, pinging the ports of `localhost` (read in `rmw_cyclonedds_cpp/src/rmw_node.cpp` of `jazzy`, `kilted` and `rolling`) |
| a Cyclone config that names `lo` | any, as the owner's b2 | bound to `lo`, on participant-index ports |

roslurk had one config for all three, `interface_config(["lo"])`: bound to `lo`, no participant index, a `localhost`
peer, never pruned, pinged each second. `roslurk env ADDR` printed that same config for the user's `ros2` shell.

Measured on the distro bench on 2026-11-30:

1. An observer bound to `lo` reads a `LOCALHOST`-range system on Iron, Jazzy and Kilted (Cyclone DDS 0.10.5 nodes).
   On Lyrical and Rolling it reads the Fast DDS node and not the Cyclone DDS 11.0.1 node. An observer on the default
   interface with multicast off, no index and the same peer reads both nodes on all five.
2. With the printed `CYCLONEDDS_URI`, `ros2 node list` of Iron, Jazzy and Kilted (Cyclone DDS 0.10.5) ended with
   `config: //CycloneDDS/Domain/Discovery: InitialLocatorPruneDelay: unknown element` and created no node. Humble
   ships the same Cyclone version; it was not run with the element.
3. Without that one element, each distribution's own `ros2 node list` on `rmw_cyclonedds_cpp` listed both nodes of
   a Cyclone system bound to `lo` (all six, S1007).
4. Without that element, on a `LOCALHOST`-range system, `ros2 node list` listed both nodes on Humble's
   `ROS_LOCALHOST_ONLY` system, no node on Iron, Jazzy and Kilted, and the Fast DDS node only on Lyrical. With
   `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in the shell and no `CYCLONEDDS_URI`, the same command listed both
   nodes on Jazzy, Kilted and Lyrical.

## Decision
- `pick_config` returns `RANGE_XML` for `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`: the default interface,
  `AllowMulticast` false, no participant index, a `localhost` peer, never pruned, pinged each second. It returns
  the `lo` config for `ROS_LOCALHOST_ONLY=1` when the range variable does not say `LOCALHOST`. So roslurk reads a
  system through the same variable that the system was started with.
- The export line of `roslurk env` and of `roslurk dump` holds the config without `InitialLocatorPruneDelay`
  (`shell_config`). When roslurk itself runs in a shell that holds such a `CYCLONEDDS_URI`, `pick_config` hands
  Cyclone the same config with the element back, so [ADR-041](ADR-041-lo-keeps-pinging.md) still holds for roslurk.
- An address that names `lo`, the scan's probe and its rows stay as they are.

## Alternatives Considered
### One config that reads all three kinds
`lo` and the default interface together, with multicast on, read only the Fast DDS node on Lyrical. With multicast
off it is not measured. It would also change what the address `77:lo` means. Task 229.

### Print the range variable from `roslurk env`
`env` cannot tell a range system from a system bound to `lo`: both show as sockets on index ports. Task 230.

### Leave the element in and name the Cyclone version in the README
Four of six distributions ship Cyclone DDS 0.10, and the failure names no cause a user can act on.

## Consequences
- Cost if wrong: `RANGE_XML` binds no interface, so an observer started with the range variable may also hear
  unicast traffic of the default interface. With multicast off it finds only what answers on `localhost`.
- Open, Task 229: on Lyrical and Rolling, `roslurk scan` and the address `D:lo` show the Fast DDS nodes of a
  `LOCALHOST`-range system and not its Cyclone nodes. `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST roslurk --on D`
  shows both.
- Open, Task 230: the env lines put a `ros2` shell on a system bound to `lo`, not on a `LOCALHOST`-range system.
- A `ros2` tool on Cyclone DDS 11 that runs longer than Cyclone's pruning delay under the env lines may miss a
  node that starts later. Not measured.
- R13 and R135 are amended by R1005 and R1004. F12 and F142 follow.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1005) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1004).
