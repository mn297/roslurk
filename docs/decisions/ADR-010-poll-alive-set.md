# ADR-010: The observer polls the alive set every 200 ms

## Status
Accepted

## Date
2026-11-19

## Context
The DDS observer must notice when a participant or endpoint appears or leaves. Cyclone offers listeners, wait sets
and plain reads.

Measured on 2026-11-19:

- `ReadCondition(reader, InstanceState.Alive | SampleState.Any | ViewState.Any)` with `reader.read(N, condition)`
  returns the alive set.
- A node stopped with SIGINT left the set in 0.2 s. A Cyclone node stopped with SIGKILL left it in 6.2 s.
- Two fresh nodes were both in the alive set 0.2 s after the observer started. Node names arrived within 3.0 s.

Decided by: planner.

## Decision
The observer owns one daemon thread. Every 200 ms it reads the alive set of the participant, publication and
subscription readers, and calls `on_change` when the raw graph differs from the last one it delivered (`skeleton`
requirement R10).

## Alternatives Considered
### Listeners
Rejected. Polling was measured to work, and removal was seen in 0.2 s.

### Wait sets
Rejected for the same reason.

### Unread-sample gating
Rejected for now. It is the named fix if the polling cost is high.

## Consequences
- Cost if wrong: the CPU cost at 300 nodes is not measured. Polling 6000 endpoints every 200 ms may be slow in Python.
  The fix: gate the full read on unread samples.
- Measured on the bench (2 nodes), test C2: mean tick 1.66 ms; 1.76 ms after the loopback change of
  [ADR-013](ADR-013-loopback-systems.md). Test C1: a hard-killed Fast DDS node was gone after 20.1 s (expected under
  25 s from the 20 s lease).
- A hard-killed Fast DDS node stays visible until its lease ends, up to about 20 s. The `timeline` slice plans to
  mark stale nodes.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md).
