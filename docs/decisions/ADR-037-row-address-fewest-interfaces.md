# ADR-037: A row's address names the fewest interfaces that reach every process, physical first

## Status
Accepted

## Date
2026-11-20

## Context
The passive listener knows the arrival interface of each announcement. One process can be heard on many interfaces.
Measured on 2026-11-20: one Fast DDS talker was heard on 6 interfaces (`lo`, `eno1`, three docker bridges,
`tun0`) within 0.7 s.

Decided by: planner.

## Decision
The interfaces of a row's address are the cover of its multicast sightings. `reach` maps an interface name to the set
of participant GUIDs heard on it. Repeat until every GUID is covered: pick the interface that covers the most GUIDs not
yet covered; among equals pick a physical interface first, then the smaller name. Return the picked names sorted
(requirement R125, test F132).

- A physical interface is one for which `/sys/class/net/NAME/device` exists.
- When a participant of the domain has no multicast sighting (a probe found it), `lo` joins the interfaces, which stay
  sorted by name. A domain found only by probe has the interfaces `("lo",)` (requirement R133, test F141).

## Alternatives Considered
The `find-and-look` spec gives one reason for both: "every interface" gave six names for one Fast DDS process.

### Every interface heard
Rejected, for the reason above.

### The first interface heard
Rejected, for the reason above.

## Consequences
- Cost if wrong: a row may name an interface the user did not expect.
- Measured at `find-and-look` step 4: the bench on domain 71 was first heard on `lo` after 0.6 s, and its row reads
  `dds:71:eno1`, the physical interface that reaches both processes.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
