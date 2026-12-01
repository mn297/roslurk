# ADR-048: `inspect` comes right after `readable-graph`, ahead of `doctor` and `trace`

## Status
Accepted. Its order after `inspect` is amended by [ADR-058](ADR-058-networks-next-zenoh-parked.md): `networks` comes next, and Zenoh is parked.

## Date
2026-11-21

## Context
Until 2026-11-21 the slices after `readable-graph` ran: `doctor`, `trace`, `networks-and-zenoh`, `inspect`,
`timeline`, `release`.

The owner's words on 2026-11-21: "inspect should be next after this readable-graph phase". The owner asked whether
the `trace` commands must come first.

What `inspect` needs from earlier slices:

- The snapshot, with node, topic, type, QoS, process and PID facts. It exists (`skeleton`).
- A page where a click selects a node or a topic. `clickable-graph` and `readable-graph` build it.
- Nothing from `trace`. `graph`, `path`, `watch`, `diff` and `wait` are CLI commands over the snapshot. The page
  computes a node's neighbours on its own: the lit set of `readable-graph` step 1.

What `inspect` needs that no slice builds yet:

- A subscription to a user topic. It is the one exception to observe-only, planned for `inspect` only
  ([ADR-001](ADR-001-observe-only.md), [ADR-034](ADR-034-rates.md)).
- A message decoder without rclpy ([ADR-006](ADR-006-native-observers.md)).
- A message from the page to the server, to name the clicked topic and the visible topics. R19 of
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and ADR-001 forbid it today.

`timeline` likely reuses the change events that `trace` defines (`watch`, `diff`). So `trace` stays before
`timeline`.

[ADR-003](ADR-003-first-cli-slice.md) calls `doctor` "the strongest reason to install".

Decided by: the owner (the order), on 2026-11-21. The builder answered the owner's question: `inspect` does not need
`trace`.

## Decision
The slices after `readable-graph` run in this order: `inspect`, `doctor`, `trace`, `networks-and-zenoh`, `timeline`,
`release`.

## Alternatives Considered
### `trace` before `inspect`
Rejected. `inspect` uses nothing that `trace` builds.

### Keep `doctor` and `trace` first (the order before 2026-11-21)
Superseded by the owner's choice above.

## Consequences
- Three browser slices run in a row: `clickable-graph`, `readable-graph`, `inspect`. `doctor`, the CLI's strongest
  reason to install, waits one more slice. The product form of [ADR-002](ADR-002-cli-first.md) stays: the CLI comes
  first, and the browser is a second reader. Only the build order changes.
- `inspect` is the riskiest slice so far. It is the first to subscribe, the first to decode messages and the first in
  which the page talks to the server. Its open decisions are in [../../tasks/plan.md](../../tasks/plan.md), Open
  Questions. The page-to-server rule needs its own ADR, which supersedes that part of ADR-001.
- Messages and rates are not part of the snapshot. They likely need a new message kind in the wire schema
  ([ADR-007](ADR-007-wire-schema-boundary.md)).
- Binds [../../tasks/plan.md](../../tasks/plan.md) and [../../START-HERE.md](../../START-HERE.md).
