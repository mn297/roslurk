# ADR-047: A container with more than 150 lines of its own gets flow columns, not ELK

## Status
Accepted. Amends [ADR-042](ADR-042-flow-columns.md) (which containers go to ELK) and
[ADR-045](ADR-045-one-pass-for-small-views.md) (the rule for a view of more than 150 lines). Amended by
[ADR-049](ADR-049-tile-layout.md): this rule is part of the value `flow` of the setting `layout`, the default.

## Date
2026-11-21

## Context
ADR-042 sends every container with no group child to one ELK layered run, and places a container with a group child
in data-flow columns without ELK. ADR-045 keeps that rule for a card view of more than 150 lines. In the dot view,
the root of the 300-node fixture always held namespace groups, so ELK only saw small leaf containers.

The card view changes that. With the default settings (`frameBy=process`), a frame forms only around two or more
nodes of one OS process. Every node of the 300-node fixture is its own process, so no frame forms, and the root holds
all 300 cards and every line. ADR-042 then sends the whole view to one ELK run.

Measured on 2026-11-21, elkjs 0.12.1 in Node, `snapshot_300.json`, the card view of `buildCards`:

| Settings | Elements | Lines | ADR-042 as written | Over 150 lines of its own: flow columns |
|---|---|---|---|---|
| default (`view=full`, `frameBy=process`) | 300 cards, 0 frames | 1338 | 30 264 ms; 30 432 ms | 5 ms |
| `view=condensed` (ADR-046's fallback) | 300 boxes | 1199 | 18 060 ms | 4 ms |
| `view=full&frameBy=namespace` | 300 cards, 31 frames | 1338 | 416 ms; 470 ms | 440 ms |
| `view=condensed&frameBy=namespace` | 6 boxes | 28 | 25 ms | not affected: one ELK pass (ADR-045) |

ADR-046 drops the 30-node start rule only if this view lays out in under 2000 ms in Chrome (C202). Both the default
and ADR-046's own fallback missed that by a factor of 9 to 15 in Node.

Decided by: the owner, on 2026-11-21, on the builder's numbers and recommendation.

## Decision
- In `layoutView`, a container of nodes goes to ELK only while it holds 150 lines of its own or fewer. A line is its
  own when the container is the deepest one that holds both its ends.
- A container of nodes with more than 150 lines of its own is placed in data-flow columns without ELK, by the same
  steps as a container of groups in ADR-042: flow ranks, bands, columns dealt by count, dots in lanes.
- Everything else of ADR-042 and ADR-045 stays: the bound of 150 lines for the one ELK pass of a card view, the
  padding, `ELK_OPTIONS`, and R31 with its 10% bound.

## Alternatives Considered
- **ADR-042 as written.** 30 s for the default view of 300 cards.
- **Keep R36's count and open large snapshots condensed (ADR-046's fallback).** 18 s: the condensed view of the
  fixture is 300 boxes at the root, so ELK gets the same graph.
- **Keep R36's count and open large snapshots with `view=condensed&frameBy=namespace`.** 25 ms on the fixture. It does
  not help a robot whose nodes all sit in the root namespace, such as the live system `dds:77` (all 24 nodes there):
  its large twin would still give one flat container. Not chosen.
- **Cheaper ELK options for a large container.** Not measured. A change to `ELK_OPTIONS` touches every small
  container too.
- **Wait for the tile layout with a router** (`readable-graph` step 5). Not built; step 2 would ship no large view.

## Consequences
- The default view of the 300-node fixture lays out in about 5 ms in Node. C202 measures it in Chrome.
- A large flat container gets no crossing minimisation. Its cards keep view order inside each column, so a long line
  may pass over a card. On this path a line already runs straight from row to row, with no routing (ADR-045).
- On the fixture all nodes feed each other in loops, so most cards may share one band, and view order decides their
  places. Not looked at yet: the screenshot of step 2 shows it.
- The dot view of `clickable-graph` is unchanged on the fixtures: no container there holds more than 150 lines of its
  own, so W13, W14 and W15 see the same layout.
- Not measured when this was decided: how many cards move when one node is added to the default 300-card view. C204
  measures W14's setup with cards, which uses namespace frames.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R30, R211, Q5, Q8).
