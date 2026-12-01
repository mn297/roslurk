# ADR-071: `doctor` findings show in the CLI first, then on the page; the checks live once, in Python

## Status
Accepted

## Date
2026-11-23

## Context
[ADR-002](ADR-002-cli-first.md) puts the CLI first: the browser is a second reader of the same snapshot. The CLI
use-case study sketches `roslurk doctor` and `roslurk doctor --fail-on error` for CI (U28). The owner works mostly in
the browser.

Two places could hold the checks: Python, beside `query.py`, or TypeScript in the page, which already holds the
snapshot. Both would mean two implementations to keep equal. `serve` already sends the page messages beside the
snapshot (`rates`, `definitions`, `sample`), so it can send findings the same way, and the snapshot stays as it is.

The owner was asked on 2026-11-23 where findings show and which comes first: both with the CLI step first; both with
the page step first; the CLI only; the page only.

Decided by: the owner, on 2026-11-23 ("Both, CLI step first", the builder's recommendation).

## Decision
- One pure Python module, `doctor.py`, holds every check that reads the snapshot.
- `roslurk doctor` prints the findings as text or as one `doctor` JSON message, and returns an exit code
  ([ADR-072](ADR-072-doctor-exit-codes.md)). It is the first step that ships.
- In the next step `serve` sends the same `doctor` message to each page after each new snapshot. The page marks the
  rows and cards that a finding names, lists the findings and counts them in the status bar.
- Each look choice of the page is one setting kept in the URL ([ADR-044](ADR-044-settings-frames-and-views.md)), so
  the owner ticks each one on the live system at the owner check.
- The message's text for each finding is written in Python, so the terminal and the page use the same words.

## Alternatives Considered
### Both, the page step first
Rejected by the owner. It would need an ADR that amends ADR-002 for this slice, and CI use (U28) would wait a step.

### The CLI only in this slice
Rejected by the owner: findings would show only in a terminal.

### The page only
Rejected by the owner: no CI exit code, and it amends ADR-002.

## Consequences
- Cost if wrong: the page marks arrive one step after the command.
- `server.py` imports `doctor.py` and `text.py`. Neither loads `aiohttp`, `cyclonedds` or a ROS package.
- The `silent` check reads the page's own rates, so it is the one check written in TypeScript
  ([ADR-075](ADR-075-silent-check-in-the-page-only.md)).
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md), [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
