# ADR-076: The product is named roslurk; the name roseye is retired with no alias

## Status
Accepted.

## Date
2026-11-23

## Context
The product was named `roseye` on 2026-11-19 (commit `633dd9b`). The GitHub repository is already
`mn297/roslurk`. The owner, on 2026-11-23: "do full produt rename to roslurk".

Before this ADR, the old name sat in 1512 places in 129 files: the command, the Python package
`src/roseye/`, the pixi workspace, the npm package `roseye-web`, the page title, about 60 CSS class names, the test
hook `window.__roseye`, the variable `ROSEYE_BENCH_DOMAIN`, the specs, the tasks and the ADRs.

Decided by: the owner (the name) and the builder (no alias; the ADR texts change too).

## Decision
- The product is `roslurk`. Every name that held `roseye` holds `roslurk`: the command `roslurk`, the package
  `src/roslurk/`, the pixi workspace and its editable install, the npm package `roslurk-web`, the page title, the CSS
  prefix `roslurk-`, `window.__roslurk`, `ROSLURK_BENCH_DOMAIN`, and every line roslurk prints.
- No alias. The command `roseye` and the variable `ROSEYE_BENCH_DOMAIN` stop working.
- Every doc says `roslurk`, the accepted ADRs included. An ADR's decision does not change; only the product name in
  its text does. The old name stays in git history and in this ADR.
- The repo folder on the owner's machine stays `rosgraph-best`.

## Alternatives Considered

### Keep `roseye` as a second console script
- Pros: old shell history and scripts keep working.
- Cons: two names for one command in `--help`, the README and bug reports.
- Rejected: the repo is private and the owner is the only user, so there is no one to migrate.

### Leave the accepted ADRs as they were
- Pros: each ADR reads exactly as the owner accepted it.
- Cons: the commands in them no longer run, and a search for the old name keeps hitting live docs.
- Rejected: the name is not part of any decision, and git history keeps the old text.

## Consequences
- The owner runs `pixi install` once; the old `roseye` script leaves the environment.
- A script or shell alias that calls `roseye` must call `roslurk`.
- Screenshots taken before 2026-11-23 show `roseye` in the page header. They are images and keep the old name.
