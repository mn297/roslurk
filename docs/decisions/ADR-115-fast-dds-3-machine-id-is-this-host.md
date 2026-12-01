# ADR-115: A Fast DDS 3 process that announces this host's machine ID reads with this host's name

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
roslurk takes a Fast DDS process's host from the participant property `fastdds.physical_data.host`, up to its first
colon. Measured on the distro bench on 2026-11-30:

| Fast DDS | Distribution | `fastdds.physical_data.host` | `...process` |
|---|---|---|---|
| 2.6.12 | Humble | not announced | not announced |
| 2.10.6 | Iron | the host name, a colon and a number | the PID |
| 2.14.7 | Jazzy | the same | the PID |
| 3.2.5 | Kilted | 32 hex digits | the PID |
| 3.6.2 | Lyrical, Rolling | 32 hex digits | the PID |

The 32 digits equal the content of `/etc/machine-id` on the bench host. Read in the Fast DDS source: from 3.x,
`DomainParticipantImpl.cpp` fills the property from `SystemInfo::machine_id()` when it is not empty, and
`Host::compute_machine_id` (`src/cpp/utils/Host.cpp`) opens `/etc/machine-id`. In 2.x the same line writes
`asio::ip::host_name()`.

So on Kilted and later roslurk showed two hosts for one machine, the name from Cyclone and the digits from Fast DDS,
and no Fast DDS node could read stale: [ADR-091](ADR-091-stale-by-pid-on-own-host.md) compares the host with this
host's name.

## Decision
- `host.host_name(text)` returns this host's name when `text` equals the content of `/etc/machine-id`, read once per
  process, and returns every other text as it is. `assemble.participant` passes the Fast DDS host through it.
- A machine ID of another host stays as its 32 digits.
- A process that announces neither property, as Humble's Fast DDS, has no host and no PID.

## Alternatives Considered
### Name a remote Fast DDS 3 host by the address it shares with a Cyclone process
A Cyclone participant announces its host name, and both announce their addresses. It needs a join over addresses
and a rule for a host with only Fast DDS processes. Task 236.

### Show a short form of the digits
Shorter, and still no name. The digits are at least the same for every Fast DDS 3 process of one host.

## Consequences
- Cost if wrong: a container that shares its host's `/etc/machine-id` file reads as the host itself. Its PID is
  then checked in the host's process table, which is right only when it also shares the PID namespace.
- `assemble` reads one file once per process. Equal raw graphs still give equal snapshots on one host.
- Humble with Fast DDS shows no host and no PID. Task 228 names a way through the socket table.
- Binds [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R1003).
