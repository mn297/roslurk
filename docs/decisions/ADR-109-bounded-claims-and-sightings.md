# ADR-109: The observer keeps at most 4096 claims and the scan at most 10 000 sightings per domain

## Status
Proposed: a builder's ruling, open for the owner. Supersedes in part [ADR-011](ADR-011-never-drop-node-claims.md):
the observer may drop the claim of a participant that is not alive.

## Date
2026-11-30

## Context
Two stores grew with every participant that the network announced:

- The observer's `claims` dict keeps the newest `ros_discovery_info` sample of each participant GUID, and never
  dropped one ([ADR-011](ADR-011-never-drop-node-claims.md)): a Fast DDS process that loses its lease and comes back
  does not send its node names again, so a dropped claim never returns.
- The scan keeps each distinct sighting it hears, one per domain, participant and arrival interface, for its whole
  listening time.

A buggy or hostile sender that announces a new GUID in every packet grows both without bound: the `claims` dict for
as long as `serve` runs (the security review's findings 9 and 10).

Decided by: the builder, on the review's proposal.

## Decision
- The observer keeps the claim samples of at most 4096 participants. A sample heard again becomes the newest. After
  each tick, while more than 4096 are kept, the longest-kept sample of a participant that is not alive is dropped. The
  sample of an alive participant is never dropped, so ADR-011's case, a Fast DDS process that comes back, keeps its
  node names unless 4096 newer participants came and went in between.
- The scan keeps at most 10 000 sightings per domain, multicast and probe together. It counts each announcement of a
  further new sighting on that domain, and `roslurk scan` prints one line per such domain on standard error.

## Alternatives Considered
### No bound
Rejected: one sender can grow `serve`'s memory for as long as it runs.

### Drop a claim some time after its participant left
Rejected. A frozen Fast DDS process may come back after any time; ADR-011 measured 19.7 s to leave and no resend in the
next 30 s.

### A bound in bytes
Rejected. A count is easier to state and to test, and one sample's size is bounded by its 256-character names.

## Consequences
- Cost if wrong: on a domain where more than 4096 participants come and go, a frozen Fast DDS node that comes back
  after them shows its processes but not its node names until it restarts. The scale target is 300 nodes.
- A scan on a domain with more than 10 000 sightings lists the first 10 000 and says how many announcements it
  dropped.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R964) and
  [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R963).
