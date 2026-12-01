# readable-graph: the idea

The owner judged the `clickable-graph` page on 2026-11-21: "dont like UI layout, edges too cluttered". This page
records the redesign that came out of that session: the problem, the direction the owner chose, the measured numbers,
and what is still a bet. It is the input for the `readable-graph` slice ([../../tasks/plan.md](../../tasks/plan.md)).
It is not a spec.

The prototype was a throwaway page whose code is not in this repo. Each tick on it redrew the live system.

## Problem Statement

How might we show every topic name and the key facts of every node at first glance, on a system of 25 to 60 nodes,
with lines the eye can follow and a layout that fills the window evenly?

## What the page shows today

Measured on the live system `dds:77` (bound to `lo`) on 2026-11-21: 24 nodes, 44 topics, 4 actions, 9 OS processes.
Infrastructure topics are hidden.

- No topic name is visible. The view has 51 edges, and R39 hides every label above 40.
- 32 of the 44 topics have one end only: 23 have no subscriber and 9 have no publisher. Each is a line to an unnamed
  dot. Only 13 pairs of nodes are linked.
- All 24 nodes sit in the root namespace, so namespace groups do nothing. The 9 processes are the real groups:
  `rviz2` holds 8 nodes, `move_group` 6, `ros2_control_node` 5.
- The lines are curves drawn straight between boxes, so they cross boxes.

## Recommended Direction

**Port cards.** A node is a card. Every topic the node writes or reads is one row on the card. A line joins the same
topic on two cards, from row to row. A *loose topic* (one end only) is a row with no line. On the live system this
draws 18 lines where the page draws 51, and shows all 48 names.

**Two views.** The full view has one card per ROS node. The condensed view has one box per OS process, with one
labelled line per pair of processes: 8 boxes and 10 lines on the live system.

**Settings.** Every choice of the prototype becomes a setting of the page. The owner's defaults are in the table
below. More settings may follow.

**Tiles.** The layout stops running ELK once over the whole graph. A *tile* is one frame of the chosen division
(a process, a namespace, or a single card). ELK lays out the inside of each tile. A packer places the tiles to the
ratio of the window. A router draws the lines between tiles. The page opens at readable text (10 px); the owner
scrolls and zooms for the rest. Nothing folds by itself.

## The settings and the owner's defaults

Chosen by the owner on 2026-11-21, on the prototype. Two rows come from later words of the same day: a selection
lights its topic and leaves the rest as it is ("keep others same visibility ... to avoid losing global map"), and the
legend covers every mark ("need a legend for everything too"). The exact fields are in
[../../spec/SPEC-web.md](../../spec/SPEC-web.md) (Settings).

| Setting | Default | Other values |
|---|---|---|
| View | Full: one card per ROS node | Condensed: one box per process |
| Frame the nodes by | OS process | Namespace; no frames |
| Colour by | OS process | Namespace; message package; no colour |
| Draw a linked topic as | A: a row on both cards, joined by a line | B: its own named pill; C: one line per node pair, names on the line |
| Topic name on the line (style A) | On every line, room reserved | Rows only; where a straight run has room; once per topic |
| Line shape | Right angles, routed around boxes | Curves |
| Actions, as dashed lines | on | off |
| Infrastructure topics, as rows with no line | off | on |
| A loose topic | List every one on its node | 3 per side, then "+N more"; a count only; hide |
| A node with nothing to show | A small card each | One shared list per frame; hide |
| Process name and PID | on | off |
| In / out counts on each card | on | off |
| Message type next to each topic | on | off |
| QoS tags: BE (best effort), TL (transient local), ACT (action) | on | off |
| Short `~/` name for a node's own topics | on | off |
| Shorten long number suffixes in node names | off | on |
| Condensed view lists the ROS nodes of each process | on | off |
| Cut a long topic name at | 34 characters | 48; never |
| Hover a topic: everything else fades | on | off |
| Search box that lights the matching topics | on | off |
| Topic table under the graph | off | on |
| Density | Normal | Compact |
| Click a process frame to fold only that process | on | off |
| A selected or hovered topic | Lit brightly, the rest unchanged | Lit, and the rest fades (today, R38) |
| Legend | Every mark the view draws: colours, row marks, QoS tags, line styles | off |
| Click opens a details panel | on (slice `inspect`) | off |
| Mini-map in a corner | on | off |
| Keep the choices in the URL | on | off |

## Measured

All numbers are for the live system, with 11 px text, in a window of 1568 × 968 px (a 1600 × 1000 browser).
"Cards cover" is the area of the cards over the area of the canvas. "Text when fitted" is the text size after the
whole canvas is scaled into the window.

