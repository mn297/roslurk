# ADR-152: On a Zenoh snapshot the doctor checks `reliability` and `durability` find nothing

## Status
Proposed: a builder's ruling, open for the owner. Narrows [ADR-070](ADR-070-doctor-checks-and-severities.md) for the
`zenoh` transport.

## Date
2026-12-01

## Context
`roslurk doctor` and the page flag a best_effort writer with a reliable reader (`reliability`) and a writer whose
durability ranks below a reader's (`durability`) as errors. On DDS such a pair never matches: spike 6 measured 0
messages for each.

rmw_zenoh's design document (`docs/design.md`, branch `jazzy`, section "Quality of Service"): "In Zenoh, there are
essentially no "incompatible" Quality of Service settings. This means that any publisher can match any
subscription." Read, not measured.

## Decision
- On a snapshot whose `source.transport` is `zenoh`, the checks `reliability` and `durability` return no finding.
- The other checks (`types`, `duplicate`, `unclaimed`, `near-name`, `dead-end`, and the page's `silent`) run as on
  DDS.
- The builder confirms once on the bench that a best_effort publisher reaches a reliable `ros2 topic echo` on
  rmw_zenoh, and keeps it as a slow test (S1120).

## Alternatives Considered
### Keep both checks on Zenoh
Rejected. They would flag a pair that works, an error the user cannot fix and should not.

### Report them as info on Zenoh
Rejected. A finding that is never a fault is noise; ADR-070 made these errors because they lose every message.

## Consequences
- A snapshot file keeps its source, so `roslurk doctor --from` of a Zenoh snapshot is quiet on QoS too.
- Cost if wrong: a QoS pair that loses messages on Zenoh goes unflagged. S1120 is the guard.
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md) (R1120).
