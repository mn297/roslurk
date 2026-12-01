# ADR-039: The scan listener uses plain standard-library sockets

## Status
Accepted

## Date
2026-11-20

## Context
SPDP is the DDS participant discovery protocol. Its multicast port is `7400 + 250 * domain` on group `239.255.0.1`, and
domain IDs run 0 to 232 (RTPS 2.5 spec, verified; measured on one host).

- Spike 1 (2026-11-19): a passive listener on the 233 discovery ports found every active domain. It sent nothing and
  joined nothing. It used 233 sockets and a 150-line parser.
- Measured 2026-11-20: the socket option `IP_PKTINFO` gives the arrival interface of each packet. A socket joins the
  group on one interface by index, with `struct.pack("4s4si", group, any, index)`; this worked on 15 interfaces. The
  kernel limit is 20 groups per socket (`igmp_max_memberships`).
- A `find-and-look` rule: the build MUST NOT add a dependency. The scan uses the standard library and the existing
  `cyclonedds` package.

Decided by: planner.

## Decision
The scan listener is plain sockets from the standard library:

- One UDP socket per domain 0 to 232. Each sets `SO_REUSEADDR` (local DDS processes hold the same port) and
  `IP_PKTINFO`, and binds `("", 7400 + 250 * domain)`.
- Each socket joins the group by interface index for each entry of `socket.if_nameindex()`: physical interfaces first,
  then `lo`, then the others by name. A join that raises `OSError` puts the name in `skipped`.
- It reads with `recvmsg`. `parse_spdp` reads the announcement by the RTPS 2.5 layout (sections 8.3 and 9.6). It
  returns `None` for a datagram that is not an announcement or is cut short, and never raises (requirement R124, tests
  F130 and F131).
- The builder could port the spike's parser (`git show spike/discovery-and-layout:spikes/discovery/scan.py`); that code
  is the owner's.

## Alternatives Considered
### A new dependency
Rejected. 233 sockets and a 150-line parser worked in the spike.

## Consequences
- Cost if wrong: the parser must be kept in step with RTPS by hand.
- Risk: a host with more than 20 interfaces cannot join every one on one socket, so a system on a skipped interface is
  not heard. Mitigation: physical interfaces and `lo` join first, and the listening line names the skipped ones.
- Build ruling: `listen` skips a domain whose port it cannot bind. The listening line still says 233 domains. It never
  happened on this host. A system on such a domain is missed without a word.
- `text.py` imports the scan types under `TYPE_CHECKING` only, so text output does not load sockets or Cyclone.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
