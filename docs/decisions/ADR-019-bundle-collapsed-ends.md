# ADR-019: A topic with any collapsed end is bundled for all its pairs

## Status
Accepted

## Date
2026-11-19

## Context
A collapsed group is drawn as one box. A topic can have ends inside a collapsed group and ends outside it. The view
must decide how to draw it.

Spike 2 (2026-11-19): dots between 6 collapsed boxes gave 352 edges; bundles gave 30.

Decided by: planner, after a builder check.

## Decision
The visible end of an endpoint (its `rep`) is its node box or process box, or the outermost collapsed group that
contains the node. If any rep of a topic is a collapsed group, the topic name joins the bundle edge from `p` to `s`
for each publisher rep `p` and subscriber rep `s` with `p ≠ s`. An action does the same when a rep is a collapsed
group. A bundle edge's label is the count of its names (`skeleton` requirement R26, test W8).

## Alternatives Considered
### Dots that link to collapsed groups
Rejected. Spike 2 measured 352 edges against 30 with bundles.

## Consequences
- Cost if wrong: a mixed view shows a counted line between two nodes when a third end is collapsed. The build added a
  test for that case (`skeleton` step 4).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
