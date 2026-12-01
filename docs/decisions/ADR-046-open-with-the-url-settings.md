# ADR-046: The page opens with the settings of the URL; the 30-node start rule goes if 300 cards lay out in time

## Status
Accepted, with one condition that `readable-graph` step 2 measures. The condition held on 2026-11-21, with the layout
rule of [ADR-047](ADR-047-flow-columns-for-large-containers.md): C202 took 20 to 25 ms in Chrome. Without ADR-047 it
took 30 s in Node. Amends
[ADR-018](ADR-018-readability-in-first-browser-slices.md) (the collapsed start over 30 nodes) and
[ADR-023](ADR-023-expand-url-parameter.md) (what `expand` overrides).

## Date
2026-11-21

## Context
R36 opens a snapshot of over 30 nodes with every group collapsed (ADR-018). The owner's default of
[ADR-044](ADR-044-settings-frames-and-views.md) is `view=full`, and the owner chose "we just scroll zoom" over any
folding that the page does by itself. The two rules disagree above 30 nodes.

The condensed view folds by `frameBy`. On the 300-node fixture every node is its own process, so `frameBy=process`
gives 300 boxes, and `frameBy=namespace` gives the 6 groups of today. The layout time of 300 cards in the full view
is not measured.

Decided by: the owner, on the builder's recommendation ([../../spec/SPEC-web.md](../../spec/SPEC-web.md) Q5).

## Decision
- The page opens with the settings of the URL, and with the defaults for every field the URL does not hold. The node
  count plays no part. So the default is the full view at every size.
- `expand=all` and `expand=none` stay as other names for `view=full` and `view=condensed`.
- Condition: C202, the layout time of the 300-node fixture in the full view, stays under C3's 2000 ms. If step 2
  measures more, the count of R36 stays for large snapshots: above 30 nodes the page opens with `view=condensed` when
  the URL has no `view`.

## Alternatives Considered
- **Keep R36's count.** A system of 31 nodes then opens folded, against the owner's default.
- **Fold until the graph fits the window.** Offered earlier and not chosen (ADR-044).

## Consequences
- One rule for the first picture: the URL.
- A large system opens with every card. Its first layout is slower, and the owner scrolls a large canvas.
- B3, B4 and C4 open `?view=condensed&frameBy=namespace` from step 2 on, so they still test the folded 300-node page.
- R36 and W18's first half are superseded when step 2 is built, unless the condition fails.

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R201, R207, Q5).
