# ADR-137: The table filter takes field terms, lives in the URL, and a cell's menu writes its terms

## Status
Proposed: the owner's asks, with the builder's rulings on their gaps. Binds R1060 to R1063 of
[../../spec/SPEC-web.md](../../spec/SPEC-web.md). Amends [ADR-131](ADR-131-topic-table-opens-with-its-own-filter.md):
the filter's text now lives in the URL, and an address switch keeps it.

## Date
2026-12-01

## Context
The table filter of ADR-131 matched one text against the name and the types. The owner approved section 5 of
[../research/polish.md](../research/polish.md): a filter language of field terms joined by "and", a field that is
green when its text parses and red when it does not, the text in the URL so that a link gives the same rows, and a
right click on a cell that writes a term.

The design's own examples name `qos:reliable`, but a row holds the tags `ACT`, `BE` and `TL`, not a reliability word.

Decided by: the owner (the language, the colours, the URL, the menu); the builder (the field names, what a bad term
does, the URL key, quotes, the keyboard's cell).

## Decision
- A term is `WORD`, `FIELD:VALUE`, `FIELD<NUMBER` or `FIELD>NUMBER`, with `-` before it to negate. Terms join by
  "and"; no `or` and no brackets.
- The fields take the columns' words: `topic`, `type`, `writers`, `readers`, `state`, `qos`, `rate`, and from the
  design `node` and `doctor`. Values are those the rows hold: `state` takes `linked`, `bus`, `loose`; `qos` takes
  `ACT`, `BE`, `TL`; `doctor` takes `error`, `warning`, `info`. `writers` and `readers` count with a number and match
  the cell's names with a text.
- A bad term filters nothing and is named with its reason; the good terms still filter.
- A value in double quotes may hold spaces, so a cell with two writers gives one term.
- The text lives in the query key `tableFilter`, outside the settings' closed lists, as the doctor's lists do. Each
  keystroke rewrites the URL in place. An address switch keeps the text, as it keeps the settings.
- A right click on a cell opens a menu with `filter by this value` and `hide this value`. From the keyboard, Shift+F10
  or the context-menu key opens it for the selected row's topic cell.

## Alternatives Considered
### `qos:reliable` and `qos:best_effort`
The design's words. Rejected: the row holds tags, and a word the cell never shows is a word the user must learn
apart. `-qos:BE` finds the topics with no best-effort end.

### A bad term hides every row, or the table keeps the last good rows
Rejected: the first flickers to an empty table on every half-typed term; the second needs state the parser does not
have. Applying the good terms keeps the table steady while the user types.

### `tableFilter` as a setting in `CHOICES`
Rejected: a setting has a closed list of values and a place in the settings panel; a free text has neither.

### An exact `=` for the menu's terms
Wireshark's "apply as filter" is exact. Rejected for now: the language has one text match, "contains". A menu term
`topic:/scan` also keeps `/scan_raw`.

## Consequences
- A link with `tableFilter=` opens the same rows, on any address.
- From the keyboard the menu filters by the topic only.
- Cost if wrong: one pure parser with its tests in `topicRows.ts`, one URL key in `url.ts`, one menu in
  `TopicTable.tsx`.
