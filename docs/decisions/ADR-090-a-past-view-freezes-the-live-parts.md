# ADR-090: While the page shows a past graph, its live parts stop

## Status
Accepted

## Date
2026-11-29

## Context
With the scrubber the page shows a graph of some seconds or minutes ago. The page also has live parts: the rates on
the rows, the live message of a selected topic, the doctor findings and the `silent` check, which reads rates
([ADR-075](ADR-075-silent-check-in-the-page-only.md)). The server keeps past snapshots
([ADR-088](ADR-088-history-lives-in-serve-as-packed-snapshots.md)). It keeps no past messages and no past rates.

The owner was asked on 2026-11-29 about the behaviour only, with three choices: freeze the live parts; live data on
the old graph; the past graph beside the live one.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
While the page shows a past graph:

- The graph, the facts in the panel and the doctor findings are those of the past snapshot. The server runs the
  checks on that snapshot. The `silent` check does not run.
- Rates and live messages do not show. One line says `not live:` and the time. The page names no topic to the
  server, so `serve` closes the page's taps.
- One click, or Esc, returns to the live graph.
- A new change joins the timeline, and the view stays where it is.
- The URL holds the time as `at=`. A reload shows the same past graph, as long as the history still holds it;
  otherwise the page shows the live graph and drops the key.
- A selected name stays selected when the past graph holds it. When it does not, the panel says so.

Each look choice is a page setting that the owner ticks on live data in an owner check: where the timeline sits,
whether the canvas gets a tint, what the `not live` line looks like.

## Alternatives Considered
### Live data on the old graph
Rejected by the owner. One picture would mix two times: a dead node's topic reads `silent` on a graph where the node
looks alive.

### The past graph beside the live one
Rejected by the owner. Two 300-node canvases share one window, and it is the largest build of the three.

## Consequences
- Cost if wrong: the user cannot watch a topic's rate now while reading the wiring of then. Two browser windows do
  that.
- `at` is a new URL key. The page keeps keys it does not know
  ([ADR-080](ADR-080-page-keeps-unknown-names.md)), so an older page leaves it in place.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R815 to R819).
