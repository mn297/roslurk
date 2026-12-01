# ADR-121: The scan reports its result so far each time it changes; the scan message says whether it is done

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-036](ADR-036-scan-probes-local-domains.md): a probe
reports each participant when it first sees it, not when the listening time ends.

## Date
2026-11-30

## Context
The owner, on 2026-11-30: "too long before first see anything ... everytime i open website i need to wait full scan
before seeing anything."

`scan.scan` returned one result when its listening time ended, 10 s by default. Nothing left it earlier:

- `listen` yields each sighting as it hears it, but `scan` only kept them in a list.
- `probe` ran `feed.watch_all`, which sleeps the whole time and returns each observer's last graph at the end.
- `roslurk scan --json` printed one document at the end, and `serve` relayed that one document.

Measured on the owner's desk machine on 2026-11-30: `roslurk scan --seconds 10 --json` took 10.5 s. A read-only
observer on the same domain delivered its first graph 0.02 s after it started. So a probe knows its rows in the
first second and held them back for nine more.

Decided by: the builder. The orchestrator of the slice `early-rows` fixed the outline (partial results that replace
each other, no merge logic in the page); the names and the format are the builder's.

## Decision
- `scan(..., on_partial=None)` calls `on_partial(result)` with the result so far: once when the sockets have joined,
  then each time a kept sighting changed it. It waits 0.25 s after the first change that it has not yet reported, so
  a burst gives one call, and at most four calls come per second. No two calls overlap, and a change that leaves
  every row as it was gives no call.
- A partial result is a `ScanResult` like the final one, with `done` false. Its `unread` is empty: "the probe read
  nothing" is a verdict that only the end of the listening time gives. The returned result has `done` true.
- `probe` is a generator. It yields a sighting when an observer first delivers a participant, and stops its
  observers when the time is up. `scan` reads it in its probe thread and adds each sighting at once.
- The scan message moves to schema 2 with two new keys: `quick` ([ADR-122](ADR-122-quick-look-at-the-shells-domain.md))
  and `done`, a boolean, last. A reader takes schema 1 as a finished scan with no quick look.
- `roslurk scan --json --stream` prints one line per partial result while the scan runs, then the final message.
  Plain `scan --json` prints exactly one document, as before. `--stream` without `--json` exits 2.
- The text output of `roslurk scan` does not change. A row's address can change while the scan runs (a process
  first found on `lo` is later heard on `eno1`), and a terminal cannot take a printed row back. The `heard` lines on
  standard error already say what the scan found so far.

## Alternatives Considered
### A stream of sightings, merged by the reader
The child would print one line per sighting and the page would group them. Rejected: the grouping rule (reach
groups, the cover, the address of an interface with two subnets) would live in Python and in TypeScript. A whole
result per change keeps it in `scan.tranches`.

### Mark the last line by its position, with no `done` key
The scan message would keep schema 1. Rejected: a reader of `scan --json --stream` could tell the final result only
by the end of the stream, and a stream that breaks would read as a finished scan.

### Report at every sighting
Rejected. One Fast DDS process is heard on six interfaces within a second, and each report builds every row again.
A burst of 1800 sightings would build 1800 results.

### Print rows early in the text output
Rejected, for the reason in the decision. Cost if wrong: the terminal user still waits the listening time for the
table; one flag away, `--json --stream` shows the rows early.

## Consequences
- Cost if wrong: one more key and one more schema version to keep. A script that compares `schema` with 1 stops.
- A participant that a probe saw once stays in the result when it leaves before the scan ends, as a participant
  heard once by multicast always did.
- A row of a partial result can name another address than the final row of the same processes.
- The cap of 10 000 sightings per domain ([ADR-109](ADR-109-bounded-claims-and-sightings.md)) now counts multicast
  and probe sightings in the order they come, not the multicast ones first.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R1020, R1021, R1025, R1026).
