# ADR-038: Local systems are found with `ss -H -ulnp` and the port-pair rule

## Status
Accepted

## Date
2026-11-20

## Context
Local systems that send no multicast still hold UDP ports. Each local participant holds the port pair
`7400 + 250 * domain + 10 + 2 * index` and the next port.

- 2026-11-19: `ss -ulnp` named the active local domains and their processes with no packet sent. Seen for Cyclone
  processes on domain 77. Not checked for Fast DDS at that date.
- 2026-11-20, one machine: the port-pair rule on `ss -H -ulnp` output found 5 local DDS processes, on domains 0, 98
  and 99, and gave no false hit. Counting single ports gave false hits on 28 domains, because temporary ports fall in
  the same range.
- 2026-11-20: a Fast DDS talker and a Cyclone listener started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on
  domain 72 held port pairs (index 1 and 0) and no multicast port.
- `ss` prints `users:((...))` only for processes of the same user, unless it runs as root. Assumed, not checked.
- `/proc/net/udp` has no PID.

Decided by: planner.

## Decision
- `scan.read_socket_table()` runs `ss -H -ulnp` and returns its standard output. It returns `None` when the program is
  not found or exits with a code other than 0. Then `scan` probes nothing and appends `"local sockets (ss not found)"`
  to the not-checked line.
- `local_domains(ss_text)` is a pure function that returns domains only. Each line has the local `ADDRESS:PORT` in
  field 4 (counted from 1). Take the port after the last `:` and every PID of the line (`pid=(\d+)`). A PID holds a port
  pair of domain `d` when it holds both `7400 + 250 * d + 10 + 2 * i` and that port plus 1, for some `d` from 0 to 232
  and some `i` from 0 to 119. A PID that holds only one port of a pair does not count. Lines with no `users:` part are
  ignored (requirement R131, test F140).

## Alternatives Considered
### Single ports
Rejected. Single ports gave false hits on 28 domains.

### Reading `/proc`
Rejected. `/proc/net/udp` has no PID.

## Consequences
- Cost if wrong: no local-socket result where `ss` is missing or where the process belongs to another user. The README
  names "local systems of another user" among what the scan cannot hear.
- Risk: `ss` output may differ on another iproute2 version, and the rule then finds nothing. Mitigation:
  `local_domains` is one pure function with a test, and the not-checked line covers a missing `ss`.
- Risk: two temporary ports of one process may form a pair by chance. The cost is a probe on an empty domain, which
  finds nothing; a probe result with no participant adds no row.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
