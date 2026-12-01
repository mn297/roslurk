# ADR-008: The server sends a full snapshot per change, at most one per 250 ms

## Status
Accepted

## Date
2026-11-19

## Context
The server pushes the graph to every open browser over a WebSocket. It can send the whole graph each time, or only
the changes.

- Graph changes are rare: a node starts or stops (the planner's judgment).
- At the scale target (about 300 nodes and 1000 topics) a full snapshot is small enough. The generated
  `snapshot_300.json` fixture is 734057 bytes (measured at `skeleton` step 1).

Decided by: planner.

## Decision
The server sends one kind of message: a full snapshot, as one JSON text frame. It sends the latest snapshot when a
browser connects, then a new snapshot per change. When raw graphs arrive in a burst, it sends at most one snapshot per
250 ms, built from the newest raw graph. `seq` rises by 1 per snapshot whose content differs from the last one
(`skeleton` requirement R18, test F18).

## Alternatives Considered
### Deltas
Rejected. A full snapshot needs no merge logic on either side, and changes are rare.

## Consequences
- Cost if wrong: a large graph that changes often costs bandwidth. The fix is to add a delta message type later.
- The browser needs no merge logic. It redraws from the latest snapshot and runs a layout only when the layout key
  changes.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
