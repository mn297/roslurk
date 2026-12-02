# ADR-151: `serve` opens a Zenoh address as any other; two Zenoh hubs never clash; the page needs a label and nothing else

## Status
Proposed: a builder's ruling, open for the owner. Extends [ADR-059](ADR-059-address-in-the-url.md): the exclusive key
of a Zenoh address.

## Date
2026-12-01

## Context
`serve` runs one hub per address a page names: one observer and its sockets. Two addresses with one
`sources.exclusive_key` cannot both be open; for DDS the key is the domain, since Cyclone holds one config per domain in
a process (ADR-059). The page reads the snapshot's `source` for its label (`dds:77`), the scan message for its systems
list, and writes `on=ADDR` into its URL.

A Zenoh session holds no per-domain state in the process: two sessions to one router, or to two routers, run side by
side.

## Decision
- `sources.open_observer` builds `ZenohObserver` for a `zenoh` address, and imports `roslurk.zenoh_observer` only
  then. `sources.exclusive_key` of a `zenoh` address is its full text, so two Zenoh hubs never clash, and a Zenoh
  hub never clashes with a DDS hub of the same domain number.
- The page: `source.transport` may be `zenoh`; the label reads `zenoh:80`. A Zenoh row of the systems list opens by
  its own address. The address form stays DDS only: it offers no interface pick for Zenoh. The header picker takes a
  typed `zenoh:80:HOST`. The vendor reads `Zenoh` from the snapshot.
- Everything else, the cards, the panel, messages, rates, the timeline and the doctor list, works on a Zenoh
  snapshot with no special case.

## Alternatives Considered
### Key a Zenoh hub by its router
Rejected. Nothing in a process forbids two sessions to one router; the key exists for Cyclone's limit only.

### A transport choice in the address form
Rejected for this slice. A Zenoh address has no interfaces to check, and the row and the picker already open it.

## Consequences
- A page may show `zenoh:80` while another shows `dds:80`; each hub has its own observer.
- Cost if wrong: one branch in `exclusive_key`, one in the page's label.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1121 to R1124) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1109).
