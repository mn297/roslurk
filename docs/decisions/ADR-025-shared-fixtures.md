# ADR-025: Fixtures come from one Python generator and both sides test against them

## Status
Accepted

## Date
2026-11-19

## Context
The backend (Python) and the web code (TypeScript) both read the wire schema. Each side needs test snapshots, and
the two sides must agree on the schema.

Decided by: planner.

## Decision
One Python generator (`src/roslurk/scenario.py`, run by `pixi run goldens`) writes the generated fixtures in
`tests/fixtures/`: `snapshot_small.json`, `scenario_300.json` and `snapshot_300.json`. `scenario_small.json` is
hand-written input that the generator never rewrites. The committed files must equal the generator's output
(`skeleton` requirement R8, test F11). The web tests read the same files from `../tests/fixtures/` with `node:fs`.
A web test that needs another snapshot builds it as a literal or edits a copy of a fixture in TypeScript.

## Alternatives Considered
### A second generator in TypeScript
Rejected. One generator is one source of truth for the wire schema.

## Consequences
- Cost if wrong: the web tests depend on files under `tests/fixtures/`.
- Shared test helpers (`loadSnapshot`, `withLateNode`) live in `web/src/testFixtures.ts`, which ships in no build.
- Fixtures MUST NOT hold a real host name, user name or PID of this machine (`find-and-look` rule).
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