| Layout | Canvas, px | Cards cover | Text when fitted |
|---|---|---|---|
| One ELK pass, port cards, process frames | 1983 × 1449 | 23% | 7.3 px |
| Best of 16 ELK option sets (`MIN_WIDTH` layering) | 2107 × 1192 | 26% | 8.2 px |
| Tiles: each frame alone, then ELK `rectpacking`, 40 px gap, no room yet for the lines between tiles | 1772 × 1208 | 30% | 8.8 px |

- **ELK options do not fill the window.** The layered algorithm orders boxes by data flow and ignores area.
- **Names on every line cost width.** With room reserved for each name the canvas is 3993 × 858 px. At 10 px text
  the window then shows about 40% of the width.
- **Frames cost room.** In the prototype, with the empty nodes merged and no room reserved for names, style A is
  1435 × 1527 px with no frames and 2779 × 1174 px with process frames.
- **One pass does not scale.** On `tests/fixtures/snapshot_300.json` (300 nodes, 1000 topics) one ELK pass with ports
  overflowed the stack. With a 30000-frame stack it did not finish in 120 s. Packing 300 single-card tiles took
  84 ms.
- **Infrastructure topics need a rule.** Drawn as lines, `/rosout` and `/parameter_events` gave 427 lines. The
  prototype draws a *bus topic* (an infrastructure topic, or one with more than 12 writer-reader pairs) as a row on
  each node with no line.
- **Trimming rows barely helps.** At most 3 loose rows per side, with the empty nodes merged, shrank the one-pass
  canvas from 1983 × 1449 to 1951 × 1356 px.

Not measured: rates (roslurk never subscribes), any layout with a router, the stability test W14 on any new layout,
and a real robot with processes on a second host.

## Key Assumptions to Validate

- [ ] A router can draw right-angle lines between packed tiles, with room for names, in under 300 ms at 300 nodes.
      Test: a spike on both snapshots with `libavoid-js` and with a simple channel router of our own. ELK does not
      route between boxes that are already placed.
- [ ] Tile packing still gives 9 px text when fitted on the live system, once the lines have room.
      Test: measure it in the same spike. It is 8.8 px before line room, so this may fail.
- [ ] One added node moves under 10% of the boxes by more than 180 px (R31, W14). Test: W14 on the new layout.
- [ ] The 25 settings stay testable. Test: each setting is one flag of the view options with one web test, and no
      setting changes the meaning of another.
- [ ] Every node carries a process name and a PID on a real robot, also from a second host. Test: the B2. If not,
      the frame label falls back to the host, then to the participant id.

