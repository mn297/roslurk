# ADR-134: The owner's look-lab picks become one fixed look, not settings

## Status
Proposed: the owner's picks, with the builder's ruling on how a hover shows over the new row grounds and how a panel
head that does not fit takes a second line. Binds R1053 to R1056 of
[../../spec/SPEC-web.md](../../spec/SPEC-web.md).

## Date
2026-12-01

## Context
On 2026-12-01 the owner picked the page's look in a look lab: the real page with a panel of tick boxes, one per
visual choice, on live data ([../research/polish.md](../research/polish.md), section 1). The lab set a class or a
variable on `<html>` per tick and changed no file of the page. The lab is not kept in the tree.

The owner ticked: UI text at 13 px, small capital headings, digits of one width, the card title on a strip of its
colour, dense table rows, a shaded second row, a row ground by state, and the table header as a filled bar. The owner
left unticked: ghost buttons, flat panels, calmer process colours, thin scrollbars, a focus ring, a wordmark, thin
timeline marks, lines between columns, and corners other than 4 px.

The page already has 58 settings. The research note proposed that the single ticks become one look, not twelve
switches: a look made of switches is no look.

Decided by: the owner (each pick, the 13 px size); the builder (that they are one look, the hover, the panel heads).

## Decision
- The ticked choices are the page's look, under every theme and every font. None is a setting.
- The rules move from `lab.css` into `styles.css`, with the page's own selectors and no `lab-` class. The lab finds a
  row's state with `:has(.roslurk-mark-loose)`; the page writes `data-state` on the row instead.
- A row's ground, from the strongest: a lit row's `--hl`, then its state ground, then the zebra shade. A hover lays
  `--group` over the ground as a background image. Before, a hover set the ground to `--group`, which is the zebra
  shade, so a hover on a shaded row showed nothing.
- A panel head wraps to a second line when its parts do not fit; before, it had a fixed height of 24 px, and the
  doctor's counts overlapped its title in the mono font.
- The inspect panel has two steps of type: a name at 12 px in `--text` and a detail at 11 px in `--text-muted`. At
  13 px with names at 11 px, a muted detail stood larger than its name. A line parts its blocks, the message and the
  definition take its full width, and a decoded message shows field names muted and values plain (R1091). The owner
  asked for this after using the built look.
- The unticked choices are not built.

## Alternatives Considered
### Each tick as a setting
It would keep every look reachable. Rejected: the page has many settings already, and the owner picked a look.

### Keep `:has()` for the row state, as in the lab
It works in every browser `light-dark()` needs. Rejected: the mark sits in the `state` column, which
`tableState=false` removes, so the ground would go with the column. `data-state` is on the row whatever columns show.

### Cut the doctor's counts with an ellipsis
One line, like the status bar's counts (R991). Rejected: the head's counts are the panel's summary, and a cut hides
the number the reader came for.

## Consequences
- The status bar text is wider at 13 px. Measured on the inspect scenario: in the default font `mono` the bar's
  parts other than the counts take 944 px, and with the padding and the gaps `fit` leaves any window narrower than
  1068 px, and cutting the counts cannot win that. So a bar narrower than 1068 px draws the search field 60 px
  wide, not 180 px; after the counts, the doctor's text and the subscribed text are cut. R991 and B991 are not
  changed, and B991 passes.
- The README's GIFs were recorded again on 2026-12-01 in this look, as a light set with a dark set beside it
  ([ADR-141](ADR-141-light-readme-gifs-and-a-dark-set.md)).
- `Row ground by state` knows `loose` and `bus` only. `silent` and the doctor's severity wait for the table's
  Wireshark step 3 ([../research/polish.md](../research/polish.md), section 5).
- Cost if wrong: one block of `styles.css` and one attribute in `TopicTable.tsx`.
