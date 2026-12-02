# ADR-058: `networks` comes right after `inspect`; `networks-and-zenoh` splits, and Zenoh is parked

## Status
Accepted. Amends the order of [ADR-048](ADR-048-inspect-after-readable-graph.md). Superseded in part by [ADR-143](ADR-143-zenoh-leaves-the-parked-list.md):
`zenoh` leaves the Parked list as slice 15; the scope written here stays.

## Date
2026-11-22

## Context
Until 2026-11-22 the slices after `inspect` ran: `doctor`, `trace`, `networks-and-zenoh`, `timeline`, `release`
([ADR-048](ADR-048-inspect-after-readable-graph.md)).

The owner's words on 2026-11-22: "reorder network and zenoh to be next. Get the spec and get ready for a fresh agent
to build all network stuff, then can park zenoh stuff later."

`networks-and-zenoh` held two kinds of work:

- **Networks** (DDS only): the browser's systems list, which lists what `roslurk scan` lists; interface picks and the
  copyable `CYCLONEDDS_URI` line; how a pick reaches the backend; two systems that share a domain ID on two networks;
  an answer for Fast DDS Discovery Server; the default port.
- **Zenoh**: Zenoh rows in the scan, `zenoh:` addresses, a Zenoh observer that reads the rmw_zenoh liveliness tokens,
  Zenoh graphs in the page, and one service object that both observers fill.

The networks part needs nothing from `doctor` or `trace`. It builds on `scan` (`find-and-look`) and on the server of
`inspect`. The Zenoh part needs a new observer and a new dependency, and spike 1 tested it with one local router only.

Decided by: the owner (the order and the split), on 2026-11-22.

## Decision
- `networks-and-zenoh` splits into `networks` and `zenoh`.
- The slices after `inspect` run in this order: `networks`, `doctor`, `trace`, `timeline`, `release`.
- `zenoh` goes to the Parked list of [../../tasks/plan.md](../../tasks/plan.md). It keeps its scope as written above.
- The Fast DDS Discovery Server answer stays in `networks`: it is DDS, and the scan's socket table already sees it
  (spike 5, [../research/spikes.md](../research/spikes.md)).

## Alternatives Considered
### Keep one slice `networks-and-zenoh`, next
Rejected by the owner's words: Zenoh is parked.

### `zenoh` as a dated slice after `release`
Rejected. The Parked list holds work with no date; the owner gave none.

## Consequences
- `doctor`, the CLI's strongest reason to install ([ADR-003](ADR-003-first-cli-slice.md)), waits one more slice.
- Four browser and server slices now run in a row: `clickable-graph`, `readable-graph`, `inspect`, `networks`.
- The wish "observability across all modality of dds, zenoh, cyclone, fast dds" stays open for Zenoh until someone
  promotes `zenoh` from the Parked list.
- `zenoh:73` keeps its error, `zenoh is not supported yet` (R101).
- Binds [../../tasks/plan.md](../../tasks/plan.md), [../../START-HERE.md](../../START-HERE.md) and the Out of Scope
  lists of the specs.