The tile spike of 2026-11-22 tested the first three. Its verdicts are in [Tile spike](#tile-spike).

## Tile spike

Run on 2026-11-22. Code, commands and SVGs are in `spikes/tiles/` on the branch `spike/tiles`; the full result is
`spikes/tiles/RESULT.md` there. A *tile* is a frame that holds cards and no frame, or one card in no such frame. ELK lays
out each frame tile alone. ELK `rectpacking` packs the tiles to the window ratio, 40 px apart. Lines between tiles
run straight, or are routed by our own channel router, or by `libavoid-js`. The live system is the snapshot saved on
2026-11-22: 16 nodes and 8 lines after the default rules, so it is smaller than on 2026-11-21.

Median of 5 runs in Node. Moved: cards moved more than 180 px by one added node, as W14 counts.

| View | Layout | Total ms | Canvas px | Cards cover | Text fitted | Lines over a card | Moved |
|---|---|---|---|---|---|---|---|
| live, defaults | today | 18 | 1803 × 980 | 26.0% | 9.6 px | 0 of 8 | 15 of 16 |
| live, defaults | tiles, straight | 14 | 1573 × 874 | 33.5% | 11.0 px | 3 of 8 | 6 of 16 |
| live, defaults | tiles, channel router | 12 | 1607 × 874 | 32.8% | 10.7 px | 0 of 8 | 6 of 16 |
| live, defaults | tiles, libavoid | 13 | 1585 × 874 | 33.2% | 10.9 px | 0 of 8 | 6 of 16 |
| live, `frameBy=namespace` | today | 8 | 1815 × 893 | 31.8% | 9.5 px | 0 of 8 | 5 of 16 |
| live, `frameBy=namespace` | tiles, straight | 7 | 1415 × 764 | 47.6% | 12.2 px | 4 of 8 | 12 of 16 |
| live, `frameBy=namespace` | tiles, channel router | 7 | 1431 × 780 | 46.1% | 12.1 px | 0 of 8 | 12 of 16 |
| live, `frameBy=namespace` | tiles, libavoid | 7 | 1419 × 768 | 47.2% | 12.2 px | 0 of 8 | 12 of 16 |
| 300 nodes, defaults | today | 4 | 5758 × 5610 | 55.6% | 1.9 px | 1183 of 1338 | 0 of 300 |
| 300 nodes, defaults | tiles, straight | 24 | 9098 × 4036 | 48.9% | 1.9 px | 1161 of 1338 | 3 of 300 |
| 300 nodes, defaults | tiles, channel router | 46 | 9143 × 4063 | 48.3% | 1.9 px | 0 of 1338 | 3 of 300 |
| 300 nodes, `frameBy=namespace` | today | 358 | 6894 × 13529 | 11.9% | 0.8 px | 688 of 1338 | 8 of 300 |
| 300 nodes, `frameBy=namespace` | tiles, straight | 1818 | 22149 × 10136 | 4.9% | 0.8 px | 204 of 1338 | 83 of 300 |
| 300 nodes, `frameBy=namespace` | tiles, channel router | 1811 | 22179 × 10148 | 4.9% | 0.8 px | 0 of 1338 | 83 of 300 |

- libavoid routed 200 lines in 0.2 s, 300 in 10.6 s and 400 in 82 s on the 300-node fixture, and gave no result on 600
  lines in 15 minutes. So it has no row at 300 nodes. Its license is LGPL-2.1-or-later, which does not by itself rule
  it out.
- On the 300-node namespace view, ELK inside the 25 frame tiles takes 1.8 s: it keeps room for a name on 40 to 55
  lines per tile. With `lineName=fit` the tiles take 1.0 s, the cards cover 7.3%, and 9 of 300 cards move (3.0%).
- About half the lines between tiles run backward (4 of 8 on the live system, 691 of 1338 at 300 nodes), because the
  packer ignores data flow. Each routed line has 4 to 9 bends.
- Most moved cards are moved by the packing, not by ELK inside a tile. A fixed row width removed the moves on two
  views and not on the two others.

Verdicts on the Key Assumptions:

| Assumption | Verdict |
|---|---|
| A router draws right-angle lines between packed tiles, with room for names, in under 300 ms at 300 nodes | ✓ for the lines and the time: our channel router, 27 ms for 1338 lines, no line over a card. ✗ for libavoid (minutes). Not shown for names: no room is kept; a name fits on a level run of 1259 of 1338 lines |
| Tile packing gives 9 px text when fitted on the live system, once the lines have room | ✓ 10.7 px (defaults) and 12.1 px (`frameBy=namespace`) with the router, on the 16-node snapshot |
| One added node moves under 10% of the boxes by more than 180 px | ✗ on W14's setup with cards (C204's view): 27.7%. ✓ with the default settings at 300 nodes (1.0%) and with `lineName=fit` (3.0%). ✗ on the live views: 37.5% and 75.0% |

## MVP Scope

In, built first: the full view in style A with the owner's defaults; the condensed view; the settings panel with every
setting that only changes text, colour or visibility; hover fade, search, legend, mini-map, choices in the URL; the
tile layout with the ELK packer.

In, built after, in this order: fold one process by a click; the topic table; styles B and C. B and C are each a
second way to draw and lay out the graph, not a flag.

Outside the slice: the details panel. It belongs to `inspect`.

## Not Doing (and Why)

- Rates on the lines. roslurk never subscribes ([ADR-001](../decisions/ADR-001-observe-only.md)); rates belong to
  `inspect` ([ADR-034](../decisions/ADR-034-rates.md)).
- Folding by itself to fit the window. The owner chose plain scroll and zoom.
- One ELK pass over a large graph. It took 23 s at 200 nodes and did not finish at 300. A small view may still use
  one pass, if the owner accepts [ADR-045](../decisions/ADR-045-one-pass-for-small-views.md).
- Services on the graph. The live system has 195; they would bury the topics.
- Dragging boxes by hand, and replacing React Flow or ELK. Both are outside the agreed scope
  ([ADR-015](../decisions/ADR-015-elk-and-react-flow.md)).

## Open Questions

- The router: `libavoid-js` (its license needs a check) or our own? The tile spike points to our own: libavoid is
  LGPL-2.1-or-later and takes minutes above about 300 lines ([Tile spike](#tile-spike)).
- The packer: ELK `rectpacking` is the start. If the fill stays low, is a small annealing optimiser worth its code?
- A bus topic: above how many writer-reader pairs does a topic lose its lines? The prototype uses 12.
- New settings: layout shape (fill the window, or follow the data flow), text size, the bus threshold?
- Does the W14 bound stay as written when a frame can change shape?
- Which accepted decisions does the slice supersede? Likely [ADR-042](../decisions/ADR-042-flow-columns.md) (flow
  columns), [ADR-018](../decisions/ADR-018-readability-in-first-browser-slices.md) (collapsed start over 30 nodes)
  and the label rule R39. Each needs a new ADR.
