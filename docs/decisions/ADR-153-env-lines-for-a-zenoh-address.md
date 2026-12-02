# ADR-153: `roslurk env` of a Zenoh address prints `RMW_IMPLEMENTATION`, `ROS_DOMAIN_ID`, and for a named router `ZENOH_CONFIG_OVERRIDE`

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-033](ADR-033-env-prints-two-variables.md) for `zenoh`
addresses: `env` then prints `RMW_IMPLEMENTATION`.

## Date
2026-12-01

## Context
`roslurk env ADDR` prints the lines that put a shell's `ros2` tools on an address; `eval "$(roslurk env ADDR)"` is the
adoption hook (ADR-033). For DDS it prints `ROS_DOMAIN_ID`, and `CYCLONEDDS_URI` when the address names interfaces.
ADR-033 rejected `RMW_IMPLEMENTATION` for DDS: it breaks a ROS install without Cyclone.

A Zenoh system is read by rmw_zenoh only; a shell on Fast DDS or Cyclone sees none of it. rmw_zenoh connects to
`tcp/localhost:7447` by default and reads `ZENOH_CONFIG_OVERRIDE` (measured: the bench's nodes on rmw_zenoh 0.2.11
connected to `tcp/127.0.0.1:17447` with `ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/127.0.0.1:17447"]'`).

## Decision
For `zenoh:D`:

```text
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=D
```

For `zenoh:D:HOST` and `zenoh:D:HOST:PORT`, a third line, and one hint on standard error:

```text
export ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/HOST:PORT"]'
roslurk: ZENOH_CONFIG_OVERRIDE was checked on rmw_zenoh_cpp 0.2.11; older releases may ignore it
```

The port is 7447 when the address names none.

## Alternatives Considered
### Print `ROS_DOMAIN_ID` only, as for DDS
Rejected. A shell on another RMW would see nothing, and the user would not know why.

### Also unset `CYCLONEDDS_URI`
Rejected. `env` never prints `unset` (R135); rmw_zenoh ignores the variable.

## Consequences
- In a shell whose ROS install has no `rmw_zenoh_cpp`, the lines make every `ros2` command fail to load its RMW; the
  user sees that error at once. That cost is the one ADR-033 rejected for DDS; for Zenoh no other line works.
- `ZENOH_CONFIG_OVERRIDE` replaces whatever the shell held. A shell that set other keys there loses them.
- Not measured: rmw_zenoh releases before 0.2.11, the override on 0.2.13 (H1127), and rmw_zenoh on Humble, Kilted,
  Lyrical or Rolling (Task 232).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1127).
