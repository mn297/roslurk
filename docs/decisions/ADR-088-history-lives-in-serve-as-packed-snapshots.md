# ADR-088: The history lives in `serve`, as packed full snapshots, and ends with its hub

## Status
Accepted

## Date
2026-11-29

## Context
The timeline needs the past graphs somewhere. Three questions: where they live, what is kept, and how much.

Measured for one 300-node snapshot (spike 7, [../research/spikes.md](../research/spikes.md)):

| Kept as | Size |
|---|---|
| Wire text | 734 kB |
| Wire text packed with zlib level 1 | 65 kB; 1.1 ms to pack, 0.4 ms to unpack |
| Python objects | 2.0 MB |
| Parsed in the page | 1.1 MB |
| The changes of one killed node | 0.5 kB |

[ADR-008](ADR-008-full-snapshot-per-change.md) sends a full snapshot per change because "a full snapshot needs no
merge logic on either side". [ADR-067](ADR-067-idle-hub-gives-way.md) lets a hub with no page give its domain away,
and a named hub stops 10 s after its last page closes.

The owner was asked on 2026-11-29, with three choices: in `serve`, packed snapshots; in `serve`, a base plus
changes; in the page only.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- Each hub of `serve` keeps a **history**: its last snapshots, each as wire text packed with zlib level 1, with the
  time roslurk saw it and its changes against the snapshot before it
  ([ADR-084](ADR-084-a-change-is-one-fact-keyed-by-names.md)).
- The history holds at most 1000 snapshots and at most 128 MB of packed text. It drops the oldest first.
  `serve --history N` sets the count; 0 turns the history off.
- A page that opens late gets the list of changes, and asks for any kept snapshot by its number.
- No code merges changes into a snapshot, on either side.
- The history ends when its hub stops. The start hub of `serve --on ADDR` runs for the whole run, with or without a
  page, until it gives its domain away. A hub that a page names runs while a page shows it, and 10 s more.

## Alternatives Considered
### A base plus changes
1000 changes would take under 2 MB. Rejected by the owner: the server would rebuild a past graph by replaying
changes, and a replay bug draws a graph that never was.

### In the page only
`serve` would not change. Rejected by the owner: a page opened after the crash, or reloaded, has no history, and 240
parsed snapshots take 270 MB of browser memory.

### A history that outlives its hub
Not chosen. No observer runs while the hub is closed, so the history would have a hole, and its numbers would start
again at 1.

## Consequences
- Cost if wrong: a switch to another address and back loses the first address's history.
- Memory: 65 MB for 1000 snapshots of 300 nodes. The byte cap holds for a larger graph.
- A flapping graph at four changes a second fills 1000 snapshots in about 4 minutes. A quiet graph keeps its last
  1000 changes with no age limit.
- One hub flush takes 29.2 ms on the 300-node scenario today; a packed entry and one diff add 3.7 ms (measured apart,
  not inside a running `serve`).
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R802 to R804) and
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R807 to R809, R813).
