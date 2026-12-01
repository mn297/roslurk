# ADR-032: The summary also lists every node and topic while the graph has at most 12 visible nodes

## Status
Accepted

## Date
2026-11-20

## Context
Bare `roslurk` must fit one screen for 300 nodes, and must answer "did it work" for a hello-world system. The CLI
use-case study: "Scale changes the default, not the command. The same `roslurk` prints everything at T0 and a summary at
T4." It asked: "Is the default output of bare `roslurk` a summary, or the help text?"

Decided by: planner.

## Decision
Bare `roslurk` prints the summary. While the summary has at most 12 visible nodes and `--json` is absent, it then prints
one blank line and the `ls` listing of the visible selection. With `--all`, infrastructure counts as visible
(requirement R121, tests F122 to F124).

## Alternatives Considered
### Always the summary only
Rejected. One command should answer "did it work" for a hello-world system.

### A `--list` flag
Rejected for the same reason.

## Consequences
- Cost if wrong: one constant (12) to tune.
- Measured at `find-and-look` step 6: the summary of the 300-node fixture is 11 lines (limit 20).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
