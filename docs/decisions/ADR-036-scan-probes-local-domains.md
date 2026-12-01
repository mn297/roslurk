# ADR-036: `scan` probes every local domain by default; `--passive` skips it; the default listen is 10 s

## Status
Accepted. Amended by [ADR-121](ADR-121-the-scan-reports-partial-results.md) (proposed): a probe reports each
participant when it first sees it. Amended by [ADR-122](ADR-122-quick-look-at-the-shells-domain.md) (proposed): the
scan also probes the shell's domain, on `lo` and on each physical interface.

## Date
2026-11-20

## Context
A passive scan only hears multicast announcements. Some local systems send none.

Measured on 2026-11-20, one machine:

- Two `ros2` daemons on domains 98 and 99 sent no multicast. The port-pair rule found them
  ([ADR-038](ADR-038-local-systems-by-port-pairs.md)), and an observer bound to `lo` read their nodes. So the passive
  scan missed 2 of 3 local domains.
- A Fast DDS talker and a Cyclone listener started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` held port pairs and
  no multicast port.
- Three observers on domains 0, 98 and 99 ran at the same time in one process, and each read its graph in 3.5 s.

On timing: in spike 1 (2026-11-19) Fast DDS participants were heard within 1.2 s and a Cyclone participant after
7.8 s, so a complete scan needs about 10 s. On 2026-11-20 a Cyclone listener was first heard after 5.2 s.

Decided by: planner.

## Decision
- By default `scan` reads the local socket table once at the start and probes every local domain for the whole
  listening time. A probe is one `DdsObserver` per domain with `interface_config(["lo"])` (an observer bound to `lo`
  with a `localhost` peer, [ADR-013](ADR-013-loopback-systems.md)). All probes start at once. Each participant a probe
  finds is a sighting on `lo` with `found_by` `probe` (requirements R132 and R134).
- `--passive` skips the socket table and the probes, so the scan only listens.
- The default listening time is 10 s (`--seconds S`).
- A probe sends discovery packets to `localhost` only. Nothing leaves the machine. The listening line names the probed
  domains: `roslurk: listening 10 s on 233 domains and 15 interfaces; probing local domains 72 on lo`.

## Alternatives Considered
The `find-and-look` spec's reason for both: the passive scan missed 2 of 3 local domains on 2026-11-20, and a probe
reaches local processes only.

### Probe only the domains with unheard PIDs
Rejected, for the reason above.

### No probe unless asked
Rejected, for the reason above.

## Consequences
- Cost if wrong: by default the scan sends discovery packets on `lo`.
- Measured in `find-and-look`, on the bench:
  - Test C102 (bench up 5 s before the listen): Fast DDS first heard after 1.5 to 1.6 s, Cyclone DDS after 3.1 s (four
    runs). Without the 5 s wait both vendors read 0.0 s, because the startup burst sat in the socket queues. The
    number shows a running system, not a fresh start. The 10 s default stays.
  - Test C103: `roslurk scan --seconds 6 --json` with one probe took 6.2 to 6.5 s wall time.
- Build ruling: `scan` drops every sighting whose `__Pid` and `__Hostname` are its own process's. Cyclone announces each
  probe observer by multicast on `lo`, so without this the listener heard roslurk itself. Another roslurk process still
  shows, as it should.
- Build ruling: a probe that raises in its thread is raised again in `scan` after the join, so a probe failure ends the
  scan with a traceback, not a silent empty row.
- A probe on a domain where another roslurk process watches adds a second read-only participant. Neither takes a
  participant index ([ADR-012](ADR-012-no-participant-index.md)).
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
