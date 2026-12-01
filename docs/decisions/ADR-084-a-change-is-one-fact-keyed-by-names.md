# ADR-084: A change is one fact, keyed by names; the text folds a node's own links

## Status
Accepted. Amended by [ADR-092](ADR-092-a-second-process-folds-its-endpoint-counts.md): the text also folds a link whose
endpoint count alone changed, under a node whose processes changed.

## Date
2026-11-29

## Context
`watch`, `diff` and the timeline need one definition of "what changed" between two snapshots (idea 6 of
[../research/landscape.md](../research/landscape.md)). Two things pull apart:

- A person who watches wants one line when a node dies. Measured on the 300-node fixture: one killed node changes 9
  things in the snapshot (1 participant, 1 node, 1 publisher link, 6 subscriber links; spike 7,
  [../research/spikes.md](../research/spikes.md)).
- A person who compares before and after an edit wants the detail: "the lidar now publishes `/scan_raw`, not
  `/scan`", or "this writer is now best_effort" (U24).

A DDS id is new at every start. A change keyed by a DDS id would report every endpoint of a relaunched system as
removed and added.

The owner was asked on 2026-11-29, with three choices: every fact, with a text that folds; nodes and topics only;
every fact, never folded.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- A **fact** is one of: a node; a topic, a service or an action; one node's link to one of those, as publisher,
  subscriber, server or client.
- A fact's **key** holds names only: the kind, the name, and for a link the role and the node's id. It holds no DDS
  id.
- A **change** is one fact that was added, removed or has another value. One function of two snapshots gives the
  changes. `watch`, `diff` and the timeline all use it.
- A fact's value: a node's participants ([ADR-083](ADR-083-a-restart-is-a-change-on-the-node.md)); a topic's,
  service's or action's types; a publisher or subscriber link's type, reliability and durability.
- The JSON lists every change.
- The text folds. When a node is added or removed, its own link changes do not print; the node's line counts them.
  A topic, a service or an action that came or went does not print either: its links say so. A link prints on its
  own line when its node stays. `-v` prints every change.
- `roslurk diff` compares a node's participants only with `--processes`. `roslurk watch` always does: its snapshots
  come from one run.

## Alternatives Considered
### Nodes and topics only
Rejected by the owner. `diff` could not show a rewire or a QoS edit.

### Every fact, never folded
Rejected by the owner. A launch of 30 nodes would scroll about 300 lines.

## Consequences
- Cost if wrong: a reader of the text passes `-v` to list a dead node's links one by one.
- Two publishers of one node on one topic are one fact; its value lists both.
- An endpoint that no node claims is a link with no node. A Fast DDS node's endpoints had no node for 3 s after the
  first start of the run (spike 7), so such a start can print one link line with `?`, then the node's line.
- A stable key makes later features cheap: an ignore list, a baseline, a timeline row.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R711 to R714) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R717).
