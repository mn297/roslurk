# ADR-082: `roslurk path` prints every shortest path

## Status
Accepted

## Date
2026-11-29

## Context
`roslurk path A B` answers "how does data get from A to B" (U9). Between two nodes there may be one route, several
routes of the same length, or longer side routes.

Measured on the 300-node fixture (spike 7, [../research/spikes.md](../research/spikes.md)):

- A breadth-first search found the 9 shortest routes between the two nodes that are furthest apart (12 hops) in
  under 1 ms.
- A search for every route that visits no node twice found none in 5 s.
- 288 of the 300 nodes sit on a cycle.

The owner was asked on 2026-11-29, with three choices: every shortest path; one shortest path; every path up to N
hops.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- A **path** is a row of nodes in which each node has a link ([ADR-081](ADR-081-links-are-topics-and-actions.md)) to
  the next one. A path never holds a node twice, so a cycle cannot loop.
- `roslurk path A B` finds every path from A to B with the fewest hops.
- The text prints the first 20 paths and then a count of the rest. `--json` holds up to 1000 paths and the full count.

## Alternatives Considered
### One shortest path
Rejected by the owner. Two parallel pipelines of equal length would read as one.

### Every path up to N hops
Rejected by the owner. On a dense graph it prints hundreds of routes or runs for seconds.

## Consequences
- Cost if wrong: a longer side route, through a fusion node for example, is not shown. A `--longer N` option can
  follow.
- Two nodes joined by three topics are one hop: the hop lists the three topics. Counting each topic as its own path
  would multiply the count at every hop.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R708 to R710).
