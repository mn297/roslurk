# ADR-007: The wire schema is the boundary between backend and readers

## Status
Accepted. Its open point, one service object that both observers fill, is answered by
[ADR-146](ADR-146-zenoh-tokens-become-one-raw-graph.md) (proposed): the Zenoh observer writes a raw graph in DDS
spelling, so both fill the snapshot's `Service`.

## Date
2026-11-19

## Context
The wire schema is the JSON form of a snapshot. On 2026-11-19 it was "the message format between backend and
browser". Since the CLI-first choice of 2026-11-20 ([ADR-002](ADR-002-cli-first.md)) the CLI is a reader too: `dump`
prints the snapshot, and `--from` reads a saved one back.

Spike 1 (2026-11-19) found that a service is two DDS topics and one Zenoh entry. So the data model needs one service
object that both observers fill. The schema fields, and the data model with one service object for both transports,
were decided in the `skeleton` slice.

Decided by: not recorded; it is one of the decisions of 2026-11-19.

## Decision
The wire schema is the boundary. The backend can be replaced later without a change to any reader. The schema carries a
version number (`schema: 1` since the `skeleton` slice). Every JSON message that roslurk prints carries `type` and
`schema`.

## Alternatives Considered
None recorded.

## Consequences
- Until `clickable-graph` fixes the wire schema, work runs one slice at a time. After that, backend and frontend
  slices may run in parallel ([ADR-005](ADR-005-spec-driven-docs.md) keeps this rule).
- A backend rewrite, for example in Rust, stays behind the same schema ([ADR-006](ADR-006-native-observers.md)).
- The `find-and-look` slice MUST NOT change `SCHEMA` or any field of the snapshot. New outputs get their own message
  types (`selection`, `summary`, `scan`) instead of changing the snapshot ([ADR-031](ADR-031-ls-json-is-a-selection.md),
  [ADR-040](ADR-040-scan-json-without-arrival.md)).
- The text layout may change after users write scripts against it. The `find-and-look` mitigation: the README tells
  scripts to use `--json`, and the JSON has a schema number.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md), [../../spec/SPEC-web.md](../../spec/SPEC-web.md)
  and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
