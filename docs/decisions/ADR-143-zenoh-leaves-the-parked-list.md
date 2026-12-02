# ADR-143: `zenoh` leaves the Parked list: roslurk reads an rmw_zenoh system as it is

## Status
Accepted. Supersedes in part [ADR-058](ADR-058-networks-next-zenoh-parked.md): its parking of `zenoh`. The scope that
ADR-058 wrote down for `zenoh` stays the scope.

## Date
2026-12-01

## Context
ADR-058 split `networks-and-zenoh` on 2026-11-22 and put `zenoh` on the Parked list of
[../../tasks/plan.md](../../tasks/plan.md). Its scope: Zenoh rows in the scan, `zenoh:` addresses, a Zenoh observer
that reads the rmw_zenoh liveliness tokens, Zenoh graphs in the page, and one service object that both observers
fill. Since then `zenoh:73` exits 2 with `zenoh is not supported yet` (R101 of
[../../spec/SPEC-scan.md](../../spec/SPEC-scan.md)).

The owner's stack in `bev_ws` runs on `rmw_zenoh_cpp` 0.2.13 (ROS 2 Jazzy, in Docker with `network_mode: host`), on
domain 80, with one router `rmw_zenohd` on `tcp/[::]:7447`. Each process is a peer that connects to
`tcp/localhost:7447`. roslurk shows none of it. The only way round was to switch the whole stack to Fast DDS.

The owner's words on 2026-12-01: "orchestrate full zenoh support for roslurk ... in bev_ws".

Measured the same day on a bench (`rmw_zenoh_cpp` 0.2.11 on Zenoh 1.9.0, `eclipse-zenoh` 1.10.2, one host) and on
the owner's live stack (router Zenoh 1.10.1): a plain `eclipse-zenoh` client session reads every liveliness token of a
domain within 1 s, a plain subscriber gets the same CDR bytes as on DDS, and the router's admin space names the socket
of each attached process. The facts and the rulings that follow from them are
[ADR-144](ADR-144-zenoh-address-names-one-router.md) to
[ADR-154](ADR-154-eclipse-zenoh-is-a-dependency.md).

Decided by: the owner, on 2026-12-01.

## Decision
- `zenoh` leaves the Parked list and becomes slice 15 of [../../tasks/plan.md](../../tasks/plan.md), after
  `early-rows`.
- Its scope is the scope of ADR-058. The slice is done when roslurk reads the owner's `bev_ws` stack as it runs: no
  change to the stack, its router or its RMW.

## Alternatives Considered
### Keep `zenoh` parked; the owner runs the stack on Fast DDS
Rejected by the owner's words. The stack's own choice of RMW is not roslurk's to change.

### A bridge (`zenoh-bridge-ros2dds`) that shows the Zenoh graph as DDS
Rejected. It joins the watched system as a new process, which ADR-001 forbids, and it needs a second install.

## Consequences
- The wish "observability across all modality of dds, zenoh, cyclone, fast dds" gets its Zenoh half.
- `zenoh:73` no longer exits 2 for being Zenoh. F102 and F107 change their expectation; no test is deleted.
- roslurk gains one dependency, `eclipse-zenoh` ([ADR-154](ADR-154-eclipse-zenoh-is-a-dependency.md)).
- The rulings ADR-144 to ADR-154 are the builder's, open for the owner. CONSTRAINTS.md gains a Zenoh floor
  ([ADR-148](ADR-148-constraints-a-zenoh-floor.md)).
- Binds [../../tasks/plan.md](../../tasks/plan.md), [../../START-HERE.md](../../START-HERE.md) and the Out of Scope
  lists of the specs.
