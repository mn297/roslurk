# ADR-094: The page copies the fold rule and writes a mark's words; the `changes` message stays at schema 1

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
The timeline strip draws one mark per history entry that holds a change the page shows: a change that the page's
infrastructure rule does not hide and that is not folded (R814 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
A mark's hover names its changes. SPEC-web left open where those words come from ("What waits on `trace`"):

- the server sends each change's line and a `folded` flag, which raises the `changes` message to schema 2
  ([ADR-089](ADR-089-one-schema-version-per-message-type.md)); or
- the page copies the rules, under a parity test.

How `trace` turned out: `text.change_lines` takes the listed changes and both snapshots, and folds inside. It gives
lines, not one line per change, and some lines name process labels that only the snapshots hold. The history keeps
neither snapshot unpacked.

Whatever the words, the page needs the fold rule to decide which entries get a mark: an entry whose changes are all
folded or hidden gets none. So the server would have to send the `folded` flag in any case.

## Decision
- The page copies `changes.folded` into `timeline.ts`: about 15 lines.
- A parity fixture, `tests/fixtures/changes_fold.json`, holds changes and the keys `folded` names. A fast test checks
  that Python's `folded` gives those keys, and a web unit test checks that the page's copy gives the same.
- The page writes one short line per shown change from the change's own fields: `+ node /demo/late_node`,
  `- sub /chatter /demo/late_node`, `~ node /demo/talker restarted`. It names no process label.
- The `changes` message and the `history` entries stay at schema 1, as R714 specifies them.

## Alternatives Considered
### The server sends each line and a `folded` flag
Not chosen. It raises the `changes` message to schema 2 in the slice that brings the version table, and the server
would run `change_lines` once per entry with both snapshots in hand, for words the page shows only on a hover.

### The page shows the counts only
Not chosen. "1 added, 1 removed" does not say which node died; the hover is where the user reads that.

## Consequences
- Cost if wrong: a change to `folded` in Python must be copied to `timeline.ts`; the parity fixture fails until it is.
- The page's words are shorter than the CLI's: no process label and no QoS. `roslurk watch` stays the place for the
  full text.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R814) and the parity tests F823 and W823.
</content>
</invoke>
