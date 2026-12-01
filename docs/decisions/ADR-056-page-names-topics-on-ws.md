# ADR-056: The page names its selected topic and its visible topics on `/ws`; the server takes these two message kinds and discards every other

## Status
Accepted. Amends [ADR-001](ADR-001-observe-only.md): the rule "the web page sends no message to the backend" gives
way to the two message kinds below.

## Date
2026-11-22

## Context
[ADR-001](ADR-001-observe-only.md) says the page sends no message to the backend, and R19 of
[../../spec/SPEC-web.md](../../spec/SPEC-web.md) discards every message a page sends on `/ws` (test F19).
[ADR-048](ADR-048-inspect-after-readable-graph.md) noted that `inspect` needs a message from the page: the server
subscribes only to the topics a page names ([ADR-052](ADR-052-subscribe-to-named-topics.md)), and only the page knows
which topic is selected and which are in the canvas window ([ADR-055](ADR-055-rate-budget.md)).

The wire schema is the boundary between the backend and every reader
([ADR-007](ADR-007-wire-schema-boundary.md)). Every JSON message carries `type` and `schema`.

Decided by: the owner, on 2026-11-22 ("Yes, on /ws", the builder's recommendation).

## Decision
- The page sends two message kinds on `/ws`:
  - `inspect`: the selected topic, or none;
  - `watch`: the topics in the canvas window, in order.
- Their shapes, and the shapes of what the server sends back (rates, definitions, samples), are part of the wire
  schema in [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
- R19 changes: the server takes a valid `inspect` or `watch` message and discards every other message. It keeps the
  connection open either way.

## Alternatives Considered
### An HTTP route, such as `POST /api/watch`
`/ws` would stay one-way. Rejected by the owner: a post would need a session id to find its socket.

### No page message
The server would pick topics itself. Rejected by the owner: a clicked topic would get no live messages.

## Consequences
- The page now steers what the server does. The server trusts only topic names, and only names the snapshot holds. The
  type and every file read come from the snapshot, not from the page.
- Each open page has its own selection and window. The server subscribes to the union, inside one budget.
- F19 stays as written: it sends `hello`, which the server still discards.
- The snapshot stays as it is, `schema: 1`. The new messages have their own `type` values, as `selection` and `scan`
  did ([ADR-031](ADR-031-ls-json-is-a-selection.md)).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
