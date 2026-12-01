# ADR-016: Each namespace group is laid out on its own, with ELK's model order kept fixed

## Status
Accepted. Amended by [ADR-045](ADR-045-one-pass-for-small-views.md): a card view of at most 150 lines is laid out in one
ELK pass.

## Date
2026-11-19

## Context
The `skeleton` slice requires that a 300-node graph keeps at least 90% of its nodes in place when one node is added.
ELK has no documented incremental mode.

Spike 2, on 2026-11-19, on a synthetic graph of 300 nodes and 1000 topics:

| ELK mode | Layout time | Nodes that jump when one is added | Canvas width |
|---|---|---|---|
| One pass over all groups | 2637 ms | 100% | 59728 px |
| Each group on its own, with model order | 265 ms | 3.3% | 6718 px |

- One-pass layout with model order crashed inside elkjs 0.12.1 on every run.
- The spike measured stability with the new node at the end of the input list. ELK's model order keeps the picture
  stable only if the input order is stable.

Decided by: owner, after spike 2.

## Decision
- Each namespace group is laid out on its own (`elk.hierarchyHandling` `SEPARATE_CHILDREN`) with ELK's model order
  (`elk.layered.considerModelOrder.strategy` `NODES_AND_EDGES`).
- The order of nodes and edges given to ELK stays fixed between layouts. An `OrderRegistry` gives each view id the
  same rank for the life of the page and gives a new id the next rank. Siblings and edges are sorted by rank.
- Builders MUST NOT use `INCLUDE_CHILDREN` or ELK's interactive strategies.

`ELK_OPTIONS`, set on the root and on every expanded group (the fast and stable set that spike 2 measured):

| Option | Value |
|---|---|
| `elk.algorithm` | `layered` |
| `elk.direction` | `RIGHT` |
| `elk.hierarchyHandling` | `SEPARATE_CHILDREN` |
| `elk.layered.considerModelOrder.strategy` | `NODES_AND_EDGES` |
| `elk.padding` | `[top=32,left=12,bottom=12,right=12]` |
| `elk.spacing.nodeNode` | `14` |
| `elk.layered.spacing.nodeNodeBetweenLayers` | `48` |

## Alternatives Considered
### One pass over all groups
Rejected. Spike 2 measured 2637 ms and 100% of nodes moved; with model order it crashed inside elkjs.

### ELK's interactive strategies
Rejected. Spike 2 measured them as slow and unstable.

## Consequences
- Cost if wrong: replace `layout.ts` only.
- Per-group layout does not see an edge whose ends sit in different containers. How such edges reach ELK is
  [ADR-017](ADR-017-proxy-edges.md).
- Measured at `skeleton` step 5, on the 300-node fixture: test C3, layout with all groups expanded, took 496 ms (300
  boxes, 31 groups, 296 dots, 2045 edges) against a 2000 ms threshold. The stability test W14 fails at 12.0% against a
  10% bound: whole top-level groups move as rigid blocks when one group grows. See [ADR-017](ADR-017-proxy-edges.md).
- The layout thresholds (300 ms collapsed, 2000 ms expanded, 10% moved) are a quality bar in
  [../../CONSTRAINTS.md](../../CONSTRAINTS.md).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
