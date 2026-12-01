# ADR-029: All program text is ASCII

## Status
Accepted. Its sentence on names is superseded by [ADR-107](ADR-107-names-print-escaped.md), proposed: names from the
watched system print escaped.

## Date
2026-11-20

## Context
The CLI use-case sketches used `·` and box-drawing arrows (`──▶`).

Decided by: planner.

## Decision
All program text is ASCII: `->`, no box characters. Names that come from the watched system are printed as they are.
Test F114 checks that every character of the `ls` output is ASCII.

## Alternatives Considered
### `→` and `·`
Rejected. Output must survive a pipe in the C locale.

## Consequences
- Cost if wrong: a plainer look.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
