# ADR-150: The scan asks the router at `127.0.0.1:7447` for every domain at its start, and lists one row per domain

## Status
Proposed: a builder's ruling, open for the owner. Adds a source of rows to [ADR-036](ADR-036-scan-probes-local-domains.md)
and [ADR-121](ADR-121-the-scan-reports-partial-results.md); changes the scan's `not_checked` entry `Zenoh`.

## Date
2026-12-01

## Context
`roslurk scan` lists the systems in reach, one row per tranche, and the page's systems list reads the same scan
message ([../../spec/SPEC-scan.md](../../spec/SPEC-scan.md)). It hears DDS by multicast and probes local domains.
`not_checked` names `Zenoh` as a blind spot.

Measured 2026-12-01 on the bench: `liveliness().get("@ros2_lv/**")` through one client session names every token of
every domain behind the router. A client session opens in 44 ms; with no router it raises in under 10 ms with
`connect/timeout_ms=0`.

The owner's stack runs its router on `tcp/[::]:7447`, reachable on `127.0.0.1:7447`.

## Decision
- One shared function, `zenoh_observer.router_graphs(router, seconds)`, reads every domain of one router in one
  query and returns one raw graph per domain, with the process facts of
  [ADR-149](ADR-149-zenoh-processes-from-the-routers-admin-space.md).
- Unless `--passive`, `scan` calls it at its start, before the listener joins, so its rows are in the first partial
  result. The router is `127.0.0.1:7447`.
- One row per domain: address `zenoh:D`, one process per zid, found by `router`. The scan message's row keeps the
  keys `address`, `domain` and `interfaces` (empty for the default router). The schema stays 2: no key changes.
- No router: no row, no error, and the call ends well under a second.
- `not_checked` names `Zenoh routers on other hosts or ports` in place of `Zenoh`.
- `scan.py` imports `roslurk.zenoh_observer` only inside that call.
- Test seam: `ROSLURK_ZENOH_ROUTER=HOST:PORT` in the environment points the scan at another router, and the rows then
  carry `zenoh:D:HOST:PORT`. The slow tests set it to the bench router; the README does not name it.

## Alternatives Considered
### Scout for routers by multicast
Rejected. Out of scope (ADR-143's scope), and scouting sends packets a passive scan must not.

### A Zenoh row per router, the domains in its participants
Rejected. Every other command takes one domain; a row is what `--on` opens.

### Ask the router in `--passive` too
Rejected. `--passive` means "only listen" (R134); a query is a request.

### A hidden option `--router` in place of the environment seam
Rejected. Every slow test that starts `roslurk scan` or `serve`'s child scan would need it, and one missed test
would talk to port 7447. The slow tests' shell fixture sets the variable once for all.

## Consequences
- `roslurk scan` finds the owner's stack as `zenoh:80` in the first partial result.
- A Zenoh router on another host or port is not found; `not_checked` says so.
- The environment seam is a hidden interface: a user who sets it scans another router. Cost if wrong: one variable.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R1102, R1103) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1112).
