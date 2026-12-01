# ADR-092: A node whose processes changed folds its endpoint counts

## Status
Accepted. Amends [ADR-084](ADR-084-a-change-is-one-fact-keyed-by-names.md): which link changes the text folds.

## Date
2026-11-29

## Context
[ADR-084](ADR-084-a-change-is-one-fact-keyed-by-names.md) prints a link change on its own line when its node stays.
[ADR-083](ADR-083-a-restart-is-a-change-on-the-node.md) keeps a node through a `kill -9` and a start at once: for up
to 20 s the node has two processes, so each of its links has twice the endpoints. Each link is then a `changed` link,
when the second process comes and again when the first one goes.

Measured on the bench, domain 71, with a node of 10 publishers and 10 subscribers (2026-11-29):

| Vendor | Lines `watch` printed for one hard restart |
|---|---|
| Cyclone DDS | 42: two `~ node` lines, 20 `~ pub` and 20 `~ sub` |
| Fast DDS | 42: the same |

Each `~ pub` and `~ sub` line says `1 endpoint -> 2 endpoints` or the reverse, in the same batch as the node's line.
The owner wants one line per thing done (H702 of [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md)).

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- The text also folds a `changed` publisher or subscriber link when both hold:
  - its node has a `changed` entry in the same list of changes;
  - its types, reliabilities and durabilities are the same before and after, and only the number of endpoints differs.
- A link whose type or QoS differs still prints, also under a `changed` node.
- The JSON lists every change, as before, and `-v` prints every change.

## Alternatives Considered
### Fold every changed link of a changed node
Rejected. A new process with another QoS is the fault a user looks for, and it must print.

### Never print a change of the endpoint count alone
Rejected. A node that stays with one process and opens a second writer on a topic has no other line that says so.

### Leave it
Rejected by the owner. One crash of a 20-topic node prints 42 lines.

## Consequences
- Cost if wrong: a reader of the text passes `-v` to see which links a second process doubled.
- The node's line and its links must be in one batch of `watch` (0.25 s). In every run they were. A process that opens
  its endpoints later prints those counts as lines.
- Measured after the change: 2 lines in one Cyclone DDS run; no count line in nine Fast DDS runs. Five of those nine
  still printed 42 lines, 40 of them `?` lines: for 3 s the new process's endpoints had no node (spike 7). This ADR does
  not decide that case.
- `roslurk diff` without `--processes` has no `changed` node, so it still prints a count that differs.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R713).
