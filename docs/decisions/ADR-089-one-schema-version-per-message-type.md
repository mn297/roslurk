# ADR-089: Each message type has its own schema version; a snapshot carries no time

## Status
Accepted. Builds on [ADR-007](ADR-007-wire-schema-boundary.md): every message still carries `type` and `schema`.

## Date
2026-11-29

## Context
One constant, `SCHEMA = 1` (`src/roslurk/model.py:6`), covers every JSON message type that roslurk prints or sends,
and each reader takes that one value (`src/roslurk/model.py:151`, `src/roslurk/messages.py:159`). Item P9 of
[../research/groundwork/audit-python.md](../research/groundwork/audit-python.md) names the cost: the first new field
of one message bumps every message, a page built for the old number can no longer name topics, and a file saved
before the bump stops loading. P9 asks for the rule before the first recording file exists
([ADR-087](ADR-087-history-in-memory-plus-a-named-file.md)).

A second question came with it: does the snapshot get a time? `watch`, the history and a recording all need the time
roslurk saw a snapshot. `feed.SnapshotFeed` tells "the same content" by the wire text with `seq` 0
(`src/roslurk/feed.py:36-38`); a time inside the snapshot would have to be left out of that test too.

The owner was asked on 2026-11-29, with three choices: one version per message type, with the time beside the
snapshot; one version per message type, with the time inside it; one version for all, as today.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- Each message type has its own `schema` number. All are 1 today.
- A change to one message type raises that type's number only.
- A reader takes each version it knows: `from_wire` takes a set of snapshot versions, and so does the page.
- The snapshot gets no time. The time roslurk saw a snapshot travels beside it: in the `changes` message, in the
  history list, and in each line of a recording.
- A time on the wire is a number: seconds since 1970-01-01 UTC, with three decimals.

## Alternatives Considered
### The time inside the snapshot
The snapshot would move to schema 2. Rejected by the owner: a wire change now, with no reader that needs it.

### One version for all
Rejected by the owner. The first new field anywhere makes every saved file, and every page of the old version,
unreadable.

## Consequences
- Cost if wrong: `roslurk dump > v1.json` holds no date. The user reads the file's own date.
- The snapshot stays at schema 1 through `trace` and `timeline`.
- `trace` adds the message types `graph`, `paths` and `changes`, each at schema 1. It builds no version table: the
  one constant still serves while every number is 1. The table is the first builder step of `timeline`.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R714, R801).
