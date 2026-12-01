# ADR-050: A name between tiles covers no line, name, card or frame header; tiles stand 64 px apart

## Status
Accepted. Amends [ADR-049](ADR-049-tile-layout.md): its 40 px gap and its rule for names between tiles.

## Date
2026-11-22

## Context
ADR-049 put a line's name between tiles on the longest level run of its route, with no room kept, and packed the
tiles 40 px apart. The router spread lines that share a channel 4 px apart.

The owner opened the tile layout on 2026-11-22 and asked why text overlapped the lines, and for more space between
the tiles.

Measured the same day with the product's `layoutTiles` (`spikes/tiles/overlap.ts`, branch `spike/tiles`):

| View | Names | Over another line | Over another name | Over a card | Over a frame header |
|---|---|---|---|---|---|
| live snapshot, defaults | 7 of 8 | 4 | 4 | 0 | 0 |
| live snapshot, `frameBy=namespace` | 6 of 8 | 3 | 0 | 0 | 0 |
| 300-node fixture, defaults | 1259 of 1338 | 1198 | 790 | 47 | 0 |
| 300-node fixture, `frameBy=namespace` | 1337 of 1338 | 207 | 152 | 0 | 31 |

Today's `flow` layout has none: ELK keeps room for each name. On the live snapshot four lines ran 4 px apart in one
channel, and their four names lay on top of each other.

Decided by: the owner (the problem, and "more space"); the builder (the rule and the gap, on the numbers below).

## Decision
- A name between tiles sits on a level run of its route, at the first place where it covers no other line, no other
  name, no card, box or quiet list and no frame header. Places are tried from the middle of the longest run outward,
  in steps of 8 px, then on shorter runs; lines go in id order. A line with no such place has no name on the line;
  its rows still show it.
- Level runs that share a channel stand up to 18 px apart (upright runs stay 4 px apart), so a 14 px name fits
  between two of them.
- Tiles stand 64 px apart: one channel then holds four level runs 18 px apart, each with room for its name.

## Alternatives Considered
Measured on the four views with the rule above (names over anything: 0 at every gap):

| Gap | Live, defaults: named, fitted text | Live, namespace | 300, defaults: named | Cards moved on one add: live, live namespace, 300, 300 namespace |
|---|---|---|---|---|
| 40 px | 7 of 8, 10.7 px | 6 of 8, 12.1 px | 306 of 1338 | 6/16, 12/16, 3/300, 83/300 |
| 56 px | names not counted, 10.6 px | names not counted, 10.2 px | not measured | 6/16, 0/16, 0/300, 83/300 |
| **64 px** | **7 of 8, 10.6 px** | **6 of 8, 11.6 px** | **293 of 1338** | **6/16, 0/16, 271/300, 83/300** |
| 80 px | 7 of 8, 10.5 px | 7 of 8, 9.7 px | 302 of 1338 | 7/16, 0/16, 0/300, 83/300 |
| 96 px | 7 of 8, 9.7 px | 7 of 8, 8.7 px | 335 of 1338 | not measured |

- **Keep 40 px with the new rule.** No overlap either, but four lines of one channel stand 10 px apart and a name
  fits only by sliding sideways, close to the next line. Not "more space".
- **80 px or more.** The live namespace view falls under 10 px of fitted text, so the page no longer opens with the
  whole graph.
- **Choose the gap by the moved share.** The share jumps between gaps (300 nodes: 0 at 56, 72 and 80 px, 271 at
  64 px): the packer reflows its rows when one tile changes. Picking the gap that scores well on the fixture would
  hide that, so the gap follows the room for names.
- **Room kept for every name between tiles** (wider channels where names run). Not built: a channel can be widened
  only along a line that crosses no tile, and that line does not exist inside a packed row.

## Consequences
- No name between tiles covers a line, a name, a card or a frame header (W229 checks it on four views).
- Fewer lines carry a name between tiles where lines bunch: 293 of 1338 on the 300-node fixture, 7 of 8 on the live
  snapshot. The rows carry every name.
- The canvas grows a little: fitted text 10.6 px on the live snapshot (10.7 at 40 px).
- Placing names adds about 60 ms in Node on the 300-node fixture (routing 20 ms before, 83 ms after).
- One added node on the 300-node default view now moves 271 of 300 cards (3 at 40 px). `tiles` was already off by
  default for R31; this adds to the case for a packer that keeps the old places (Q11).

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R226 to R228, Q11).
