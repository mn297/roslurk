# ADR-075: The `silent` check runs in the page only, on the taps the page already holds

## Status
Accepted. Keeps [ADR-052](ADR-052-subscribe-to-named-topics.md) and [ADR-055](ADR-055-rate-budget.md) as they are.

## Date
2026-11-23

## Context
A topic with writers that carries 0 msg/s is a wiring fault no discovery data shows: a sensor driver that announces
its writer and never sends. Seeing it takes a tap. [ADR-052](ADR-052-subscribe-to-named-topics.md) lets only `serve`
subscribe, only to the topics an open page names, best effort, and [ADR-055](ADR-055-rate-budget.md) caps the counted
topics. The page already marks a tapped topic `0 Hz` when its tap got no message for 5 s (the rate state `silent`,
R311 and R326 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).

A writer that is transient_local usually publishes once and keeps the message for late readers, such as
`/robot_description`. A tap that joins later reads it as silent. 11 of z1's 39 written topics have only such writers
(spike 6, [../research/spikes.md](../research/spikes.md)). The spike counted no silent topic live: it subscribed to
nothing on domains 0 and 77.

The owner was asked on 2026-11-23, with three choices: in the page only, on the existing taps; also a CLI option
`doctor --listen S` that taps every written topic; no silent check in this slice.

Decided by: the owner, on 2026-11-23 ("Page only, existing taps", the builder's recommendation).

## Decision
- The page gives a topic an info finding `silent` when its rate entry reads `silent` and at least one of its writers
  is volatile.
- No tap opens for `doctor`. The page reads the rates of the topics it already names.
- `roslurk doctor` has no `silent` check, and no command but `serve` subscribes.

## Alternatives Considered
### Also `roslurk doctor --listen S`
Rejected by the owner. A second command would subscribe, which amends ADR-052 and changes the CONSTRAINTS.md floor,
and each CI run would leave a footprint on the watched system.

### No silent check in this slice
Rejected by the owner: a dead sensor would read as healthy wiring.

## Consequences
- Cost if wrong: CI cannot catch a silent topic, and the page finds one only while it shows or selects it.
- An event topic that publishes only on a change, such as a lifecycle `transition_event`, reads silent. That is why
  the finding is info.
- The check reads the page's own rates, so it is written in TypeScript, the one check outside `doctor.py`
  ([ADR-071](ADR-071-doctor-cli-first-then-page.md)).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
