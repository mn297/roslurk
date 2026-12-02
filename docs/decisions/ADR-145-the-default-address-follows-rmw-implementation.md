# ADR-145: With no `--on`, `RMW_IMPLEMENTATION=rmw_zenoh_cpp` makes the default address `zenoh:<ROS_DOMAIN_ID>`

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-027](ADR-027-no-saved-context.md): with no `--on`,
roslurk also follows `RMW_IMPLEMENTATION`.

## Date
2026-12-01

## Context
With no `--on`, roslurk follows the shell: domain `ROS_DOMAIN_ID` or 0, with no interface (ADR-027). The page's
systems list tags that address `this shell`, and a fresh page opens it
([ADR-066](ADR-066-open-on-the-shell-address.md)).

A shell that runs the owner's stack sets `RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `ROS_DOMAIN_ID=80`. In that shell
`ros2 node list` lists the stack; `roslurk` with no `--on` would read DDS domain 80, where nothing runs.

rmw_zenoh also reads `ZENOH_SESSION_CONFIG_URI` and `ZENOH_CONFIG_OVERRIDE`, which may move its router.

## Decision
- With no `--on`: if `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp`, the default address is `zenoh:<ROS_DOMAIN_ID or 0>`;
  any other value, or none, keeps `dds:<ROS_DOMAIN_ID or 0>`.
- The `start` message of `serve` names that address as `shell`, so the systems list's `this shell` row and a fresh
  page follow it.
- roslurk does not read `ZENOH_SESSION_CONFIG_URI` or `ZENOH_CONFIG_OVERRIDE`. A router elsewhere is named in the
  address ([ADR-144](ADR-144-zenoh-address-names-one-router.md)).

## Alternatives Considered
### Read `ZENOH_CONFIG_OVERRIDE` for the router
Rejected. It is a json5 key-value list that may hold any setting; roslurk would parse a second config language and
still miss `ZENOH_SESSION_CONFIG_URI` files. Cost: a shell whose stack moved its router gets an empty default graph,
and the empty warning names the router it asked ([R1128](../../spec/SPEC-cli.md)).

### Keep `dds:` as the only default
Rejected. In the owner's shell it shows nothing, which is the complaint that started the slice.

## Consequences
- Cost if wrong: one branch in `cli.resolve_address`.
- A test process with `RMW_IMPLEMENTATION` from the developer's shell would read `zenoh:`: the fast tests already
  unset it (`tests.helpers.ROS_SHELL`), and the slow tests' shell fixture unsets it too.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1125).
