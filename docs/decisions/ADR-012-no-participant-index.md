# ADR-012: The observer takes no participant index (`ParticipantIndex none`)

## Status
Accepted. Scoped by [ADR-148](ADR-148-constraints-a-zenoh-floor.md) (proposed): the rule binds DDS observers; a
Zenoh session has no participant index.

## Date
2026-11-19

## Context
A Cyclone participant can take a participant index. The index picks its unicast ports
`7400 + 250 * domain + 10 + 2 * index`. A system bound to `lo` finds its peers by pinging those index ports, so the
number of index slots limits the number of processes.

Measured on 2026-11-19, on the owner's b2 system (domain 77, bound to `lo`):

- With `ParticipantIndex auto` the observer took a free index slot.
- With `none` it used a random port (60922 in one run) and found the same graph: 9 participants, 25 nodes, 48 topics.
- b2's processes use Cyclone's default of 10 slots, and 9 were taken.

The `skeleton` spec's localhost XML used `ParticipantIndex auto`. The build found the risk: with the observer
attached, a system on Cyclone's 10 default slots could not start one more node.

Decided by: owner (the owner's go on the `skeleton` loopback finding).

## Decision
The observer takes no participant index: `ParticipantIndex none`. An index would fill one of the watched system's
slots, and that system could then fail to start one more node. Every config that roslurk builds, the probe of `scan`
included, uses `none`.

## Alternatives Considered
### `ParticipantIndex auto` (the `skeleton` spec's localhost XML)
Rejected. It takes one of the watched system's index slots.

## Consequences
- The observer stays out of the watched system's slots, which keeps [ADR-001](ADR-001-observe-only.md).
- Two roslurk processes on one domain, for example a `scan` probe next to a running `serve`, are two read-only
  participants. No mitigation is needed: neither takes an index.
- After the change all 9 slow tests passed again, S5 included (test C1 20.1 s, test C2 1.76 ms).
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
