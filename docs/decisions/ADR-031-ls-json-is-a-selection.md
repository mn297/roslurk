# ADR-031: `ls --json` prints a selection, not a snapshot; `--from` accepts snapshots only

## Status
Accepted

## Date
2026-11-20

## Context
`ls` and `show` print part of a snapshot. In JSON, that part can be a filtered snapshot or a new message type.

Decided by: planner.

## Decision
`ls --json` and `show --json` print a selection message. Its entries are the same objects as in the snapshot.

```ts
type SelectionMessage = {
  type: "selection"
  schema: 1
  source: Source
  nodes: Node[]; topics: Topic[]; services: Service[]; actions: Action[]
}
```

A selection is not a snapshot. `--from` rejects it, because its `type` is not `"snapshot"` (requirements R103 and R115,
tests F105 and F116).

## Alternatives Considered
### A filtered snapshot
Rejected. A filtered snapshot has endpoints that point to nodes left out.

## Consequences
- Cost if wrong: a filtered list cannot feed `--from` or the browser.
- The wire schema stays unchanged ([ADR-007](ADR-007-wire-schema-boundary.md)).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
