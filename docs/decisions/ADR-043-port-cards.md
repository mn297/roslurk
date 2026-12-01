# ADR-043: A node is a card with one row per topic; a loose topic and a bus topic get a row and no line

## Status
Accepted. Supersedes [ADR-020](ADR-020-topic-drawing.md). Amended by
[ADR-051](ADR-051-park-styles-b-and-c.md): styles B and C are parked.

## Date
2026-11-21

## Context
The owner looked at the `clickable-graph` page on the live system `dds:77` (24 nodes, 44 topics, 4 actions) and said:
"dont like UI layout, edges too cluttered", "i must be able to see the edges topics name by default without
clicking", "by default nodes edges should contain more information without clicking".

Measured on that system on 2026-11-21, infrastructure hidden:

- The page drew 24 boxes, 33 dots and 51 edges, and no topic name: R39 hides every label above 40 edges.
- 32 of the 44 topics have one end only (23 with no subscriber, 9 with no publisher). By ADR-020 each is a dot with
  one edge. Only 13 pairs of nodes are linked.
- With infrastructure shown, `/rosout` and `/parameter_events` link every node to every node: 427 lines in the
  prototype.

The owner compared four drawings of the same snapshot in a prototype
([../research/readable-graph.md](../research/readable-graph.md)) and chose style A as the default.

Decided by: the owner (the style and its defaults); builder (the bus rule and its threshold, open in
[../../spec/SPEC-web.md](../../spec/SPEC-web.md) Q6).

## Decision
- A node is a card. The card lists every topic and action the node writes or reads, one row each, with the facts of
  that end: name, message type, QoS tags.
- A *linked* topic has at least one writer and one reader on two different cards. It gets one line per writer-reader
  pair, from the writer's row to the reader's row. The row carries the name, so a line needs no label to be read.
- A *loose* topic has no such pair. It is a row with no line and no dot.
- A *bus* topic is an infrastructure topic, or a topic with more than 12 writer-reader pairs. It is a row on each of
  its cards, with no line.
- The dot, the stub and `topicShape` go away with the build of `readable-graph` step 2. H4, the owner's shape rule,
  is not needed any more.

## Alternatives Considered
Each was drawn on the live snapshot with ELK; text 11 px.

| Drawing | Boxes | Lines | Canvas, px | Why not the default |
|---|---|---|---|---|
| Today: edge or dot (ADR-020) | 24 + 33 dots | 51 | not measured | no names; 32 lines are stubs |
| **A: port cards (this ADR)** | **24** | **18** | **1983 × 1449** | |
| B: a linked topic is its own named pill | 39 | 33 | 3924 × 736 | 15 more boxes, twice as wide; a topic is drawn two ways |
| C: one line per node pair, names on the line | 24 | 14 | 3145 × 1252 | each label takes a column; a topic with four readers repeats four times |

B and C stay as settings of the page ([ADR-044](ADR-044-settings-frames-and-views.md)). They are built after A.

## Consequences
- 18 lines where the page drew 51, and all 48 names visible, on the live system.
- Cards are tall: the live `controller_manager` has 9 rows. The canvas is larger than a 1600 × 1000 window; the owner
  chose to scroll and zoom.
- A name over the cut length is clipped in the middle. The full name shows on hover and in the status bar.
- Cost if the bus threshold is wrong: a topic with 13 pairs loses its lines, or one with 12 pairs draws 12 lines.
  The threshold is one constant.
- R26, R27 and R39 are replaced by R202 to R208 when step 2 is built. W5 to W9 and W20 then go with them, with an
  entry under Exceptions in [../../CONSTRAINTS.md](../../CONSTRAINTS.md).

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R202 to R208).
