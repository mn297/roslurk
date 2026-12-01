# ADR-003: The first CLI slice is `find-and-look`: `scan`, `env`, summary, `ls`, `show`, `--json`, `--from`

## Status
Accepted

## Date
2026-11-20

## Context
The CLI use-case study (2026-11-19) listed 44 use cases and proposed a first CLI slice of summary, `ls`, `show`,
`doctor`, `--json` and `--from`, with the DDS part of the scan (passive listen, local sockets, the `lo` probe, `env`)
moved into it. It reasoned that scan is the first question at every tier and that spike 1 already proved it.

One story of what failed on 2026-11-20. The owner's b2 simulation binds Cyclone DDS to `lo`. A `ros2 node list` in a
default shell prints nothing, and nothing says why. The same machine ran two `ros2` daemons on domains 98 and 99 that
no multicast listener could hear. roslurk read such a system only when the user already knew `--domain 77 --iface lo`.
After the first answer, the only output was one 700 KB JSON line.

The owner's words for the scan: "show active network tranches".

Decided by: owner.

## Decision
The first CLI slice is `find-and-look`: `scan`, `env`, the summary (bare `roslurk`), `ls` and `show`, each with
`--json`, and `--from` to read a saved snapshot. It covers use cases U1 to U7, U30, U34, U35, U37 to U39 and U41
to U44 of [../research/cli-use-cases.md](../research/cli-use-cases.md). The second CLI slice is `doctor`.

## Alternatives Considered
### The same slice plus `doctor`
Rejected. `find-and-look` is the smallest slice that takes a user from "I see nothing" to "I see my system".

### No scan
Rejected for the same reason: without `scan` the user must already know the domain and the interface.

## Consequences
- Cost if wrong: `doctor`, the strongest reason to install, comes one slice later.
- Out of scope for the slice: Zenoh, Fast DDS Discovery Server, `doctor`, `graph`, `path`, `watch`, `diff`, `wait`,
  `check`, `hz`, node and topic counts in `scan`, any change to the web code or the server, a ROS package, a terminal
  dashboard.
- The slice adds no dependency and does not change the wire schema.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
