# ADR-020: One publisher and one subscriber give an edge; more give a dot; the shape rule is a placeholder the owner writes

## Status
Superseded by [ADR-043](ADR-043-port-cards.md) on 2026-11-21. The page still draws by this rule until `readable-graph`
step 2 is built.

## Date
2026-11-19

## Context
A topic links publishers to subscribers. Spike 2 left "a drawing for hub topics with many subscribers" open, and
[../../tasks/plan.md](../../tasks/plan.md) lists "hub drawing" as an `inspect` decision.

Decided by: owner.

## Decision
- One publisher and one subscriber give a labelled edge. More endpoints give a small dot, with one edge from each
  publisher to the dot and one edge from the dot to each subscriber.
- Topics stay first-class objects in the data model.
- The rule lives alone in `web/src/topicShape.ts`. `topicShape` returns `stub` when either count is 0, `edge` when both
  counts are 1, and `dot` otherwise (`skeleton` requirement R27, test W9). In `skeleton` and `clickable-graph` a stub
  is drawn as a dot with edges on one side only.
- This default is a placeholder. The owner writes the rule for no subscriber, two publishers and a 40-subscriber hub
  in `clickable-graph` check H4, and W9 then follows the owner's rule.

## Alternatives Considered
None recorded.

## Consequences
- Cost if wrong: test W9 changes with the rule.
- Only the owner edits `topicShape.ts`, in check H4.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
