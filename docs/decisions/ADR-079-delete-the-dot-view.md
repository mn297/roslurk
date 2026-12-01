# ADR-079: Delete the dot view and its tests; the flow-column layout takes its own input

## Status
Accepted. Follows [ADR-043](ADR-043-port-cards.md), which replaced the dot view with port cards.

## Date
2026-11-25

## Context
The page draws port cards since `readable-graph` step 2 ([ADR-043](ADR-043-port-cards.md)). The dot view stayed
as tested code: `buildView`, `allGroupIds`, `topicShape.ts`, `layoutKey`, `matchTopics` and the dot half of
`uiState.ts` (`expandedSet`, `focusSet`, `selectionText`, `spreadLabels`). That is about 330 lines with no
production caller, and about 250 lines of tests (item W5 of
[../research/groundwork/audit-web.md](../research/groundwork/audit-web.md)). `uiState.ts:4-6` says so itself.

Two live paths still lean on it. `layoutView`, the flow-column layout for large views, takes the dot view's type,
and `cardLayout.ts:221-231` builds a made-up dot view to call it. The layout-stability tests W13 to W15 take a dot
view as their input. W14 is the test that the CONSTRAINTS.md "Measured" table cites (3.0%).

The owner was asked on 2026-11-25, with two choices: delete it; keep it.

Decided by: the owner, on 2026-11-25 (the builder's recommendation).

## Decision
- `layoutView` takes its own input: nodes with `id`, `parent`, `width`, `height`, `container`, and edges with `id`,
  `source`, `target`. The lane code that only a dot ever ran goes.
- The live helpers of `view.ts` move: the name rules to `names.ts`, `OrderRegistry` to `order.ts`.
- W13 to W15 take a card view as their input and keep their ids.
- The dot view, `topicShape.ts`, `matchTopics` and `layoutKey` are deleted, with the tests that test only them.
  Tests of live code stay: W1 (`isSnapshot`) and W21 (`sourceLabel`, `visibleCounts`).
- The order is three commits: the moves, then the CONSTRAINTS.md Exceptions rows alone, then the deletion. The
  Exceptions commit names each deleted test after reading it.

## Alternatives Considered
### Keep it
Rejected by the owner. A new reader meets `view.ts` and `uiState.ts` first and learns a page that no longer
exists. The made-up dot view in `cardLayout.ts` hides what the flow-column layout needs.

## Consequences
- W14 measures the same rule on a new input. Its number is measured again and the "Today" cell of the "Measured"
  table changes, in the CONSTRAINTS.md commit. The 10% threshold stays.
- C204 already measures the rule on cards (2.7%). It stays as it is.
- Cost if wrong: the dot view returns from git history. No spec requirement needs it: R26, R27 and R39 are
  superseded already.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (the file table) and
  [../../CONSTRAINTS.md](../../CONSTRAINTS.md) (Exceptions).
