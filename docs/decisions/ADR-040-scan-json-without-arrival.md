# ADR-040: The scan JSON has no arrival interface and no time per participant

## Status
Accepted

## Date
2026-11-20

## Context
The listener knows, for each sighting, the interface the packet arrived on (`IP_PKTINFO`, measured 2026-11-20) and the
time since the scan started. A tranche in the scan JSON lists its participants as `Participant` objects, the type of
the snapshot.

Decided by: planner.

## Decision
The scan message carries no arrival interface and no time per participant:

```ts
type ScanMessage = {
  type: "scan"
  schema: 1
  seconds: number
  interfaces: string[]; skipped: string[]; probed: number[]
  tranches: { address: string; domain: number; interfaces: string[]; found_by: string[]; participants: Participant[] }[]
  not_checked: string[]
}
```

The arrival interface and time show only in the progress line on standard error, once per domain at its first
multicast sighting: `roslurk: heard dds:DOMAIN on INTERFACE after S s`.

## Alternatives Considered
### Both in every participant
Rejected. `Participant` is the snapshot's type and stays unchanged ([ADR-007](ADR-007-wire-schema-boundary.md)).

## Consequences
- Cost if wrong: a user cannot see from the JSON which interface heard which process.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
