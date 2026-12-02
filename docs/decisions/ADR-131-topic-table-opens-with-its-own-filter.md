# ADR-131: The topic table opens by default, with a filter of its own and a dragged height

## Status
Proposed: the owner's ask, with the builder's rulings on its gaps. Changes the owner's default for `table` in
[../research/readable-graph.md](../research/readable-graph.md) (off), kept since
[ADR-044](ADR-044-settings-frames-and-views.md).
Amended by [ADR-137](ADR-137-table-filter-language-in-the-url.md): the filter's text lives in the URL and takes
field terms.

## Date
2026-12-01

## Context
The topic table lists every visible topic and action under the graph (R221). It was off by default, so a new user
did not find it. On a system of 1000 topics the table is long, and the page's search field lights matches on the
cards and in the table but hides no row. The table took 35% of the window's height, with no way to change it.

The owner asked on 2026-12-01 for three things: the table on by default, a filter field in the table, and a table
height set by a drag.

Decided by: the owner (the three asks); the builder (the filter's rules, the start height and the bounds).

## Decision
- `table` defaults to `true`. `table=false` in the URL hides the table.
- A bar over the table's column headers holds a filter field and a count `N of M topics`. The filter hides each row
  whose topic name and types do not hold its text, ignoring case. Escape empties it. The page keeps its text as it
  keeps the search's, out of the URL.
- The filter and the search stay apart: the filter hides table rows and lights nothing; the search lights and hides
  nothing.
- The table's top edge is a drag handle, as on the side panels
  ([ADR-064](ADR-064-systems-list-left-panel.md)): 240 px at the start, 120 to 900 px, 16 px per arrow key, a double
  click back to 240 px. The page keeps the height while it lives, out of the URL.

## Alternatives Considered
### The search field also hides table rows
One field with two effects. Rejected: the search answers "where is it on the graph", the filter answers "which topics
match". A search that empties the table hides the rows the user may want to click next.

### Keep the filter text in the URL
A reload would keep it. Rejected for now: the search text is not in the URL either, and both are short-lived.

### Keep 35% as the start height
It needs the stage's height measured before the first drag. 240 px is what 35% gives in the browser tests' 720 px
window.

## Consequences
- A page opens with a shorter canvas; the start zoom fits the canvas above the table.
- The promo scenes open with `table=false`, so a GIF recorded again keeps its framing.
- Cost if wrong: one default in `settings.ts`, one function in `topicRows.ts` and one entry in `panels.ts`.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1045 to R1047).
