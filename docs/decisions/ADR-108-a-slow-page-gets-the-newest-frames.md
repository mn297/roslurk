# ADR-108: A slow page gets the newest frame of each kind; a backlog of `changes` closes its socket

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
`serve` sent each frame to a page from a task of its own: per snapshot a snapshot, a doctor and a `changes` frame,
once a second a `rates` frame, and a `stale` frame at each change of the stale set. A page that stops reading, such as
a frozen tab or a page on a slow link, fills its socket's buffer, and every later send waits. One waiting task per
frame piled up in `serve`, with its frame, without a bound (the security review's finding 5). Samples already had a
rule: one send in flight per page, later samples skipped.

The page relies on two orders: the `history` message comes before any `changes` message, and every `changes` message
of a hub reaches it, or its timeline misses a mark and does not know it.

Decided by: the builder, on the review's proposal.

## Decision
- Each page has one outbox. The server sends its frames in the order they were put there, one at a time.
- A new `snapshot`, `doctor`, `rates` or `stale` frame replaces the waiting frame of its kind, in that frame's place.
  A `definitions` frame replaces the waiting one of its ROS type. Each of these frames holds a whole state, so the
  newest is all that a page needs.
- `history`, `changes` and `recording` frames are never replaced and never dropped.
- When more than 100 `changes` frames wait, the server empties the outbox and closes the socket with code 1013, "try
  again later". The page reconnects 2 s later, as after any close, and gets the snapshot, the doctor message and the
  `history` message, so its timeline is whole again.
- Samples keep their rule: one in flight per page.

## Alternatives Considered
### Only close a socket whose backlog passes a bound
Rejected as the only rule. A page that reads a little slower than the updates, but keeps up on average, would
reconnect again and again. With replacement it keeps its socket.

### Drop the oldest `changes` frames
Rejected. The page's timeline would miss marks without a sign.

## Consequences
- A page holds at most one waiting frame of each replaceable kind, one `definitions` frame per type, 100 `changes`
  frames, and the one frame that the socket is writing.
- Cost if wrong: a page that falls 100 `changes` frames behind reconnects. With one snapshot per 250 ms at most, that
  takes at least 25 s in which every flush changed the graph.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R955).
