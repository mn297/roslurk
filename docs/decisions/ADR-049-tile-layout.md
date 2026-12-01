# ADR-049: A tile layout as a value of a new `layout` setting, routed by our own channel router

## Status
Accepted. Amends [ADR-045](ADR-045-one-pass-for-small-views.md) and
[ADR-047](ADR-047-flow-columns-for-large-containers.md): their rule becomes the value `flow` of the new setting, and
stays the default. It would supersede them only if the owner makes `tiles` the default. Amended by
[ADR-050](ADR-050-names-between-tiles-cover-nothing.md): names between tiles cover nothing, and tiles stand 64 px
apart.

## Date
2026-11-22

## Context
The owner wants a layout that fills the window and one rule for every size
([../research/readable-graph.md](../research/readable-graph.md), Recommended Direction, "Tiles"). Today a view of 150
lines or fewer is one ELK pass (ADR-045), and a larger one stands in flow columns with straight lines (ADR-042,
ADR-047). Neither fills the window.

The tile spike ran on 2026-11-22 (`spikes/tiles/RESULT.md` on the branch `spike/tiles`; summary in the research
page, "Tile spike"). A *tile* is a frame that holds cards and no frame, or one card in no such frame. ELK lays out each frame tile alone, with a port on
the frame's edge for each row whose line leaves it. ELK `rectpacking` packs the tiles to the window ratio. A router
draws the lines between tiles. Medians of 5 runs in Node:

| View | Today: text fitted, lines over a card, moved | Tiles with the channel router: text fitted, lines over a card, moved | Tiles ms |
|---|---|---|---|
| live snapshot (16 nodes), defaults | 9.6 px, 0 of 8, 15 of 16 | 10.7 px, 0 of 8, 6 of 16 | 12 |
| live snapshot, `frameBy=namespace` | 9.5 px, 0 of 8, 5 of 16 | 12.1 px, 0 of 8, 12 of 16 | 7 |
| 300-node fixture, defaults | 1.9 px, 1183 of 1338, 0 of 300 | 1.9 px, 0 of 1338, 3 of 300 | 46 |
| 300-node fixture, `frameBy=namespace` (C204's view) | 0.8 px, 688 of 1338, 8 of 300 | 0.8 px, 0 of 1338, 83 of 300 | 1811 |

- Our own channel router routed 1338 lines in 27 ms. `libavoid-js` took 10.6 s at 300 lines, 82 s at 400, and gave
  no result at 600 in 15 minutes. Its license is LGPL-2.1-or-later.
- The packer ignores data flow: about half the lines between tiles run backward and loop round.
- Most moved cards are moved by the packing, which reflows its rows when one tile changes size.

Decided by: the owner, on 2026-11-22, on the builder's proposal and numbers ("ok proceed"). The points the proposal
left open went to the builder's rules of Q11 in [../../spec/SPEC-web.md](../../spec/SPEC-web.md), open for the owner.

## Decision
- A new setting `layout`, values `flow` (default; today's rule, ADR-045 and ADR-047 unchanged) and `tiles`
  ([ADR-044](ADR-044-settings-frames-and-views.md): every look choice is a setting).
- `layout=tiles`: tiles as above; ELK lays out each frame tile in one layered pass with the one-pass options of
  ADR-045 and ports on the frame's own edge; ELK `rectpacking` packs the tiles to the window ratio with a 40 px gap; a
  frame that holds frames packs its own tiles first.
- Lines between tiles are routed by a channel router of our own, in `web/src`: free space cut into rectangles, A*
  over them, each run in the middle of its channel, shared channels spread 4 px apart. No new dependency.
- `libavoid-js` is not used.
- A line between tiles carries a name only where a level run has room (Q8's `fit` rule); its rows carry the name
  always. Room kept for every name between tiles is not built.
- ELK and React Flow stay ([ADR-015](ADR-015-elk-and-react-flow.md)). Nothing uses ELK's interactive strategies.

Left to Q11 of the spec, as builder's rules the owner may change: how R31 applies to `tiles` (it fails W14's setup
with cards: 27.7%); names inside a dense tile; tile order; and the ratio the packer aims at.

## Alternatives Considered
- **libavoid-js as the router.** Same routes as ours on the live snapshot. Rejected on speed: minutes above about
  300 lines. The LGPL would also add conditions on the shipped page and a 561 KB dependency.
- **Tiles with straight lines between tiles.** Cheapest; 3 of 8 live lines and 1161 of 1338 at 300 nodes cross a card.
  It stays possible as a value of a second setting.
- **Replace today's layout with tiles.** Ruled out for now: the owner picks looks by ticking single features
  (ADR-044), and tiles fail R31 on C204's view.
- **A fixed packing width (a power of 1.25).** Measured as a diagnostic: it removed the moves on two of four views,
  but not when a tile changes shape. Not a fix on its own.

## Consequences
- The live system opens whole at 10 px or more (R218), where today it opens at 10 px from the top left.
- Lines between tiles never cross a card. Inside a tile, ELK's routes stay as today.
- Two layout rules stay in the code, behind one setting: about 500 to 600 more lines of `web/src` plus tests
  (a guess from the spike's code).
- R31 is not met by `tiles` on C204's view (27.7%). Until a stable packer exists, `tiles` cannot be the default under
  R31 as written.
- On a dense tile with names kept on every line, ELK inside the tiles takes 1.8 s at 300 nodes in Node, close to the
  2000 ms bound. Chrome is not measured.
- About half the lines between tiles loop round, since the packer ignores data flow. Each has 4 to 9 bends.
- Cost if wrong: one setting value and its code; `flow` stays the default and keeps its tests.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R211, R225 to R229, Q11).
