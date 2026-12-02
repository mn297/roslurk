# ADR-052: In `inspect`, roslurk subscribes to the topics the page names, best effort and with no node, only while the page names them

## Status
Accepted. Amends [ADR-001](ADR-001-observe-only.md): its one planned exception, a subscription in `inspect`, gets its
rules here. [ADR-056](ADR-056-page-names-topics-on-ws.md) gives the page's half. Extended to Zenoh by
[ADR-147](ADR-147-zenoh-taps-read-through-a-ring.md) (proposed): a plain subscriber through a bounded ring.

## Date
2026-11-22

## Context
ADR-001 forbids any subscription, and it names one planned exception: the `inspect` slice. There the page shows a
topic's live messages and the rates of the topics on screen ([ADR-034](ADR-034-rates.md)). No rate and no message
reaches roslurk without a subscription. CONSTRAINTS.md's floor says "roslurk adds no ... subscription", and test S1
checks it.

The inspect spike ran on 2026-11-22 on test domain 71, on one host (`spikes/inspect/RESULT.md` on the branch
`spike/inspect`):

- A plain Cyclone participant received the raw bytes of `std_msgs/msg/String` (Fast DDS writer),
  `sensor_msgs/msg/JointState` at 50 Hz (Cyclone) and `geometry_msgs/msg/PoseStamped` at 10 Hz (Fast DDS) at their
  full rates. It needs no ROS install and no node.
- One reader class serves every type. It carries the ROS type's DDS name (`pkg::msg::dds_::Name_`) on the topic
  `rt/<name>`, and its `deserialize` keeps the received bytes.
- The footprint while it read `/chatter`: `ros2 node list` was unchanged; `ros2 topic info -v /chatter` listed one more
  subscription, best effort, of node `_CREATED_BY_BARE_DDS_APP_`.
- A best-effort reader makes no writer keep messages for it or wait for its acknowledgements. A reliable writer still
  sends it each message (DDS behaviour, not measured).
- The trap: a writer that announces its XTypes type does not match a reader whose placeholder layout differs.
  Cyclone's `AllowTypeCoercion` did not help. No ROS writer announced a type in the spike.

The owner was asked on 2026-11-22 whether roslurk may subscribe, with three choices: to the topics the page names; the
same behind an opt-in `serve` flag; or not at all.

Decided by: the owner, on 2026-11-22 ("Yes, named topics", the builder's recommendation).

## Decision
- Only `roslurk serve` subscribes. No other command subscribes: `dump`, `ls`, `show`, `scan` and `env` stay
  observe-only.
- `serve` subscribes only to a topic that an open page names, the selected topic or a visible one
  ([ADR-056](ADR-056-page-names-topics-on-ws.md)), only while a page names it, and inside the rate budget
  ([ADR-055](ADR-055-rate-budget.md)). When no page names a topic, its reader closes within seconds; the spec sets
  the number.
- Each subscription is one best-effort DDS reader on the observer's own participant. roslurk adds no node, no second
  participant and no participant index ([ADR-012](ADR-012-no-participant-index.md)).
- roslurk still creates no DDS writer. It does not publish, call a service or set a parameter.
- The page states while roslurk subscribes, and to how many topics ([ADR-034](ADR-034-rates.md)).

## Alternatives Considered
### The same rule behind an opt-in `serve` flag
Without the flag `serve` would stay observe-only. Rejected by the owner: the panel's live messages and the rates are
the point of the slice.

### No subscription
The panel would show discovery facts only: no live messages, no rates. Rejected by the owner.

## Consequences
- CONSTRAINTS.md's floor changes, in its own commit, before any code that subscribes. S1 keeps its test code: it
  attaches the observer with no topic asked for. A new slow test, S301, checks the footprint while a page names a
  topic.
- R9 of [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) gains the topic readers as its one exception.
- The watched system sees one best-effort subscription per subscribed topic, from node
  `_CREATED_BY_BARE_DDS_APP_`. Each reader also costs one discovery announcement when it opens and one when it closes.
- A reliable writer sends each message to roslurk's reader too. The cost to the watched writers is not measured; C302
  measures it on the bench.
- On a lossy network a best-effort reader may miss messages, so a rate may read lower than the writer sends. Every
  spike number is from one host over loopback.
- If a writer announces its XTypes type, roslurk's reader may match nothing. The spec reports such a topic as
  `unmatched`, not as silent (S303).
- The spec adds `serve --no-subscribe` for a user who must not subscribe (Q12 of
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
- Binds [../../CONSTRAINTS.md](../../CONSTRAINTS.md), [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) and
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
