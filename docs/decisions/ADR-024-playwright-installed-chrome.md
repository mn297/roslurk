# ADR-024: Browser tests use Playwright with the installed Chrome

## Status
Accepted

## Date
2026-11-19

## Context
The page's live drawing, interaction and layout times need tests in a real browser. Google Chrome 158 is installed at
`/usr/bin/google-chrome` (measured).

Decided by: planner.

## Decision
Browser tests (B ids) and in-browser measurements (C3, C4) use Playwright with `channel: 'chrome'`, the installed
Chrome. `playwright.config.ts` starts two servers from the repository root: port 8799 with `scenario_small.json` and
port 8798 with `scenario_300.json`. `pixi run e2e` runs `web-build` first.

## Alternatives Considered
### Drive the page by hand
Rejected. Contributors can run Playwright tests, and they need no browser download.

## Consequences
- Cost if wrong: one dev dependency.
- If Playwright cannot find Chrome, run `npx playwright install chromium` and remove `channel`.
- Measured at `skeleton` step 5: B1, B2 and C3 passed.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
