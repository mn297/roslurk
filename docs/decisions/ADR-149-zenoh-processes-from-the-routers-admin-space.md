# ADR-149: A Zenoh process gets its host from the router's admin space, and its PID from this host's TCP socket table

## Status
Proposed: a builder's ruling, open for the owner. Answers the open question "Node-to-PID mapping for rmw_zenoh" of
[../../tasks/plan.md](../../tasks/plan.md) and the consequence of [ADR-006](ADR-006-native-observers.md) that
rmw_zenoh nodes carry no PID. Amended 2026-12-02, before the owner's word, after a review of the build: only the
attached router's record counts, and "this host" needs the socket in this host's table.

## Date
2026-12-01

## Context
A DDS participant announces its process name, PID and host name; `assemble.participant` reads the Cyclone property
names `__ProcessName`, `__Pid` and `__Hostname`. From them `programs.py` reads the program of a process on roslurk's
host from `/proc`, and `stale.py` marks a node whose process ended. An rmw_zenoh token carries a zid, no PID and no
host.

Measured 2026-12-01 on the bench: `session.get("@/*/router")` returns the router's record: `version`, and `sessions`,
one per attached session: `{"peer": "<zid>", "whatami": "peer", "links": [{"src": "tcp/127.0.0.1:17447", "dst":
"tcp/127.0.0.1:52714"}]}`. The zid text equals the zid in the tokens. `dst` is the peer process's own socket, and
`ss -H -tnp` names its process: `127.0.0.1:52710 127.0.0.1:17447 users:(("talker",pid=3652213,fd=48))` (an excerpt of
one line). Each peer also answers `@/<zid>/peer` with its `locators`.

Measured on the owner's live stack: the router listens on `tcp/[::]:7447` and writes a link as
`"dst": "tcp/[::ffff:127.0.0.1]:41432"`, an IPv4-mapped IPv6 address. The record also holds `"shm": true` per
session. The stack's processes belong to root, and `ss` names a socket's process only to its owner, so those lines
have no `users:` part.

## Decision
- After the token set shows a zid it has no facts for, the observer asks `@/*/router` once and keeps the record of
  the router its session is attached to (`session.info.routers_zid()`): another router behind it answers too, and
  its sockets are another host's. It reads each session's first link, `dst` and `src`, each `tcp/A.B.C.D:P` or
  `tcp/[::ffff:A.B.C.D]:P`.
- `host.py` reads the TCP socket table, `ss -H -tnp`, once per round. A `dst` is on this host only when the table
  holds a socket whose local end is the `dst` and whose peer is the `src`: an address alone may be another host's
  (127.0.0.1 behind a tunnel, 172.17.0.1 on two Docker bridges). The line's `users:(("NAME",pid=N,...))` gives the
  PID and name, as `host.socket_rows` reads the UDP table.
- Any other `dst` on loopback is on the router's host: the router's HOST when that is not loopback, else unknown. Any
  other `dst` gives that IP as the host. Neither gets a PID.
- The observer sets `__Hostname` (this host's name, or the host above), and `__Pid` and `__ProcessName` when the line
  names them, on the zid's `RawParticipant`. `assemble.participant`, `programs.py` and `stale.py` work unchanged.
- No admin space, no `ss`, a socket of another user, a zid in no record, a record that cannot be read: no PID and no
  error, and the graph still comes. With no `ss` a process on this host gets no host either. Each zid is looked up
  once while it stays in the token set.

## Alternatives Considered
### Ask each peer's `@/<zid>/peer` for its locators
Rejected. A peer's own locators are its listening sockets, not the socket that joins the router, and the bench showed
the router's record enough. It would also be one query per process.

### Read `/proc/net/tcp` and `/proc/PID/fd` directly
Rejected. `ss` already gives the process for a socket, and `host.py` already reads `ss` for UDP. The cost is the same
user limit.

### No PID for Zenoh
Rejected. The page's stale mark and the program rows need the PID on roslurk's own host.

## Consequences
- On the owner's stack, whose processes run as root, roslurk run as the owner's user shows the host (this host) and
  no PID and no process name. That is a normal outcome, not an error. Run as root it would show both; not measured.
- On a same-user system, such as the bench, every process on this host shows its PID and name (S1117).
- A process on another host shows that host's IP, not its name.
- Cost if wrong: one admin query per round of new zids and one `ss` run per round.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1115 to R1117).
