# ADR-034: Rates: not in the CLI for now (greenwave_monitor does them); the browser measures visible topics inside a budget

## Status
Accepted. Amended by [ADR-055](ADR-055-rate-budget.md): the budget numbers.

## Date
2026-11-20

## Context
The owner's wish list asks to "see all nodes, topics, types, rates dynamically". The core job includes "at what rate".

- No rate is available without a subscription, unless each monitored process opts in to vendor statistics. A
  subscription delivers the full payload (research fact, [../research/discovery.md](../research/discovery.md)). A
  subscription is the one exception to observe-only ([ADR-001](ADR-001-observe-only.md)).
- The CLI use-case study (2026-11-19): subscriptions are a separate, later tier. Rates and message contents cost
  bandwidth and need a message decoder that roslurk does not have. They are 5 of 44 use cases. `ros2 topic hz` and
  `echo` already work. In Jazzy `ros2 topic hz` takes one topic per call (newer distros may take several; not checked).
- greenwave_monitor is NVIDIA's open tool for topic rates (README read on 2026-11-19:
  https://github.com/NVIDIA-ISAAC-ROS/greenwave_monitor). It subscribes to the topics you
  name and measures frame rate and latency, and publishes the result as ROS diagnostics. It covers use case U18 and
  partly U19. It is a reference, cloned in `greenwave_monitor/` and not tracked.
- The study's lesson: "Do not rebuild it." roslurk can hand over a topic list to greenwave. The study listed "whether
  roslurk drops `hz` for greenwave_monitor" as still open after the owner's cut of 2026-11-20.

Two decisions of 2026-11-19 set the rule:

- CLI first (2026-11-20): "Rates: not in roslurk for now. greenwave_monitor measures rates and latency."
- Behaviour (2026-11-19): "Rates: measured only for topics visible on screen, inside a bandwidth budget. Large types
  (images, point clouds) only on click. The UI states when the viewer is subscribed."

Decided by: not recorded.

## Decision
- **CLI: no rates for now.** The CLI hands rates to greenwave_monitor. `hz` is out of scope for `find-and-look`, and
  "Topic rates in the CLI" stays on the parked list.
- **Browser: rates in the `inspect` slice, inside a budget.** The page measures rates only for topics visible on screen,
  inside a bandwidth budget. Large types (images, point clouds) are measured only on click. The UI states when the
  viewer is subscribed.

## Alternatives Considered
### A `roslurk hz` command (use cases U18 to U20)
Deferred, not rejected. The use-case study placed it in a third cut, and [../../tasks/plan.md](../../tasks/plan.md)
parks "Topic rates in the CLI".
greenwave_monitor already does this well; roslurk may hand over to it.

## Consequences
- Until the `inspect` slice, roslurk shows no rates. The core job's "at what rate" is answered by greenwave_monitor or
  `ros2 topic hz`.
- The rate budget numbers are an `inspect` decision. How to decode messages without rclpy is one too.
- A subscription in the `inspect` slice changes what the watched system sees: it adds a subscriber and pulls full
  payloads. The bandwidth budget, the click rule for large types and the "subscribed" notice are what keep that change
  small and visible.
- The use-case study sketched a hand-over: `roslurk ls --type ... --names` would give the topic list that greenwave's
  launch file takes. `--names` is not built.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (deferred to the `inspect` slice) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (out of scope).
