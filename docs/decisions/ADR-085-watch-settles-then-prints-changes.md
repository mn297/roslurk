# ADR-085: `roslurk watch` settles, prints one base line, then each change

## Status
Accepted. Amends [ADR-028](ADR-028-exit-codes.md) for `roslurk watch --json` only: one JSON document per line.

## Date
2026-11-29

## Context
`roslurk watch` prints one line per change until it is stopped (U23, U26). Discovery needs a few seconds: on the
bench a Fast DDS node's name arrived 3.1 s after its endpoints (spike 7,
[../research/spikes.md](../research/spikes.md)), and spike 1 measured 3.0 s until the graph stopped changing. With no
wait, the first seconds would print every running node as new.

[ADR-028](ADR-028-exit-codes.md) says that `--json` prints exactly one JSON document. A stream has no end, so it
cannot be one document.

The owner was asked on 2026-11-29, with three choices: a base line, then changes; the whole graph as added lines;
nothing until a change.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- `watch` first watches for `--seconds` (default 4) and prints nothing. The graph at the end of that time is the
  **base**.
- Then it prints one line that states the base: the source, the counts and the time.
- Then it prints each change as roslurk sees it, at most one batch per 250 ms, the pace of
  [ADR-008](ADR-008-full-snapshot-per-change.md). It holds nothing back: a node that flaps prints each time.
- With `--json`, the output is one JSON document per line. Line 1 is the base snapshot, as `roslurk dump` prints it.
  Each later line is one `changes` message. So a saved log is complete in itself.
- `watch` runs until Ctrl-C, which ends it by SIGINT ([ADR-078](ADR-078-crash-exits-2-ctrl-c-130.md)).

## Alternatives Considered
### The whole graph as added lines first
As `kubectl get -w` does. Rejected by the owner: 300 nodes would scroll past before the first real change.

### Nothing until a change
Rejected by the owner. A quiet system would look like a wrong address, and a log would not say what was there at the
start.

### Hold a removal back for some seconds
Not chosen. It would hide a short flap, and it would delay every removal. The log shows what roslurk saw.

## Consequences
- Cost if wrong: a node that joins in the first 4 s is part of the base, not an event. `--seconds 0` makes the empty
  graph the base, and then every node prints.
- `watch --json` amends ADR-028's "exactly one JSON document" for this command only: one document per line.
- A time in the output is the time roslurk saw the change. A hard-killed Fast DDS node leaves the graph 20 s after it
  died (C1).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R720 to R722).
