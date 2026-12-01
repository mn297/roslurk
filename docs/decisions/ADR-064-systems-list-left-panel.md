# ADR-064: The systems list is a left panel beside the graph; both side panels are resizable

## Status
Accepted. Amends [ADR-060](ADR-060-serve-opens-the-systems-list.md): the header's `Systems` link becomes a button
that opens and closes the panel.
Amended by [ADR-067](ADR-067-idle-hub-gives-way.md): a switch to another address on the same domain no longer waits
for the old hub to stop.

## Date
2026-11-22

## Context
The `networks` slice built the systems list as its own page. A click on a row loaded the graph page, and `Systems`
loaded the list again, so each return started a new scan of 10 s. The inspect column on the right had a width set by
the setting `panelWidth`, with no drag.

Decided by: the owner, on 2026-11-22: "change scanner to be left side panel now; both left right resizable".

## Decision
- The systems list is the page's left panel. The graph of the picked address sits beside it.
- A click on a row, or the form's `Open`, switches the graph in place. The page keeps the list and its scan, and the
  URL's `on` names the new address, so Back returns to the last one.
- The left panel and the right side column each have a drag handle. A drag sets the width for as long as the page
  lives.
- The rest of ADR-060 holds: `serve` with no `--on` opens with the list shown, and the shell's address is its first
  row.

## Alternatives Considered
### Keep the list as its own page
Rejected by the owner.

### Save the widths in the URL or in the browser's storage
Not chosen by the builder. The URL holds look settings and the address; a width from a drag is a moment's choice.
Cost if wrong: after a reload the panels start at their first widths.

## Consequences
- The graph page starts afresh at each switch: selection, folds and search reset; the settings stay.
- A switch closes the old address's socket, and `serve` stops that hub 10 s later (R413). A switch to another
  address on the same domain within those 10 s shows the busy notice until the old hub stops.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R417 to R423, R427, R428).
