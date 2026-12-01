# ADR-022: The infrastructure rule is the web rule plus seven parameter services

## Status
Accepted

## Date
2026-11-20

## Context
The CLI lists services, which the web page does not draw ([ADR-021](ADR-021-default-view.md)). Measured on the owner's
b2 system: 195 services on 25 nodes, and almost all are parameter services.

Decided by: planner.

## Decision
A name is infrastructure when one row holds:

| Kind | Infrastructure when |
|---|---|
| node, topic, service, action | some part of the name between `/` starts with `_`, for example `/_ros2cli_daemon_0_ab12` |
| topic | the name is `/rosout`, `/parameter_events`, `/clock`, `/tf` or `/tf_static` |
| service | the last part of the name is `describe_parameters`, `get_parameter_types`, `get_parameters`, `list_parameters`, `set_parameters`, `set_parameters_atomically` or `get_type_description` |

The rule for nodes and topics is the same as in `web/src/view.ts`. `--all` shows the hidden names. Text output ends
with a hidden line such as `hidden: 1 topic, 14 services (--all shows them)`.

## Alternatives Considered
### A user-editable list
Rejected. The measured services on b2 are almost all parameter services, which a fixed list covers.

## Consequences
- Cost if wrong: a user needs `--all` to see a parameter service.
- The `find-and-look` check H102 expects a hidden line with about 190 services on b2.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
