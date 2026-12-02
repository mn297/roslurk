# ADR-136: The topic table's order swaps on a second click, the keys walk its rows, and a row's ground shows silence and the doctor's errors

## Status
Proposed: the owner's three asks, with the builder's rulings on their gaps. Binds R1057 to R1059 of
[../../spec/SPEC-web.md](../../spec/SPEC-web.md). Supersedes the gap rule "A click on a header" of Q10 (no reverse
order), which no ADR recorded. Adds to [ADR-134](ADR-134-one-fixed-look-from-the-look-lab.md), whose row ground knew
`loose` and `bus` only.

## Date
2026-12-01

## Context
The owner approved section 5 of [../research/polish.md](../research/polish.md): the topic table takes five habits of
Wireshark's packet list. This ADR covers the first three. Each column sorted in one fixed direction, so the topics
with the fewest writers could not come first. The table had no keys: a person walked the rows with the mouse only. A
row's ground showed `loose` and `bus`, not a topic that sends nothing or one that the doctor names.

Decided by: the owner (the three steps); the builder (the setting's values, the reverse rule, the roles, the order of
the grounds, the text colour on them, the doctor's bar).

## Decision
- A setting `tableDir` with the values `natural` (the default) and `reverse`. A click on the header of the current
  order flips it; a click on another header sorts by that column with `tableDir=natural`. `reverse` reverses the
  whole list, ties included. The values are relative, so a URL with `tableSort=writers` and no `tableDir` still
  lists the most writers first, as before.
- The box of the rows is a `grid` that Tab reaches. It keeps the focus and names the selected row with
  `aria-activedescendant`. ArrowUp, ArrowDown, Home and End select a row as a click does. ArrowLeft and ArrowRight
  stay with the timeline.
- A row whose rate reads `silent` takes a faint ground of the doctor's `info` colour (the `silent` finding is an info
  finding). A row whose topic a shown `error` or `warning` finding names takes a faint ground of that severity and
  the doctor's 3 px bar on its left edge, while `doctorMarks` is on. The order, from the strongest: lit, `error`,
  `warning`, `silent`, `loose`, `bus`, the zebra shade.
- On a `silent`, `warning` or `error` row every text takes `--text`.

## Alternatives Considered
### Absolute values, `ascending` and `descending`
Clearer in the URL. Rejected: a URL with `tableSort=writers` would then need `tableDir=descending` to keep its order,
so old links would change their rows.

### Focus on each row (roving `tabindex`)
Also valid ARIA. Rejected: the focus would have to follow the selection into each row, also when a card click
selects. With `aria-activedescendant` the focus stays on one box, one handler reads the keys, and the page's own
scroll to the selected row does the rest.

### Keep the muted text on the new grounds
Rejected: on these grounds the muted text falls to 3.59:1 in `dark` and the accent tags to 3.54:1 in `light`, under
the 4.5:1 the owner asked for.

### Info findings get a ground too
Rejected: `near-name`, `unclaimed` and `dead-end` are info, often normal, and would colour many rows. `silent` has its
own ground from the rate.

### No bar for the doctor
Rejected: `error` and `loose` grounds are both red, and a faint ground alone did not tell them apart.

## Consequences
- W201 counts 60 fields.
- No check of today gives a topic a `warning` (`duplicate`, the one warning, names a node). The warning ground shows
  only for a check the page does not know whose subject is a topic.
- Measured, not fixed: the muted text on the zebra, `bus`, `loose` and lit rows of `dark` falls under 4.5:1 today
  (4.46, 4.36, 4.45, 2.84), and the accent tags on the zebra and `loose` rows of `light` (4.21, 3.88). Fixing them
  changes the look of ADR-134.
- Cost if wrong: one setting, one helper in `topicRows.ts`, one in `doctor.ts`, and a block of `styles.css`.
