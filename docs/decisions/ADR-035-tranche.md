# ADR-035: A tranche is one transport, one domain and one interface set; `scan` prints one row per domain with the vendor as a column

## Status
Accepted. Amended by [ADR-061](ADR-061-split-a-domain-by-reach-groups.md): one row per reach group, not per domain.

## Date
2026-11-20

## Context
The owner's words for the scan: "show active network tranches". A tranche is one slice of the network where ROS
processes can find each other. The decisions of 2026-11-19 described the browser's
entry screen as "a scan list of (domain ID, transport, interface) entries with counts. Then one graph at a time."

What makes two tranches differ (CLI use-case study, 2026-11-19):

| Part | Values | Splits systems apart? |
|---|---|---|
| Transport | `dds` or `zenoh` | Yes. A DDS node and an rmw_zenoh node never see each other |
| Domain ID | 0 to 232 | Yes |
| Interface | `lo`, `eno1`, `docker0`, ... | Yes, when a system binds to one interface only. The owner's b2 binds to `lo` |
| DDS vendor | Fast DDS, Cyclone DDS, RTI Connext | No. They share one discovery protocol. In spike 1 a Cyclone observer read a Fast DDS node. So the vendor is a column, not a row |
| Discovery mode | Multicast, localhost-only, Discovery Server | It changes how scan must look, not what the user joins |

Measured on 2026-11-20, one machine: one Fast DDS 2.14 talker was heard on `lo`, `eno1`, three docker bridges and
`tun0`, all within 0.7 s. A Cyclone listener was heard on `eno1` only, after 5.2 s.

Decided by: planner.

## Decision
- A tranche is one transport, one domain ID and one set of interfaces. Its address names it
  ([ADR-026](ADR-026-address-option.md)).
- The DDS vendor does not split systems. `scan` prints one row per domain, with the vendors as a column. The row's
  address names the fewest interfaces that reach every process ([ADR-037](ADR-037-row-address-fewest-interfaces.md)).
- The table columns are `TRANCHE` (the address), `PROCESSES`, `HOSTS`, `VENDORS` and `FOUND BY`. The last line is
  always `not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh`.

## Alternatives Considered
The `find-and-look` spec's reason for both: Fast DDS and Cyclone discover each other, and Fast DDS was heard on 6
interfaces at once.

### One row per vendor
Rejected, for the reason above.

### One row per interface
Rejected, for the reason above.

## Consequences
- Cost if wrong: two systems that share a domain ID on two networks show as one row. One participant bound to both
  networks would also merge them into one graph. Inferred, not tested.
- The `networks-and-zenoh` slice decides between one participant on every picked interface and one per interface,
  which would tell such systems apart. It also adds Zenoh rows and the browser's entry screen.
- Node and topic counts are not in the scan (out of scope for `find-and-look`). The passive scan cannot count them;
  roslurk must join the tranche for about 3 s.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
