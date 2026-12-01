# ADR-005: Docs follow the spec-driven layout: `spec/`, `tasks/`, `docs/decisions/`, `docs/research/`, `CONSTRAINTS.md`

## Status
Accepted.

## Date
2026-11-21

## Context
The planning docs had grown into a few long files that mixed specs, plans, build logs and decisions. The owner could
not tell where to start reading or which slice came next.

On 2026-11-21 the owner installed the `agent-skills` plugin by Addy Osmani (version 0.6.17). Its skills
`spec-driven-development`, `planning-and-task-breakdown`, `documentation-and-adrs` and
`constraint-driven-development` define one layout for specs, tasks, decisions and the quality bar.

Decided by: owner.

## Decision
Every planning doc follows the layout of the `agent-skills` plugin:

- [../../START-HERE.md](../../START-HERE.md) is the entry point: where the project is and what to read in what order.
- `spec/capability-map.md` plus one spec per module (`spec/SPEC-<module>.md`).
- `tasks/plan.md` holds the slices in build order. `tasks/todo.md` holds the next tasks.
- `docs/decisions/ADR-*.md` holds one decision per file, with an index in `docs/decisions/README.md`.
- `docs/research/` holds spike results, research facts and the CLI use-case study.
- `CONSTRAINTS.md` holds the quality bar.

Work is cut into slices with stable names (`skeleton`, `find-and-look`, `clickable-graph`, ...). A name never
changes. The order lives only in `tasks/plan.md`, so a change of order edits one list.

Process rules:

- The loop: grill, spike, spec, a fresh session builds test-first, review, owner demo.
- Each spec's Success Criteria cover the current slice. `tasks/plan.md` holds the next slices. Each spec's
  "Out of Scope (Deferred)" section holds what comes later.
- Parallel work starts only after `clickable-graph` fixes the wire schema.
- Tools: the installed skills only. No new framework or tracker until the repo is public. The `agent-skills` plugin
  is an installed skill set, so it fits this rule.

## Alternatives Considered
### One dated spec per slice
Rejected. A module's rules then spread over several files. One spec per module keeps each rule in one place.

### Keep the replaced docs in an archive folder
Rejected by the owner. Git history is the only archive.

## Consequences
- Test ids (F, S, W, B, C, H) never change, because test function names cite them. Requirement ids R1 to R45 belong
  to `skeleton` and `clickable-graph`; R101 to R136 belong to `find-and-look`.
- A fact that is in no file is lost. Every measured number, hedge, requirement and test definition lives in exactly
  one file.
- Binds [../../spec/capability-map.md](../../spec/capability-map.md), every `spec/SPEC-*.md`,
  [../../tasks/plan.md](../../tasks/plan.md) and [../../CONSTRAINTS.md](../../CONSTRAINTS.md).
