# ADR-074: The snapshot reads no more QoS policies for now; deadline, liveliness and ownership are parked

## Status
Accepted

## Date
2026-11-23

## Context
Schema 1 holds two QoS policies per endpoint: reliability and durability
([../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md)). Spike 6 ([../research/spikes.md](../research/spikes.md))
showed three more faults that block a pair on all four vendor mixes: a deadline offered longer than the reader asks
(100 ms to 50 ms), liveliness `automatic` to a reader that asks `manual_by_topic`, and a lease of 10 s to a reader
that asks 1 s. ROS logs `incompatible QoS` with `DEADLINE` or `LIVELINESS` on such a reader. Both vendors announce
these policies in discovery, and Cyclone's builtin readers hand them to roslurk. But none of z1's 157 endpoints set a
deadline, liveliness or ownership that is not the default (2026-11-23), and none of the 159 endpoints of the
2026-11-19 dump of the same stack did.

Adding fields to `Endpoint` changes the wire schema, which [ADR-007](ADR-007-wire-schema-boundary.md) makes the
boundary of every reader: SPEC-snapshot, every fixture, F22, `from_wire` and the web types change with it.

The owner was asked on 2026-11-23, with three choices: not now; add them to the snapshot now; read them for `doctor`
only, off the wire.

Decided by: the owner, on 2026-11-23 ("Not now; park it", the builder's recommendation).

## Decision
- The snapshot keeps reliability and durability only. `doctor` checks those two policies.
- Deadline, liveliness kind and lease, and ownership go on the Parked list of
  [../../tasks/plan.md](../../tasks/plan.md), with spike 6's facts.

## Alternatives Considered
### Add them to the snapshot now
Rejected by the owner: a schema change for findings that no live system showed.

### Read them for `doctor` only, off the wire
Rejected by the owner: `doctor --on` would see them and `doctor --from` and the page would not, so one system would
give two answers.

## Consequences
- Cost if wrong: a deadline or liveliness fault gets no `doctor` finding. ROS still logs its warning on both sides of
  such a pair.
- Promote the parked item when a live system shows a non-default deadline, liveliness or ownership.
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md).
