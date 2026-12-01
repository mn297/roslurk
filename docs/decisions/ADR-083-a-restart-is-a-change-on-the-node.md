# ADR-083: A restart is a change on the node, which stays one node

## Status
Accepted. Builds on [ADR-009](ADR-009-node-id-is-full-name.md); it does not change it.

## Date
2026-11-29

## Context
[ADR-009](ADR-009-node-id-is-full-name.md) makes a node's id its full name and lists every participant that claims
the name. `watch`, `diff` and later the timeline report changes between two snapshots. The question: what do they
report when a node restarts under the same name?

Measured on the bench (spike 7, [../research/spikes.md](../research/spikes.md)):

| Event | What the snapshots show |
|---|---|
| `kill -9`, then a start at once | After 0.1 s the node has 2 participants. After 20 s (Fast DDS) or 10 s (Cyclone DDS) it has 1 |
| Clean exit, then a start at once, Fast DDS | One change after 0.17 s: the participant is another one. The node never leaves |
| Clean exit, then a start at once, Cyclone DDS | The node is gone after 0.10 s and back after 0.30 s |

So a crash with a restart never shows as "gone, then back". A change record that knows only node ids misses it.

The owner was asked on 2026-11-29, with three choices: a change on the node; gone, then back; no event.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- A node stays one node across a restart. Its id is its name, as ADR-009 says.
- The value of a node in a change record is the set of its participants. When the set differs between two snapshots
  of one run, that is one `changed` record on the node.
- The text of such a record says what happened to the processes:

| Participants | Text |
|---|---|
| Some left and some came, in one step | `restarted: OLD -> NEW` |
| One came, and the node now has two | `second process: NEW` |
| One came, and the node now has more than two | `process added: NEW` |
| Some left and none came | `process gone: OLD` |

`OLD` and `NEW` are process labels, such as `detector[1234] on robot`.

## Alternatives Considered
### Gone, then back
Each participant that claims the name would be its own entry. Rejected by the owner: after a crash the "back" prints
20 s before the "gone", and a script that counts nodes sees two.

### No event
Only a name that appears or vanishes would be a change. Rejected by the owner: a crash with a respawn prints nothing,
and "what died at 14:02" has no answer.

## Consequences
- Cost if wrong: for up to 20 s roslurk cannot tell a restart from a real duplicate, so a crash with a respawn prints
  `second process` first and `process gone` when the old lease ends. The `timeline` slice can shorten this for a
  process on roslurk's own host ([ADR-091](ADR-091-stale-by-pid-on-own-host.md)).
- Two snapshots of two launches differ in every participant. So `roslurk diff` compares processes only when asked
  ([ADR-084](ADR-084-a-change-is-one-fact-keyed-by-names.md)).
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R711, R712) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R717).
