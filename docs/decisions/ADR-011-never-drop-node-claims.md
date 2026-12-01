# ADR-011: The observer never drops a node claim

## Status
Accepted. In part superseded by [ADR-109](ADR-109-bounded-claims-and-sightings.md), proposed: the observer
keeps at most 4096 claims and may drop the claim of a participant that is not alive.

## Date
2026-11-19

## Context
A node claim is one node name that a participant announces in `ros_discovery_info`, with the endpoint IDs that belong
to it. The observer keeps the newest claim sample per participant GUID.

Measured once on 2026-11-19, with SIGSTOP and SIGCONT:

- A Fast DDS talker frozen with SIGSTOP left the alive set after 19.7 s. The `ros_discovery_info` reader then returned
  one `InvalidSample`. After SIGCONT the talker was alive again in 0.2 s and did not send its node names again in the
  next 30 s.
- A Cyclone listener left after 8.3 s and sent its node names again 1.2 s after SIGCONT.

A state model of the observer tick showed that a dropped claim then never returns.

Decided by: planner, after the freeze test.

## Decision
The observer never drops an entry of its `claims` dict. A claim that arrives before its participant is discovered is
kept the same way. The raw graph uses only the claims of alive participants. A `ros_discovery_info` sample with no data
(`InvalidSample`) is skipped (`skeleton` requirements R10 and R12, test S8).

## Alternatives Considered
### Drop the claim when its participant leaves the alive set
Rejected. A Fast DDS node frozen past its lease comes back and does not send its claim again, so its node name would
be lost for good.

## Consequences
- Cost if wrong: the `claims` dict grows by one entry per process ever seen. Add an expiry if a long session shows
  memory growth.
- An observer must keep the node names of a process that left. Test S8 guards it.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md).
