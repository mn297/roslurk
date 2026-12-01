# ADR-042: Containers of groups are placed in data-flow columns; only containers of nodes go to ELK

## Status
Accepted. Supersedes [ADR-017](ADR-017-proxy-edges.md). Amended by [ADR-045](ADR-045-one-pass-for-small-views.md): a
card view of at most 150 lines is laid out in one ELK pass. Amended by
[ADR-047](ADR-047-flow-columns-for-large-containers.md): a container of nodes with more than 150 lines of its own gets
flow columns, not ELK.

## Date
2026-11-21

## Context
R31 bounds layout stability: when one node is added to the fully expanded 300-node view, fewer than 10% of the node
boxes may move more than 180 px (test W14, namespace `/perception/unit0`). Both edge rules of ADR-017 missed it:

| Edge input to ELK | W14 moved | 25-namespace diagnostic: median, min, max, under 10% |
|---|---|---|
| Proxy edges at every level (ADR-017) | 156 of 300, 52.0% | 32.0%, 1.0%, 100.0%, 10 of 25 |
| Each edge in the deepest container that holds both ends (built until now) | 36 of 300, 12.0% | 3.3%, 0.0%, 100.0%, 20 of 25 |

The cause, checked on 2026-11-21: a container's ELK run gets edges whose ends lie deeper than its children, and ELK
ignores them. So it treats its group children as unconnected parts and its component packer places them by size. When
one group grows, the packer reorders its neighbours. On `/perception/unit0` the 12.0% is units 0, 1 and 4 swapping
places inside `perception`. The same packing stacked the top-level groups in one column with no regard to data flow,
so the `/camera/driver` to `/perception/detector` edge crossed the `demo` group.

The owner ruled on 2026-11-21: keep R31 and its 10% bound, spend a bounded effort (two attempts) on "a stable root
arrangement", never weaken the target. A Fable subagent designed the rule and measured five variants; the builder
reran its numbers.

Decided by: the owner (option 2, bounded); a Fable subagent (the rule); builder (built it, first attempt).

## Decision
`layoutView` splits the containers (the root and every expanded group) in two kinds:

1. A container with no group child goes to ELK's layered algorithm with `ELK_OPTIONS`, unchanged. All such containers
   go in one ELK call, under a wrapper node with `elk.algorithm: fixed`.
2. A container with at least one group child, collapsed or expanded, is placed in TypeScript, without ELK. Its
   children other than dots are blocks. Each edge is lifted to the two children that hold its ends, and a dot links each
   of its publisher blocks to each of its subscriber blocks.
3. Each block gets a flow rank: 0 if nothing feeds it, else one more than the highest rank that feeds it. Blocks that
   feed each other in a loop (one strongly connected component) share a rank. The rank depends only on which paths
   exist, never on edge counts or sizes.
4. The n blocks of one rank form a band, in view order. The band gets `max(1, round(sqrt(n / 2)))` columns, and block
   i goes to column `i mod count`. Columns are top-aligned stacks with a 14 px gap; columns stand left to right with a
   48 px gap.
5. A dot stands in a lane right of its last publisher column, or left of its first subscriber column if it has no
   publisher. It aims at the mean centre height of its blocks and moves down past earlier dots.
6. Padding stays `top=32, left=12, bottom=12, right=12` in every container.

A block changes column only when a path between two blocks appears or goes, or when the block count of its rank
crosses a step of the column formula. A block that grows pushes the blocks right of its column and below it in its
column by the growth, and moves no other block.

## Alternatives Considered
Measured by the subagent with one harness that first reproduced both old numbers; elkjs 0.12.1 in Node.

| Rule | W14 | 25 namespaces: median, min, max, under 10% | Node ms, 300 expanded | Small page crosses `demo` |
|---|---|---|---|---|
| Proxy edges at the root only | 132 of 300, 44.0% | 8.0%, 0.7%, 100.0%, 16 of 25 | 805 | no |
| Deepest container, `elk.separateConnectedComponents: false` | 6 of 300, 2.0% | 2.0%, 0.0%, 4.0%, 25 of 25 | 469 | yes: one column in view order |
| Flow columns, split by size toward aspect 1.6 | 9 of 300, 3.0% | 2.3%, 0.0%, 76.0%, 22 of 25 | 405 | no |
| **Flow columns, split by count (this ADR)** | **9 of 300, 3.0%** | **2.0%, 0.0%, 3.7%, 25 of 25** | **397 to 456** | **no** |

- Proxy edges at the root only: ELK re-layers the root on small changes, and units inside a group are still packed by
  size.
- Component separation off: stable, but one column in view order, so the top level ignores data flow.
- Split by size: three of the 25 adds tipped a split threshold and moved 204 to 228 boxes.
- Changing the target (measure moves per top-level group, or bound the median): ruled out by the owner.

## Consequences
Measured on 2026-11-21 in the repository: W14 9 of 300, 3.0%; the 25-namespace diagnostic median 2.0%, max 3.7%, 25 of
25 under 10%; W13 and W15 pass; Node layout of the 300-node view about 418 ms; C3 in Chrome 492 ms (threshold
2000 ms); C4 31 ms (threshold 300 ms). On the small page, `camera` stands left of `perception` and the driver to
detector edge crosses no group.

Costs if wrong:

- A new upstream source moves much. A new block that feeds an existing column lands left of it and pushes everything
  right by its width plus 48 px. A new one-node namespace `/zzz` that publishes into `/base/unit0` moved 300 of 300
  boxes by more than 180 px. W14 does not cover this case.
- A band re-deals its columns when its block count crosses 4 to 5, 12 to 13, or 24 to 25.
- Containers of groups get no crossing minimisation: blocks keep view order, so a long edge can pass over a box in a
  middle column. A root with many loose nodes plus one namespace gets this cruder placement in place of ELK's.
- Loops hide flow. On the 300-node fixture all six top-level groups feed each other, so they share one band and view
  order decides their places. Data flow orders a container only where its graph has a direction.
- A collapsed group child also makes a container "of groups", so expanding a group does not rearrange the root. An
  all-collapsed root therefore never goes to ELK.
- The loop finder recurses as deep as the longest path between blocks of one container; not tested beyond the
  fixtures.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R30 to R32, Q1).
