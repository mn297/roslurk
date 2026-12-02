# ADR-142: A new layout holds the card a person reads at its place on the screen

## Status
Proposed: the builder's ruling on the owner's report, open for the owner.

## Date
2026-12-01

## Context
The owner reported that the graph "jumps around" whenever something changes, and that this breaks focus. Every change
of the layout's key runs ELK from nothing. The model order ([ADR-016](ADR-016-per-group-layout.md)) keeps the order of the cards, not
their places: on a mock system of 14 cards, three new lines moved all 18 drawn elements, one by 641 px. The view did
not move, so the card under the eye went elsewhere.

Decided by: the builder.

## Decision
- When the canvas draws a new layout over a shown one, the view moves with one card, so that card stays where it was
  on the screen: the selected card when the window showed it, else the card nearest the window's centre (R1094).
- This is the small step. It does not make a layout move less.

## Alternatives Considered
- **Feed ELK the old places** (its interactive strategies), so a small change moves few cards. The real cure, and not
  tried: it needs a spike on elkjs with nested frames and both layout paths, and it makes the picture depend on the
  page's history.
- **Hold a new layout back** while the pointer is on the canvas, with a count of waiting changes. It hides live
  changes from the person who watches for them.
- **Slide the cards** to their new places. It shows where a card went but still moves the card under the eye.

## Consequences
- Other cards still move around the held one.
- A relayout can now move the view; before, only a person or the first picture did.
- Cost if wrong: one function in `viewport.ts` and ten lines in `CardCanvas.tsx`.
