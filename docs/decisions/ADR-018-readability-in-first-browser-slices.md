# ADR-018: Readability rules ship in the first browser slices: collapsed start over 30 nodes, bundles, focus fade

## Status
Accepted. Amended by [ADR-044](ADR-044-settings-frames-and-views.md): the default look of a selection is a highlight,
not a fade. Amended by [ADR-046](ADR-046-open-with-the-url-settings.md): the collapsed start over 30 nodes goes if 300
cards lay out in under 2000 ms.

## Date
2026-11-19

## Context
The owner looked at the spike screenshots and said the graph was too hard to read for a first usable version.

Spike 2 (2026-11-19) found:

- The drawing is a hairball as it stands. Edges cross everything.
- Merging all topics between two collapsed groups into one line cut the 25-namespace view from 631 edges to 233. The
  boxes became readable. The edges stayed dense.

Spike 2 left these open for the `skeleton`, `clickable-graph` and `inspect` specs: start collapsed and open groups on
demand; one line per pair of collapsed groups, with a count; a focus mode that fades everything not linked to the
selected element; a drawing for hub topics with many subscribers. Hub drawing stays an `inspect` decision.

Decided by: planner, from the owner's remark.

## Decision
The first browser slices ship three readability rules. `skeleton` ships the bundles. `clickable-graph` ships the
collapsed start and the focus fade.

- **Collapsed start.** When the first snapshot with a node arrives, the page chooses "expanded" if the snapshot has 30
  nodes or fewer and "collapsed" otherwise. Every group, also one that appears later, follows that choice until the
  user toggles it (`clickable-graph` requirement R36). [ADR-023](ADR-023-expand-url-parameter.md) adds a URL override.
- **Bundles.** One edge stands for every topic and action between two boxes when an end is a collapsed group
  ([ADR-019](ADR-019-bundle-collapsed-ends.md)).
- **Focus fade.** While an element is selected, every box, dot and edge outside its focus set gets the class `faded`
  (R38).

The hub drawing stays an `inspect` decision ([ADR-020](ADR-020-topic-drawing.md)).

## Alternatives Considered
### Defer readability to the `inspect` slice
Rejected. The owner said the spike pictures are not acceptable as a first version.

## Consequences
- Cost if wrong: more browser work in `skeleton` and `clickable-graph`.
- Status: bundles are built in the view model (`skeleton` step 4, test W8 passing). The collapsed start and the focus
  fade are `clickable-graph` step 1, which waits behind `find-and-look` ([ADR-002](ADR-002-cli-first.md)) and behind the
  W14 ruling ([ADR-017](ADR-017-proxy-edges.md)).
- The synthetic graph may be denser than a real robot. Test on a real graph early (`clickable-graph` check H3).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
