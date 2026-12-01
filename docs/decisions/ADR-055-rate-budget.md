# ADR-055: The rate budget: roslurk counts the topics drawn in the canvas window, up to 5000 msg/s and 4 MB/s in sum; both caps are `serve` options

## Status
Accepted. Amends [ADR-034](ADR-034-rates.md): it sets the budget that ADR-034 left to `inspect`.

## Date
2026-11-22

## Context
[ADR-034](ADR-034-rates.md) says: the page measures rates only for topics visible on screen, inside a bandwidth
budget; large types (images, point clouds) only on click; the UI states when the viewer is subscribed. It left the
budget numbers to `inspect`.

The inspect spike measured the cost of counting rates (2026-11-22, one host, loopback, best-effort readers taken every
20 ms, `spikes/inspect/RESULT.md` on the branch `spike/inspect`):

| Topics | Rate per topic | Payload | In all | CPU of one core |
|---|---|---|---|---|
| 10 | 100 Hz | 64 B | 1000 msg/s | 0.6% |
| 50 | 100 Hz | 64 B | 5001 msg/s | 2.0% |
| 200 | 10 Hz | 64 B | 1999 msg/s | 1.6% |
| 50 | 100 Hz | 4096 B | 5002 msg/s, about 20 MB/s | 2.7% |
| 20 | 1000 Hz | 64 B | 19 999 msg/s | 6.0% |
| 2 | 30 Hz | 921 600 B | 60 msg/s, about 55 MB/s | 4.4% |

Every rate came out exact, from 10 to 1000 msg/s per topic. The cost to the network and to the watched writers was
not measured.

Decided by: the owner, on 2026-11-22 ("Visible, 5000 msg/s", the builder's recommendation). The byte cap of 4 MB/s
is the builder's guess, named as a guess in the question.

## Decision
- roslurk counts rates for the topics drawn in the canvas window: a topic with a row on an open card inside the
  window, and with at least one writer.
- The counted topics stay under two caps in sum: 5000 msg/s and 4 MB/s. Both are `serve` options, so a URL cannot
  raise them.
- Large types are counted only on a click, as ADR-034 says.
- A topic that does not fit the budget is marked as left out, not shown as silent.

## Alternatives Considered
### The same rule with a 1000 msg/s cap
The spike's 0.6%-of-a-core point. Rejected by the owner: a busy robot runs past it sooner.

### The selected topic only
No rates on the canvas. Rejected by the owner: the checkpoint asks for rates on the visible topics.

## Consequences
- 5000 msg/s cost 2.0% of one core in the spike, for counting alone, on one host. The cost of `serve` around it
  (JSON, sockets) is not measured; C301 measures it on the bench.
- 4 MB/s is a guess, not a measurement. Its job is the network, not the CPU: 55 MB/s of images cost 4.4% of one core
  on loopback, but over Wi-Fi it would likely fill the link.
- A topic's rate is unknown until its reader has run for a while, so a new topic counts as 0 msg/s until measured.
  The spec drops topics over the caps after the first measurement, and keeps them dropped while they stay in view
  (Q12 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
- The selected topic is counted outside the caps: one topic, asked by a click. That is how a large type gets counted
  on a click (Q12).
- A rate is the rate roslurk receives. On a lossy network a best-effort reader may read lower than the writer sends.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md), [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and
  [../../CONSTRAINTS.md](../../CONSTRAINTS.md).
