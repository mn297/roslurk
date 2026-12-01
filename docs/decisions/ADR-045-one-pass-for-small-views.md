# ADR-045: A view of at most 150 lines is laid out in one ELK pass with ports; a larger view keeps the flow columns

## Status
Accepted. It lifts the rule "never use `INCLUDE_CHILDREN`" of [../../spec/SPEC-web.md](../../spec/SPEC-web.md) for
views of at most 150 lines. Amends [ADR-016](ADR-016-per-group-layout.md) and [ADR-042](ADR-042-flow-columns.md), which
stay the rule for larger views. Amended by [ADR-047](ADR-047-flow-columns-for-large-containers.md): inside a larger
view, a container with more than 150 lines of its own gets flow columns, not ELK. Amended by
[ADR-049](ADR-049-tile-layout.md): this rule is the value `flow` of the setting `layout`, the default.

## Date
2026-11-21

## Context
The owner chose the prototype's look as the default: lines at right angles, routed around boxes, with room reserved
for a name on every line ([ADR-044](ADR-044-settings-frames-and-views.md)). The prototype gets that look from one ELK
layered run over the whole view: frames as compound nodes (`elk.hierarchyHandling: INCLUDE_CHILDREN`), one fixed port
per row, orthogonal routing, edge labels.

The layout rule in force ([ADR-042](ADR-042-flow-columns.md), [ADR-016](ADR-016-per-group-layout.md)) cannot give
that look. It lays out each container alone, so no engine routes a line that leaves a frame. Spike 2 measured one
pass on 300 nodes as slow (2637 ms) and unstable (100% of nodes moved), and the spec forbids it since.

Measured on 2026-11-21, elkjs 0.12.1 in Node, port cards, one pass, Brandes-Koepf node placement:

| Snapshot | Cards | Lines | Layout |
|---|---|---|---|
| live `dds:77` | 24 | 18 | 81 ms |
| first 30 nodes of `snapshot_300.json` | 30 | 146 | 258 ms |
| first 60 nodes | 60 | 359 | 881 ms |
| first 100 nodes | 100 | 533 | 2873 ms |
| first 200 nodes | 200 | 1154 | 23094 ms |
| all 300 nodes, network-simplex placement, model order | 300 | not reached | stack overflow; no result in 120 s with a larger stack |

So the cost follows the line count, and one pass holds the 300 ms bound up to about 150 lines. The network-simplex
placement of the prototype is much slower on dense graphs (6211 ms at 60 nodes) and gave the same canvas on the live
system, so it is not used.

Decided by: the owner, on 2026-11-21, on the builder's proposal and numbers.

## Decision
- `layoutCards` counts the lines of the view. At 150 or fewer it runs one ELK layered pass over the whole view with
  `INCLUDE_CHILDREN`, fixed ports, orthogonal routing, model order and Brandes-Koepf placement, and returns ELK's
  routes and label places.
- Above 150 lines it keeps the rule of ADR-042 on cards and frames. The page then draws each line from row to row
  with no routing around boxes, and with no name on the line; the rows carry the names.
- R31 and W14 are unchanged. W14 runs on the 300-node fixture, which is far above the bound.

## Alternatives Considered
- **One rule only: ADR-042 with cards.** No rule of the spec changes. The lines between frames are not routed and
  have no reserved room for names, so the owner's default look is not reached on any system.
- **Tiles first: lay out each frame alone, pack the frames, route between them.** The target design
  ([../research/readable-graph.md](../research/readable-graph.md)). It needs a router that ELK does not have. Not
  tested; a spike is planned as a later step of `readable-graph`.
- **One pass at every size.** 23 s at 200 nodes.

## Consequences
- The owner's real systems (24 nodes with 18 lines on the live one) get the chosen look in the first build.
- Two layout paths until the tiles replace both. A view that crosses 150 lines changes its whole look.
- Not measured: how many boxes move in the one-pass path when one node is added. Model order should keep the order of
  layers and rows; the first build records the number (C203).
- Not measured: the flow-column path with cards on the expanded 300-node fixture. C3 (threshold 2000 ms) and W14
  (under 10%) are run again with card sizes in step 2.
- Cost if the bound is wrong: a view just under it lays out slower than 300 ms on a slow machine. The bound is one
  constant.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R211, Q4).
