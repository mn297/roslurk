# ADR-070: `doctor` ships seven checks: three errors, one warning, three info; dead ends are off by default

## Status
Accepted

## Date
2026-11-23

## Context
`doctor` flags wiring mistakes in a live ROS 2 system from what discovery shows. The CLI use-case study lists them
as U12 to U17 ([../research/cli-use-cases.md](../research/cli-use-cases.md)) and warns: in the 300-node fixture, 74 of
1000 topics have a publisher and no subscriber, so `doctor` needs severities and a way to silence known findings, or
nobody reads it.

Spike 6 ([../research/spikes.md](../research/spikes.md)) measured each candidate rule:

| Rule | Bench, domain 71, four vendor mixes | z1 live, 26 nodes, 55 user topics |
|---|---|---|
| A best_effort writer and a reliable reader | 0 messages; ROS warns `RELIABILITY` | 0 |
| A writer's durability below a reader's | 0 messages; ROS warns `DURABILITY` | 0 |
| Two types on one topic | 0 messages; no ROS warning | 0 |
| One node name, two participants | two live talkers flagged; a restart reads as a duplicate until the old lease ends, 9 to 20 s, in a long-running observer only | 0 |
| An endpoint no node claims | a plain DDS writer and another roslurk's tap; ROS tools claim theirs | 0 |
| Dead ends (writers and no reader, or the reverse) | none run | 41 |
| Two names one edit apart | 15111 on the 300-node fixture | 0 |
| The same, one name only written and the other only read | 0 on the fixture | 0 |

The owner was asked on 2026-11-23 which checks ship first and at which severity, with three choices: three errors,
one warning and two info with dead ends off; the three errors only; every check on, dead ends as info.

Decided by: the owner, on 2026-11-23 ("Errors 3, warn 1, info 2", the builder's recommendation).

## Decision
- **Error**, the pair never delivers (bench-proven): `reliability`, `durability`, `types`.
- **Warning**, certain but data may still flow: `duplicate`, one node name claimed by two or more participants.
- **Info**, may be normal: `unclaimed`, an endpoint no node claims; `near-name`, a topic that only has readers next
  to a topic of the same type that only has writers, one edit apart.
- **Info, off by default**: `dead-end`, a user topic with writers and no reader, or readers and no writer. A flag
  turns it on.
- The error and warning checks cover every topic and node, infrastructure included: a durability fault on
  `/tf_static` is a real fault. The info checks skip infrastructure names unless `--all` is given.
- The page adds one more info check, `silent` ([ADR-075](ADR-075-silent-check-in-the-page-only.md)).

## Alternatives Considered
### The three errors only, the rest in a later step
Rejected by the owner. Duplicate names and unclaimed endpoints would stay unreported for a step.

### Every check on, dead ends as info
Rejected by the owner. z1 prints 41 dead-end lines on every run, which buries the findings that matter.

## Consequences
- Cost if wrong: a dead end that is a real typo, but not one edit from its partner, goes unflagged unless the user
  turns `dead-end` on.
- `near-name` needs the write-only and read-only limit: without it, numbered names (`/topic_1`, `/topic_2`) flood.
- A restarted node can read as a duplicate in `serve` for up to about 20 s; the page holds a `duplicate` finding back
  for 25 s ([../../spec/SPEC-web.md](../../spec/SPEC-web.md), R522).
- `unclaimed` flags another roslurk's tap and every plain DDS program, such as a non-ROS bridge. That is why it is info.
- Liveliness, lease and deadline faults also block a pair (spike 6), but the snapshot does not hold those policies
  ([ADR-074](ADR-074-no-more-qos-policies-yet.md)).
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
