# ADR-002: The CLI comes first; the browser is a second reader of the same snapshot; `clickable-graph` waits for `find-and-look`

## Status
Accepted

## Date
2026-11-20

## Context
Until 2026-11-20 the form was one backend process plus a browser UI. The `skeleton` slice was built: graph model, DDS
observer, server, web view model, layout and drawing. The `clickable-graph` slice (interaction and look, real system
and docs, owner checks) was not started.

The owner's words: "adoption is higher if we just simple cli tool", and "the UI is just frontend magic but cli always
raw data manip".

The CLI use-case study (written 2026-11-19, cut by the owner on 2026-11-20) found:

- **The snapshot is the product.** A snapshot is the full graph of one system at one moment, as data. The CLI
  prints it, filters it, checks it and compares it. The browser draws it. Both read the same data.
- **We are half there.** `roslurk dump` already printed the same snapshot JSON that the browser receives. The change
  is one of order and emphasis, not a rewrite.
- **The CLI wins on reach.** It works over SSH, in Docker, in CI, in a launch script and in an AI agent's loop. A
  browser UI needs a free port, a forwarded port and a human.
- **The UI keeps one job the CLI cannot do:** show the shape of a 300-node graph, and scrub through time.

The study listed as open: "Does the UI work pause until the CLI slice is done, or run in parallel?" The owner's cut
answered it: the `skeleton` slice ends after its step 5, and `clickable-graph` waits for `find-and-look`.

Decided by: owner.

## Decision
- roslurk is a command line tool first. It prints the graph as text or JSON.
- The browser page is a second reader of the same snapshot.
- The `skeleton` slice ends after its step 5, which is committed. The `clickable-graph` slice (interaction and look,
  real system and docs, owner checks) waits until `find-and-look` is built. The CLI needs only the snapshot and the
  observer, and both exist.

## Alternatives Considered
### Keep the browser first (the form before 2026-11-20)
Superseded by the owner's CLI-first choice above.

### Finish `clickable-graph` first
Rejected. The CLI needs only the snapshot and the observer, which already exist.

### Run `clickable-graph` and the CLI in parallel
Rejected for the same reason. One slice at a time also matches the rule that parallel work starts only after
`clickable-graph` fixes the wire schema ([ADR-005](ADR-005-spec-driven-docs.md),
[ADR-007](ADR-007-wire-schema-boundary.md)).

## Consequences
- Cost if wrong: the web page stays without interaction until `find-and-look` is built.
- A CLI slice comes next. Diagnostics get their own slice, `doctor`, because they are discovery-only and the
  strongest reason to install the tool. The DDS part of the scan moves into the CLI. Zenoh rows, Discovery Server and
  the browser's entry screen stay in `networks-and-zenoh`. Rates and the timeline UI move later. See [../../tasks/plan.md](../../tasks/plan.md).
- `find-and-look` creates `README.md`, so `clickable-graph` step 2 edits that file instead of creating it.
- The wire schema becomes the boundary between the backend and every reader, not only the browser
  ([ADR-007](ADR-007-wire-schema-boundary.md)).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
