# ADR-147: A Zenoh tap is one plain subscriber per named topic, read through a bounded ring from roslurk's own thread

## Status
Proposed: a builder's ruling, open for the owner. Extends [ADR-052](ADR-052-subscribe-to-named-topics.md) to Zenoh:
the same rules, in Zenoh terms.

## Date
2026-12-01

## Context
A tap is one reader that `roslurk serve` opens on a topic an open page names, only while the page names it (ADR-052).
On DDS it is best effort, so the writer keeps nothing for it and waits for no acknowledgement. `dds_taps.py` fills
`TapState` and `TapReport`; `budget.py` and the page read them.

Measured 2026-12-01 on the bench: a plain subscriber on `71/chatter/**` got the talker's samples through the router.
Sample key: `71/chatter/std_msgs::msg::dds_::String_/RIHS01_df66...`. The payload is the same CDR bytes as on DDS,
4-byte encapsulation header first (`00010000 0f000000 "Hello World: 7"`), with a 33-byte attachment (sequence
number, source time, GID). The key of topic `/a/b` is `D/a/b/TYPE/HASH`; type and hash hold no `/`, so `D/a/b/TYPE/*`
matches one type of that topic only. While the subscriber read, the token count stayed the same.

rmw_zenoh publishes a reliable KEEP_ALL topic with congestion control BLOCK. A subscriber that reads slowly then
pushes back on the publisher. `zenoh.handlers` offers `RingChannel`, `FifoChannel` and `Callback`.

## Decision
- `ZenohObserver.set_taps` opens one plain subscriber per named topic whose type holds `/msg/`, on
  `D/<name without its first />/<dds type of TapSpec.ros_type>/*`, and undeclares it when the topic is no longer
  named.
- Each subscriber hands its samples to a `RingChannel`: `TAP_DEPTH` (1000) samples, `LARGE_DEPTH` (4) for a type of
  `LARGE_TYPES`, as `dds_taps.py` sizes its readers. When the ring is full the oldest sample drops.
- A taps thread of the observer drains every ring every `TAP_SECONDS` (20 ms). No Python work runs in Zenoh's
  receive path: no `Callback` handler.
- `tap_report` fills `TapState` and `TapReport` as `dds_taps.py` does: rate and bytes through `rates.py`, the newest
  sample's bytes, `matched` = the publishers of that topic and type in the token set, `type_hashes` = their hashes.
- `budget.py` and the page do not change.

## Alternatives Considered
### A `Callback` handler that counts in Python
Rejected. The callback runs on Zenoh's thread; a slow callback slows the link to roslurk, and the router then holds or
blocks the publisher.

### A `FifoChannel`
Rejected. A full FIFO blocks the receiving side, which is the push-back the rule forbids.

### A subscriber on `D/<name>/**`, every type
Rejected. One tap reads one type on DDS too (Q12 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md)); a second type
would mix samples that the page decodes with one definition.

## Consequences
- A ring that overflows undercounts the rate, and the page then shows less than the publisher sends. The builder
  measures on the bench at what rate this starts (C1114).
- A tap shows in no `ros2` tool: a plain subscriber declares no token. On DDS a tap shows as one subscription.
- Not measured: whether a router holds samples for a slow client in a way that a publisher on another link feels.
  S1114 checks the publisher's rate on the bench with the drain held.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1113, R1114).
