# ADR-103: The programs of local processes travel in the snapshot as a `local` section; the snapshot moves to schema 2

## Status
Proposed: a builder's ruling, open for the owner. Applies [ADR-089](ADR-089-one-schema-version-per-message-type.md).

## Date
2026-11-30

## Context
The `release` checkpoint says "Local nodes show PID and executable". Discovery gives each participant's host name,
PID and, for Cyclone, a process name (the participant rule of
[../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md)). The program a process runs is not in discovery: roslurk
must read it from `/proc/PID` on its own host, and only there.

Where that fact travels decides who sees it:

- The snapshot is the product. The CLI prints only the snapshot, `dump` writes it, `--from` reads it back, and the
  page draws it ([ADR-002](ADR-002-cli-first.md), [ADR-007](ADR-007-wire-schema-boundary.md)).
- `Participant` is written with `asdict` into four message types: `snapshot`, `changes`, `history` and `scan`
  (`src/roslurk/messages.py`, `src/roslurk/model.py`).
- `from_wire` refuses an unknown key inside a participant (the dataclass constructor raises), and ignores an unknown
  top-level key (SPEC-snapshot, Reading the wire back).
- ADR-089: a change to one message type raises that type's number only, and a reader takes each version it knows.

Decided by: the builder.

## Decision
- The snapshot gets one top-level key, `local`, after `actions`. It is null, or an object with `host` and `programs`:
  - `host` is the host name whose process table roslurk read.
  - `programs` holds one entry per participant whose program roslurk read: `participant` (its id), `exe` (the
    program file) and `argv` (the words of its command line that [ADR-104](ADR-104-program-words-by-default.md)
    keeps). Sorted by `participant`.
- `local` is null when roslurk read no process table for the snapshot: a plain `assemble` (the fixtures), the feed of
  `watch` and `wait`, and a file of schema 1.
- The snapshot moves to schema 2. `from_wire` and the page read schema 1 and 2. A schema 1 file reads with `local`
  null, so `--from` on an old file still works. No other message type changes.
- The participant keeps only what the participant announces.

## Alternatives Considered
### Two fields on `Participant`
`exe` and `argv` beside `pid`. Rejected: four message types would change form, so four version numbers would rise,
and every participant of a scan, which roslurk never reads a program for, would carry two null keys. It would also
mix what a process announces with what roslurk read about it.

### Beside the snapshot
A `programs` message from `serve`, and the CLI reading `/proc` while it prints. Rejected: `dump` and a saved file
would lose the facts, and the CLI would read the host outside the snapshot.

### An optional key with no new version
An older `from_wire` ignores an unknown top-level key, so it would still read the file. Rejected: ADR-089 raises the
number on any change. Version 0.1.0 is not released, so no reader of schema 1 exists outside this repository.

## Consequences
- Every snapshot fixture changes: schema 2 and `"local":null`. `pixi run goldens` regenerates them.
- A saved snapshot of a local system names the paths of its programs. A path may hold a user's home folder.
- An older roslurk refuses a new file with `schema is 2; roslurk reads schema 1`.
- Cost if wrong: one more snapshot version, and the readers keep taking schema 2.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R921 to R923) and
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R931, R933).
