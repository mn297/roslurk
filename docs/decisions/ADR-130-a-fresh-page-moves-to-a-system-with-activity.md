# ADR-130: A fresh page whose view stays empty moves to the busiest system the scan found

## Status
Proposed: a builder's ruling, open for the owner. Amends
[ADR-066](ADR-066-open-on-the-shell-address.md): the shell's address is where a fresh page starts, not always where it
stays.

## Date
2026-12-01

## Context
A fresh page opens the shell's address, `dds:0` in most shells
([ADR-066](ADR-066-open-on-the-shell-address.md)). With the robots on domains 41 and 42, the first thing a user saw was
`Nothing seen on dds:0 yet`, beside a list that already named both systems.

The owner, on 2026-12-01: "we should open main view to the view with activity when launch browser in case user see
empty and let down at start".

A process count alone does not say that a view has something to draw: a `ros2` daemon is a process on domain 0 whose
one node the page hides.

Decided by: the owner (open where the activity is); the builder (when to move, where to, and what stops it).

## Decision
- The page starts on the shell's address, as before, and keeps it when its view shows a node or a topic.
- While the view has been empty for 2 s, the page moves to the address of the scan's row with the most processes that it
  has not shown yet. Empty means no visible node and no visible topic, or a refused address. It repeats until a view is
  not empty. When no such row is left and the scan has ended, it returns to the shell's address.
- A move replaces the URL, so Back has no extra entry. The list stays shown.
- A view with something in it, a click or a key press ends this for the life of the page. So does a page that names
  its address: `serve --on`, a link with `on=`, or a reload.
- Meanwhile the empty view says `Looking for a system that is running.`

## Alternatives Considered
### Always open the busiest system
A shell set to one domain would show another one's graph. Rejected: what the shell's own `ros2` commands see comes
first when there is anything to see.

### Wait for the scan before opening anything
The first graph would come after up to 10 s. That is the wait ADR-066 removed.

### Move at the first row
The first row the scan hears is often one process. 2 s let a busier row come.

## Consequences
- A page joins up to one more domain as a silent participant for each address it tries. It subscribes to nothing there
  until a panel or a rate names a topic.
- Cost if wrong: a user who waits on an empty domain for a system to start, and touches nothing, is moved to another
  system. One row click brings the view back, and it then stays.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1044).
