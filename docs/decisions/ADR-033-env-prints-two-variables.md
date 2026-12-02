# ADR-033: `env` prints `ROS_DOMAIN_ID` and `CYCLONEDDS_URI` only

## Status
Accepted. Amended by [ADR-153](ADR-153-env-lines-for-a-zenoh-address.md) (proposed): for a `zenoh:` address `env`
also prints `RMW_IMPLEMENTATION=rmw_zenoh_cpp`. DDS addresses keep this decision.

## Date
2026-11-20

## Context
The CLI use-case study calls the `env` line the adoption hook. A user who cannot see their robot runs `roslurk scan`,
copies one line, and their own `ros2` commands work. They need to trust roslurk for nothing else. A Fast DDS shell needs
a different line (`ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION`, and the discovery range for localhost-only systems). That line
is untested.

Decided by: planner.

## Decision
`roslurk env ADDR` prints `export ROS_DOMAIN_ID=N`. If the address names interfaces, it prints a second line
`export CYCLONEDDS_URI=VALUE`, where `VALUE` is `shlex.quote` of the config that `dds_config` gives. With that second
line it prints one hint on standard error: `roslurk: CYCLONEDDS_URI applies to shells that use rmw_cyclonedds_cpp`
(requirement R135, tests F142 and S103). `env` prints nothing about `RMW_IMPLEMENTATION` and nothing for Fast DDS
shells.

## Alternatives Considered
### Also print `RMW_IMPLEMENTATION`
Rejected. Forcing the RMW breaks a ROS install without Cyclone.

### Lines for Fast DDS
Rejected. A Fast DDS line is untested.

## Consequences
- Cost if wrong: a Fast DDS user gets the domain but not the interfaces.
- `env` never prints `unset`, so a shell keeps an interface choice until the user unsets it
  ([ADR-027](ADR-027-no-saved-context.md)).
- Build ruling: `env` checks the interfaces before it prints anything, so `eval "$(roslurk env 77:nosuch0)"` changes
  nothing.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
