# ADR-077: `groundwork` comes before `trace`: phases A, B and C now, phase D with its slices

## Status
Accepted. Adds one slice to the order of [ADR-048](ADR-048-inspect-after-readable-graph.md) and
[ADR-058](ADR-058-networks-next-zenoh-parked.md); no slice moves.

## Date
2026-11-25

## Context
Two design audits read `main` at `74e1ca8` on 2026-11-24 and changed nothing
([../research/groundwork.md](../research/groundwork.md)). Both find the pure rule modules sound. The debt sits in
the glue: `server.py`, `dds_observer.py`, `cli.py` and `scan.py` in Python, and `App.tsx`, `CardCanvas.tsx` and
`InspectPanel.tsx` in the page. Five server facts are copied into the page by hand, and no test checks that the
copies match.

`trace` adds five commands (`graph`, `path`, `watch`, `diff`, `wait`). They need "each changed snapshot, numbered"
outside the hub (item P1), one function per command (P10) and honest exit codes (P11). `timeline` and the plot
change the session, the layout scheduler and the decode pipeline, which only Playwright guards today (items W1, W6, W7).

The audits split the work into four phases:

| Phase | What | Audits' estimate |
|---|---|---|
| A | Mechanical moves, no behaviour change | about 4 days |
| B | Delete dead code | about 1 day |
| C | The foundation: one snapshot feed, one observer factory, the hub and the DDS observer split, the web stores | about 2.5 weeks |
| D | Items with no user yet: `GraphIndex`, the ring, replay, the sample queue | per slice |

The owner was asked on 2026-11-25, with three choices: A, B and C now and D later; A and B now and C later; skip
the slice.

Decided by: the owner, on 2026-11-25 (the builder's recommendation).

## Decision
- A new slice `groundwork` runs after `doctor` and before `trace`.
- It holds phases A, B and C of both audits. Phase D waits: each item lands inside the slice that first uses it.
- Python and web run in parallel. Each step is one commit, and every suite stays green after each step.
- A step that moves a file or a function edits the spec text that names it, in the same commit. A step that changes
  behaviour edits its spec first (AGENTS.md).

## Alternatives Considered
### A and B now, C with each slice
Rejected by the owner. Each C item already has two or more users, so its shape is known now. Inside `trace` it
would compete with the new commands for review time.

### Skip the slice
Rejected by the owner. `trace` would add a fourth copy of "watch, take the last raw graph, assemble" and five more
branches to the 80-line `if` chain of `cli.run`.

## Consequences
- `trace` starts about 3.5 weeks later, by the audits' estimate.
- Phase C touches the observer, the hub and the page session. The open owner checks H301, H304, H401 and H404 read
  those paths on live systems. A check run before phase C gives a baseline for a later regression.
- The observer split (P12) is safe only with the slow suite (`pixi run -e bench test-slow`). The fast suite imports
  three names from `dds_observer.py`.
- Cost if wrong: about 3.5 weeks spent on code that no user sees. Each step is one commit, so the slice can stop
  after any step.
- Binds [../../tasks/plan.md](../../tasks/plan.md) (the slice order) and [../../tasks/todo.md](../../tasks/todo.md).
