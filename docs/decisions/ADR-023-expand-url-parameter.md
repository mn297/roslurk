# ADR-023: URL parameter `expand=all` or `expand=none` overrides the start rule

## Status
Accepted. Amended by [ADR-046](ADR-046-open-with-the-url-settings.md): `expand` becomes another name for `view`.

## Date
2026-11-19

## Context
The page starts collapsed when the first snapshot has more than 30 nodes ([ADR-018](ADR-018-readability-in-first-browser-slices.md)).
The expanded 300-node measurement (test C3) and the owner's checks need a way to open everything.

Decided by: planner, after a builder check.

## Decision
The page reads the URL parameter `expand`. `expand=all` and `expand=none` override the start rule (`clickable-graph`
requirement R36, test W18). From `clickable-graph` step 1 on, test C3 opens the page with `?expand=all`.

## Alternatives Considered
### No override
Rejected. The expanded measurement and the owner's checks need it.

## Consequences
- Cost if wrong: one small code path.
- Status: `skeleton` step 5 expands everything and ignores the parameter. `clickable-graph` step 1 adds the override;
  it waits behind `find-and-look` and the W14 ruling.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
