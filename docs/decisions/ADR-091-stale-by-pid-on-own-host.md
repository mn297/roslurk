# ADR-091: A node is marked stale when its process on roslurk's own host has ended

## Status
Accepted

## Date
2026-11-29

## Context
A node that dies hard stays in discovery until its lease ends: 20.1 s for Fast DDS and up to 10 s for Cyclone DDS
(C1; spike 7, [../research/spikes.md](../research/spikes.md)). [ADR-010](ADR-010-poll-alive-set.md) and the Risks of
[../../tasks/plan.md](../../tasks/plan.md) say that the `timeline` slice marks such nodes. A frozen process reads the
same as a dead one.

Discovery itself gives no earlier sign. Both vendors announce the host name and the PID of a participant. Measured:
0.5 s after `kill -9`, the snapshot still listed both participants, the host was roslurk's own, and `/proc/PID` was
gone for both.

The owner was asked on 2026-11-29, with three choices: mark by PID on the own host; no mark, and say "seen"; leave
it to `release`.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- `roslurk serve` checks the PID of each participant whose host name is its own host's.
- A PID is **trusted** once `serve` saw its `/proc/PID` while discovery listed the participant.
- A participant is **stale** when its PID is trusted and `/proc/PID` no longer exists.
- The page draws a node as stale when every one of its participants is stale, and the timeline marks the time.
- A participant on another host is never stale. Its changes carry the time roslurk saw them.
- This is the last builder step of `timeline` before the recording file.

## Alternatives Considered
### No mark; the timeline says "seen"
Rejected by the owner. The timeline would put a crash up to 20 s after the first error in the user's logs.

### Leave it to `release`
`release` reads `/proc` for process info. Rejected by the owner: the 20 s gap would stay until then.

### Tell a dead node by silent topics
Not chosen. `serve` taps only the topics a page names ([ADR-052](ADR-052-subscribe-to-named-topics.md)), and a
latched topic is silent while its node lives.

## Consequences
- Cost if wrong: a node in a container has a PID of another PID namespace. Its PID is never seen in `/proc`, so it is
  never trusted and never marked: the 20 s gap stays for it. Not tested.
- Reading `/proc` is local and read-only. It adds nothing to the watched system
  ([ADR-001](ADR-001-observe-only.md)).
- A frozen process (SIGSTOP) keeps its `/proc/PID`, so it is not stale; it leaves the graph when its lease ends.
- A host with no `/proc` marks nothing.
- No command but `serve` marks stale nodes. `roslurk watch` prints the time it saw a change.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R810, R820).
