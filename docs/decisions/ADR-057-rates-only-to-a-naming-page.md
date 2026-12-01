# ADR-057: The server sends `rates` only to a socket that has named topics, and the page names its topics on every open

## Status
Proposed: a builder's ruling of `inspect` step `wire`, 2026-11-22, open for the owner. It binds every later reader of
`/ws`. Builds on [ADR-056](ADR-056-page-names-topics-on-ws.md).

## Date
2026-11-22

## Context
R313 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md) says the server sends `rates` "to every open socket" once
per second. F16 to F18 read every frame on `/ws` as a snapshot, and they must pass unchanged. A page built before
`inspect`, or any client that only wants snapshots, would also get frames it cannot read. On the other side, the
status bar's subscribed notice (R328) needs `rates` on every page, even one that names no topic, because
[ADR-034](ADR-034-rates.md) asks the page to state when roslurk subscribes.

## Decision
- The server sends `rates` (and the `definitions` and `sample` frames that follow a request) only to a socket that
  has sent at least one valid `inspect` or `watch`. A socket that never names a topic gets snapshots only, as before
  `inspect`.
- The page sends `inspect` and `watch` on every open of its socket, `inspect null` and `watch []` included. So every
  page of this version gets `rates` once per second, and its status bar can say what roslurk subscribes to.

## Alternatives Considered
### `rates` to every socket, as R313 reads
F16 to F18 would need a change to skip the new frames, and an older client would get frames it does not know.
Rejected by the builder.

### A separate `hello` from the page
One more message kind; ADR-056 allows two. Rejected by the builder: an empty `watch` says the same.

## Consequences
- F15 to F21 pass unchanged; F308, F310 and F311 cover the rule.
- A later reader of `/ws` (a CLI, a second page) must send one page message to get rates.
- Cost if wrong: one condition in `server.py` and one line in `PageRequests.resend`.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R313, Q12) and
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
