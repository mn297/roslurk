# ADR-001: Observe only: no node, no publish, no subscription, no service call, no parameter set

## Status
Accepted. Amended by [ADR-052](ADR-052-subscribe-to-named-topics.md) (the `inspect` subscription) and
[ADR-056](ADR-056-page-names-topics-on-ws.md) (the page names topics on `/ws`).

## Date
2026-11-19

## Context
The core job is live debugging of one running system: what is alive, what talks to what, at what rate, what is
silent.

- The project decisions of 2026-11-19 state the rule as: "no publish, no service call, no parameter set."
- The `skeleton` spec states the result as: "The backend only listens: it adds no node, no topic and no subscription to
  the watched system." The `find-and-look` spec repeats it for the CLI: "roslurk still only listens: it adds no node, no
  topic and no subscription."
- Discovery data is what nodes announce about themselves. Reading it costs the watched system nothing. The CLI
  use-case study (2026-11-19) found that 36 of 44 use cases need discovery data only. Only rates, bandwidth and
  message contents need a subscription.
- No rate is available without a subscription, unless each monitored process opts in to vendor statistics. A
  subscription delivers the full payload (research fact, [../research/discovery.md](../research/discovery.md)).
- Spike 1 (2026-11-19, measured): the observer did not appear in `ros2 node list`.

Decided by: not recorded; it is one of the decisions of 2026-11-19.

## Decision
roslurk observes only. It does not publish, call a service, set a parameter, drive lifecycle states, launch nodes or
record bags. `ros2` does those well. It adds no ROS node, no topic and no subscription to a user topic.

The rules that make this testable:

- The DDS observer creates one participant, one reader for each of the three builtin discovery topics, and one reader
  on `ros_discovery_info`, and nothing else. It creates no DDS writer (`skeleton` requirement R9, test S1).
- The backend imports no rclpy and no ROS Python package ([ADR-006](ADR-006-native-observers.md)).
- The web page sends no message to the backend. The server discards any message it receives (`skeleton` requirement
  R19).
- The observer takes no participant index ([ADR-012](ADR-012-no-participant-index.md)).

**The one exception is a subscription, and it is planned for the `inspect` slice only.** There the browser
measures rates for topics visible on screen, inside a bandwidth budget, and shows a topic's live messages.
The decisions of 2026-11-19 word the rule: "Large types (images, point clouds) only on click. The UI states when the viewer is
subscribed." [ADR-034](ADR-034-rates.md) records the rate decision. No slice before `inspect` subscribes to anything.

## Alternatives Considered
None recorded.

## Consequences
- The observer still joins the domain as a DDS participant. `clickable-graph` check H3 calls it "a silent participant,
  so this is the owner's call" on the owner's own system. The README states that roslurk joins a domain as a read-only
  DDS participant.
- Two edges of "only listens" are named, not hidden:
  - `scan` probes local domains by default, so it sends discovery packets to `localhost`. `--passive` skips the probe
    ([ADR-036](ADR-036-scan-probes-local-domains.md)).
  - Joining the multicast group makes the kernel send an IGMP membership report. So the README says roslurk "sends no
    DDS packet" while it listens, not "sends nothing" (`find-and-look` build ruling).
- Features that need message data (rates, bandwidth, message contents) wait for the `inspect` slice, stay parked, or
  go to another tool, such as greenwave_monitor for rates.
- The `inspect` slice's subscriptions must stay inside the limits of [ADR-034](ADR-034-rates.md), and the UI must state
  them.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md), [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md),
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
