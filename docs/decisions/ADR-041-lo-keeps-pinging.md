# ADR-041: Bound to `lo`, the observer never prunes its initial peers and pings them every second

## Status
Accepted. Amends [ADR-013](ADR-013-loopback-systems.md): it adds two elements to the `lo` config that ADR-013 chose.

## Date
2026-11-21

## Context
[ADR-013](ADR-013-loopback-systems.md) reads a system bound to `lo` with an observer bound to `lo`, with a
`localhost` peer and `ParticipantIndex none`. `lo` carries no multicast, so the observer finds the system only by
unicast pings to the participant-index ports of `localhost`. The observer takes no index
([ADR-012](ADR-012-no-participant-index.md)), so a process that starts later cannot find the observer either: it does
not know the observer's random port.

Cyclone stops pinging an initial peer locator that never answered after `InitialLocatorPruneDelay`, and it pings at
`SPDPInterval`. Their default values were not checked here. Another session measured, by its code comment, with no
run log: nodes started 3 s after the observer were never seen in 90 s; with no pruning but the
default interval they took 27 s; with both settings below, 1.2 s. These numbers were not measured again.

Measured on 2026-11-21: test S9 starts an observer with `interface_config(["lo"])` on domain 73, then 3 s later a Fast
DDS talker and a Cyclone listener with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. It sees both within 10 s: 1 passed in
6.5 s. The full slow suite passed, 15 of 15, in 134 s.

Decided by: the owner (go to land the change); builder (test id S9).

## Decision
When `lo` is among the names, `interface_config` also writes, inside `<Discovery>`:

```xml
<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval>
```

So `LOCALHOST_XML`, the `--on N:lo` config, the `scan` probe and the `CYCLONEDDS_URI` line that `roslurk env` prints all
carry the two elements.

## Alternatives Considered
### Keep Cyclone's defaults
Rejected. A node that starts after the observer may stay unseen for 90 s or more.

### No pruning, default interval
Rejected. A late node took about 27 s to appear, by the code comment.

### Take a participant index
Rejected by [ADR-012](ADR-012-no-participant-index.md): it fills a slot that the watched system needs.

## Consequences
- The observer sends one SPDP ping per second to each of the 32 index ports of `localhost` (`MaxAutoParticipantIndex`
  32), for as long as it runs. The cost is small on `lo`; not measured.
- The `ros2` shell that runs `eval "$(roslurk env 77:lo)"` gets the same two elements, so its discovery also pings
  every second.
- Cost if wrong: extra loopback traffic, and a config element that a later Cyclone release may rename. S9 fails then.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md), [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md)
  and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
