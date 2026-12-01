# ADR-059: The page's URL names the address; `serve` runs one observer per named address, one config per domain

## Status
Accepted. Amended by [ADR-067](ADR-067-idle-hub-gives-way.md): a hub that no page uses gives its domain
at once to a page that names another address; the start hub included.

## Date
2026-11-22

## Context
Until `networks`, `serve` watches one address, fixed by `--on` at the start, and the page sends nothing that names
a system. The systems list must let the page pick a system and switch to another.

Spike 5 (2026-11-22, [../research/spikes.md](../research/spikes.md)) measured how Cyclone holds configs:

- One process holds one config per domain ID at a time. A second `Domain(80, ...)` with another config raised
  `DDS_RETCODE_PRECONDITION_NOT_MET`.
- Once the first `Domain` and its participant are deleted, the same domain takes a new config in the same process.
- Two domains with two configs live side by side in one process.

An observer's config follows its address's interfaces (`interface_config`, [ADR-013](ADR-013-loopback-systems.md)).
So `dds:0:eno1` and `dds:0:lo` cannot both be open in one process.

The options the owner saw:

| Option | Two tabs on two systems | Two systems on one domain at once | Work |
|---|---|---|---|
| The URL names the address; one observer per named address | yes | no: the second page waits | medium |
| One system per `serve`; a pick switches every tab | no | no | small |
| One child process per address | yes | yes | large: taps, rates and samples cross a process boundary |

Decided by: the owner, on 2026-11-22, with the builder's recommendation.

## Decision
- The page names its address in its URL: `/?on=dds:77:lo`. It opens `/ws?on=dds:77:lo`.
- `serve` holds one hub per address. A hub is one observer, its snapshot and its open sockets. The first socket that
  names an address starts its hub. A hub stops its observer 10 s after its last socket closes, so a reload does not
  restart discovery.
- `serve --on X` starts the hub of X at once and keeps it for the whole run.
- While a hub holds domain D with one address, a page that names another address on domain D gets a `refused`
  message with the reason `busy` and the address that holds the domain. It retries every 2 s.
- The rate caps of [ADR-055](ADR-055-rate-budget.md) hold for the whole `serve`: each hub admits taps inside the caps
  minus what the other hubs use.
- `serve` runs a scan for the page in a child process, `roslurk scan --json`, so the scan's probes never meet a hub's
  config in the same process.

## Alternatives Considered
### One system per `serve`; a pick switches every tab
Rejected by the owner. Two tabs could not show two systems, and a pick in one tab would change another.

### One child process per address
Rejected by the owner for this slice: the taps of `inspect` live on the observer, and moving them behind a process
boundary is a large change. It stays the way to lift the one-config-per-domain limit later.

## Consequences
- Cost if wrong: two systems on one domain on two networks cannot be open at the same time. The second page waits
  until the first page closes and its hub stops, about 10 s after.
- `/ws` with no `on` still reaches the start hub, so a page of `inspect` and every older test work unchanged.
- The page sends no new message on `/ws`: the address travels in the URL of the socket.
  [ADR-056](ADR-056-page-names-topics-on-ws.md) stays as it is.
- The scan inside `serve` takes `--seconds` of wall time per request and starts one child process each time.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md), [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md)
  and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
