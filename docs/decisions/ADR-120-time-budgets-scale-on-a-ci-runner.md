# ADR-120: The workflows multiply the fast tests' time budgets by 3; a plain run keeps them

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
Nine fast tests, C101, C501, C701 to C704, C801 and C802, each assert that one operation on the 300-node fixture
stays under a time budget. The specs took each budget from a measurement on the builder's machine.

The first CI run on GitHub, on 2026-11-30, failed on C802 alone: one hub flush took 50.7 ms against a budget of 50 ms.
The same test takes 28.7 to 32.0 ms on the builder's machine (three runs). The next two CI runs passed. A shared
runner is slower and its speed varies, so a budget that leaves 20 ms of room at the desk leaves none there.

`publish.yml` runs the same fast tests before the upload, so the same miss would stop a release.

Decided by: the builder, on the failed run.

## Decision
- The fixture `budget_scale` gives 1, or the number in the variable `ROSLURK_BUDGET_SCALE`. Each `test_cNNN` of the
  fast tests multiplies its budget by it.
- `ci.yml` and `publish.yml` set `ROSLURK_BUDGET_SCALE` to 3 for the fast tests.
- A plain `pixi run test` sets nothing, so on the builder's machine each budget stays the number its spec states.

## Alternatives Considered
### Leave the timing tests out of the workflow runs
A marker and `-m "not budget"`. Rejected: CONSTRAINTS.md allows no skipped test, and a change that makes an operation
ten times slower would then pass CI.

### Raise each budget in the spec
Rejected: the budgets are design limits. SPEC-web.md moves the pack and the diff to a thread when C802 passes 50 ms
on the reference machine; 150 ms there would hide that.

### Run each timing more often and assert on the fastest run
Less noise, but the runner's mean was already at the limit, so its fastest run is close to it too.

## Consequences
- On a runner, a time test fails only when the operation takes three times its budget: C802 at 150 ms. A slow-down
  below that shows on the builder's machine, not in CI.
- The factor 3 comes from one failed run, 1.7 times the desk's time. It is a guess with room, not a measurement of
  the runners' spread.
