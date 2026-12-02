# ADR-133: A click on a timeline mark shows that mark's own snapshot

## Status
Proposed: the owner's ruling, with the builder's ruling on the newest mark. Supersedes the mark-click rule of R815
in [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and its gap rule "What a click on a mark shows" (Q15), which no ADR
recorded. [ADR-090](ADR-090-a-past-view-freezes-the-live-parts.md), on what a past view freezes, stands.

## Date
2026-12-01

## Context
Each mark on the timeline strip stands for one history entry: the snapshot after a change. A click on a change mark
opened the entry before it, the graph just before that change, so the strip's cursor landed one mark left of the
click. The `timeline` checkpoint had asked for "the graph from before the kill".

The owner, on 2026-12-01: "each mark is a snapshot ... we click a snapshot we see the snapshot, intuitive design".

Decided by: the owner (a mark opens its own snapshot); the builder (the newest mark).

## Decision
- A click on a change mark opens the past view of the entry with the mark's `seq`: the graph right after the change.
  The cursor sits on the clicked mark.
- The newest entry's mark does the same: it opens a past view of that entry, not the live view. Every mark then
  answers a click the same way, and the view does not move on when the next change arrives.
- A stale note's mark keeps its rule: the newest entry at or before the note's time.
- The back button and the left arrow still step one entry back. They reach the graph before a change.

## Alternatives Considered
### Keep the entry before the mark
Rejected by the owner: the cursor lands beside the click, and the user must count marks to know what they see.

### The newest mark opens the live view
The newest entry is the live graph, and a step forward from the entry before it returns to live. Rejected: on a
page with one mark, a click on it would change nothing on the screen, and the live view moves on with the next change.

## Consequences
- To see the graph before a node left, the user clicks its mark, then steps back once.
- The promo scene `timeline` clicks the stale note's mark of the killed camera, which shows the graph with the camera.
- Cost if wrong: one function in `timeline.ts`.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1049).
