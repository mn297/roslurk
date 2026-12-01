# ADR-087: The timeline keeps its history in memory; a file is written only when the user names one

## Status
Accepted

## Date
2026-11-29

## Context
The `timeline` slice shows the changes of a graph over time and lets the user scrub back. Decision 5 of
[../research/landscape.md](../research/landscape.md) asked whether it records to disk.
[ADR-027](ADR-027-no-saved-context.md) says that roslurk writes no state file and starts no daemon. A 300-node
snapshot is 734 kB of text, and [ADR-008](ADR-008-full-snapshot-per-change.md) allows four a second.

The slice's checkpoint needs a live scrub only: "Killing a node shows in the timeline. The scrubber shows the graph
from before the kill."

The owner was asked on 2026-11-29, with three choices: memory, plus a named file; memory only; always record.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- `roslurk serve` keeps the history in memory ([ADR-088](ADR-088-history-lives-in-serve-as-packed-snapshots.md)).
- `serve --record FILE` also writes each snapshot to `FILE`, with the time roslurk saw it. roslurk writes no file
  that the user did not name.
- `serve --from FILE` shows such a file in the page, with the same scrubber and no live system.
- The file step is the last builder step of the slice. It may be dropped without a change to the steps before it.

## Alternatives Considered
### Memory only
Rejected by the owner. A past run could not be scrubbed in the page. `roslurk watch --json > log.ndjson` from `trace`
would be the only record.

### Always record to a default folder
Rejected by the owner. It is a saved state in all but name, which ADR-027 rules out, and it grows unseen.

## Consequences
- Cost if wrong: a crash that nobody recorded is gone when `serve` restarts.
- The file needs the hub to take snapshots, not only raw DDS graphs (item P2 of
  [../research/groundwork/audit-python.md](../research/groundwork/audit-python.md)). Only this step needs it.
- The file format must outlive a roslurk version, so the schema rule comes first
  ([ADR-089](ADR-089-one-schema-version-per-message-type.md)).
- `roslurk watch --json` writes changes, not snapshots. It is a log to read, not a file to scrub.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R805, R806),
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R811, R812) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md)
  (the `serve` options).
