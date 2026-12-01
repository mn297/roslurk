# ADR-051: Styles B and C are parked; `readable-graph` closes on style A

## Status
Accepted. Amends [ADR-043](ADR-043-port-cards.md) ("B and C ... are built after A") and
[ADR-044](ADR-044-settings-frames-and-views.md) ("They are built last"): neither is built in `readable-graph`.

## Date
2026-11-22

## Context
`readable-graph` step 6 was styles B and C of ADR-043: a linked topic drawn as its own named pill (B), and one line
per node pair with the names on the line (C). Each is a second way to draw and lay out the graph, not a flag
(ADR-044). Step 6 had no spec.

Steps 1 to 5 are built. Style A, the port cards, already shows every topic name and, per node, its process, PID,
counts, types and QoS tags with no click: the checkpoint of `readable-graph`. On the live system of 2026-11-21, B drew
a canvas twice as wide as A (3924 × 736 px) and C repeated a topic once per reader (ADR-043).

The owner wants `inspect` next ([ADR-048](ADR-048-inspect-after-readable-graph.md)). Asked on 2026-11-22 whether to
build B and C first, park them, or drop them, the owner chose to park them.

Decided by: the owner, on the builder's proposal.

## Decision
- Styles B and C move to the plan's Parked list. `readable-graph` has no step 6.
- The setting `linked` keeps its three values. The settings panel keeps `pills` and `pairs` disabled and marked
  `(not built yet)`, so the URL and the panel still name every choice.
- `readable-graph` closes when the owner's look checks H201 and H202 pass. They do not block `inspect` code.

## Alternatives Considered
- **Build B and C before `inspect`.** About one step of work: two more layouts and drawings. Rejected by the owner.
- **Drop B and C.** The owner kept them as a later option.

## Consequences
- `inspect` starts after step 5, without a step of drawing work in between.
- Promoting B or C later means a new phase or step in the plan and a spec; the settings already reserve their values.

Binds [../../tasks/plan.md](../../tasks/plan.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
