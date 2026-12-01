# ADR-066: A fresh page with no address opens the shell's address beside the systems list

## Status
Accepted. Amends [ADR-060](ADR-060-serve-opens-the-systems-list.md): the main area no longer waits for a pick.
Amended by [ADR-130](ADR-130-a-fresh-page-moves-to-a-system-with-activity.md): a fresh page leaves an empty view.

## Date
2026-11-23

## Context
With [ADR-060](ADR-060-serve-opens-the-systems-list.md), `roslurk serve` with no `--on` opens the page on the systems
list. The main area says `Pick a system: click its address in the list, or build one with the form.` until the person
clicks a row. The scan takes 10 s, so the first look at a graph comes 10 s or more after the page opens.

The owner, on 2026-11-23: "when open page fresh it should start mid view at dds:0 to avoid the waiting page".

The shell row of the list is `dds:<ROS_DOMAIN_ID>` with the shell's Cyclone config ([ADR-060](ADR-060-serve-opens-the-systems-list.md)).
In a shell with no `ROS_DOMAIN_ID` and no `CYCLONEDDS_URI`, as the owner's, it is `dds:0`.

Decided by: the owner (open a graph at once); the builder (which address: the shell's).

## Decision
- A page whose URL has no `on`, on a `serve` that opens on the systems list (`start.address` null), opens the
  shell's address, `start.shell`, in the main area. The systems list shows beside it and starts its scan, as before.
- The page rewrites its URL in place (`history.replaceState`) to hold `on=<shell>` and `systems=1`, with every other
  key kept, so a reload or a copied link shows the same page ([ADR-059](ADR-059-address-in-the-url.md)), and the list
  stays shown (R430).
- The text `Pick a system: ...` goes.

## Alternatives Considered
### Always open `dds:0`
The owner's words. Not chosen by the builder: `dds:0` is the shell's address only when `ROS_DOMAIN_ID` is unset. In a
shell set to domain 77, `dds:0` would show a graph that the shell's own `ros2` commands do not see. Cost if wrong: the
owner wants `dds:0` from a shell set to another domain; one row click.

### Keep the URL as `/` and show the shell's graph
Rejected: the URL would not name the address the page shows ([ADR-059](ADR-059-address-in-the-url.md)).

## Consequences
- A fresh page joins the shell's domain as a silent participant at once, before any click. It subscribes to no topic
  until a panel or a rate names one ([ADR-052](ADR-052-subscribe-to-named-topics.md)).
- On a domain with no system, the main area shows `Nothing seen on dds:0 yet...` in place of the pick text.
- If another page holds the shell's domain with another address, the new page shows the `busy` notice until it frees.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R417, R431).
