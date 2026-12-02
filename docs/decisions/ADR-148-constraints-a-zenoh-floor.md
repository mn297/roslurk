# ADR-148: CONSTRAINTS.md gains a Zenoh floor: a client that declares nothing, taps through a ring, an unchanged token set

## Status
Proposed: a builder's ruling, open for the owner's review. Amends [ADR-012](ADR-012-no-participant-index.md): its
rule binds DDS observers; a Zenoh session has no participant index. Committed alone as `5b3dc02`, before any Zenoh
code.

## Date
2026-12-01

## Context
[../../CONSTRAINTS.md](../../CONSTRAINTS.md) is the quality bar. Its floor says that roslurk only observes, that it
subscribes only in `serve`, best effort, to the topics a page names, and that every observer runs with
`ParticipantIndex none`. Two enforced rows check it on DDS: S1 (no new node and no new subscription) and S301, S304
(one best-effort subscription per named topic, gone 10 s after).

On Zenoh these words do not fit. A session may be a peer, a client or a router; it may declare liveliness tokens,
publishers and queryables, and `put` values. "Best effort" is a publisher's setting, not a subscriber's. What `ros2`
tools list is the token set: a plain subscriber declares no token (measured 2026-12-01: the count stayed 64 while a
client read `/chatter`).

The owner's live router may run on port 7447, as the owner's live DDS systems run on domains 0 and 77.

## Decision
Floor, in its own commit:

- "No participant index" names DDS observers.
- New rule: on a Zenoh system every roslurk session is a client session. It declares no liveliness token, no
  publisher and no queryable, and makes no `put`. It reads only the tokens under `@ros2_lv/**`, with a liveliness
  subscriber or a query, and the router's admin space `@/*/router`, with a query. It subscribes to topic data only in
  `serve`, only to the topics an open page names, only while named, through a bounded ring that drops its oldest
  sample, inside the rate budget.
- Tests never talk to a Zenoh router on port 7447.

Enforced row "Read only on a Zenoh system": with no topic named (S1111) and with a topic named (S1114), the token set
of the watched system is the same as before roslurk attached, and `ros2 node list` shows no new node.

## Alternatives Considered
### Leave CONSTRAINTS.md as it is and keep the rules in the observer spec
Rejected. CONSTRAINTS.md is the bar every change passes; a Zenoh observer that declared a token would break the
owner's "observe only" with no row to catch it.

### Write "best effort" for Zenoh too
Rejected. A Zenoh subscriber has no such setting; the ring is what keeps a slow reader from pushing back.

## Consequences
- This adds rules and weakens none. The owner reviews it before the slice closes (Task 311).
- The 7447 rule binds the bench: its router listens on 17447, and the scan's router in a test is set by
  `ROSLURK_ZENOH_ROUTER` ([ADR-150](ADR-150-the-scan-asks-the-local-router.md)).
- Binds [../../CONSTRAINTS.md](../../CONSTRAINTS.md) and [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md)
  (R1111, R1114).
