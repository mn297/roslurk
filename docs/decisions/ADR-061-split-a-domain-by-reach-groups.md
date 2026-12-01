# ADR-061: `scan` splits a domain into one row per reach group

## Status
Accepted. Amends [ADR-035](ADR-035-tranche.md): one row per domain becomes one row per reach group. Replaces the
address rule of R133 ([../../spec/SPEC-scan.md](../../spec/SPEC-scan.md)) with R401.
Amended by [ADR-122](ADR-122-quick-look-at-the-shells-domain.md) (proposed): a probe sighting on an interface other
than `lo` counts as reach on that interface.

## Date
2026-11-22

## Context
[ADR-035](ADR-035-tranche.md) prints one row per domain. Its cost if wrong: "two systems that share a domain ID on two
networks show as one row. One participant bound to both networks would also merge them into one graph." The example
is a robot's domain 0 on its NIC and a sim's domain 0 on `lo`. ADR-035 left the fix to this slice.

What the scan knows of each participant: the interfaces where it heard its multicast announcement, and whether the
`lo` probe read it ([ADR-036](ADR-036-scan-probes-local-domains.md)). A local participant may answer the probe on
`lo` even when it is bound to a NIC: the owner's `foxglove_bridge` on domain 0 shows as `found by multicast, probe`.
So the probe tells "this process is local", not "this process talks on `lo`".

Decided by: the owner, on 2026-11-22, with the builder's recommendation.

## Decision
- A participant's reach is the set of interfaces of its multicast sightings. A participant with no multicast sighting,
  found by the probe only, has the reach `{lo}`.
- Two participants of one domain share a reach group when their reaches share an interface, and so on, transitively.
- `scan` prints one row per reach group. Each row's address follows the old rules inside its group: the fewest
  interfaces that reach every participant heard by multicast ([ADR-037](ADR-037-row-address-fewest-interfaces.md)),
  plus `lo` when one participant of the group was found by the probe only.
- Rows sort by domain, then by address text.

## Alternatives Considered
### One row per domain, with a note that lists each group's address
Rejected by the owner. The row would still open the merged graph by default.

### Count a probe sighting as reach on `lo`
Rejected. Every local process answers the probe, so a local NIC process would join the `lo` group, and the robot and
the sim of the example would merge again.

## Consequences
- Cost if wrong: default and localhost-only processes on one domain on one machine may split into two rows that are
  really one system. Each row then opens part of the graph. The user can still type the merged address, for example
  `--on 0:eno1,lo`.
- The case of F141 changes: on domain 71, A heard on `eno1` and B found by the probe only gave `dds:71:eno1,lo`; it
  now gives `dds:71:eno1` and `dds:71:lo`. F141 is replaced by F402.
- Two rows can share a domain, and [ADR-059](ADR-059-address-in-the-url.md) lets only one of them be open at a time.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
