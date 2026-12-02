# ADR-027: No saved context: with no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`

## Status
Accepted. Amended by [ADR-060](ADR-060-serve-opens-the-systems-list.md): `serve` with no `--on` opens the systems list. Amended by [ADR-145](ADR-145-the-default-address-follows-rmw-implementation.md)
(proposed): with `RMW_IMPLEMENTATION=rmw_zenoh_cpp`, the default address is `zenoh:<ROS_DOMAIN_ID>`.

## Date
2026-11-20

## Context
The CLI use-case study (2026-11-19) found that the wait is the main CLI problem. A one-shot command must first listen
for the graph. Spike 1 measured 3.0 s until the graph stopped changing, and 7.8 s until a Cyclone participant was heard.
`ros2` hides this wait with a background daemon, and that daemon is a known source of stale answers. The study's
options: pay the wait on every call (simple and never stale; `dump` does this with `--seconds 4`); let any command take
a saved snapshot with `--from`; later, ask a running `roslurk serve`. It recommended the first two now, and no daemon.

Decided by: planner.

## Decision
- No daemon and no "current system" file. roslurk MUST NOT write a state file or start a background daemon. The shell
  environment is the only saved context.
- With no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`, as `ros2` does. The default address is domain
  `ROS_DOMAIN_ID`, or 0 when it is not set, with no interface. If `ROS_DOMAIN_ID` is not a whole number from 0 to 232,
  the command fails with exit code 2.
- `eval "$(roslurk env 77:lo)"` sets the shell, and both roslurk and `ros2` follow it
  ([ADR-033](ADR-033-env-prints-two-variables.md)).
- Every graph command can read a saved snapshot with `--from FILE` (`-` for standard input), with no network.

## Alternatives Considered
The `find-and-look` spec's reason for both: the shell already is the context, and `ros2` follows the same variables. A
state file goes stale.

### A `roslurk use ADDR` state file
Rejected, for the reason above.

### A `ROSLURK_ON` variable
Rejected, for the reason above.

## Consequences
- Cost if wrong: a user must pass `--on` or run `eval` in each new shell.
- Each live command pays the listening wait (`--seconds`, default 4.0).
- `env` never prints `unset`. After `eval "$(roslurk env 72:lo)"`, a later `eval "$(roslurk env 77)"` changes the domain
  and leaves the old `CYCLONEDDS_URI` in the shell. The README names this limit.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
