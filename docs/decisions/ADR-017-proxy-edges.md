# ADR-017: ELK gets proxy edges between groups

## Status
Superseded by [ADR-042](ADR-042-flow-columns.md) on 2026-11-21. The proxy rule measured 52% in W14 and the fallback
12% (limit 10%); the flow-column rule of ADR-042 measured 3.0%.

## Date
2026-11-19

## Context
With per-group layout ([ADR-016](ADR-016-per-group-layout.md)), ELK does not see an edge whose ends sit in different
containers. Without such edges, ELK places groups and root dots with no regard to the data flow.

Decided by: planner, after a builder check.

## Decision
For each edge whose ends sit in different containers, `layoutView` gives ELK one proxy edge between the two children
of the shared container that hold the ends, once per ordered pair. A proxy edge goes to ELK only and is never drawn.

The spec named a fallback, because the proxy rule was not measured: give each edge to the `edges` list of the deepest
group that contains both ends, with no proxy edges. This is the input that spike 2 measured.

## Alternatives Considered
### Give ELK only the edges inside one group
Rejected at first: per-group layout then places groups and root dots with no regard to the data flow. It is the
spec's fallback, and `layout.ts` holds it today (see Consequences).

## Consequences
Cost if wrong, as the spec stated it: stability with proxy edges is not measured; test W14 guards it, and `skeleton`
step 5 names the fallback.

What the build measured. Test W14 adds `/perception/unit0/node_new` to the fully expanded 300-node view and counts
node boxes that moved more than 180 px. Both edge rules miss the 10% bound (`skeleton` requirement R31):

| Edge input to ELK | Moved | Result |
|---|---|---|
| Proxy edges between the children of the shared container (this ADR) | 156 of 300, 52.0% | fail |
| Spec fallback: each edge in the deepest container that holds both ends, no proxies (spike 2 input) | 36 of 300, 12.0% | fail |

The bound was not changed. `layout.ts` now holds the fallback rule.

Diagnostic, not a gate: the same add was repeated in each of the 25 namespaces (script kept outside the repo).

| Rule | Median moved | Min | Max | Namespaces under 10% |
|---|---|---|---|---|
| Deepest container | 3.3% | 0.0% | 100.0% | 20 of 25 |
| Proxy edges | 32.0% | 1.0% | 100.0% | 10 of 25 |

- Every miss over 10% moves whole top-level groups as rigid blocks (48 or 60 nodes at a time). When one group grows,
  the root-level layout shifts or reorders its neighbours. Within a group, movement stays small.
- `/perception/unit0`, the first namespace, is one of the five misses; `/perception/unit1` gives 8.0%. Picking a
  passing namespace would game the test, so W14 keeps `/perception/unit0`.
- Seen on the `skeleton` step 5 page: with the fallback rule the top-level groups stack in one column with no regard to
  data flow, so the `/camera/driver` to `/perception/detector` edge crosses the `demo` group. Any fix for W14 should
  also order the top level by data flow.

The owner's ruling: option 3 of three. `skeleton` step 5 is finished with W14 recorded as a known failure. W14 runs as
`test.fails`, so the suite stays green and flags W14 the day it passes; it still prints its percentage. It goes back to
`test()` once the layout rule is settled. The rule must be settled before `clickable-graph` step 1.

The two options still open for that ruling:

1. Change the stability target: for example, measure moves relative to each node's top-level group, or bound the
   median over all namespaces. This changes R31 and the 10% threshold in [../../CONSTRAINTS.md](../../CONSTRAINTS.md).
2. Keep R31 and make the root level stable, for example a fixed root arrangement that grows away from its neighbours.
   This is new design work, and it is unmeasured.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
