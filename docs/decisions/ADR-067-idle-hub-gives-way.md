# ADR-067: A hub that no page uses gives its domain at once to a page that names another address

## Status
Accepted. Amends [ADR-059](ADR-059-address-in-the-url.md): the start hub runs until a page names another address on
its domain while no page uses the start hub, and a lingering hub no longer holds its domain.

## Date
2026-11-23

## Context
[ADR-059](ADR-059-address-in-the-url.md) keeps the hub of `serve --on X` for the whole run. A hub that waits out its
10 s linger still holds its domain. Cyclone takes one config per domain in one process (spike 5), so `serve` refuses a
second address on that domain with `busy`.

On 2026-11-23 the owner ran `roslurk serve --on 0` and clicked the `dds:0:eno1` row of the systems list (9 processes).
The page showed `domain 0 is open as dds:0 in another page; waiting for it to close` and an empty graph. The status
bar showed `disconnected, retrying every 2 s`. No other page used `dds:0`: the start hub held domain 0 with no socket,
and it never closes, so the page waited forever. A switch to another address on the same domain within 10 s showed
the same notice until the old hub stopped.

The owner, on 2026-11-23: "it should be live instantatneous when i open or close [...] it should change immediately".

Decided by: the owner (the graph shows at once); the builder (how the domain changes hands).

## Decision
- A hub with no open socket gives its domain away. When a page names another address on that domain, `serve` stops
  that hub at once and opens the new address. This holds for the start hub and for a hub that lingers.
- `busy` means that another page uses the domain now. Its text, `domain D is open as HELD in another page`, stays.
- A socket that meets `busy` waits up to 1 s for the holder's last socket to close, then joins or gets `busy`. A page
  that switches address closes its old socket while it opens the new one, so without the wait the server could see
  the new socket first and refuse it for 2 s.
- After the start hub gives way, a socket that names the start address, or no address, opens it again through the
  opener. It is the start hub again: it runs with no socket and does not linger.
- While the page waits on `busy`, its status bar says that it waits for the domain, not `disconnected`.

## Alternatives Considered
### Keep the socket open on `busy` and hand it the domain when it frees
The page would change the instant the other page closes, with no 2 s retry. Not chosen now: it changes the `refused`
message, which closes the socket today ([SPEC-snapshot.md](../../spec/SPEC-snapshot.md)), and the page's reconnect
rule. Cost if wrong: with two pages on two addresses of one domain, the waiting page draws up to 2 s after the other
page closes.

### One child process per address
Lifts the one-config-per-domain limit. Still large, for the reason of [ADR-059](ADR-059-address-in-the-url.md).

## Consequences
- A reload of a page on the start address after another address took its domain restarts discovery on that address.
- With two pages on two addresses of one domain, the second page still waits. It draws at most about 2 s after the
  first page closes, since the first page's hub no longer lingers on that domain.
- A `busy` answer comes up to 1 s later than before.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R411, R413, R422, R427, R432 to R434).
