# ADR-122: The scan probes the shell's domain on `lo` and on each physical interface from its first moment

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-036](ADR-036-scan-probes-local-domains.md): a probe may
leave the machine, on the shell's domain only. Amends [ADR-061](ADR-061-split-a-domain-by-reach-groups.md): a probe
on an interface other than `lo` counts as reach on that interface. Changes R134 of
[../../spec/SPEC-scan.md](../../spec/SPEC-scan.md): a missing `ss` no longer means "probe nothing".

## Date
2026-11-30

## Context
The page opens the shell's address, `dds:<ROS_DOMAIN_ID>`, at once ([ADR-066](ADR-066-open-on-the-shell-address.md)).
The systems list beside it shows the rows of that domain only when the scan ends.

The scan hears a system on a network interface only by its multicast announcement. A Cyclone DDS participant
announces every 30 s by default, with a burst when it starts. Measured on the owner's desk machine on 2026-11-30:
`roslurk scan --seconds 10` printed `heard dds:0 on eno1 after 7.7 s`. A read-only observer bound to `eno1` on the
same domain delivered that participant 0.02 s after it started: a participant answers a new participant at once.

The scan probed only the domains whose port pairs a local process holds, and only on `lo`
([ADR-036](ADR-036-scan-probes-local-domains.md)). The owner's robots are other machines on a wired interface, so no
probe reached them.

One process holds one Cyclone config per domain id (spike 5). So one process could not bind a second observer to
another interface of the same domain. Measured on 2026-11-30, bench on domain 71: with
`<Discovery><ExternalDomainId>71</ExternalDomainId>` in its config, a Cyclone domain created under the ids 230 and
229, and under 231 to 233, joined domain 71 on the wire. Three observers of domain 71 ran in one process, one on `lo`
and two on `eno1`, and each read both bench processes in its first tick. They also read each other.

Decided by: the builder; the orchestrator of `early-rows` fixed that the shell's domain is probed on `lo` and on each
physical interface, with one observer each unless a cheaper way attributes the interface.

## Decision
- Unless `--passive`, the scan probes the shell's domain, `ROS_DOMAIN_ID` or 0, from the moment its sockets have
  joined until the listening time ends. This is the quick look. It runs even when no local process holds that
  domain's ports and when `ss` is missing.
- The quick look runs one read-only observer on `lo` and one on each physical interface that holds exactly one IPv4
  address. An interface with two or more addresses is not probed: its rows come when the scan hears them, as
  before. With no `ip` program the quick look runs on `lo` only.
- The observer on `lo` keeps the domain's own id and config, as every `lo` probe has. Each other observer gets a
  spare Cyclone domain id above 232 in the scan's process and names the real domain as `ExternalDomainId`.
- A probe sighting on an interface other than `lo` counts as reach on that interface, as a multicast sighting does.
  A probe sighting on `lo` still says only "this process is local" (ADR-061).
- The scan drops every probe sighting of its own process: the observers of one domain find each other.
- An observer on an interface that does not start is skipped with one warning on standard error. An observer on `lo`
  that does not start still ends the scan, as before.
- The scan result names the quick look in `quick`: the domain and the entries probed. The listening line says
  `; probing dds:0 on eno1, lo`.

What the quick look sends, beyond what the scan sent before:

- On each probed physical interface: the SPDP announcement of one participant, to the multicast group
  `239.255.0.1` on the shell's domain port, when the observer starts and then at Cyclone's default interval. To each
  participant that answers: the unicast discovery exchange that any new participant has with it, the same that
  `ros2 topic list` or an open roslurk page causes. Each of those participants sends the probe its endpoint lists
  once.
- On `lo`: what a `lo` probe always sent, now also when no local process holds the domain's ports.
- When the listening time ends, each observer leaves, and says so to the participants it found.
- No publication, no subscription to a user topic, no node, no participant index
  ([ADR-001](ADR-001-observe-only.md), [ADR-012](ADR-012-no-participant-index.md)). `listen` still sends no packet.

## Alternatives Considered
### One observer bound to every interface, the arrival read from the listener
The listener would hear each participant's answer to the probe and name its interface. Rejected: Cyclone answers a
new participant by unicast to that participant (`UnicastResponseToSPDPMessages`, on by default), which the
listener's sockets on the multicast port do not get. One observer on several interfaces cannot say on which one it
found a participant; the Python binding gives no locator.

### One child process per interface
Works with no spare domain id. Rejected: each child costs one Python start and one `cyclonedds` import, about
0.3 s, and the scan is already a child of `serve`.

### Probe every domain on every physical interface
Rejected. 233 participants per interface would announce on a robot's network at each scan. The shell's domain is the
one the page opens.

### One observer per address of an interface with two subnets
A row on such an interface names the address on the process's subnet
([ADR-068](ADR-068-address-names-an-ipv4-address.md)), and the listener knows it from the sender of each packet. A
probe bound to one address also hears the multicast of the processes of the other subnet, and the Python binding
gives it no address of what it finds. So both probes would sight the robot, and the cover would pick the smaller
address, which may be the one that reaches the robot's processes and none of its topics. Rejected until a probe can
tell the subnet; found in the review of the build, not measured. Cost: on the owner's laptop with the B2's two
subnets, the robot's row still comes only when the scan hears it. A task in
[../../tasks/todo.md](../../tasks/todo.md) holds the fix: Cyclone participants announce their addresses in the
property `__NetworkAddresses`.

### Probe the shell's domain for the first seconds only
The rows come in the first second, so the observers could leave after 3 s. Not chosen: the scan would need a second
deadline, and a participant that starts later in the listening time is found by the same observer at once. Cost if
wrong: the owner wants less traffic on the robot's network; a task in [../../tasks/todo.md](../../tasks/todo.md)
holds the option.

## Consequences
- Cost if wrong: every scan, so every page load with the list shown and every `Scan again`, joins the shell's domain
  on each physical interface for the listening time. A robot with 300 nodes sends its endpoint lists once per scan
  and interface. `--passive` sends nothing, as before.
- A row of the shell's domain on a wired interface shows in the first second, where it took up to 30 s of luck.
  Measured 2026-11-30, bench on domain 71 up for 5 s, `ROS_DOMAIN_ID=71`: `scan --json --stream --seconds 8` printed
  its first line with the row `dds:71:eno1`, found by `probe`, 0.44 to 0.49 s after the child started, and through
  `serve` 0.38 to 0.53 s after the page's request (S1020, S1022; two and three runs). Not measured on the owner's robot network.
- A process on the shell's domain that sends no multicast and sits on another machine is now found, where the scan
  missed it. The whole-scan result for every other domain stays as it was.
- The observer gains one optional argument, the spare id; an observer without it is unchanged.
- The boundary "Ask first: probing anything but `lo`" of SPEC-scan now reads "probing off `lo` on any domain but
  the shell's".
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R1022 to R1024) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1027).
