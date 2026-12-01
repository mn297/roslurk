# ADR-060: `serve` with no `--on` opens the systems list; the shell's address is one row of it

## Status
Accepted. Amends [ADR-027](ADR-027-no-saved-context.md) for `serve` only. Amended by
[ADR-064](ADR-064-systems-list-left-panel.md): the list is a left panel, and `Systems` opens and closes it. Amended by
[ADR-066](ADR-066-open-on-the-shell-address.md): a fresh page opens the shell's address beside the list.

## Date
2026-11-22

## Context
[ADR-027](ADR-027-no-saved-context.md) says: with no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`.
For `serve` that meant: the page opens the graph of the shell's domain, often domain 0, whether or not a system runs
there.

The `networks` slice adds a systems list to the page: the rows of `roslurk scan`, then one graph at a time. The owner's
wish list asks to "see/know which domain and modality has things going on and choose that".

Decided by: the owner, on 2026-11-22, with the builder's recommendation.

## Decision
- `roslurk serve` with no `--on` and the `dds` source opens the page on the systems list, and the page starts a scan.
- The shell's own address is always one row of the list, marked `this shell`. It is the address that `roslurk dump`
  with no `--on` watches: `dds:<ROS_DOMAIN_ID>`, with the config that `CYCLONEDDS_URI` and
  `ROS_AUTOMATIC_DISCOVERY_RANGE` give.
- `roslurk serve --on X` opens the graph of X, as before. The page's header gets a `Systems` link to the list.
- `serve --source fake:PATH` opens the fake graph, as before.
- Every other command keeps ADR-027 as it is.

## Alternatives Considered
### Keep following the shell
Rejected by the owner. The page would open on a graph that may be empty, and the list would be one click away.

## Consequences
- Cost if wrong: a user who relied on `serve` with no `--on` to open domain 0 at once now clicks one row.
- The README and SPEC-cli's `serve` section change with this slice.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
