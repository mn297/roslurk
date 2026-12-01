# ADR-009: A node id is its fully qualified name; duplicates merge into one node with several participants

## Status
Accepted

## Date
2026-11-19

## Context
A participant announces node names in `ros_discovery_info`. Two participants can claim the same node name, for
example a duplicate launch. A node that restarts gets a new participant GUID.

Decided by: planner.

## Decision
A node's `id` is its fully qualified name, for example `/perception/detector`. One `Node` exists per distinct id. Its
`participants` lists every participant that claims it; more than one means a duplicate name (`skeleton` assembly
rule 1, test F5).

## Alternatives Considered
### One id per participant
Rejected. With the name as id, a restarted node keeps its place in the picture.

## Consequences
- Cost if wrong: duplicate nodes cannot be told apart in the drawing until the `timeline` slice.
- The data still shows the duplicate: `participants` has more than one entry. The `doctor` slice plans `roslurk doctor`
  to flag a duplicate node name.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
